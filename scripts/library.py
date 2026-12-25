"""Optional, project-local archive integration. No book text or network required."""
import argparse
import contextlib
import datetime
import json
import re
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import shelf

START = "<!-- reading-index:start -->"
END = "<!-- reading-index:end -->"


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def read(p):
    return p.read_text("utf-8-sig")


def initialize(folder):
    """Create an empty workspace without touching an existing archive."""
    folder.mkdir(parents=True, exist_ok=False)
    for sub in ("单本", "候选观察", "写作经验库"):
        (folder / sub).mkdir()
    initial = {
        "阅读索引.json": "[]",
        "拆书交接.md": f"# 拆书交接\n\n## 当前任务\n\n尚未开始。\n\n{table([])}",
        "导读.md": "# 按写作问题查阅\n\n每次补读后，按研究问题链接到对应的单本笔记。",
        "写作经验库/索引.md": "# 写作经验库\n\n按场景链接到各主题。记录适用条件、章节证据和可能的反例。",
        "写作经验库/试用反馈.md": "# 试用反馈\n\n按版本记录具体尝试、读者原话和仍需验证的地方。",
        "AGENTS.md": "# 拆书档案\n\n先看拆书交接和阅读索引。单本目录一书一份分析，保留查阅日期、"
                     "来源、章节范围和未决问题。候选和片段单列。仅用已核实的整章更新索引。"
                     "从项目根目录依次运行本技能的 library.py sync、build、check。"
                     "交接自动表和两份合集由脚本生成，请修改源稿。",
    }
    for name, value in initial.items():
        (folder / name).write_text(value + "\n", encoding="utf-8")
    print(f"已创建 {folder}，未写入任何书籍。")


def books(folder):
    entries = json.loads(read(folder / "阅读索引.json"))
    files = sorted((folder / "单本").glob("*.md"))
    main, keys, ids = [], set(), set()
    for b in entries:
        i = b["编号"]
        candidate = i.startswith("候选")
        require(re.fullmatch(r"(候选)?[0-9]{2,}", i) and i not in ids, f"编号重复或无效 {i}")
        ids.add(i)
        sub = folder / ("候选观察" if candidate else "单本")
        title = b["书名"]
        matches = [p for p in sub.glob("*.md") if read(p).splitlines()[:1] == [f"# 《{title}》"]]
        require(len(matches) == 1, f"{i} 需要唯一单本标题 {title}")
        p = matches[0]
        if not candidate:
            require(p.name.startswith(i+" ") and int(i)==len(main)+1, f"{i} 单本排序或文件名不匹配")
            main.append(p)
        t = read(p)
        key = "@".join(b[k] for k in ("书名","作者","版本"))
        require(key not in keys and b["版本"].strip(), f"{i} 书键冲突")
        keys.add(key)
        for k in ("作者","原书","核对句"):
            require(b[k] and b[k] in t, f"{i} 复核单本中的{k}")
        if b["数据页"]:
            require(b["数据页"] in t and b["热度"],f"{i} 热度数据来源不匹配")
        elif not candidate:
            require(b.get("历史保留") is True and b["热度"].startswith("历史收录"),
                    f"{i} 缺热度证据，优先放候选观察")
        day = datetime.date.fromisoformat(b["查阅"])
        require(b["接读"] and (b["整章"] or b["片段"] or candidate),f"{i} 缺进度")
        spans, done = [], set()
        for interval, note, carry, *when in b["整章"]:
            require(re.fullmatch(r"[1-9]\d*(-[1-9]\d*)?",interval), f"{i} 区间格式错误")
            lo, hi = int(interval.split("-")[0]), int(interval.split("-")[-1])
            require(0 <= hi-lo < 10000 and note.strip() and carry.strip() and len(when)<=1,
                    f"{i} 无效区间或备注 {interval}")
            nums = set(range(lo,hi+1))
            require(not done & nums, f"{i} 区间重叠 {interval}")
            done.update(nums)
            spans.append((lo,hi,note,carry,str(datetime.date.fromisoformat(when[0]) if when else day)))
        b.update(key=key,path=p,rel=p.relative_to(folder).as_posix(),candidate=candidate,done=done,spans=spans)
    require(files == main, "单本与阅读索引不一致")
    return entries


def table(entries):
    lines = [START, "|单本入口|已确认整章|局部、预览或待核|下次接读|", "|---|---|---|---|"]
    for b in entries:
        if b["candidate"]:
            continue
        url = b["rel"].replace(" ","%20")
        spans = "、".join(span[0] for span in b["整章"]) or "无"
        line = f'|[{b["编号"]} {b["书名"]}]({url})|{spans}|{b["片段"] or "—"}|{b["接读"]}|'
        require(line.count("|")==5 and "\n" not in line,"表格字段包含竖线或换行")
        lines.append(line)
    return "\n".join(lines+[END])


def reconcile(db, entries, sync):
    inserted = 0
    for b in entries:
        if b["candidate"]:
            continue
        key = b["key"]
        cur = dict(db.execute("SELECT n,pos FROM progress WHERE book=?", (key,)))
        done = {n for n,p in cur.items() if p == -1}
        require(not done-b["done"],f'{key} 数据库多出整章 {shelf.compact(sorted(done-b["done"]))}，先核笔记和索引')
        obs = db.execute("SELECT detail FROM observations WHERE book=?", (key,)).fetchone()
        if sync:
            if b["片段"]:
                db.execute("INSERT OR REPLACE INTO observations VALUES (?,?,?)",
                           (key,b["片段"],b["rel"]))
            elif obs:
                db.execute("DELETE FROM observations WHERE book=?", (key,))
            for lo,hi,note,carry,day in b["spans"]:
                scope = set(range(lo,hi+1))
                if scope <= done:
                    continue
                require(not scope.intersection(cur), f"{key} {lo}-{hi} 已有部分进度，先拆开区间复核")
                args = SimpleNamespace(command="record",book=key,start=lo,end=hi,day=day,
                    note=note,carry=carry,source=f'{b["rel"]}（{day}，逐章来源见单本）')
                with contextlib.redirect_stdout(None):
                    shelf.save(db,args)
                inserted += len(scope)
        else:
            require(b["done"]==done and (obs[0] if obs else "")==b["片段"],
                    f"{key} 与书库不一致，检查后运行 sync")
    return inserted


