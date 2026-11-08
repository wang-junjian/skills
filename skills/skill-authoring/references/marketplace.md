# Marketplace layout

## Repository shape

Naming the repository `skills` matches every major registry (`anthropics/skills`,
`google/skills`, `openai/skills`), so the path reads `skills/skills/<name>`. The
outer `skills` is the repo; the inner `skills/` is the container the CLI walks.

```
skills/                          repository root
├── .claude-plugin/
│   └── marketplace.json         hand-written: which skills ship as which plugin
├── index.json                   generated: search and display
├── skills/                      container the CLI scans, 3 levels deep
│   ├── skill-authoring/
│   │   ├── SKILL.md
│   │   └── references/
│   └── <name>/
│       ├── SKILL.md
│       ├── scripts/  references/  assets/  evals/
├── templates/
│   └── SKILL.template.md
├── tools/
│   ├── lint.py
│   ├── build_index.py
│   ├── new_skill.py
│   └── _frontmatter.py
├── README.md
└── LICENSE
```

Three files matter and each has exactly one owner:

| File | Owner | Regenerated |
|---|---|---|
| `SKILL.md` | the author | never |
| `marketplace.json` | the maintainer | when grouping changes |
| `index.json` | `tools/build_index.py` | every build |

## Commands

```
python3 tools/new_skill.py <name> --category <cat>   # scaffold
python3 tools/lint.py                                # check ./skills
python3 tools/lint.py --path ~/.workbuddy/skills     # check any library
python3 tools/build_index.py                         # regenerate index
python3 tools/build_index.py --check                 # CI gate
```

## CI

```yaml
name: skills
on: [push, pull_request]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python3 tools/lint.py --quiet
      - run: python3 tools/build_index.py --check
```

Two gates, both cheap: the contract holds, and the index is not stale.

## Migration order

Do not migrate everything at once. Move in this order and stop when the value
stops:

1. **Fix the fatal ones** — missing `name`/`description`, or a description over
   1024 characters. These cannot be published at all.
2. **Rewrite short descriptions** — anything under 150 characters usually
   describes the *what* and omits the *when*. This is the single highest-value
   fix, because it changes whether the skill runs.
3. **Add `license`** — required only for public distribution, but cheap and
   decided once.
4. **Split oversized bodies** — anything over 500 lines, into `references/`.
5. **Group into plugins** — 5–8 themes. Resist one-plugin-per-skill.

## Private material before publishing

A skill written for personal use tends to contain things a public reader should
not see:

- absolute home paths (`/Users/<you>/...`) — also a portability bug
- internal hostnames, private IPs, employee names in examples
- company-specific red lines and compliance word lists
- credentials pasted into a code sample

`lint.py` flags the first and the last two patterns. The rest needs a read.
Anything still worth keeping can be replaced with a placeholder and shipped
with `metadata.internal: true` instead.

## Versioning

Semantic, in `metadata.version`, inside each `SKILL.md`. Bump the minor when
the trigger surface changes (description, name), the patch when only the body
changes. The marketplace `metadata.version` tracks the catalog as a whole, not
individual skills.

## Distribution paths

| Channel | Command |
|---|---|
| Claude Code | `/plugin marketplace add <owner>/<repo>` then `/plugin install <plugin>@<name>` |
| skills CLI, any of 75+ agents | `npx skills add <owner>/<repo>` |
| Local use | symlink `skills/<name>` into `~/.workbuddy/skills/` |
