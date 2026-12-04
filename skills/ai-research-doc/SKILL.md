---
name: ai-research-doc
description: 把 AI 技术/项目研究、实践复盘、论文解读、项目速览的成果做成风格格式完全一致的单文件 HTML 分享文档（零外部依赖、离线可用、图表手写 SVG 优先、位图 base64 内嵌）。当用户说「研究完了做个 HTML 总结」「把这个项目整理成单页文档」「生成一份研究文档/复盘文档/论文解读」「做成可分享的 HTML」时使用。区别于 deep-research-html-report（那是需要 13 章论证的长篇深度报告，本技能覆盖短中篇且强制统一视觉）、ai-daily-news（新闻卡片）与 workbuddy-pptx（演示文稿）。
agent_created: true
license: MIT
metadata:
  version: "0.1.0"
  author: wang-junjian
---

# AI 研究成果 → 统一风格单文件 HTML

产出一份**风格、格式、约束每次都一致**的单文件 HTML 文档。风格不靠"每次记得写同样的 prompt"，靠三件事强制：

```
① assets/skeleton.html      视觉唯一来源 —— 所有 CSS 变量与组件类都在这里，不许自造
② references/html-contract.md   结构契约 —— 必备区块、配色表、类名表、文案规范
③ scripts/verify_doc.py     强制校验 —— 七组检查，不通过就是没做完
```

**核心原则**：你不是在"写一个 HTML"，你是在"往一副固定骨架里填内容"。骨架不可改，内容可自由。

---

## 何时用哪套文体

| 用户意图 | 文体 | 章节数 |
|---|---|---|
| 研究某项 AI 技术 / 某个开源项目，要有论证 | **A. 技术/项目深度研究** | 8—12 |
| 快速了解一个项目，要点式 | **B. 项目速览卡片** | 5—7 |
| 自己动手做过，要总结经验与踩坑 | **C. 实践复盘 / 踩坑总结** | 6—9 |
| 读了论文/文档，要输出解读 | **D. 论文 / 资料解读** | 6—8 |

四套骨架的详细章节编排见 `references/html-contract.md` 第六节。章节数是参考值，**按内容增减，但编号必须连续**。

---

## 工作流

### Step 1 · 定文体与骨架（不要跳过）

先确定用哪套文体，列出章节清单（每章一句话说明它回答什么问题）。如果用户没说清，先问一句：这份文档是给谁看的、想让人读完记住什么。

**内容标准**（与文体无关）：
- **论点驱动，不是资料堆砌**。先有 3—8 条核心判断，每章服务于某条判断。
- **正反证据同列**。给数据标注来源 + 年份；证据强度需要时标 `[一手]` `[二手]` `[建模]`。建模值与实测值必须显式区分。
- **理论要能推出工程动作**，不要只做比喻。
- **给出可执行物**：检查清单、决策树、步骤条、反模式表、对比矩阵。

### Step 2 · 读契约（首次必读，之后可跳）

```bash
# 首次使用或不确定组件用法时读这两个文件
references/html-contract.md    # 结构 / 配色 / 类名 / 文案 / 四套骨架
references/svg-recipes.md     # 十二种 SVG 图表配方 + 坐标公式 + 错误速查
```

### Step 3 · 逐章写片段文件

**每个章节写成一个独立片段文件**（`ch01.html`、`ch02.html`…），不要一次写完整文档。

```html
<!-- ch01.html -->
<section id="s01" data-nav="摘要">
  <h2><span class="num">01</span>摘要</h2>
  <p class="sub">这一章回答什么问题。</p>
  ……
  <div class="verdict">
    <h4>本章判断</h4>
    <p>……</p>
  </div>
</section>
```

**片段的硬要求**：
- `id` 按 `s01` `s02` 连续两位补零；`data-nav` 写章节显示名（编号由脚本自动加）
- 只用 skeleton 里已定义的 class（`verify_doc.py [6]` 会拦自造类名）
- 只用配色表里的 hex；**文字一律用 `-t` 文字版，色块用原色**
- 图表用 `<figure><div class="fig-box"><svg viewBox="0 0 960 H">…</svg></div><figcaption>` 三层结构
- 位图先写相对路径占位，Step 5 用脚本内嵌

**写 SVG 前先写出轴换算式**（`y = y_bottom − (v−v_min)/(v_max−v_min) × (y_bottom − y_top)`），逐点核对坐标，**不许凭手感摆点**——bbox 检查只证明"在框内"，不证明"在正确高度"。

