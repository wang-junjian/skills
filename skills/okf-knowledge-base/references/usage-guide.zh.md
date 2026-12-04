<!--
Vendored snapshot of the OKF usage guide (Chinese).
Source: https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/main/docs/usage-guide.zh.md
License: Apache License 2.0 (see SPEC-UPSTREAM-LICENSE.md)
This is an interpretive companion doc, not the spec — SPEC.md prevails on conflict.
Scope note for this skill: sections about the upstream BigQuery producer agent
(Sec.3, Sec.4.1-4.2, Sec.5 Scenarios A/B, Sec.6 `enrich`, Sec.8) do NOT apply to
this skill's workflow; relevant here are the format concepts (Sec.1-2) and the
visualize / iterate / publish scenarios (Sec.5 C/D/F, Sec.6 `visualize`, Sec.7, 9).
-->

# Open Knowledge Format (OKF) 全面使用指南

> 适用版本：OKF v0.2 / reference agent（本仓库 src）
> 本指南基于对仓库源码（`src/reference_agent/`）、规范（`SPEC.md`）、示例（`samples/`、`bundles/`）与连接器文档的完整研读整理而成。

---

## 1. 这个项目是什么

一句话：**把"知识目录"变成一堆普通的 Markdown 文件**，让人和 AI Agent 用完全相同的方式生产、审查、消费它。

仓库由三部分组成，重要性依次递减：

| 组成部分 | 位置 | 角色 |
|---|---|---|
| **OKF 格式规范 v0.2** | `SPEC.md` | **核心贡献**。定义知识如何表示：目录树 + Markdown 文件 + YAML frontmatter。不绑定任何 agent、框架、厂商 |
| **Reference Agent** | `src/reference_agent/` | 概念验证*生产者*：从 BigQuery 元数据 + 官方文档网页自动生成 OKF bundle |
| **可视化查看器** | `src/reference_agent/viewer/`、各 `bundles/*/viz.html` | 概念验证*消费者*：把 bundle 渲染为单文件交互式知识图谱 |

仓库自带 4 个可直接浏览的成品 bundle：

- `bundles/ga4/` — GA4 电商公共数据集
- `bundles/stackoverflow/` — Stack Overflow 公共数据集
- `bundles/crypto_bitcoin/` — 比特币区块/交易数据集
- `bundles/acme_retail/` — 虚构零售公司（演示 Attested Computation 完整家族）

### 为什么用 Markdown 而不是元数据服务？

- **人和 Agent 都能直接读**：`cat` 一下就能看；LLM 可以原样塞进上下文
- **天然进 git**：PR、逐行 diff、blame、评审流程全部免费获得——知识运营变成普通软件工程活动
- **零锁定**：bundle 就是一个目录，tar 包、静态服务器、Obsidian/Notion/MkDocs 都能直接用
- **结构化与非结构化刻意混合**：frontmatter 放可查询的少数字段（`type`/`tags`/`status`…），正文放人和 LLM 真正读的散文、Schema、SQL
- **信任、来源、新鲜度是一等公民**（v0.2 新增）：机器维护的语料库也能回答"这从哪来、可不可信、还新鲜吗"
- **渐进披露**：自动生成的 `index.md` 让 Agent 逐层浏览，而不是把整个 bundle 塞进上下文

---

## 2. OKF 格式核心概念

### 2.1 Bundle 结构

```
bundle/
  index.md                # 可选：目录清单（渐进披露）
  log.md                  # 可选：按日期倒序的更新日志
  <concept>.md            # 一个概念 = 一个 .md 文件
  <子目录>/               # 按领域自由组织
    index.md
    <concept>.md
```

保留文件名只有两个：`index.md`（§8）和 `log.md`（§9），不能用作概念文档。分发方式：git 仓库（推荐）、tar/zip、或大仓库的子目录。

### 2.2 概念文档 = frontmatter + 正文

