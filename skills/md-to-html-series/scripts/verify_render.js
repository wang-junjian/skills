#!/usr/bin/env node
/**
 * verify_render.js —— 用无头 Chrome 对 md-to-html-series 生成的 HTML 做真实渲染验收（零额外依赖，复用同一套 node_modules + Chrome）。
 *
 * 用法: node verify_render.js --dir <生成 HTML 的目录> [--shots <截图目录>] [--widths 1440,1024,768,390] [--mobile 390]
 *
 * 检查项（逐页、逐宽度）：
 *   1) 页面级与 .fig-box 内无横向溢出（图表自适应，不出现横向滚动条）；有图的页面必有放大层 #fig-lb 与角标 .zoom-hint；
 *   2) 宽表 .tw 允许自身横向滚动，不计入页面溢出；
 *   3) 有图页面：点击首个图框 → 弹层打开且图被放大、正文滚动锁定；+ / 1:1 / 适应窗口 百分比变化正确；
 *      拖拽改变位移；Esc 关闭后 SVG 回到原图框且 style 还原；无控制台/页面报错；
 *   4) 窄屏（--mobile，默认 390）无页面级与图框级横向溢出。
 * 退出码：0 全通过；1 存在问题（逐条打印）。
 */
const fs = require('fs');
const path = require('path');
const os = require('os');

const DEFAULT_NODE_MODULES = path.join(os.homedir(), '.workbuddy/binaries/node/workspace/node_modules');

function nodeModulesBase() {
  const nodePath = (process.env.NODE_PATH || '').split(path.delimiter).filter(Boolean);
  const cands = [
    process.env.MERMAID_NODE_MODULES,
    path.join(__dirname, 'node_modules'),
    path.join(process.cwd(), 'node_modules'),
    ...nodePath,
    DEFAULT_NODE_MODULES,
  ].filter(Boolean);
  for (const b of cands) {
    if (fs.existsSync(path.join(b, 'puppeteer-core', 'package.json'))) return b;
  }
  throw new Error('找不到含 puppeteer-core 的 node_modules（可用 MERMAID_NODE_MODULES 指定）');
}

function chromePath() {
  const list = [
    process.env.CHROME_PATH,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
  ].filter(Boolean);
  for (const p of list) if (fs.existsSync(p)) return p;
  throw new Error('找不到可用的 Chrome/Chromium 可执行文件（可用 CHROME_PATH 指定）');
}

function parseArgs(argv) {
  const a = { dir: process.cwd(), shots: '', widths: '1440,1024,768,390', mobile: '390' };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--dir') a.dir = argv[++i];
    else if (k === '--shots') a.shots = argv[++i];
    else if (k === '--widths') a.widths = argv[++i];
    else if (k === '--mobile') a.mobile = argv[++i];
  }
  return a;
}

