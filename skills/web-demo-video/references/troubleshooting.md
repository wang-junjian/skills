# 故障对照表

按「症状 → 先查什么 → 根因 → 修法」排列。这些症状的共同点是：**都不报错**，或者报错信息指向错误的方向。

## 采集/帧率

| 症状 | 先查什么 | 根因与修法 |
|---|---|---|
| headless 下只有 5–7fps，不报错 | 读 WebGL 的 `UNMASKED_RENDERER_WEBGL`，看有没有 `SwiftShader` | 默认 `headless:true` 落到 `chrome-headless-shell`，无 GPU 合成。加 `channel:"chromium"` → 60fps |
| 采集成片「画面冻结」在中途 | 采集回调里有没有 `await` 耗时操作 | 没回执 = 在途窗口塞满 = Chromium 停止推帧。回执要早于写盘，重活挪到 promise/队列 |
| 去掉 vsync 反而更慢 | 是否加了 `--disable-frame-rate-limit` | 正常。失去节拍后合成器满载，在途窗口打满，13fps。别加这两个参数 |
| 输出写着 90fps 但看着卡 | `mpdecimate` 数唯一帧 | 标称是配额不是产能。接受 60，或改用 CDP |
| 页面 rAF 只有 30fps，录制也是 30 | 页面自身逻辑 | 采集不可能比页面快。慢放倍率要按页面实际帧率算 |
| `只采到 N 帧`（N<5） | 页面是不是白屏 | 页面没渲染。查 WebGL 初始化、构建产物路径、控制台报错 |

## 窗口/打扰

| 症状 | 根因与修法 |
|---|---|
| 窗口跑到屏幕外失败 | macOS 会把 `--window-position=-4000` 夹回 `(0,0)`，不可用。要么 headless，要么接受窗口在屏幕上 |
| 最小化后 Dock 仍多一个图标 | 最小化不是「无窗口」。用户要求无感时只有 headless 达标 |
| 录制时不能操作电脑 | 只有 `window` 模式才有这个问题。headless 无窗口，采集走合成器输出，与用户输入互不干扰 |

## recordVideo 专属

| 症状 | 先查什么 | 根因与修法 |
|---|---|---|
| 成片糊、只有 800×450 | `ffprobe -show_entries stream=width,height` | 没传 `recordVideo.size`，按最长边 800 等比缩小。显式传 1920×1080 |
| 帧率恒定 25，怎么调都不变 | `ffprobe -show_entries stream=r_frame_rate` | 没传 `fps`，落到 `kDefaultFps=25` |
| `Target closed` | 三个关闭调用的顺序 | `ctx.close()` → `video.saveAs()` → `browser.close()`。顺序错就报这个，或拿到没有索引的 webm |
| webm 能播但时长显示 0 | 同上 | 索引（Cues）没写完，说明 `stdin.end()` 之前进程就被关了 |
| 片头有 7–9 秒加载画面 | — | 录制从 context 创建就开始，早于 `goto`。脚本按 `trimStart` 自动裁，误差 ±0.3s |
| `Executable doesn't exist at .../ffmpeg-1013/...` | `ls ~/Library/Caches/ms-playwright/ffmpeg-1013/` 有没有 `INSTALLATION_COMPLETE` | 下载中断。`npx playwright install ffmpeg`（2.9 MB，最快） |
| `Executable doesn't exist at .../chromium-1248/...` | `npx playwright --version` 与 `install --dry-run` 对 revision | 升级了 JS 包但没重装浏览器，缓存里还是旧 revision。`npx playwright install chromium` |

## CDP 专属

| 症状 | 根因与修法 |
|---|---|
| 成片时间对不上 | 帧间隔不均匀，不能用固定帧率换算。脚本已把实测 fps 与逐帧时间戳写进 `meta.json`；需要精确时用 `--timing exact` |
| 磁盘被吃满 | 1080p / q92 平均 183 KB/帧，60fps 即 ≈11 MB/秒。长时间录制要么降 `--quality`，要么边录边转 |
| 编码报 `Filtergraph ... but codec copy was selected` | 同时要滤镜又要流拷贝。CDP 出 webm 必须重编码（脚本已按容器自动选 VP9） |

## 讲解版（旁白/字幕/音轨）

