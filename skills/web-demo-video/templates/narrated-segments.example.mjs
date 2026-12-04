/**
 * 讲解版分段动作脚本模板 —— 一段一个镜次，按旁白时长收尾。
 *
 * 用法（每段单独跑一次 capture.mjs）：
 *   WORK=.work BASE=http://127.0.0.1:3000 SEG=01-intro \
 *     node capture.mjs --url $BASE --script ./actions.mjs --out .work/segments/01-intro.mp4
 *
 * 契约：段长固定为 D = lead + 旁白时长 + tail，由 narrate.py 写进 plan.json。
 * 动作脚本只需在 deadline 前做完该做的事，剩下的用 fill() 补满——这样段内旁白与画面
 * 天然对齐，不依赖任何时间码推算。这也是分段录制相对一条长镜头的全部价值：
 * 改一句旁白只重录那一段，拼接时替换一个文件即可。
 *
 * 三条必须遵守的规矩，都是用返工换来的：
 *   1) 停顿一律用 hold()，不要用 ctx.sleep()。纯静止时 screencast 不推帧，帧间隔会拉到 200ms+，
 *      平均帧率重采样把静止段压短、动作段拉长，时间轴整体漂移。hold 让光标做 ±1px 微动，
 *      肉眼不可见但每帧都有新画面。
 *   2) 导航（page.goto/点击跳转/goBack）之后立刻 recenter()。新页面还没有系统光标位置，
 *      光标层会挂在视口左上角（0,0），观众看到箭头压在页眉上。
 *   3) page.evaluate 里不能引用 Node 侧的函数/常量（会报 ease is not defined）——要用的值
 *      必须通过参数传进去，缓动函数在浏览器里重新定义。
 */

import { readFileSync } from "node:fs";
import { resolve, join } from "node:path";

const WORK = resolve(process.env.WORK || ".work");
const BASE = process.env.BASE || "http://127.0.0.1:3000";
const SEG = process.env.SEG || "";

const plan = JSON.parse(readFileSync(join(WORK, "plan.json"), "utf8"));
const LEAD = plan.meta?.lead ?? 0.45;
const TAIL = plan.meta?.tail ?? 0.55;
const P = plan.segments.find((s) => s.name === SEG);
if (!P) {
  throw new Error(`未知段 ${SEG || "(空)"}，可选：${plan.segments.map((s) => s.name).join(", ")}`);
}
const T = P.dur; // 该段旁白时长

// ---------------------------------------------------------------- helpers
const ease = (p) => (p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2);

/** 停顿 + 光标微动（保帧率） */
const hold = async (page, ctx, ms) => {
  const t0 = Date.now();
  let i = 0;
  while (Date.now() - t0 < ms - 50) {
    i += 1;
    await page.mouse.move(ctx.cursor.x + (i % 2 ? 1 : -1), ctx.cursor.y + (i % 3 ? 0 : 1));
    await ctx.sleep(30);
  }
  await page.mouse.move(ctx.cursor.x, ctx.cursor.y);
  const rest = ms - (Date.now() - t0);
  if (rest > 0) await ctx.sleep(rest);
};

/** 光标滑到某个元素的相对位置（at=[x比例,y比例]） */
const glideTo = async (page, ctx, sel, { ms = 600, at = [0.5, 0.5] } = {}) => {
  const box = await page.locator(sel).first().boundingBox();
  if (!box) {
    ctx.log(`⚠ 选择器没命中：${sel}`);
    return false;
  }
  const cx = box.x + box.width * at[0];
  const cy = box.y + box.height * at[1];
  const from = { ...ctx.cursor };
  const steps = 20;
  for (let i = 1; i <= steps; i++) {
    const e = ease(i / steps);
    await page.mouse.move(from.x + (cx - from.x) * e, from.y + (cy - from.y) * e);
    await ctx.sleep(ms / steps);
  }
  ctx.cursor = { x: cx, y: cy };
  return true;
};

/** 滑过去 + 点一下 */
const tap = async (page, ctx, sel, opts) => {
  if (!(await glideTo(page, ctx, sel, opts))) return false;
  await hold(page, ctx, 220);
  await page.mouse.click(ctx.cursor.x, ctx.cursor.y);
  return true;
};

