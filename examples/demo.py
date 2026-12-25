"""Run an offline demonstration with synthetic metadata in a new directory."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="演示用新目录，已存在则停止")
    target = parser.parse_args().destination.resolve()
    here = Path(__file__).resolve().parent
    cli = here.parent / "scripts" / "library.py"

    def run(*args):
        subprocess.run([sys.executable, "-B", "-X", "utf8", str(cli), *args],
                       cwd=target, check=True)

    if target.exists():
        parser.error("请指定尚不存在的演示目录")
    target.mkdir(parents=True)
    run("init")
    folder = target / "拆书文档"
    entry = json.loads((here / "entry.json").read_text(encoding="utf8"))
    (folder / "阅读索引.json").write_text(
        json.dumps([entry], ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    shutil.copyfile(here / "note.md", folder / "单本" / "01 山口来信.md")
    link = "[《山口来信》](单本/01%20山口来信.md)"
    (folder / "导读.md").write_text(
        f"# 拆书演示\n\n{link} 第 1 至 2 章，读者何时看出时间有误？\n",
        encoding="utf8")
    topics = folder / "写作经验库"
    (topics / "索引.md").write_text(
        "# 主题\n\n[铺垫](01%20铺垫.md)\n", encoding="utf8")
    (topics / "01 铺垫.md").write_text(
        "# 铺垫\n\n## 两处日期\n\n先给出第一处日期，留到后文再检验。"
        "[虚构示例](../单本/01%20山口来信.md)\n", encoding="utf8")
    run("sync")
    run("build")
    run("check")
    run("find", "日期")
    print(folder / "网文拆书合集.html")


if __name__ == "__main__":
    main()
