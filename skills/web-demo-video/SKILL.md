---
name: web-demo-video
description: 录制网页/前端应用的操作演示视频（产品 demo、功能走查、教学录屏、游戏画面），自动选技术、零窗口、不打扰用户，一条命令出 mp4。覆盖两条编码链路（Playwright recordVideo / CDP screencast）与两种窗口形态（headless 无窗口 / window 有窗口），以及「讲解版」——先写分镜脚本，再生成中文旁白与底部字幕的成片。当用户说「录个演示视频」「把这个操作录下来」「做个 demo 视频」「录屏但别打扰我」「批量录几条操作视频」「给视频配讲解/旁白/字幕」时使用。
agent_created: true
license: MIT
metadata:
  version: "0.1.0"
  author: wang-junjian
---

# 网页操作视频录制

把「录一段操作视频」从手工录屏变成**可复现的一条命令**：脚本驱动浏览器 → 采集帧 → 编码 → 自检帧率 → 交付 mp4 + 时间码。

核心立场：**默认 headless（用户零感知），默认 CDP 链路（时间轴可用）**。只有明确需要更高帧率或要人肉盯页面时才开窗口——开窗口要事先说。

## 一、先分清三条说法

用户常说「三种方式」，实际是**两个正交维度**，随意组合：

| 维度 | 选项 | 影响什么 |
|---|---|---|
| 编码链路 | `recordvideo` / `cdp` | 帧率上限、产物形态、磁盘、时间码精度 |
| 窗口形态 | `headless`（默认）/ `window` | 是否打扰用户、帧率上限 60 vs 99 |

所以「headless」不是一个和 CDP 并列的技术，它是**把窗口从等式里拿掉**。真正的坑也在这里：headless 下不写 `channel: "chromium"`，Playwright 会启动 `chrome-headless-shell`，WebGL 退到 SwiftShader，只剩 **5–7fps 且不报任何错**。脚本里已经处理了，但排障时必须记得这一条。

## 二、技术选择：自主决策，不问

**除非用户点名，否则不要问「用哪种」，直接定并在回复里用一句话说明理由。**

按下面顺序判，命中即停：

1. **用户点名了技术** → 照办。若与交付目标冲突（例：「用 recordVideo 做 2× 慢放」），执行但**当次就说明代价**，不要偷偷换。
2. **要逐帧对齐、从视频里抽帧做图、或需要精确时间码** → `cdp`。
   理由不是帧率，是**时间码干净**：帧号直接换算、没有片头加载期要裁、marks 就是剪辑时间码。
3. **要批量跑很多条、磁盘/时间敏感、能接受单 webm** → `recordvideo`。
   磁盘约为 CDP 的 1/7（9 秒 1080p：23 MB vs 165 MB）。
4. **以上都不成立（绝大多数情况）** → `cdp`。默认参数就是给这条路配的。
5. **目标环境没有 GPU（CI / 容器 / 远程无显卡机器）且页面是 3D/Canvas** → 先说清楚这条路不成立（会掉到 7fps），再给降级方案（改用截图 + 缓慢推拉，或换有 GPU 的机器）。

> **别拿「帧率高」当选 CDP 的理由。** 有窗口时 CDP 确实能到 97.9 帧去重后 77.9，而 recordVideo 只有 47.8；但 headless 下合成器挂的是 60Hz 虚拟显示器，两条链路被压平到 50.4 vs 50.1——几乎一样。headless 是默认，所以这条差距在默认场景里不存在。

窗口形态的规则更硬：

- **默认为 `headless`，无例外。**
- 只有三种情况才用 `window`，且必须在动手前告知「会弹一个窗口，约 N 秒」：
  ① 用户明确要求最高帧率；② 正在调试采集脚本本身，需要肉眼盯页面；③ 本机没有完整 chromium（`channel` 回退也失败）。
- 用户说了「别打扰我 / 后台跑 / 我还要干活」→ **强制 headless，连问都不要问**。

## 三、两条产出路径（先定这个）

| 路径 | 产物 | 什么时候用 |
|---|---|---|
| **纯录屏** | 无声 mp4 + marks 时间码 | 给人看「怎么点」，后期自己配乐/配字幕 |
| **讲解版** | 中文旁白 + 底部硬字幕的成片 | 要讲清「这是什么、为什么这么做」；教程、项目介绍、给非技术同事看 |

判断很简单：**用户说了「讲解 / 旁白 / 说明 / 讲解一下这个项目」，或者视频要独立成立（静音也能看懂）→ 讲解版**。
用户只说了「录个操作视频」但明显是交付给人在别处看的，也建议按讲解版做，先问一句要不要旁白。

