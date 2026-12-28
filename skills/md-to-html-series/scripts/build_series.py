#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_series.py —— 通用 Markdown 系列文档 → 零外链单文件 HTML 生成器（md-to-html-series 技能）。

用法:
    python3 scripts/build_series.py --dir <Markdown 目录> [--config series.json] [--out-dir <输出目录>]
    python3 scripts/build_series.py --dir <Markdown 目录> --index     # 多篇系列额外生成系列导航页 index.html
    python3 scripts/build_series.py --dir <Markdown 目录> --check     # 只校验现有 HTML 是否与 Markdown 同步
    （--dir 缺省为当前目录；--config 缺省自动取 <dir>/series.json；--out-dir 缺省与 Markdown 同目录；
      index.html 默认不生成：只有传 --index 且文档数 ≥ 2 时才生成，单篇文档即使传 --index 也跳过）

能力:
  - 每篇 Markdown 生成同目录同名单文件 HTML（零外链、零 CDN）；多篇系列可加 --index 生成系列导航页 index.html。
  - Mermaid 代码块在构建期经无头 Chrome 渲染为静态 SVG 内联；原文引导的本地 .svg 图片也内联（id 名称空间化防冲突）。
  - 图表自适应容器宽度（无横向滚动条），点击弹出浅色放大层（缩放/拖拽/1:1/适应窗口/双指捏合）。
  - 自动侧栏目录（h2+h3）、表格横向滚动容器、文首引用块→文档元信息卡、其余引用块→提示框。
  - 本地 .md 链接改写为 .html；.svg 链接改写到承载它的页面；全部锚点/死链/图号做机器自检。
  - --check：与已生成 HTML 比对（忽略生成时间行），不同步则非零退出。
  - Mermaid SVG 结果按（RENDER_VERSION + 源码）哈希缓存，只在缺失时启动浏览器。

依赖:
  - Python 3.9+ 与 markdown-it-py（pip install markdown-it-py）。
  - Node（渲染 Mermaid 时才需要）：mermaid + puppeteer-core 的 node_modules 与系统 Chrome/Chromium；
    路径用环境变量 MERMAID_NODE_MODULES / CHROME_PATH / NODE_BIN 覆盖（详见 render_mermaid.js）。
  - 浏览器验收（可选）：同目录 verify_render.js，用同一套 node_modules + Chrome。
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import html as _html
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.common.utils import escapeHtml
from markdown_it.token import Token

HERE = Path(__file__).resolve().parent
RENDER_JS = HERE / "render_mermaid.js"

# 运行期由 main() 按命令行参数设置（模块级默认值便于单测/导入）
DOC_DIR: Path = Path.cwd()
OUT_DIR: Path = DOC_DIR
CACHE_DIR: Path = Path(os.environ.get("MD_TO_HTML_CACHE") or (Path.home() / ".cache" / "md-to-html-series")) / "mermaid"
DEFAULT_GENERATOR = "md-to-html-series"

# Mermaid 主题 / 渲染配置版本：修改 render_mermaid.js 的配色或布局后 +1，使缓存自动失效
RENDER_VERSION = "mmd-v4"

MD_LINK_RE = re.compile(r"^\.?/?([^/#]+)\.md(?:#(.+))?$")
EXTERNAL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")

# ───────────────────────────── CSS（浅色纸感系列风格） ─────────────────────────────

