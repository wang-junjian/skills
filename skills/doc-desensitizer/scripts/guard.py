"""出口校验：上传前的最后一道闸门。

即使替换阶段做得再好，也必须假设有漏网之鱼 —— 页眉里的一句话、文档属性里
的公司名、被改扩展名的残留文件。这里对「即将上传的产物」做全量扫描，
命中红线词直接阻断。
"""
from __future__ import annotations

import os

from common import read_text
from docx_parts import iter_part_text


def extract_texts(path):
    """返回 [(部件名, 文本)]。docx 按部件拆开，其他文件整体返回。"""
    lower = path.lower()
    if lower.endswith(".docx"):
        try:
            return list(iter_part_text(path))
        except Exception as exc:
            return [("<读取失败: %s>" % exc, "")]
    if lower.endswith(".docm") or lower.endswith(".dotx"):
        try:
            return list(iter_part_text(path))
        except Exception:
            pass
    # 文本类：连同文件名一起当作扫描面
    return [(os.path.basename(path), read_text(path))]


def scan(path, words, window=20, include_filename=True):
    """扫描单个文件，返回命中列表。"""
    hits = []
    if not words:
        return hits

    if include_filename:
        name = os.path.basename(path)
        for w in words:
            if w in name:
                hits.append({"part": "<文件名>", "word": w, "context": name})

    for part, text in extract_texts(path):
        if not text:
            continue
        for w in words:
            cursor = 0
            while True:
                i = text.find(w, cursor)
                if i < 0:
                    break
                ctx = text[max(0, i - window): i + len(w) + window].replace("\n", " ").strip()
                hits.append({"part": part, "word": w, "context": ctx})
                cursor = i + len(w)
    return hits
