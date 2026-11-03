"""Minimal YAML-frontmatter reader for SKILL.md files.

Zero dependencies on purpose: the marketplace must lint on a bare python3
without PyYAML. It covers the subset the Agent Skills spec actually allows
(flat scalars, block scalars, one level of nesting for `metadata`).
"""

import re

_OPEN = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.S)
_KEY = re.compile(r"^([A-Za-z0-9_.-]+):\s*(.*)$")


def _unquote(v):
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def split(text):
    """Return (frontmatter_dict, body_markdown, error_or_None)."""
    m = _OPEN.match(text)
    if not m:
        return {}, text, "no YAML frontmatter block at top of file"
    raw, body = m.group(1), text[m.end():]
    data, order, current = {}, [], None
    lines = raw.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        indented = line[:1] in (" ", "\t")
        km = _KEY.match(line.strip())
        if not indented and km:
            key, val = km.group(1), km.group(2).strip()
            if val in ("|", "|-", "|+", ">", ">-", ">+"):
                joiner = " " if val.startswith(">") else "\n"
                block = []
                i += 1
                while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                    block.append(lines[i].strip())
                    i += 1
                data[key] = joiner.join(x for x in block if x).strip()
                order.append(key)
                continue
            data[key] = _unquote(val)
            order.append(key)
            current = key
            i += 1
            continue
        if indented and current and km:
            if not isinstance(data.get(current), dict):
                data[current] = {}
            data[current][km.group(1)] = _unquote(km.group(2).strip())
        i += 1
    return data, body, None


def as_text(value):
    """Flatten a frontmatter value to a single string for length checks."""
    if isinstance(value, dict):
        return " ".join(str(v) for v in value.values())
    return str(value)