**唯一必填字段是 `type`**，只带 `type` 的概念即完全合规。推荐字段：`title`、`description`（一句话，会被 `index.md` 原样引用）、`resource`（底层资产的 URI）、`tags`。

```markdown
---
type: BigQuery Table
title: Customer Orders
description: One row per completed customer order across all channels.
resource: https://console.cloud.google.com/bigquery?p=acme&d=sales&t=orders
tags: [sales, orders, revenue]
generated: { by: reference_agent/gemini-2.5-pro, at: 2026-05-28T14:30:00Z }
---

# Schema

| Column        | Type      | Description                              |
|---------------|-----------|------------------------------------------|
| `order_id`    | STRING    | Globally unique order identifier.        |
| `customer_id` | STRING    | Foreign key into [customers](customers.md). |

# Common query patterns

```sql
SELECT * FROM orders WHERE total_usd > 100
```
```

约定俗成的正文标题：`# Schema`（字段结构）、`# Examples` / `# Common query patterns`（示例）、`# Computation`（见 §2.5）。

### 2.3 信任、来源、生命周期（v0.2 的重点）

这五个字段家族让"这从哪来 / 多可信 / 还新鲜吗"可以直接从 frontmatter 查询，全部可选：

| 字段 | 作用 | 示例 |
|---|---|---|
| `sources` | **来源**。列出概念由哪些材料导出，每条含 `resource`（必填）、`id`（正文脚注的关联键）、`title`，以及可选的可信度信号：`author`、`usage_count`、`last_modified` | 见下 |
| `usage_window` | 给所有 `usage_count` 加上 `{from, to}` 时间窗 | `{ from: 2026-06-01, to: 2026-06-30 }` |
| `generated` | 内容怎么产生的：`{ by, at }` | `{ by: reference_agent/gemini-2.5-pro, at: ... }` |
| `verified` | 谁确认过内容：`{ by, at }` 列表 | `[{ by: human:ahormati, at: ... }]` |
| `status` | `draft` / `stable`（默认）/ `deprecated` | `status: draft` |
| `stale_after` | 绝对时刻，`now >= stale_after` 即过期 | `2026-09-23T00:00:00Z` |

关键设计：**OKF 记录客观信号，不记录主观评分**。可信度由消费者从信号推断，同一信号在不同场景有不同权重。

**信任层级**由 `verified` 推导（消费者行为约定）：

- 无 `verified` → **unverified**
- 仅被 `process:<id>` / 工具确认 → **machine-confirmed**
- 被 `human:<id>` 确认过 → **human-reviewed**

**Actor 命名约定**（`generated.by`、`verified[].by` 通用）：Agent/工具用 `<producer>/<version>`（如 `reference_agent/gemini-2.5-pro`）；人用 `human:<id>`；自动流程用 `process:<id>`。信任分级靠 `human:` 前缀判断，所以人工确认必须用这个前缀。

**逐条断言溯源**：正文中的具体论断用脚注关联到 `sources[].id`——用稳定的 `id` 而不是 `sources[0]` 位置索引，因为 Agent 会不断重写这些文档，位置索引在列表重排后会静默错配：

```markdown
The `events_` table is sharded daily as `events_YYYYMMDD`.[^ga4-schema]

[^ga4-schema]: GA4 BigQuery Export schema
```

### 2.4 链接与图状结构

概念之间用普通 Markdown 链接互指，构成超越目录树父子关系的**有向图**：

```markdown
See the [customers table](/tables/customers.md) for the join key.   # 绝对路径（相对 bundle 根，推荐）
See the [neighboring concept](./other.md).                          # 相对路径
```

> 注意：本仓库的 reference agent 实际写的是**文件相对路径**（如 `../references/metrics/daily_active_users.md`），因为它保证在 GitHub 上直接渲染时链接可用。两种形式规范都允许。

关系类型（joins-with、depends-on…）由周围散文表达，链接本身不携带类型。**消费者必须容忍死链**——死链可能只是"尚未写出的知识"。

