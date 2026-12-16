// 用法: node compare.mjs --base ../baseline/task --actual ../actual/task --out ../reports/task [--only id]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { PNG } from 'pngjs';
import pixelmatch from 'pixelmatch';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, cur, i, arr) => {
    if (cur.startsWith('--')) acc.push([cur.slice(2), arr[i + 1] && !arr[i + 1].startsWith('--') ? arr[i + 1] : 'true']);
    return acc;
  }, []),
);
const cwd = process.cwd();
const baseDir = path.resolve(cwd, args.base);
const actDir = path.resolve(cwd, args.actual);
const outDir = path.resolve(cwd, args.out || '../reports/latest');
const only = args.only ? args.only.split(',') : null;
const STRICT = args.strict === 'true';
fs.mkdirSync(outDir, { recursive: true });

const ids = fs.readdirSync(baseDir).filter((f) => f.endsWith('.png') && !f.endsWith('.diff.png')).map((f) => f.replace(/\.png$/, ''))
  .filter((id) => !only || only.includes(id));

const report = [];
let failed = 0;
for (const id of ids) {
  const bp = path.join(baseDir, `${id}.png`);
  const ap = path.join(actDir, `${id}.png`);
  const item = { id, ok: false };
  if (!fs.existsSync(ap)) { item.error = 'actual 截图缺失'; report.push(item); failed++; console.log(`✗ ${id}: 缺少 actual 截图`); continue; }
  const b = PNG.sync.read(fs.readFileSync(bp));
  const a = PNG.sync.read(fs.readFileSync(ap));
  if (b.width !== a.width || b.height !== a.height) {
    item.error = `尺寸不一致 ${b.width}x${b.height} vs ${a.width}x${a.height}`;
    report.push(item); failed++; console.log(`✗ ${id}: ${item.error}`); continue;
  }
  const diff = new PNG({ width: b.width, height: b.height });
  const strict = pixelmatch(b.data, a.data, diff.data, b.width, b.height, { threshold: 0, includeAA: true });
  const soft = pixelmatch(b.data, a.data, null, b.width, b.height, { threshold: 0.1, includeAA: false });
  if (strict > 0) fs.writeFileSync(path.join(outDir, `${id}.diff.png`), PNG.sync.write(diff));
  item.pixels = b.width * b.height;
  item.strictDiff = strict;
  item.softDiff = soft;
  item.strictRatio = +(strict / (b.width * b.height) * 100).toFixed(4);

  // 文案对比
  const bt = path.join(baseDir, `${id}.txt`);
  const at = path.join(actDir, `${id}.txt`);
  if (fs.existsSync(bt)) {
    const bl = fs.existsSync(at) ? fs.readFileSync(at, 'utf-8').split('\n') : [];
    const al = fs.readFileSync(bt, 'utf-8').split('\n');
    const same = bl.length === al.length && bl.every((l, i) => l === al[i]);
    item.textSame = same;
    if (!same) {
      const missing = al.filter((l) => !bl.includes(l)).slice(0, 12);
      const extra = bl.filter((l) => !al.includes(l)).slice(0, 12);
      item.textMissing = missing; item.textExtra = extra;
      item.textCount = { baseline: al.length, actual: bl.length };
    }
  }

  const passPixels = STRICT ? strict === 0 : soft === 0 || item.strictRatio <= 0.05;
  item.ok = passPixels && (item.textSame !== false);
  if (!item.ok) failed++;
  console.log(`${item.ok ? '✓' : '✗'} ${id}: strictDiff=${strict} (${item.strictRatio}%) softDiff=${soft} text=${item.textSame === false ? '不一致' : '一致'}`);
  report.push(item);
}

fs.writeFileSync(path.join(outDir, 'report.json'), JSON.stringify(report, null, 2));
const lines = [`# 保真度比对报告`, ``, `- 状态数: ${ids.length}，通过: ${ids.length - failed}，未通过: ${failed}`, ``, `| 状态 | 严格差异像素 | 差异占比 | 宽松差异像素 | 文案 | 结论 |`, `|---|---:|---:|---:|---|---|`];
for (const r of report) {
  lines.push(`| ${r.id} | ${r.strictDiff ?? '-'} | ${r.strictRatio ?? '-'}% | ${r.softDiff ?? '-'} | ${r.textSame === false ? '不一致' : r.textSame ? '一致' : '-'} | ${r.ok ? '通过' : '未通过' + (r.error ? '（' + r.error + '）' : '')} |`);
}
fs.writeFileSync(path.join(outDir, 'report.md'), lines.join('\n'));
console.log(`\n通过 ${ids.length - failed}/${ids.length}，报告: ${path.join(outDir, 'report.md')}`);
if (failed) process.exitCode = 1;