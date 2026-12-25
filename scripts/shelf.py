"""Local reading shelf. Chapter positions are advanced only by explicit confirmation."""
import argparse
import contextlib
import datetime
import hashlib
import json
import re
import sqlite3
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import read_book as reader


SCHEMA = """
CREATE TABLE IF NOT EXISTS imports(
    book TEXT, fingerprint TEXT, PRIMARY KEY(book,fingerprint));
CREATE TABLE IF NOT EXISTS chapters(
    book TEXT, n INTEGER, title TEXT, body TEXT, origin TEXT, digest TEXT,
    PRIMARY KEY(book,n));
CREATE INDEX IF NOT EXISTS same_text ON chapters(book,digest);
CREATE TABLE IF NOT EXISTS progress(
    book TEXT, n INTEGER, pos INTEGER, PRIMARY KEY(book,n));
CREATE TABLE IF NOT EXISTS journal(
    id INTEGER PRIMARY KEY, book TEXT, day TEXT, span TEXT, note TEXT,
    carry TEXT, origin TEXT, lo INTEGER, hi INTEGER);
CREATE TABLE IF NOT EXISTS pending(
    book TEXT, ticket TEXT, parts TEXT, PRIMARY KEY(book,ticket));
CREATE TABLE IF NOT EXISTS observations(
    book TEXT PRIMARY KEY, detail TEXT, origin TEXT);
"""
# Progress is absent for unseen chapters, positive for an offset, -1 for finished.
def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def compact(numbers):
    spans = []
    for n in numbers:
        if spans and n == spans[-1][1] + 1:
            spans[-1][1] = n
        else:
            spans.append([n, n])
    return ",".join(str(i) if i == j else f"{i}-{j}" for i, j in spans) or "无"


def sections(a):
    if a.label:
        data = a.file.read_bytes()
        text = reader.decode(data, a.encoding)
        if a.selector:
            try:
                from bs4 import BeautifulSoup
            except ImportError:
                raise ValueError("CSS 提取需要 beautifulsoup4，或改用已清理的 TXT")
            try:
                nodes = BeautifulSoup(text, "html.parser").select(a.selector)
            except Exception as e:
                raise ValueError(f"选择器错误 {e}") from e
            check(len(nodes) == 1, f"选择器匹配 {len(nodes)} 处，需要唯一正文容器")
            text = reader.html_text(str(nodes[0]))
        elif a.file.suffix.lower() not in (".txt", ".md"):
            text = reader.html_text(text)
        elif re.match(r"\s*<(?:!doctype\s+html|html|head|body)\b", text, re.I):
            raise ValueError("TXT 实际返回网页，请检查来源")
        body = "\n".join(line.strip() for line in text.splitlines() if line.strip())
        check(body and "\0" not in body, "没有可读正文")
        return [(a.label, body)]
    return reader.sections(a.file, a.encoding, re.compile(a.heading) if a.heading else reader.HEAD)


def add(db, a):
    check(a.file.suffix.lower() in (".txt", ".md", ".html", ".htm", ".xhtml", ".epub", ".docx"),
          "不支持该格式")
    check(not a.selector or a.label, "--selector 需配合单章 --label")
    check(not a.label or a.file.suffix.lower() not in (".epub", ".docx"), "单章模式仅接收文本或网页")
    check(0 < a.file.stat().st_size <= reader.MAX, "空文件或文件过大")
    with a.file.open("rb") as stream:
        raw = hashlib.file_digest(stream, "sha256").hexdigest()
    fingerprint = digest(json.dumps([raw, a.file.suffix.lower(), a.encoding, a.heading,
                                     a.label, a.selector, a.first, a.last, a.at]))
    if db.execute("SELECT 1 FROM imports WHERE book=? AND fingerprint=?",
                  (a.book, fingerprint)).fetchone():
        print("已入库，跳过解析")
        return
    items = sections(a)
    last = len(items) if a.last is None else a.last
    check(1 <= a.first <= last <= len(items) and a.at >= 1, "源段号或入库编号越界")
    added = 0
    warnings = []
    for n, (title, body) in enumerate(items[a.first-1:last], a.at):
        sha = digest(body)
        old = db.execute("SELECT title,digest FROM chapters WHERE book=? AND n=?",
                         (a.book, n)).fetchone()
        if old:
            check(old == (title, sha), f"编号 {n} 内容冲突，已回滚。请校核章号或另建版本")
            continue
        if len(body) < 150:
            warnings.append(f"{n}短")
        else:
            other = db.execute("SELECT n FROM chapters WHERE book=? AND digest=? LIMIT 1",
                               (a.book, sha)).fetchone()
            if other:
                warnings.append(f"{n}同{other[0]}")
        db.execute("INSERT INTO chapters VALUES(?,?,?,?,?,?)",
                   (a.book, n, title, body, a.source or str(a.file.resolve()), sha))
        added += 1
    db.execute("INSERT INTO imports VALUES(?,?)", (a.book, fingerprint))
    print(f"新增 {added} 段，库内编号 {a.at}-{a.at+last-a.first}。"
          f"首尾 {items[a.first-1][0][:70]} / {items[last-1][0][:70]}")
    if warnings:
        print("需核对", len(warnings), "处", " ".join(warnings[:12]))


