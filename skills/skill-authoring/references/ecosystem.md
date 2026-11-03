# How the five registries differ

All five ship the same `SKILL.md`. They diverge on where skills live, how they
are grouped, and what a machine reads to find them.

| Registry | Skill location | Manifest | Distinctive idea |
|---|---|---|---|
| anthropics/skills | `skills/<name>/` | `.claude-plugin/marketplace.json` | groups skills into themed plugins (`document-skills` = docx + pdf + pptx + xlsx) |
| google/skills | `skills/<category>/<name>/` | `marketplace.json` + generated `index.json` | descriptions carry an explicit `Don't use for …` clause; index is a build artifact |
| openai/skills | `skills/.curated/`, `.system/`, `.experimental/` | none; `$skill-installer` | trust level encoded in the folder name. Repository is deprecated in favour of `openai/plugins` |
| MiniMax-AI/skills | `skills/<name>/` | one plugin, all skills | `.codex/`, `.cursor-plugin/`, `.opencode/` each hold an INSTALL.md |
| vercel-labs/agent-skills | `skills/<name>/` | `skills.sh.json` (display grouping only) | documents its discovery walk: container dirs, three levels deep, shallow shadows deep |

## What they agree on

1. One skill = one directory + `SKILL.md`. No exceptions.
2. Directory name equals `name`.
3. Catalog nesting stops at three levels.
4. Index files are generated, not written.
5. Grouping lives in the manifest, not in the skill.

## Discovery rules worth copying

The `skills` CLI looks for `SKILL.md` inside a known list of container
directories (`skills/`, `.claude/skills/`, `.codebuddy/skills/`, `.agents/skills/`
and ~60 more), walking up to three levels below each. A `SKILL.md` found
shallower shadows anything nested beneath it.

Consequence: a flat `skills/<name>/` layout is the most portable choice. Use a
category level only when the catalog genuinely needs browsing structure, and
never go past two.

A `.claude-plugin/marketplace.json` at the repo root is also read, but as a
shortcut: skills listed there bypass the depth limit. Two mechanisms, one
result — put real paths in the manifest.

## Manifest shapes

Minimal plugin entry, same-repo source:

```json
{
  "name": "document-skills",
  "description": "Excel, Word, PowerPoint and PDF capabilities",
  "source": "./",
  "strict": false,
  "skills": ["./skills/xlsx", "./skills/docx", "./skills/pptx", "./skills/pdf"]
}
```

External plugin source (Google's pattern, one repository per product):

```json
{
  "name": "bigquery",
  "source": { "source": "github", "repo": "GoogleCloudPlatform/bigquery-data-analytics-plugin", "ref": "0.2.5" },
  "description": "Data analytics skills for BigQuery."
}
```

Display grouping only (Vercel's pattern, does not affect installation):

```json
{ "groupings": [ { "title": "React", "description": "...", "skills": ["a", "b"] } ] }
```