讲解版的顺序是**脚本先行**——先写分镜脚本，再录画面。原因不是规范，是时间轴契约：
段落时长 `D = lead + 旁白 + tail` 是动作脚本的 deadline、字幕烧录区间、拼接边界，这个式子里的数只能来自脚本。
（先录后配的代价：一段 110 秒长镜头录完再铺旁白，采集帧率在滚动段 36fps、静止段 20fps 之间跳，
按平均帧率重采样让时间轴漂移 1.5–2 秒，旁白必然错位，而且无法局部修。）

```
① narration.json → ② narrate.py（旁白+plan）→ ③ caps.mjs（字幕图）
→ ④ capture.mjs × N（一段一个镜次）→ ⑤ build_narrated.py（合成）→ verify_audio.py（体检）
```

一条命令：`bash scripts/narrated.sh --work .work --url <url> --actions <actions.mjs> --out out/demo.mp4`

## 四、执行流程（纯录屏）

### 0. 确认三件事（缺一不可）

- **入口**：本地静态目录（`--serve ./dist`）还是已有 URL（`--url http://localhost:3000`）。前者会自动起 127.0.0.1 随机端口，跑完即关，不依赖常驻 preview。
- **交付参数**：输出帧率（默认 30 够用）、时长、尺寸、要不要慢放素材、要不要光标。
- **动作脚本**：页面会自己动（动画/游戏 demo）就 `--seconds` 等着；需要点、填、滚就写 `--script`。

### 1. 写动作脚本

从 `templates/actions.example.mjs` 抄，只改选择器和节奏。契约是 `export default async (page, ctx) => {}`，`ctx` 给 `sleep / mark / log / VW / VH`。

三条硬规矩：

- **只用 `page.mouse.*` / `page.keyboard.*`**。它们发的是可信输入事件，页面业务代码和光标注入层都收得到。
- **每个要单独剪出来的时刻打 `mark`**。公开 API 没有分段录制，分段只能靠时间码。
- **末帧留 0.8s 静止**，否则转场时画面还在动。

### 2. 先 dry-run，再真跑

下文命令里的 `$SKILL_DIR` 指本技能的安装目录（例如装在 WorkBuddy 时是
`~/.workbuddy/skills/web-demo-video`），先执行一次 `SKILL_DIR=<本技能目录>` 再复制命令。

```bash
node "$SKILL_DIR/scripts/capture.mjs" \
  --serve ./dist --out out/demo.mp4 --dry-run
```

输出会告诉你引擎、模式、输出帧率、预期唯一帧、磁盘量。数字不对（比如预期唯一帧 48 却要 2× 慢放）就在这一步改，不要录完才发现。

### 3. 录

```bash
# 最常用：零窗口、CDP、出 mp4
node "$SKILL_DIR/scripts/capture.mjs" \
  --serve ./dist --out out/demo.mp4 --script ./actions.mjs

# 批量跑、要单文件
node "$SKILL_DIR/scripts/capture.mjs" \
  --serve ./dist --out out/demo.mp4 --engine recordvideo

# 慢放素材：输出 60fps 才留得住信息
node "$SKILL_DIR/scripts/capture.mjs" \
  --serve ./dist --out out/slow.mp4 --fps 60 --script ./actions.mjs
```

`playwright` 是按「`--project` → 当前目录」的顺序找的。**如果它装在子包里（monorepo 常见），必须显式指定**：`--project ./app`。找不到时会直接报错并列出尝试过的路径，不会静默失败。

### 4. 读回执

脚本自己会打印：分辨率 / 编码 / 帧率 / 时长 / 体积 / **唯一帧率**，并写一份 `<out>.meta.json`（含 marks 时间码、采集帧率、trimStart）。

判读：

- `唯一帧 < 24` → 有问题。先查是不是没走完整内核（5–7fps），再看页面本身。
- `唯一帧 24–48` → 1× 够用，**不要做 2× 慢放**。
- `唯一帧 ≥ 48` → 可做 2× 慢放。
- `填充比 < 70%` → 声明帧率超过了实际产能，典型是 recordVideo 把 fps 调高了。

### 5. 必须看一眼

**数字对不代表画面对。** 抽两帧真看：

```bash
ffmpeg -y -ss 1 -i out/demo.mp4 -frames:v 1 /tmp/a.png
ffmpeg -y -ss 4 -i out/demo.mp4 -frames:v 1 /tmp/b.png
```

然后用看图能力确认：没白屏、没停在加载页、没录到错误的界面、光标在预期位置。这一步抓到过「伤害数字正确但攻击朝向反了」这种纯数字看不出的问题。