| 症状 | 先查什么 | 根因与修法 |
|---|---|---|
| **旁白有回响，同一句话听两遍** | 450ms 处归一化自相关（`verify_audio.py` 一键） | 用 `adelay=450` 补前导静音。ffmpeg 4.2.2 下它变成 `0.5·s(t)+0.5·s(t−450ms)` 的叠加：相关峰 0.55、电平低 3dB、段间静音从 1.0s 掉到 0.64s。改用 `aevalsrc` + `concat`（见 `narration.md`） |
| 旁白与画面差 1–2 秒，且越到后面越偏 | 是不是一条长镜头录完再铺旁白 | 采集帧率在滚动段 36fps / 静止段 20fps 之间跳，平均帧率重采样会让时间轴漂移。改分段录制，每段 `D = lead + 旁白 + tail` |
| 静止段帧率莫名掉到 20 | 停顿用的是 `ctx.sleep()` 还是 `hold()` | screencast 只推「画面有变化」的帧，纯静止时帧间隔到 200ms+。`hold()` 让光标 ±1px 微动，20→28fps |
| 跳到新页面后光标挂在左上角 | 导航后有没有 `recenter()` | 新页面还没收到过鼠标事件，光标层坐标是 (0,0)。`goto`/跳转/`goBack` 之后立刻 `page.mouse.move(中心)` |
| 段长比 D 长，末尾被剪掉 | 动作脚本里的停顿时长 | 分支写死了毫秒数。按 `T` 的比例写（`W = T*1000`），并用 `holdTo()` 兜住 deadline |
| 字幕糊成一团 / 位置偏 | `caps/manifest.json` 里的 `dsf` | 2 倍像素渲染的字幕必须 `scale=iw*0.5` 缩回。合成脚本按 manifest 反推，别手写 |
| 字幕以「，」结尾很怪 | 拆分后没洗标点 | 渲染时去掉尾部标点（`[，、；：,.;:]`）。长句按逗号拆开时必然出现 |
| 语音识别读成「这个站这个站叫」 | 直接用 ASR 听写成片音轨 | 这是回声最直观的复现方式。**修前修后都该跑一次**——比对文本比看波形快 |
| `say` 报没有语音 / 生成 0.016s 空文件 | `say -v '?'` 列表里有没有这个音色 | 音色包没下载（Eddy/Flo 等新音色常见）。中文用 `Tingting`，其它确认在列 |
| `/api/health` 这类纯文本页字太小 | — | `document.documentElement.style.zoom = "2"`（Chrome 的 JSON viewer 也吃这个） |
| 放大页面后页缘卡片/侧栏长出画面被裁 | `zoom` 的实际取值 | `zoom` **不改媒体查询**：媒体查询仍按设备宽 1920 判定，元素走的还是窄版布局，放大后越界。实测 1.45 会裁、1.3 是交点——录前用 `boundingBox()` 量那个临界值，别拍脑袋 |
| **整段画面比旁白晚约 1.2 秒** | 动作脚本里有没有多一次 `page.goto` | 录像起点是 `startScreencast`，它紧跟在 `page.goto(--url)` 之后、脚本之前。脚本里再导航一次，加载空白原样算进本段预算。把页面/场景写进 `--url`，脚本只校验不兜底 |
| 段长比 D 短好几秒，最后几秒画面完全静止 | `build_narrated.py` 报「尾部靠补帧撑满」 | screencast 只推「画面有变化」的帧，静止段不产帧。`tpad` 只克隆 `tail+1.5` 秒，短得多时该段补不到 D，拼接从此错位。让画面到段尾一直在动：`transform` 缓推铺满剩余时间，或给舞台挂 0.45% 呼吸缩放（见 `studio.md`） |

## 画面正确性

| 症状 | 根因与修法 |
|---|---|
| 数字对但画面错（例：伤害正确、攻击朝向反了） | 纯数值断言不够。必须抽帧真看。这是本技能要求「抽两帧 + 看图」的唯一原因 |
| 字幕压住大字结论 / 关键数字 | 字幕固定距底 64px，大字页要预留底部 200px 安全区，或把大字整体上移。**声明的所有自检都过，只有看图能发现** |
| 滚动截图/录制出现错位 | 页面有平滑滚动动画。注入 `html{scroll-behavior:auto !important}` |
| 光标不在预期位置 | 页面有自己的自定义光标或 canvas 内绘制。`--no-cursor` 关掉注入，或用页面自己的 |
| 首帧是骨架屏/加载页 | `--ready` 只用了默认的 `document.readyState`。换成业务断言：`--ready "!!document.querySelector('[data-loaded]')"` |
| 页面报 `ERR_ABORTED` 于静态资源 | 多为业务代码主动 abort 重复请求，不是采集问题。只有影响渲染时才追 |

## 环境

| 症状 | 根因与修法 |
|---|---|
| `找不到 playwright` | 脚本按 `--project` → cwd 的顺序找 `node_modules`。技能装在独立的 skills 目录、依赖装在项目里时，必须告诉它去哪找：`--project ./app`（或先在技能目录执行 `npm install`） |
| 采集中断，进程消失 | 休眠/锁屏/合盖。无人值守 ≠ 可以不插电 |
| 前后片段尺寸不一致，拼接跳 | 录制中途改了分辨率或系统缩放。全流程锁死同一 `--size` 与 `deviceScaleFactor:1` |
| CI/容器里只有 5fps | 无 GPU，退到 SwiftShader。3D 页面这条路不成立，改用截图 + 缓慢推拉，或换有 GPU 的机器 |