def status(db, a):
    nums = [r[0] for r in db.execute("SELECT n FROM chapters WHERE book=? ORDER BY n", (a.book,))]
    progress = dict(db.execute("SELECT n,pos FROM progress WHERE book=? ORDER BY n", (a.book,)))
    done = [n for n, p in progress.items() if p == -1]
    partial = [f"{n}@{p}" for n, p in progress.items() if p > 0]
    gap = a.start
    while progress.get(gap) == -1:
        gap += 1
    print(f"{a.book} | 本地 {compact(nums)} | 已确认 {compact(done)} | 部分 {','.join(partial) or '无'}")
    print(f"从 {a.start} 起首个未完 {gap}@{progress.get(gap,0)}",
          "有正文" if gap in nums else "需查来源")
    # A later sampling run elsewhere in the same book must not replace this thread.
    row = db.execute("""SELECT day,span,carry FROM journal WHERE book=?
                        AND lo<=? AND hi>=? ORDER BY id DESC LIMIT 1""",
                     (a.book, gap, max(1, gap-1))).fetchone()
    if row:
        print("相邻批次", *row)
    clip = db.execute("SELECT detail,origin FROM observations WHERE book=?", (a.book,)).fetchone()
    if clip:
        print("局部或待核，不算整章", *clip)


def history(db, a):
    query = """SELECT id,day,span,note,origin,carry FROM journal WHERE book=?
               AND hi>=? AND lo<=? AND instr(note||' '||carry,?)>0
               AND id<? ORDER BY id DESC LIMIT ?"""
    for index, day, span, note, origin, carry in db.execute(
            query, (a.book, a.start, a.end, a.find, a.before, a.count)):
        print(f"#{index} {day} {span} {note}")
        if carry:
            print("接续", carry)
        if a.sources:
            print(origin)


def prior(a):
    """Return navigation hints, never infer read status from chapter mentions."""
    lines = a.file.read_text(encoding="utf-8-sig").splitlines()
    if a.lines:
        lo, hi = a.lines
        check(1 <= lo <= hi <= len(lines), "行号越界")
        for i in range(lo-1, hi):
            print(f"{i+1} {lines[i]}")
        return
    clues = re.compile(r"实读|连续读|连续阅读|累计|合计|未读|跳读|抽读|补读|下次|接着读|读至|读完|"
                       r"阅读范围|读到第|查阅范围|已读|缺口|阅读边界|正文范围|后续入口")
    nonblank = [i for i, s in enumerate(lines) if s.strip()]
    hits = [i for i in nonblank if clues.search(lines[i])]
    chosen = set(nonblank[:3] + hits[:3] + hits[-8:] + nonblank[-2:])
    print(f"旧笔记共 {len(lines)} 行，以下仅为定位线索，链接已折叠")
    for i in sorted(chosen):
        short = re.sub(r"\[([^\]]*)\]\([^)]+\)", r"\1", lines[i])
        print(f"{i+1} {short[:150]}" + ("…" if len(short) > 150 else ""))