`references/` 子目录是命名约定：把外部材料、运行说明、代码镜像为 bundle 内的一等概念（如 `references/attesters/revenue.py`）。

### 2.5 Attested Computation（可证明计算）

v0.2 最有特色的类型：不只记录一个值**是什么**，还记录**官方认可的算它的方法**，让消费者能机械地确认"Agent 跑的是被批准的计算，而不是自己即兴发挥的"。

一个 `type: Attested Computation` 概念的契约字段：

| 字段 | 说明 |
|---|---|
| `runtime`（必填） | 怎么跑：`bigquery` / `postgres` / `dbt` / `python` / `Looker`，同时决定 `parameters` 的绑定语义 |
| `parameters` | Agent 唯一允许填的"洞"：`[{ name, type, required }]` |
| `computation` | 指向计算文件；缺省时正文 `# Computation` 围栏就是计算 |
| `executor.resource` | 运行说明/代码；`executor.receipt` 声明一次运行必须返回的证据字段（如 `[job_id, executed_sql, result]`） |
| `attester.resource` | **确定性代码（无 LLM）**，输入 receipt 输出判定 |

消费流程（§10.5，informative）：发现 → 加载契约 → Agent 填参数 → executor 执行返回 receipt → attester 校验（**provenance**：实际执行的 SQL 与契约 SQL 绑定参数后逐字一致；**fidelity**：展示值与 receipt 权威结果一致）→ 不过就拒绝展示。

`verified` 与 attestation 的区别：`verified` 确认**定义**仍符合政策（文档级、慢、存在 bundle 里）；attestation 确认**某次运行**按官方方式产生值（每次调用、运行时、不落盘）。两者都要：定义过期也能干净通过 attestation，定义刚确认过也每次运行仍需 attestation。

---

## 3. Reference Agent 工作原理

### 3.1 总体架构

Agent 基于 **Google ADK + Gemini**（默认模型 `gemini-flash-latest`，可用 `--model` 换），分两个独立 pass 运行：

```
                ┌─────────────────────────────────────────────┐
                │              ReferenceRunner                 │
                └─────────────────────────────────────────────┘
   Pass 1: BQ pass                    Pass 2: Web pass（可选）
┌──────────────────────────┐    ┌──────────────────────────────────┐
│ 对每个 BQ 概念跑一次      │    │ LLM 自己当爬虫：                  │
│ LLM 会话，工具：          │    │ 从 seed URL 出发，自主决定         │
│ · list_concepts          │    │ 跟哪些外链；对每页三选一：         │
│ · read_concept_raw       │    │ (a) 增强已有概念文档              │
│ · sample_rows            │    │ (b) 立一个 references/<slug> 文档 │
│ · read_existing_doc      │    │ (c) 跳过                          │
│ · write_concept_doc      │    │ 工具：fetch_url（内置硬限制）       │
└──────────────────────────┘    └──────────────────────────────────┘
            └────────────── 最后：regenerate_indexes ──────────────┘
                          自动重生成各级 index.md
```

### 3.2 Pass 1：BigQuery pass

每个概念（数据集、每张表）一次独立的 LLM 会话，提示词工作流（`prompts/reference_instruction.md`）：

1. `read_existing_doc` — 有旧文档就**精修而非重写**
2. `read_concept_raw` — 读结构化元数据（Schema、分区等）
3. 可选 `sample_rows(n=3)` — 元数据太稀疏时采几行样
4. `list_concepts` — 了解 bundle 里还有什么，用于织入交叉链接
5. `write_concept_doc` — **恰好调用一次**；文档只经工具落盘，不许打印在回复里

产出文档的正文顺序：短散文描述（表的粒度、时间范围、脱敏注意事项）→ `# Schema`（扁平化字段表，嵌套 RECORD 缩进呈现）→ `# Common query patterns`（1–3 段真实 SQL）。

### 3.3 Pass 2：Web pass —— LLM 自己当爬虫

给一组 seed URL，LLM 自主决定爬哪些外链。`fetch_url` 工具在**工具内部**强制执行硬限制（Agent 无法逾越）：

