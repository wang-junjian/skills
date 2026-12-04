#!/usr/bin/env node
/**
 * 网页操作视频采集器 —— 两条编码链路 × 两种窗口形态，一条命令出 mp4。
 *
 *   node capture.mjs --serve ./dist --out out/demo.mp4 --seconds 12
 *   node capture.mjs --url http://localhost:3000 --out out/demo.mp4 --engine recordvideo
 *   node capture.mjs --serve ./dist --script ./actions.mjs --out out/demo.mp4
 *
 * 引擎（--engine）
 *   cdp           CDP Page.startScreencast：逐帧 JPEG 落盘，采集与编码解耦。
 *                 headless 实测 57.5 采集 / 50.4 唯一帧，有窗口时 97.9 / 77.9。
 *   recordvideo   Playwright recordVideo：实时 VP9 编码进一个 webm。
 *                 headless 实测 50.1 唯一帧，单文件省磁盘，但片头含加载期。
 *
 * 模式（--mode）
 *   headless  默认。零窗口，用户完全无感知；必须走 channel:"chromium" 才有 GPU，否则 7fps。
 *   window    有窗口，可到 98.8fps；只在需要极限帧率或人肉盯页面时用（会弹窗）。
 *
 * 常用参数
 *   --out <path>          输出文件（.mp4 默认；.webm 保留原始封装）
 *   --serve <dir>         起一个 127.0.0.1 随机端口静态服务器（SPA 回退 index.html）
 *   --url <url>           直接访问已有地址（与 --serve 二选一）
 *   --size <WxH>          视口，默认 1920x1080（自动取偶）
 *   --seconds <n>         录制时长，默认 10
 *   --fps <n>             输出帧率，默认 30（两种引擎一致）
 *   --capture-fps <n>     recordvideo 的录制帧率，默认 60（cdp 忽略此项）
 *   --quality <n>         cdp JPEG 质量，默认 92
 *   --mode <m>            headless | window
 *   --engine <e>          cdp | recordvideo
 *   --script <file.mjs>   动作脚本，export default async (page, ctx) => {}
 *   --ready "<js>"        就绪表达式（默认 document.readyState==='complete'）
 *   --warmup <ms>         就绪后再静置，默认 800
 *   --cursor / --no-cursor  注入可见光标与点击涟漪（默认开；headless 下没有系统光标）
 *   --frames <dir>        保留 JPEG 帧序列（cdp）
 *   --timing <m>          average | exact（cdp 编码时的时间轴，默认 average）
 *   --trim <s>            recordvideo 片头裁切秒数，默认自动；0 = 不裁
 *   --raw                 同时保留 recordvideo 的原始 webm
 *   --project <dir>       解析 playwright 依赖的根，默认 cwd
 *   --verify / --no-verify  录完做 mpdecimate 唯一帧校验（默认开）
 *   --dry-run             只打印解析出来的方案，不启动浏览器
 *   -h, --help
 */

