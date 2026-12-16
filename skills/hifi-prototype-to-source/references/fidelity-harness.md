# 保真度验证手册（基线采集 → 像素比对 → 差异反查）

## 工具一览（均在 `<skill>/scripts/`，技能根目录 `npm install` 一次即可）

| 脚本 | 作用 |
|---|---|
| `static-server.mjs <原型目录> <端口>` | 静态服务器（支持 history 路由回退 + 嵌套路由相对资源回退），默认 4174 |
| `capture.mjs` | Playwright 采集：每个 state 产出 `<id>.png / .txt / .dom.txt / .html` 与 `_capture.json` |
| `compare.mjs` | 与基线比对：产出 `report.json`、`report.md`、`<id>.diff.png` |
| `region-diff.mjs <base.png> <actual.png> <outPrefix> [x,y,w,h ...]` | 局部区域放大比对 |
| `probe-point.mjs` | 差异坐标反查：在原型/实现两边输出该点命中元素及祖先链的几何与样式 |
| `extract-icons.cjs` | 从原始 bundle 提取内联 SVG 图标字典（见 `reverse-engineering.md`） |

## 标准流程

```bash
# 0) 技能依赖（一次）
cd <skill> && npm install

# 1) 原型静态服务（4174）——记录基线
node <skill>/scripts/static-server.mjs "<原型目录>" 4174 &

# 2) 写 states 文件（见 assets/states.example.json）
#    每个 state：{ id, path, actions[], settle? }
node <skill>/scripts/capture.mjs --base http://localhost:4174 \
  --states states.json --out baseline \
  --session "org-admin:session=1" \
  --time 2026-12-16T10:00:00+08:00

# 3) 源码工程 dev（5173）或 preview（4175），逐组件还原并循环：
node <skill>/scripts/capture.mjs --base http://localhost:5173 \
  --states states.json --out actual --only state-id \
  --session "org-admin:session=1"
node <skill>/scripts/compare.mjs --base baseline --actual actual --out reports --only state-id

# 4) 生产构建回归（最终验收必须做这一步）
cd <project> && npm run build && npm run preview &
node <skill>/scripts/capture.mjs --base http://localhost:4175 --states states.json --out actual --session "org-admin:session=1"
node <skill>/scripts/compare.mjs --base baseline --actual actual --out reports
```

参数说明：

- `capture.mjs`：`--session "key=value"`（多个用 `;;` 分隔，写入 localStorage，用于绕过原型登录门）、`--time <ISO>`（冻结 `Date.now()` 与 `new Date()`，默认 `2026-12-16T10:00:00+08:00`）、`--loading-selector`（默认 `#app-loading`，不存在时不阻塞）、`--width/--height`（默认 1920×1080，DPR=1）、`--channel chrome`（需要本机 Chrome；无 Chrome 时用 `--channel chromium` 并 `npx playwright-core install chromium`）。
- `compare.mjs`：`--only a,b`；默认通过条件 = `softDiff===0 || strictRatio<=0.05%` 且文案一致；`--strict true` 要求 `strictDiff===0`。
- `states` 里的 actions 支持：`click`（CSS 选择器）、`clickText`（+`exact`）、`clickRole`（+`name`）、`hover`、`fill{selector,value}`、`press`、`eval`、`wait`；每步后默认等 500ms，可用 `settle` 覆盖；状态级 `settle` 控制最终稳定等待。

## state 设计原则

一个页面至少覆盖：

1. 默认落地态；
2. 每一个切换类交互（页签/维度/单选项）的**首个渲染结果**（尤其表格列宽重排、图表尺寸变化）；
3. 弹窗 / 抽屉 / 菜单展开态（默认值、空态、已有数据态）；
4. 空数据 / 无匹配 / 分页第 2 页等边界态（视模块复杂度取舍，但至少要有 1 个）。

命名建议：`<页面>-<变体>`（如 `mine-default`、`pool-default`、`overview-default`、`create-dialog`）。

## 判定口径

- **文案快照**（`<id>.txt`）：`document.body` 内可见文本节点逐行归一化，是最重要的门禁（`textMissing/textExtra` 必须为空）。
- **严格差异** `strictDiff`：`pixelmatch({ threshold: 0, includeAA: true })`，任意 RGB 不同即算。
- **宽松差异** `softDiff`：`pixelmatch({ threshold: 0.1, includeAA: false })`，忽略抗锯齿的肉眼差异。
- 样板实测水平：7 个状态 `strictDiff` 1~8 px / 2,073,600 px（0.0001%~0.0004%），`softDiff = 0`，文案一致。把「≤0.001% 且 softDiff=0 且文案一致」作为可接受收口线；若某状态超线，必须定位到具体元素修复。

## 差异反查流程（逐像素级）

1. 用脚本列出差异像素坐标与两侧 RGB（可直接在 `compare.mjs` 产物上跑一段 node，或 `region-diff.mjs` 放大）。
2. 把坐标喂给 `probe-point.mjs`：
   ```bash
   node <skill>/scripts/probe-point.mjs --a http://localhost:4174 --b http://localhost:5173 \
     --path /module/task --session "org-admin:session=1" --points "1648,27;1586,850"
   ```
   对比命中元素的 `left/top/width/height`（精确到 0.01px）、`font-size/line-height/font-weight/color/background` 等。
3. 几何有差 → 看布局分支（flex/gap/padding）、内容宽度（文本长度/字重/图标尺寸）。
4. 几何无差但像素差 → 查：子像素抗锯齿（字体、SVG 图标、圆角、阴影）、图片资源是否被构建器内联为 data URI、覆盖层/backdrop-filter、canvas/图表 option、`opacity/transform`。
5. DOM 结构差异 → 用 `baseline/<id>.html` 与 `actual/<id>.html` 对比（class 名、条件渲染顺序、占位注释 `<!--v-if-->` 不影响文本但影响子元素计数）。
6. 修完立即 `capture --only <id>` + `compare --only <id>`，确认差异收敛后再继续。

## 常见差异根因速查

| 现象 | 常见根因 |
|---|---|
| 整块偏移 1~2px | 缺少/多余空白文本节点，或 icon 尺寸 17 vs 18、行高不同 |
| 列宽不一致（5%~10%） | 表格列宽状态机、`columns` 深度变化未重置、操作列未测宽 |
| 切换页签后错位 | 依赖的 watch 缺失（如 `watch(columns, deep)` 未 relayout） |
| 图表画布空白/错位 | `onMounted` 时容器宽高为 0；图表首次 `setOption` 未用 `notMerge: true`；容器高度写错 |
| 某图标 1px 偏色 | SVG 被 Vite 内联为 data URI；改成运行时 `new URL('./images/x.svg', document.baseURI).href` |
| 按钮/输入框边框色差 | Element Plus 版本不同或 locale/主题变量未覆盖；核对 `dist` 版本 |
| 文案差一个字/空格 | 原型模板字符串里的前后空格（`K(' 取消 ')`）、全角/半角标点 |
| 随机/时间导致抖动 | 采集未冻结 `Date`/随机数，或页面有动画未禁用 |

## 跨框架验收（目标框架 ≠ 原型框架时）

不能沿用原型基线追求 0 像素。改用：
- 以原型截图作基准，跑 `compare.mjs`，通过线放宽为 `softDiff` 占比 ≤ 0.3% 且文案一致；
- 用 `probe-point.mjs` 抽查关键元素 boundingBox 误差 ≤ 2px；
- 接受组件库内部 DOM 结构不同（无法对齐 `softDiff` 时改为人工评审 + 关键区域阈值）。