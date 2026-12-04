"""识别引擎：词典 + 正则，长匹配优先，白名单保护，结果不重叠。"""
from __future__ import annotations

import re

from rules import load_dictionary


class Hit(object):
    __slots__ = ("start", "end", "type", "text", "rule_id", "priority", "canonical", "rule")

    def __init__(self, start, end, etype, text, rule_id, priority, canonical=None, rule=None):
        self.start = start
        self.end = end
        self.type = etype
        self.text = text
        self.rule_id = rule_id
        self.priority = priority
        self.canonical = canonical if canonical is not None else text
        self.rule = rule

    @property
    def length(self):
        return self.end - self.start

    def __repr__(self):
        return "Hit(%d,%d,%s,%r)" % (self.start, self.end, self.type, self.text)


def compile_entities(profile):
    """把 profile.entities 编译成可执行规则（正则预编译、词典预建大正则）。"""
    rules = []
    for ent in profile.get("entities", []):
        if not ent.get("enabled", True):
            continue
        method = ent.get("method", "regex")
        etype = ent.get("type") or ent["id"].upper()
        rule = {
            "id": ent["id"],
            "type": etype,
            "priority": int(ent.get("priority", 0)),
            "masking": ent.get("masking", "placeholder"),
            "placeholder": ent.get("placeholder") or "[[%s_{n:02d}]]" % etype,
            "full_mask": ent.get("full_mask", "***"),
            "bands": ent.get("bands"),
            "band_labels": ent.get("band_labels"),
            "dict_re": None,
            "dict_map": {},
            "regex": None,
            "capture": int(ent.get("capture", 0)),
        }

        if "dictionary" in method:
            entries = load_dictionary(ent.get("source"))
            if entries:
                rule["dict_map"] = dict(entries)
                words = sorted(set(rule["dict_map"]), key=len, reverse=True)
                rule["dict_re"] = re.compile("|".join(re.escape(w) for w in words))

        if "regex" in method:
            try:
                rule["regex"] = re.compile(ent["pattern"])
            except re.error as exc:
                raise ValueError("profile %s 中规则 %s 的正则无法编译：%s" % (profile.get("profile"), ent["id"], exc))

        if rule["dict_re"] is not None or rule["regex"] is not None:
            rules.append(rule)

    rules.sort(key=lambda r: -r["priority"])
    return rules


def find_protected_spans(text, words):
    """白名单区间：这些区域内的匹配一律放弃，防止误伤。"""
    if not words:
        return []
    ordered = sorted(set(words), key=len, reverse=True)
    rx = re.compile("|".join(re.escape(w) for w in ordered))
    return [(m.start(), m.end()) for m in rx.finditer(text)]


def _overlaps(span, spans):
    s, e = span
    for ps, pe in spans:
        if s < pe and ps < e:
            return True
    return False


def find_hits(text, rules, protected_spans=()):
    """返回互不重叠的 Hit 列表：长匹配优先，其次优先级高者优先。"""
    raw = []
    for rule in rules:
        if rule["dict_re"] is not None:
            for m in rule["dict_re"].finditer(text):
                word = m.group(0)
                raw.append(
                    Hit(
                        m.start(),
                        m.end(),
                        rule["type"],
                        word,
                        rule["id"],
                        rule["priority"],
                        rule["dict_map"].get(word, word),
                        rule,
                    )
                )
        if rule["regex"] is not None:
            for m in rule["regex"].finditer(text):
                s, e = m.span(0)
                if rule["capture"]:
                    try:
                        s, e = m.span(rule["capture"])
                    except (IndexError, re.error):
                        s, e = m.span(0)
                if e <= s:
                    continue
                raw.append(
                    Hit(s, e, rule["type"], m.group(0), rule["id"], rule["priority"], m.group(0), rule)
                )

    if protected_spans:
        raw = [h for h in raw if not _overlaps((h.start, h.end), protected_spans)]

    raw.sort(key=lambda h: (h.start, -h.length, -h.priority))

    chosen = []
    last_end = -1
    for h in raw:
        if h.start < last_end:
            continue
        chosen.append(h)
        last_end = h.end
    return chosen
