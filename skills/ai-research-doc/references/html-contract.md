# HTML 契约（结构 / 配色 / 组件 / 文案）

> 本文件是 `assets/skeleton.html` 的说明书。**skeleton 是风格的唯一来源**，本文件解释每个部件怎么用、什么时候用、不能用成什么样。
> 自检脚本 `scripts/verify_doc.py` 会按本文件的规则逐条校验。

---

## 一、文档必备结构（缺一即不通过）

```
<!DOCTYPE html>
<html lang="zh-CN">
<head>  charset / viewport / <title> / <meta description> / <style>  </head>
<body>
  <header class="hero">   kicker + h1 + lead + meta（日期 / 作者 / 定位 / 技术声明）
  <nav>                   目录锚点（指向每个 section 的 id）
  <main><div class="wrap">
    <section id="sNN" data-nav="章节名">  …  </section>   × N
  </div></main>
  <footer>                左：文档标题　右：<span class="copy">© 年份 版权主体</span>
</body>
</html>
```

**硬性要求**

| 项 | 规则 |
|---|---|
| `<title>` | 与 `h1` 同文（发布时 `--title` 优先取 `h1`） |
| `<meta name="description">` | 填 `lead` 原文，≤160 字 |
| `section` id | `s01` `s02` … 两位补零、连续 |
| `section` 的 `data-nav` | 目录显示名，格式 `NN 章节名`（编号由脚本自动加） |
| 目录锚点 | 每个 `section` 必须有且只有一个对应 `<a href="#sNN">` |
| 图号 | `figcaption` 里写 `<b>图 N</b>` 或 `<b>图 N · 说明</b>`，N 从 1 连续 |
| 唯一性 | `<main>` / `<footer>` / `</body>` / `<header class="hero">` 各只出现 1 次 |
| 页脚版权 | 右侧 `<span class="copy">© 年份 版权主体</span>`；年份取 `--date` 前四位，主体由 `--copyright` 给（默认「研发中心」） |
| 占位符 | 成品中不得残留 `<!--PLACEHOLDER-->` / `TODO` / `__DOC_*__` |

---

## 二、配色表（SVG 内 fill/stroke 只允许用这些 hex）

### 纸面与文字

| 变量 | hex | 对白底对比度 | 用途 |
|---|---|---|---|
| `--paper` | `#FBFAF7` | — | 页面底 |
| `--card` | `#FFFFFF` | — | 卡片底 |
| `--ink` | `#16181D` | ≈9.9 | 正文 / 标题 / SVG 主文字 |
| `--ink2` | `#333941` | ≈4.2 | 导语 / 表头 / 图注强调 |
| `--ink3` | `#4A505A` | ≈3.0 | 图注 / meta / 来源 / **坐标轴标签** |
| `--line` | `#E3DFD6` | — | 常规描边 / 表格线 |
| `--line2` | `#EFEBE2` | — | 斑马纹 / 浅分隔 / 参考虚线 |

> **禁止**使用 `#7A8089` 这类浅灰当第三级文字色——对纸白底只有 1.96:1，正文与轴标签都会发虚。

### 语义色（两层，务必分清）

| 语义 | 原色（**只用于色块/底纹/描边**） | 文字版（**凡当文字用一律用它**） | 浅底 | 浅底描边 |
|---|---|---|---|---|
| 琥珀（主强调） | `--amber` `#B45309` | `--amber-t` `#8F3F06` | `--amberbg` `#FBF1E4` | `--amberline` `#EBD9BF` |
| 绿 | `--green` `#2E7D32` | `--green-t` `#1B5820` | `--greenbg` `#EAF4EA` | `--greenline` `#CFE3CF` |
| 蓝 | `--blue` `#2F6FB0` | `--blue-t` `#1F5288` | `--bluebg` `#E9F1F9` | `--blueline` `#CBDCEE` |
| 青 | `--teal` `#0F766E` | `--teal-t` `#0A5750` | `--tealbg` `#E6F2F1` | `--tealline` `#C6DFDC` |
| 紫 | `--purple` `#6D3FB5` | `--purple-t` `#5A3099` | `--purplebg` `#F0EAF9` | `--purpleline` `#DCCEEF` |
| 红 | `--red` `#B3261E` | `--red-t` `#8E1C16` | `--redbg` `#FBEAE8` | `--redline` `#F0CFCB` |

**判定口诀**：这个颜色是"一块颜色"还是"一行字"？
- 一块颜色（`<rect fill>`、`<circle fill>`、`stroke`、卡片底）→ 用**原色**
- 一行字（SVG `<text fill>`、药丸标签、章节号、`.kicker`）→ 用 **`-t` 文字版**

> 中色调色块（琥珀/蓝/青/绿）配**白字**不过 3.0。**一律改成「浅底 `*bg` + 深字 `-t`」**，不要用深色块压白字。

### 配色纪律

