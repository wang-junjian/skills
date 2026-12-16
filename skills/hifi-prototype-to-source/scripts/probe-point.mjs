// 差异点元素探测：在原型与实现两边打开同一路由，对若干屏幕坐标输出命中元素及其祖先链的几何/关键样式
// 用法:
//   node probe-point.mjs --a http://localhost:4174 --b http://localhost:5173 --path /module/task \
//     --points "1648,27;1586,850" [--session "org-admin:session=1"] [--width 1920] [--height 1080]
import { chromium } from 'playwright-core';

const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, cur, i, arr) => {
    if (cur.startsWith('--')) acc.push([cur.slice(2), arr[i + 1] && !arr[i + 1].startsWith('--') ? arr[i + 1] : 'true']);
    return acc;
  }, []),
);
const A = args.a || 'http://localhost:4174';
const B = args.b || 'http://localhost:5173';
const routePath = args.path || '/';
const points = String(args.points || '0,0').split(';').map((p) => p.split(',').map(Number));
const sessionRaw = args.session && args.session !== 'true' ? String(args.session) : '';
const viewport = { width: Number(args.width || 1920), height: Number(args.height || 1080) };
const channel = args.channel || 'chrome';
const fixedIso = args.time && args.time !== 'true' ? String(args.time) : '2026-12-16T10:00:00+08:00';
const FIXED_TIME = new Date(fixedIso).getTime();

const browser = await chromium.launch({ channel, headless: true });

async function probe(base) {
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1, locale: 'zh-CN', timezoneId: 'Asia/Shanghai' });
  const page = await ctx.newPage();
  await page.addInitScript(
    ({ fixed, session }) => {
      if (session) {
        for (const pair of session.split(';;')) {
          const idx = pair.indexOf('=');
          if (idx > 0) { try { localStorage.setItem(pair.slice(0, idx), pair.slice(idx + 1)); } catch {} }
        }
      }
      const _Date = Date;
      class FixedDate extends _Date {
        constructor(...a) { super(...(a.length ? a : [fixed])); }
        static now() { return fixed; }
      }
      window.Date = FixedDate;
    },
    { fixed: FIXED_TIME, session: sessionRaw },
  );
  await page.goto(base + routePath, { waitUntil: 'load' });
  await page.waitForTimeout(1500);
  await page.evaluate(() => { document.querySelectorAll('[id^="__sec_error_"]').forEach((e) => e.remove()); });
  await page.waitForTimeout(200);
  const r = await page.evaluate((pts) => {
    const out = [];
    for (const [x, y] of pts) {
      let el = document.elementFromPoint(x, y);
      const chain = [];
      for (let i = 0; i < 5 && el; i++, el = el.parentElement) {
        const cs = getComputedStyle(el);
        const rc = el.getBoundingClientRect();
        const cls = (el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className || '').toString().slice(0, 80);
        chain.push(
          `${el.tagName}.${cls} [${rc.left.toFixed(2)},${rc.top.toFixed(2)} ${rc.width.toFixed(2)}x${rc.height.toFixed(2)}] ` +
            `font=${cs.fontSize}/${cs.lineHeight}/${cs.fontWeight} color=${cs.color} bg=${cs.backgroundColor} bgImg=${cs.backgroundImage.slice(0, 60)} ` +
            `pad=${cs.padding} margin=${cs.margin} border=${cs.border} radius=${cs.borderRadius} transform=${cs.transform} opacity=${cs.opacity}`,
        );
      }
      out.push(`@${x},${y}\n  ` + chain.join('\n  '));
    }
    return out.join('\n');
  }, points);
  await ctx.close();
  return r;
}

for (const [label, base] of [['A 原型', A], ['B 实现', B]]) {
  console.log(`=== ${label} (${base}) ===`);
  console.log(await probe(base));
}
await browser.close();