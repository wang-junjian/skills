---
name: okf-knowledge-base
agent_created: true
description: 为任意项目按 Open Knowledge Format (OKF) v0.2 规范生成知识库 bundle——markdown + YAML frontmatter 的概念文档集合。触发词：「生成 OKF 知识库」「按 OKF 标准生成知识库」「OKF knowledge bundle」「为本项目生成知识库（OKF）」。适用场景：用户想给一个代码仓库 / 数据集 / 系统沉淀可供人和 Agent 检索的结构化知识库。
license: MIT
metadata:
  version: "0.1.0"
  author: wang-junjian
---

# OKF 知识库生成

## Overview

通读项目源码，将项目知识固化为一个 OKF v0.2 bundle：位于项目根目录 `okf/` 下的 markdown 概念文档树，每个文档带 YAML frontmatter（`type` 必填 + provenance/trust/lifecycle 字段），概念间用**仓库根基准的绝对链接**互连（`/okf/分区/x.md`；编辑器/查看器以仓库根解析，详见第 3 步正文规则），最后用捆绑的校验脚本验证一致性。

规范权威来源：`references/SPEC.md`——本技能内置的 OKF v0.2 快照（源自 https://github.com/GoogleCloudPlatform/open-knowledge-format ，commit `0b87c52`，Apache 2.0，随附许可见 `references/SPEC-UPSTREAM-LICENSE.md`）。**动手前先读它**，本文件只是流程提炼，规范以 SPEC 为准；若上游 SPEC 有更新（如 v0.3），以更新后的快照或上游为准。

参考成品：上游 open-knowledge-format 仓库的 `bundles/ga4/`、`bundles/stackoverflow/`（数据集型 bundle 范例，本技能未内置这些目录）。

## 工作流

### 第 1 步：项目侦察

1. 读 `README.md`、构建清单（Package.swift / package.json / pyproject.toml 等）、CI 配置、关键脚本。
2. 列出全部源文件并看规模（`find … -type f` + `wc -l`）：**≤50 个源文件时全部通读**；更大的仓库按模块分层抽样，但每个模块至少精读核心文件。
3. 边读边记「非显而易见的事实」：真实参数（速度 / 时长 / 阈值 / 权重）、设计取舍的注释、实现注记（如「原来用 Picker 但不生效，换成按钮」）、模块间联动链。这些是知识库的价值所在，不要写成复读目录结构的空话。

### 第 2 步：设计分区

代码项目的默认骨架（按领域裁剪，不硬套）：

```
okf/
  index.md          # okf_version: "0.2"（全 bundle 唯一允许带 frontmatter 的 index）
  log.md            # ISO 日期分组、newest first
  overview/         # 产品全景、架构总览、核心机制（1~3 篇）
  <领域分区>/        # 按模块拆：core/ pet/ controllers/ views/ api/ ...
  playbooks/        # 构建 / 调试 / 发布的操作手册
  references/       # 清单文件、CI、资产等次级材料
```

每个分区写一个 `index.md`（无 frontmatter，按分区分组列链接 + 一句话描述）。注：SPEC 中分区 index 是可选的（§11 明确缺失不拒绝），「每分区必有」是本技能的约定，保证导航完整性。

### 第 3 步：生成概念文档

frontmatter 模板（详见 `references/frontmatter-guide.md`）：

```yaml
---
type: Module            # 必填；用自解释英文 token（Module/Component/Playbook/View/Config/Reference/Concept/Feature/State Machine/Asset/Content Library/Base Class…）
title: 中文名（或项目语言对应的标题）
description: 一句话概括
resource: ../../Sources/...   # 相对路径指向真实源文件（从 okf/<分区>/ 出发一般 ../../ 到仓库根）；resource 一律用文档相对写法，勿用 / 开头（viewer 对 / 开头原样放行，会跳错位置）
tags: [a, b]
generated: { by: <producer>/<model>, at: 2026-09-15T09:10:00Z }   # ISO 8601 带 UTC 偏移
sources:
  - id: xxx-src        # 正文脚注 [^xxx-src] 与此 id 一一对应
    resource: ../../Sources/...
    title: 文件名
status: stable          # 反映现有代码的写 stable；推断/未证实内容写 draft
---
```

正文规则：