### 6. 交付

`present_files` 给 mp4，附一句：用了哪条链路、为什么、唯一帧率多少、marks 在哪。

## 五、执行流程（讲解版：旁白 + 字幕）

完整细节、实测数据与事故复盘在 **`references/narration.md`**，这里只给可执行的骨架。
动作脚本用 `templates/narrated-segments.example.mjs`（已内建 hold/glideTo/tap/scrollBy/recenter）。

### 0. 先定片头，再写分镜

**视频在平台列表里未播放时显示的，就是第 0 帧。** 那就是封面，决定别人点不点进来。
所以片头不是「按顺序讲的第一段」，是**钩子**：把全片最精彩的东西提到最前面。

反例（KOF-3D 实测，第一版按「用户实际操作顺序」开场，第一镜是启动界面）：

| 指标 | 第一版 | 问题 | 改后 |
|---|---|---|---|
| 首帧亮度 `YAVG` | 26.1 / 255 | 几乎纯黑，只有中间几行小字 | 41.4 |
| 前 1 秒帧间差 `YDIF` | 0.063 | 完全静止 | 1.643 |
| 出现首个亮点 | 17.5s | 第 17.5 秒才进对局 | 0.7s |

四条硬规则：

1. **第 0 帧不许是启动页 / 加载页 / 黑底标题卡**——这类画面天然低亮度、零运动。
2. **前 3 秒画面必须在动**，且一眼能看出「这是什么东西」。
3. **5 秒内至少出现一次全片最亮的那类镜头**（命中 / 结算 / 结果页 / 成品效果）。
4. **启动界面只能排在钩子之后，且压缩到 5–8 秒。** 它有信息（键位、标题），但没人愿意从那里看起。

三种开场套路，按内容选：

| 套路 | 做法 | 适合 |
|---|---|---|
| **高光开场**（默认） | 第 0 帧就是核心画面在动，3–6s 连打或快切，再接标题卡 | 游戏、动画、有结果页的应用 |
| **结果先行** | 先给最终产出（成品图 / 成片效果），再倒回去讲怎么做 | 生成类、编辑类工具 |
| **坏态开场** | 第 0 帧就是坏掉的状态，再给修好的 | 排障、重构、性能优化 |

**技术前提（这条最容易踩）**：`capture.mjs` 的顺序是 `goto → 就绪 → startScreencast → 跑 actions`，
所以**第 0 帧一定是「页面加载完、脚本还没接管」的画面**——actions 里做什么都来不及。
要让首帧就是核心画面，只能在**页面侧**解决：给页面挂一个开关桩（`?hook=1` 时加载完立即进核心状态），
再用 `--url "http://127.0.0.1:PORT/?hook=1"` 录制（`--serve` 生成的 URL 带不了 query，
所以另起 `python3 -m http.server`）。桩的写法、状态该置哪些、对手/数据怎么跟着摆，
以及「内容本身就是暗色界面」时怎么处理，见 `references/hook.md`。

验收（不过就别交付）：

```bash
python3 scripts/check_hook.py out/demo.mp4
```

三条判据：首帧亮度 ≥ 全片中位 × 0.8、首帧 1 秒内在动、5 秒内出亮点。判据用**相对基准**，
深色页面和浅色页面共用一个绝对阈值没有意义。

### 1. 写分镜脚本 `narration.json`

模板 `templates/narration.example.json`。每段 = `id / title / shot / text`；顶层给 `voice`（Tingting）、`rate`（190）、`lead`（0.45）、`tail`（0.55）。

**这一步要先给用户看**：`narrate.py` 会生成 `storyboard.md`（时间码 + 每段画面说明 + 逐句字幕），把这份给用户确认措辞和顺序再开录。改措辞比改画面便宜得多。

### 2. 合成旁白 + 时间规划

```bash
python3 scripts/narrate.py --work .work          # → audio/*.wav, plan.json, storyboard.md
```

`plan.json` 是全流程唯一真相：段时长、逐句 cue 时刻、语音参数。字幕图、动作脚本的 deadline、合成区间都读它。

### 3. 渲染字幕图

```bash
node scripts/caps.mjs --work .work [--theme light]
```

透明 PNG、`dsf=2`、底部居中，缩放系数写进 `caps/manifest.json` 供合成阶段反推。会报告每条折成几行——超过两行就回去断句。

### 4. 分段录制

```bash
WORK=.work BASE=http://127.0.0.1:3000 SEG=01-intro \
  node scripts/capture.mjs --url $BASE --script ./actions.mjs \
    --out .work/segments/01-intro.mp4
```