def audit(folder, entries):
    import markdown
    from bs4 import BeautifulSoup
    html = BeautifulSoup(read(folder/"网文拆书合集.html"),"html.parser")
    merged = read(folder/"网文拆书合集.md")
    main = [b for b in entries if not b["candidate"]]
    require(len(html.select("article"))==len(main)+1,"HTML 篇数不符")
    for link in html.select('a[href^="#"]'):
        require(html.find(id=link["href"][1:]), "合集无效锚点 "+link["href"])
    for b in main:
        ident = "book-"+b["编号"]
        article = html.find(id=ident)
        t = read(b["path"]).strip()
        require(t in merged and article and html.select_one(f'nav a[href="#{ident}"]'),"合集缺少 "+ident)
        top = article.select_one("p.top")
        if top:
            top.decompose()
        src = BeautifulSoup(markdown.markdown(t,extensions=["sane_lists","tables"]),"html.parser")
        require(list(src.stripped_strings)==list(article.stripped_strings), f"HTML 正文不符 {ident}")
        for target in src.select("a[href]"):
            require(article.find("a",href=target["href"]), f"HTML 缺链接 {ident} {target['href']}")
    for b in entries:
        if b["candidate"]:
            require(("# 《"+b["书名"]+"》") not in merged,"候选书被合并")
    guide = read(folder/"导读.md").strip()
    for b in main:
        name = b["rel"].replace(" ","%20")
        guide = guide.replace("]("+name+")", "](#book-"+b["编号"]+")").replace("]("+name+"#", "](#")
    require(guide in merged, "导读尚未重新生成")
    people = folder/"写作经验库"
    for p in [folder/"拆书交接.md",folder/"导读.md", *people.glob("*.md")]:
        for href in re.findall(r"\]\(([^)]+)\)",read(p)):
            if href.startswith(("https://","http://","#")):
                continue
            target = p.parent / unquote(href.split("#")[0])
            require(target.is_file(),f"{p.name} 引用失效 {href}")
    if people.exists():
        index = read(people/"索引.md")
        for p in people.glob("[0-9]*.md"):
            require(p.name.replace(" ","%20") in index and "单本/" in read(p),p.name+" 缺索引或单本出处")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action",choices=["init","show","sync","build","check","find"])
    ap.add_argument("term",nargs="?",default="")
    ap.add_argument("--folder",type=Path,default=Path("拆书文档"))
    ap.add_argument("--root",type=Path,default=Path(".novel-breakdown"))
    a = ap.parse_args()
    folder = a.folder
    if a.action=="init":
        return initialize(folder)
    if a.action=="find":
        require(a.term.strip(), "请输入写作问题关键词")
        hits=[]
        for p in sorted((folder/"写作经验库").glob("[0-9]*.md")):
            for block in re.split(r"(?m)^## ",read(p))[1:]:
                if a.term in block or a.term in p.name:
                    hits.append((0 if a.term in block.splitlines()[0] else 1, p.name, block))
        for _,name,block in sorted(hits)[:3]:
            print(name,block.strip())
        print(f"命中 {len(hits)} 条，至多展示 3 条。")
        return
    entries = books(folder)
    if a.action=="build":
        from render import build
        return build(folder)
    if a.action=="show":
        for b in entries:
            if not a.term or a.term==b["编号"] or a.term in b["key"]:
                print(b["编号"],b["key"],b["热度"],shelf.compact(sorted(b["done"])),b["片段"],b["接读"])
        return
    hand = folder/"拆书交接.md"
    before = read(hand)
    require(before.count(START)==before.count(END)==1 and before.index(START)<before.index(END),"交接表标记缺失")
    after = before[:before.index(START)]+table(entries)+before[before.index(END)+len(END):]
    path = a.root/"shelf.sqlite3"
    if a.action=="sync":
        a.root.mkdir(parents=True,exist_ok=True)
        ignore = a.root/".gitignore"
        if not ignore.exists():
            ignore.write_text("shelf.sqlite3*\n",encoding="utf8")
        with contextlib.closing(sqlite3.connect(path)) as db,db:
            db.executescript(shelf.SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            count = reconcile(db,entries,True)
        if after != before:
            temp = hand.with_suffix(".md.new")
            with temp.open("x",encoding="utf8") as f:
                f.write(after)
            temp.replace(hand)
        print(f"新登记整章 {count}，含已核实的感言等独立章。未导入小说原文。")
    else:
        require(before==after,"交接表不同步")
        require(path.is_file(),"本地书库未建，核对索引再 sync")
        with contextlib.closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            reconcile(db,entries,False)
        audit(folder,entries)
        print("单本、索引、进度、交接、两种合集和本地引用核对通过。未验证网页实时可达性。")
    n = sum(not b["candidate"] for b in entries)
    print(f"主库 {n} 本，候选 {len(entries)-n} 本。")


if __name__=="__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError, ImportError) as err:
        sys.exit(f"核对失败：{err}")