- **一个主强调色**：琥珀。其余五个是分类色，同一文档里同一语义只用同一个颜色。
- 语义固定：绿=通过/收益/下降，红=风险/失败/上升，蓝=技术/结构，青=流程/数据，紫=治理/抽象，琥珀=判断/要点。
- **不要引入表外颜色**。需要新语义时，先在 skeleton 的 `:root` 里加变量并同步本表，再使用。

---

## 三、组件清单（只用这些 class）

### 布局

| class | 用途 | 注意 |
|---|---|---|
| `.wrap` | 页面内容容器 | 已由 skeleton 布好，章节内容不要自己再套 |
| `.grid2` / `.grid3` | 两栏 / 三栏并列 | 子项已 `min-width:0`；窄屏自动单列 |
| `.card` | 白底卡片 | 可叠加语义色类 `.amber/.green/.blue/.teal/.purple/.red` |
| `.verdict` | 章节末尾的判断框 | 每章至多一个，是"这一章的结论" |
| `.callout` | 中性提示框 | 补充说明、注意事项 |
| `.axis` | 自定义横向分栏（配合 SVG 的对照布局） | 子项需 `min-width:0`（skeleton 已加） |

### 文字

| class | 用途 |
|---|---|
| `.kicker` | 页首小标签（大写、琥珀、字距宽） |
| `.lead` | 页首导语，18px |
| `.sub` | 章节副标题，紧跟 `h2` 之后 |
| `.meta` | 页首元信息行（日期 / 作者 / 一句话定位 / 技术声明） |
| `.src` | 图注或段落下的来源行 |
| `section>h2 .num` | 章节编号（琥珀、13px） |
| `footer .copy` | 页脚右侧版权行，`white-space:nowrap` 防「© 年份」与主体被拆开 |

### 数据

| class | 用途 |
|---|---|
| `.stat` + `.v` + `.u` | 大数字 + 单位（`.v` 30px 粗体，`.u` 12.5px） |
| `.tag` / `.pill` | 药丸标签，可叠语义色类 |
| `.kv`（`dl`） | 键值事实列表，左列定宽 |
| `.steps`（`ol`） | 带编号圆点的步骤条（上手路径 / 落地顺序） |
| `.tw` + `table` | 表格；`.tw` 负责窄屏横向滚动 |
| `td.num` / `th.num` | 数值列右对齐 + 等宽数字 |

### 图表

| class | 用途 |
|---|---|
| `figure` | 图表容器（`min-width:0` 已加） |
| `.fig-box` | 白底圆角框 + 窄屏横向滚动 |
| `figcaption` | 图注，格式 `<b>图 N · 标题。</b> 说明文字。` |
| `svg` | 手写图表，`viewBox="0 0 960 H"`，`min-width:600px` 由 CSS 保证 |

### 常用组合

```html
<!-- 章节标准开头 -->
<section id="s03" data-nav="架构与数据流">
  <h2><span class="num">03</span>架构与数据流</h2>
  <p class="sub">一句话说明这一章回答什么问题。</p>
  …
  <div class="verdict">
    <h4>本章判断</h4>
    <p>……</p>
  </div>
</section>

<!-- 并列对比 -->
<div class="grid2">
  <div class="card blue"><h3>方案 A</h3><p>…</p></div>
  <div class="card teal"><h3>方案 B</h3><p>…</p></div>
</div>

<!-- 关键数字 -->
<div class="grid3">
  <div class="card"><div class="stat"><span class="v">3.2×</span><span class="u">吞吐提升</span></div></div>
  <div class="card"><div class="stat"><span class="v">−41%</span><span class="u">P99 延迟</span></div></div>
  <div class="card"><div class="stat"><span class="v">12</span><span class="u">生产案例</span></div></div>
</div>

<!-- 图表标准写法 -->
<figure>
  <div class="fig-box">
    <svg viewBox="0 0 960 320" role="img" aria-label="图 1 的无障碍描述">
      …
    </svg>
  </div>
  <figcaption><b>图 1 · 标题。</b>说明文字；数据来源：<span class="src">…</span></figcaption>
</figure>
```

---

## 四、文案规范

| 位置 | 规范 |
|---|---|
| `kicker` | 2—5 个词，全大写由 CSS 处理。例：`AI 技术研究` / `实践复盘` / `论文解读` / `项目速览` |
| `h1` | ≤40 字（发布链路的目标区间 20—40），陈述句，不加书名号 |
| `lead` | 2—3 句，≤160 字。**第一句必须自带结论**，不写"本文介绍了……" |
| 章节标题 | ≤16 字，动宾或名词短语，不用问句 |
| `.sub` | 一句话，≤40 字，说明本章回答什么问题 |
| `figcaption` | `<b>图 N · 标题。</b>` + 1—2 句说明 + 来源。**图例里提到的线/色块，图上必须能找到** |
| 来源标注 | 格式：`来源：机构/作者，年份`；可点则加 `<a>`；证据强度需要时标 `[一手]` `[二手]` `[建模]` |
| 数字 | 正文写阿拉伯数字 + 单位；表格数值列用 `td.num`；不要写"大约三成"这类模糊表述 |
| 术语 | `Agent`→智能体、`Sub-agent`→子智能体、`Multi-agent`→多智能体、`Workflow`→工作流；Prompt/Token/Context 等无标准译名的保留英文 |

