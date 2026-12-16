# 预设：vue3-ts-element-plus

Vue 3.5 + TypeScript + Vite 8 + Element Plus 2.12 + Pinia + Vue Router + ECharts 6 的可运行脚手架，由 `scripts/init-project.sh <目标目录>` 自动拷贝。

## 内容

- 工程配置：`package.json`（dev→5173 / preview→4175 / build / typecheck）、`vite.config.ts`（`@` 别名 + `nestedRouteAssets` 嵌套路由资源回退插件）、`tsconfig.json`、`index.html`
- 入口：`src/main.ts`（Element Plus locale 覆盖示例、全局 body class `operations-app`）、`src/App.vue`、`src/router/index.ts`、`src/views/HomeView.vue`
- 通用组件（原型已还原的框架级组件）：
  - `StatusText.vue`：状态药丸（tone / pill / dot）
  - `AppIcon.vue`：内联 SVG 图标（来自 `src/assets/icons.ts` 的 `SVG_ICONS` 字典）
  - `AppPagination.vue`：el-pagination 封装（total/page/currentPage/pageSize，默认 10 条/页）
  - `FilterBar.vue`：可折叠筛选栏（input/select/date/daterange，query/reset/expand）
  - `OpsDataTable.vue`：el-table 封装（列宽状态机、操作列自适应测宽、`cell-*` 插槽、空态）
  - `OpsKpiCards.vue`：KPI 卡片 + 迷你趋势条
  - `ProChart.vue`：ECharts 封装（首帧 `notMerge: true`、ResizeObserver、pick 事件）
  - `AttachmentList.vue`：附件列表 + 预览弹窗壳
- `src/utils/message.ts`：`notify / xC / xSuccess / xWarning / xError`（ElMessage，5s / offset 20 / grouping / `app-message`）
- 占位：`src/assets/icons.ts`（用 `extract-icons.cjs` 生成）、`src/styles/prototype.css`（拷原型全局 CSS）

## 使用注意

1. 组件里的 `__scopeId`（如 `data-v-3f2d06f7`）是"参照原型"的 scopeId。**换一个原型后，必须用目标原型 bundle 中的真实 scopeId 替换**；目标原型没有 scoped 样式时可直接删除对应的第二个 `<script>`。
2. 通用组件的 CSS 不在组件内（原型样式是全局的），请把原型打包 CSS 拷入 `src/styles/prototype.css`。
3. 业务模块（页面/弹窗/抽屉/store/mock）不在预设内，按 `references/reverse-engineering.md` 从目标原型反编译落地。
4. 依赖版本以"与原原型同主版本"为准，按需调整 `package.json`。