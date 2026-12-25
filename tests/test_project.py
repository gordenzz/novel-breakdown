"""Black-box checks using temporary, synthetic archives and no network."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


class ProjectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.folder = self.work / "拆书文档"
        self.key = "虚构示例@测试@初版"

    def cli(self, name, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / name), *args],
            cwd=self.work, encoding="utf8", capture_output=True, timeout=25)
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        return proc.stdout if ok else proc.stderr

    def shelf(self, *args, **kwargs):
        return self.cli("shelf.py", "--book", self.key, *args, **kwargs)

    def demo(self):
        self.cli("../examples/demo.py", "演示")
        self.work = self.work / "演示"
        self.folder = self.work / "拆书文档"

    def record(self, low, high, carry, ok=True):
        return self.shelf("record", "--start", str(low), "--end", str(high),
                          "--source", "fixture", "--note", "分析", "--carry", carry, ok=ok)

    def test_disjoint_reading_threads(self):
        self.record(11, 14, "第一条线")
        self.record(101, 102, "第二条线")
        early = self.shelf("status", "--start", "11")
        self.assertIn("15@0", early)
        self.assertIn("第一条线", early)
        self.assertNotIn("第二条线", early)
        self.assertIn("第二条线", self.shelf("status", "--start", "103"))
        self.assertNotIn("相邻批次", self.shelf("status", "--start", "55"))
        self.record(13, 25, "应拒绝", ok=False)
        self.assertIn("15@0", self.shelf("status", "--start", "11"))

    def test_partial_resume_and_replayed_ticket(self):
        (self.work / "book.txt").write_text("第一章 起\n甲乙丙丁戊\n", encoding="utf8")
        self.shelf("add", "book.txt")
        for expected in ("1@2", "1@4", "2@0"):
            result = self.shelf("next", "--limit", "2", "--end", "1")
            args = ("save", result.split()[-1], "--note", "批注", "--carry", "续读")
            self.shelf(*args)
            self.assertIn(expected, self.shelf("status"))
            self.shelf(*args, ok=False)
        self.assertIn("全部确认", self.shelf("next", "--end", "1"))

    def test_conflicting_import_rolls_back(self):
        self.shelf("add", self.write_book("第一章 题\n旧"), "--at", "2")
        self.shelf("add", self.write_book("第一章 起\n新\n第二章 题\n异文"), ok=False)
        self.assertIn("缺编号 1", self.shelf("next"))

    def write_book(self, text):
        path = self.work / "input.txt"
        path.write_text(text, encoding="utf8")
        return str(path)

    def test_prompt_page_is_not_plain_text(self):
        self.cli("read_book.py", self.write_book("<html><body>请登录</body></html>"), ok=False)

    def test_epub_spine_order(self):
        with zipfile.ZipFile(self.work / "demo.epub", "w") as z:
            z.writestr("META-INF/container.xml", '<container><rootfile full-path="content.opf"/></container>')
            z.writestr("content.opf", '<package><manifest>'
                       '<item id="a" href="a.html" media-type="text/html"/>'
                       '<item id="b" href="b.html" media-type="text/html"/>'
                       '</manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>')
            z.writestr("a.html", "<h1>第二章 后</h1><p>乙</p>")
            z.writestr("b.html", "<h1>第一章 先</h1><p>甲</p>")
        output = self.cli("read_book.py", "demo.epub")
        self.assertLess(output.index("第一章"), output.index("第二章"))

    def test_empty_workspace_and_no_overwrite(self):
        self.cli("library.py", "init")
        self.cli("library.py", "sync")
        self.cli("library.py", "build")
        self.cli("library.py", "check")
        original = self.folder / "导读.md"
        original.write_text("保留", encoding="utf8")
        self.cli("library.py", "init", ok=False)
        self.assertEqual(original.read_text("utf8"), "保留")

    def test_demo_sync_search_and_stale_output(self):
        self.demo()
        self.assertIn("山口来信", self.cli("library.py", "show", "01"))
        self.assertIn("新登记整章 0", self.cli("library.py", "sync"))
        self.assertIn("两处日期", self.cli("library.py", "find", "日期"))
        page = (self.folder / "网文拆书合集.html").read_text("utf8")
        self.assertIn('href="#book-01"', page)
        self.assertNotIn("{{BODY}}", page)
        self.assertIn("第 4 章仅见开头", (self.folder / "拆书交接.md").read_text("utf8"))
        note = self.folder / "单本" / "01 山口来信.md"
        with note.open("a", encoding="utf8") as out:
            out.write("\n新发现\n")
        self.cli("library.py", "check", ok=False)
        self.cli("library.py", "build")
        self.cli("library.py", "check")

    def test_candidate_kept_out_of_main_archive(self):
        self.demo()
        index = self.folder / "阅读索引.json"
        entries = json.loads(index.read_text("utf8"))
        candidate = dict(entries[0], 编号="候选01", 书名="候选书", 数据页="")
        index.write_text(json.dumps([*entries, candidate]), encoding="utf8")
        note = (self.folder / "单本" / "01 山口来信.md").read_text("utf8")
        (self.folder / "候选观察" / "观察.md").write_text(
            note.replace("山口来信", "候选书"), encoding="utf8")
        self.cli("library.py", "sync")
        self.cli("library.py", "build")
        self.cli("library.py", "check")
        self.assertNotIn("候选书", self.cli("shelf.py", "list"))
        self.assertNotIn("候选书", (self.folder / "网文拆书合集.md").read_text("utf8"))

    def test_index_overlap_does_not_overwrite_database(self):
        self.demo()
        index = self.folder / "阅读索引.json"
        entries = json.loads(index.read_text("utf8"))
        entries[0]["整章"].append(["2-3", "重复", "未完"])
        index.write_text(json.dumps(entries), encoding="utf8")
        self.cli("library.py", "sync", ok=False)
        db = sqlite3.connect(self.work / ".novel-breakdown" / "shelf.sqlite3")
        self.addCleanup(db.close)
        self.assertEqual(db.execute("SELECT n FROM progress ORDER BY n").fetchall(), [(1,), (2,)])


if __name__ == "__main__":
    unittest.main()