CSS = r"""
:root{
  --paper:#F5F2EA; --card:#FFFFFF;
  --ink:#16201E; --ink2:#3D4A46; --ink3:#6A756F;
  --line:#E1DBCF; --line2:#EFEAE0; --line-strong:#CFC7B8;
  --amber:#C07A1E; --amber-t:#8A4F0D; --amberbg:#FBF0DF; --amberline:#EAD2AD;
  --teal:#0F766E; --teal-t:#0B5B55; --tealbg:#E7F2EF; --tealline:#C6DFD9;
  --blue:#2F5F8F; --blue-t:#234A70; --bluebg:#EAF1F8; --blueline:#CFDDED;
  --red:#A93A2E; --red-t:#872A20; --redbg:#FBEAE6; --redline:#EBCBC4;
  --green:#2F6B3A; --green-t:#23532C; --greenbg:#EAF3EB; --greenline:#CDE1D0;
  --purple-t:#5A3E85; --purplebg:#F1ECF7; --purpleline:#DCCEEF;
  --maxw:1400px; --side:264px; --radius:12px; --gap:24px;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0; background:var(--paper); color:var(--ink);
  font:16px/1.78 -apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans SC",sans-serif;
  overflow-wrap:break-word; -webkit-font-smoothing:antialiased;
}
.wrap{max-width:var(--maxw); margin:0 auto; padding:0 28px}
a{color:var(--blue-t); text-decoration:none; border-bottom:1px solid #BCD0E4}
a:hover{border-bottom-color:var(--blue-t)}
strong{font-weight:680}
code{
  font:13.5px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  background:#F0ECE2; padding:1px 5px; border-radius:4px; overflow-wrap:anywhere;
}
pre{
  background:#FFFDF9; border:1px solid var(--line); border-radius:var(--radius);
  padding:14px 16px; overflow-x:auto; margin:0 0 20px;
}
pre code{background:none; padding:0; font-size:13px; line-height:1.65; color:#1E2B27; overflow-wrap:normal; white-space:pre}
hr{border:0; border-top:1px solid var(--line); margin:28px 0}

/* ── 页首（浅色） ── */
header.hero{
  padding:52px 0 30px; border-bottom:1px solid var(--line);
  background:linear-gradient(180deg,#FAF8F2 0%,var(--paper) 100%);
}
.kicker{
  font-size:12px; letter-spacing:.15em; text-transform:uppercase; font-weight:700;
  color:var(--amber-t); margin:0 0 14px;
}
header.hero h1{
  font-size:clamp(28px,3.1vw,40px); line-height:1.26; letter-spacing:-.022em;
  margin:0 0 14px; max-width:24em;
}
.lead{font-size:17px; line-height:1.75; color:var(--ink2); max-width:48em; margin:0 0 18px}
.meta{display:flex; flex-wrap:wrap; align-items:center; gap:6px 20px; font-size:13px; color:var(--ink3)}
.meta span{display:inline-flex; align-items:center; gap:8px}
.meta span::before{content:""; width:4px; height:4px; border-radius:50%; background:var(--amber)}
.meta a.back{border:0; color:var(--blue-t); font-weight:600}
.meta a.back::before{content:""; width:0; height:0}

/* ── 两栏布局：左侧粘性目录 + 右侧正文 ── */
.layout{
  max-width:var(--maxw); margin:0 auto; padding:0 28px;
  display:grid; grid-template-columns:var(--side) minmax(0,1fr); gap:44px; align-items:start;
}
aside.side{position:sticky; top:18px; max-height:calc(100vh - 36px); overflow-y:auto; padding:22px 0 28px}
.toc-box{border:0; padding:0; margin:0; background:none}
.toc-box>summary{
  cursor:pointer; list-style:none; font-size:12px; letter-spacing:.12em; font-weight:700;
  color:var(--amber-t); text-transform:uppercase; padding:0 0 10px; display:block;
}
.toc-box>summary::-webkit-details-marker{display:none}
.toc{border-left:2px solid var(--line); padding:0}
.toc a{
  display:block; border:0; color:var(--ink2); font-size:13px; line-height:1.5;
  padding:5px 10px 5px 12px; margin-left:-2px; border-left:2px solid transparent;
}
.toc a.t2{color:var(--ink); font-weight:650; margin-top:4px}
.toc a.t2:first-child{margin-top:0}
.toc a.t3{font-size:12.5px; color:var(--ink3); padding-left:24px; padding-top:3px; padding-bottom:3px}
.toc a:hover{color:var(--ink); border-left-color:var(--amber); background:#fff}

/* ── 正文 ── */
article{min-width:0; padding:10px 0 64px}
article h2{
  font-size:26px; line-height:1.35; letter-spacing:-.015em; margin:44px 0 14px;
  padding-bottom:10px; border-bottom:1px solid var(--line);
}
article h3{font-size:19px; line-height:1.4; margin:30px 0 10px}
article h4{font-size:16.5px; line-height:1.4; margin:22px 0 8px}
article h2:first-child,article h3:first-child{margin-top:0}
article p{margin:0 0 1em}
article ul,article ol{margin:0 0 1em; padding-left:1.5em}
article li{margin:.3em 0}
article li>p{margin:0 0 .45em}
article li>p:last-child{margin-bottom:0}
article h2,article h3,article h4,article figure{scroll-margin-top:20px}
article a{overflow-wrap:anywhere}
article blockquote{margin:0 0 22px}

/* 提示框（Markdown 引用块） */
blockquote.callout{
  border-left:4px solid var(--teal); background:var(--tealbg);
  border-radius:0 var(--radius) var(--radius) 0; padding:16px 20px; color:var(--ink);
}
blockquote.callout>:last-child{margin-bottom:0}
blockquote.callout code{background:#F4FBF9}
/* 文首元信息（紧跟标题的第一个引用块） */
blockquote.doc-meta{
  border:1px solid var(--line); border-left:4px solid var(--amber); background:#fff;
  border-radius:0 var(--radius) var(--radius) 0; padding:16px 20px;
  font-size:14.5px; color:var(--ink2);
}
blockquote.doc-meta>:last-child{margin-bottom:0}
blockquote.doc-meta strong{color:var(--ink)}

/* 表格 */
.tw{overflow-x:auto; margin:0 0 22px; border:1px solid var(--line); border-radius:var(--radius); background:#fff}
.tw table{width:100%; border-collapse:collapse; font-size:14px; background:#fff; margin:0}
.tw th,.tw td{padding:10px 13px; text-align:left; border-bottom:1px solid var(--line); vertical-align:top}
.tw thead th{
  background:#F1EDE4; font-size:12.5px; letter-spacing:.03em; color:var(--ink2);
  border-bottom:1.5px solid var(--ink3); white-space:nowrap; font-weight:700;
}
.tw tbody tr:last-child td{border-bottom:0}
.tw tbody tr:nth-child(even){background:#FAF8F3}
.tw td:first-child{font-weight:620; color:var(--ink)}
.tw td ul{margin:0; padding-left:1.15em}
.tw td li{margin:.12em 0}
.tw td p{margin:0 0 .4em}
.tw td p:last-child{margin-bottom:0}
@media(max-width:760px){ .tw table{min-width:640px} }

/* 图表（Mermaid 静态 SVG / 原文内嵌 SVG） */
figure.diagram{margin:0 0 28px; min-width:0}
.fig-box{
  position:relative; background:#fff; border:1px solid var(--line); border-radius:var(--radius);
  padding:16px; overflow:hidden; cursor:zoom-in;
  transition:border-color .15s ease, box-shadow .15s ease;
}
.fig-box:hover{border-color:var(--amber); box-shadow:0 4px 16px rgba(22,32,30,.06)}
.fig-box:focus-visible{outline:2px solid var(--amber); outline-offset:2px}
.fig-box svg{display:block; width:100%; max-width:100%; height:auto; margin:0 auto}
.zoom-hint{
  position:absolute; top:-1px; right:16px; z-index:1;
  display:inline-flex; align-items:center; gap:3px;
  padding:1px 9px 2px; border-radius:0 0 8px 8px; border:1px solid var(--line); border-top:0;
  background:#FAF8F3; color:var(--ink3);
  font-size:11px; line-height:1.55; letter-spacing:.03em;
  opacity:.85; transition:opacity .15s ease, color .15s ease, border-color .15s ease, background .15s ease;
  pointer-events:none;
}
.fig-box:hover .zoom-hint{opacity:1; color:var(--amber-t); border-color:var(--amber); background:var(--amberbg)}

/* 图表放大层（浅色弹层，无外部依赖） */
body.lb-open{overflow:hidden}
.lb{position:fixed; inset:0; z-index:1000; display:flex; flex-direction:column; background:rgba(22,32,30,.66)}
.lb[hidden]{display:none}
.lb-bar{
  display:flex; align-items:center; gap:8px 14px; flex-wrap:wrap;
  padding:10px 16px; background:var(--paper); border-bottom:1px solid var(--line);
  color:var(--ink2); font-size:13px;
}
.lb-cap{flex:1 1 220px; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap}
.lb-cap b{color:var(--ink)}
.lb-hint{flex:0 0 auto; color:var(--ink3); font-size:12px}
.lb-tools{display:flex; align-items:center; gap:6px; margin-left:auto}
.lb-tools button{
  appearance:none; border:1px solid var(--line-strong); background:#fff; color:var(--ink2);
  border-radius:7px; padding:5px 10px; font:inherit; font-size:12.5px; line-height:1.25; min-width:32px;
  cursor:pointer;
}
.lb-tools button:hover{border-color:var(--amber); color:var(--amber-t)}
.lb-tools button:focus-visible{outline:2px solid var(--amber); outline-offset:1px}
.lb-pct{min-width:48px; text-align:center; font-variant-numeric:tabular-nums; color:var(--ink3); font-size:12.5px}
.lb-stage{position:relative; flex:1 1 auto; overflow:hidden; cursor:grab; touch-action:none; user-select:none; -webkit-user-select:none}
.lb-stage.dragging{cursor:grabbing}
.lb-canvas{position:absolute; left:0; top:0; will-change:transform}
.lb-canvas svg{
  display:block; width:auto; height:auto; max-width:none; margin:0;
  background:#fff; border-radius:8px; box-shadow:0 18px 60px rgba(0,0,0,.35);
}
@media(max-width:720px){ .lb-hint{display:none} }
figcaption{font-size:12.5px; color:var(--ink3); margin-top:8px; line-height:1.6}
figcaption b{color:var(--ink2); font-weight:650}
details.src{margin-top:4px; font-size:12.5px; color:var(--ink3)}
details.src summary{cursor:pointer; width:max-content}
details.src summary:hover{color:var(--ink2)}
details.src pre{margin:8px 0 0; background:#fff; font-size:12px}

/* 文末操作 */
.doc-foot{
  display:flex; flex-wrap:wrap; gap:8px 24px; justify-content:space-between;
  margin-top:48px; padding-top:18px; border-top:1px solid var(--line); font-size:13.5px;
}
.doc-foot a{border:0}

/* ── 页脚 ── */
footer.site{
  border-top:1px solid var(--line); padding:24px 0 48px; color:var(--ink3); font-size:12.5px;
}
footer.site .wrap{display:flex; flex-wrap:wrap; justify-content:space-between; gap:8px 24px}
footer.site code{font-size:12px}

/* ── 系列导航页（index） ── */
.index main{padding:8px 0 32px}
.index .wrap{max-width:1100px}
.stats{display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin-top:26px}
.stat{background:#fff; border:1px solid var(--line); border-radius:var(--radius); padding:14px 16px; min-width:0}
.stat .v{font-size:27px; font-weight:760; line-height:1.2; color:var(--ink); letter-spacing:-.02em; font-variant-numeric:tabular-nums}
.stat .v small{font-size:13px; font-weight:600; color:var(--amber-t); margin-left:3px}
.stat .u{font-size:12.5px; line-height:1.55; color:var(--ink3); margin-top:4px}
.grp{padding:34px 0 0}
.grp-title{
  display:flex; align-items:baseline; gap:12px; font-size:20px; margin:0 0 14px;
  letter-spacing:-.01em; color:var(--ink);
}
.grp-title::after{content:""; flex:1; height:1px; background:var(--line)}
.cards{display:grid; grid-template-columns:minmax(0,1fr); gap:12px}
.doc-card{
  display:block; background:var(--card); border:1px solid var(--line); border-radius:var(--radius);
  padding:18px 22px 16px; color:inherit; border-bottom:1px solid var(--line);
  transition:border-color .15s ease, box-shadow .15s ease; min-width:0;
}
.doc-card:hover{border-color:var(--amber); box-shadow:0 6px 20px rgba(22,32,30,.06); text-decoration:none}
.dc-top{display:flex; align-items:baseline; gap:12px; margin-bottom:6px}
.dc-num{
  flex:0 0 auto; font:700 12px/1 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  letter-spacing:.08em; color:var(--amber-t);
}
.doc-card h3{font-size:17px; line-height:1.45; margin:0; letter-spacing:-.005em; color:var(--ink)}
.doc-card p{font-size:14px; color:var(--ink2); margin:0 0 10px; line-height:1.7}
.dc-meta{display:flex; flex-wrap:wrap; gap:4px 16px; font-size:12.5px; color:var(--ink3)}
.dc-meta span{display:inline-flex; align-items:center; gap:6px}
.dc-meta span::before{content:""; width:3px; height:3px; border-radius:50%; background:var(--line-strong)}
.dc-go{margin-left:auto; color:var(--blue-t); font-weight:600}
.index-note{
  margin:34px 0 0; padding:16px 20px; border:1px dashed var(--line); border-radius:var(--radius);
  font-size:13.5px; color:var(--ink3); line-height:1.75;
}
.index-note code{font-size:12.5px}

/* ── 响应式 ── */
@media(max-width:1080px){
  .layout{display:block; padding:0 22px}
  aside.side{
    position:static; max-height:none; overflow:visible; padding:16px 0 4px;
  }
  .toc-box{border:1px solid var(--line); border-radius:var(--radius); background:#fff; padding:12px 16px}
  .toc-box>summary{display:block; padding:0}
  .toc-box[open]>summary{padding-bottom:8px}
  .toc{margin-top:2px}
  article h2{margin-top:36px}
  .stats{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:640px){
  .wrap,.layout{padding:0 16px}
  header.hero{padding:38px 0 24px}
  .lead{font-size:15.5px}
  article h2{font-size:22px}
  article h3{font-size:17.5px}
  .tw th,.tw td{padding:8px 10px}
  .fig-box{padding:10px}
  .stats{grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px}
  .stat .v{font-size:22px}
  .doc-card{padding:14px 16px}
}

/* ── 打印 ── */
@page{size:A4; margin:12mm}
@media print{
  html,body{background:#fff}
  header.hero{padding:14px 0 12px}
  header.hero h1{font-size:24px}
  .lead{font-size:12.5px; margin-bottom:8px}
  .meta{font-size:10.5px}
  .layout{display:block; padding:0}
  aside.side,.doc-foot{display:none}
  .wrap{padding:0}
  article{padding:0}
  article h2{font-size:19px; margin-top:16px; break-after:avoid}
  article h3{font-size:14.5px; break-after:avoid}
  body{font-size:11.5px; line-height:1.6}
  a{color:inherit; border:0}
  .fig-box{overflow:visible; padding:6px; break-inside:avoid; cursor:auto; box-shadow:none}
  .fig-box svg{width:100%!important; max-width:100%!important; height:auto!important}
  .zoom-hint,.lb{display:none!important}
  .tw{overflow:visible; break-inside:auto}
  .tw table{font-size:10.5px}
  .tw th,.tw td{padding:5px 7px}
  .tw thead th{white-space:normal}
  thead{display:table-header-group}
  tr,figure,.callout,.doc-meta{break-inside:avoid}
  details.src{display:none}
  pre{font-size:10px}
}
"""

