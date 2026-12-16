// 用法: node region-diff.mjs <basePng> <actualPng> <outPrefix> [x,y,w,h ...]
import fs from 'node:fs';
import { PNG } from 'pngjs';
import pixelmatch from 'pixelmatch';
const [bp, ap, outPrefix, ...regs] = process.argv.slice(2);
const b = PNG.sync.read(fs.readFileSync(bp)), a = PNG.sync.read(fs.readFileSync(ap));
const regions = regs.length ? regs.map(r => r.split(',').map(Number)) : [[0,0,b.width,b.height]];
for (const [x0,y0,w,h] of regions) {
  const bw = Math.min(w, b.width-x0, a.width-x0), bh = Math.min(h, b.height-y0, a.height-y0);
  const sub = (img) => { const p = new PNG({width:bw,height:bh}); PNG.bitblt(img, p, x0, y0, bw, bh, 0, 0); return p; };
  const sb = sub(b), sa = sub(a);
  const diff = new PNG({width:bw,height:bh});
  const strict = pixelmatch(sb.data, sa.data, diff.data, bw, bh, {threshold:0, includeAA:true});
  const soft = pixelmatch(sb.data, sa.data, null, bw, bh, {threshold:0.1, includeAA:false});
  console.log(`region ${x0},${y0},${w},${h}: strict=${strict} soft=${soft} (${(strict/(bw*bh)*100).toFixed(3)}%)`);
  if (outPrefix && strict) fs.writeFileSync(`${outPrefix}_${x0}_${y0}.diff.png`, PNG.sync.write(diff));
}
