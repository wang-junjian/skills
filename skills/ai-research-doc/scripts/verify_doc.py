#!/usr/bin/env python3
"""
verify_doc.py —— 单文件研究文档静态自检（零依赖）

检查七组，任何一组不通过即退出码 1：
  [1] HTML 标签栈：错配 / 未闭合 / 游离闭合
  [2] SVG <text> 溢出 viewBox（CJK 1.0em / 西文 0.55em，按 text-anchor 算边界）
  [2b] SVG 良构 + 数值属性（抓 x="601.5-62" 这类被浏览器静默丢弃的算式、裸 &）
  [3] 结构：必备区块、章节/图号连续性、目录锚点、占位符、结构唯一性
  [4] 配色：表外 hex、语义色当文字用（应为 -t 版）
  [5] 零依赖与图片内嵌：外部资源、外链图片、相对路径图片
  [6] 类名：自造 class（风格漂移的直接原因）
  [7] 对比度：CSS 变量与 SVG 文字色对纸白底的 WCAG 对比度

用法：
  python3 verify_doc.py doc.html
  python3 verify_doc.py doc.html --strict      # 类名/配色警告也升级为失败
  python3 verify_doc.py doc.html --quiet

零依赖：只用标准库。
"""
import argparse
import html.parser
import re
import sys
import unicodedata

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}

# ── 配色表（必须与 references/html-contract.md 一致）──
PAPER = "#FBFAF7"
CARD = "#FFFFFF"
NEUTRALS = {"#16181D", "#333941", "#4A505A", "#E3DFD6", "#EFEBE2", PAPER, CARD}
SEMANTIC = {"amber": "#B45309", "green": "#2E7D32", "blue": "#2F6FB0",
            "teal": "#0F766E", "purple": "#6D3FB5", "red": "#B3261E"}
SEMANTIC_T = {"amber": "#8F3F06", "green": "#1B5820", "blue": "#1F5288",
              "teal": "#0A5750", "purple": "#5A3099", "red": "#8E1C16"}
SEMANTIC_BG = {"amber": "#FBF1E4", "green": "#EAF4EA", "blue": "#E9F1F9",
               "teal": "#E6F2F1", "purple": "#F0EAF9", "red": "#FBEAE8"}
SEMANTIC_LINE = {"amber": "#EBD9BF", "green": "#CFE3CF", "blue": "#CBDCEE",
                 "teal": "#C6DFDC", "purple": "#DCCEEF", "red": "#F0CFCB"}
ORIGINAL = set(SEMANTIC.values())
TEXT_OK = set(SEMANTIC_T.values())
BG_OK = set(SEMANTIC_BG.values())
LINE_OK = set(SEMANTIC_LINE.values())
PALETTE = NEUTRALS | ORIGINAL | TEXT_OK | BG_OK | LINE_OK

# ── 允许的 class（必须与 assets/skeleton.html 一致）──
ALLOWED_CLASS = {
    # 布局
    "wrap", "grid2", "grid3", "card", "verdict", "callout", "axis",
    # 语义修饰
    "amber", "green", "blue", "teal", "purple", "red",
    # 文字
    "hero", "kicker", "lead", "meta", "sub", "src", "num", "t", "copy",
    # 数据
    "stat", "v", "u", "tag", "pill", "kv", "steps", "tw", "refs",
    # 图表
    "fig-box", "compact", "wide",
}


def hex_to_rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luminance(rgb):
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def contrast(fg, bg):
    """简化 WCAG（未线性化，与 verify_report.js 同口径）"""
    l1, l2 = luminance(hex_to_rgb(fg)), luminance(hex_to_rgb(bg))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 5) / (lo + 5)


def char_width(ch):
    return 1.0 if unicodedata.east_asian_width(ch) in ("W", "F") else 0.55