一段一个镜次、一个浏览器实例。动作脚本用 `deadline = 旁白 + tail` 收尾；停顿用 `hold()`（光标 ±1px 微动保帧率）；导航后 `recenter()`。三条都写在模板注释里。

**取景棚场景要写进 `--url`，脚本里不要再 `goto` 一次。** `capture.mjs` 是「先 `page.goto(--url)` 再 `startScreencast` 再跑脚本」，
录像起点贴着脚本起点——脚本里多导航一次，那 1.2 秒的加载空白会原样算进本段预算，整段画面就比旁白晚 1.2 秒。
场景对不上时脚本只做校验并告警，不要用它兜底。

### 5. 合成 + 体检

```bash
python3 scripts/build_narrated.py --work .work --out out/demo.mp4
python3 scripts/verify_audio.py out/demo.mp4 --segments 7 --dump-m4a /tmp/a.m4a
```

`build_narrated.py`：字幕按 cue 烧录 → 音轨（前导静音 + 旁白 + 尾静音）→ `concat -c copy` → `loudnorm`。
`verify_audio.py`：**回声自相关 / 段间静音结构 / 电平**，任一项不过就不算交付。

最后抽帧看字幕位置，并把 `--dump-m4a` 出的音频跑一遍语音识别（`AudioTranscribe`）——重复句会暴露成「这个词这个词」，这是最接近人耳的自动检查。

### 6. 录不到的画面：搭取景棚

演示视频里总有真实页面演不出来的段落：**别人的界面**（微信聊天、飞书卡片）、**页面不存在的状态**
（抓取器收到的空壳 HTML、错误页）、**非浏览器画面**（终端、文件树）、**片头片尾字卡**。

正确做法不是生图、也不是后期贴图，而是**搭一个页面演它**——它与真实页面共用同一条采集链路，
时间轴与旁白同源；生图和贴图的时间码活在别处，改一句文案就要重做。

三条硬要求（缺一条就会在录制时反噬）：

| 要求 | 做法 | 不做的后果 |
|---|---|---|
| **确定性** | 随机量在 `init()` 里算好存住 | 同一个 `f` 出不同画面，重录对不上 |
| **可寻址** | `?scene=<id>&t=<0..1>` 直接定位任意帧位 | 自检只能靠播放等待，改一次查一次要半小时 |
| **可驱动** | `window.play(durMs)`，内部按 `f × durMs` 排定时器 | 场景自己写死毫秒，改旁白就要重算所有时间点 |

`f` 用 0–1 归一化是这套东西的关键：**旁白时长变了，场景一个数都不用改**。
骨架见 `templates/studio.example.html`（可直接跑），完整做法、终端场景的逐字打字例外、端口拆分见
`references/studio.md`。

> **静止是敌人。** 场景最后几秒如果完全不动，headless 的 screencast 不推帧，那段 12.4 秒会录成 5.6 秒；
> 而 `build_narrated.py` 的 `tpad` 只能克隆 2 秒，短得多时该段直接短于 `D`，拼接从此错位。
> 让画面到段尾一直在变：`transform` 缓推铺满剩余时间（合成层，每帧都出像素），或直接给舞台挂
> 一个 0.45% 的呼吸缩放。报告里出现「尾部靠补帧撑满」不是提醒，是事故。

## 六、参数怎么定（从交付目标倒推）

| 交付目标 | `--fps` | 引擎 | 理由 |
|---|---|---|---|
| 平台播放（B站/YouTube/微信） | 30 | cdp | 30 已够，再高只是文件更大 |
| 需要 2× 慢放特写 | 60 | cdp | 慢放后仍有 ≈25 唯一帧；页面本身得跑得动 60fps |
| 逐帧对齐 / 给 AE 做合成 | 60 | cdp `--frames` | 保留 JPEG 序列，帧号即素材 |
| 一次性批量 20 条 | 30 | recordvideo | 单文件、省 7× 磁盘 |
| 快节奏动作/游戏 | 60 | window + cdp | 有窗口才给到 99fps |

慢放的门槛是**页面自己的帧率**，不是参数：headless 下 60fps 页面最多给到 ~50 唯一帧，慢放 2× 后剩 25。如果页面只有 30fps，把 `--fps` 调到 90 也只会多出一半重复帧——正确做法是**把慢放倍率降到 1.5×**。

`--size` 会被强制取偶（yuv420 要求），传 1919 静默变 1918。recordVideo 不传 `size` 会缩到 800×450，不传 `fps` 恒定 25——脚本都显式传了。

