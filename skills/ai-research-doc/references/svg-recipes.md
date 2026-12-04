# SVG 图表配方（手写，零依赖）

> 全部配方基于 `viewBox="0 0 960 H"`（宽固定 960，高按内容定）。CSS 已保证 `min-width:600px` + 窄屏横向滚动。
> **取色只允许用 `html-contract.md` 配色表里的 hex。** 文字一律用 `--ink*` 或 `-t` 文字版，色块用原色。

---

## 零、通则（每张图都要满足）

```html
<figure>
  <div class="fig-box">
    <svg viewBox="0 0 960 H" role="img" aria-label="一句话描述这张图在说什么">
      <!-- 背景参考线 → 色块 → 描边 → 文字（绘制顺序即层级） -->
    </svg>
  </div>
  <figcaption><b>图 N · 标题。</b>说明文字。来源：<span class="src">…</span></figcaption>
</figure>
```

| 规则 | 说明 |
|---|---|
| 画布 | 宽 960，四周留白 ≥24px，即有效内容区 `x∈[24,936]` |
| 字号 | 轴标签/注释 11—12px；节点标签 13px；图内标题 15px。**SVG 内不要用 <14px 的语义色，除非用 `-t`** |
| 文字锚点 | 左对齐 `text-anchor="start"`（默认）/ 居中 `middle` / 右对齐 `end`；**必须显式写**，不要靠默认 |
| 换行 | SVG 不自动换行，手动拆成多个 `<text>`（或 `<tspan x dy>`），行距 16—18px |
| 裸 `&` | 必须写 `&amp;`（`P&L` → `P&amp;L`），否则 XML 解析失败 |
| 坐标属性 | **只写数字**。`x="601.5-62"` 会被浏览器静默丢弃，元素跑到 (0,0) |
| `fill="none"` | 纯描边图元必须显式写 `fill="none"` |
| 图例 | 图例提到的线/色块，图上必须真的存在；删元素时先搜图例文案 |
| 数据自洽 | 每个数据点的坐标必须由轴换算式算出，**不许凭手感摆放** |

**轴换算式（写图前先列出来）**

```
纵向：y = y_bottom − (v − v_min) / (v_max − v_min) × (y_bottom − y_top)
横向：x = x_left   + (v − v_min) / (v_max − v_min) × (x_right − x_left)
```

**并列对比图强制共用同一纵轴刻度**——两图各自"舒展"的柱高会把量级差画反（23% 的柱比 22% 高两倍）。小数值的柱很矮正是要传达的信息，不要去"修正"它。

---

## 一、环形 N 节点闭环（生命周期 / 循环流程）

```
中心 (cx, cy)，半径 R
节点 i 角度：θ = −90 + i × (360 / N)          （i 从 0 起，SVG 中 y 向下为正）
节点坐标：  (cx + R·cosθ,  cy + R·sinθ)
箭头角度：  θ_mid = −90 + (i + 0.5) × (360 / N)
箭头三角形：M0,-5.5 L10,0 L0,5.5 z  +  transform="translate(x,y) rotate(θ_mid + 90)"
标签位置：  R + 53（节点外侧），按象限切 text-anchor
            右上/右下 → start；左上/左下 → end；正上/正下 → middle
```

```html
<svg viewBox="0 0 960 420" role="img" aria-label="…">
  <!-- 节点圆 -->
  <circle cx="480" cy="210" r="120" fill="none" stroke="#E3DFD6" stroke-width="1.5"/>
  <circle cx="480" cy="90"  r="26" fill="#E9F1F9" stroke="#2F6FB0" stroke-width="1.5"/>
  <text x="480" y="95" text-anchor="middle" font-size="13" fill="#1F5288">采集</text>
  <!-- 箭头 -->
  <path d="M0,-5.5 L10,0 L0,5.5 z" fill="#4A505A"
        transform="translate(565,113) rotate(45)"/>
  …
</svg>
```

> **装饰环会误触发"描边穿过文字"检查**。若环穿过带文字的节点，直接删掉环，或让环避开所有文字。

---

## 二、横向条形图（排行 / 对比）

