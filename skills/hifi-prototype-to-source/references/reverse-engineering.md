# 反编译手册：从打包产物还原源码结构

输入只有 `dist/`（`index.html`、`assets/index-*.js`、`assets/index-*.css`、`images/`…），无 sourcemap、无原始源码。

## 1. 准备可读的 bundle

```bash
# 把压缩 bundle 格式化成可读 JS（保留行号供后续定位）
npx prettier --parser babel assets/index-xxx.js > <work>/bundle.pretty.js
```

- `<work>/bundle.js` 保留**原始未格式化**的副本，用于提取 SVG 图标模板字符串（避免转义被破坏）。
- 打开 `index.html` 确认：`<div id="app">`、`<title>`、favicon、是否有 `#app-loading` 之类启动占位。

## 2. 找组件（以 Vue 3 产物为例）

常用搜索词：

| 想找 | 搜索 |
|---|---|
| 组件定义 | `__name: \`组件名\`` |
| 某个页面的组件 | 页面唯一文案（如「新建任务」「任务总览看板」） |
| 某个组件用到的模板常量 | `class: \`xxx-yyy\`` |
| 全局样式/静态常量块 | 在组件代码上方找 `xxx = o(() => { ... })` 形式（打包器生成的依赖初始化函数） |
| scoped 组件 | `__scopeId` 或 `data-v-` 或 `TC(组件, [[\`__scopeId\`, \`data-v-xxxxxxxx\`]])` |
| mock 数据/颜色板 | 搜索字段名或色值（如 `#6249dd`） |
| 消息/工具函数 | 搜索 `ElMessage` 或 toast 文案 |

定位后用 `Read` 按行号分段读取（每次 250~300 行），并把「行号 → 组件名」记成索引表（例如 `TaskCreateDialog 200598–201339`），后续反复引用。

## 3. 读懂模板（vnode 还原成 SFC 模板）

Vue 编译产物中常见的调用：

| 产物 | 源码写法 |
|---|---|
| `H()` / `W(tag, props, children)` | `h()` / `createVNode()`，`W` 是带 patchFlag 的 vnode |
| `U(tag, {...}, [...])` | 片段 / 元素（`H(!0), U(...)` 常表示 v-for 或 v-if 分支） |
| `Y(Comp, props, { default: R(() => [...]), _: 1 }, 8, ['modelValue'])` | 使用组件，`8` 表示动态 props、`['modelValue']` 是 props 名列表 |
| `K('文本', -1)` | 静态文本节点（`-1` 表示不需要 patch；注意保留文本前后的空格，如 `' 取消 '`） |
| `q('', !0)` | 注释节点（`<!--v-if-->`，即 v-if 为假） |
| `G('div', XLn, [...])` | 元素，`XLn` 是文件顶部提取出的静态 props 常量（`{ class: '...' }`） |
| `V(list, (e, i) => ..., 128)` | v-for |
| `H(!0), U(J, null, [...], 64)` | Fragment（v-if 分支 / 多根节点） |

还原技巧：
- 静态 props 常量块（`CRn = { class: 'task-form__section' }` 等）集中在组件定义前，先整块读完。
- `(t[3] ||= [K(' 取消 ', -1)])` 这种缓存数组就是插槽默认内容。
- 条件渲染里的 `key` 数字只影响 diff，不用管；`q('', !0)` 是 v-if 的 false 分支，**不要**在源码里真的写 `{{ '' }}`。
- 属性里的 `void 0` 表示 `undefined`；`:prop="i === 0 ? 'source' : undefined"` 这类动态 prop 一定要保留（影响表单校验）。

## 4. 读懂 setup 逻辑

