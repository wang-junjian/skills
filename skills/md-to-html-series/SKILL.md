---
name: md-to-html-series
description: 把一组 Markdown 批量生成为零外链、浅色主题的单文件 HTML 系列：Mermaid 代码块在无头浏览器中预渲染为静态 SVG（不依赖 Mermaid.js CDN），图表自适应容器宽度并可点击放大平移，自动生成侧栏目录，多篇时加 --index 生成系列导航页；适合把文档、方案、手册、教程转成可离线打开或分发的 HTML。当用户要求「把 Markdown 转成 HTML」「把这个目录的文档生成 HTML 文档」「批量生成 HTML 系列页面」时使用。不适用于需要部署上线的网站或非 Markdown 源文档（PDF/DOCX 需先转 Markdown）。
agent_created: true
license: MIT
metadata:
  version: "0.1.0"
  author: wang-junjian
---

# Markdown 系列 → 单文件 HTML（md-to-html-series）

把任意目录下的一篇或多篇 Markdown 生成为同目录同名的单文件 HTML；多篇系列可再加 `--index` 额外生成系列导航页 `index.html`（**默认不生成**；仅 1 篇 Markdown 时不需要导航页，即使传 `--index` 也会跳过）。每个 HTML 自包含（内联 CSS、内联 SVG、一份极简内联放大脚本），不联网、无 CDN、无外链图片，可直接双击打开或离线分发。适用于任意主题的单个文档或文档系列（复盘、方案、手册、教程），不绑定任何项目目录或业务模块。

## 输入与产物

输入：
- 一个目录下的 `*.md`；可含被 Markdown 以图片语法引用的本地 `*.svg`（如与 md 同目录的 `arch.svg`，生成时内联进页面）；
- 可选 `series.json`（缺省自动取 `<dir>/series.json`，没有也能零配置生成）。

产物（默认输出到 Markdown 同目录，可用 `--out-dir` 改）：
- 每篇 Markdown 对应的 `<同名>.html`（始终生成）；
- 系列导航页 `index.html`：**只在传 `--index` 且文档数 ≥ 2 时生成**，默认不生成。文档里的「← 系列目录 / 返回系列目录」链接与它同生同灭：生成 index 时写入，不生成时不渲染（避免死链）。

`series.json` 字段（全部可选）：

| 字段 | 作用 |
| --- | --- |
| `title` / `lead` | 系列标题与导语（导航页与页首） |
| `kicker` / `index_kicker` | 正文页左上角小标 / 导航页小标 |
| `generator` | 页脚署名（默认 `md-to-html-series`） |
| `default_group` | 未登记 md 的默认分组名（默认 `文档`） |
| `groups[].name` / `groups[].items[]` | 分组名与条目；条目可写 `{"file","blurb"}` 对象，也可直接写文件名 |

## 触发场景

- 用户给出一个目录或一组 Markdown（哪怕只有一篇），要求「转成 HTML / 生成 HTML 文档 / 做成可离线打开的文档」；
- 需要把多篇 Markdown 做成带导航页的系列文章页面（此时加 `--index`）；
- 需要把含 Mermaid 图（流程图、时序图、ER 图等）或内嵌 SVG 的 Markdown 变成不依赖 Mermaid.js CDN 的静态页面；
- 已有 Markdown 系列更新后，需要批量刷新全部 HTML 并校验是否过期。

不适用：需要部署上线的网站；非 Markdown 源文档（PDF/DOCX/Word 先转成 Markdown 再使用本技能）。

## 操作步骤

### 步骤 1：检查环境与依赖

```bash
python3 -c "import markdown_it; print(markdown_it.__version__)"
node -v
```

- Python 依赖 `markdown-it-py`，缺失时执行 `pip install markdown-it-py`。
- 仅当文档里出现 mermaid 代码块时才需要 Node 环境：`mermaid`、`puppeteer-core` 所在的 node_modules 与系统 Chrome/Chromium；脚本按 `MERMAID_NODE_MODULES` → 脚本同级 node_modules → 当前目录 node_modules → `NODE_PATH` → 常见本机全局目录的顺序查找，Chrome 可用 `CHROME_PATH` 指定，Node 可用 `NODE_BIN` 指定。全部离线使用，不联网安装。

### 步骤 2：（可选）编写 series.json

只有需要导航页分组/简介、或自定义标题、导语、署名时才写；放到 `<dir>/series.json` 或任意路径经 `--config` 传入。不生成导航页时主要用到 `title`、`kicker`、`generator`。示例：

```json
{
  "title": "示例系列",
  "lead": "一句话导语",
  "groups": [
    {
      "name": "一 · 基础",
      "items": [
        {"file": "01-intro.md", "blurb": "导航页上的一句话简介"},
        "02-advanced.md"
      ]
    }
  ]
}
```

