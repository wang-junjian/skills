#!/usr/bin/env node
/* verify_render.js —— ai-research-doc 产出文档的渲染验证（失败即退出码 1）
 *
 * 用法:
 *   NODE_PATH=~/.workbuddy/binaries/node/workspace/node_modules \
 *     node scripts/verify_render.js <doc.html> [outDir]
 *
 *   node 可用 PATH 里的；也可显式指定本机 workbuddy 自带的 node：
 *     NODE_BIN=$(ls -d ~/.workbuddy/binaries/node/versions/<版本>/bin/node | tail -1)
 *     NODE_PATH=~/.workbuddy/binaries/node/workspace/node_modules $NODE_BIN scripts/verify_render.js doc.html
 *
 * 检查 A—E 五组：
 *   [A]  逐图几何：遍历 svg 全部后代，用 getScreenCTM 反变换求内容包围盒 vs viewBox
 *                   —— 不要用 svg.getBBox()，Chrome 对 <svg> 根元素返回的是自身几何，不是内容并集
 *   [A2] 元素叠压：文字×文字 bbox 重叠；fill=none 的描边线采样点落进文字 bbox
 *   [B]  对比度：computedStyle 取 fg / 逐级上溯取 bg，算对比度，报 < 3.0
 *                   —— SVG 内取 fill，HTML 内取 color（Chrome 对非 SVG 元素也返回 fill 默认值 rgb(0,0,0)）
 *   [C]  窄视口横向溢出：1440/1024/768/420 四档查 documentElement.scrollWidth
 *   [D]  逐图截图到 outDir/fig-NN.png（必须在宽视口下截，否则 .fig-box 横向滚动会截成一条）
 *   [E]  pageerror / console.error / 外部请求（应全为空 = 零依赖确认）
 */
const fs = require('fs'), path = require('path');

function loadPuppeteer() {
  const cands = [
    process.env.PPTR_CORE,
    path.join(process.env.HOME || '', '.workbuddy/binaries/node/workspace/node_modules/puppeteer-core')
  ].filter(Boolean);
  for (const c of cands) { try { return require(c); } catch (e) {} }
  try { return require('puppeteer-core'); } catch (e) {}
  throw new Error('找不到 puppeteer-core，试过: ' + cands.join(', '));
}
function findChrome() {
  const cands = [
    process.env.CHROME_PATH,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome', '/usr/bin/chromium'
  ].filter(Boolean);
  for (const c of cands) if (fs.existsSync(c)) return c;
  throw new Error('找不到 Chrome，设置 CHROME_PATH 环境变量');
}

const MIN_RATIO = 3.0;   // 低于此值判为"灰字落白底/淡字不可读"