import { createServer } from "node:http";
import { createReadStream, existsSync, mkdirSync, rmSync, statSync, writeFileSync, readFileSync } from "node:fs";
import { writeFile } from "node:fs/promises";
import { extname, join, resolve, dirname, basename } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { spawn, spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";

// ---------------------------------------------------------------- 参数
const argv = process.argv.slice(2);
const has = (k) => argv.includes(`--${k}`);
const val = (k, d = null) => {
  const i = argv.indexOf(`--${k}`);
  if (i === -1) return d;
  const v = argv[i + 1];
  return v && !v.startsWith("--") ? v : true;
};
const num = (k, d) => {
  const v = val(k);
  return v === null || v === true ? d : Number(v);
};
const flag = (k, d = false) => {
  if (has(`no-${k}`)) return false;
  if (has(k)) return true;
  return d;
};

if (argv.includes("-h") || has("help") || argv.length === 0) {
  const src = readFileSync(fileURLToPath(import.meta.url), "utf8");
  const body = src.slice(src.indexOf("/**") + 3, src.indexOf("*/"));
  console.log(body.split("\n").map((l) => l.replace(/^\s*\*\s?/, "")).join("\n").trim());
  process.exit(0);
}

const OUT = val("out");
const SERVE = val("serve");
const URL_ARG = val("url");
// 大小写、连字符都容错：recordVideo / record-video / RecordVideo 都归一到 recordvideo
const norm = (v, d) => String(v || d).toLowerCase().replace(/[-_]/g, "");
const ENGINE = norm(val("engine", "cdp"));
const MODE = norm(val("mode", "headless"));
const SECONDS = num("seconds", 10);
const [SW, SH] = String(val("size", "1920x1080")).split("x").map(Number);
const VW = Math.max(2, SW & ~1); // yuv420 要求偶数边长，奇数会被静默改写
const VH = Math.max(2, SH & ~1);
const OUT_FPS = num("fps", 30);
const CAP_FPS = num("capture-fps", 60);
const QUALITY = num("quality", 92);
const SCRIPT = val("script");
const READY = val("ready", "document.readyState === 'complete'");
const WARMUP = num("warmup", 800);
const CURSOR = flag("cursor", true);
const FRAMES_ARG = val("frames");
const TIMING = String(val("timing", "average"));
const TRIM_OVERRIDE = val("trim"); // recordvideo 专用：手动指定片头裁切秒数，0 = 不裁
const KEEP_RAW = flag("raw", false);
const PROJECT = val("project", process.cwd());
const VERIFY = flag("verify", true);
const DRY = flag("dry-run", false);

const log = (...a) => console.log(...a);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

if (!OUT && !DRY) {
  console.error("缺少 --out <path>");
  process.exit(1);
}
if (!SERVE && !URL_ARG) {
  console.error("需要 --url <url> 或 --serve <dir>");
  process.exit(1);
}
if (!["cdp", "recordvideo"].includes(ENGINE)) {
  console.error(`--engine 只能是 cdp 或 recordvideo，收到 ${ENGINE}`);
  process.exit(1);
}
if (!["headless", "window"].includes(MODE)) {
  console.error(`--mode 只能是 headless 或 window，收到 ${MODE}`);
  process.exit(1);
}

// ---------------------------------------------------------------- 方案解析（--dry-run 也会走这里）
const plan = {
  engine: ENGINE,
  mode: MODE,
  viewport: `${VW}x${VH}`,
  outputFps: OUT_FPS,
  captureFps: ENGINE === "recordvideo" ? CAP_FPS : null,
  expectedUniqueFps:
    MODE === "headless"
      ? "≈50（60Hz 虚拟 vsync 封顶，两条链路实测打平）"
      : ENGINE === "cdp" ? "≈78（120Hz 屏实测）" : "≈45",
  disk: ENGINE === "cdp"
    ? `≈${Math.round((VW * VH * 0.09 * 60) / 1e6)} MB/秒（JPEG 落盘，1080p@60 实测 183KB/帧）`
    : "单文件，约为 CDP 的 1/7",
  zeroWindow: MODE === "headless",
  cursorOverlay: CURSOR,
};
if (DRY) {
  console.log(JSON.stringify(plan, null, 2));
  process.exit(0);
}

// ---------------------------------------------------------------- 内置静态服务器
const MIME = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8", ".map": "application/json",
  ".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".bin": "application/octet-stream",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
  ".svg": "image/svg+xml", ".ico": "image/x-icon", ".wasm": "application/wasm",
  ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
  ".mp4": "video/mp4", ".webm": "video/webm", ".ogg": "audio/ogg", ".mp3": "audio/mpeg",
};

