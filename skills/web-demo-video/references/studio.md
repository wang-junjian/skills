# 取景棚：录不到的画面怎么造

演示视频里总隔着几段**真实页面演不出来**的画面：别人的界面（微信聊天、飞书卡片、邮件）、
页面不存在的状态（抓取器收到的空壳 HTML、错误页、空数据）、非浏览器画面（终端、文件树）、
片头片尾字卡。

四条路里只有第四条可复现：

| 做法 | 问题 |
|---|---|
| 生图 / AI 出图 | 动画与文字排版不可控，改一个词要重画，和旁白的对应关系是碰巧 |
| 后期贴图（AE / 剪映） | 时间码活在剪辑软件里，与 `plan.json` 的 cue 不同源，改一段要重导全片 |
| 真去操作那个软件 | 不可复现、有隐私风险、分辨率与暗色模式不受控、窗口还会弹出来 |
| **搭一个页面演它** | 走同一套 `capture.mjs` 链路，时间轴与旁白同源，改文案只改一行 |

这个页面就叫取景棚（studio）。它不是「假的录屏」，它是**几个可复现的镜次**。

## 三条硬要求

1. **确定性**：同一个 `f` 必然得到同一画面。禁止 `Math.random()`、禁止依赖真实时钟、
   禁止 `setInterval` 循环。所有随机量在 `init()` 里一次性算好并存住。
2. **可寻址**：`?scene=<id>&t=<0..1>` 直接落在任意帧位。这条是自检的基础——
   截图核对不用播放、不用等，改完立刻能看。
3. **可驱动**：`window.play(durMs)` 由动作脚本调用，内部按 `f × durMs` 排定时器。
   时长来自 `plan.json` 的 `D`，所以场景不用知道自己有几秒。

## 骨架

`templates/studio.example.html` 是可跑的最小版本，核心只有三段：

```js
// 1) 场景是「归一化帧位 → 副作用」的列表，不是时间轴
scenes.hook = {
  init() { /* 建 DOM、算好随机量、把初始态设成「全隐藏」 */ },
  steps: [
    { f: 0.015, go: () => q('#m0').classList.add('in') },
    { f: 0.345, go: () => { q('#chat').classList.add('moved'); q('#why').classList.add('in') } },
    { f: 0.62,  go: () => q('#chat').classList.add('dim') },
  ],
};

// 2) 播放：f 换算成毫秒，统一排定时器
window.play = (durMs) => {
  clearTimers();
  for (const s of scenes[cur].steps) timers.push(setTimeout(s.go, s.f * durMs));
  stage.classList.add('playing');           // 保帧动画，见下一节
  stage.style.setProperty('--breathe', durMs + 'ms');
};

// 3) 自检：?t= 时把 f ≤ t 的步骤当场跑完，打字类直接填满
```

`f` 用 0–1 而不是毫秒，是因为**改旁白就改时长**：旁白从 14s 变成 16s，只重跑 `narrate.py`，
场景一个数都不用改。反过来写死毫秒，每次改词都要重算所有时间点。

## 静止是敌人（本次最大的坑）

headless 的 screencast **只推「画面有变化」的帧**。场景最后 6 秒如果完全静止（不滚、不闪、
光标也不动），录出来只有 5.6 秒——而本段预算是 12.4 秒。

`build_narrated.py` 的 `tpad=stop_mode=clone:stop_duration=tail+1.5` 只能克隆 2 秒左右，
短 5 秒以上时 `-t D` 顶不出足够帧，**该段直接短于 D，拼接从此错位**。它打的
`⚠ 录像只有 5.6s，尾部靠补帧撑满` 不是提醒，是事故。

三招，按优先级：

| 招 | 写法 | 适用 |
|---|---|---|
| **transform 缓推** | `a.style.transition = 'transform ' + ms + 'ms linear'` 然后 `scale(1.02~1.03)` | 已到终态、还剩几秒——「镜头缓缓推近」本身就是对的运动方向 |
| **呼吸缩放** | `@keyframes breathe{from{transform:scale(1)}to{transform:scale(1.0045)}}`，动画时长 = 段预算 | 全程通用，兜住所有空隙 |
| **光标微动（`hold()`）** | 见 `narration.md` | 真实页面，但不适用于取景棚（取景棚要隐藏注入光标） |

缓推的时长要**铺到 deadline 前 0.7–0.9 秒**，不要写死 6s：

```js
const pushMs = Math.max(4000, deadline - Date.now() - 800);
```

`transform` 走合成层，每帧都出像素；`top/left/width` 会触发 layout，长过渡会掉帧。

## 场景里要做掉的三件小事

- **隐藏注入的光标**：`[data-cap-cursor]{display:none!important}`。取景棚的「光标」是场景自己画的，
  再叠一个 Playwright 注入的白箭头会穿帮。
- **等字体再放行**：`document.fonts.ready.then(() => { window.__ready = true })`。
  动作脚本 `waitForFunction(() => window.__ready === true)` 之后才 `play()`，否则前 0.3 秒是回退字体，
  第一帧的字会跳一下（固定字宽的终端最明显）。
- **静态截图关动画**：`?t=` 模式下给 `#stage` 加 `.no-anim`（`transition/animation: none !important`），
  截图不用等过渡结束。播放模式**不能**加，加了就没保帧。

## 终端场景：逐字打字的例外

终端是取景棚里最常做、也最容易做丑的一类。两条规则：

- **命令首行逐字打字**（`cmdline`），参数行（`flagline`）整行出现。真实终端里粘贴多行参数就是这个观感，
  逐字打三行要 4 秒，观众会困。
- **每行给 `f`，不要均分**。均分会让「上传」那行在旁白讲到「登记」时才出现。行跟着句子走：

```js
{ cls: 'step', k: '上传', t: '① 资料库页面节点 <node_id>', f: 0.30 },
{ cls: 'step', k: '登记', t: '② POST /api/items → 201  id=105', f: 0.55 },
```

对称的标签列用固定宽度 `span`（`display:inline-block;width:4em`），不要用空格对齐。

## 端口分开

业务站和取景棚各起一个静态服务，`--url` 分别指向：

```bash
PORT=3111 node server.js &                       # 真实站点
python3 -m http.server 3112 --bind 127.0.0.1 &   # 取景棚（在 studio/ 目录下）
```

收工两个都要清掉。用同一个端口会互相抢，现象是「取景棚的段录到了真实站点」。

## 自检

改完场景**不要直接录**，两步走：

```bash
# 1) 静态定位：每个场景抽两三个 f，截图看排版
#    http://127.0.0.1:3112/index.html?scene=tty1&t=1
# 2) 播放核对：按真实时长 play，在关键秒数截图，确认「第 N 秒的样子」和旁白那句对得上
```

第 2 步不能省。`?t=` 只验证「元素在不在」，验证不了「什么时候出现」——
而后者才是分段录制要解决的问题。