未在 `groups` 登记的 md 会自动归入 `default_group` 分组，不会漏文档。

### 步骤 3：生成

```bash
# 单个文档（默认不生成导航页）
python3 .agents/skills/md-to-html-series/scripts/build_series.py --dir <Markdown 目录>

# 多篇系列：加 --index 才会生成系列导航页 index.html
python3 .agents/skills/md-to-html-series/scripts/build_series.py --dir <Markdown 目录> --index
```

参数（脚本：[scripts/build_series.py](scripts/build_series.py)）：
- `--dir`：Markdown 目录（缺省当前目录）；
- `--index`：额外生成系列导航页 `index.html`（默认不生成；文档数 ≥ 2 才生效，单篇会自动跳过并提示）；
- `--config`：series.json 路径（缺省 `<dir>/series.json`，存在才用）；
- `--out-dir`：输出目录（缺省与 Markdown 同目录；跨目录输出时 Markdown 仍是唯一事实源）；
- `--cache-dir`：Mermaid 缓存根目录（默认 `$MD_TO_HTML_CACHE` 或 `~/.cache/md-to-html-series`，缓存文件在 `mermaid/<key>.svg`）；
- `--check`：只校验现有 HTML 是否与 Markdown 同步（不写文件，忽略生成时间行；是否校验 index 与本次是否带 `--index` 一致），过期或缺失时退出码 1。

生成成功后标准输出每篇的图数、预计阅读时长与源文件 sha256；任何自检问题会逐条列出并退出码 1。

### 步骤 4：真实浏览器验收（必做）

```bash
node .agents/skills/md-to-html-series/scripts/verify_render.js --dir <HTML 目录> --shots <截图目录>
```

（脚本：[scripts/verify_render.js](scripts/verify_render.js)，复用同一套 node_modules 与 Chrome；`--widths` 默认 `1440,1024,768,390`。）它逐页检查：
- 多宽度下无页面级横向溢出、无图框级横向滚动（图表自适应容器宽度）、SVG 不超出图框；
- 有图页面恰好内联 1 份放大脚本，且有放大层与「点击放大」角标；无图页面不带脚本；
- 点击图框 → 弹层打开且图确实放大、正文滚动锁定；`+`、`1:1`、`适应窗口` 百分比变化正确；拖拽有效；`Esc` 关闭后 SVG 回到原图框且样式还原；
- 全程无控制台/页面报错；`--shots` 另存弹层截图供目视确认。

### 渲染与转换规则（排障时看）

- 首个 h1 进页首 hero 不重复；`## 目录` 整段跳过，由自动侧栏目录（h2+h3、GitHub 风格锚点）替代；
- 文首第一个引用块渲染为 `.doc-meta` 元信息卡，其余引用块为 `.callout` 提示框；表格包 `.tw` 横向滚动容器；紧邻 h2 或文末的分隔线丢弃；
- mermaid 代码块由 [scripts/render_mermaid.js](scripts/render_mermaid.js) 在无头 Chrome 中用 `htmlLabels:false` 渲染为纯 SVG 文本（无 foreignObject、不依赖页面内 Mermaid.js），按「RENDER_VERSION + 源码」哈希缓存，图下折叠区保留原源码；改主题配色或布局后把脚本顶部 `RENDER_VERSION` +1 使缓存失效；
- 本地内嵌 SVG 做 id 名称空间化后内联；所有内联 SVG 自适应容器宽（`width=100%`、`max-width` 封顶固有宽），点击弹出浅色放大层（初始按窗口放大、滚轮以光标为锚点缩放、拖拽平移、双击切 1:1、触屏捏合、Esc/点遮罩关闭），打印样式隐藏弹层并保持整图单栏；
- 本地 `*.md` 链接改写为 `*.html` 并保留锚点；指向被内嵌 `.svg` 的链接改写到承载它的页面；外链自动加 `target="_blank" rel="noopener"`；
- 生成后自动自检：禁止外链资源与多余脚本、禁止占位符残留、全部 `#锚点` 与跨页链接可解析、图号连续且每图有图注；正文残留 `**` 会尝试配对修复，无法配对时输出警告；
- Markdown 是唯一事实源，HTML 是派生产物，不要手改 HTML；改 Markdown 后重跑生成命令即可。

## 完成定义（Verification）

1. 生成命令退出码 0，自检无问题、无警告（有警告须逐条说明）；
2. `--check` 输出 `OK：N 个 HTML 与 Markdown 同步`；
3. `verify_render.js` 输出 `PASS` 且退出码 0（无 `index.html` 时自动只验收各篇文档）；抽看 `--shots` 截图确认浅色风格、侧栏目录、图内文字清晰、弹层放大正常；
4. 交付时向用户说明生成目录、篇数与图数、是否生成了导航页（`--index`）、重跑命令；是否纳入版本管理由用户决定。