def batch(db, a):
    n = a.start
    while n <= a.end and db.execute("SELECT pos FROM progress WHERE book=? AND n=?",
                                     (a.book, n)).fetchone() == (-1,):
        n += 1
    if n > a.end:
        print("指定范围已全部确认")
        return
    parts, blocks = [], []
    left = a.limit
    while n <= a.end and len(parts) < a.batch and left > 0:
        row = db.execute("""SELECT c.title,c.body,COALESCE(p.pos,0),c.digest FROM chapters c
                            LEFT JOIN progress p USING(book,n) WHERE c.book=? AND c.n=?""",
                         (a.book, n)).fetchone()
        if not row:
            if not parts:
                print(f"缺编号 {n}，先补来源，未跳读")
            break
        title, body, start, sha = row
        if start == -1:
            break
        if not body:
            if not parts:
                print(f"编号 {n} 为空，核对目录与正文映射")
            break
        other = db.execute("SELECT n FROM chapters WHERE book=? AND digest=? AND n<>? LIMIT 1",
                           (a.book, sha, n)).fetchone()
        if other and not a.allow_repeat:
            if not parts:
                print(f"编号 {n} 与 {other[0]} 正文相同，核实后可用 --allow-repeat")
            break
        if parts and len(body)-start > left:
            break
        stop = min(len(body), start + left)
        parts.append([n, start, -1 if stop == len(body) else stop])
        blocks.append(f"【{n} {title} {start}-{stop}/{len(body)}】\n{body[start:stop]}")
        left -= stop-start
        n += 1
        if start:
            break
    if parts:
        payload = json.dumps(parts)
        ticket = digest(a.book + payload)[:16]
        db.execute("INSERT OR IGNORE INTO pending VALUES(?,?,?)", (a.book, ticket, payload))
        print("\n".join(blocks))
        print("完整收到并精读后 save", ticket)


