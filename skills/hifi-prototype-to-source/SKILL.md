---
name: hifi-prototype-to-source
description: 把只有打包产物（dist：压缩 JS bundle + CSS + images，无源码、无 sourcemap）的高保真前端原型还原成可维护的源码工程，并用像素级比对循环收敛到与原原型一致。目标框架可指定（默认 Vue 3 + TS + Element Plus，也支持 React + TS + Ant Design 等当前流行框架）；适用于「只有 dist / 压缩 bundle、需要恢复前端源码、要求页面与原原型完全一致」的场景。
agent_created: true
license: MIT
metadata:
  version: "0.1.0"
  author: wang-junjian
---

# 高保真原型转源码（bundle → 源码工程，框架可指定）

本技能是一个**自包含、可独立分发**的技能包：文档 + 脚本 + 依赖声明 + 可直接运行的脚手架预设都在本目录内，不依赖外部临时目录或别的工程。

```
hifi-prototype-to-source/
├── SKILL.md                      # 本文件
├── package.json                  # 脚本依赖：playwright-core / pngjs / pixelmatch
├── scripts/
│   ├── init-project.sh           # 一键用内置预设初始化目标工程
│   ├── static-server.mjs         # 原型静态服务器（history 回退 + 嵌套路由资源回退）
│   ├── capture.mjs               # Playwright 状态采集（截图 + 文本 + DOM + html）
│   ├── compare.mjs               # 与基线比对（strict/soft 像素 + 文案）→ report.md/json/diff.png
│   ├── region-diff.mjs           # 局部区域放大比对
│   ├── probe-point.mjs           # 差异坐标反查（命中元素 + 祖先链几何/样式）
│   └── extract-icons.cjs         # 从原始 bundle 提取内联 SVG 图标字典 → icons.ts
├── presets/
│   └── vue3-ts-element-plus/     # 已验证可运行的 Vue3+TS+ElementPlus 脚手架 + 8 个通用组件
├── references/
│   ├── framework-presets.md      # 目标框架选择/指定、预设对比、React+AntD 映射规则
│   ├── reverse-engineering.md    # 反编译手册（bundle → SFC、图标、mock、CSS、store）
│   ├── fidelity-harness.md       # 基线采集 / 像素比对 / 差异反查 / 跨框架验收
│   └── pitfalls.md               # 26 条实战坑清单
└── assets/
    └── states.example.json       # 验收状态文件示例
```

## 参数：目标框架（可指定）

- 用户消息里指定，如「框架：react-ts-antd」「用 vue3-ts-element-plus 还原」。
- 未指定时：先按 `references/framework-presets.md` 的线索判断原型自身框架；原型是 Vue3 + Element Plus → 直接用内置预设 `vue3-ts-element-plus`（1:1 像素级还原，首选）；其它情况按预设文档选型或向用户确认。
- 内置预设：`vue3-ts-element-plus`（已实测）。其它流行框架（`react-ts-antd`、`vue3-ts-naive-ui`、`vue3-ts-tailwind`、`react-ts-mui` 等）按 `references/framework-presets.md` 用官方脚手架建工程 + 映射表重写；跨框架验收标准见 `references/fidelity-harness.md` 末节。

## 快速开始（3 条命令起步）

```bash
SKILL="<本技能目录>"

# 0) 安装技能脚本依赖（一次；脚本会从技能根解析 node_modules）
cd "$SKILL" && npm install && cd -

# 1) 初始化目标工程（默认 vue3-ts-element-plus；其它框架见 references/framework-presets.md）
bash "$SKILL/scripts/init-project.sh" <目标工程目录>
cd <目标工程目录> && npm install

# 2) 准备好原型产物目录（index.html + assets/index-*.js/css + images/）后：
node "$SKILL/scripts/static-server.mjs" "<原型 dist 目录>" 4174 &
node "$SKILL/scripts/extract-icons.cjs" --in <原型>/assets/index-xxx.js --out src/assets/icons.ts
cp <原型>/assets/index-xxx.css src/styles/prototype.css   # 全局 CSS 直接整包拷贝
npx prettier --parser babel <原型>/assets/index-xxx.js > <work>/bundle.pretty.js  # 反编译用可读版
npm run dev   # http://localhost:5173
```

## 工作流

### 第 1 步：打基线（先于一切编码）
1. 按 `assets/states.example.json` 写 `states/*.json`：每个「要验收的界面状态」= `{ id, path, actions[] }`（覆盖默认态、页签/维度切换态、弹窗/抽屉态，至少 1 个边界态）。
2. 采集原型基线：
   ```bash
   node "$SKILL/scripts/capture.mjs" --base http://localhost:4174 --states states.json --out baseline \
     --session "<localStorage 登录标记，key=value>" --time 2026-12-16T10:00:00+08:00
   ```
   原型需要登录态时 `--session` 必传（多个用 `;;` 分隔）；时间冻结值固定下来，后续实现里的 mock 日期与之一致。