LIGHTBOX_HTML = """<div class="lb" id="fig-lb" hidden role="dialog" aria-modal="true" aria-label="图表放大查看">
  <div class="lb-bar">
    <span class="lb-cap" id="fig-lb-cap"></span>
    <span class="lb-hint">滚轮缩放 · 拖拽平移 · 双击切换 1:1 / Esc 关闭</span>
    <span class="lb-tools">
      <button type="button" id="fig-lb-out" title="缩小（-）" aria-label="缩小">−</button>
      <span class="lb-pct" id="fig-lb-pct">100%</span>
      <button type="button" id="fig-lb-in" title="放大（+）" aria-label="放大">+</button>
      <button type="button" id="fig-lb-fit" title="适应窗口（0）">适应窗口</button>
      <button type="button" id="fig-lb-actual" title="原始大小（1）">1:1</button>
      <button type="button" id="fig-lb-close" title="关闭（Esc）" aria-label="关闭">✕</button>
    </span>
  </div>
  <div class="lb-stage" id="fig-lb-stage"><div class="lb-canvas" id="fig-lb-canvas"></div></div>
</div>
<script id="fig-lightbox-js">
(function(){
  var lb=document.getElementById('fig-lb');
  if(!lb) return;
  var stage=document.getElementById('fig-lb-stage'),canvas=document.getElementById('fig-lb-canvas'),
      capEl=document.getElementById('fig-lb-cap'),pctEl=document.getElementById('fig-lb-pct'),
      MIN=0.15,MAX=10;
  var svg=null,home=null,homeStyle='',vbW=0,vbH=0,scale=1,fitScale=1,tx=0,ty=0,lastFocus=null,isOpen=false;

  function place(){
    if(!svg) return;
    svg.style.width=(vbW*scale)+'px';
    svg.style.height=(vbH*scale)+'px';
    svg.style.maxWidth='none';
    canvas.style.transform='translate('+tx+'px,'+ty+'px)';
    pctEl.textContent=Math.round(scale*100)+'%';
  }
  function center(){
    tx=(stage.clientWidth-vbW*scale)/2;
    ty=(stage.clientHeight-vbH*scale)/2;
  }
  function fitScaleFor(){
    var sw=stage.clientWidth-32, sh=stage.clientHeight-32;
    return Math.max(MIN,Math.min(sw/vbW,sh/vbH,2));
  }
  function zoomTo(target,ax,ay){
    target=Math.max(MIN,Math.min(MAX,target));
    var k=target/scale;
    tx=ax-(ax-tx)*k; ty=ay-(ay-ty)*k;
    scale=target; place();
  }
  function fit(){ scale=fitScale=fitScaleFor(); center(); place(); }

  function open(box){
    var g=box.querySelector('svg');
    if(!g||isOpen) return;
    svg=g; home=box; lastFocus=box;
    var vb=svg.viewBox&&svg.viewBox.baseVal;
    vbW=(vb&&vb.width)?vb.width:1200;
    vbH=(vb&&vb.height)?vb.height:800;
    homeStyle=svg.getAttribute('style')||'';
    canvas.appendChild(svg);
    var fig=box.closest('figure'), fc=fig&&fig.querySelector('figcaption');
    capEl.textContent=fc?fc.textContent.replace(/[；，]?点击图表可放大查看[，；]?(?:展开下方可查看源码)?/,'').trim():'';
    lb.hidden=false; document.body.classList.add('lb-open'); isOpen=true;
    // 初始比例：小图按窗口放大（最多 2 倍）；横向受限的图按宽度铺满；纵向受限的大图在“适应窗口”基础上再放大 30%（最多 100%）
    fitScale=fitScaleFor();
    if(fitScale>=1){ scale=fitScale; }
    else{
      // 窄屏（手机）下“适应窗口”会把大图压到看不清，初始至少放大到 50%，可拖拽查看并点“适应窗口”回全览
      var narrow=stage.clientWidth<700?0.5:0;
      scale=Math.max(fitScale, Math.min(1, fitScale*1.3, (stage.clientWidth-32)/vbW), narrow);
    }
    center(); place();
    var btn=document.getElementById('fig-lb-close'); if(btn) btn.focus();
  }
  function close(){
    if(!isOpen) return;
    svg.setAttribute('style',homeStyle);
    home.appendChild(svg);
    lb.hidden=true; document.body.classList.remove('lb-open');
    svg=null; home=null; isOpen=false;
    if(lastFocus&&lastFocus.focus) lastFocus.focus();
  }

  Array.prototype.forEach.call(document.querySelectorAll('.fig-box'),function(box){
    box.addEventListener('click',function(){ open(box); });
    box.addEventListener('keydown',function(e){
      if(e.target!==box) return;
      if(e.key==='Enter'||e.key===' '){ e.preventDefault(); open(box); }
    });
  });
  document.getElementById('fig-lb-close').addEventListener('click',close);
  document.getElementById('fig-lb-fit').addEventListener('click',fit);
  document.getElementById('fig-lb-actual').addEventListener('click',function(){
    zoomTo(1,stage.clientWidth/2,stage.clientHeight/2);
  });
  document.getElementById('fig-lb-in').addEventListener('click',function(){
    zoomTo(scale*1.25,stage.clientWidth/2,stage.clientHeight/2);
  });
  document.getElementById('fig-lb-out').addEventListener('click',function(){
    zoomTo(scale/1.25,stage.clientWidth/2,stage.clientHeight/2);
  });

  // 滚轮缩放（以光标为锚点）
  stage.addEventListener('wheel',function(e){
    if(!isOpen) return;
    e.preventDefault();
    var r=stage.getBoundingClientRect();
    var f=Math.exp(-e.deltaY*(e.ctrlKey?0.01:0.0015));
    zoomTo(scale*f,e.clientX-r.left,e.clientY-r.top);
  },{passive:false});

  // 拖拽平移 + 双指捏合
  var pts={},count=0,drag=null,pinch=null,moved=false;
  function pdist(a,b){ var dx=a.x-b.x,dy=a.y-b.y; return Math.sqrt(dx*dx+dy*dy); }
  stage.addEventListener('pointerdown',function(e){
    if(!isOpen) return;
    if(e.pointerType==='mouse'&&e.button!==0) return;
    try{ stage.setPointerCapture(e.pointerId); }catch(_){}
    pts[e.pointerId]={x:e.clientX,y:e.clientY}; count++;
    moved=false;
    if(count===1){ drag={x:e.clientX,y:e.clientY,tx:tx,ty:ty}; }
    else{ drag=null; var ks=Object.keys(pts);
      if(ks.length>=2){ var a=pts[ks[0]],b=pts[ks[1]];
        pinch={d:pdist(a,b)||1,cx:(a.x+b.x)/2,cy:(a.y+b.y)/2}; stage.classList.add('dragging'); } }
  });
  stage.addEventListener('pointermove',function(e){
    if(!pts[e.pointerId]) return;
    pts[e.pointerId]={x:e.clientX,y:e.clientY};
    if(pinch&&count>=2){
      var ks=Object.keys(pts); if(ks.length<2) return;
      var a=pts[ks[0]],b=pts[ks[1]], d=pdist(a,b)||1, cx=(a.x+b.x)/2, cy=(a.y+b.y)/2;
      var r=stage.getBoundingClientRect();
      tx+=cx-pinch.cx; ty+=cy-pinch.cy;
      zoomTo(scale*(d/pinch.d),cx-r.left,cy-r.top);
      pinch={d:d,cx:cx,cy:cy}; moved=true;
    }else if(drag){
      var dx=e.clientX-drag.x, dy=e.clientY-drag.y;
      if(Math.abs(dx)+Math.abs(dy)>3) moved=true;
      tx=drag.tx+dx; ty=drag.ty+dy; place();
    }
  });
  function endPt(e){
    if(!pts[e.pointerId]) return;
    delete pts[e.pointerId]; count=Math.max(0,count-1);
    if(count<2) pinch=null;
    if(count===1){ var k=Object.keys(pts)[0]; drag={x:pts[k].x,y:pts[k].y,tx:tx,ty:ty}; }
    else if(count===0){ drag=null; stage.classList.remove('dragging'); }
  }
  stage.addEventListener('pointerup',endPt);
  stage.addEventListener('pointercancel',endPt);
  stage.addEventListener('click',function(e){ if(isOpen&&!moved&&e.target===stage) close(); });
  stage.addEventListener('dblclick',function(e){
    if(!isOpen) return;
    var r=stage.getBoundingClientRect();
    if(Math.abs(scale-1)<0.03&&fitScale!==1) fit();
    else zoomTo(1,e.clientX-r.left,e.clientY-r.top);
  });
  document.addEventListener('keydown',function(e){
    if(!isOpen) return;
    if(e.key==='Escape'){ e.preventDefault(); close(); }
    else if(e.key==='+'||e.key==='='){ zoomTo(scale*1.25,stage.clientWidth/2,stage.clientHeight/2); }
    else if(e.key==='-'||e.key==='_'){ zoomTo(scale/1.25,stage.clientWidth/2,stage.clientHeight/2); }
    else if(e.key==='0'){ fit(); }
    else if(e.key==='1'){ zoomTo(1,stage.clientWidth/2,stage.clientHeight/2); }
  });
  window.addEventListener('resize',function(){ if(isOpen) fit(); });
})();
</script>"""

