// 通用界面状态采集脚本（Playwright）
// 用法:
//   node capture.mjs --base http://localhost:4174 --states states.json --out baseline
//     [--only id1,id2] [--width 1920] [--height 1080]
//     [--session "org-admin:session=1"] [--time 2026-12-16T10:00:00+08:00]
//     [--loading-selector "#app-loading"] [--channel chrome]
// 依赖: playwright-core（本技能根目录 npm install 后即可解析；需要本机已安装 Chrome，或用 --channel chromium 走 Playwright 自带内核）
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';

const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, cur, i, arr) => {
    if (cur.startsWith('--')) acc.push([cur.slice(2), arr[i + 1] && !arr[i + 1].startsWith('--') ? arr[i + 1] : 'true']);
    return acc;
  }, []),
);

const base = args.base || 'http://localhost:4174';
const statesFile = path.resolve(process.cwd(), args.states || 'states.json');
const outDir = path.resolve(process.cwd(), args.out || 'baseline');
const only = args.only ? String(args.only).split(',') : null;
const viewport = { width: Number(args.width || 1920), height: Number(args.height || 1080) };
const channel = args.channel || 'chrome';
const loadingSelector = args['loading-selector'] || '#app-loading';
const sessionRaw = args.session && args.session !== 'true' ? String(args.session) : '';
const fixedIso = args.time && args.time !== 'true' ? String(args.time) : '2026-12-16T10:00:00+08:00';
const FIXED_TIME = new Date(fixedIso).getTime();
const freezeTime = args['no-freeze-time'] !== 'true';

const states = JSON.parse(fs.readFileSync(statesFile, 'utf-8')).filter((s) => !only || only.includes(s.id));
fs.mkdirSync(outDir, { recursive: true });

const NO_ANIM_CSS = `*, *::before, *::after { animation: none !important; transition: none !important; caret-color: transparent !important; scroll-behavior: auto !important; }`;

const browser = await chromium.launch({ channel, headless: true });
const results = [];