function serve(root) {
  return new Promise((res, rej) => {
    const srv = createServer((req, rq) => {
      let p;
      try {
        p = decodeURIComponent((req.url || "/").split("?")[0]);
      } catch {
        rq.writeHead(400).end();
        return;
      }
      let file = join(root, p);
      if (!resolve(file).startsWith(resolve(root))) {
        rq.writeHead(403).end();
        return;
      }
      if (!existsSync(file) || statSync(file).isDirectory()) file = join(root, "index.html");
      if (!existsSync(file)) {
        rq.writeHead(404).end();
        return;
      }
      rq.writeHead(200, {
        "content-type": MIME[extname(file).toLowerCase()] || "application/octet-stream",
        "cache-control": "no-store",
      });
      createReadStream(file).pipe(rq);
    });
    srv.on("error", rej);
    srv.listen(0, "127.0.0.1", () => res({ srv, port: srv.address().port }));
  });
}

// ---------------------------------------------------------------- 光标注入
// headless 没有系统光标，页面自己动会显得像「自己操作自己」。
// 这段在 document_start 注入，跟着真实的 CDP 输入事件走（page.mouse.* 是可信事件，
// DOM 一定能收到），所以不依赖任何业务代码。
const CURSOR_SRC = `
(() => {
  if (window.__capCursor) return;
  window.__capCursor = true;
  const mount = () => {
    if (!document.body) { requestAnimationFrame(mount); return; }
    const wrap = document.createElement("div");
    wrap.setAttribute("data-cap-cursor", "");
    wrap.style.cssText = "position:fixed;left:0;top:0;width:0;height:0;z-index:2147483647;pointer-events:none;";
    const arrow = document.createElement("div");
    arrow.style.cssText = "position:absolute;width:22px;height:22px;filter:drop-shadow(0 1px 2px rgba(0,0,0,.5));";
    arrow.innerHTML = '<svg width="22" height="22" viewBox="0 0 22 22" xmlns="http://www.w3.org/2000/svg"><path d="M2 1.5 L2 17.2 L6.3 13.2 L8.9 19.8 L11.8 18.5 L9.2 12.1 L14.9 12.1 Z" fill="#ffffff" stroke="#111827" stroke-width="1.4" stroke-linejoin="round"/></svg>';
    wrap.appendChild(arrow);
    (document.body || document.documentElement).appendChild(wrap);
    let x = -200, y = -200, raf = 0;
    const flush = () => { raf = 0; wrap.style.transform = "translate3d(" + x + "px," + y + "px,0)"; };
    window.addEventListener("mousemove", (e) => {
      x = e.clientX; y = e.clientY;
      if (!raf) raf = requestAnimationFrame(flush);
    }, true);
    window.addEventListener("mousedown", (e) => {
      const r = document.createElement("div");
      r.style.cssText = "position:fixed;left:" + e.clientX + "px;top:" + e.clientY +
        "px;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;" +
        "border:2px solid rgba(37,99,235,.9);background:rgba(37,99,235,.25);z-index:2147483647;" +
        "pointer-events:none;transform:scale(.4);opacity:.95;" +
        "transition:transform .45s cubic-bezier(.2,.7,.3,1),opacity .45s ease-out;";
      (document.body || document.documentElement).appendChild(r);
      requestAnimationFrame(() => { r.style.transform = "scale(3.4)"; r.style.opacity = "0"; });
      setTimeout(() => r.remove(), 520);
    }, true);
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, { once: true });
  else mount();
})();
`;

// ---------------------------------------------------------------- 载入 playwright
function loadPlaywright(hint) {
  const roots = [hint, process.cwd(), process.env.PROJECT_ROOT].filter(Boolean);
  for (const r of roots) {
    try {
      const req = createRequire(join(resolve(r), "package.json"));
      return req("playwright");
    } catch {}
  }
  try {
    return createRequire(import.meta.url)("playwright");
  } catch {}
  throw new Error(
    `找不到 playwright。在目标项目里 npm i -D playwright，或用 --project <dir> 指定根目录。\n` +
    `已尝试：${roots.join(", ")}`
  );
}

// ---------------------------------------------------------------- 时间轴
const meta = { engine: ENGINE, mode: MODE, size: `${VW}x${VH}`, marks: [], frames: 0, frameTimes: null };