| 限制 | 默认 | 说明 |
|---|---|---|
| `--web-max-pages` | 100 | 页数硬上限 |
| `--web-max-depth` | 2 | 距任意 seed 的跳数上限 |
| allowed-hosts | 仅 seed 的主机名 | 同域过滤，`--web-allowed-host` 可追加 |
| `--web-allowed-path-prefix` | 无限制 | 路径前缀白名单 |
| `--web-denied-path-substring` | 无 | 路径黑名单（如 `/login`） |

另一个有趣的安全设计：**Agent 不能凭空造 URL**——只有"被已抓取页面的链接返回过"的 URL 才有深度记录，直接输入一个图外的 URL 会被拒绝。

对每页的处置决策（`prompts/web_ingestion_instruction.md`）：

- **增强已有概念**：严格的增强规则——完整传回所有 frontmatter 键（`type`/`title`/`resource` 逐字保留，`tags`/`sources` 取并集），正文所有 `#` 标题保持原顺序原措辞，只能扩展不能删
- **立新 reference**：须过四道门——①主题可被主概念点名引用 ②非 bundle 级元页面（overview/quickstart/faq 等 slug 直接跳过）③能通过"引用测试"（能写出 `See the [X reference](...) for ...`）④复用测试（≥2 个概念会引用它）
- **跳过**：无关/低信号页面

**强制的结构化抽取**：页面上的聚合指标（如 DAU）、维度、join 路径**必须**捕获——指标写 `references/metrics/<slug>.md`（拥有 SQL 公式）、join 写 `references/joins/<a>__<b>.md`（双下划线连接、按字母排序），并且**立了引用就必须回链**：每张相关表的 `# Metrics` / `# Joins` 章节必须链接到它，结束前校验无孤儿 reference。

### 3.4 防幻觉守卫（代码级）

`tools/bundle_tools.py` 的 `write_concept_doc` 内置三层防御：

1. **frontmatter 校验**：缺 `type` 等必需键 → 拒写并提示重试
2. **Schema 缩水守卫**（仅 web pass）：新 `# Schema` 若丢失 BQ pass 从真实元数据填充的字段 → 拒写，列出缺失字段名
3. **sources 缩水守卫**：新 `sources` 条目数少于现存 → 拒写

提示词也明确："拒写不代表失败，读回旧文档、原样保留全部内容、只做增量，然后重试。"

### 3.5 收尾

两 pass 结束后 `regenerate_indexes` 自动重写各级 `index.md`（用 LLM 把每个概念的 `description` 汇编成分组目录）。

---

## 4. 快速上手

### 4.1 安装

```bash
python3.13 -m venv .venv
.venv/bin/pip install --index-url https://pypi.org/simple/ -e .[dev]
```

### 4.2 凭据

```bash
# BigQuery（公共数据集可读，但查询按字节计费到你的项目）
gcloud auth application-default login
gcloud config set project <your-billing-project>

# Gemini 二选一：
export GEMINI_API_KEY=...            # AI Studio
# 或 Vertex AI：
export GOOGLE_GENAI_USE_VERTEXAI=true
export GOOGLE_CLOUD_PROJECT=<id>
export GOOGLE_CLOUD_LOCATION=<region>
```

### 4.3 最小运行

```bash
.venv/bin/python -m reference_agent enrich \
    --source bq \
    --dataset <project>.<dataset> \
    --web-seed-file <path/to/seeds.txt> \
    --out ./bundles/<name>
```

不提供 seed 或加 `--no-web` → 只跑 BQ pass。

---

## 5. 场景与示例

### 场景 A：为一个公共数据集建完整知识库（端到端）

以 GA4 为例（`samples/ga4_merch_store/` 是完整配方）：

```bash
.venv/bin/python -m reference_agent enrich \
    --source bq \
    --dataset bigquery-public-data.ga4_obfuscated_sample_ecommerce \
    --web-seed-file samples/ga4_merch_store/seeds.txt \
    --out ./bundles/ga4
```

