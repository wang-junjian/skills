#!/usr/bin/env python3
"""Lint Agent Skills against the public contract shared by the major registries.

Every rule below traces back to either the Agent Skills spec
(https://agentskills.io/specification) or an observed convention in
anthropics/skills, google/skills, openai/skills, MiniMax-AI/skills and
vercel-labs/agent-skills.

Usage:
    python3 tools/lint.py                      # lint ./skills
    python3 tools/lint.py --path ~/.workbuddy/skills
    python3 tools/lint.py --json
    python3 tools/lint.py --no-require-license

Exit codes: 0 clean, 1 errors found, 2 nothing to lint.
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _frontmatter as fm  # noqa: E402

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
RESERVED = ("claude", "anthropic")
WHEN_SIGNALS = (
    "use when", "use this", "use for", "use it when", "when the user",
    "when working", "when handling", "when asked", "trigger", "invoke",
    "适用于", "用于", "当用户", "当需要", "使用时", "使用场景",
    "触发", "何时", "遇到",
)
REF_RE = re.compile(r"(?<![\w./-])((?:references|scripts|assets|evals)/[\w./-]+\.\w{1,6})")
ABS_PATH_RE = re.compile(r"(?<![\w.])/(?:Users|home)/[A-Za-z0-9._-]+")
SECRET_RES = (
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}"), "OpenAI-style API key"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"), "GitHub token"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key"),
    (re.compile(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"), "private IP"),
)

RULES = {
    "E001": "SKILL.md is missing",
    "E002": "no YAML frontmatter",
    "E003": "`name` is missing",
    "E004": "`name` breaks the naming rule",
    "E005": "`name` does not match the directory name",
    "E006": "`name` uses a reserved word",
    "E007": "`description` is missing",
    "E008": "`description` exceeds 1024 characters",
    "E009": "`license` is missing",
    "E010": "referenced file does not exist",
    "E011": "skill directory nests deeper than 3 levels",
    "E012": "`description` matches nothing that triggers it",
    "E013": "hardcoded absolute home path",
    "E014": "possible secret in SKILL.md",
    "W020": "`description` shorter than 150 characters",
    "W021": "SKILL.md body over 500 lines",
    "W022": "body over 800 lines",
    "W023": "`metadata.version` missing",
}


def find_skills(root):
    """Yield (skill_dir, skill_name, depth_under_root)."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith((".", "__")))
        if "SKILL.md" in filenames and os.path.abspath(dirpath) != os.path.abspath(root):
            rel = os.path.relpath(dirpath, root)
            found.append((dirpath, os.path.basename(dirpath), rel.count(os.sep) + 1))
    return found


def lint_one(skill_dir, skill_name, depth, require_license):
    out = []

    def add(rule, detail=""):
        out.append({"rule": rule, "level": "error" if rule[0] == "E" else "warning",
                    "message": RULES[rule], "detail": detail})

    if depth > 3:
        add("E011", f"depth={depth}")

    path = os.path.join(skill_dir, "SKILL.md")
    if not os.path.isfile(path):
        add("E001")
        return out
    try:
        text = open(path, encoding="utf-8").read()
    except UnicodeDecodeError as exc:
        add("E002", f"not valid utf-8: {exc}")
        return out

    meta, body, err = fm.split(text)
    if err:
        add("E002", err)
        return out

    name = str(meta.get("name", "") or "").strip()
    desc = fm.as_text(meta.get("description", "")).strip()

    if not name:
        add("E003")
    else:
        if not (1 <= len(name) <= 64) or not NAME_RE.match(name):
            add("E004", f"name={name!r} len={len(name)}")
        if name != skill_name:
            add("E005", f"name={name!r} dir={skill_name!r}")
        for word in RESERVED:
            if word in name:
                add("E006", f"contains {word!r}")

    if not desc:
        add("E007")
    else:
        if len(desc) > 1024:
            add("E008", f"{len(desc)} chars")
        if len(desc) < 150:
            add("W020", f"{len(desc)} chars")
        low = desc.lower()
        if not any(sig in low for sig in WHEN_SIGNALS):
            add("E012", "add a 'Use when…' clause with real trigger words")

    if require_license and not meta.get("license"):
        add("E009")

    version = meta.get("version")
    if isinstance(meta.get("metadata"), dict):
        version = meta["metadata"].get("version", version)
    if not version:
        add("W023")

    lines = body.count("\n") + 1
    if lines > 800:
        add("W022", f"{lines} lines")
    elif lines > 500:
        add("W021", f"{lines} lines")

    for ref in sorted(set(REF_RE.findall(body))):
        if not os.path.exists(os.path.join(skill_dir, ref)):
            add("E010", ref)

    for m in ABS_PATH_RE.finditer(body):
        add("E013", m.group(0))
        break

    for pattern, label in SECRET_RES:
        if pattern.search(body):
            add("E014", label)

    return out


def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(description="Lint Agent Skills.")
    ap.add_argument("--path", default=os.path.join(here, "skills"),
                    help="directory containing skill folders")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--no-require-license", action="store_true",
                    help="skip E009, for private or not-yet-published skills")
    ap.add_argument("--quiet", action="store_true", help="only print the summary")
    args = ap.parse_args()

    root = os.path.abspath(os.path.expanduser(args.path))
    if not os.path.isdir(root):
        print(f"not a directory: {root}", file=sys.stderr)
        return 2

    skills = find_skills(root)
    if not skills:
        print(f"no SKILL.md found under {root}", file=sys.stderr)
        return 2

    report, errors, warnings = [], 0, 0
    for skill_dir, skill_name, depth in skills:
        issues = lint_one(skill_dir, skill_name, depth, not args.no_require_license)
        errors += sum(1 for i in issues if i["level"] == "error")
        warnings += sum(1 for i in issues if i["level"] == "warning")
        report.append({"skill": skill_name,
                       "path": os.path.relpath(skill_dir, root),
                       "issues": issues})

    if args.json:
        print(json.dumps({"root": root, "skills": len(skills), "errors": errors,
                          "warnings": warnings, "report": report},
                         ensure_ascii=False, indent=2))
        return 0 if errors == 0 else 1

    for entry in report:
        issues = entry["issues"]
        if not issues:
            if not args.quiet:
                print(f"  ok    {entry['skill']}")
            continue
        if not args.quiet:
            print(f"\n  {entry['skill']}  ({entry['path']})")
        for i in issues:
            if args.quiet and i["level"] != "error":
                continue
            mark = "FAIL" if i["level"] == "error" else "warn"
            detail = f"  {i['detail']}" if i["detail"] else ""
            print(f"    {mark}  {i['rule']}  {i['message']}{detail}")

    print(f"\n{len(skills)} skills scanned under {root}")
    print(f"{errors} error(s), {warnings} warning(s)")
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
