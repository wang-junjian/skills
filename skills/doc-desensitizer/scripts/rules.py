"""profile 加载、extends 合并、词表读取。"""
from __future__ import annotations

import copy
import os

from common import CONFIG_DIR, SKILL_ROOT, load_json


def resolve_profile_path(name):
    if os.path.sep in name or name.endswith(".json"):
        if os.path.exists(name):
            return os.path.abspath(name)
    p = os.path.join(CONFIG_DIR, name + ".json")
    if os.path.exists(p):
        return p
    raise FileNotFoundError("找不到 profile：%s（已尝试 %s）" % (name, p))


def load_profile(name):
    cfg = load_json(resolve_profile_path(name))
    parent = cfg.get("extends")
    if parent:
        cfg = merge_profile(load_profile(parent), cfg)
    cfg["profile"] = name
    return cfg


def merge_profile(base, child):
    """子 profile 覆盖父 profile：entities 按 id 合并，其余字段浅覆盖。"""
    out = copy.deepcopy(base)
    if "description" in child:
        out["description"] = child["description"]

    by_id = {}
    order = []
    for e in out.get("entities", []):
        by_id[e["id"]] = e
        order.append(e["id"])
    for e in child.get("entities", []):
        if e["id"] not in by_id:
            order.append(e["id"])
        by_id[e["id"]] = e
    out["entities"] = [by_id[i] for i in order]

    for key in ("matching", "denylist", "session"):
        if key in child:
            if isinstance(child[key], dict) and isinstance(out.get(key), dict):
                merged = dict(out[key])
                merged.update(child[key])
                out[key] = merged
            else:
                out[key] = child[key]
    if "whitelist" in child:
        out["whitelist"] = child["whitelist"]
    return out


def read_lines(path):
    """读取词表文件中的有效行（去空、去注释）。"""
    if not path:
        return []
    if not os.path.isabs(path):
        path = os.path.join(SKILL_ROOT, path)
    if not os.path.exists(path):
        return []
    lines = []
    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            lines.append(line)
    return lines


def load_dictionary(path):
    """返回 [(写法, 主词)]，支持 `主词|别名1|别名2` 格式。"""
    entries = []
    for line in read_lines(path):
        parts = [x.strip() for x in line.split("|")]
        parts = [x for x in parts if x]
        if not parts:
            continue
        canonical = parts[0]
        for p in parts:
            entries.append((p, canonical))
    return entries


def load_wordlist(path):
    return read_lines(path)


def load_denylist(profile):
    dl = profile.get("denylist") or {}
    words = []
    if dl.get("words_file"):
        words.extend(read_lines(dl["words_file"]))
    words.extend(dl.get("extra_words") or [])
    seen = set()
    out = []
    for w in words:
        if w and w not in seen:
            seen.add(w)
            out.append(w)
    return out


def audit_profile(cfg):
    """静态检查规则配置，返回警告列表（只提示，不阻断）。

    重点抓两件会让「还原」失效的配置错误：
      1. 占位符前缀与 type 不一致 —— 还原时按前缀查表，不一致就查不到
      2. 两条规则共用同一前缀 —— 编号空间互相覆盖
    """
    from mapping import placeholder_prefix

    warns = []
    seen = {}
    for e in cfg.get("entities", []):
        if not e.get("enabled", True):
            continue
        eid = e.get("id", "?")
        etype = (e.get("type") or "").upper()
        prefix = placeholder_prefix(e.get("placeholder"))
        if prefix and etype and prefix != etype:
            warns.append(
                "规则 [%s] 的占位符前缀「%s」与 type「%s」不一致："
                "还原按前缀查表，字号会与 type 脱节（本版已兼容，但建议统一）" % (eid, prefix, etype)
            )
        if prefix:
            if prefix in seen and seen[prefix] != etype:
                warns.append(
                    "规则 [%s] 与规则 [%s] 共用占位符前缀「%s」，编号会互相覆盖" % (eid, seen[prefix], prefix)
                )
            seen[prefix] = etype
    return warns
