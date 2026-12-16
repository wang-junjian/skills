# 常见坑清单（实战踩过，逐条对照）

## 反编译 / 图标

1. **SVG 图标必须从原始 bundle 提取**：用 prettier 格式化后的文件提取时，模板字符串里的 `\r` 等转义序列已被展开/改写，会把 `\r` 当字面文本渲染进 SVG。用 `scripts/extract-icons.cjs --in bundle.js`。
2. **文本节点里的空格**：模板字符串常量 `K(' 取消 ')` 前后空格是真实的文本节点，还原时别 trim（`{{ ' 取消 ' }}`）。
3. **`void 0` 的动态 prop**：`:prop="e.personal ? undefined : 'ownerDept'"`、`:required="!e.personal"` 决定表单校验开关，不能简化。
4. **组件名映射别猜**：从每个组件模板顶部的 `let n = Nm, r = P_, ...` 声明按顺序确认映射（不同 bundle 里压缩后的短名可能不同）。
5. **共享 store**：`E4()` 解构出来的东西是跨组件单例，要建成模块级 `reactive/ref`，不要放进组件内 `setup` 里。

## scoped 样式 / CSS

6. **`__scopeId` 缺失 = 样式静默失效**：原型里带 `data-v-xxxxxxxx` 的组件（StatusText、AppIcon、OpsKpiCards、ProChart、AttachmentList、页头 ShellHeader……）必须有
   ```vue
   <script lang="ts">export default { __scopeId: 'data-v-xxxxxxxx' };</script>
   ```
   **换原型必须重新核对**，不要沿用参照样板的 scopeId。
7. **全局 CSS 直接整包拷贝**：原型打包 CSS 里同时含第三方样式覆盖和业务样式；自己重写很容易缺一两个状态选择器（hover/active/disabled/is-xxx）。
8. **CSS 变量**：`:style="{ '--filter-bar-columns': ... }"`、`--ht-s` 这类变量漏了会导致整块布局走偏。

## 资源路径 / 构建器

9. **Vite 会把 `public` 下的 `<img src="/images/...">` 内联成 data URI**（小文件），与文件 URL 在极少数像素上有 1px 抗锯齿差。与原型一致的做法是运行时拼接：
   ```ts
   const asset = (name: string) => new URL(`./images/common/${name}`, document.baseURI).href;
   ```
   模板里用 `:src="asset('header-todo.svg')"`。
10. **嵌套路由相对资源 404**：原型 history 路由 `/module/task` 下 `./images/x.png` 会请求 `/module/images/x.png`。Vite dev/preview 默认返回 index.html（Content-Type: text/html）。用 `vite.config.ts` 的 `nestedRouteAssets` 中间件把 `/<段>/(images|assets|fonts)/...` 回退到 `public/` 下真实文件（dev 与 preview 都挂）。
11. **`new URL('./images/...', document.baseURI)`**：保留原型的相对路径写法（而不是写成 `/images/...`），保证 DOM `src` 与原型一致。

## 布局 / 组件行为

12. **表格列宽重排**：`OpsDataTable` 必须在 `watch(() => props.columns, ..., { deep: true })` 里清空拖拽宽度状态并 relayout，否则切换关系页签后列宽不重排（曾造成 5% 差异）。
13. **初始测宽 cells=0**：`onMounted` 里 `nextTick` 时 tbody 可能还没渲染。需要再加 `ResizeObserver → doLayout + measure`、`watch(rows.length, flush:'post') → nextTick(measure)`。
14. **操作列宽度测量**：按原型规则——对每个 `td` 的 `.cell` 子元素取 `last.right - first.left` 与 `max scrollWidth`，`o > 0` 时 `max(96, ceil(o + 12*2 + 2))`，差 ≥1 才赋值并 `doLayout`。
15. **Element Plus locale**：原型可能在 `el-config-provider` 里覆盖了 `el.pagination.goto = '跳至'`；源码里要在 `app.use(ElementPlus, { locale })` 传入合并后的 locale，否则分页显示"前往"。
16. **el-table 的 `h(ElTable, ...)` TS 报错**：TS 6 + vue-tsc 3 下会把 SFCWithInstall 组件类型判为不兼容，用 `h(ElTable as any, ...)`。
17. **TS 6 弃用 `baseUrl`**：`tsconfig.json` 里删掉 `"baseUrl": "."`，`"paths": { "@/*": ["./src/*"] }` 仍然可用（相对 tsconfig 解析）。

## 图表（ECharts）

18. **首次 setOption 必须 `notMerge = true`**：`chart.setOption(option, true)`，后续更新用 `setOption(option)`；`ResizeObserver` 触发 `resize()`，`onBeforeUnmount` 里 `disconnect + dispose`。
19. **版本一致**：原型 bundle 未必带版本号，但同主版本（如 6.x）的 option 响应式/图形绘制才一致。样板用 echarts 6.1.0 与原型逐像素一致。
20. **option 逐字段照抄**：`grid` 的 left/right/top/bottom、`markPoint`、`graphic` 文本、`itemStyle.borderRadius`、`colorStops` 一个都不能省。

## 采集 / 比对

21. **确定性**：采集脚本冻结 `Date`、禁用动画与过渡、重置所有元素 scrollTop/Left、等 `document.fonts.ready`、统一去除第三方注入的 `#__sec_error_*`。忘了任何一项都会出现偶发差异。
22. **登录门**：原型需要 localStorage session 标记（如 `org-admin:session=1`）才能进业务页；不传 `--session` 看到的是登录页，后续比对全错。
23. **只在 dev 比对不算验收**：Vite dev 的 CSS 注入顺序/预构建依赖在 build 后可能不同，最终必须 `vite build` + `vite preview` 重采全部状态。
24. **残余 1~8 px**：多为抗锯齿亚像素差（相邻 1~3 级 RGB），用 `probe-point.mjs` 确认几何一致后在报告里说明即可，不要为了凑 0 去改 DOM/样式。
25. **`report.json` 每次按 `--only` 覆盖**：跑单状态会覆盖掉全量报告，最终报告要跑一次全量。

## 交互冒烟

26. 每个样板收口前跑一个冒烟脚本（Playwright 或等价）：打开抽屉、切页签、点主按钮、开弹窗、关弹窗、切到另一模块，收集 `pageerror` 与 `console.error`，应为 0。