# OKF frontmatter 填写细则（v0.2）

配合本技能（`okf-knowledge-base`）使用。规范全文以 SPEC.md 为准，本文只收流程中高频字段的实操细则。

## 字段家族速查

| 家族 | 字段 | 必填 | 说明 |
|------|------|------|------|
| 结构 | `type` | ✅ 全局唯一必填 | 自解释英文 token，消费者对未知 type 按通用概念处理 |
| 结构 | `title` / `description` | 推荐 | description 是 index.md 与搜索摘要的数据源，一句话 |
| 结构 | `resource` | 推荐 | 指向概念描述的底层资产（源文件路径 / URL）；纯抽象概念可省 |
| 结构 | `tags` | 可选 | YAML list，跨分区归类用 |
| 溯源 | `sources[]` | 可选（正文有脚注则实质必填） | 见下 |
| 信任 | `generated` | 推荐 | `{ by, at }`；by 用 actor 约定 |
| 信任 | `verified` | 不伪造 | Agent 生成且未人工确认时**不要写** |
| 生命周期 | `status` | 可选 | draft / stable / deprecated；缺省即 stable |
| 生命周期 | `stale_after` | 可选 | 绝对时刻，`now >= stale_after` 即过期 |

## actor 约定（§7）

- Agent / 工具：`<producer>/<version>`，如 `workbuddy/glm-5.3`
- 人：`human:<id>`——**只有 human: 前缀能升 trust tier 到 human-reviewed**
- 自动进程：`process:<id>`

## sources[] 细则（§5.1）

```yaml
sources:
  - id: vm-src                     # 脚注 join key，正文 [^vm-src]
    resource: ../../Sources/...    # 必填项：URL / bundle 相对 / 仓库相对路径 / 范围描述符
    title: PetViewModel.swift
```

- 正文每处具体论断标 `[^id]`，文件末尾给脚注定义行；**id 必须逐字对应**，位置无关（agent 会重排 sources）。
- 代码项目里 `resource` 用从文档位置出发的相对路径指回仓库文件；`okf/<分区>/x.md` → `../../Sources/...`。

## 信任层（§5.3）——诚实标注

| 状态 | tier |
|------|------|
| 无 verified | unverified（Agent 产出的默认态） |
| 仅 process:/agent 验证 | machine-confirmed |
| 有人类 `human:<id>` verified | human-reviewed |

用户确认过某篇内容后，追加 `verified: { by: human:<id>, at: <ISO8601> }` 即可升级；单个 mapping 或单元素 list 均合法。

## path 类字段的容错

`resource`、`sources[].resource`、`computation` 等接受：绝对 URL、`/` 开头的 bundle 相对路径、`../` 相对路径。断链是合法状态（§6.1，代表「尚未写成的知识」），但生成时仍应全部落成真实存在的目标。
