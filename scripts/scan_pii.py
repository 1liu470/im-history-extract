#!/usr/bin/env python3
"""脱敏自检：扫描身份标识与密钥残留。

用法:
    python scripts/scan_pii.py .                  # 扫描当前目录
    python scripts/scan_pii.py . --extra 张三 李四  # 追加自定义敏感词

退出码 0 = 干净，1 = 有命中。命中会打印 文件:行号 与原因。
"""
import argparse
import os
import re
import sys

# 已知公开常量，允许保留（微信 4.x Config.Cipher 的 XOR mask，从二进制逆出，非用户数据）
ALLOW_HEX = ("d2c7442458020000004889442450488b450048844c2448488944254048584c24",)

RULES = [
    ("Windows 用户路径", re.compile(r"[A-Za-z]:\\{1,2}Users\\{1,2}[A-Za-z0-9_.-]+")),
    ("MSYS 用户路径", re.compile(r"/(?:c|mnt/c)/Users/[A-Za-z0-9_.-]+")),
    ("wxid", re.compile(r"wxid_[0-9A-Za-z_-]{4,}")),
    ("群 ID", re.compile(r"\b\d{5,}@chatroom\b")),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("邮箱", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("年级", re.compile(r"\b\d{2}\s*级")),
    ("校名", re.compile(r"[\u4e00-\u9fa5]{2,6}(?:大学|学院)")),
    ("长 hex（密钥/盐）", re.compile(r"\b[0-9a-fA-F]{48,}\b")),
    ("QQ 号语境", re.compile(r"(?:QQ|qq)\s*[:：号]?\s*\d{5,11}")),
]

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
SKIP_EXT = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip", ".db", ".enc"}

# 校名规则的前缀停用词：命中「解析年级与学院」这类普通搭配不算 PII
STOP_PREFIX = set("与和的个该本这那某各同院系在是把被为对从到及或")


def _is_proper_noun(val: str) -> bool:
    if val.endswith(("大学", "学院")):
        return not (set(val[:-2]) & STOP_PREFIX)
    return True



def scan(path: str, extra: list[str]) -> int:
    extra_re = re.compile("|".join(re.escape(w) for w in extra)) if extra else None
    hits = 0
    files = 0
    for root, dirs, names in os.walk(path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in names:
            if os.path.splitext(name)[1].lower() in SKIP_EXT:
                continue
            fp = os.path.join(root, name)
            try:
                text = open(fp, encoding="utf-8", errors="replace").read()
            except OSError as e:
                print(f"!! 读不到 {fp}: {e}", file=sys.stderr)
                continue
            files += 1
            for i, line in enumerate(text.splitlines(), 1):
                for label, rx in RULES:
                    for m in rx.finditer(line):
                        val = m.group(0)
                        if any(val.startswith(a) or a.startswith(val) for a in ALLOW_HEX):
                            continue
                        if not _is_proper_noun(val):
                            continue
                        print(f"{fp}:{i}: [{label}] {val}")
                        hits += 1
                if extra_re:
                    m = extra_re.search(line)
                    if m:
                        print(f"{fp}:{i}: [自定义词] {m.group(0)}")
                        hits += 1
    print(f"\n扫描 {files} 个文件，命中 {hits} 处。")
    return 0 if hits == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--extra", nargs="*", default=[])
    a = ap.parse_args()
    return scan(a.path, a.extra)


if __name__ == "__main__":
    sys.exit(main())