// ---------------------------------------------------------------- 主流程
let server = null;
let browser = null;
let ctx = null;
let framesDir = null;
let tCtx = 0;
let tAction = 0;
let capMs = 0;
let declaredFps = 0;
let frameCount = 0;
let frameTimes = null;
let rawVideoPath = null;

try {
  if (SERVE && !existsSync(resolve(String(SERVE), "index.html"))) {
    throw new Error(`--serve 目录里没有 index.html：${resolve(String(SERVE))}`);
  }

  let base = URL_ARG ? String(URL_ARG) : null;
  if (!base) {
    const s = await serve(resolve(String(SERVE)));
    server = s.srv;
    base = `http://127.0.0.1:${s.port}/`;
  }

  log(`方案 ${MODE} / ${ENGINE}${ENGINE === "recordvideo" ? `@${CAP_FPS}` : ""} → ${OUT_FPS}fps · ${VW}x${VH}${CURSOR ? " · 光标注入" : ""}`);

  const { chromium } = loadPlaywright(String(PROJECT));

  const launchArgs = {
    headless: MODE !== "window",
    args: [
      "--hide-scrollbars",
      "--mute-audio",
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-backgrounding-occluded-windows",
      "--disable-renderer-backgrounding",
      "--disable-features=CalculateNativeWinOcclusion",
      "--autoplay-policy=no-user-gesture-required",
      "--force-device-scale-factor=1",
    ],
  };

  // 关键分叉：headless 下不给 channel，Playwright 会启动 chromium-headless-shell，
  // WebGL 退到 SwiftShader，实测只剩 7.4fps 且不报任何错。
  if (launchArgs.headless) {
    try {
      browser = await chromium.launch({ ...launchArgs, channel: "chromium" });
    } catch {
      browser = await chromium.launch(launchArgs);
      console.warn(
        "\n⚠ 回退到默认 headless 内核（chrome-headless-shell）：GPU 不可用，3D/Canvas 页面帧率会掉到 5–7fps。\n" +
        "  修：npx playwright install chromium --with-deps（要的是 chromium-*，不是 chromium_headless_shell-*）\n"
      );
    }
  } else {
    browser = await chromium.launch(launchArgs);
  }

  const ctxOpts = { viewport: { width: VW, height: VH }, deviceScaleFactor: 1 };
  if (ENGINE === "recordvideo") {
    // 不传 size = 800×450；不传 fps = 25。两个默认值都静默生效。
    rawVideoPath = join(tmpdir(), `cap-raw-${Date.now()}.webm`);
    ctxOpts.recordVideo = {
      dir: dirname(rawVideoPath),
      size: { width: VW, height: VH },
      fps: CAP_FPS,
    };
  }
  tCtx = Date.now();
  ctx = await browser.newContext(ctxOpts);
  if (CURSOR) await ctx.addInitScript({ content: CURSOR_SRC });

  const page = await ctx.newPage();
  if (page.setDefaultTimeout) page.setDefaultTimeout(15000);
  page.on("pageerror", (e) => console.warn("  [pageerror]", e.message));
  page.on("requestfailed", (r) => {
    const u = r.url();
    if (!/favicon/.test(u)) console.warn("  [requestfailed]", u, r.failure()?.errorText || "");
  });

  const tNav = Date.now();
  await page.goto(base, { waitUntil: "load", timeout: 60000 });
  log(`加载 ${base}（${MODE} / ${ENGINE} / ${VW}x${VH}）`);

  // 就绪：默认 load 完成；SPA 用 --ready 传更精确的断言
  try {
    await page.waitForFunction(READY, null, { timeout: 30000, polling: 250 });
  } catch {
    console.warn(`  ⚠ --ready 表达式 30s 内未成立，继续录制（可能录到未就绪画面）`);
  }
  await sleep(WARMUP);

  // 解锁 AudioContext / 触发首次交互
  await page.mouse.move(Math.round(VW / 2), Math.round(VH / 2)).catch(() => {});
  await sleep(120);

  // 动作上下文
  const actionStart = () => {
    tAction = Date.now();
  };
  const ctxApi = {
    VW, VH,
    sleep,
    mark: (name) => {
      meta.marks.push({ name, t: +((Date.now() - tAction) / 1000).toFixed(3) });
      log(`  mark ${name} @ ${((Date.now() - tAction) / 1000).toFixed(2)}s`);
    },
    log: (...a) => log("  ·", ...a),
    page,
  };

  const runActions = async () => {
    if (SCRIPT) {
      const mod = await import(pathToFileURL(resolve(String(SCRIPT))).href);
      const fn = mod.default || mod.run;
      if (typeof fn !== "function") throw new Error(`--script 需要 export default async (page, ctx) => {}`);
      await fn(page, ctxApi);
      return;
    }
    // 没给脚本时只做等待：适合「页面自己会动」的演示（动画、自动轮播、游戏 demo）
    await sleep(SECONDS * 1000);
  };

  if (ENGINE === "cdp") {
    framesDir = FRAMES_ARG ? resolve(String(FRAMES_ARG)) : join(tmpdir(), `cap-frames-${Date.now()}`);
    mkdirSync(framesDir, { recursive: true });

    const cdp = await ctx.newCDPSession(page);
    let n = 0;
    const writes = [];
    const times = [];
    let tFirst = 0;
    cdp.on("Page.screencastFrame", (e) => {
      const now = Date.now();
      if (!tFirst) tFirst = now;
      times.push(now - tFirst);
      const seq = ++n;
      // 先回执再写盘：同步写 1080p JPEG 会让回调阻塞约 40ms，直接压掉采集帧率。
      // 顺序反了 = 在途窗口塞满 = 浏览器停推帧 = 画面冻结。
      cdp.send("Page.screencastFrameAck", { sessionId: e.sessionId }).catch(() => {});
      writes.push(
        writeFile(join(framesDir, String(seq).padStart(6, "0") + ".jpg"), Buffer.from(e.data, "base64")).catch(() => {})
      );
    });

    await page.bringToFront().catch(() => {});
    await cdp.send("Page.startScreencast", {
      format: "jpeg", quality: QUALITY, maxWidth: VW, maxHeight: VH, everyNthFrame: 1,
    });
    actionStart();
    await runActions();
    capMs = Date.now() - tAction;
    await cdp.send("Page.stopScreencast");
    await Promise.all(writes);
    await sleep(150);

    frameCount = n;
    frameTimes = times;
    if (n < 5) throw new Error(`只采到 ${n} 帧，页面大概率没在渲染（检查是否白屏 / WebGL 失败）`);
    declaredFps = +(n / (capMs / 1000)).toFixed(2);
    log(`采集 ${n} 帧 / ${(capMs / 1000).toFixed(2)}s = ${declaredFps} fps`);
  } else {
    // recordvideo：录制从 newContext 那一刻就开始了，片头一定带加载期
    actionStart();
    const trimLead = +((tAction - tCtx) / 1000).toFixed(3);
    await runActions();
    capMs = Date.now() - tAction;

    // 顺序决定文件是否完整：ctx.close() → saveAs() → browser.close()
    const video = page.video();
    if (!video) throw new Error("page.video() 为空，recordVideo 没生效");
    await ctx.close();
    ctx = null;
    const saved = await video.saveAs(rawVideoPath);
    meta.trimStart = trimLead;
    rawVideoPath = saved || rawVideoPath;
    log(`录制完成 ${(capMs / 1000).toFixed(2)}s（片头加载期 ${trimLead}s${extname(String(OUT)).toLowerCase() === ".webm" ? "，webm 原样保留不裁" : "，转码时裁掉"}）`);
  }

  meta.frames = frameCount;
  meta.ms = capMs;
  meta.capturedFps = declaredFps || null;
  if (frameTimes && frameTimes.length) meta.frameTimes = frameTimes;

  // ---------------------------------------------------------------- 编码
  const outPath = resolve(String(OUT));
  mkdirSync(dirname(outPath), { recursive: true });
  const toMp4 = extname(outPath).toLowerCase() !== ".webm";

  const ffArgs = ["-y", "-loglevel", "error"];
  if (ENGINE === "cdp") {
    if (TIMING === "exact" && frameTimes && frameTimes.length > 3) {
      // 帧间隔不均时用 concat 明确写出每帧时长，时间轴才和真实操作对齐
      const listPath = join(framesDir, "list.txt");
      const lines = [];
      const pad = (i) => String(i).padStart(6, "0") + ".jpg";
      for (let i = 0; i < frameCount; i++) {
        const a = frameTimes[i];
        const b = i + 1 < frameCount ? frameTimes[i + 1] : a + 1000 / declaredFps;
        const dur = Math.max(1 / 240, (b - a) / 1000);
        lines.push(`file '${pad(i + 1)}'`, `duration ${dur.toFixed(5)}`);
      }
      lines.push(`file '${pad(frameCount)}'`);
      writeFileSync(listPath, lines.join("\n"));
      ffArgs.push("-f", "concat", "-safe", "0", "-i", listPath);
      ffArgs.push("-vf", `fps=${OUT_FPS},scale=${VW}:${VH}:flags=lanczos`);
    } else {
      ffArgs.push("-framerate", String(declaredFps), "-i", join(framesDir, "%06d.jpg"));
      ffArgs.push("-vf", `fps=${OUT_FPS}`);
    }
  } else {
    ffArgs.push("-i", rawVideoPath);
    // -ss 放在 -i 之后：输入定位会跳到关键帧，VP9 的 GOP 可能很长，裁出来的片头会漂
    // 留 0.3s 前摇：录制的真实起点比 tCtx 晚一点，直接按 trimStart 切会吃掉第一个动作。
    // 前摇对剪辑也是好事 —— 第一个点击前留一口气，观感更自然。
    const PRE = 0.3;
    const auto = Math.max(0, meta.trimStart - PRE);
    const trim = TRIM_OVERRIDE !== null && TRIM_OVERRIDE !== true ? Number(TRIM_OVERRIDE) : auto;
    meta.trimStart = trim;
    if (toMp4 && trim > 0.05) ffArgs.push("-ss", String(trim));
    // 同时截尾：关闭 context 时页面还在渲染，会多录 0.5–1s。截到动作时长，marks 才能直接当时间码用。
    if (toMp4) ffArgs.push("-t", (capMs / 1000 + PRE).toFixed(3));
    // 成片第 0 帧 = 动作开始前 PRE 秒，marks 整体平移后可当剪辑时间码直接用
    if (toMp4) meta.marks.forEach((m) => { m.t = +(m.t + PRE).toFixed(3); });
    meta.markOrigin = toMp4 ? "video-start" : "action-start";
    if (toMp4) ffArgs.push("-vf", `fps=${OUT_FPS}`);
  }

  if (toMp4) {
    ffArgs.push("-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart");
  } else if (ENGINE === "recordvideo") {
    ffArgs.push("-c", "copy"); // webm 原样保留，零重编码
  } else {
    // cdp 的帧序列必须编码；webm 容器配 VP9
    ffArgs.push("-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0", "-row-mt", "1");
  }
  ffArgs.push(outPath);

  const ff = spawnSync("ffmpeg", ffArgs, { encoding: "utf8" });
  if (ff.status !== 0) throw new Error(`ffmpeg 失败：\n${(ff.stderr || "").slice(-1200)}`);

  // 保留原始 webm
  if (ENGINE === "recordvideo" && KEEP_RAW && toMp4) {
    const rawOut = outPath.replace(/\.[^.]+$/, "") + ".raw.webm";
    await writeFile(rawOut, readFileSync(rawVideoPath));
    log(`原始 webm 保留在 ${rawOut}`);
  }

  // ---------------------------------------------------------------- 探测
  const probe = spawnSync("ffprobe", [
    "-v", "error", "-select_streams", "v:0",
    "-show_entries", "stream=width,height,r_frame_rate,nb_frames,codec_name",
    "-show_entries", "format=duration,size", "-of", "json", outPath,
  ], { encoding: "utf8" });
  let info = null;
  if (probe.status === 0) {
    try { info = JSON.parse(probe.stdout); } catch {}
  }
  const st = info?.streams?.[0];
  if (ENGINE === "recordvideo" && st?.nb_frames && !meta.frames) meta.frames = Number(st.nb_frames);
  const fmt = info?.format;
  const duration = fmt ? Number(fmt.duration) : capMs / 1000;
  const sizeMB = fmt ? Number(fmt.size) / 1048576 : 0;

  log("");
  log(`输出 ${outPath}`);
  if (st) log(`  ${st.codec_name} ${st.width}x${st.height} @ ${st.r_frame_rate} · ${duration.toFixed(2)}s · ${sizeMB.toFixed(1)} MB · ${st.nb_frames || "?"} 帧`);
  else log(`  ${duration.toFixed(2)}s · ${sizeMB.toFixed(1)} MB（ffprobe 解析失败，跳过详细字段）`);

  // ---------------------------------------------------------------- 唯一帧校验
  // 声明帧率是配额，不是产能。只有 mpdecimate 去重后的数才是视频真实信息量，
  // 也是判断「这个素材够不够做慢放」的唯一依据。
  if (VERIFY) {
    const dec = spawnSync("ffmpeg", [
      "-v", "info", "-i", outPath,
      "-vf", "mpdecimate=hi=768:lo=320:frac=0.33",
      "-vsync", "0", "-f", "null", "-",
    ], { encoding: "utf8" });
    const m = /frame=\s*(\d+)/.exec(dec.stderr || "");
    if (m && duration > 0) {
      const uniq = Number(m[1]);
      const ufps = uniq / duration;
      log(`  唯一帧 ${uniq} → ${ufps.toFixed(1)} fps（去重后真实信息量）`);
      if (uniq <= 3) log(`  ⚠ 画面几乎完全静止（${uniq} 个唯一帧）：确认这不是「录到了静止的菜单/加载页」——查 --ready 断言与动作脚本是否真的把页面推动了。`);
      else if (ufps < 24) log(`  ⚠ 有效帧率偏低：动作会一跳一跳。先查是否踩了 SwiftShader（5–7fps），再看页面本身帧率。`);
      else if (ufps < 48) log(`  · 1× 播放够用；不要做 2× 慢放（慢放后只剩 ${(ufps / 2).toFixed(0)}fps）。`);
      else log(`  · 可支撑 2× 慢放（慢放后 ≈${(ufps / 2).toFixed(0)}fps）。`);
      meta.uniqueFrames = uniq;
      meta.uniqueFps = +ufps.toFixed(1);
    }
  }

  meta.out = outPath;
  meta.duration = +duration.toFixed(3);
  meta.sizeMB = +sizeMB.toFixed(2);
  const metaPath = outPath.replace(/\.[^.]+$/, "") + ".meta.json";
  writeFileSync(metaPath, JSON.stringify(meta, null, 2));
  log(`  时间码 ${metaPath}${meta.marks.length ? `（${meta.marks.length} 个 mark）` : ""}`);
} catch (err) {
  console.error("\n失败:", err?.message || err);
  process.exitCode = 1;
} finally {
  if (ctx) await ctx.close().catch(() => {});
  if (browser) await browser.close().catch(() => {});
  if (server) server.close();
  if (!FRAMES_ARG && framesDir && existsSync(framesDir)) {
    try { rmSync(framesDir, { recursive: true, force: true }); } catch {}
  } else if (FRAMES_ARG && framesDir) {
    log(`帧序列保留在 ${framesDir}`);
  }
  if (rawVideoPath && ENGINE === "recordvideo" && existsSync(rawVideoPath) && !KEEP_RAW) {
    try { rmSync(rawVideoPath, { force: true }); } catch {}
  }
}
