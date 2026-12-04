# okf-knowledge-base

[English](#english) | [中文](#中文)

---

<a id="english"></a>

## English

An agent skill that turns any codebase into an [Open Knowledge Format (OKF) v0.2](https://github.com/GoogleCloudPlatform/open-knowledge-format) knowledge bundle: a tree of markdown concept documents with YAML frontmatter (`type` required, plus provenance / trust / lifecycle fields), interlinked concepts, per-claim footnote attribution, and programmatic validation. Optionally renders the bundle as a self-contained interactive knowledge-graph HTML.

The skill is harness-agnostic in substance: it is a SKILL.md workflow plus two standalone Python scripts. It ships as a [WorkBuddy](https://www.workbuddy.cn) user-level skill but works with any agent harness that reads SKILL.md-style skill files.

### What you get

```
<project>/okf/
  index.md          # bundle root, declares okf_version: "0.2"
  log.md            # creation history
  overview/         # product panorama, architecture, core mechanisms
  <domain>/…        # per-module concept docs with real parameters & design notes
  playbooks/        # build / debug / release runbooks
  references/       # manifests, CI, assets
  viz.html          # (optional) interactive knowledge graph, single file
```

Every concept document carries honest trust metadata: agent-generated content stays `unverified` until a human adds `verified: { by: human:<id> }` — the format is designed so fake authority is impossible.

### Install

This skill ships in the `wang-junjian/skills` marketplace:

```bash
npx skills add wang-junjian/skills

# Claude Code
/plugin marketplace add wang-junjian/skills
/plugin install okf-knowledge-base@wang-junjian-skills
```

Or copy the `skills/okf-knowledge-base` directory into whichever folder your
agent scans for skills.

### Usage

Ask your agent:

> Generate an OKF knowledge base for this project

Or run the scripts directly:

```bash
# Validate a bundle (stdlib only, no dependencies)
python3 scripts/validate_okf.py <project>/okf

# Render interactive knowledge graph (needs pyyaml; renderer is vendored)
python3 scripts/render_viz.py <project>/okf --name "Knowledge Graph"
```

### Requirements

- Python 3.8+ for `validate_okf.py` (stdlib only)
- Python 3.8+ with `pyyaml` for `render_viz.py`

**Fully offline.** The OKF v0.2 spec is vendored at `references/SPEC.md`, and the graph renderer is a self-contained vendored package at `scripts/okf_viewer/` — both snapshots of [GoogleCloudPlatform/open-knowledge-format](https://github.com/GoogleCloudPlatform/open-knowledge-format) (Apache 2.0; see `references/SPEC-UPSTREAM-LICENSE.md` and the provenance headers). No clone of the upstream repo is required.

### Notes

- Besides the spec, the upstream Chinese usage guide is vendored at `references/usage-guide.zh.md` (Apache 2.0) — an interpretive companion covering trust/attribution concepts and visualize scenarios; sections about the upstream BigQuery producer agent do not apply to this skill.
- `render_viz.py` calls the vendored `okf_viewer` package directly instead of the upstream `python -m reference_agent visualize` CLI, whose top-level imports pull in `google-adk` / `google-cloud-bigquery` (the rendering path only needs `pyyaml`).
- Document-relative bundle links (e.g. `../core/x.md`) are handled: the vendored renderer includes a link-normalization patch over the upstream viewer — see `references/generator-patch.md`.

### License

MIT for this skill's own code and docs (see [LICENSE](LICENSE)). The vendored upstream documents keep their original license: `references/SPEC.md` and `references/usage-guide.zh.md` are snapshots of the [google/open-knowledge-format](https://github.com/GoogleCloudPlatform/open-knowledge-format) repo, licensed under the Apache License 2.0 — see `references/SPEC-UPSTREAM-LICENSE.md` and the provenance headers inside each file.

---

<a id="中文"></a>

## 中文

一个 Agent 技能：把任意代码库转化为 [Open Knowledge Format (OKF) v0.2](https://github.com/GoogleCloudPlatform/open-knowledge-format) 知识库 bundle——带 YAML frontmatter（`type` 必填 + 溯源/信任/生命周期字段）的 markdown 概念文档树，概念间互链、论断级脚注归因，并有程序化校验。可选地把 bundle 渲染成自包含单文件的交互式知识图谱 HTML。

技能本体与运行环境无关：一份 SKILL.md 工作流 + 两个独立 Python 脚本。以 [WorkBuddy](https://www.workbuddy.cn) 用户级技能形式发布，但任何读取 SKILL.md 风格技能文件的 Agent 框架都可使用。

### 产出结构

```
<project>/okf/
  index.md          # bundle 根，声明 okf_version: "0.2"
  log.md            # 创建历史
  overview/         # 产品全景、架构总览、核心机制
  <领域分区>/…        # 按模块的概念文档，含真实参数与设计取舍注记
  playbooks/        # 构建 / 调试 / 发布操作手册
  references/       # 清单、CI、资产
  viz.html          # （可选）交互式知识图谱，单文件
```

每篇概念文档带诚实的信任标注：Agent 生成的内容保持 `unverified`，直到人工追加 `verified: { by: human:<id> }` 才升为 human-reviewed——格式设计上就无法伪造权威性。

### 安装

本技能已收录在 `wang-junjian/skills` 技能市场：

```bash
npx skills add wang-junjian/skills

# Claude Code
/plugin marketplace add wang-junjian/skills
/plugin install okf-knowledge-base@wang-junjian-skills
```

也可以直接把 `skills/okf-knowledge-base` 目录复制到你的智能体扫描技能的位置。

### 用法

对 Agent 说：

> 按 OKF 标准为本项目生成知识库

或直接运行脚本：

```bash
# 校验 bundle（仅标准库，零依赖）
python3 scripts/validate_okf.py <project>/okf

# 渲染交互式知识图谱（需要 pyyaml；渲染器已内置）
python3 scripts/render_viz.py <project>/okf --name "知识图谱"
```

### 环境要求

- Python 3.8+ 跑 `validate_okf.py`（仅标准库）
- Python 3.8+ 且装了 `pyyaml` 跑 `render_viz.py`

**全程离线。** OKF v0.2 规范内置在 `references/SPEC.md`，知识图谱渲染器是自包含的内置包 `scripts/okf_viewer/`——二者均为 [GoogleCloudPlatform/open-knowledge-format](https://github.com/GoogleCloudPlatform/open-knowledge-format) 的快照（Apache 2.0，许可见 `references/SPEC-UPSTREAM-LICENSE.md` 与各文件溯源注释头），**无需 clone 上游仓库**。

### 说明

- 除规范外，上游的中文使用指南也内置在 `references/usage-guide.zh.md`（Apache 2.0）——是覆盖信任/归因概念与 visualize 场景的解读性文档；其中讲上游 BigQuery 生产 agent 的章节与本技能无关。
- `render_viz.py` 直接调用内置的 `okf_viewer` 包，而非上游 `python -m reference_agent visualize` CLI——后者顶层 import 会拉起 `google-adk` / `google-cloud-bigquery` 重依赖，而渲染链路只需要 `pyyaml`。
- 文档相对链接的 bundle（如 `../core/x.md`）无需担心：内置渲染器已在上游 viewer 基础上打好链接规范化补丁——见 `references/generator-patch.md`。

### 许可

本技能自有的代码与文档采用 [MIT](LICENSE) 许可。内置的上游文档保留其原始许可证：`references/SPEC.md` 与 `references/usage-guide.zh.md` 是 [google/open-knowledge-format](https://github.com/GoogleCloudPlatform/open-knowledge-format) 仓库的快照，采用 Apache License 2.0——见 `references/SPEC-UPSTREAM-LICENSE.md` 及各文件内的溯源注释头。