(async () => {
  const args = parseArgs(process.argv.slice(2));
  const dir = path.resolve(args.dir);
  if (!fs.existsSync(dir)) { console.error('目录不存在: ' + dir); process.exit(2); }
  if (args.shots) fs.mkdirSync(args.shots, { recursive: true });
  const base = nodeModulesBase();
  const puppeteer = require(path.join(base, 'puppeteer-core'));
  const browser = await puppeteer.launch({
    executablePath: chromePath(), headless: 'new',
    args: ['--no-sandbox', '--disable-gpu', '--font-render-hinting=none'],
  });
  const pages = fs.readdirSync(dir).filter((f) => f.endsWith('.html') && f !== 'index.html').sort();
  const widths = String(args.widths).split(',').map((x) => parseInt(x, 10)).filter((x) => x > 0);
  const problems = [];
  const bad = (m) => { problems.push(m); console.log('  ✗ ' + m); };

  for (const f of pages) {
    const url = 'file://' + encodeURI(path.join(dir, f));
    const errs = [];
    // A) 多宽度布局检查
    for (const w of widths) {
      const p = await browser.newPage();
      p.on('pageerror', (e) => errs.push(String(e.message)));
      p.on('console', (m) => { if (m.type() === 'error') errs.push(m.text()); });
      await p.setViewport({ width: w, height: w <= 480 ? 844 : 900, isMobile: w <= 480 });
      await p.goto(url, { waitUntil: 'load' });
      const info = await p.evaluate(() => {
        const boxes = [...document.querySelectorAll('.fig-box')];
        return {
          n: boxes.length,
          lb: !!document.getElementById('fig-lb'),
          hasHint: boxes.every((b) => b.querySelector('.zoom-hint')),
          pageOv: document.documentElement.scrollWidth > window.innerWidth + 1,
          boxOv: boxes.filter((b) => b.scrollWidth > b.clientWidth + 1).length,
          svgOv: boxes.filter((b) => { const s = b.querySelector('svg'); return !s || s.getBoundingClientRect().width > b.clientWidth + 1; }).length,
        };
      });
      console.log(`${f.slice(0, 18)} @${w}: figs=${info.n} lb=${info.lb} pageOv=${info.pageOv} boxOv=${info.boxOv} svgOv=${info.svgOv}`);
      if (info.pageOv) bad(`${f} @${w}: 页面横向溢出`);
      if (info.boxOv) bad(`${f} @${w}: .fig-box 出现横向滚动（${info.boxOv} 处）`);
      if (info.svgOv) bad(`${f} @${w}: SVG 宽度超出图框（${info.svgOv} 处）`);
      if (!info.hasHint) bad(`${f} @${w}: 图框缺少“点击放大”角标`);
      if ((info.n > 0) !== info.lb) bad(`${f} @${w}: 有图页面与放大层存在性不一致 (figs=${info.n}, lb=${info.lb})`);
      const scripts = await p.evaluate(() => document.querySelectorAll('script').length);
      if (info.n > 0 && scripts !== 1) bad(`${f}: 有图页面应恰好内联 1 份放大脚本，实际 ${scripts}`);
      await p.close();
    }
    // B) 桌面宽度下弹层交互
    const p = await browser.newPage();
    p.on('pageerror', (e) => errs.push(String(e.message)));
    p.on('console', (m) => { if (m.type() === 'error') errs.push(m.text()); });
    await p.setViewport({ width: widths[0] || 1440, height: 900 });
    await p.goto(url, { waitUntil: 'load' });
    const hasFig = await p.evaluate(() => !!document.querySelector('.fig-box'));
    if (hasFig) {
      await p.evaluate(() => {
        const box = document.querySelector('.fig-box'); const s = box.querySelector('svg');
        window.__before = { w: s.getBoundingClientRect().width, box, style: s.getAttribute('style') };
        box.click();
      });
      await new Promise((r) => setTimeout(r, 150));
      const opened = await p.evaluate(() => {
        const lb = document.getElementById('fig-lb'); const s = lb.querySelector('.lb-canvas svg');
        return { hidden: lb.hidden, w: s ? Math.round(s.getBoundingClientRect().width) : 0,
          locked: document.body.classList.contains('lb-open'), gone: !window.__before.box.querySelector('svg'),
          pct: document.getElementById('fig-lb-pct').textContent };
      });
      const bw = await p.evaluate(() => Math.round(window.__before.w));
      if (opened.hidden || opened.w <= bw || !opened.locked || !opened.gone) bad(`${f}: 弹层打开异常 ${JSON.stringify({ ...opened, beforeW: bw })}`);
      if (args.shots) await p.screenshot({ path: path.join(args.shots, 'lb_' + f.replace(/[^\w\u4e00-\u9fff-]+/g, '_').slice(0, 24) + '.png') });
      const pcts = await p.evaluate(() => {
        const t = () => document.getElementById('fig-lb-pct').textContent;
        const a = t(); document.getElementById('fig-lb-in').click(); const b = t();
        document.getElementById('fig-lb-actual').click(); const c = t();
        document.getElementById('fig-lb-fit').click(); const d = t();
        return [a, b, c, d];
      });
      if (pcts[0] === pcts[1] || pcts[2] !== '100%' || pcts[3] === pcts[1]) bad(`${f}: 缩放按钮异常 ${pcts.join(' -> ')}`);
      const drag = await p.evaluate(() => new Promise((res) => {
        const st = document.getElementById('fig-lb-stage'), cv = document.getElementById('fig-lb-canvas');
        const t0 = cv.style.transform, r = st.getBoundingClientRect();
        const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
        st.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 1, pointerType: 'mouse', button: 0, clientX: cx, clientY: cy, bubbles: true }));
        st.dispatchEvent(new PointerEvent('pointermove', { pointerId: 1, pointerType: 'mouse', clientX: cx + 60, clientY: cy + 20, bubbles: true }));
        st.dispatchEvent(new PointerEvent('pointerup', { pointerId: 1, pointerType: 'mouse', clientX: cx + 60, clientY: cy + 20, bubbles: true }));
        setTimeout(() => res(cv.style.transform !== t0), 30);
      }));
      if (!drag) bad(`${f}: 弹层拖拽无效`);
      await p.keyboard.press('Escape');
      await new Promise((r) => setTimeout(r, 80));
      const closed = await p.evaluate(() => {
        const lb = document.getElementById('fig-lb'); const s = window.__before.box.querySelector('svg');
        return { hidden: lb.hidden, back: !!s, same: !!s && s.getAttribute('style') === window.__before.style,
          locked: document.body.classList.contains('lb-open') };
      });
      if (!closed.hidden || !closed.back || !closed.same || closed.locked) bad(`${f}: 弹层关闭/还原异常 ${JSON.stringify(closed)}`);
      console.log(`  ${f.slice(0, 18)} 弹层：打开 ${pcts[0]}，+ 放大 → ${pcts[1]}，1:1 → ${pcts[2]}，适应窗口 → ${pcts[3]}；拖拽/关闭还原 OK`);
    }
    if (errs.length) bad(`${f}: 控制台/页面报错 ${errs.join('; ')}`);
    await p.close();
  }
  await browser.close();
  console.log(problems.length ? `\nFAIL：${problems.length} 项问题` : `\nPASS：${pages.length} 篇 HTML 在宽度 ${widths.join('/')} 下通过渲染验收`);
  process.exit(problems.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