seed 文件就是每行一个 URL（支持 `#` 注释），指向该数据集的官方文档：

```
# samples/ga4_merch_store/seeds.txt（节选）
https://support.google.com/analytics/answer/7029846
...
```

产出：`bundles/ga4/` 下每个 BQ 概念一个文档 + 从 GA4 官方文档立出的 `references/metrics/*`、增强的字段语义 + 各级自动 `index.md`。三个官方样例覆盖三种典型形态：GA4（单张去规范化大表）、Stack Overflow（大量独立实体表）、Bitcoin（少数紧密关联的事实表，锻炼跨表外键关系的表达）。

### 场景 B：内部数据集 / 不想爬网

```bash
.venv/bin/python -m reference_agent enrich \
    --source bq \
    --dataset my-company.sales \
    --no-web \
    --out ./bundles/sales
```

只从 BigQuery 元数据生成（Schema、分区、字段类型），纯元数据、零网页依赖。

### 场景 C：迭代单个概念（省钱省时的调试姿势）

```bash
.venv/bin/python -m reference_agent enrich \
    --source bq \
    --dataset bigquery-public-data.crypto_bitcoin \
    --concept tables/transactions \
    --out ./bundles/crypto_bitcoin
```

`--concept` 可重复。注意：它依然会触发 web pass（除非 `--no-web`），Bitcoin 的表动辄几百 GB，样例文档明确建议迭代期用 `--concept` 做冒烟测试。

### 场景 D：可视化与分享

```bash
.venv/bin/python -m reference_agent visualize --bundle ./bundles/crypto_bitcoin
# 写出 bundles/crypto_bitcoin/viz.html
```

生成**单文件自包含 HTML**（bundle 解析后序列化为 JSON 内嵌，前端用 CDN 加载的 Cytoscape.js 画力导向图 + marked 渲染 Markdown）。功能：按类型着色的概念图谱、详情面板、反向链接（Cited by）、搜索框、类型过滤、5 种布局切换。可以直接发给同事、放静态服务器、或像本仓库一样提交到 bundle 旁边。

```bash
# 自定义输出位置与标题
.venv/bin/python -m reference_agent visualize \
    --bundle ./bundles/crypto_bitcoin --out /tmp/btc.html --name "Bitcoin OKF"
```

### 场景 E：发布到 GCP Knowledge Catalog

`connectors/gcp-knowledge-catalog.md` 提供了与 Dataplex Knowledge Catalog 双向同步的完整教程：用 `kcmd` CLI 把 bundle 推入 EntryGroup、拉回做 round-trip 校验。重要限制：只携带 7 个 frontmatter 键 + 正文；只同步 `.md`；cross-links 原样存储不解析；**以 git 为权威**——合并后推送，不要反向 pull 进受 git 管理的 bundle。

### 场景 F：不用本仓库的 Agent，直接生产/消费 OKF

格式本身零工具依赖：

- **手写**：任何编辑器建 `.md` 文件、填 frontmatter 即可，只带 `type` 也合规
- **脚本生产**：walk 数据库 / 导出 Dataplex / Unity Catalog / Collibra 目录 → 写 md
- **消费**：`cat`、LLM 直接读进上下文、Obsidian/Notion/MkDocs/Hugo 原生浏览、自建搜索索引、仓库自带的 viz 图谱

---

## 6. CLI 完整参考

### `enrich`

```
python -m reference_agent enrich --source bq --dataset P.D --out DIR [选项]
```