**光标默认注入**（白色箭头 + 点击涟漪）：headless 没有系统光标，不注入的话观众看到的是「页面自己在动」。`--no-cursor` 关掉，适合页面本身有自定义光标、或要纯净画面后期再加的情况。

讲解版另有三个旋钮：`rate`（语速，190 适中）、`lead/tail`（段首静帧/段尾留白，0.45/0.55）、`--font-size`（字幕号，1080p 用 37px）。

## 七、验收清单

纯录屏：

- [ ] `ffprobe` 的分辨率、帧率、时长与预期一致
- [ ] 唯一帧率 ≥ 预期（1× 要 ≥24，慢放要 ≥48）
- [ ] 抽帧看过：不是白屏、不是加载页、不是错误界面
- [ ] **第 0 帧能当封面**：`python3 scripts/check_hook.py <out.mp4>` 通过（首帧非暗场、开头在动）
- [ ] 光标位置正常（该出现的地方有，不该出现的没有）
- [ ] marks 时间码能对上画面（随机抽一个 mark 抽帧核对）
- [ ] 无窗口弹出过（除非事先说明）
- [ ] `<out>.meta.json` 已生成

讲解版额外：

- [ ] `check_hook.py` 三条全过：首帧亮度 ≥ 中位 × 0.8、前 3 秒在动、5 秒内出亮点
- [ ] `storyboard.md` 经过用户确认（措辞、顺序、时长）
- [ ] `verify_audio.py` 三项全过（回声 < 0.40、段间静音 ≈ lead+tail、电平正常）
- [ ] 语音识别复核无重复句
- [ ] **每段录像时长 ≥ D − 0.3s**：`build_narrated.py` 的报告里出现「尾部靠补帧撑满」就是不合格，
      说明那段有大段静止画面没推进帧
- [ ] **抽帧四点位**：段首静帧（不是白屏/未就绪）、动作中、段尾前 1s、段与段的接缝
- [ ] 字幕在底部、未被裁、不压住关键内容（大字结论页最容易叠上）
- [ ] 每段「最后一句话」对应「最后一个画面」（最容易漏）
- [ ] 取景棚场景两轮核对过：`?t=` 查排版、`play()` 查时机

## 八、详细资料

- `references/hook.md` —— 片头/封面帧：为什么第 0 帧必须在页面侧解决、`?hook=1` 桩怎么写、暗色界面怎么办
- `scripts/check_hook.py` —— 开头体检：首帧亮度、前 1 秒运动量、首个亮点到达时间，三条判据 PASS/FAIL
- `references/selection.md` —— 四条链路的实测数据、成本对照、为什么 60fps 是虚拟 vsync 不是天花板
- `references/narration.md` —— 讲解版全流程：分镜契约、分段录制、字幕渲染、**adelay 回声事故**完整复盘
- `references/studio.md` —— 取景棚：录不到的画面怎么用页面演出来（确定性/可寻址/可驱动、保帧、终端打字）
- `references/troubleshooting.md` —— 症状 → 先查什么 → 根因 → 修法，每条都对应一次真实踩坑
- `scripts/capture.mjs` —— 采集器本体（`--help` 看全参数）
- `scripts/narrated.sh` —— 讲解版一键流水线（旁白→字幕→分段录制→合成→体检）
- `scripts/narrate.py` / `caps.mjs` / `build_narrated.py` / `verify_audio.py` —— 讲解版四步，可单独调用
- `scripts/verify.sh` —— 单独校验任意视频的声明帧率 vs 真实信息量
- `templates/actions.example.mjs` —— 动作脚本模板
- `templates/narration.example.json` —— 分镜脚本模板
- `templates/narrated-segments.example.mjs` —— 讲解版分段动作脚本模板
- `templates/studio.example.html` —— 取景棚最小骨架（两个场景：聊天、终端；可直接跑）

## 九、边界

- **采集本身无音轨**。两条链路都不带声音（`--mute-audio` / `-an`）。讲解版的声音全是后期合成——别指望录到页面播放的声音，也**别用 `adelay` 补前导静音**（本机 ffmpeg 4.2.2 会叠出 450ms 回声，见 `references/narration.md`）。
- **`say` 只在 macOS 上可用**。别的平台自己合成 `audio/<id>.wav` 再跳步。
- **无感 ≠ 可以不插电**。休眠、锁屏、合盖都会中断采集。
- **改分辨率/缩放会让前后片段尺寸不一致**，拼接会跳。
- **页面里的 `requestAnimationFrame` 节奏受虚拟 vsync 约束**，headless 稳定 60，不要指望 99。
- **拼接用 `concat -c copy`，各段编码参数必须一致**。手工改过某段会拼出花屏或音画错位。