```
标签区宽 LBL = 200（左侧，text-anchor="end"，x = LBL − 12）
条形起点 x0 = LBL，条形最大宽 W = 960 − LBL − 80（右端留 80 放数值）
条宽 = 值 / 最大值 × W
行高 ROW = 34，条高 BAR = 20，条顶 y = 60 + i × ROW
数值标签：紧跟条尾 x = x0 + 条宽 + 8，text-anchor="start"，font-size 12
```

```html
<svg viewBox="0 0 960 240" role="img" aria-label="…">
  <text x="188" y="78"  text-anchor="end"   font-size="13" fill="#16181D">方案 A</text>
  <rect x="200" y="60" width="520" height="20" rx="3" fill="#2F6FB0"/>
  <text x="728" y="78"  text-anchor="start" font-size="12" fill="#4A505A">65%</text>
  …
</svg>
```

> **多行同尺度条形图上的阈值线要逐行按各自刻度换算**——各行"标称窗口"总宽不同，一条共用竖线会错位。

---

## 三、双向条形图（正负变化率）

```
中线 x_mid = 480
半宽 HALF = 380（左右各）
下降（绿）向左：rect x = x_mid − |值|/最大值 × HALF，width = 同值
上升（红）向右：rect x = x_mid，width = 值/最大值 × HALF
中线：<line x1="480" y1="40" x2="480" y2="H-30" stroke="#4A505A"/>
标签在中线两侧对称放置，y 与条形居中对齐
```

> 配色语义：**绿=下降/收益，红=上升/风险**（与 A 股"红涨绿跌"一致，中文语境通用）。全文档保持一致。

---

## 四、阶梯成熟度（分级模型）

```
等宽矩形，底边对齐 y_base，高度按级别递增
格宽 CW = (960 − 48 − (N−1)×GAP) / N，间隙 GAP = 10
格 i 高度 = 60 + i × 28
每格内文字 11px，行距 16—18px，最多 5—11 行
格顶上方留 ≥30px 放级别标签
```

```html
<svg viewBox="0 0 960 340" role="img" aria-label="…">
  <rect x="24"  y="240" width="170" height="60"  rx="4" fill="#E9F1F9" stroke="#2F6FB0"/>
  <rect x="204" y="212" width="170" height="88"  rx="4" fill="#E9F1F9" stroke="#2F6FB0"/>
  <text x="109" y="200" text-anchor="middle" font-size="13" fill="#1F5288">L1 手工</text>
  …
  <text x="109" y="262" text-anchor="middle" font-size="11" fill="#16181D">逐条人工核对</text>
  <text x="109" y="280" text-anchor="middle" font-size="11" fill="#16181D">无自动化</text>
</svg>
```

> **格内白字落浅底会隐形**（`fill="#fff"` 落在 `#E9F1F9` 上）。一律「浅底 + 深字」。

---

## 五、时间轴（演化历程）

```
主轴 y = 140，x 从 60 到 900
节点数 N，间距 = (900 − 60) / (N − 1)
节点：<circle r="7" fill="#B45309"/> + 轴上竖线
标签：节点上方 y = 140 − 22（text-anchor="middle"）
      描述：节点下方 y = 140 + 28，多行则 +18/行
**相邻标签间距 < 各自半宽之和时会叠字** → 垂直错层（一组上移、一组下移）或改左右锚点
```

---

## 六、流程 / 管道图

```
等宽矩形：宽 130 高 56，间距 40，y 固定
箭头：<line … marker-end="url(#arrow)"/> 或直接画三角形
失败回环：红色虚线 <path stroke="#B3261E" stroke-dasharray="4 4" fill="none"/>
定义一次 marker 复用：
```

```html
<svg viewBox="0 0 960 200" role="img" aria-label="…">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5"
            markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" fill="#4A505A"/>
    </marker>
  </defs>
  <rect x="40"  y="60" width="130" height="56" rx="6" fill="#E9F1F9" stroke="#2F6FB0"/>
  <text x="105" y="93" text-anchor="middle" font-size="13" fill="#1F5288">输入</text>
  <line x1="170" y1="88" x2="208" y2="88" stroke="#4A505A" marker-end="url(#arrow)"/>
  …
</svg>
```