| Flag | 默认 | 说明 |
|---|---|---|
| `--source` | 必填 | 目前仅 `bq` |
| `--dataset` | 必填（bq 时） | `project.dataset` |
| `--out` | 必填 | bundle 根目录（自动创建） |
| `--billing-project` | ADC 默认 | 查询计费项目 |
| `--concept` | 全部 | 只处理指定概念 id（如 `tables/events_`），可重复 |
| `--model` | `gemini-flash-latest` | Gemini 模型 id |
| `--web-seed` | 无 | seed URL，可重复 |
| `--web-seed-file` | 无 | 每行一 URL 的文件（`#` 注释），可重复 |
| `--web-max-pages` | 100 | 爬取页数硬上限 |
| `--web-max-depth` | 2 | 距 seed 跳数上限 |
| `--web-allowed-host` | 仅 seed 主机 | 额外允许的主机名，可重复 |
| `--web-allowed-path-prefix` | 无限制 | 路径前缀白名单，可重复 |
| `--web-denied-path-substring` | 无 | 路径黑名单子串，可重复 |
| `--no-web` | — | 完全跳过 web pass |
| `-v` | — | 详细日志（完整 JSON 工具调用） |

### `visualize`

| Flag | 默认 | 说明 |
|---|---|---|
| `--bundle` | 必填 | bundle 根目录 |
| `--out` | `<bundle>/viz.html` | 输出 HTML 路径 |
| `--name` | 目录名 | 查看器标题栏显示名 |

---

## 7. 一份 OKF 文档的完整生命周期

1. **生产**：BQ pass 用元数据写初稿（真实 Schema、生成的 SQL 模式、交叉链接）→ Web pass 用官方文档增补语义（指标公式、join 路径、枚举值），全程守卫防缩水
2. **组织**：`regenerate_indexes` 生成各级目录；可选手工维护 `log.md`
3. **审查**：人用 `human:<id>` 补 `verified`；信任层级从 unverified 升到 human-reviewed
4. **演进**：内容变化时 `generated.at` 刷新；定义过时设 `status: deprecated`（保留供链接与历史）；有时效的知识设 `stale_after`
5. **分发**：git 推送 / tar 包 / 静态服务器 / `kcmd` 推到 Knowledge Catalog
6. **消费**：LLM 逐层读 `index.md` → 按需加载概念；或开 `viz.html` 交互探索；确定性代码扫 frontmatter 建索引；运行 Attested Computation 时由 attester 背书

---

## 8. 测试与开发

```bash
.venv/bin/pytest        # 7 个测试文件，覆盖 BQ source、bundle 工具、
                        # 文档解析、index、viewer、web fetcher、web 工具
```

代码地图（都在 `src/reference_agent/`）：

| 模块 | 职责 |
|---|---|
| `cli.py` | 参数解析、seed 收集、组装 Runner |
| `runner.py` | 两 pass 编排、事件日志（紧凑/详细两种格式） |
| `agent.py` | 构建 BQ agent 与 web agent（ADK Agent + FunctionTool） |
| `prompts/` | 两个 pass 的完整系统提示词 |
| `tools/bundle_tools.py` | `read_existing_doc` / `write_concept_doc` + 守卫 |
| `tools/source_tools.py` | BQ 元数据读取、采样 |
| `tools/web_tools.py` | `fetch_url`（预算/域/深度强制） |
| `bundle/` | OKF 文档解析、路径、index 重生成 |
| `viewer/` | 单文件 viz.html 生成器 |

---

## 9. 设计决策与注意事项

- **v0.1 → v0.2 有两个刻意破坏性变更**：`timestamp` 被 `generated.at` 取代；正文 `# Citations` 列表被 frontmatter `sources` 取代。旧 bundle 可被 v0.2 消费者降级读取。
- **扩展自由度**：`type` 值不注册、消费者必须容忍未知类型与未知键；缺任何可选家族都不能被拒绝。宽容是规范的一部分。
- **未来方向**（规范 §12 列为 deferred）：receipt/verdict 的完整运行时协议、attester ABI 与沙箱、attestation 缓存、语义层模板（Looker/dbt）。
- **实践提示**：`description` 保持一句话——它会被原样进 `index.md`；写 seed 文件时选"权威文档页"而非营销页，Agent 会跟随 cookbook/metric/reference 类链接；大表数据集迭代期务必 `--concept` + 适度 `--web-max-pages`。
