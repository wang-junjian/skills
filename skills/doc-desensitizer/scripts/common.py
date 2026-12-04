"""公共工具：路径常量、JSON 读写、文本拼接。"""
from __future__ import annotations

import json
import os
import sys

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(SKILL_ROOT, "config")
DICT_DIR = os.path.join(SKILL_ROOT, "dicts")
STORE_ROOT = os.path.expanduser("~/.doc-desensitizer")
SESSION_DIR = os.path.join(STORE_ROOT, "sessions")

TEXT_EXT = (".txt", ".md", ".markdown", ".csv", ".log", ".json", ".yaml", ".yml", ".html", ".htm")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def dump_json(obj, path, indent=2):
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)
    os.replace(tmp, path)


def apply_spans(text, spans):
    """把 [(start, end, replacement)] 施加到文本上，返回新文本。"""
    if not spans:
        return text
    out = []
    cursor = 0
    for s, e, rep in sorted(spans, key=lambda x: x[0]):
        if s < cursor:
            continue
        out.append(text[cursor:s])
        out.append(rep)
        cursor = e
    out.append(text[cursor:])
    return "".join(out)


def output_of(src, out_dir, suffix=".masked"):
    base = os.path.basename(src)
    root, ext = os.path.splitext(base)
    name = root + suffix + ext
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        return os.path.join(out_dir, name)
    return os.path.join(os.path.dirname(os.path.abspath(src)), name)


def eprint(*args, **kw):
    print(*args, file=sys.stderr, **kw)


def read_text(path):
    """尽力读取文本文件，兼容 gbk / utf-8-sig。"""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except (UnicodeDecodeError, LookupError):
            continue
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()