- `I(x)` = `ref(x)`，`X({get,set})` = `computed`，`z(fn, cb)` = `watch`，`E4()` = 解构自共享 store（搜 `E4 = ` 或 `E4 = o(`）。
- `Y`, `W`, `U`, `q`, `K`, `V`, `F(...)`（`toDisplayString`，模板里就是 `{{ }}`），`G`（元素）。
- 组件映射（`Nm` = ElButton、`P_` = ElDialog、`S2` = ElDrawer、`Rh` = ElOption、`Lh` = ElSelect、`h_` = ElDatePicker、`Gp` = ElInput、`op` = ElFormItem、`ap` = ElForm、`cg` = ElRadio、`lg` = ElRadioGroup、`ug` = ElRadioButton、`my` = ElTabPane、`py` = ElTabs、`DC` = AppIcon、`w2` = StatusText、`b2` = AttachmentList 等）—— 以实际产物里的 `let n = Nm, ...` 声明顺序为准，读模板顶部即可确定。
- 事件处理器里的 `t[n] ||= (...)` 只是内联缓存，直接写成 `@click` 方法。
- 共享 store：把 `setup()` 里解构的字段/方法原样建成模块级单例（`reactive` / `ref`），保持跨组件共享与原型一致。

## 5. 样式

1. **全局 CSS**：原型 `assets/index-*.css` 通常含全部样式（包括 Element Plus 覆盖）。整文件拷入 `src/styles/prototype.css`（或按模块拆分后 `@import`），在 `main.ts` 中引入即可得到一致样式。
2. **scoped CSS**：若某组件样式在压缩 CSS 中带 `[data-v-xxxxxxxx]` 前缀，说明该组件使用了 scoped 样式。源码里用第二个 `<script>` 声明：
   ```vue
   <script lang="ts">export default { __scopeId: 'data-v-xxxxxxxx' };</script>
   ```
   并确认该组件的根元素 / 子元素能被对应选择器命中（Element Plus 组件的根元素会继承父组件 scopeId）。
3. **全局容器 class**：检查原型 `body`/`#app` 的 class（如 `operations-app`），在 `main.ts` 里补上。
4. **CSS 变量**：`--filter-bar-columns` 这类通过 `:style` 传入的自定义属性别漏。

## 6. 内联 SVG 图标字典

```bash
node <skill>/scripts/extract-icons.cjs --in <work>/bundle.js --out <project>/src/assets/icons.ts
```

- 默认按 `"…/icons/<相对路径>.svg":标识符` 的映射表提取；若原型图标目录不同，用 `--map-regex` 指定正则（捕获组 1 为相对路径 key，组 2 为标识符）。
- 必须用**原始** bundle（`bundle.js`），不要用 `bundle.pretty.js`。
- 验证：`AppIcon`（`<span class="svg-host" v-html="SVG_ICONS[name]||''">`）渲染出的 SVG 应与原型 `element.outerHTML` 逐字符一致；重点检查是否混入字面 `\r`。

## 7. mock 数据 / 常量 / 工具函数

按出现顺序逐个移植为 TS 模块：

| 类型 | 例（任务中心样板） |
|---|---|
| 枚举与色板 | `TASK_COLUMNS`、`STATUS_TONE`、`PRIORITY_TONE`、`STATUS_SLUG`、`TONE_OF_STATUS`、`SLUG_OF_STATUS` |
| 列表数据生成 | `mineTasks`（按关系生成）、`poolTasks`（51 条）、`buildPoolTask` |
| 筛选 schema | `TASK_SEARCH_FIELDS`、`POOL_SEARCH_FIELDS` |
| 下拉选项 | `TASK_SOURCES`、`TASK_DEPTS`、`TASK_PEOPLE`、`FEEDBACK_CYCLES` |
| 图表数据/option | 环形/折线/柱状/堆叠条的 option 构造函数，逐字段照抄（ECharts option 差一个字段画面就不同） |
| 全局 toast | 统一封装 `notify/xC/xSuccess/xWarning/xError` → `ElMessage({ duration:5000, offset:20, grouping:true, customClass:'app-message' })` |

注意：mock 里的日期、随机数、id 生成规则要照抄（配合采集脚本冻结时间，才能保证截图可复现）。

## 8. 路由与外壳

- 从 `index.html` 的 base 与产物中的路由表（搜索 `createWebHistory` / `routes:` / 路径字符串）还原路由；path 必须和原型一致（保真度脚本直接按 `st.path` 打开）。
- 外壳（页头、侧栏、标签条、AI 浮球、背景图）单独验收通过后，再进入业务页面。