---

## 五、零依赖与图片内嵌

**允许**：系统字体栈、`<style>` 内联 CSS、手写 SVG、`data:` URI 图片/字体。

**禁止**（`verify_doc.py` 会拦）：

- 任何 `http(s)://` 的 `<link>` / `<script src>` / `<img src>` / `@import` / `url()`
- 任何相对路径的 `<img src="figs/x.png">`（单文件要求，位图必须 base64）
- CDN 字体（Google Fonts）、图标库（Font Awesome）、图表库（Chart.js / ECharts / mermaid）

**位图使用流程**（仅当 SVG 表达不了，如论文原图、真实截图）：

```bash
# 1) 写文档时先用相对路径占位
#    <img src="figs/arch.png" alt="架构截图">
# 2) 收尾时一键内嵌
python3 scripts/embed_images.py doc.html
# 3) 自检确认无外链
python3 scripts/verify_doc.py doc.html
```

**位图纪律**：单张 ≤300KB（超出先压缩）；`alt` 必填；同一概念优先重画为 SVG 而非贴图。

---

## 六、四种文体骨架

四套骨架共用同一套视觉与组件，只是章节编排不同。章节数是**参考值**，按内容增减，但**编号必须连续**。

### A. AI 技术 / 项目深度研究（8—12 章）

```
01 摘要：N 条核心判断          ← 只读一页也能用（.verdict 或编号列表）
02 问题界定：X 到底解决什么     ← 含概念分野表 / 判别式
03 架构与数据流                ← 主架构 SVG + 逐组件展开
04 关键机制拆解                ← 2—3 个核心机制，各配一张图
05 能力实测与证据              ← 证据表（含反证据与证据强度列）
06 与同类方案对比              ← 对比矩阵表 + 选型决策树 SVG
07 局限与失效边界              ← 已知问题 / 不适用场景
08 落地路径                    ← .steps 步骤条 + 成熟度阶梯 SVG
09 结论与判断                  ← 明确标注"这是观点不是共识"
10 参考来源                    ← ol.refs，按一手/二手分组
```

### B. 项目速览卡片（5—7 章，短篇）

```
01 一句话定位                  ← .kv 键值表：作者/协议/语言/活跃度/Star
02 核心能力                    ← .grid2 或 .grid3 卡片
03 架构速览                    ← 单张主图 SVG
04 上手路径                    ← .steps + 代码块
05 同类对比                    ← 表格
06 适用与不适用                ← .grid2（绿/红卡片）
07 参考                        ← ol.refs
```

### C. 实践复盘 / 踩坑总结（6—9 章）

```
01 背景与目标                  ← 数字化的目标（.stat）
02 做法                        ← 关键决策 + 架构图
03 踩坑清单                    ← ★核心：表格「症状 / 根因 / 修法 / 验证状态」
04 效果数据                    ← 前后对比 SVG + .stat
05 可复用清单                  ← 检查清单 / 决策树
06 结论                        ← .verdict
07 参考                        ← ol.refs
```

### D. 论文 / 资料解读（6—8 章）

```
01 论文主张                    ← 问题 / 主张 / 结论三段式
02 方法                        ← 关键图复刻为 SVG（保留原图时内嵌位图）
03 关键结果                    ← 图表复刻 + 数据表
04 与既有工作的关系            ← 对比表
05 我的判断                    ← 优点 / 局限 / 适用条件（.grid2）
06 可借鉴的做法                ← 能直接搬到工程里的点
07 参考                        ← ol.refs
```

---

## 七、交付前自检清单

```bash
python3 scripts/verify_doc.py doc.html          # 静态：结构/配色/对比度/SVG/零依赖
# 含 SVG 时追加真实渲染（见 SKILL.md Step 5）
```

| 检查 | 脚本段 | 抓什么 |
|---|---|---|
| 标签栈 | `[1]` | 错配 / 未闭合 / 游离闭合 |
| SVG 文本溢出 | `[2]` | `<text>` 超出 viewBox |
| SVG 良构 + 数值属性 | `[2b]` | `x="601.5-62"` 这类被浏览器静默丢弃的算式；裸 `&` |
| 结构 | `[3]` | 章节/图号连续性、目录锚点、占位符、结构唯一性 |
| 配色 | `[4]` | 表外 hex；文字用了原色而非 `-t` |
| 零依赖 | `[5]` | 外部资源、外链图片、相对路径图片 |
| 类名 | `[6]` | 自造 class（风格漂移的直接原因） |
| 必备区块 | `[7]` | `lang` / `viewport` / `title` / `hero` / `nav` / `main` / `footer` |