### 第 2 步：只读反编译（不动原型）
按 `references/reverse-engineering.md` 执行：
1. `prettier` 格式化压缩 bundle → `bundle.pretty.js`；建立「组件名 → 行号区间」索引表。
2. 逐组件读取：模板常量块 → 模板 vnode → setup 逻辑 → 事件 → 插槽 → 条件渲染。
3. 提取：`SVG_ICONS`（`extract-icons.cjs`，必须用原始 bundle）、全局 CSS、scoped `data-v-xxxxxxxx`（对应 `__scopeId`）、mock 数据/列配置/色板/图表 option、共享 store、全局 toast/locale/body class。

### 第 3 步：搭工程 + 还原外壳
- 用内置预设（或按框架预设建工程），先对齐入口级全局行为（路由 path、locale 覆盖如分页「跳至」、body 类名、全局 CSS）。
- 还原外壳（页头/侧栏/标签条/浮球/背景）并单独通过比对，再进入业务页面。

### 第 4 步：逐组件还原 + 像素循环
1. 一个状态一个状态地写 SFC/组件：`<template>` 结构、class 名、静态文案（含前后空格）、条件渲染顺序、`placeholder` 与 `:prop` 动态值都要与反编译模板一一对应。
2. 每完成一个可见状态就跑一轮：
   ```bash
   node "$SKILL/scripts/capture.mjs" --base http://localhost:5173 --states states.json --out actual --only <id> --session "..."
   node "$SKILL/scripts/compare.mjs" --base baseline --actual actual --out reports --only <id>
   ```
3. 有差异 → 按 `references/fidelity-harness.md` 的「差异反查流程」：列出差异像素坐标 → `probe-point.mjs` 对比命中元素的精确几何/样式 → 修模板/CSS/逻辑。
4. 高频坑直接查 `references/pitfalls.md`（scopeId、图标转义、Vite public 内联 data URI、嵌套路由资源、列宽状态机、ECharts 首帧 setOption、locale、TS6 baseUrl 等）。

### 第 5 步：生产构建回归 + 收口
```bash
npm run build && npm run preview &        # 4175
node "$SKILL/scripts/capture.mjs" --base http://localhost:4175 --states states.json --out actual --session "..."
node "$SKILL/scripts/compare.mjs" --base baseline --actual actual --out reports
npm run typecheck                          # vue-tsc --noEmit 必须 0 错误
```
- 跑交互冒烟（打开抽屉/弹窗/页签/筛选/行操作），`pageerror` 与 `console.error` 为 0。
- 交付：源码工程 + `README.md`（目录、命令、复验方法、已知偏差）+ 保真度报告（`report.md` + diff 图）。

## 验收标准

| 项 | 标准 |
|---|---|
| 文案 | 所有 state 的文本快照与基线逐字一致（`textMissing/textExtra` 为空） |
| 宽松差异 | `softDiff = 0`（忽略抗锯齿后无差异） |
| 严格差异 | 同框架：`strictDiff` 占比 ≤ 0.001%（残余像素须定位为抗锯齿亚像素差并写入报告）；跨框架：`softDiff` 占比 ≤ 0.3% 且关键元素 boundingBox 误差 ≤ 2px |
| 构建 | `vite build` 成功、`vue-tsc --noEmit` 0 错误、preview 复测全部 state 通过 |
| 交互 | 关键交互冒烟 0 报错 |

## 参考文档索引

- 目标框架与预设、React+AntD 映射：`references/framework-presets.md`
- 反编译手册（vnode → SFC、图标、CSS、mock、store）：`references/reverse-engineering.md`
- 保真度验证（采集/比对/差异反查/跨框架验收）：`references/fidelity-harness.md`
- 26 条实战坑清单：`references/pitfalls.md`
- 状态文件示例：`assets/states.example.json`
- 内置脚手架与通用组件说明：`presets/vue3-ts-element-plus/README.md`

## 分发方式

整个 `hifi-prototype-to-source/` 目录即可独立分发（拷贝到任意机器/任意 Agent 的 skills 目录），使用方只需：
1. `cd hifi-prototype-to-source && npm install`（拉取 playwright-core / pngjs / pixelmatch；采集需要本机 Chrome，或 `capture.mjs --channel chromium`）；
2. 按上面的「快速开始」执行。

无任何绝对路径依赖；所有脚本的 `--states / --out / --in / --out` 都相对执行时的工作目录解析。