def save(db, a):
    check(a.note.strip() and a.carry.strip(), "请写批次分析与接续提醒")
    if a.command == "save":
        pending = db.execute("SELECT parts FROM pending WHERE book=? AND ticket=?",
                             (a.book, a.ticket)).fetchone()
        check(pending, "回执无效或已确认，请查 status")
        parts = json.loads(pending[0])
        sources = []
        for n, start, stop in parts:
            row = db.execute("SELECT pos FROM progress WHERE book=? AND n=?", (a.book, n)).fetchone()
            check((row[0] if row else 0) == start, f"编号 {n} 进度已变，未重复记录")
            source = db.execute("SELECT origin FROM chapters WHERE book=? AND n=?",
                                (a.book, n)).fetchone()[0]
            if source not in sources:
                sources.append(source)
            db.execute("INSERT OR REPLACE INTO progress VALUES(?,?,?)", (a.book, n, stop))
        db.execute("DELETE FROM pending WHERE book=? AND ticket=?", (a.book, a.ticket))
        lo, hi = parts[0][0], parts[-1][0]
        span = compact([part[0] for part in parts])
        if parts[0][1] or parts[-1][2] > 0:
            span += f" [{parts[0][1]},{parts[-1][2] if parts[-1][2]>0 else '末尾'})"
        origin = "\n".join(sources)
    else:
        lo, hi = a.start, a.end
        check(hi-lo < 10000 and a.source.strip(), "单次最多记录一万章，需写来源")
        check(not db.execute("SELECT 1 FROM progress WHERE book=? AND n BETWEEN ? AND ?",
                             (a.book, lo, hi)).fetchone(), "与已读或部分阅读重叠，只记录新增范围")
        db.executemany("INSERT INTO progress VALUES(?,?,-1)", ((a.book,k) for k in range(lo,hi+1)))
        span = f"{lo}-{hi}"
        origin = a.source
    db.execute("INSERT INTO journal(book,day,span,note,carry,origin,lo,hi) VALUES(?,?,?,?,?,?,?,?)",
               (a.book, getattr(a, 'day', None) or datetime.date.today().isoformat(),
                span, a.note, a.carry, origin, lo, hi))
    print("已记", span)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path(".novel-breakdown"), help="独立书库目录")
    ap.add_argument("--book", help="书名@作者@版本")
    commands = ap.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    old = commands.add_parser("prior", help="定位已有 Markdown 的阅读范围与续读点")
    old.add_argument("file", type=Path)
    old.add_argument("--lines", type=int, nargs=2, metavar=("FROM","TO"))
    add_cmd = commands.add_parser("add")
    add_cmd.add_argument("file", type=Path)
    for key in ("source", "encoding", "heading", "selector", "label"):
        add_cmd.add_argument("--"+key)
    add_cmd.add_argument("--first", type=int, default=1, help="原文件首段号")
    add_cmd.add_argument("--last", type=int, help="原文件末段号")
    add_cmd.add_argument("--at", type=int, default=1, help="原文件首个选中段对应的库内编号")
    commands.add_parser("status").add_argument("--start", type=int, default=1)
    for name in ("notes", "toc", "next", "save", "record"):
        cmd = commands.add_parser(name)
        if name != "save":
            cmd.add_argument("--start", type=int, required=name=="record", default=1)
            cmd.add_argument("--end", type=int, required=name=="record", default=2**31-1)
        if name in ("notes", "toc"):
            cmd.add_argument("--find", default="")
            cmd.add_argument("--count", type=int, default=5 if name=="notes" else 12)
            cmd.add_argument("--sources", action="store_true")
        if name == "notes":
            cmd.add_argument("--before", type=int, default=2**63-1)
        if name == "record":
            cmd.add_argument("--source", required=True)
        if name == "save":
            cmd.add_argument("ticket")
            cmd.add_argument("--next", action="store_true", dest="advance",
                             help="提交并继续读取同一目标区间")
            cmd.add_argument("--start", type=int, default=1)
            cmd.add_argument("--end", type=int)
        if name in ("save", "record"):
            cmd.add_argument("--note", required=True, help="本批证据及分析")
            cmd.add_argument("--carry", required=True, help="接续所需的状态和未决问题")
        if name in ("next", "save"):
            cmd.add_argument("--batch", type=int, default=4)
            cmd.add_argument("--limit", type=int, default=9000, help="正文字符总量")
            cmd.add_argument("--allow-repeat", action="store_true")
    a = ap.parse_args()
    if a.command not in ("list", "prior") and not (a.book and a.book.strip()):
        ap.error("请在命令前给出 --book '书名@作者@版本'")
    end = getattr(a, "end", None)
    if getattr(a, "start", 1) < 1 or (end is not None and end < a.start):
        ap.error("范围无效")
    if min(getattr(a,k,1) for k in ("batch","count","limit")) < 1:
        ap.error("条数、批次及长度须为正数")
    if a.command == "save" and a.advance and a.end is None:
        ap.error("连续读取时请明确指定 --end，避免越过目标")
    try:
        if a.command == "prior":
            return prior(a)
        path = a.root / "shelf.sqlite3"
        if not path.exists() and a.command not in ("add","record"):
            if a.command == "save":
                ap.error("未找到书库，请检查 --root")
            print("此目录未建书库")
            return
        a.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not (a.root / ".gitignore").exists():
            with (a.root / ".gitignore").open("x", encoding="utf8") as fp:
                fp.write("shelf.sqlite3*\n")
        with contextlib.closing(sqlite3.connect(path)) as db, db:
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            if a.command == "list":
                for row in db.execute("SELECT book FROM chapters UNION SELECT book FROM journal UNION SELECT book FROM observations ORDER BY book"):
                    print(row[0])
            elif a.command == "toc":
                for n, title, size, source in db.execute(
                        """SELECT n,title,length(body),origin FROM chapters WHERE book=?
                        AND n BETWEEN ? AND ? AND instr(title,?)>0 ORDER BY n LIMIT ?""",
                        (a.book, a.start, a.end, a.find, a.count)):
                    print(n, size, title[:110], source if a.sources else "")
            elif a.command in ("record", "save"):
                save(db, a)
                if getattr(a, "advance", False):
                    batch(db, a)
            else:
                {"add":add, "next":batch, "status":status, "notes":history}[a.command](db,a)
    except (OSError, ValueError, LookupError, OverflowError, RuntimeError, sqlite3.Error,
            zipfile.BadZipFile, ElementTree.ParseError, re.error) as e:
        ap.error(str(e))


if __name__ == "__main__":
    main()