DOC_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<meta name="description" content="__LEAD__">
<meta name="generator" content="md-to-html-series">
<style>__CSS__</style>
</head>
<body id="top">
<header class="hero">
  <div class="wrap">
    <p class="kicker">__KICKER__</p>
    <h1>__TITLE__</h1>
    <p class="lead">__LEAD__</p>
    <div class="meta">
      <span>__GROUP__</span>
      <span>约 __MINUTES__ 分钟读完</span>
      <span>__FIGS__ 张图</span>
      <span>源文件更新 __MTIME__</span>__BACK_LINK__
    </div>
  </div>
</header>

<div class="layout">
  <aside class="side">
    <details class="toc-box" open>
      <summary>本页目录</summary>
      <nav class="toc" aria-label="本页目录">
__TOC__
      </nav>
    </details>
  </aside>

  <article class="doc">
__BODY__
    <div class="doc-foot">
__FOOT_BACK__      <a href="#top">↑ 返回顶部</a>
    </div>
  </article>
</div>

<footer class="site">
  <div class="wrap">
    <span>来源：__MDFILE__ · sha256 <code>__SHA__</code></span>
    <span>生成于 __GENDATE__ · 由 __GENERATOR__ 从 Markdown 生成（请改源文件后重跑，勿手改 HTML）</span>
  </div>
</footer>
__LIGHTBOX__
</body>
</html>
"""

INDEX_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<meta name="description" content="__LEAD__">
<meta name="generator" content="md-to-html-series">
<style>__CSS__</style>
</head>
<body id="top" class="index">
<header class="hero">
  <div class="wrap">
    <p class="kicker">__INDEX_KICKER__</p>
    <h1>__TITLE__</h1>
    <p class="lead">__LEAD__</p>
    <div class="stats">
      <div class="stat"><div class="v">__NDOCS__<small>篇</small></div><div class="u">单文件 HTML，浏览器直接打开，可离线分发</div></div>
      <div class="stat"><div class="v">__NMERMAID__<small>张</small></div><div class="u">Mermaid 图在构建期渲染为静态 SVG；另有 __NSVG__ 张原文内嵌 SVG</div></div>
      <div class="stat"><div class="v">__NLINES__<small>行</small></div><div class="u">Markdown 原文合计约 __KB__ KB</div></div>
      <div class="stat"><div class="v">0<small>依赖</small></div><div class="u">无 CDN、无外链图片，单文件内联极简放大脚本，图表全部为矢量 SVG</div></div>
    </div>
  </div>
</header>

<main>
  <div class="wrap">
__GROUPS__
    <p class="index-note">
      本页与各篇 HTML 均为派生产物：由 <code>__GENERATOR__</code> 从同目录 Markdown 生成（浅色纸感单文件模板，零外部依赖）。
      修改 Markdown 后重跑生成命令即可刷新全部页面；每篇页脚记录了源文件内容哈希，便于判断是否过期。
    </p>
  </div>
</main>

<footer class="site">
  <div class="wrap">
    <span>__SERIES_TITLE__ · 共 __NDOCS__ 篇</span>
    <span>生成于 __GENDATE__ · 由 __GENERATOR__ 生成</span>
  </div>
</footer>
</body>
</html>
"""


# ───────────────────────────── 基础工具 ─────────────────────────────


def mmd_key(code: str) -> str:
    return hashlib.sha1((RENDER_VERSION + "\n" + code.strip()).encode("utf-8")).hexdigest()[:16]


