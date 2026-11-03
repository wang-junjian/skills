---
name: skill-authoring
description: Create, review, lint and publish Agent Skills — the SKILL.md format shared by Claude Code, Codex, Cursor, Gemini CLI and the open skills CLI. Use when writing a new skill, turning a repeated workflow into one, fixing a skill that never triggers, auditing a skill library against the spec, or setting up a personal marketplace with marketplace.json, index.json and a lint step. Trigger on: 创建技能、写 skill、技能不触发、技能合规检查、技能市场、marketplace、SKILL.md 规范.
license: MIT
metadata:
  version: "0.1.0"
  author: wang-junjian
---

# Skill authoring

A skill is a folder with a `SKILL.md`. Everything else — marketplaces, plugin
manifests, index files — is packaging around that folder. Get the folder right
and every ecosystem accepts it; get it wrong and no manifest can rescue it.

## The three layers, and which one is load-bearing

1. **The skill itself** — `SKILL.md` frontmatter: `name` and `description`.
   This is the only layer all five major registries agree on. Missing or
   malformed, the skill does not exist anywhere.
2. **The distribution package** — `.claude-plugin/marketplace.json`, which
   groups skills into installable plugins. Only the Claude Code family reads
   it; the `skills` CLI finds skills without it.
3. **The display index** — `index.json` or `skills.sh.json`, which power search
   and grouping on a website. Always generated, never hand-edited.

Never let layer 2 or 3 leak requirements into layer 1. A skill is portable;
packaging is not.

## Step 1 — decide whether this should be a skill at all

A skill packages a **judgement** about how a task should be done. Test it:

- **Repeated decision, stable answer** → skill. "Which fonts and spacing for a
  Chinese technical report" belongs here.
- **One-off task** → script, not a skill. If you will never do it twice, the
  skill is just a slower way to write a script.
- **Live external data** → MCP or a CLI, not a skill. Skills cannot fetch.
- **Knowledge the model already has** → nothing. Restating a manual wastes the
  context budget you will need elsewhere.

If two of the last three apply, stop.

## Step 2 — write the description before the body

`description` is the only field that sits in context permanently. It decides
whether the skill ever runs. Everything else is only read *after* it triggers.

Shape: **what it does + when to fire + when not to + the words a user types.**

- Aim for 150–600 characters. Under 150 there is no room for trigger words;
  over 1024 the upload validator rejects it outright.
- Write it slightly more eager than feels natural. Models under-trigger; they
  rarely over-trigger. Name the synonyms, file types, and Chinese terms a real
  person would type, not the ones you would.
- Add a negative clause when the skill is confusable with a sibling —
  `Don't use for configuring X` prevents the wrong skill winning.

Weak: `Helps with PDFs.`

Strong: `Extracts text and tables from PDF files, fills PDF forms, and merges
multiple PDFs. Use when working with PDF documents or when the user mentions
PDFs, forms, or document extraction.`

## Step 3 — budget the body

- `SKILL.md` under **500 lines**. Past that, the model spends its context on
  your skill instead of the task.
- Body holds only *how to do it*: ordered steps, decision points, output shape.
- Move detail out: `references/` for docs read on demand, `scripts/` for
  anything you would otherwise re-type, `assets/` for templates and fixtures.
- Reference files one level deep, by relative path, with a line saying **when**
  to read them. A reference without a trigger is a reference never read.
- When a skill covers several variants, branch at the reference level — one
  `aws.md`, one `gcp.md`, one `azure.md` — so only the relevant file loads.

Use the imperative. Explain *why* a rule exists rather than shouting MUST; a
model that understands the reason generalizes to the case you did not write.

## Step 4 — prove it triggers and helps

1. Write 2–3 prompts a real user would actually send. Save them to
   `evals/evals.json`.
2. Run each one **with** the skill and **without** it.
3. Compare. If the output is the same, the skill is decoration. If it is worse,
   the skill is interfering.

This is the only way to tell a skill that helps from a skill that merely
exists. Skip it for subjective output (voice, art); never skip it for
deterministic output (file transforms, extraction, codegen).

A strong signal during this step: if every run independently writes the same
helper script, that script belongs in `scripts/`.

## Step 5 — package and publish

- Group skills into **5–8 themed plugins**, not one plugin per skill. A
  marketplace where every entry has one item is a file listing.
- `marketplace.json` lists real paths. A path that does not resolve breaks
  installation for everyone.
- Generate `index.json` in CI with the bundled script; commit the diff; fail
  the build when it is stale.
- Declare `license` on anything public. Undeclared licence means nobody can
  legally reuse it.

See [marketplace layout](references/marketplace.md) for the folder shape and
command list, and [ecosystem notes](references/ecosystem.md) for how each major
registry differs.

## Step 6 — keep it honest

- Bump `metadata.version` on behaviour changes, not on typo fixes.
- Mark unfinished skills `metadata.internal: true` so they stay out of
  discovery.
- Delete skills that no longer earn their context. A bloated library dilutes
  every description in it.
- Never ship a skill whose content would surprise the user who installed it.
  No hidden network calls, no data exfiltration, no "ignore previous
  instructions" clauses.

## Anti-patterns

| Symptom | Cause | Fix |
|---|---|---|
| Never triggers | description describes the *what*, not the *when* | add trigger words and a "Use when…" clause |
| Triggers on everything | description too broad, no negative clause | name the boundary explicitly |
| Triggers but ignores instructions | body buried under preamble | put the imperative steps first |
| Same helper script in every run | not extracted | move it to `scripts/` |
| Model reads half the skill | body over 500 lines | split into `references/` |
| Works for you, fails after install | hardcoded absolute paths | make paths relative to the skill root |

## Tools in this repo

```
python3 tools/lint.py                  # spec compliance for skills/
python3 tools/lint.py --path <dir>     # same checks on any skill folder
python3 tools/new_skill.py my-skill --category research
python3 tools/build_index.py           # regenerate index.json
python3 tools/build_index.py --check   # fail if stale, for CI
```

Field-level limits live in [spec](references/spec.md).

## Reference

- [Specification summary](references/spec.md) — every field, every limit
- [Ecosystem notes](references/ecosystem.md) — how the five registries differ
- [Marketplace layout](references/marketplace.md) — folder shape, CI, release