**分段写长章节**：文件末尾放 `<!--NEXT-->` 标记，用 `Edit` 每次把标记替换为「新内容 + 标记」，最后一次替换为结尾标签。一次写完超长内容容易出错。

### Step 4 · 装配

```bash
cd ~/.workbuddy/skills/ai-research-doc

python3 scripts/build_doc.py OUT.html \
  --title   "文档标题（≤40 字，陈述句）" \
  --kicker  "AI 技术研究" \
  --lead    "导语。第一句必须自带结论，不写「本文介绍了……」" \
  --date    2026-12-04 \
  --author  "作者" \
  --tagline "一句话定位" \
  --copyright "研发中心" \
  --sections ch01.html ch02.html ch03.html
```

`build_doc.py` 从 skeleton 读骨架、生成目录、替换 meta、**并断言结构标记唯一**（防止"输出当模板"导致内容静默翻倍）。

**页脚版权**：`--copyright` 省略时默认「研发中心」，年份自动取 `--date` 的前四位，渲染为页脚右侧的「© 2026 研发中心」。日期识别不出年份时退化为「© 研发中心」。

### Step 5 · 内嵌位图（仅当有位图时）

```bash
python3 scripts/embed_images.py OUT.html
```

单张超 300KB 会警告并跳过——先压缩再内嵌。**能用 SVG 表达的绝不贴图**；位图只用于论文原图、真实截图等 SVG 表达不了的场景。

### Step 6 · 静态自检（不可跳过）

```bash
python3 scripts/verify_doc.py OUT.html
```

| 段 | 检查 | 抓什么 |
|---|---|---|
| `[1]` | 标签栈 | 错配 / 未闭合 / 游离闭合 |
| `[2]` | SVG 文本溢出 | `<text>` 超出 viewBox |
| `[2b]` | SVG 良构 + 数值属性 | `x="601.5-62"` 被浏览器静默丢弃；裸 `&` |
| `[3]` | 结构 | 必备区块、章节/图号连续性、目录锚点、占位符、结构唯一性 |
| `[4]` | 配色 | 表外 hex；语义原色当文字用（应为 `-t`） |
| `[5]` | 零依赖 | 外部资源、外链图片、相对路径图片、缺 `alt`、含 `<script>` |
| `[6]` | 类名 | 自造 class（风格漂移的直接原因） |
| `[7]` | 对比度 | 文字色对纸白底 <3.0 |

`[4]` `[6]` 默认是警告，加 `--strict` 判失败。**exit 0 才算过**。

### Step 7 · 渲染验证（文档含 SVG 时必做）

静态检查只证明"结构合法"，证明不了"画出来了"。用 `html-render-verify` 技能或本技能自带的渲染检查：

```bash
NODE_PATH=~/.workbuddy/binaries/node/workspace/node_modules \
  node scripts/verify_render.js OUT.html _verify_shots
# node 小版本号会变，报 "no such file" 时先 ls ~/.workbuddy/binaries/node/versions/
```

渲染检查五组：**逐图几何**（内容包围盒 vs viewBox）、**元素叠压**（文字压文字 / 描边穿过文字）、**对比度**（真实 computed style）、**窄视口横向溢出**（1440/1024/768/420 四档）、**逐图截图**。

**拿到截图后必须用 Read 工具逐张读图目视核对**。四件静态检查抓不到的事，只能靠看：

1. **白字落浅底 / 浅灰落白底**——文字隐形，bbox 照样"在框内"
2. **图例提到的线/标记在图上是否真的存在**
3. **数据点高度与标注数值是否自洽**（先量出 100% 点与 0% 点的 y，再用换算式反算）
4. **轴刻度标签是否错位**（如把 "100" 误写在底部与 "0" 并列）

**截图必须在宽视口（≥1440px）下进行**——窄视口下 `.fig-box` 的横向滚动会把宽图截成左侧一条，造成"图被裁掉"的假象。

### Step 8 · 展示

用 `present_files` 打开 HTML。**本技能只产出本地 HTML，不发布**——用户要发布时再显式说，由 `share-doc-publish` 接手（它会读本文档的 `h1` 作标题、`lead` 作摘要）。

---

## 硬约束速查