for (const st of states) {
  const ctx = await browser.newContext({
    viewport,
    deviceScaleFactor: 1,
    locale: 'zh-CN',
    timezoneId: 'Asia/Shanghai',
    reducedMotion: 'reduce',
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e).slice(0, 200)));

  await page.addInitScript(
    ({ fixed, session, freeze }) => {
      // 可选登录态标记：形如 "key=value"，多个用 ";;" 分隔
      if (session) {
        for (const pair of session.split(';;')) {
          const idx = pair.indexOf('=');
          if (idx > 0) {
            try { localStorage.setItem(pair.slice(0, idx), pair.slice(idx + 1)); } catch {}
          }
        }
      }
      // 冻结时间与随机数，保证渲染确定性
      if (freeze) {
        const _Date = Date;
        class FixedDate extends _Date {
          constructor(...a) { super(...(a.length ? a : [fixed])); }
          static now() { return fixed; }
        }
        window.Date = FixedDate;
      }
    },
    { fixed: FIXED_TIME, session: sessionRaw, freeze: freezeTime },
  );

  try {
    await page.goto(base + st.path, { waitUntil: 'load', timeout: 30000 });
    if (loadingSelector) {
      await page.waitForFunction((sel) => !document.querySelector(sel), loadingSelector, { timeout: 20000 }).catch(() => {});
    }
    await page.waitForTimeout(1200);

    for (const act of st.actions || []) {
      if (act.click) await page.click(act.click, { timeout: 5000 });
      else if (act.clickText) await page.getByText(act.clickText, { exact: act.exact ?? false }).first().click({ timeout: 5000 });
      else if (act.clickRole) await page.getByRole(act.clickRole, act.name ? { name: act.name } : undefined).first().click({ timeout: 5000 });
      else if (act.hover) await page.hover(act.hover, { timeout: 5000 });
      else if (act.fill) await page.fill(act.fill.selector, act.fill.value, { timeout: 5000 });
      else if (act.press) await page.keyboard.press(act.press);
      else if (act.eval) await page.evaluate(act.eval);
      else if (act.wait) await page.waitForTimeout(act.wait);
      await page.waitForTimeout(act.settle ?? 500);
    }

    // 统一后处理：移除第三方注入的异常条、禁用动画、归零滚动、等字体就绪
    await page.evaluate((css) => {
      document.querySelectorAll('[id^="__sec_error_"]').forEach((e) => e.remove());
      if (!document.getElementById('__fidelity_no_anim')) {
        const s = document.createElement('style');
        s.id = '__fidelity_no_anim';
        s.textContent = css;
        document.head.appendChild(s);
      }
      document.querySelectorAll('*').forEach((el) => {
        if (el.scrollTop) el.scrollTop = 0;
        if (el.scrollLeft) el.scrollLeft = 0;
      });
    }, NO_ANIM_CSS);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(st.settle ?? 1200);

    await page.screenshot({ path: path.join(outDir, `${st.id}.png`) });

    // 文案快照：可见文本按行归一化
    const text = await page.evaluate(() => {
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      const lines = [];
      while (w.nextNode()) {
        const t = w.currentNode.textContent.replace(/\s+/g, ' ').trim();
        if (!t) continue;
        const p = w.currentNode.parentElement;
        if (!p) continue;
        const cs = getComputedStyle(p);
        if (cs.visibility === 'hidden' || cs.display === 'none' || (p.offsetParent === null && cs.position !== 'fixed')) continue;
        lines.push(t);
      }
      return lines.join('\n');
    });
    fs.writeFileSync(path.join(outDir, `${st.id}.txt`), text);

    // DOM 快照：可见元素的 标签/class/位置/文本
    const dom = await page.evaluate(() => {
      const out = [];
      const walk = (el) => {
        if (!(el instanceof Element)) return;
        const tag = el.tagName.toLowerCase();
        if (tag === 'script' || tag === 'style' || tag === 'link') return;
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        const r = el.getBoundingClientRect();
        const cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).filter(Boolean).join(' ') : '';
        const ownText = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.replace(/\s+/g, ' ').trim()).filter(Boolean).join(' ');
        let item = `${tag}${el.id ? '#' + el.id : ''}${cls ? '.' + cls.replace(/ /g, '.') : ''} @${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)}`;
        if (ownText) item += ` "${ownText.slice(0, 80)}"`;
        if (tag === 'input' || tag === 'textarea') item += ` value="${String(el.value).slice(0, 60)}"`;
        if (tag === 'img') item += ` src="${String(el.getAttribute('src') || '').split('/').pop()}"`;
        out.push(item);
        for (const c of el.children) walk(c);
      };
      walk(document.body);
      return out.join('\n');
    });
    fs.writeFileSync(path.join(outDir, `${st.id}.dom.txt`), dom);

    const appHtml = await page.evaluate(() => document.getElementById('app')?.outerHTML || document.body.innerHTML);
    fs.writeFileSync(path.join(outDir, `${st.id}.html`), appHtml);

    results.push({ id: st.id, ok: true, errors, url: page.url() });
    console.log(`✓ ${st.id}  (${errors.length} errors)`);
  } catch (e) {
    results.push({ id: st.id, ok: false, error: String(e).slice(0, 300) });
    console.log(`✗ ${st.id}: ${String(e).slice(0, 200)}`);
    try { await page.screenshot({ path: path.join(outDir, `${st.id}.FAILED.png`) }); } catch {}
  }
  await ctx.close();
}
await browser.close();
fs.writeFileSync(path.join(outDir, '_capture.json'), JSON.stringify(results, null, 2));
const failed = results.filter((r) => !r.ok);
console.log(`\n完成: ${results.length - failed.length}/${results.length} 成功`);
if (failed.length) process.exitCode = 1;