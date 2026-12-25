"""Read local novel files by section without unpacking archives to disk."""
import argparse
import codecs
import posixpath
import re
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

MAX = 96 * 1024 * 1024
NUMBER = r"[\d零〇○一二三四五六七八九十百千萬万两兩廿卅壹贰叁肆伍陆柒捌玖拾佰仟]+"
HEAD = re.compile(
    rf"^(?:#{{1,6}}\s*)?[【\[（(]?\s*(?:第\s*{NUMBER}\s*[章回节節话話集篇]"
    r"|chapter\s+(?:\d+|[ivxlcdm]+)\b|(?:楔子|序章|终章|終章|尾声|尾聲|番外)(?:$|[\d\s：:（(一二三四五六七八九十]))",
    re.I,
)


def decode(data, encoding=None):
    if encoding:
        return data.decode(encoding)
    if data.startswith((codecs.BOM_UTF16_BE, codecs.BOM_UTF16_LE)):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("gb18030")


class Prose(HTMLParser):
    ignore = {"script", "style", "head", "nav", "svg", "noscript", "template", "rt"}
    breaks = {"p", "div", "br", "li", "section", "article", "hr", "tr",
              "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote"}

    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.ignore:
            self.hidden += 1
        elif not self.hidden and tag in self.breaks:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.ignore:
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden and tag in self.breaks:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def html_text(s):
    parser = Prose()
    parser.feed(s)
    parser.close()
    return "".join(parser.parts)


def documents(path, encoding):
    kind = path.suffix.lower()
    if path.stat().st_size > MAX:
        raise ValueError("文件过大，请分卷读取")
    if kind in {".txt", ".md", ".html", ".htm", ".xhtml"}:
        if zipfile.is_zipfile(path):
            raise ValueError("文件实际是压缩包，请核对格式")
        s = decode(path.read_bytes(), encoding)
        if "\x00" in s:
            raise ValueError("含空字节，检查文件类型或用 --encoding 指定编码")
        markup = re.match(r"\s*<(?:!doctype\s+html|html|head|body)\b", s, re.I)
        if markup and kind in {".txt", ".md"}:
            raise ValueError("正文链接返回了网页，请检查是否为提示页")
        yield path.name, html_text(s) if kind.endswith(("htm", "html")) else s
        return
    if kind not in {".docx", ".epub"}:
        raise ValueError("可读取 TXT、Markdown、HTML、EPUB 或 DOCX")
    with zipfile.ZipFile(path) as z:
        remaining = MAX

        def get(name):
            nonlocal remaining
            info = z.getinfo(name)
            if info.file_size > remaining or info.flag_bits & 1:
                raise ValueError("文件加密或正文解压量过大，需换版本或分卷")
            remaining -= info.file_size
            return z.read(info)

        def xml(name):
            data = get(name)
            if b"<!ENTITY" in data.upper():
                raise ValueError("不支持含实体声明的 XML")
            return ET.fromstring(data)

        if kind == ".docx":
            doc = xml("word/document.xml")
            yield path.name, "\n".join("".join(t.text or "" for t in p.iterfind(".//{*}t"))
                                       for p in doc.iterfind(".//{*}p"))
            return
        container = xml("META-INF/container.xml")
        rootfile = container.find(".//{*}rootfile")
        if rootfile is None:
            raise ValueError("缺少 EPUB 书目")
        opf = rootfile.attrib["full-path"]
        package = xml(opf)
        items = {i.attrib["id"]: i.attrib for i in package.findall(".//{*}manifest/{*}item")}
        for ref in package.findall(".//{*}spine/{*}itemref"):
            item = items[ref.attrib["idref"]]
            if "nav" in item.get("properties", "").split():
                continue
            if item.get("media-type", "") not in {"application/xhtml+xml", "text/html"}:
                print("未解析的书脊项", item["href"], file=sys.stderr)
                continue
            href = urlsplit(item["href"])
            if href.scheme or href.netloc:
                raise ValueError("书脊含外链，无法作为本地正文读取")
            name = posixpath.normpath(posixpath.join(posixpath.dirname(opf), unquote(href.path)))
            yield name, html_text(decode(get(name), encoding))


def sections(path, encoding, pattern):
    docs = []
    for name, s in documents(path, encoding):
        s = "\n".join(line.strip() for line in s.splitlines() if line.strip())
        if s:
            docs.append((name, s))
    if not docs:
        raise ValueError("没有读到可用文本，请核查图片版、加密或空文件")
    lines = "\n".join(s for _, s in docs).split("\n")
    starts = [i for i, line in enumerate(lines) if len(line) <= 100 and pattern.match(line)]
    if not starts:
        print("未识别章标题，按文件或 EPUB 书脊分段。", file=sys.stderr)
        return docs
    result = []
    if starts[0]:
        result.append(("首个标题之前", "\n".join(lines[:starts[0]])))
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        result.append((lines[start], "\n".join(lines[start+1:end])))
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    ap.add_argument("--encoding", help="如 big5、gb18030、utf-16-le")
    ap.add_argument("--heading", help="自定义标题正则，从行首匹配")
    ap.add_argument("--start", type=int, default=1, help="目录起始段号")
    ap.add_argument("--count", type=int, default=40, help="目录显示条数")
    ap.add_argument("--find", help="按标题文字过滤目录")
    ap.add_argument("--read", type=int, help="读取目录中的段号，段号与原书章号可能不同")
    ap.add_argument("--through", type=int, help="连续读取到此段号（含），仍受总字符数限制")
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--limit", type=int, default=4500, help="每次读取的字符数")
    a = ap.parse_args()
    if min(a.start, a.count, a.limit) < 1 or a.offset < 0:
        ap.error("起始段号、条数、长度须为正数，偏移不能为负")
    if a.read is None and (a.through is not None or a.offset):
        ap.error("--through 和 --offset 需要同时指定 --read")
    try:
        parts = sections(a.file, a.encoding, re.compile(a.heading) if a.heading else HEAD)
    except (OSError, ValueError, LookupError, RuntimeError, zipfile.BadZipFile, ET.ParseError, re.error) as e:
        ap.error(f"读取失败，请检查版本、格式或编码。{e}")
    if a.read is None:
        print(f"共 {len(parts)} 段（含可能的目录和前言）\n段号\t正文字数含标点换行\t标题或来源")
        left = a.count
        for i, (title, body) in enumerate(parts, 1):
            if i < a.start or (a.find and a.find not in title):
                continue
            print(f"{i}\t{len(body)}\t{title}", " [短段，核查]" if len(body) < 150 else "")
            left -= 1
            if not left:
                break
        return
    last = a.read if a.through is None else a.through
    if not 1 <= a.read <= last <= len(parts):
        ap.error("段号越界")
    remaining = a.limit
    for i in range(a.read, last + 1):
        title, body = parts[i-1]
        start = a.offset if i == a.read else 0
        if start > len(body):
            ap.error("偏移越界")
        end = min(start + remaining, len(body))
        print(f"段 {i} | {title} | [{start},{end}) / {len(body)}")
        print(body[start:end])
        remaining -= end - start
        if end < len(body) or (not remaining and i < last):
            index, offset = (i, end) if end < len(body) else (i+1, 0)
            print(f"续读用 --read {index} --offset {offset} --through {last}")
            return
    print("所选段落结束")


if __name__ == "__main__":
    main()