def plain_inline_text(tok: Token) -> str:
    """抽取 inline token 的纯文本（用于标题锚点与目录）。"""
    if not tok.children:
        return (tok.content or "").strip()
    parts: list[str] = []
    for c in tok.children:
        if c.type in ("text", "code_inline"):
            parts.append(c.content)
        elif c.type == "image":
            parts.append(c.content or "")
        elif c.type in ("softbreak", "hardbreak"):
            parts.append(" ")
    return "".join(parts).strip()


def github_slug(text: str) -> str:
    """近似 GitHub 标题锚点算法：小写、保留字母数字（含 CJK）与 - _、空格转 -、其余标点丢弃。"""
    out: list[str] = []
    for ch in text.strip().lower():
        if ch.isalnum() or ch in "-_":
            out.append(ch)
        elif ch == " ":
            out.append("-")
    return "".join(out)


def namespace_svg_ids(svg: str, root_prefix: str) -> str:
    """给 SVG 内未带前缀的 id 统一加前缀，避免多张图内联到同一页面时冲突。"""
    ids = set(re.findall(r'\bid="([^"]+)"', svg))
    mapping = {x: f"{root_prefix}-{x}" for x in ids if not x.startswith(root_prefix)}
    if not mapping:
        return svg
    svg = re.sub(
        r'(\bid=")([^"]+)(")',
        lambda m: m.group(1) + mapping.get(m.group(2), m.group(2)) + m.group(3),
        svg,
    )
    svg = re.sub(
        r"(url\(#)([^)]+)(\))",
        lambda m: m.group(1) + mapping.get(m.group(2), m.group(2)) + m.group(3),
        svg,
    )
    svg = re.sub(
        r'(href="#)([^"]+)(")',
        lambda m: m.group(1) + mapping.get(m.group(2), m.group(2)) + m.group(3),
        svg,
    )
    # aria-labelledby 等多个 id 的组合引用
    def fix_list(m: re.Match) -> str:
        vals = [mapping.get(v, v) for v in m.group(2).split()]
        return m.group(1) + " ".join(vals) + m.group(3)

    svg = re.sub(r'((?:aria-labelledby|aria-describedby)=")([^"]+)(")', fix_list, svg)
    return svg


def _svg_natural_size(head: str) -> tuple[int, int]:
    vb = re.search(r'viewBox="([^"]+)"', head)
    if vb:
        nums = vb.group(1).replace(",", " ").split()
        if len(nums) == 4:
            return max(1, round(float(nums[2]))), max(1, round(float(nums[3])))
    w = re.search(r'\bwidth="([\d.]+)"', head)
    h = re.search(r'\bheight="([\d.]+)"', head)
    if w and h:
        return round(float(w.group(1))), round(float(h.group(1)))
    return 1200, 800


def set_svg_natural_width(svg: str, max_shrink: float = 1.0) -> str:
    """让内联 SVG 自适应容器宽度：width=100% + height:auto（CSS），max-width 上限为固有像素宽（只缩不放）；点击图框可弹出放大。"""
    m = re.search(r"<svg\b[^>]*>", svg)
    if not m:
        return svg
    head = m.group(0)
    w, h = _svg_natural_size(head)
    new = head
    new = re.sub(r'\sstyle="[^"]*"', "", new)
    new = re.sub(r'\swidth="[^"]*"', "", new)
    new = re.sub(r'\sheight="[^"]*"', "", new)
    new = re.sub(r'\spreserveAspectRatio="[^"]*"', "", new)
    new = new[:-1] + f' width="100%" preserveAspectRatio="xMidYMid meet" style="max-width:{w}px">'
    return svg.replace(head, new, 1)


def mermaid_kind(code: str) -> str:
    first = ""
    for line in code.splitlines():
        s = line.strip()
        if s and not s.startswith("%%"):
            first = s.split()[0]
            break
    return {
        "flowchart": "流程图",
        "graph": "关系图",
        "sequenceDiagram": "时序图",
        "erDiagram": "ER 图",
        "classDiagram": "类图",
        "stateDiagram": "状态图",
        "stateDiagram-v2": "状态图",
        "gantt": "甘特图",
        "pie": "饼图",
        "mindmap": "思维导图",
    }.get(first, first or "图表")


def block_token(html: str) -> Token:
    t = Token("html_block", "", 0)
    t.content = html
    return t


def make_md() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False})
    md.enable("table")
    md.add_render_rule("table_open", lambda self, tokens, idx, options, env: '<div class="tw">\n<table>\n')
    md.add_render_rule("table_close", lambda self, tokens, idx, options, env: "</table>\n</div>\n")

    def render_text(self, tokens, idx, options, env):
        s = escapeHtml(tokens[idx].content)
        # Markdown 表格里的 <br> / <br/> 是作者有意写的换行；其余原始 HTML 按文本转义展示
        return re.sub(r"&lt;br\s*/?&gt;", "<br>", s)

    md.add_render_rule("text", render_text)
    return md


# ───────────────────────────── Mermaid 渲染调度 ─────────────────────────────


def ensure_mermaid_cache(codes: dict[str, str]) -> None:
    """codes: {key: code}。为缺失的键批量调用 render_mermaid.js；全部命中缓存则不启浏览器。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    missing = [k for k in codes if not (CACHE_DIR / f"{k}.svg").exists()]
    if not missing:
        return
    node = os.environ.get("NODE_BIN") or "node"
    jobs = [{"key": k, "code": codes[k]} for k in missing]
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as fp:
        json.dump(jobs, fp, ensure_ascii=False)
        jobs_file = fp.name
    try:
        proc = subprocess.run(
            [node, str(RENDER_JS), jobs_file, str(CACHE_DIR)],
            capture_output=True, text=True, timeout=300,
        )
    finally:
        try:
            os.unlink(jobs_file)
        except OSError:
            pass
    if proc.returncode != 0:
        raise SystemExit(
            "Mermaid 渲染失败：\n" + proc.stdout[-2000:] + "\n" + proc.stderr[-2000:]
        )


# ───────────────────────────── 单篇文档生成 ─────────────────────────────


class Doc:
    def __init__(self, stem: str, path: Path, blurb: str, group: str):
        self.stem = stem
        self.path = path
        self.blurb = blurb
        self.group = group
        self.md_text = path.read_text(encoding="utf-8")
        self.sha = hashlib.sha256(self.md_text.encode("utf-8")).hexdigest()[:12]
        self.mtime = _dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d")
        self.title = stem
        self.headings: list[tuple[int, str, str]] = []
        self.figures = 0
        self.mermaid_count = 0
        self.svg_count = 0
        self.tokens: list[Token] | None = None
        self.mermaid_codes: dict[str, str] = {}
        self.warnings: list[str] = []

    out_dir: Path | None = None

    @property
    def out_path(self) -> Path:
        base = self.out_dir or self.path.parent
        return base / (self.path.stem + ".html")

    @property
    def html_name(self) -> str:
        return self.out_path.name

    def char_count(self) -> int:
        # 只统计中文字符，避免英文代码/表格符号把阅读时长夸大到失真
        return len(re.findall(r"[\u4e00-\u9fff]", self.md_text))

    def minutes(self) -> int:
        # 约 400 字/分钟（技术读物取偏慢档），每张图再加约半分钟停留
        return max(1, round(self.char_count() / 400 + self.figures * 0.5))


def parse_doc_tokens(md: MarkdownIt, doc: Doc) -> list[Token]:
    """解析 Markdown → 顶层 token 列表；抽走首个 h1（进 hero）与「## 目录」段（由侧栏替代）。"""
    tokens = md.parse(doc.md_text)
    kept: list[Token] = []
    i, n = 0, len(tokens)
    title_taken = False

    while i < n:
        t = tokens[i]

        # 首个 h1 作为文档标题，不重复渲染在正文里
        if (not title_taken) and t.type == "heading_open" and t.tag == "h1":
            if i + 2 < n and tokens[i + 1].type == "inline":
                doc.title = plain_inline_text(tokens[i + 1]) or doc.stem
            title_taken = True
            i += 3
            continue

        # 原文自带的「## 目录」整段跳过（含其后有序列表与分隔线），由自动生成的侧栏目录替代
        if (t.type == "heading_open" and t.tag == "h2"
                and i + 1 < n and tokens[i + 1].type == "inline"
                and plain_inline_text(tokens[i + 1]).strip() == "目录"):
            j = i + 3
            while j < n and not (tokens[j].type == "heading_open" and tokens[j].tag in ("h1", "h2")):
                j += 1
            i = j
            continue

        kept.append(t)
        i += 1

    return kept


