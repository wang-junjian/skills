import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import { fileURLToPath, URL } from 'node:url';
import fs from 'node:fs';
import path from 'node:path';

const PUBLIC_ASSET_DIRS = ['images', 'assets', 'fonts'];

/**
 * 原型是 history 路由 + 相对资源路径：嵌套路由（如 /module/task）下
 * `./images/...` 会请求 /module/images/...。
 * 这里把 /<任一路由段>/<images|assets|fonts>/... 回退到根目录 public 静态资源，
 * 行为与原型部署服务器一致（dev 与 preview 均生效）。
 */
function nestedRouteAssets() {
  const dirs = PUBLIC_ASSET_DIRS.join('|');
  const re = new RegExp(`^\\/[^/]+\\/(${dirs})(\\/.*)?(\\?.*)?$`);
  const rewrite = (req: any, _res: any, next: any) => {
    const m = typeof req.url === 'string' && req.url.match(re);
    if (m) {
      const rel = `/${m[1]}${m[2] || ''}`;
      const file = path.join(process.cwd(), 'public', rel);
      if (fs.existsSync(file) && fs.statSync(file).isFile()) req.url = rel + (m[3] || '');
    }
    next();
  };
  return {
    name: 'nested-route-assets',
    configureServer(server: any) {
      server.middlewares.use(rewrite);
    },
    configurePreviewServer(server: any) {
      server.middlewares.use(rewrite);
    },
  };
}

export default defineConfig({
  plugins: [vue(), nestedRouteAssets()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: { port: 5173, strictPort: true },
  preview: { port: 4175, strictPort: true },
});