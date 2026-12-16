import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(process.argv[2]);
const port = Number(process.argv[3] || 4180);
const types = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.webp': 'image/webp', '.gif': 'image/gif', '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf',
  '.json': 'application/json', '.mp4': 'video/mp4', '.ico': 'image/x-icon', '.map': 'application/json',
};

http.createServer((req, res) => {
  let p = decodeURIComponent(req.url.split('?')[0]);
  // 嵌套路由下相对资源路径回退（如 /module/assets/x.js -> /assets/x.js）
  const m = p.match(/^\/(?:[^/]+\/)+(assets|images|fonts)\/(.*)$/);
  if (m) p = '/' + m[1] + '/' + m[2];
  let f = path.join(root, p);
  if (!f.startsWith(root)) { res.writeHead(403); return res.end(); }
  try { if (fs.statSync(f).isDirectory()) f = path.join(f, 'index.html'); } catch {}
  const ext = path.extname(f).toLowerCase();
  if (!fs.existsSync(f)) {
    if (ext && ext !== '.html') { res.writeHead(404); res.end('not found'); return; }
    f = path.join(root, 'index.html'); // SPA 回退
  }
  res.writeHead(200, { 'Content-Type': types[path.extname(f).toLowerCase()] || 'application/octet-stream', 'Cache-Control': 'no-store' });
  fs.createReadStream(f).pipe(res);
}).listen(port, () => console.log(`static server: http://localhost:${port} -> ${root}`));