def process_doc(doc: Doc, md: MarkdownIt, svg_embed_map: dict[str, str], gen_date: str, series: dict, with_index: bool = False) -> str:
    """把一篇 Doc 渲染成完整 HTML 字符串。"""
    tokens = parse_doc_tokens(md, doc)
    out: list[Token] = []
    first_block_seen = False
    used_ids: set[str] = set()

    def unique_id(text: str) -> str:
        base = github_slug(text) or "sec"
        sid = base
        k = 1
        while sid in used_ids:
            sid = f"{base}-{k}"
            k += 1
        used_ids.add(sid)
        return sid

    def add_figure(fig_id: str, svg_html: str, caption: str, code: str | None) -> str:
        src = ""
        if code is not None:
            src = ("\n<details class=\"src\"><summary>查看 Mermaid 源码</summary>"
                   f"<pre><code class=\"language-mermaid\">{escapeHtml(code)}</code></pre></details>")
        return (f'<figure class="diagram" id="{fig_id}">'
                f'<div class="fig-box" role="button" tabindex="0" aria-label="点击放大查看图表">{svg_html}'
                f'<span class="zoom-hint" aria-hidden="true">点击放大</span></div>'
                f'<figcaption><b>图 {doc.figures}</b> · {escapeHtml(caption)}</figcaption>{src}</figure>')

    i, n = 0, len(tokens)
    while i < n:
        t = tokens[i]

        # 标题：生成锚点 + 记录侧栏目录
        if t.type == "heading_open":
            if i + 2 < n and tokens[i + 1].type == "inline":
                text = plain_inline_text(tokens[i + 1])
                if text:
                    sid = unique_id(text)
                    t.attrSet("id", sid)
                    level = int(t.tag[1]) if len(t.tag) == 2 and t.tag[1].isdigit() else 0
                    doc.headings.append((level, sid, text))
                # 标题内链接同样需要改写
                for c in (tokens[i + 1].children or []):
                    pass
            out.extend(tokens[i:i + 3])
            first_block_seen = True
            i += 3
            continue

        # 段落里唯一元素是本地 SVG 图片 → 内联成 figure
        if t.type == "paragraph_open" and i + 2 < n and tokens[i + 1].type == "inline":
            kids = [c for c in (tokens[i + 1].children or [])
                    if not (c.type == "text" and not c.content.strip())]
            if len(kids) == 1 and kids[0].type == "image":
                img = kids[0]
                src = unquote((img.attrGet("src") or "").strip())
                alt = (img.content or "").strip()
                if src.lower().endswith(".svg"):
                    svg_path = (doc.path.parent / src).resolve()
                    if not svg_path.exists():
                        raise SystemExit(f"{doc.path.name}: 引用的 SVG 不存在: {src}")
                    raw = svg_path.read_text(encoding="utf-8")
                    raw = namespace_svg_ids(raw, "svg-" + hashlib.sha1(svg_path.name.encode()).hexdigest()[:6])
                    raw = set_svg_natural_width(raw)
                    doc.figures += 1
                    doc.svg_count += 1
                    fig_id = f"fig-{doc.figures}"
                    caption = f"{alt or svg_path.stem}（原文内嵌 SVG，已内联为矢量图，自适应页面宽度，点击图表可放大查看）"
                    out.append(block_token(add_figure(fig_id, raw, caption, None)))
                    first_block_seen = True
                    i += 3
                    continue

        # Mermaid 代码块 → 静态 SVG figure
        if t.type == "fence":
            info = (t.info or "").strip().split()[0] if (t.info or "").strip() else ""
            if info == "mermaid":
                code = t.content.rstrip("\n")
                key = mmd_key(code)
                doc.mermaid_codes[key] = code
                svg_file = CACHE_DIR / f"{key}.svg"
                if not svg_file.exists():
                    raise SystemExit(f"缺少 Mermaid 缓存: {svg_file}（先运行不含 --check 的生成）")
                svg = svg_file.read_text(encoding="utf-8")
                svg = namespace_svg_ids(svg, "mmd-" + key)
                svg = set_svg_natural_width(svg)
                doc.figures += 1
                doc.mermaid_count += 1
                fig_id = f"fig-{doc.figures}"
                caption = f"由原文 Mermaid 源码静态渲染（{mermaid_kind(code)}）；点击图表可放大查看，展开下方可查看源码"
                out.append(block_token(add_figure(fig_id, svg, caption, code)))
                first_block_seen = True
                i += 1
                continue

        # 引用块：文首第一个引用块是文档元信息，其余是提示框
        if t.type == "blockquote_open":
            t.attrSet("class", "doc-meta" if not first_block_seen else "callout")
            out.append(t)
            first_block_seen = True
            i += 1
            continue

        # 分隔线：紧邻下一个 h2 或文末的分隔线直接去掉（标题自带分隔）
        if t.type == "hr":
            j = i + 1
            while j < n and tokens[j].type == "hr":
                j += 1
            if j >= n or (tokens[j].type == "heading_open" and tokens[j].tag in ("h1", "h2")):
                i = j
                continue
            out.append(t)
            i += 1
            continue

        if t.type in ("paragraph_open", "bullet_list_open", "ordered_list_open", "table_open", "fence"):
            first_block_seen = True

        out.append(t)
        i += 1

    # ── inline 级处理：链接改写 ──
    def rewrite_href(href: str) -> str:
        h = unquote(href.strip())
        if not h or h.startswith("#"):
            return h
        if h.startswith("./"):
            h = h[2:]
        m = MD_LINK_RE.match(h)
        if m:
            stem, frag = m.group(1), m.group(2)
            target = f"./{stem}.html"
            return target + (f"#{frag}" if frag else "")
        if h.lower().endswith(".svg"):
            base = Path(h).name
            if base in svg_embed_map:
                return f"./{svg_embed_map[base]}"
            # 未内嵌的独立 svg：有导航页时指向导航页，否则保留原相对链接
            return "./index.html" if with_index else href
        return href

    def repair_bold(children: list[Token]) -> None:
        """CommonMark 的强调边界规则在中文标点旁会失效（如 **……（x）**生成、是**「x」**的），
        导致成对的 ** 原样留在正文里。这里把残留的字面 ** 按出现顺序两两配成 strong 开/闭标签。"""
        n_lit = sum(c.content.count("**") for c in children if c.type == "text")
        if n_lit == 0:
            return
        if n_lit % 2 == 1:
            doc.warnings.append(f"inline 中残留奇数个 ** ({n_lit} 个): {''.join(c.content for c in children if c.type == 'text')[:60]}")
            return
        new_children: list[Token] = []
        open_next = True
        for c in children:
            if c.type != "text" or "**" not in c.content:
                new_children.append(c)
                continue
            parts = c.content.split("**")
            for k, part in enumerate(parts):
                if part:
                    t2 = Token("text", "", 0)
                    t2.content = part
                    new_children.append(t2)
                if k < len(parts) - 1:
                    new_children.append(Token("strong_open" if open_next else "strong_close", "strong", 1 if open_next else -1))
                    open_next = not open_next
        children[:] = new_children

    def fix_inline(tok: Token) -> None:
        if not tok.children:
            return
        for c in tok.children:
            if c.type == "link_open":
                old = c.attrGet("href") or ""
                new = rewrite_href(old)
                c.attrSet("href", new)
                if EXTERNAL_RE.match(new):
                    c.attrSet("target", "_blank")
                    c.attrSet("rel", "noopener")
            elif c.type == "image":
                # 非独立段落的本地图片：不支持自动内联，直接显式报错避免静默丢图
                src = c.attrGet("src") or ""
                if not EXTERNAL_RE.match(src):
                    raise SystemExit(f"{doc.path.name}: 发现非独立段落的本地图片 {src!r}，请放到独立段落或用 SVG 代码块")
        repair_bold(tok.children)

    for t in out:
        if t.type == "inline":
            fix_inline(t)
        elif t.type == "html_block":
            continue

    body = md.renderer.render(out, md.options, {})

    # ── 侧栏目录 ──
    toc_items: list[str] = []
    has_ancestor = False
    for level, sid, text in doc.headings:
        if level == 2:
            has_ancestor = True
            toc_items.append(f'        <a class="t2" href="#{sid}">{escapeHtml(text)}</a>')
        elif level == 3:
            cls = "t3" if has_ancestor else "t2"
            toc_items.append(f'        <a class="{cls}" href="#{sid}">{escapeHtml(text)}</a>')
    toc_html = "\n".join(toc_items)

    kicker = str(series.get("kicker") or series.get("title") or "")
    generator = str(series.get("generator") or DEFAULT_GENERATOR)
    html_out = DOC_TEMPLATE
    repl = {
        "__TITLE__": escapeHtml(doc.title),
        "__LEAD__": escapeHtml(doc.blurb),
        "__KICKER__": escapeHtml(kicker),
        "__GROUP__": escapeHtml(doc.group),
        "__MINUTES__": str(doc.minutes()),
        "__FIGS__": str(doc.figures),
        "__MTIME__": doc.mtime,
        "__TOC__": toc_html,
        "__BODY__": body,
        "__MDFILE__": doc.path.name,
        "__SHA__": doc.sha,
        "__GENDATE__": gen_date,
        "__CSS__": CSS,
        "__LIGHTBOX__": LIGHTBOX_HTML if doc.figures else "",
        "__GENERATOR__": escapeHtml(generator),
        "__BACK_LINK__": '\n      <a class="back" href="./index.html">← 系列目录</a>' if with_index else "",
        "__FOOT_BACK__": '      <a href="./index.html">← 返回系列目录</a>\n' if with_index else "",
    }
    for k, v in repl.items():
        html_out = html_out.replace(k, v)
    return html_out


