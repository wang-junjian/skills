# 选型与实测数据

所有数字都是在同一台机器、同一段动作（7.7s，格斗游戏对战）、1920×1080、Playwright 1.64.1 / Chromium 1248 上跑出来的。换机器后绝对值会变，**相对关系**才是结论。

## 1. 四条组合

| # | 组合 | 采集帧率 | 输出 fps=30 时的唯一帧 | 输出 fps=60 时的唯一帧 | 磁盘 |
|---|---|---|---|---|---|
| A | headless + CDP | 57.5–60 | 28.1 | 50.4 | 帧序列临时落盘，峰值 ≈11 MB/秒 |
| B | headless + recordVideo@60 | ≤60 | 26.5 | 50.1 | 单 webm，9 秒约 23 MB |
| C | window + CDP | 97.9 | 77.9（含 2× 慢放仍 27.8） | — | 同 A |
| D | window + recordVideo@60 | 60 | 45.2 | — | 同 B |

2026-11-02（headed）与 2026-11-03（headless）两次实测，同一段动作。

## 2. 一个必须知道的反直觉结论

**headless 下，两条链路的差距几乎消失。**

headed 时 CDP 能采到 97.85 fps、去重后 77.9，而 recordVideo 卡在 47.8——差 1.6 倍，选型很好做。
但 headless 没有真实显示器，合成器挂在一块 **60Hz 虚拟显示器**上，出帧上限就被钉在 60：

```
headless + CDP        57.5 采集 → 50.4 唯一帧（输出 60）
headless + recordVideo 60 声明 → 50.1 唯一帧（输出 60）
```

两条链路打平了。**所以 headless 下不要再拿「帧率高」当选 CDP 的理由**，真正的区别变成另外三件事：

| 维度 | CDP | recordVideo |
|---|---|---|
| 产物 | N 张 JPEG + meta.json | 单个 webm |
| 时间码 | 帧号 ÷ 实测帧率，脚本已算好写进 meta | 容器内时间戳，但要先裁掉加载期（±0.3s 不确定） |
| 分段 | 天然按场次起停 | 一个 page 一个文件，只能后期按 marks 切 |
| 依赖 | 采集端零依赖 | 需要 Playwright 专用 ffmpeg 二进制 |

结论仍然偏向 CDP：**时间码干净、不用裁片头、不依赖额外二进制**。recordVideo 的价值在批量与磁盘。

## 3. 为什么 60 不是能力上限

headless 的 60fps 是**虚拟 vsync 的节拍**，不是渲染或采集的极限。验证方式是解掉 vsync：

```
--disable-frame-rate-limit --disable-gpu-vsync
```

结果不是变快，而是**崩到 13fps**：rAF 失去节拍，合成器满载，screencast 的在途窗口被打满。这从反面证明限速器从来不在 `fps` 参数上，而在合成器真正能产出多少帧。

## 4. 为什么 recordVideo 的 fps 是配额

它把每帧 JPEG 连同时戳封进 Matroska 管道，喂给常驻 ffmpeg，输出侧写死 `-r {fps}`。**进来不够就复制上一帧补齐**，而不是丢时间。

| 设置 | 声明 | 总帧 | 去重后 | 有效 |
|---|---|---|---|---|
| fps: 25 | 25 | 225 | 199 | 22.1 |
| fps: 60 | 60 | 540 | 430 | 47.8 |
| fps: 90 | 90 | 810 | 529 | 58.8 |

fps:90 的 810 帧里有 281 帧是复制的。同时码率按 `w·h·fps/(800·450·25)` 同比放大，**每帧比特预算恒定**——提高 fps 不会更清楚，只会更大更卡。

推论：**任何「帧率/采样率」类参数，默认它描述配额，然后用去重验证产能。**

## 5. 慢放的门槛

2× 慢放的素材要求：**去重后 ≥48 唯一帧/秒**（慢放后还剩 24）。

headless 下 60fps 页面最多给到 ~50，勉强够；如果动作本身很慢（页面只有 30fps），怎么调都不够——这时候正确做法是**降低慢放倍率**（1.5× 而不是 2×），而不是把 `--fps` 往上调。

## 6. 安装与对账

```bash
npx playwright --version          # 1.64.1
npx playwright install --dry-run  # 看它想要哪些 revision
npx playwright install chromium ffmpeg
```

三个二进制，各自独立：

- `chromium-*` —— 完整 Chrome，headless 下也走 GPU（ANGLE/Metal）。**要的是这个**。
- `chromium_headless_shell-*` —— 精简壳，WebGL 走 SwiftShader，5–7fps。默认 `headless:true` 会选中它。
- `ffmpeg-*` —— 只在 recordVideo 时需要（约 2.9 MB）。

判断装完没装完：每个目录下的 `INSTALLATION_COMPLETE` 才是凭据，目录存在不算。
缓存里会有多代 chromium 并存（本机 1055/1208/1228/1234/1243/1247/1248 共 7 代），升级 JS 包后没重装浏览器，就会报 `Executable doesn't exist at .../chromium-1248/...`。
