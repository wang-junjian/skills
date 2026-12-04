#!/usr/bin/env node
/**
 * 字幕条渲染器 —— 把 plan.json 里的每条字幕渲染成透明 PNG，供 ffmpeg overlay 烧进画面。
 *
 *   node caps.mjs --work .work
 *   node caps.mjs --work .work --font-size 34 --theme light --project ./app
 *
 * 为什么不用 drawtext：字号/圆角/内边距/投影都要手调滤镜串，中文字体还得依赖 fontconfig；
 * 用浏览器渲一次拿到位图，所见即所得，改样式只改 CSS。
 *
 * 产出 <work>/caps/<id>-<n>.png（带 alpha）。
 * 设计约定：深色半透明药丸 + 浅色字，落在画面底部居中，距底 56px；
 * 亮色主题页面也用深色药丸（对比度更稳），除非视频整体是深底 → --theme light 给药丸换浅底深字。
 */
import { createRequire } from "node:module";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { resolve, join } from "node:path";

const argv = process.argv.slice(2);
const val = (k, d = null) => {
  const i = argv.indexOf(`--${k}`);
  if (i === -1) return d;
  const v = argv[i + 1];
  return v && !v.startsWith("--") ? v : true;
};

const WORK = resolve(String(val("work", ".work")));
const FONT = String(val("font", '"PingFang SC","Hiragino Sans GB","Noto Sans CJK SC",system-ui,sans-serif'));
const SIZE = Number(val("font-size", 37));
const MAXW = Number(val("max-width", 1660));
const MINW = Number(val("min-width", 660));
const DSF = Number(val("dsf", 2));
const THEME = String(val("theme", "dark"));
const PROJECT = val("project", null);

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

const planPath = join(WORK, "plan.json");
let plan;
try {
  plan = JSON.parse(readFileSync(planPath, "utf8"));
} catch (e) {
  console.error(`读不到 ${planPath}。先跑 narrate.py 生成 plan.json。`);
  process.exit(1);
}
const segments = plan.segments || plan;
const capDir = join(WORK, "caps");
mkdirSync(capDir, { recursive: true });

const css =
  THEME === "light"
    ? `color:#12161f;background:rgba(250,251,253,.92);box-shadow:0 6px 26px rgba(0,0,0,.18);`
    : `color:#f7f8fb;background:rgba(14,18,30,.80);box-shadow:0 6px 26px rgba(0,0,0,.28);`;

const { chromium } = loadPlaywright(PROJECT);
const browser = await chromium.launch({ headless: true, channel: "chromium" });
// 视口高度给足两行：长句折行时不能被裁掉
const page = await browser.newPage({ viewport: { width: 1920, height: 460 }, deviceScaleFactor: DSF });
await page.setContent(`<!DOCTYPE html><html><head><meta charset="utf-8"><style>
  html,body{margin:0;padding:0;background:transparent;}
  #wrap{width:1920px;display:flex;justify-content:center;align-items:flex-start;}
  #cap{
    display:inline-block;box-sizing:border-box;
    max-width:${MAXW}px;min-width:${MINW}px;
    font-family:${FONT};
    font-size:${SIZE}px;line-height:1.5;font-weight:500;letter-spacing:.015em;
    padding:${Math.round(SIZE * 0.46)}px ${Math.round(SIZE * 1.14)}px;
    border-radius:${Math.round(SIZE * 0.43)}px;text-align:center;
    ${css}
  }
</style></head><body><div id="wrap"><div id="cap"></div></div></body></html>`);

const PAD = Math.round(SIZE * 0.46); // 与上面 padding 的纵向分量一致
const clean = (t) => t.replace(/[，、；：,.;:\s]+$/, "");
let n = 0;
const warn = [];
for (const seg of segments) {
  const cues = seg.cues || [];
  for (let i = 0; i < cues.length; i++) {
    const text = clean(cues[i].text);
    await page.evaluate((t) => {
      document.getElementById("cap").textContent = t;
    }, text);
    const el = page.locator("#cap");
    const box = await el.boundingBox();
    const file = join(capDir, `${seg.name}-${i + 1}.png`);
    await el.screenshot({ path: file, omitBackground: true });
    n++;
    const lines = Math.max(1, Math.round((box.height - 2 * PAD) / (SIZE * 1.5)));
    console.log(`  ${seg.name}-${i + 1}  ${Math.round(box.width)}x${Math.round(box.height)}  ${lines > 1 ? `${lines} 行` : "1 行"}  ${text}`);
    if (lines > 2) warn.push(`${seg.name}-${i + 1} 折成 ${lines} 行：${text}`);
  }
}
await browser.close();

const total = segments.reduce((s, x) => s + (x.cues || []).length, 0);
console.log(`\n${n} 张字幕图 → ${capDir}（plan 里共 ${total} 条）`);
if (n !== total) console.log(`⚠ 数量不一致，检查 plan.json`);
if (warn.length) {
  console.log(`\n⚠ 这些字幕超过两行，考虑在 narration.json 里断句：`);
  for (const w of warn) console.log(`  - ${w}`);
}
// dsf 一并写入：build_narrated.py 靠它把 2 倍像素的字幕缩回画布尺寸
writeFileSync(join(capDir, "manifest.json"), JSON.stringify({
  dsf: DSF, fontSize: SIZE, theme: THEME,
  segments: segments.map((s) => ({
    name: s.name,
    files: (s.cues || []).map((_, i) => `${s.name}-${i + 1}.png`),
  })),
}, null, 1));
