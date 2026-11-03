#!/usr/bin/env python3
"""Scaffold a new skill folder with a valid SKILL.md.

Usage:
    python3 tools/new_skill.py my-skill --category research \
        --description "Does X. Use when the user mentions Y or Z."

Writes skills/<category>/<name>/SKILL.md and prints the next three steps.
"""

import argparse
import os
import sys

TEMPLATE = """---
name: {name}
description: {description}
license: {license}
metadata:
  version: "0.1.0"
  author: {author}
---

# {title}

One sentence on the outcome this skill produces.

## When to use

- Situation A where this applies
- Situation B where this applies

## Steps

1. Do the first thing.
2. Do the second thing.

## Output format

Describe the exact shape of the result, or drop this section if the skill
produces no fixed artifact.

## Reference

- [Field notes](references/notes.md) — read when the situation is unusual
"""


def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(description="Scaffold a new skill.")
    ap.add_argument("name", help="skill name, lowercase-hyphenated")
    ap.add_argument("--root", default=here)
    ap.add_argument("--category", default="", help="optional one-level grouping folder")
    ap.add_argument("--description", default="", help="fill this in; lint will complain if vague")
    ap.add_argument("--license", default="MIT")
    ap.add_argument("--author", default="wang-junjian")
    args = ap.parse_args()

    name = args.name.strip()
    if not name or name != name.lower() or " " in name or name.startswith("-"):
        print("name must be lowercase, hyphen-separated, no leading hyphen", file=sys.stderr)
        return 2

    skill_dir = os.path.join(args.root, "skills", args.category, name) if args.category \
        else os.path.join(args.root, "skills", name)
    if os.path.exists(os.path.join(skill_dir, "SKILL.md")):
        print(f"already exists: {skill_dir}", file=sys.stderr)
        return 2
    os.makedirs(os.path.join(skill_dir, "references"), exist_ok=True)

    desc = args.description or ("TODO: what this skill does, then 'Use when the user mentions ...' "
                                "with the words a real person would actually type.")
    title = " ".join(w.capitalize() for w in name.split("-"))
    body = TEMPLATE.format(name=name, description=desc, license=args.license,
                           author=args.author, title=title)
    open(os.path.join(skill_dir, "SKILL.md"), "w", encoding="utf-8").write(body)
    open(os.path.join(skill_dir, "references", "notes.md"), "w", encoding="utf-8").write(
        "# Field notes\n\nDelete this file or fill it with the detail that does not belong in SKILL.md.\n")

    print(f"created {skill_dir}")
    print("\nnext:")
    print("  1. rewrite `description` — it is the only field always in context")
    print("  2. python3 tools/lint.py")
    print("  3. python3 tools/build_index.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