/** 按速度滚（px/s），逐帧 rAF——比 mouse.wheel 平滑，且帧帧有新内容 */
const scrollBy = (page, dy, speed = 340) =>
  page.evaluate(
    ({ dy, speed }) =>
      new Promise((res) => {
        const y0 = window.scrollY;
        const max = Math.max(0, document.body.scrollHeight - window.innerHeight);
        const y1 = Math.max(0, Math.min(max, y0 + dy));
        const dur = Math.max(140, (Math.abs(y1 - y0) / speed) * 1000);
        const t0 = performance.now();
        const tick = (t) => {
          const p = Math.min(1, (t - t0) / dur);
          const e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2; // 内联，不能引用外层 ease
          window.scrollTo(0, y0 + (y1 - y0) * e);
          if (p < 1) requestAnimationFrame(tick);
          else res();
        };
        requestAnimationFrame(tick);
      }),
    { dy, speed }
  );

/** 导航后把光标摆回画面中间（否则挂在左上角） */
const recenter = async (page, ctx, x, y) => {
  ctx.cursor = { x, y };
  await page.mouse.move(x, y);
};

// ---------------------------------------------------------------- 主流程
export default async (page, ctx) => {
  const deadline = Date.now() + (T + TAIL) * 1000;
  /** 把剩余时间补到 deadline —— 每段的收尾动作 */
  const fill = async () => {
    const rest = deadline - Date.now();
    if (rest > 150) await hold(page, ctx, rest);
  };
  /**
   * 停顿，但绝不超出本段预算。
   * 分支里的 hold 一律用它，而不是 hold()——否则动作写得比旁白长时，capture 会一路录到底，
   * 段长超过 D，build 只能把超出部分剪掉，看起来就像「话没说完画面就没了」。
   */
  const holdTo = async (ms) => {
    const rest = deadline - Date.now() - 80;
    await hold(page, ctx, Math.max(60, Math.min(ms, rest)));
  };

  ctx.cursor = { x: ctx.VW * 0.5, y: ctx.VH * 0.5 };
  ctx.mark("start");
  ctx.log(`段 ${SEG}｜旁白 ${T}s｜目标段长 ${(T + LEAD + TAIL).toFixed(2)}s`);

  // ============================================================ 按段实现
  // 停顿时长按 T（本段旁白）的比例写，不写死毫秒：换旁白长度不用改动作，
  // 否则「6 秒的分支配 4 秒的旁白」会一路录到动作跑完，段长超出 D 后被剪掉。
  const W = T * 1000;

  if (SEG === "01-intro") {
    // 首屏：先给观众看刊头与头条，光标落在可点区域但不遮字
    await holdTo(W * 0.1);
    await glideTo(page, ctx, ".feat-meta", { ms: 1300, at: [0.9, 0.5] });
    await holdTo(W * 0.18);
    await glideTo(page, ctx, ".mast-facts", { ms: 900, at: [0.72, 0.5] });
    await fill();
  }

  if (SEG === "02-list") {
    await holdTo(W * 0.06);
    await scrollBy(page, 620, 300);
    await holdTo(W * 0.26);
    await glideTo(page, ctx, "a.col-item:nth-child(2)", { ms: 700, at: [0.28, 0.5] });
    await holdTo(W * 0.18);
    await scrollBy(page, -1400, 900);
    await fill();
  }

  if (SEG === "03-detail") {
    await tap(page, ctx, ".feat-meta", { ms: 700, at: [0.9, 0.5] });
    await page.waitForLoadState("load");
    await recenter(page, ctx, ctx.VW * 0.5, ctx.VH * 0.44); // 规则 2：导航后归位
    await holdTo(W * 0.28);
    await glideTo(page, ctx, ".sibnav-next", { ms: 950, at: [0.5, 0.5] });
    await holdTo(W * 0.33);
    await glideTo(page, ctx, ".sharebar", { ms: 900, at: [0.5, 0.12] });
    await fill();
  }

  // ============================================================ 兜底
  // 新加段时这里有提示，避免忘写分支导致录出一段纯静止画面
  if (!["01-intro", "02-list", "03-detail"].includes(SEG)) {
    ctx.log(`⚠ 段 ${SEG} 没有实现动作分支，这段会是静止画面`);
    await holdTo(600);
    await fill();
  }

  ctx.mark("end");
};