class StackChecker(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.errors = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append((tag, self.getpos()[0]))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append(f"stray </{tag}> @line {self.getpos()[0]}")
            return
        top, line = self.stack.pop()
        if top != tag:
            self.errors.append(
                f"line {self.getpos()[0]}: </{tag}> 但开的是 <{top}>（@line {line}）")


def main():
    ap = argparse.ArgumentParser(description="单文件研究文档静态自检")
    ap.add_argument("path")
    ap.add_argument("--strict", action="store_true", help="警告也判失败")
    ap.add_argument("--quiet", action="store_true", help="只打印结论与错误")
    a = ap.parse_args()

    try:
        src = open(a.path, encoding="utf-8").read()
    except FileNotFoundError:
        sys.exit(f"error: 找不到 {a.path}")

    lines = src.count("\n") + 1
    hard, warn = [], []          # hard = 必须修；warn = 建议修

    def out(*args):
        if not a.quiet:
            print(*args)

    out(f"file: {a.path}")
    out(f"size: {len(src):,} bytes | {lines} lines\n")

    # ══════ [1] 标签栈 ══════
    p = StackChecker()
    p.feed(src)
    tag_err = p.errors + [f"未闭合 <{t}>（@line {ln}）" for t, ln in p.stack]
    out(f"[1] HTML 标签栈：{len(tag_err)} 处问题")
    for e in tag_err[:20]:
        out("    " + e)
    hard += [f"[1] {e}" for e in tag_err]

    # ══════ [2] SVG 文本溢出 ══════
    over = []
    for i, (w, h, body) in enumerate(
            re.findall(r'<svg viewBox="0 0 (\d+) (\d+)"(.*?)</svg>', src, re.S), 1):
        W = int(w)
        for m in re.finditer(r"<text([^>]*)>(.*?)</text>", body, re.S):
            attrs, txt = m.group(1), re.sub(r"<[^>]+>", "", m.group(2))
            if "rotate" in attrs:
                continue
            for a_, b_ in (("&gt;", ">"), ("&amp;", "&"), ("&lt;", "<")):
                txt = txt.replace(a_, b_)
            xm = re.search(r'\bx="([-\d.]+)"', attrs)
            fm = re.search(r'font-size="([\d.]+)"', attrs)
            am = re.search(r'text-anchor="(\w+)"', attrs)
            if not (xm and fm):
                continue
            x, fs = float(xm.group(1)), float(fm.group(1))
            width = sum(char_width(c) for c in txt) * fs
            anchor = am.group(1) if am else "start"
            if anchor == "middle":
                left, right = x - width / 2, x + width / 2
            elif anchor == "end":
                left, right = x - width, x
            else:
                left, right = x, x + width
            if right > W + 1 or left < -1:
                over.append(f"svg{i}({w}x{h}) left={left:.0f} right={right:.0f} "
                            f"fs={fs} :: {txt[:44]}")
    out(f"\n[2] SVG 文本溢出：{len(over)} 处")
    for o in over[:20]:
        out("    " + o)
    hard += [f"[2] {o}" for o in over]

    # ══════ [2b] SVG 良构 + 数值属性 ══════
    import xml.etree.ElementTree as ET
    NUM_ATTRS = {"x", "y", "width", "height", "cx", "cy", "r", "rx", "ry",
                 "x1", "y1", "x2", "y2", "font-size", "stroke-width",
                 "markerwidth", "markerheight", "refx", "refy", "opacity"}
    num_ok = re.compile(r"^-?\d+(\.\d+)?(px|%)?$")
    svg_bad = []
    blocks = re.findall(r"<svg\b.*?</svg>", src, re.S)
    for i, blk in enumerate(blocks, 1):
        try:
            root = ET.fromstring(blk)
        except ET.ParseError as e:
            svg_bad.append(f"svg{i} XML 解析失败: {e}")
            continue
        for el in root.iter():
            for k, v in el.attrib.items():
                kk = k.split("}")[-1].lower()
                if kk in NUM_ATTRS and not num_ok.match(v.strip()):
                    svg_bad.append(f"svg{i} <{el.tag.split('}')[-1]}> {kk}={v!r} 非数值")
    out(f"\n[2b] SVG 良构/数值属性：{len(svg_bad)} 处（解析 {len(blocks)} 块）")
    for b in svg_bad[:20]:
        out("    " + b)
    hard += [f"[2b] {b}" for b in svg_bad]

    # ══════ [3] 结构 ══════
    out("\n[3] 结构")
    struct_bad = []
    required = [
        ("lang", r'<html[^>]*\blang="zh-CN"'),
        ("viewport", r'name="viewport"'),
        ("<title>", r"<title>[^<]{2,}</title>"),
        ("meta description", r'name="description"'),
        ('<header class="hero">', r'<header class="hero">'),
        ("<nav>", r"<nav>"),
        ("<main>", r"<main>"),
        ("<footer>", r"<footer>"),
    ]
    for name, pat in required:
        if not re.search(pat, src):
            struct_bad.append(f"缺少 {name}")
    for name, pat, want in (("<main>", r"<main>", 1), ("<footer>", r"<footer>", 1),
                            ("</body>", r"</body>", 1),
                            ('<header class="hero">', r'<header class="hero">', 1)):
        c = len(re.findall(pat, src))
        if c != want:
            struct_bad.append(f"{name} 出现 {c} 次（应为 {want}）— 疑似内容翻倍")

    secs = re.findall(r'<section[^>]*\bid="([^"]+)"', src)
    navs = re.findall(r'<a href="#([^"]+)"', src)
    missing_nav = [s for s in secs if s not in navs]
    orphan_nav = [n for n in set(navs) if n not in secs]
    if missing_nav:
        struct_bad.append(f"有 section 无目录锚点：{missing_nav}")
    if orphan_nav:
        struct_bad.append(f"有目录锚点无 section：{orphan_nav}")

    sec_ids = [s for s in secs if re.match(r"^s\d+$", s)]
    if sec_ids:
        nums = sorted(int(s[1:]) for s in sec_ids)
        if nums != list(range(1, len(nums) + 1)):
            struct_bad.append(f"章节编号不连续：{nums}")
        if any(len(s) != 3 for s in sec_ids):
            struct_bad.append("章节 id 未按 s01 两位补零")

    figs = [int(n) for n in re.findall(r"<b[^>]*>\s*图\s*(\d+)", src)]
    if figs and figs != list(range(1, len(figs) + 1)):
        struct_bad.append(f"图号不连续：{figs}")

    n_svg = len(re.findall(r"<svg\b", src))
    n_fig = len(re.findall(r"<figure\b", src))
    n_cap = len(re.findall(r"<figcaption\b", src))
    if n_svg and n_fig and n_cap != n_fig:
        struct_bad.append(f"figure {n_fig} 个但 figcaption {n_cap} 个")
    if n_svg and not n_fig:
        struct_bad.append("有 SVG 但没有 <figure> 容器")

    for ph in ("PLACEHOLDER", "__DOC_", "TODO", "FIXME"):
        c = src.count(ph)
        if c:
            struct_bad.append(f"残留占位符 '{ph}' ×{c}")

    out(f"     sections={len(secs)} nav={len(navs)} tables={len(re.findall(r'<table', src))} "
        f"figures={n_fig} figcaption={n_cap} svg={n_svg}")
    out(f"     图号：{figs or '无'}")
    for s in struct_bad:
        out("    ⚠ " + s)
    hard += [f"[3] {s}" for s in struct_bad]

    # ══════ [4] 配色 ══════
    out("\n[4] 配色")
    off_palette, semantic_as_text = [], []
    style_blocks = re.findall(r"<style\b[^>]*>(.*?)</style>", src, re.S)
    css = "\n".join(style_blocks)
    used = set(h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}\b", src))
    for h in sorted(used):
        if h not in PALETTE:
            off_palette.append(h)

    # 语义色当文字用：SVG <text fill> 或 CSS color 用了原色
    for m in re.finditer(r"<text\b[^>]*\bfill=\"(#[0-9A-Fa-f]{6})\"", src, re.I):
        if m.group(1).upper() in ORIGINAL:
            semantic_as_text.append(f'SVG <text fill="{m.group(1)}"> 应改用 -t 文字版')
    for m in re.finditer(r"(?<![\w-])color:\s*(#[0-9A-Fa-f]{6})", css, re.I):
        if m.group(1).upper() in ORIGINAL:
            semantic_as_text.append(f'CSS color:{m.group(1)} 应改用 -t 文字版')

    out(f"     用到的 hex：{len(used)} 个；表外 {len(off_palette)} 个")
    for h in off_palette:
        out(f"    ⚠ 表外颜色 {h}（不在 html-contract 配色表内）")
    for s in semantic_as_text[:10]:
        out(f"    ⚠ {s}")
    warn += [f"[4] 表外颜色 {h}" for h in off_palette]
    warn += [f"[4] {s}" for s in semantic_as_text]

    # ══════ [5] 零依赖与图片内嵌 ══════
    out("\n[5] 零依赖与图片内嵌")
    dep_bad = []
    for m in re.finditer(r'<(?:link|script|img|iframe|source|video|audio)\b[^>]*?'
                         r'\b(?:src|href)="(https?://[^"]+)"', src, re.I):
        dep_bad.append(f"外部资源：{m.group(1)[:80]}")
    for m in re.finditer(r"@import\s+(?:url\()?['\"]?(https?://[^'\")]+)", css, re.I):
        dep_bad.append(f"CSS @import 外链：{m.group(1)[:80]}")
    for m in re.finditer(r"url\(\s*['\"]?(https?://[^'\")]+)", css, re.I):
        dep_bad.append(f"CSS url() 外链：{m.group(1)[:80]}")
    if re.search(r"<script\b", src, re.I):
        dep_bad.append("含 <script>（本技能要求纯静态，图表手写 SVG）")

    img_srcs = re.findall(r'<img\b[^>]*?\bsrc="([^"]+)"', src, re.I)
    for s in img_srcs:
        if s.startswith("data:"):
            continue
        if re.match(r"^[a-z]+://", s, re.I):
            dep_bad.append(f"外链图片：{s[:70]}")
        else:
            dep_bad.append(f"相对路径图片未内嵌（跑 embed_images.py）：{s[:70]}")
    for m in re.finditer(r"<img\b(?![^>]*\balt=)[^>]*>", src, re.I):
        dep_bad.append("有 <img> 缺少 alt")

    n_data = sum(1 for s in img_srcs if s.startswith("data:"))
    out(f"     外部资源 {len([d for d in dep_bad if '外部' in d or '外链' in d])} 处 | "
        f"图片 {len(img_srcs)} 张（已内嵌 {n_data}）")
    for d in dep_bad:
        out("    ⚠ " + d)
    hard += [f"[5] {d}" for d in dep_bad]

    # ══════ [6] 类名 ══════
    out("\n[6] 类名（自造 class = 风格漂移）")
    used_cls = set()
    for m in re.finditer(r'\bclass="([^"]*)"', src):
        for c in m.group(1).split():
            used_cls.add(c)
    unknown = sorted(c for c in used_cls if c not in ALLOWED_CLASS)
    out(f"     用到 {len(used_cls)} 个 class；未登记 {len(unknown)} 个")
    for c in unknown:
        out(f"    ⚠ 未登记 class: .{c}（skeleton 里没有，会脱离统一风格）")
    warn += [f"[6] 未登记 class .{c}" for c in unknown]

    # ══════ [7] 对比度 ══════
    out("\n[7] 对比度（对纸白底 #FBFAF7）")
    low = []
    for name, hx in (("--ink", "#16181D"), ("--ink2", "#333941"), ("--ink3", "#4A505A")):
        r = contrast(hx, PAPER)
        if r < 3.0:
            low.append(f"{name} {hx} → {r:.2f}")
    for k, hx in SEMANTIC_T.items():
        r = contrast(hx, PAPER)
        if r < 3.0:
            low.append(f"--{k}-t {hx} → {r:.2f}")
    # SVG 文字实际用色
    svg_text_colors = set()
    for m in re.finditer(r"<text\b[^>]*\bfill=\"(#[0-9A-Fa-f]{6})\"", src, re.I):
        svg_text_colors.add(m.group(1).upper())
    for h in sorted(svg_text_colors):
        if h in PALETTE and contrast(h, PAPER) < 3.0:
            low.append(f"SVG text fill {h} → {contrast(h, PAPER):.2f}")
    # CSS 里以 var(--ink3) 之类作为 color 的已在变量层校验；这里只兜 SVG 显式色
    out(f"     SVG 文字用色 {len(svg_text_colors)} 种；低于 3.0 的 {len(low)} 项")
    for l in low:
        out("    ⚠ " + l)
    hard += [f"[7] {l}" for l in low]

    # ══════ 结论 ══════
    print()
    if hard:
        print(f"NEEDS FIX —— 硬性问题 {len(hard)} 项")
        for h in hard[:40]:
            print("  " + h)
        if len(hard) > 40:
            print(f"  … 另有 {len(hard) - 40} 项")
    if warn:
        print(f"警告 {len(warn)} 项" + ("（--strict 下判失败）" if not a.strict else ""))
        for w in warn[:40]:
            print("  " + w)
        if len(warn) > 40:
            print(f"  … 另有 {len(warn) - 40} 项")
    if not hard and not (warn and a.strict):
        print("OK —— 静态检查全绿" + ("（含警告，见上）" if warn else ""))
        sys.exit(0)
    sys.exit(1)


if __name__ == "__main__":
    main()