(async () => {
  const target = process.argv[2];
  if (!target) { console.error('用法: node verify_report.js <report.html> [outDir]'); process.exit(1); }
  const outDir = path.resolve(process.argv[3] || path.join(path.dirname(path.resolve(target)), '_verify_shots'));
  fs.mkdirSync(outDir, { recursive: true });

  const puppeteer = loadPuppeteer();
  const browser = await puppeteer.launch({ executablePath: findChrome(), headless: 'new', args: ['--no-sandbox', '--disable-gpu'] });
  const page = await browser.newPage();
  const errs = [], reqs = [];
  page.on('pageerror', e => errs.push('PAGEERROR: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errs.push('CONSOLE: ' + m.text()); });
  page.on('request', r => { if (/^https?:/.test(r.url())) reqs.push(r.url()); });
  page.on('requestfailed', r => reqs.push('FAILED: ' + r.url()));

  await page.setViewport({ width: 1440, height: 1000, deviceScaleFactor: 2 });
  await page.goto('file://' + path.resolve(target), { waitUntil: 'load' });
  await new Promise(r => setTimeout(r, 1200));

  /* ---------- [A] 逐图几何 ---------- */
  const geoms = await page.evaluate(() => {
    const out = [];
    [...document.querySelectorAll('svg')].forEach((svg, i) => {
      const [vx, vy, vw, vh] = svg.getAttribute('viewBox').split(/\s+/).map(Number);
      const svgCTM = svg.getScreenCTM();
      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      const offenders = [];
      const walk = el => {
        let bb = null;
        try { bb = el.getBBox(); } catch (e) { bb = null; }
        if (bb && (bb.width > 0 || bb.height > 0)) {
          try {
            const inv = svgCTM.inverse().multiply(el.getScreenCTM());
            const pts = [[bb.x, bb.y], [bb.x + bb.width, bb.y], [bb.x, bb.y + bb.height], [bb.x + bb.width, bb.y + bb.height]]
              .map(([x, y]) => { const p = svg.createSVGPoint(); p.x = x; p.y = y; return p.matrixTransform(inv); });
            const x0 = Math.min(...pts.map(p => p.x)), x1 = Math.max(...pts.map(p => p.x));
            const y0 = Math.min(...pts.map(p => p.y)), y1 = Math.max(...pts.map(p => p.y));
            minX = Math.min(minX, x0); maxX = Math.max(maxX, x1);
            minY = Math.min(minY, y0); maxY = Math.max(maxY, y1);
            const isText = /^(text|tspan)$/.test(el.tagName.toLowerCase());
            const over = [x0 < vx - 1 ? 'L' : '', x1 > vx + vw + 1 ? 'R' : '', y0 < vy - 1 ? 'T' : '', y1 > vy + vh + 1 ? 'B' : ''].join('');
            if (over) offenders.push({ tag: el.tagName.toLowerCase(), isText, over, t: (el.textContent || '').trim().slice(0, 40), x0: +x0.toFixed(1), x1: +x1.toFixed(1), y0: +y0.toFixed(1), y1: +y1.toFixed(1) });
          } catch (e) {}
        }
        [...el.children].forEach(walk);
      };
      [...svg.children].forEach(walk);
      out.push({
        idx: i + 1, vb: [vx, vy, vw, vh], aria: svg.getAttribute('aria-label') || '',
        box: [minX, minY, maxX, maxY].map(v => +v.toFixed(1)),
        textOver: offenders.filter(o => o.isText),
        shapeOver: offenders.filter(o => !o.isText).length
      });
    });
    return out;
  });

  console.log('=== [A] 逐图 viewBox vs 实际内容包围盒 ===');
  let geoBad = 0;
  geoms.forEach(s => {
    const [x0, y0, x1, y1] = s.box;
    const [vx, vy, vw, vh] = s.vb;
    const outside = x0 < vx - 2 || y0 < vy - 2 || x1 > vx + vw + 2 || y1 > vy + vh + 2;
    if (outside || s.textOver.length) geoBad++;
    console.log(`  图${s.idx} viewBox=[${s.vb.join(' ')}] 内容=[${s.box.join(', ')}] ${outside ? '⚠ 内容超出 viewBox' : 'ok'}`);
    s.textOver.forEach(o => console.log(`      ⚠ 文字越界(${o.over}) <${o.tag}> "${o.t}" x:${o.x0}→${o.x1} y:${o.y0}→${o.y1}`));
    if (s.shapeOver) console.log(`      (${s.shapeOver} 个非文字图元小幅出界，通常为描边/圆角，可忽略)`);
  });

  /* ---------- [A2] 元素叠压（bbox 越界检查的盲区）----------
     两类只靠目视才能发现的缺陷，这里自动抓：
       ① 文字压文字  ② 描边线/曲线穿过文字（文字压色块是设计内的，故只看 fill=none 的描边图元）
     全部在 client 坐标系里比较，这样自动兼容 transform / rotate / scale。 */
  const overlaps = await page.evaluate(() => {
    const out = [];
    const inter = (a, b) => {
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      return w > 0 && h > 0 ? w * h : 0;
    };
    const inside = (pt, r, tol) => pt.x > r.left + tol && pt.x < r.right - tol && pt.y > r.top + tol && pt.y < r.bottom - tol;
    [...document.querySelectorAll('svg')].forEach((svg, si) => {
      const texts = [...svg.querySelectorAll('text')].map(el => ({ r: el.getBoundingClientRect(), t: (el.textContent || '').trim().slice(0, 24) }))
        .filter(x => x.r.width > 0 && x.t);
      // ① 文字 vs 文字
      for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) {
        const a = inter(texts[i].r, texts[j].r);
        if (a > 3) out.push({ svg: si + 1, kind: 'text×text', a: `"${texts[i].t}"`, b: `"${texts[j].t}"`, area: +a.toFixed(0) });
      }
      // ② 描边图元 vs 文字
      svg.querySelectorAll('path,line,polyline,polygon,circle,ellipse').forEach(sh => {
        const fill = sh.getAttribute('fill');
        if (!(fill === 'none' || fill === null)) return;      // 只看纯描边（色块上放字是设计内的）
        if (!sh.getAttribute('stroke')) return;
        const ctm = sh.getScreenCTM();
        if (!ctm) return;
        let total = 0;
        try { total = sh.getTotalLength(); } catch (e) { return; }
        if (!total) return;
        const step = Math.max(1, total / 220);
        for (let len = 0; len <= total; len += step) {
          const p0 = sh.getPointAtLength(len);
          const p = new DOMPoint(p0.x, p0.y).matrixTransform(ctm);
          const hit = texts.find(x => inside(p, x.r, 1.5));
          if (hit) { out.push({ svg: si + 1, kind: '描边×text', a: `${sh.tagName} stroke=${sh.getAttribute('stroke')}`, b: `"${hit.t}"`, area: 0 }); break; }
        }
      });
    });
    return out;
  });

  console.log('\n=== [A2] 元素叠压（文字压文字 / 描边线穿过文字）===');
  if (!overlaps.length) console.log('  无');
  else overlaps.forEach(o => console.log(`  ⚠ 图${o.svg} ${o.kind}: ${o.a} ↔ ${o.b}${o.area ? ` 重叠 ${o.area}px²` : ''}`));

  /* ---------- [B] 对比度 ---------- */
  const lowContrast = await page.evaluate(minRatio => {
    const nums = c => { const m = c && c.match(/\d+(\.\d+)?/g); return m ? m.slice(0, 3).map(Number) : null; };
    const alphaOf = c => { const m = c && c.match(/rgba?\([^)]*,\s*([\d.]+)\)/); return m ? parseFloat(m[1]) : 1; };
    const bgOf = el => {
      let n = el;
      while (n && n.nodeType === 1) {
        const cs = getComputedStyle(n), b = cs.backgroundColor;
        if (b && b !== 'transparent' && alphaOf(b) > 0.5) return nums(b);
        n = n.parentElement;
      }
      return [255, 255, 255];
    };
    const L = p => 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2];
    const ratio = (a, b) => { const l1 = Math.max(L(a), L(b)), l2 = Math.min(L(a), L(b)); return (l1 + 5) / (l2 + 5); };
    const sel = 'svg text, p, li, td, th, h1, h2, h3, h4, caption, .lead, figcaption, .meta, .src, .tag, .pill, footer, .kicker, nav a, .sub, .stat .u, .num, .verdict h4';
    const out = [];
    document.querySelectorAll(sel).forEach(el => {
      const t = (el.textContent || '').trim();
      if (t.length < 2) return;
      const cs = getComputedStyle(el);
      // 注意：Chrome 对非 SVG 元素也会返回 fill 的默认值 rgb(0,0,0)，
      // 必须按"是否在 SVG 内"分流，否则所有 HTML 文字都会被当成黑色而漏报。
      const inSvg = el.tagName.toLowerCase() === 'svg' || !!el.ownerSVGElement;
      const raw = inSvg ? cs.fill : cs.color;
      const fg = nums(raw && raw !== 'none' ? raw : cs.color);
      if (!fg) return;
      const bg = bgOf(el);
      const r = ratio(fg, bg);
      if (r < minRatio) out.push({ tag: el.tagName.toLowerCase(), t: t.slice(0, 34), fg: fg.join(','), bg: bg.join(','), r: +r.toFixed(2) });
    });
    return out;
  }, MIN_RATIO);

  console.log(`\n=== [B] 低对比度文字（阈值 ${MIN_RATIO}）===`);
  if (!lowContrast.length) console.log('  无');
  else {
    // 按"前景色"聚合：改一个 CSS 变量能同时修掉一批
    const byColor = new Map();
    lowContrast.forEach(c => {
      const k = c.fg + '|' + c.bg;
      if (!byColor.has(k)) byColor.set(k, { fg: c.fg, bg: c.bg, r: c.r, n: 0, samples: [] });
      const g = byColor.get(k);
      g.n++;
      if (g.samples.length < 3) g.samples.push(`${c.tag}"${c.t}"`);
    });
    [...byColor.values()].sort((a, b) => a.r - b.r).forEach(g => {
      console.log(`  ⚠ fg=rgb(${g.fg}) on bg=rgb(${g.bg}) → 对比度 ${g.r}  (${g.n} 处)  例: ${g.samples.join(' / ')}`);
    });
    console.log('  ↳ 按前景色聚合，说明这些大多来自少数几个 CSS 变量：抬暗一级即可全修。');
  }
  console.log('  ↳ 两类典型成因与修法：');
  console.log('     ① 灰阶层：最浅的一级（如 --ink3:#7A8089）落在纸白底 #FBFAF7 上只有 ~1.96:1。');
  console.log('        修法：整体抬暗三级灰阶并保持级差（ink 9.9 / ink2 ~4.2 / ink3 ~3.0）。');
  console.log('        注意不要只改 SVG 内的 text——figcaption/.meta/.src/footer 用的是同一个变量。');
  console.log('     ② 语义色层：强调色直接当小字用会不够（琥珀 #B45309 对白底仅 2.5:1）。');
  console.log('        修法：给每个语义色配一个更深的文字版（如 --amber-t:#8F3F06），');
  console.log('        色彩底纹（--amberbg 等）保持不变——airiness 靠底纹获得，不靠把字冲淡。');

  /* ---------- [C] 窄视口横向溢出 ---------- */
  console.log('\n=== [C] 窄视口横向溢出 ===');
  let narrowBad = 0;
  for (const w of [1440, 1024, 768, 420]) {
    await page.setViewport({ width: w, height: 900, deviceScaleFactor: 1 });
    await new Promise(r => setTimeout(r, 350));
    const res = await page.evaluate(() => {
      const over = document.documentElement.scrollWidth - window.innerWidth;
      const cause = [];
      if (over > 2) {
        // 只看"自身 overflowX 为 visible 且 scrollWidth 超出 clientWidth"的元素链——
        // 祖先带 overflow:auto/scroll/hidden 的会被裁掉，不构成页面级溢出，必须过滤
        document.querySelectorAll('body *').forEach(el => {
          const cs = getComputedStyle(el);
          if (cs.overflowX !== 'visible') return;
          if (el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0) {
            cause.push(`<${el.tagName.toLowerCase()} class="${(el.className || '').toString().slice(0, 24)}"> client=${el.clientWidth} scroll=${el.scrollWidth}`);
          }
        });
      }
      return { over, cause: cause.slice(0, 5) };
    });
    if (res.over > 2) { narrowBad++; console.log(`  ${w}px: ⚠ 横向溢出 ${res.over}px`); res.cause.forEach(c => console.log('      ' + c)); }
    else console.log(`  ${w}px: ok（无横向溢出）`);
  }
  console.log('  ↳ 定位思路：上面列出的元素是"内容比自身宽"的第一现场；真正元凶常在其子孙（如 white-space:nowrap 的 <code>）。');
  console.log('    若上面为空但页面仍溢出，逐个 display:none 每张 figure/table 再测 scrollWidth 做二分定位。');

  /* ---------- [D] 逐图截图（宽视口，避免 .fig-box 横向滚动把宽图截成一条）---------- */
  await page.setViewport({ width: 1440, height: 1000, deviceScaleFactor: 2 });
  await new Promise(r => setTimeout(r, 400));
  const figs = await page.$$('figure');
  console.log(`\n=== [D] 逐图截图 (${figs.length} 张) → ${outDir} ===`);
  for (let i = 0; i < figs.length; i++) {
    const f = path.join(outDir, `fig-${String(i + 1).padStart(2, '0')}.png`);
    try { await figs[i].screenshot({ path: f }); console.log('  ok ' + path.basename(f)); }
    catch (e) { console.log(`  ✗ fig ${i + 1}: ${e.message}`); }
  }
  await page.evaluate(() => window.scrollTo(0, 0));
  await new Promise(r => setTimeout(r, 300));
  await page.screenshot({ path: path.join(outDir, 'top.png') });
  console.log('  ok top.png（页首）');
  console.log('  ↳ 接下来必须用 Read 工具逐张读图目视核对：白字落浅底、标签重叠、数据点高度与标注值是否自洽。');

  /* ---------- [E] 运行期 ---------- */
  console.log('\n=== [E] 运行期异常与零依赖 ===');
  console.log('  pageerror/console.error: ' + (errs.length ? errs.join(' | ') : '无'));
  console.log('  外部请求: ' + (reqs.length ? reqs.join(' | ') : '无（零依赖确认）'));

  const bad = geoBad + overlaps.length + lowContrast.length + narrowBad + errs.length + reqs.length;
  console.log(`\n结论: 几何问题图数=${geoBad} | 叠压=${overlaps.length} | 低对比度项=${lowContrast.length} | 横向溢出档位=${narrowBad} | 运行期问题=${errs.length + reqs.length}`);
  console.log(bad ? 'NEEDS FIX' : 'OK');
  await browser.close();
  process.exit(bad ? 1 : 0);
})().catch(e => { console.error('FAIL:', e.message); process.exit(1); });