> **每个 SVG 内的 `marker id` 必须唯一**（同一文档多个 SVG 时用 `arrow2`、`arrow3`…），否则跨图引用会串。

---

## 七、决策树（选型判断）

```
根节点在顶部居中，向下分叉
节点用圆角矩形 + 浅底深字（不要深底白字）
判断标签放在连线中点上方，font-size 12，fill="#4A505A"
叶子节点用语义色区分结论（绿=推荐 / 红=不推荐 / 琥珀=视情况）
连线用折线（先竖后横再竖），stroke="#E3DFD6"
```

---

## 八、堆叠 / 分层栈（架构分层）

```
自下而上堆叠，每层等宽 880（x 从 40 到 920），层高 52，间隙 6
层内左侧放层名（font-size 13，粗），右侧放要点（font-size 11，fill="#4A505A"）
层色按语义轮换：蓝 / 青 / 紫 / 琥珀 / 绿（浅底 + 深字）
右侧竖向箭头表示依赖方向
```

---

## 九、折线 / 趋势图

```
绘图区 x∈[80,920]，y∈[60,280]
网格线：4—5 条水平浅色虚线 stroke="#EFEBE2" stroke-dasharray="3 3"
纵轴刻度标签：x = 72，text-anchor="end"，font-size 11，fill="#4A505A"
数据点：<circle r="4" fill="#2F6FB0"/>
折线：<polyline points="…" fill="none" stroke="#2F6FB0" stroke-width="2"/>
数值标签：点在点上方 10px，text-anchor="middle"，font-size 11
**逐点坐标必须用换算式算出，再目视复核**——bbox 只证明"在框内"，不证明"在正确高度"
```

---

## 十、矩阵 / 热力格（对比矩阵）

```
行高 40，列宽 = (960 − 200 − 40) / 列数
左上角留 200 放行标签（text-anchor="end"）
格内放符号或短词：✓ / ✗ / 部分 / 数值
✓ 用绿浅底 + --green-t；✗ 用红浅底 + --red-t；中性用 --line2 + --ink3
**矩阵类建议直接用 `<table>` 而非 SVG**——表格可访问、可复制、窄屏可滚动
```

---

## 十一、J 曲线（先降后升）

```
三次贝塞尔：M x0,y0 C x1,y1 x2,y2 x3,y3
谷底标注：竖虚线 + 标签"三因"（琥珀 -t）
回本点：横虚线（y = y0）标"回本"
路径 fill="none" stroke="#2F6FB0" stroke-width="2.5"
```

---

## 十二、常见错误速查

| 症状 | 根因 | 修法 |
|---|---|---|
| 元素跑到 (0,0) 或塌成一条线 | 坐标属性里写了算式 `x="601.5-62"` | 只写数字，脚本 `[2b]` 会抓 |
| 整张图 XML 解析失败 | 裸 `&`（`P&L`） | 写 `&amp;` |
| 文字隐形 | 白字落浅底 / 浅灰落白底 | 改「浅底 + `-t` 深字」；灰阶用 `--ink3` |
| 两个标签糊成一团 | 锚点间距 < 半宽之和 | 垂直错层或改左右锚点 |
| 图被裁成左侧一条 | 窄视口下截图，`.fig-box` 横向滚动 | 宽视口（≥1440）截图 |
| 标 56% 的点画在 37% 高度 | 凭手感放点 | 先写换算式逐点核对 |
| 两图柱高接近但数值差十几倍 | 各自用"舒展"刻度 | 并列图强制共用纵轴 |
| 图例写了但图上没那条线 | 改图时忘了同步图例 | 渲染后逐图核对图例 |
| 箭头指向错方向 | `orient` 或 rotate 角度算错 | 弧中点用 `θ_mid + 90` |
| 跨图箭头样式串了 | 多个 SVG 用了同一个 `marker id` | 每图 id 唯一 |
| 注释行压住图形底边 | 注释 y 贴底 | 距底边留 ≥30px，或移进 `figcaption` |