# ───────────────────────────── 导航页 ─────────────────────────────


def build_index(series: dict, docs: list[tuple[str, Doc, str]], gen_date: str) -> str:
    """docs: [(global_no, Doc, blurb)] 按展示顺序"""
    by_group: dict[str, list[tuple[int, Doc, str]]] = {}
    group_order: list[str] = []
    for no, d, blurb in docs:
        if d.group not in by_group:
            by_group[d.group] = []
            group_order.append(d.group)
        by_group[d.group].append((no, d, blurb))

    groups_html: list[str] = []
    for g in group_order:
        cards = []
        for no, d, blurb in by_group[g]:
            cards.append(
                f'      <a class="doc-card" href="./{escapeHtml(d.html_name)}">\n'
                f'        <div class="dc-top"><span class="dc-num">{no:02d}</span><h3>{escapeHtml(d.title)}</h3></div>\n'
                f'        <p>{escapeHtml(blurb)}</p>\n'
                f'        <div class="dc-meta"><span>约 {d.minutes()} 分钟</span><span>{d.md_text.count(chr(10)) + 1} 行</span>'
                f'<span>{d.figures} 张图</span><span>源文件更新 {d.mtime}</span>'
                f'<span class="dc-go">打开文档 →</span></div>\n'
                f'      </a>'
            )
        groups_html.append(
            f'    <section class="grp">\n'
            f'      <h2 class="grp-title">{escapeHtml(g)}</h2>\n'
            f'      <div class="cards">\n' + "\n".join(cards) + "\n      </div>\n    </section>"
        )

    total_lines = sum(d.md_text.count("\n") for _, d, _ in docs)
    total_kb = round(sum(len(d.md_text.encode("utf-8")) for _, d, _ in docs) / 1024)
    n_mermaid = sum(d.mermaid_count for _, d, _ in docs)
    n_svg = sum(d.svg_count for _, d, _ in docs)

    title = str(series.get("title") or DOC_DIR.name)
    generator = str(series.get("generator") or DEFAULT_GENERATOR)
    index_kicker = str(series.get("index_kicker") or "DOCUMENT SERIES")
    out = INDEX_TEMPLATE
    repl = {
        "__TITLE__": escapeHtml(title),
        "__LEAD__": escapeHtml(series.get("lead", "")),
        "__INDEX_KICKER__": escapeHtml(index_kicker),
        "__GENERATOR__": escapeHtml(generator),
        "__NDOCS__": str(len(docs)),
        "__NMERMAID__": str(n_mermaid),
        "__NSVG__": str(n_svg),
        "__NLINES__": f"{total_lines:,}",
        "__KB__": str(total_kb),
        "__GROUPS__": "\n".join(groups_html),
        "__SERIES_TITLE__": escapeHtml(title),
        "__GENDATE__": gen_date,
        "__CSS__": CSS,
    }
    for k, v in repl.items():
        out = out.replace(k, v)
    return out


# ───────────────────────────── 结构自检 ─────────────────────────────


def verify_outputs(docs: list[Doc], index_html: str | None = None) -> list[str]:
    problems: list[str] = []
    ids_by_file: dict[str, set[str]] = {}
    html_by_file: dict[str, str] = {}
    doc_by_name = {d.html_name: d for d in docs}
    for d in docs:
        html_text = d.out_path.read_text(encoding="utf-8")
        html_by_file[d.html_name] = html_text
        ids_by_file[d.html_name] = set(re.findall(r'\bid="([^"]+)"', html_text))
    if index_html is not None:
        ids_by_file["index.html"] = set(re.findall(r'\bid="([^"]+)"', index_html))

    for name, html_text in html_by_file.items():
        # 1) 脚本仅允许：页面有图时内联一份极简放大脚本（无 src、无其他脚本）
        scripts = re.findall(r"<script\b[^>]*>", html_text, re.I)
        has_fig = '<figure class="diagram"' in html_text
        if scripts:
            if len(scripts) != 1 or 'id="fig-lightbox-js"' not in scripts[0] or re.search(r"\bsrc=", scripts[0], re.I):
                problems.append(f"{name}: 出现非预期脚本 {scripts[:2]}")
            elif LIGHTBOX_HTML not in html_text:
                problems.append(f"{name}: 内联放大脚本内容异常")
            elif not has_fig:
                problems.append(f"{name}: 无图页面不应含放大脚本")
        elif has_fig:
            problems.append(f"{name}: 有图但缺少内联放大脚本")
        # 2) 不得有外部资源引用：只检查样式块与图片/脚本/链接资源标签（正文代码示例里的 @import 等不算）
        for m in re.finditer(r"<style[^>]*>(.*?)</style>", html_text, re.S):
            css_block = m.group(1)
            for pat in (r"@import", r'url\(["\']?https?:'):
                if re.search(pat, css_block, re.I):
                    problems.append(f"{name}: 样式块含外部资源引用 {pat}")
        for pat in (r'<img\b[^>]*\bsrc="(?!data:)', r'<script\b[^>]*\bsrc=', r'<link\b[^>]*\bhref="https?:'):
            if re.search(pat, html_text, re.I):
                problems.append(f"{name}: 存在外部资源引用 / 残留图片: {pat}")
        # 3) 不得残留指向本地 .md 的链接；.svg 链接仅当未被内嵌、且相对源 md 真实存在时放行
        for m in re.finditer(r'href="(\.?/?[^"]+\.(md|svg))"', html_text):
            link = unquote(m.group(1))
            if m.group(2) == "svg" and (doc_by_name[name].path.parent / link).resolve().is_file():
                continue
            problems.append(f"{name}: 残留本地 md/svg 链接 {m.group(1)}")
        # 4) 模板占位符残留
        for ph in ("__TITLE__", "__BODY__", "__CSS__", "__TOC__", "__LEAD__", "__KICKER__", "__LIGHTBOX__", "__INDEX_KICKER__", "__GENERATOR__", "__BACK_LINK__", "__FOOT_BACK__"):
            if ph in html_text:
                problems.append(f"{name}: 疑似占位符残留 {ph!r}")
        # 5) 所有 href 锚点可解析
        for m in re.finditer(r'href="([^"]+)"', html_text):
            href = m.group(1)
            if href.startswith("#"):
                frag = href[1:]
                if frag not in ids_by_file[name]:
                    problems.append(f"{name}: 锚点不存在 #{frag}")
            elif href.startswith("./") and ".html" in href:
                target, _, frag = href[2:].partition("#")
                if target not in html_by_file and not (index_html is not None and target == "index.html"):
                    problems.append(f"{name}: 目标页面不存在 {href}")
                elif frag and target in ids_by_file and frag not in ids_by_file[target]:
                    problems.append(f"{name}: 跨页锚点不存在 {href}")
        # 6) 每个 figure 有 figcaption，且图号连续
        figs = re.findall(r'<figure class="diagram" id="(fig-(\d+))">', html_text)
        for k, (fid, num) in enumerate(figs, 1):
            if int(num) != k or fid != f"fig-{k}":
                problems.append(f"{name}: 图号不连续 {fid}")
        cap_count = html_text.count("<figcaption>")
        if cap_count != len(figs):
            problems.append(f"{name}: figcaption 数与 figure 数不一致 ({cap_count} vs {len(figs)})")
    return problems


