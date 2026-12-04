"""会话映射表：本地持久化，占位符 → 原值的唯一还原凭据。

安全要求：
  * 目录权限 0700、映射表权限 0600
  * 位置在 ~/.doc-desensitizer/ ，绝不随文档一起上传
  * 编号作用域为「一次任务」，同批文档共享编号，保证跨文档引用一致
"""
from __future__ import annotations

import os
import re
import time
import uuid

from common import SESSION_DIR, dump_json, load_json


def render_template(template, n):
    """把 '[[ORG_{n:02d}]]' 渲染成 '[[ORG_01]]'。"""
    try:
        return template.format(n=n)
    except Exception:
        return template.replace("{n:02d}", "%02d" % n).replace("{n}", str(n))


_PH_PREFIX = re.compile(r"^[\[\u3010\u3008\u300a]+\s*([A-Za-z]+(?:_[A-Za-z]+)*)")


def placeholder_prefix(placeholder):
    """从占位符里取出类型前缀：'[[CARD_01]]' → 'CARD'、'[[BANK_CARD_01]]' → 'BANK_CARD'。

    还原时只能看到正文里的占位符，看不到规则原本的 type，
    所以查表键必须以占位符前缀为准，否则 type 与前缀不一致的规则无法还原。

    注意 `(?:_[A-Za-z]+)*` 这一段：下划线后必须跟字母才算前缀的一部分，
    否则 'ORG_01' 会被误判成前缀 'ORG_01'。编号是纯数字，天然被排除在外。
    """
    m = _PH_PREFIX.match(placeholder or "")
    return m.group(1).upper() if m else None


class Session(object):
    def __init__(self, session_id, mapping=None):
        self.id = session_id
        self.dir = os.path.join(SESSION_DIR, session_id)
        self.mapping = mapping or {
            "session_id": session_id,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "counters": {},
            "entities": {},
            "reverse": {},
            "files": [],
        }

    @classmethod
    def create(cls, session_id=None):
        sid = session_id or (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6])
        s = cls(sid)
        os.makedirs(s.dir, exist_ok=True)
        try:
            os.chmod(s.dir, 0o700)
        except OSError:
            pass
        return s

    @classmethod
    def load(cls, session_id):
        path = os.path.join(SESSION_DIR, session_id, "mapping.json")
        if not os.path.exists(path):
            raise FileNotFoundError("会话不存在或映射表已被清理：" + session_id)
        return cls(session_id, load_json(path))

    def ensure(self, etype, canonical, template, display=None):
        """取该实体在本次会话中的占位符；没有就新建一个编号。

        canonical 是归一化主键（保证同一实体共用编号）。
        display   是还原时的实际写法：正则类传命中原文（保留 1,250万元 这类格式），
                  词典类留空即用主词（把「数字化平台」统一回正式名）。
        """
        table = self.mapping["entities"].setdefault(etype, {})
        rec = table.get(canonical)
        if rec is not None:
            rec["occurrences"] = rec.get("occurrences", 0) + 1
            return rec["placeholder"]
        n = int(self.mapping["counters"].get(etype, 0)) + 1
        self.mapping["counters"][etype] = n
        ph = render_template(template, n)
        value = display if display is not None else canonical
        table[canonical] = {"placeholder": ph, "occurrences": 1, "restore_as": value}
        rec = {
            "type": etype,
            "value": value,
            "normalized": canonical,
            "placeholder": ph,
        }
        # 主键 = 正文里实际出现的占位符前缀（还原时据此查表）；
        # 另存一份 type 别名，兼容旧会话与按类型检索。
        prefix = placeholder_prefix(ph) or etype
        self.mapping["reverse"]["%s:%d" % (prefix, n)] = rec
        self.mapping["reverse"]["%s:%d" % (etype, n)] = rec
        return ph

    def lookup(self, etype, num):
        num = int(num)
        rec = self.mapping["reverse"].get("%s:%d" % (etype, num))
        if rec is not None:
            return rec
        # 兜底：兼容修复前生成的旧会话（键写的是规则 type，如 BANK_CARD:1），
        # 改按占位符前缀 + 编号匹配。
        want = etype.upper()
        for r in self.mapping["reverse"].values():
            ph = (r.get("placeholder") or "").rstrip("]】〉》")
            if placeholder_prefix(ph) != want:
                continue
            tail = re.search(r"0*(\d{1,4})(?:\|[^|\]]*)?$", ph)
            if tail and int(tail.group(1)) == num:
                return r
        return None

    def note_file(self, path, hits, out_path=None):
        self.mapping.setdefault("files", []).append(
            {"input": os.path.abspath(path), "output": out_path, "hits": hits}
        )

    def save(self):
        os.makedirs(self.dir, exist_ok=True)
        self.mapping["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        path = os.path.join(self.dir, "mapping.json")
        dump_json(self.mapping, path)
        try:
            os.chmod(self.dir, 0o700)
            os.chmod(path, 0o600)
        except OSError:
            pass
        return path

    # ── 查询 ──────────────────────────────────────────
    def stats(self):
        return {t: len(v) for t, v in sorted(self.mapping["entities"].items())}

    def describe(self):
        lines = []
        for etype, table in sorted(self.mapping["entities"].items()):
            lines.append("  [%s] %d 个实体" % (etype, len(table)))
            for canonical, rec in sorted(table.items(), key=lambda kv: kv[1]["placeholder"]):
                shown = canonical
                if len(shown) > 34:
                    shown = shown[:31] + "..."
                lines.append("    %-18s ← %s  (x%d)" % (rec["placeholder"], shown, rec.get("occurrences", 0)))
        return "\n".join(lines)


def list_sessions():
    if not os.path.isdir(SESSION_DIR):
        return []
    out = []
    for name in sorted(os.listdir(SESSION_DIR)):
        p = os.path.join(SESSION_DIR, name, "mapping.json")
        if os.path.exists(p):
            try:
                m = load_json(p)
            except Exception:
                continue
            out.append(
                {
                    "id": name,
                    "created_at": m.get("created_at"),
                    "updated_at": m.get("updated_at"),
                    "entities": sum(len(v) for v in m.get("entities", {}).values()),
                    "files": len(m.get("files", [])),
                }
            )
    return out