- 结构化优先：表格列参数、fenced code 列关键代码；保留真实数字（速度 300px/s、25 分钟、30% 概率）。
- 每篇 40~90 行为宜，聚焦「这个模块是什么、怎么工作、和谁联动」；联动对象用**仓库根基准的绝对链接**（`/okf/分区/x.md`），如 `[事件总线](/okf/core/event-bus.md)`。**不要用 bundle 根基准的 `/分区/x.md`**——编辑器/查看器以仓库根解析绝对路径，旧写法会指向不存在的位置（2026-09-16 用户实测反馈）。同理，指向源码的脚注路径也用仓库根基准：`[^main-src]: /src/main.ts`（而非 `src/main.ts`）。
- per-claim 归因：具体论断后标脚注，脚注 label 必须与 `sources[].id` 一致（§5.1）。
- 不加 `verified` 字段——Agent 生成、未经人工确认，如实保持 unverified 信任层（§5.3）；不要伪造 verified。
- 每分区写完立即写该分区 `index.md`，不要最后补。

### 第 4 步：校验（必做）

```bash
python3 <skill-dir>/scripts/validate_okf.py <project>/okf
```

脚本检查（退出码非 0 即不通过）：① 每个非 index/log 文档有含 `type` 的、可解析的 frontmatter（装有 pyyaml 时深度校验 YAML）；② 正文 markdown 链接（`/` 绝对与相对形式，含 `#锚点`）全部指向存在的文件——`/` 绝对链接先按 bundle 根、再按仓库根（bundle 父目录）解析，任一存在即通过；③ 脚注双向一致——每个脚注定义对应 `sources[].id`，每个正文 `[^id]` 引用有脚注定义。断链先修复再复验，直到全绿。仅依赖标准库。

### 第 5 步：交付

把 root `index.md` 作为入口展示给用户（在支持文件预览的 Agent 环境中打开预览，否则给出绝对路径），后跟 2~3 篇核心概念（如架构总览、核心状态机），再附 `log.md`。最终回复给出分区统计表和信任状态说明。

### 第 6 步（可选）：渲染交互式知识图谱

用户提到「知识图谱 / visualize / viz / 可视化」时执行。用捆绑脚本把 bundle 渲染成自包含单文件 `viz.html`（力导向图 + 详情面板 + 反向链接 + 搜索/类型过滤），写到 `<project>/okf/viz.html`：

```bash
python3 <skill-dir>/scripts/render_viz.py <project>/okf --name "知识图谱"
```

依赖：python3 + pyyaml（`pip install pyyaml`）。渲染代码是内置的 `scripts/okf_viewer/` 包（vendor 自上游 viewer，Apache 2.0，含链接规范化补丁），**无需 clone 上游仓库**；产出 viz.html 完全离线可用（cytoscape / marked 已 vendor 内联，见 `scripts/okf_viewer/static/vendor/PROVENANCE.md`）。

要点（脚本已内置处理，此处是原理备忘）：

- **不要用官方 `python -m reference_agent visualize`**：CLI 顶层 import 拉起 google.adk / google-cloud-bigquery 重依赖（几个 GB），而渲染链路只需要 pyyaml。内置的 `okf_viewer` 包就是从上游 viewer 提取的独立副本，直接调用，效果与 CLI 完全一致。
- 渲染完做多重验证（① bodies 中无残留 `../x.md` 相对链接与 `/okf/` 前缀链接；② resource 均为 bundle 根相对形态；③ 脚注路径均已改写为 `../` 形态、无残留；④ 无外部 `<script src>` / `<link href>`；⑤ 统计 concepts / edges 数写入最终回复），再把 viz.html 作为首选项交付。
- 解读图谱：被引用最多的节点 = 架构核心（反向链接排名即依赖热度图），值得在回复里点一句。
- `okf_viewer` 内置副本已含链接规范化补丁，文档相对写法的 bundle 直接渲染即正确；补丁与上游的差异记录见 `references/generator-patch.md`（也是给上游提 PR 的素材）。

## 踩坑记录

