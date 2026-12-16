# 目标框架预设（框架可指定）

本技能的工作流（反编译 → 基线 → 像素循环 → 生产构建回归）与框架无关；**目标框架由用户指定**，未指定时默认使用内置预设 `vue3-ts-element-plus`。

## 预设一览

| 预设 ID | 技术栈 | 状态 | 适用 |
|---|---|---|---|
| `vue3-ts-element-plus` | Vue 3.5 + TS + Vite 8 + Element Plus 2.12 + ECharts 6 | 已内置脚手架与通用组件，模板工程实测 `vite build` + `vue-tsc` 通过 | 当前最流行的 Vue 生态组合；**当原型本身就是 Vue3 + Element Plus 时，可实现 1:1 像素级还原（首选）** |
| `react-ts-antd` | React 19 + TS + Vite + Ant Design 5/6 + ECharts 6 | 仅提供映射指引（不内置组件） | 团队以 React 为主，或用户明确指定 React + Ant Design |
| 其他（`vue3-ts-naive-ui` / `vue3-ts-tailwind` / `react-ts-mui` / `svelte-ts` …） | — | 按下面的通用规则执行 | 用户指定任意流行框架 |

> 选择建议：**能选同生态就选同生态**（原型是 Element Plus 就用 Vue3+Element Plus，原型是 Ant Design 就用 React+AntD）。跨框架重写可以做到"看起来一致"，但 DOM 结构、组件内部 class、字体渲染细节都不同，只能按视觉回归阈值（见 `fidelity-harness.md` 的"跨框架验收"）验收，不能追求 0 像素差。

## 在 SKILL.md 里如何指定

用户消息中给出即可，例如：

- 「用这个技能还原原型，框架：react-ts-antd」
- 「用 vue3-ts-element-plus 还原 /module/task」
- 未提及时：先用下表从原型 bundle 反推原型框架；若原型是 Vue3 + Element Plus → 直接用 `vue3-ts-element-plus`；否则询问或默认它。

### 从 bundle 判断原型框架

| 线索 | 结论 |
|---|---|
| 字符串 `__name`、`__scopeId`、`__v_isRef`、`createVNode`、`data-v-` | Vue 3 |
| class `el-button` `el-table` `el-pagination` `el-select__wrapper` | Element Plus |
| class `ant-btn` `ant-table` `ant-modal` | Ant Design |
| `__REACT_DEVTOOLS` / `jsx` / `react-dom` 特征串 | React |
| 存在 `echarts` 相关实例属性 `_echarts_instance_` | 图表用 ECharts |

## 预设 A：vue3-ts-element-plus（内置）

目录：`presets/vue3-ts-element-plus/`，用 `scripts/init-project.sh <目标目录>` 一键拷贝。已包含：

- `package.json`（脚本：dev 5173 / build / preview 4175 / typecheck）、`vite.config.ts`（`nestedRouteAssets` 插件 + `@` 别名）、`tsconfig.json`、`index.html`
- `src/main.ts`（Element Plus + locale 覆盖示例）、`src/App.vue`、`src/router/index.ts`、`src/env.d.ts`
- 通用组件（从原型还原出的、框架级可复用件）：`StatusText` / `AppIcon` / `AppPagination` / `FilterBar` / `OpsDataTable` / `OpsKpiCards` / `ProChart` / `AttachmentList`
- `src/utils/message.ts`（ElMessage 统一封装：5s、offset 20、grouping、customClass `app-message`）
- 占位：`src/assets/icons.ts`（用 `scripts/extract-icons.cjs` 生成）、`src/styles/prototype.css`（拷原型全局 CSS）

⚠️ 通用组件里的 `__scopeId`（如 `data-v-3f2d06f7`）是从「参照原型」抄来的，**换一个原型后必须用该原型 bundle 里的真实 `data-v-xxxxxxxx` 替换**，否则 scoped CSS 对不上。

## 预设 B：react-ts-antd（手工脚手架 + 映射规则）

1. 官方脚手架建工程：
   ```bash
   npm create vite@latest my-app -- --template react-ts
   cd my-app && npm i antd echarts echarts-for-react && npm i -D sass
   ```
   `vite.config.ts` 里加上同样的 `nestedRouteAssets` 中间件（把上面 Vue 预设的 `vite.config.ts` 中该函数原样拷入，`configureServer` / `preview` 两处都挂）。
2. 把原型的全局 CSS 拷成 `src/styles/prototype.css` 并在 `main.tsx` 引入；原型里 `el-*` 类名如果重写为 AntD 组件，需要同时补一份"AntD → 原型类名"的覆盖样式（或用原型的 CSS 变量/设计 token 重建样式）。
3. 组件映射表：

| 原型（Element Plus） | 目标（Ant Design） | 备注 |
|---|---|---|
| `el-table` + `el-table-column` | `Table` + `columns` | 列宽策略（min-width、操作列自适应测宽）需重写为 AntD 的 `width`/`scroll.x` |
| `el-pagination` | `Pagination` | `showSizeChanger` `showQuickJumper` `showTotal` 对应 layout |
| `el-dialog` | `Modal` | `append-to-body` → `getContainer`；footer 插槽 → `footer` |
| `el-drawer` | `Drawer` | 同上 |
| `el-form` / `el-form-item` + rules | `Form` + `Form.Item` rules | 校验触发时机保持一致 |
| `el-select` / `el-date-picker` | `Select` / `DatePicker` | `value-format="YYYY-MM-DD"` → dayjs `format` |
| `el-tabs` / `el-radio-group` | `Tabs` / `Radio.Group` | 受控 modelValue → value/onChange |
| `el-upload drag` | `Upload.Dragger` | `autoUpload=false`、`showUploadList=false` |
| `ElMessage` | `message` | duration 5000、top 20 对齐 |
| Vue scoped `data-v-xxx` | CSS Modules / 全局唯一前缀 | 无法复用原型 scoped 选择器时，把该组件的 CSS 改写成 `.组件名-xxx` 并用 `:where()` 降权 |
| `v-html` 图标、`__scopeId` 组件 | `dangerouslySetInnerHTML` / 普通组件 | 图标字典 `icons.ts` 可直接复用为 `icons.tsx`（字符串） |

4. 验收：跨框架不能沿用 `baseline/task` 做 0 像素目标。做法：把原型截图作为基准，把阈值改为 `softDiff` 占比 ≤ 0.3%、文案 100% 一致、关键元素 boundingBox 误差 ≤ 2px（可用 `probe-point.mjs` 抽查）。

## 通用规则（任何框架）

- 版本：组件库/图表库尽量用**与原原型相同的大版本**（ECharts、AntD、Element Plus 等），版本差异会造成明显的绘制差异。
- 构建器：Vite（2026 主流），`server.port=5173`、`preview.port=4175` 与本技能脚本默认端口一致，便于直接复用命令。
- 别名：`@` → `src`。
- 全局行为对齐：`locale` 文案（如表单校验语/分页"跳至"）、`body` 上的全局 class（如 `operations-app`）、`document.title`。
- 路由：history 模式 + 与原型一致的 path（保真度脚本按 `st.path` 直接打开）。
- 不要引入重型状态框架/自研 UI 层：先按原型的组件粒度还原，状态用模块级单例（Vue `reactive/ref`，React 用 zustand/context 或模块级 store 均可）。