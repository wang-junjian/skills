"""替换策略：占位符分配、金额保形分档、全遮。"""
from __future__ import annotations

import re

UNIT = {
    "十亿": 1e9,
    "亿元": 1e8,
    "亿": 1e8,
    "千万": 1e7,
    "百万元": 1e6,
    "百万": 1e6,
    "十万": 1e5,
    "万元": 1e4,
    "万": 1e4,
    "千元": 1e3,
    "千": 1e3,
    "元": 1.0,
}

AMOUNT_PARSE = re.compile(r"(\d[\d,\uff0c]*(?:\.\d+)?)\s*(十亿|亿元|亿|千万|百万元|百万|十万|万元|万|千元|千|元)")


def parse_amount(text):
    """把 '1,250万元' 解析成 12500000.0；解析不出返回 None。"""
    m = AMOUNT_PARSE.search(text)
    if not m:
        return None
    num = m.group(1).replace(",", "").replace("\uff0c", "")
    try:
        value = float(num)
    except ValueError:
        return None
    return value * UNIT.get(m.group(2), 1.0)


def canonical_amount(text):
    """金额的归一化主键：1,250万元 与 1250万 会得到同一个键。"""
    value = parse_amount(text)
    if value is None:
        return text
    if value == int(value):
        return "%d" % int(value)
    return ("%.4f" % value).rstrip("0").rstrip(".")


def band_of(text, bands, labels):
    """按阈值分档，返回形如 '千万级' 的标签。"""
    value = parse_amount(text)
    if value is None or not bands or len(labels) != len(bands) + 1:
        return None
    for i, b in enumerate(bands):
        if value < b:
            return labels[i]
    return labels[-1]


def with_band(placeholder, band):
    """[[AMOUNT_01]] + 千万级 → [[AMOUNT_01|千万级]]"""
    if not band:
        return placeholder
    if placeholder.endswith("]]"):
        return placeholder[:-2] + "|" + band + "]]"
    return placeholder + "|" + band


class Masker(object):
    """把 Hit 渲染成替换串，同时维护会话映射表。"""

    def __init__(self, session):
        self.session = session
        self.by_type = {}

    def render(self, hit):
        rule = hit.rule
        if rule is None:
            return hit.text
        self.by_type[hit.type] = self.by_type.get(hit.type, 0) + 1
        masking = rule["masking"]

        if masking == "full":
            return rule["full_mask"]

        if masking == "keep":
            return hit.text

        if masking == "band":
            key = canonical_amount(hit.text)
            band = band_of(hit.text, rule.get("bands"), rule.get("band_labels"))
            ph = self.session.ensure(rule["type"], key, rule["placeholder"], display=hit.text)
            return with_band(ph, band)

        # 正则类记住原文写法（1,250万元 / 2026年3月15日），词典类统一回主词。
        display = hit.text if rule.get("regex") is not None else None
        return self.session.ensure(rule["type"], hit.canonical, rule["placeholder"], display=display)