- **index.md / log.md 的 frontmatter 规则**：分区 index 与 log.md 无 frontmatter；仅 root index.md 可带 frontmatter 且必须含 `okf_version`（SPEC §12）。任何按「split('---') 取第 2 段」写的校验逻辑必须先跳过保留文件名，否则 IndexError。
- **链接修完必须复验**：出现过编辑报成功但落盘未生效的情况，校验脚本跑绿才算完成。
- **编辑后 grep 结果与实际不符时，以重新读文件为准**再重试。
- **resource 路径从文档自身位置起算**：`okf/<分区>/x.md` 引仓库文件是 `../../...`，别按 bundle 根算。（viz 渲染时 viewer 补丁会自动规范化为 bundle 根相对，见 `references/generator-patch.md`。）
- **viz 链接错位**：viewer 以 bundle 根为一切链接的解析 base，且只 rewire `/` 开头的 .md 链接。上游原版 viewer 遇到文档相对写法的 bundle 会渲染出整体错位一级的链接——内置的 `okf_viewer` 副本已含链接规范化补丁，不存在此问题；补丁详情与上游同步方法见 `references/generator-patch.md`。仓库根基准链接（`/okf/...`）同样已由内置补丁处理（自动映射回 bundle 绝对形式，见补丁文件第 5 节）；脚注定义行里的 `/src/...`、`README.md` 等仓库根路径也会在渲染时改写为 bundle 根相对（见补丁文件第 6 节）。
- **bundle 目录名决定了仓库根链接能否解析（2026-09-17 实测）**：第 5 节补丁的映射前缀是 `/{bundle 目录名}/`（`_repo_root_abs`），第 6 节脚注改写以 `bundle_root.parent` 为仓库根。把 `okf/` 复制成 `okf_stats_td/` 再渲染，22 个节点只剩 **0 条边**（正文 `/okf/...` 链接抽不到目标节点）；目录名恢复 `okf` 后立刻回到 8 条。**仓库根基准写法只在「bundle 位于仓库根、目录名恰为 okf」时成立**；改名或挪到 `docs/okf/` 须改用 bundle 根基准写法（`/分区/x.md`，上游原生支持、无需补丁）。渲染后务必核对 concepts/edges 数——**edges 为 0 通常就是这里出错**。
- **log.md 会被渲染成一个 concept 节点**：`_walk_concepts` 只按文件名跳过 `index.md`，`log.md` 被当成普通概念；它无 frontmatter，于是 `type` 落成 `Unknown`、title 退化为 id。这导致「校验 21 篇概念文档 / 图谱 22 个节点」对不上，types 下拉里也多一个无意义的 `Unknown`。不影响正确性，知情即可。
- **别把「内部链接 N 条」和「图谱 M 条边」当作矛盾**：校验统计的链接包含各级 index 的导航链接（index 不是节点，不成边），且渲染时悬空目标会被静默丢弃。实测 tower-defense：50 条链接 = 42 条 index 导航 + 8 条概念互链 = 图谱 8 条边，三个数字自洽。
- **调色板不承担「区分模块」的职责**：`_TYPE_PALETTE` 只定义 3 种 BigQuery 场景的 type（Dataset / Table / Reference），代码项目 bundle 的节点基本全落默认灰 `#94a3b8`。要按类型区分只能靠前端 type 下拉或搜索；需要按模块着色得自行扩展该字典。
- **脚注校验要在去代码块的文本上做**：代码块里的 `[^x]:` 示例文本会被当作脚注定义误报。
- 大仓库别试图全读——按「每个模块精读核心文件」的原则收敛，知识库宁缺毋滥，编造的参数比缺失更糟。

## Resources

### scripts/
- `validate_okf.py` — bundle 一致性校验（frontmatter type 与 YAML 可解析性 / 链接完整性含锚点，`/` 绝对链接兼容 bundle 根与仓库根两种基准 / 脚注双向归因），定位为生成方 lint，仅标准库，生成流程第 4 步必跑。
- `render_viz.py` — 把 bundle 渲染为完全自包含、离线可用的交互式知识图谱 viz.html（第 6 步），仅依赖 pyyaml，无外部仓库需求。
- `okf_viewer/` — 内置渲染包（vendor 自上游 viewer，Apache 2.0，含链接规范化补丁与第三方库内联；各文件头部有溯源注释）。上游 viewer 更新时按头部说明重新同步。

### references/
- `SPEC.md` — OKF v0.2 规范内置快照（源 commit `0b87c52`，Apache 2.0），生成流程的规范依据，动手前先读。
- `SPEC-UPSTREAM-LICENSE.md` — 上游规范的 Apache 2.0 许可证副本（再分发合规）。
- `usage-guide.zh.md` — 上游中文使用指南快照（解读性文档，冲突时以 SPEC 为准）：§1–2 格式核心概念（信任/来源/生命周期、链接图结构、Attested Computation）与本技能直接相关；§3、§4.1–4.2、§5 场景 A/B、§6 `enrich`、§8 讲的是上游 BigQuery 生产 agent，与本工作流无关。
- `frontmatter-guide.md` — 各 frontmatter 字段家族（provenance / trust / lifecycle）的填写细则与正反例。
- `generator-patch.md` — 内置 `okf_viewer` 相对上游 viewer 的补丁说明（原三处链接规范化接线 + `_extract_links` 增强、第 5 节仓库根链接映射、第 6 节脚注路径改写、第 7 节第三方库内联，含官方 bundle 回归验证法）；副本已含全部补丁，本文件同时是给上游提 PR 的素材。
