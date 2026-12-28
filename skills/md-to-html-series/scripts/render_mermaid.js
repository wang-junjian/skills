#!/usr/bin/env node
/**
 * 把一批 Mermaid 源码在无头 Chrome 里渲染为静态 SVG（纯 SVG 文本标签，不用 foreignObject）。
 *
 * 用法: node render_mermaid.js <jobs.json> <out_dir>
 *   jobs.json: [{"key": "<缓存键>", "code": "flowchart LR ..."}]
 * 输出: <out_dir>/<key>.svg，并打印 {"ok": n, "failed": [...]}
 *
 * 依赖（本地离线环境，不联网）：
 *   - node + 含 mermaid / puppeteer-core 的 node_modules：按顺序查找 MERMAID_NODE_MODULES 环境变量、
 *     本脚本同级 node_modules、当前目录 node_modules、NODE_PATH、以及常见本机全局目录
 *   - 系统 Chrome/Chromium（可用 CHROME_PATH 覆盖）
 */
const fs = require('fs');
const path = require('path');
const os = require('os');

const DEFAULT_NODE_MODULES = path.join(os.homedir(), '.workbuddy/binaries/node/workspace/node_modules');

function nodeModulesBase() {
  const nodePath = (process.env.NODE_PATH || '').split(path.delimiter).filter(Boolean);
  const candidates = [
    process.env.MERMAID_NODE_MODULES,
    path.join(__dirname, 'node_modules'),
    path.join(process.cwd(), 'node_modules'),
    ...nodePath,
    DEFAULT_NODE_MODULES,
  ].filter(Boolean);
  for (const base of candidates) {
    if (fs.existsSync(path.join(base, 'mermaid', 'package.json'))) return base;
  }
  throw new Error('找不到含 mermaid 的 node_modules（可用 MERMAID_NODE_MODULES 指定）');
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

const MERMAID_CONFIG = {
  startOnLoad: false,
  theme: 'base',
  securityLevel: 'loose',
  htmlLabels: false,
  fontFamily: '-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans SC",sans-serif',
  themeVariables: {
    fontSize: '14px',
    background: '#ffffff',
    primaryColor: '#ffffff',
    primaryTextColor: '#16201E',
    primaryBorderColor: '#B9B0A0',
    lineColor: '#7C8A84',
    secondaryColor: '#FBF0DF',
    secondaryTextColor: '#16201E',
    secondaryBorderColor: '#EAD2AD',
    tertiaryColor: '#F7F2E6',
    tertiaryTextColor: '#16201E',
    tertiaryBorderColor: '#E1DBCF',
    mainBkg: '#ffffff',
    nodeBorder: '#B9B0A0',
    clusterBkg: '#FBF9F4',
    clusterBorder: '#D8D0C2',
    titleColor: '#16201E',
    edgeLabelBackground: '#F5F2EA',
    textColor: '#16201E',
    actorBkg: '#ffffff',
    actorBorder: '#B9B0A0',
    actorTextColor: '#16201E',
    actorLineColor: '#8A9691',
    signalColor: '#3D4A46',
    signalTextColor: '#16201E',
    labelBoxBkgColor: '#FBF0DF',
    labelBoxBorderColor: '#EAD2AD',
    labelTextColor: '#16201E',
    loopTextColor: '#16201E',
    noteBkgColor: '#FBF0DF',
    noteBorderColor: '#EAD2AD',
    noteTextColor: '#16201E',
    activationBkgColor: '#E7F2EF',
    activationBorderColor: '#B5D3CD',
    sequenceNumberColor: '#ffffff',
    attributeBackgroundColorOdd: '#ffffff',
    attributeBackgroundColorEven: '#FAF8F3',
  },
  flowchart: { htmlLabels: false, curve: 'basis', useMaxWidth: true, padding: 14, nodeSpacing: 38, rankSpacing: 44 },
  sequence: { useMaxWidth: true, mirrorActors: false, wrap: false, width: 150, messageMargin: 30 },
  er: { useMaxWidth: true, entityPadding: 14, minEntityWidth: 100, minEntityHeight: 56, fontSize: 13 },
};

async function main() {
  const [jobsFile, outDir] = process.argv.slice(2);
  if (!jobsFile || !outDir) {
    console.error('usage: node render_mermaid.js jobs.json out_dir');
    process.exit(2);
  }
  const jobs = JSON.parse(fs.readFileSync(jobsFile, 'utf8'));
  fs.mkdirSync(outDir, { recursive: true });

  const base = nodeModulesBase();
  const puppeteer = require(path.join(base, 'puppeteer-core'));
  const mermaidJs = path.join(base, 'mermaid', 'dist', 'mermaid.min.js');

  const browser = await puppeteer.launch({
    executablePath: chromePath(),
    headless: 'new',
    args: ['--no-sandbox', '--disable-gpu', '--font-render-hinting=none', '--force-color-profile=srgb'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1600, height: 1200, deviceScaleFactor: 2 });
  await page.setContent('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"></head><body></body></html>');
  await page.addScriptTag({ path: mermaidJs });

  const failed = [];
  let ok = 0;
  for (const job of jobs) {
    try {
      const res = await page.evaluate(async (code, key, cfg) => {
        const m = window.mermaid;
        m.initialize(cfg);
        const { svg } = await m.render('mmd-' + key, code);
        return svg;
      }, job.code, job.key, MERMAID_CONFIG);
      if (!res || !res.trim().startsWith('<svg')) throw new Error('render 返回非 SVG');
      fs.writeFileSync(path.join(outDir, job.key + '.svg'), res.trim(), 'utf8');
      ok++;
    } catch (e) {
      failed.push({ key: job.key, error: String((e && e.message) || e).slice(0, 300) });
    }
  }
  await browser.close();
  process.stdout.write(JSON.stringify({ ok, failed }) + '\n');
  if (failed.length) process.exit(1);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});