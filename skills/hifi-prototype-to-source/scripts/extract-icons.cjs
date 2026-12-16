#!/usr/bin/env node
// 从（未格式化的）原型 bundle 中提取内联 SVG 图标字典，输出为 icons.ts
// 用法:
//   node extract-icons.cjs --in <path/to/bundle.js> --out <path/to/src/assets/icons.ts>
//     [--map-regex <正则>]   # 默认匹配 "…/icons/(相对路径).svg":标识符
// 说明:
//   1) 必须使用原始压缩 bundle（不要用 prettier 格式化后的文件），否则模板字符串里的
//      \r \n \t 等转义序列会被破坏，渲染出字面 "\r" 文本节点。
//   2) 输出 key 有两套：icons 目录下的相对路径（如 "task/icon_add"）与文件名短键（如 "icon_add"）。
//   3) 支持多个 <svg> 拼接在同一个模板字符串里的情况（逐个提取并拼接）。
const fs = require('fs');

const argv = process.argv.slice(2);
function opt(name, def) {
  const i = argv.indexOf('--' + name);
  return i >= 0 && argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : def;
}

const input = opt('in');
const output = opt('out');
if (!input || !output) {
  console.error('用法: node extract-icons.cjs --in <bundle.js> --out <icons.ts> [--map-regex <regex>]');
  process.exit(1);
}
const mapRegexSrc = opt('map-regex', '\\.\\.?/[^"\\n]*?icons/([^"]+)\\.svg":([A-Za-z_$][\\w$]*)');
const mapRe = new RegExp(mapRegexSrc, 'g');

const s = fs.readFileSync(input, 'utf8');

function unescapeTemplate(raw) {
  return raw.replace(/\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|r|n|t|b|f|v|0|\n|\\|'|"|`)/g, (m, c) => {
    switch (c[0]) {
      case 'u':
      case 'x':
        return String.fromCharCode(parseInt(c.slice(1), 16));
      case 'r': return '\r';
      case 'n': return '\n';
      case 't': return '\t';
      case 'b': return '\b';
      case 'f': return '\f';
      case 'v': return '\v';
      case '0': return '\0';
      case '\n': return '';
      case '\\': return '\\';
      default: return c;
    }
  });
}

// 1) 收集形如 IDENT=`<svg ...>` 的模板字面量（允许一个字符串里含多个 <svg>…</svg>）
const defs = new Map();
const startRe = /([A-Za-z_$][\w$]*)\s*=\s*`(<svg[\s\S]*?)`/g;
let m;
while ((m = startRe.exec(s))) {
  defs.set(m[1], unescapeTemplate(m[2]));
}
// 兼容原始脚本里的正则（IDENT=`<svg 无空格的压缩写法）
const startRe2 = /([A-Za-z_$][\w$]*)=`<svg/g;
while ((m = startRe2.exec(s))) {
  const contentStart = m.index + m[0].length - 4;
  const end = s.indexOf('`', contentStart);
  if (end < 0) continue;
  if (!defs.has(m[1])) defs.set(m[1], unescapeTemplate(s.slice(contentStart, end)));
  startRe2.lastIndex = end;
}

// 2) 收集 图标路径 → 标识符 的映射
const map = new Map();
let mm;
while ((mm = mapRe.exec(s))) {
  map.set(mm[1], mm[2]);
}

// 3) 输出
const out = {};
const missing = [];
for (const [k, v] of map) {
  const svg = defs.get(v);
  if (!svg) {
    missing.push(k);
    continue;
  }
  out[k] = svg;
  const base = k.split('/').pop();
  if (!(base in out)) out[base] = svg;
}

const lines = [
  '// 由原型打包文件反编译提取的内联 SVG 图标字典（key 为 icons/ 下相对路径，另含文件名短键）',
  '/* eslint-disable */',
  'export const SVG_ICONS: Record<string, string> = {',
];
for (const [k, v] of Object.entries(out)) {
  lines.push('  ' + JSON.stringify(k) + ': ' + JSON.stringify(v) + ',');
}
lines.push('};', '');

fs.mkdirSync(require('path').dirname(output), { recursive: true });
fs.writeFileSync(output, lines.join('\n'));
console.log(`defs=${defs.size} map=${map.size} icons=${Object.keys(out).length} missing=${missing.length}`);
if (missing.length) console.log('missing(前 20):', missing.slice(0, 20));
console.log('written ->', output);