# Agent Skills

[中文](README.zh-CN.md) · English

A personal collection of Agent Skills, packaged as an installable marketplace
and built on one rule: **a skill is a folder with a `SKILL.md`, and everything
else is packaging.**

The format is shared across Claude Code, Codex, Cursor, Gemini CLI and 75+ other
agents via the [Agent Skills specification](https://agentskills.io/specification).
Write once, install anywhere.

## Install

```bash
# any agent supported by the open skills CLI
npx skills add wang-junjian/skills

# Claude Code
/plugin marketplace add wang-junjian/skills
/plugin install skill-authoring@wang-junjian-skills
# replace skill-authoring with any skill name from the table below

# local development
ln -s "$PWD/skills/skill-authoring" ~/.workbuddy/skills/skill-authoring
```

## Skills

| Skill | What it does |
|---|---|
| [`ai-daily-news`](skills/ai-daily-news/SKILL.md) | Daily AI news as a zero-dependency, offline single-file HTML page of categorized cards |
| [`ai-research-doc`](skills/ai-research-doc/SKILL.md) | Research, retrospectives and paper notes as a pixel-consistent, zero-dependency single-file HTML with enforced SVG charts |
| [`ai-weekly`](skills/ai-weekly/SKILL.md) | Weekly AI industry digest with nine themes, a fixed Markdown template and optional PDF cover |
| [`doc-desensitizer`](skills/doc-desensitizer/SKILL.md) | Local-only sanitize / scan / rehydrate gateway before sharing internal docs with external agents |
| [`hifi-prototype-to-source`](skills/hifi-prototype-to-source/SKILL.md) | Restore a dist-only high-fidelity prototype into maintainable framework source, converging pixel-perfect via compare loops (Vue 3 / React presets) |
| [`md-to-html-series`](skills/md-to-html-series/SKILL.md) | Turn a set of Markdown documents into a zero-dependency, light single-file HTML series: static Mermaid SVG, zoomable diagrams, optional navigation index |
| [`okf-knowledge-base`](skills/okf-knowledge-base/SKILL.md) | Generate OKF v0.2 knowledge bundles from a codebase; validate links and render an offline knowledge graph |
| [`open-source-ai-researcher`](skills/open-source-ai-researcher/SKILL.md) | Turn a GitHub URL into a structured project record (positioning, use cases, dependencies, license) |
| [`skill-authoring`](skills/skill-authoring/SKILL.md) | Author, lint and publish Agent Skills; set up a marketplace; fix a skill that never triggers |
| [`web-demo-video`](skills/web-demo-video/SKILL.md) | Headless, reproducible UI demo recordings with optional Chinese narration and subtitles |

Some skills carry optional runtime dependencies (`playwright`, `pyyaml`,
`reportlab`, `pypdf`). Each `SKILL.md` states its own requirements; the skill
folders themselves ship no `node_modules` or generated artefacts.

The full machine-readable list is in [`index.json`](index.json), regenerated on
every build.

## The method

Five registries were compared — [anthropics](https://github.com/anthropics/skills),
[google](https://github.com/google/skills), [openai](https://github.com/openai/skills),
[MiniMax](https://github.com/MiniMax-AI/skills),
[vercel-labs](https://github.com/vercel-labs/agent-skills) — and only one layer
is genuinely shared:

| Layer | File | Read by |
|---|---|---|
| Skill | `SKILL.md` frontmatter: `name`, `description` | all five |
| Package | `.claude-plugin/marketplace.json` | Claude Code family |
| Index | `index.json` / `skills.sh.json` | each registry's own site |

Everything below follows from that: get `name` and `description` right and the
skill is portable; get them wrong and no manifest helps.

The six-step authoring loop — decide, write the description, budget the body,
prove it triggers, package, keep it honest — is documented inside
[`skill-authoring`](skills/skill-authoring/SKILL.md).

## Tools

Zero dependencies, Python 3 standard library only.

```bash
python3 tools/lint.py                  # spec compliance for ./skills
python3 tools/lint.py --path <dir>     # same checks on any skill library
python3 tools/new_skill.py my-skill --category research
python3 tools/build_index.py           # regenerate index.json
python3 tools/build_index.py --check   # CI gate: fail when stale
```

`lint.py` enforces the published contract: name format and directory match,
description length and trigger words, body size, license presence, reference
integrity, plus portability (`/Users/...` paths) and secret patterns.

## Contributing

Not accepting outside pull requests. Fork it and make it yours — the tools and
the `skill-authoring` skill are the parts worth reusing.

## License

MIT. See [LICENSE](LICENSE).