| 约束 | 说明 |
|---|---|
| 零外部依赖 | 无 CDN 字体 / 图标库 / 图表库 / 外链图片；`[5]` 会拦 |
| 图表 SVG 优先 | 手写 `viewBox="0 0 960 H"`；位图仅兜底且必须 base64 内嵌 |
| 不写 `<script>` | 纯静态；交互需求用 CSS（`:target` / `<details>`）解决 |
| 只用登记的 class | 自造类名 = 风格漂移，`[6]` 会拦 |
| 只用配色表的 hex | `[4]` 会拦表外颜色 |
| 文字用 `-t` 版语义色 | 原色只给色块/描边，`[4]` `[7]` 会拦 |
| 文字对比度 ≥3.0 | 灰阶用 `--ink/--ink2/--ink3`，不要 `#7A8089` 这类浅灰 |
| 章节 id 连续 | `s01` `s02`…；图号从 1 连续 |
| 每图有 figcaption | 格式 `<b>图 N · 标题。</b>说明。来源：…` |
| 并列对比图共用纵轴 | 各自"舒展"刻度会把量级差画反 |

---

## 常见坑（按踩中频率排序）

1. **拿输出文件当模板** → 内容静默翻倍。永远用 `build_doc.py` 从 skeleton 读骨架。
2. **坐标属性写算式**（`x="601.5-62"`）→ 浏览器静默丢弃，元素跑到 (0,0)。只写数字。
3. **SVG 裸 `&`**（`P&L`）→ XML 解析失败。写 `&amp;`。
4. **白字落浅底** → 文字隐形，静态检查与 bbox 全抓不到。一律「浅底 + `-t` 深字」。
5. **语义色当小字用** → 对比度不够（琥珀对白底仅 2.5）。文字一律用 `-t`。
6. **`code{white-space:nowrap}`** → 列表里多个 `<code>` 连排会撑破页面。用 `overflow-wrap:anywhere`。
7. **grid/flex 子项缺 `min-width:0`** → `svg{min-width:600px}` 被继承，整列被撑破。skeleton 已加，自造容器时要补。
8. **粘性导航压住锚点标题** → `section{scroll-margin-top:24px}`（skeleton 已加）。
9. **图例承诺了却没画** → 删元素时先搜图例文案。
10. **相邻标签叠字** → 锚点间距 < 各自半宽之和时垂直错层或改左右锚点。
11. **数据点凭手感摆** → 先写换算式再逐点核对，最后目视复核。
12. **窄视口截图** → 图被截成一条的假象。宽视口截图。
13. **长文生成混入无意义英文碎片**（如 `fortle`、半句拼音）→ 剥掉 `<style>/<pre>/<code>/<svg>` 后统计出现 1 次的英文 token，逐个定位改写。

---

## 文件清单

```
assets/skeleton.html          ★ 视觉唯一来源（CSS 变量 + 组件类 + 占位符）
assets/example.html           已通过全部自检的完整样例（可直接打开看效果）
assets/example-ch01.html      样例章节片段：指标卡 + 条形图 + 步骤条 + 判断框
assets/example-ch02.html      样例章节片段：分层架构图 + 语义卡片 + 表格
references/html-contract.md   结构契约 / 配色表 / 类名表 / 文案规范 / 四套文体骨架
references/svg-recipes.md     12 种 SVG 图表配方 + 坐标公式 + 错误速查
scripts/build_doc.py          骨架 + 章节片段 → 成品（含结构唯一性断言）
scripts/embed_images.py       相对路径图片 → base64 内嵌
scripts/verify_doc.py         七组静态自检（零依赖）
scripts/verify_render.js      五组渲染检查（需 puppeteer-core + 本机 Chrome）
```

**写第一份文档前，先打开 `assets/example.html` 看一眼实际效果**，再对照
`example-ch01.html` / `example-ch02.html` 理解章节片段的写法——这比读契约文档快。

## 与其他技能的分工

| 技能 | 何时用 |
|---|---|
| **ai-research-doc**（本技能） | 短中篇研究成果 → 统一风格单文件 HTML |
| `deep-research-html-report` | 需要 13 章严密论证的长篇深度研究报告（同样零依赖，但文体更重） |
| `share-doc-publish` | 把已产出的本地 HTML 发布成公开链接 + 站点卡片 |
| `html-render-verify` | 通用 HTML 渲染验证（不限于本文档风格） |
