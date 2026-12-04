#!/usr/bin/env python3
"""
build_doc.py —— 从 skeleton.html 装配成品文档（风格统一的唯一入口）

为什么需要它：
  手写长文档时最容易踩的坑是「拿输出文件当模板」——第二次运行时 split() 返回整个旧文件，
  内容静默翻倍且不报错（浏览器照样渲染）。本脚本永远只从 assets/skeleton.html 读骨架，
  并在写出后断言结构标记唯一、字节数合理。

用法：
  python3 build_doc.py OUT.html \
      --title "文档标题" \
      --kicker "AI 技术研究" \
      --lead "导语，第一句自带结论。" \
      --date 2026-12-04 \
      --author "作者" \
      --tagline "一句话定位" \
      --copyright "研发中心" \
      --sections ch01.html ch02.html ch03.html

  --sections 传入的是「章节片段」文件，每个文件内容形如：
      <section id="s01" data-nav="摘要">
        <h2><span class="num">01</span>摘要</h2>
        ...
      </section>
  目录 <nav> 由脚本从 data-nav 自动生成，编号自动补零。

  --meta-file meta.json 可一次性提供 title/kicker/lead/date/author/tagline/copyright。
  --copyright 省略时默认「研发中心」；年份自动取 --date 的前四位，
  渲染为页脚右侧的「© 2026 研发中心」。

零依赖：只用标准库。
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKELETON = os.path.join(HERE, "..", "assets", "skeleton.html")
MARK = "<!--PLACEHOLDER-->"
NAV_S, NAV_E = "<!--NAV_START-->", "<!--NAV_END-->"


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def build_nav(sections):
    items = []
    for i, sec in enumerate(sections, 1):
        m = re.search(r'data-nav="([^"]*)"', sec)
        if not m:
            fail(f"第 {i} 个章节片段缺少 data-nav=\"章节名\"")
        sid = re.search(r'<section[^>]*\bid="([^"]*)"', sec)
        if not sid:
            fail(f"第 {i} 个章节片段缺少 <section id=\"...\">")
        name = m.group(1).strip()
        # 编号：data-nav 里若已带 "NN " 前缀则不重复加
        if re.match(r"^\d{1,2}\s", name):
            label = name
        else:
            label = f"{i:02d} {name}"
        items.append(f'    <a href="#{sid.group(1)}">{label}</a>')
    return "\n".join(items)


def main():
    ap = argparse.ArgumentParser(description="从 skeleton 装配单文件 HTML 文档")
    ap.add_argument("out")
    ap.add_argument("--title")
    ap.add_argument("--kicker")
    ap.add_argument("--lead")
    ap.add_argument("--date")
    ap.add_argument("--author")
    ap.add_argument("--tagline")
    ap.add_argument("--copyright",
                    help="版权主体，默认「研发中心」；渲染为「© <年份> <主体>」")
    ap.add_argument("--meta-file")
    ap.add_argument("--sections", nargs="*", default=[])
    ap.add_argument("--allow-empty", action="store_true",
                    help="允许不带章节（仅替换 meta，用于调试骨架）")
    a = ap.parse_args()

    meta = {}
    if a.meta_file:
        meta = json.loads(read(a.meta_file))
    for k in ("title", "kicker", "lead", "date", "author", "tagline", "copyright"):
        v = getattr(a, k)
        if v:
            meta[k] = v

    missing = [k for k in ("title", "kicker", "lead", "date") if not meta.get(k)]
    if missing:
        fail("缺少必填 meta：" + "、".join(missing) + "（用 --xxx 或 --meta-file 提供）")

    # 版权：默认主体「研发中心」；年份取 --date 的前四位，识别不出则不带年份
    if not meta.get("copyright"):
        meta["copyright"] = "研发中心"
    ym = re.match(r"^\s*(\d{4})", str(meta.get("date", "")))
    meta["year"] = ym.group(1) if ym else ""

    if not a.sections and not a.allow_empty:
        fail("未提供 --sections；调试骨架请加 --allow-empty")

    base = read(SKELETON)
    n_mark = base.count(MARK)
    if n_mark != 1:
        fail(f"骨架里 {MARK} 出现 {n_mark} 次（必须恰好 1 次）——"
             f"多一次就会导致成品内容静默翻倍：{SKELETON}")

    sections = [read(p) for p in a.sections]
    body = "\n\n".join(s.strip() for s in sections)

    out = base

    # 目录
    nav = build_nav(sections) if sections else ""
    nav_block = f"{NAV_S}\n{nav}\n    {NAV_E}"
    out = re.sub(re.escape(NAV_S) + r".*?" + re.escape(NAV_E), lambda _: nav_block,
                 out, flags=re.S)

    # 正文（限 1 次替换，双重保险；上面已断言骨架里 MARK 恰好 1 次）
    out = out.replace(MARK, body, 1)

    # meta 占位符
    for k, v in meta.items():
        out = out.replace(f"__DOC_{k.upper()}__", str(v))
    # 年份为空时「© __DOC_YEAR__ 主体」会留下双空格，收敛为单个空格。
    # 只在年份确实为空时处理，避免把正常的「© 2026」压成「©2026」。
    if not meta.get("year"):
        out = re.sub(r"(©)\s{2,}", r"\1 ", out)
    left = re.findall(r"__DOC_[A-Z]+__", out)
    if left:
        fail("仍有未替换的占位符：" + ", ".join(sorted(set(left))))

    # ── 结构唯一性断言（防"输出当模板"翻倍）──
    checks = {
        "<main>": out.count("<main>"),
        "<footer>": out.count("<footer>"),
        "</body>": out.count("</body>"),
        '<header class="hero">': out.count('<header class="hero">'),
        MARK: out.count(MARK),
    }
    bad = {k: v for k, v in checks.items() if (k == MARK and v != 0) or (k != MARK and v != 1)}
    if bad:
        fail("结构标记计数异常（疑似骨架被污染）：" + json.dumps(bad, ensure_ascii=False))

    n_sec = len(re.findall(r"<section\b", out))
    n_nav = len(re.findall(r'<a href="#s\d+"', out))
    if sections and n_sec != len(sections):
        fail(f"section 数 {n_sec} ≠ 传入章节数 {len(sections)}")
    if n_nav != n_sec:
        fail(f"目录锚点 {n_nav} 个 ≠ section {n_sec} 个")

    write(a.out, out)
    size = os.path.getsize(a.out)
    print(f"ok  {a.out}")
    print(f"    {size:,} bytes | {out.count(chr(10)) + 1} lines | "
          f"{n_sec} sections | {len(re.findall(r'<svg ', out))} svg | "
          f"{len(re.findall(r'<table', out))} tables")
    print("    下一步：python3 scripts/embed_images.py <out>  （若有位图）")
    print("            python3 scripts/verify_doc.py <out>")


if __name__ == "__main__":
    main()
