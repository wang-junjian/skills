# Agent Skills specification — working summary

Source: https://agentskills.io/specification

## Directory

```
skill-name/
├── SKILL.md          required: frontmatter + instructions
├── scripts/          optional: executable code
├── references/       optional: docs read on demand
├── assets/           optional: templates, images, data
└── evals/            convention: evals.json for test prompts
```

Anything else is allowed. The directory name must equal the `name` field.

## Frontmatter fields

| Field | Required | Limit | Notes |
|---|---|---|---|
| `name` | yes | 1–64 chars | `[a-z0-9-]` only; no leading, trailing or doubled hyphen; must equal directory name; must not contain `claude` or `anthropic` |
| `description` | yes | 1–1024 chars | what it does **and** when to use it; carries the trigger words |
| `license` | no | — | short name, or a reference to a bundled LICENSE file |
| `compatibility` | no | 1–500 chars | environment needs: product, system packages, network |
| `metadata` | no | map of string→string | free-form; `version` and `internal` are the useful ones |
| `allowed-tools` | no | — | space-separated pre-approved tools; experimental, uneven support |

`metadata.internal: true` hides a skill from discovery in the `skills` CLI
unless `INSTALL_INTERNAL_SKILLS=1`.

## Progressive disclosure

| Layer | Budget | When loaded |
|---|---|---|
| `name` + `description` | ~100 tokens, every skill | always, at startup |
| `SKILL.md` body | <5000 tokens, <500 lines recommended | when the skill activates |
| `scripts/`, `references/`, `assets/` | effectively unlimited | only when referenced and needed |

The budget is why the description deserves disproportionate effort: it is
charged against every conversation, whether or not the skill fires.

## Body

No format restriction. Recommended: ordered steps, examples of input and
output, common edge cases, and the exact output template when one exists.

Reference other files with relative paths from the skill root, one level deep.
Avoid chains (`a.md` points to `b.md` points to `c.md`); each hop is a chance
for the model to stop reading.

## Validation

```
skills-ref validate ./my-skill
```

Or, in this repo, `python3 tools/lint.py` — same contract, plus portability and
secret checks.
