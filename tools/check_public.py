"""Check files selected for commit. Report locations, never the matching text."""
import argparse
from pathlib import PurePosixPath
import re
import struct
import subprocess
import sys

PRIVATE = {".novel-breakdown", "拆书文档", "候选观察", "写作经验库", "单本", "正文", "审稿"}
TEXT = {".md", ".py", ".yaml", ".yml", ".json", ".toml", ".sh"}
SPECIAL = {".gitignore", ".gitattributes", "LICENSE", "requirements.txt"}
RULES = {
    "绝对个人路径": r"(?i)(?:[a-z]:[\\/](?:users|documents and settings)[\\/]|/(?:home|users)/)[^\\/\s]+",
    "个人邮箱": r"(?i)[\w.+-]+@(?!users\.noreply\.github\.com\b)[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}",
    "凭据或私钥": r"(?:gh[pours]_|github_pat_|sk-)[\w-]{18,}|-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "带认证信息的链接": r"https?://[^/\s]+:[^/\s]+@",
}


def plain_png(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    pos = 8
    while pos + 12 <= len(data):
        size, tag = struct.unpack_from(">I4s", data, pos)
        pos += size + 12
        if tag == b"IEND":
            return pos == len(data)
        if tag not in (b"IHDR", b"IDAT", b"sRGB", b"cHRM", b"pHYs", b"gAMA"):
            return False
    return False


def inspect(path, data):
    p = PurePosixPath(path)
    if PRIVATE.intersection(p.parts) or p.name.startswith(".env"):
        return ["私人目录或环境文件"]
    if path == "examples/preview.png":
        return [] if plain_png(data) else ["截图含额外元数据或格式异常"]
    if p.suffix.lower() not in TEXT and path not in SPECIAL:
        return ["未批准的文件类型"]
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return ["意外的二进制文件"]
    return [f"{i} 行 {label}" for i, line in enumerate(text.splitlines(), 1)
            for label, pattern in RULES.items() if re.search(pattern, line)]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--git", default="git", help="Git executable")
    args = ap.parse_args()

    def git(*params):
        return subprocess.check_output([args.git, *params])

    if git("rev-parse", "--show-prefix").strip():
        ap.error("请从仓库根目录运行")
    count = 0
    failed = False
    for entry in git("ls-files", "--stage", "-z").split(b"\0"):
        if not entry:
            continue
        flags, path = entry.split(b"\t", 1)
        mode, oid, stage = flags.split()
        name = path.decode("utf-8")
        if stage != b"0" or mode not in (b"100644", b"100755"):
            errors = ["未解决冲突或非普通文件"]
        else:
            errors = inspect(name, git("cat-file", "blob", oid.decode()))
        count += 1
        if errors:
            print(name, ", ".join(errors), file=sys.stderr)
            failed = True
    print(f"已检查 Git 索引中的 {count} 个文件。截图内容与授权范围仍需人工核对。")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