# ───────────────────────────── 主流程 ─────────────────────────────


def collect_docs(series: dict, doc_dir: Path | None = None) -> list[tuple[str, Path, str]]:
    """返回 [(group_name, md_path, blurb)]，顺序由 series.json 决定；未登记的新 md 归入默认分组。
    groups[].items[] 的元素可以是 {"file": "...", "blurb": "..."}，也可以直接是文件名/相对路径字符串。"""
    base = doc_dir or DOC_DIR
    ordered: list[tuple[str, Path, str]] = []
    seen: set[Path] = set()
    default_group = str(series.get("default_group") or "文档")
    for g in series.get("groups", []):
        gname = str(g.get("name") or default_group)
        for it in g.get("items", []):
            if isinstance(it, str):
                it = {"file": it}
            p = (base / it["file"]).resolve()
            if not p.exists():
                raise SystemExit(f"配置登记的 Markdown 不存在: {it['file']}")
            ordered.append((gname, p, str(it.get("blurb") or "")))
            seen.add(p.resolve())
    extras = sorted(p for p in base.glob("*.md") if p.resolve() not in seen)
    for p in extras:
        has_groups = bool(series.get("groups"))
        ordered.append((default_group, p, "（未在配置中登记，自动收录）" if has_groups else ""))
    return ordered


def main() -> None:
    global DOC_DIR, OUT_DIR, CACHE_DIR
    ap = argparse.ArgumentParser(description="Markdown 文档 → 零外链单文件 HTML（多篇系列可加 --index 生成系列导航 index.html）")
    ap.add_argument("--dir", default=".", help="Markdown 所在目录（默认当前目录）")
    ap.add_argument("--config", default=None, help="系列清单 series.json（默认取 <dir>/series.json，存在才用）")
    ap.add_argument("--out-dir", default=None, help="HTML 输出目录（默认与 Markdown 同目录）")
    ap.add_argument("--cache-dir", default=None, help="Mermaid 缓存根目录（默认 $MD_TO_HTML_CACHE 或 ~/.cache/md-to-html-series）")
    ap.add_argument("--index", action="store_true", help="额外生成系列导航页 index.html（默认不生成；仅文档数 ≥ 2 时生效）")
    ap.add_argument("--check", action="store_true", help="只校验现有 HTML 是否与 Markdown 同步，不写文件")
    args = ap.parse_args()

    DOC_DIR = Path(args.dir).resolve()
    if not DOC_DIR.is_dir():
        raise SystemExit(f"找不到文档目录: {DOC_DIR}")
    OUT_DIR = Path(args.out_dir).resolve() if args.out_dir else DOC_DIR
    cfg_path = Path(args.config).resolve() if args.config else (DOC_DIR / "series.json")
    series: dict = {}
    if args.config and not cfg_path.is_file():
        raise SystemExit(f"找不到配置文件: {cfg_path}")
    if cfg_path.is_file():
        series = json.loads(cfg_path.read_text(encoding="utf-8"))
    cache_root = Path(args.cache_dir).resolve() if args.cache_dir else Path(
        os.environ.get("MD_TO_HTML_CACHE") or (Path.home() / ".cache" / "md-to-html-series")
    )
    CACHE_DIR = cache_root / "mermaid"

    entries = collect_docs(series, DOC_DIR)
    if not entries:
        raise SystemExit(f"目录下没有 Markdown 文件: {DOC_DIR}")
    docs: list[Doc] = []
    for gname, p, blurb in entries:
        d = Doc(p.stem, p, blurb, gname)
        d.out_dir = OUT_DIR
        docs.append(d)

    md = make_md()

    # 预扫：原文内嵌哪个 SVG → 由哪篇 HTML 承载（把 .svg 链接改到该 HTML）
    svg_embed_map: dict[str, str] = {}
    for d in docs:
        for m in re.finditer(r"!\[[^\]]*\]\(([^)]+\.svg)\)", d.md_text):
            base = Path(m.group(1)).name
            svg_embed_map[base] = d.html_name

    # 1) 收集所有 Mermaid 源码，补齐缓存
    all_codes: dict[str, str] = {}
    for d in docs:
        toks = md.parse(d.md_text)
        for t in toks:
            if t.type == "fence" and (t.info or "").strip().split()[:1] == ["mermaid"]:
                code = t.content.rstrip("\n")
                all_codes[mmd_key(code)] = code
    if not args.check:
        ensure_mermaid_cache(all_codes)

    with_index = bool(args.index) and len(docs) >= 2
    if args.index and not with_index and not args.check:
        print("提示：仅 1 篇文档，不需要系列导航页，已跳过 index.html")

    gen_date = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    outputs: dict[Path, str] = {}
    for d in docs:
        outputs[d.out_path] = process_doc(d, md, svg_embed_map, gen_date, series, with_index=with_index)
    index_html: str | None = None
    if with_index:
        indexed = [(k + 1, d, d.blurb) for k, d in enumerate(docs)]
        index_html = build_index(series, indexed, gen_date)
        outputs[OUT_DIR / "index.html"] = index_html

    if args.check:
        stale = []
        for path, content in outputs.items():
            if not path.exists():
                stale.append(f"缺失: {path.name}")
                continue
            old = path.read_text(encoding="utf-8")
            # 忽略生成时间行的差异：只比较去掉时间后的内容
            norm = lambda s: re.sub(r"生成于 [0-9: -]+", "生成于 <T>", s)
            if norm(old) != norm(content):
                stale.append(f"过期: {path.name}")
        if stale:
            print("HTML 与 Markdown 不同步：")
            for s in stale:
                print("  -", s)
            sys.exit(1)
        print(f"OK：{len(outputs)} 个 HTML 与 Markdown 同步")
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8")

    problems = verify_outputs(docs, index_html)
    if problems:
        print("自检发现问题：")
        for p in problems:
            print("  -", p)
        sys.exit(1)

    warns = [(d.path.name, w) for d in docs for w in d.warnings]
    if warns:
        print("警告：")
        for fn, w in warns:
            print(f"  - {fn}: {w}")
    tail = " + index.html" if with_index else ""
    print(f"已生成 {len(docs)} 篇 HTML{tail}（Mermaid 共 {sum(d.mermaid_count for d in docs)} 张，"
          f"内嵌 SVG {sum(d.svg_count for d in docs)} 张）")
    for d in docs:
        print(f"  - {d.out_path.name}  ({d.figures} 图, 约 {d.minutes()} 分钟, sha256={d.sha})")


if __name__ == "__main__":
    main()
