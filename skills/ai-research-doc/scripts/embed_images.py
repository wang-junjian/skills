#!/usr/bin/env python3
"""
embed_images.py —— 把文档里的相对路径 <img> 转成 base64 data URI（保证单文件、离线可用）

用法：
  python3 embed_images.py doc.html            # 转换并写回
  python3 embed_images.py doc.html --check    # 只报告，不写
  python3 embed_images.py doc.html --max-kb 300

规则：
  - 只处理 <img src="相对路径">；已是 data: URI 的跳过
  - http(s):// 外链图片不动，但会报告（verify_doc.py 会把它判为不通过）
  - 单张超过 --max-kb（默认 300KB）时报警告并跳过，提示先压缩
  - 找不到文件时报警告并跳过，不静默删除

零依赖：只用标准库。
"""
import argparse
import base64
import mimetypes
import os
import re
import sys

IMG_RE = re.compile(r'(<img\b[^>]*?\bsrc=")([^"]+)(")', re.I)


def main():
    ap = argparse.ArgumentParser(description="相对路径图片 → base64 内嵌")
    ap.add_argument("path")
    ap.add_argument("--check", action="store_true", help="只报告不写回")
    ap.add_argument("--max-kb", type=int, default=300)
    a = ap.parse_args()

    if not os.path.exists(a.path):
        sys.exit(f"error: 找不到 {a.path}")

    src = open(a.path, encoding="utf-8").read()
    docdir = os.path.dirname(os.path.abspath(a.path))
    max_bytes = a.max_kb * 1024

    converted = skipped = warned = 0
    report = []

    def repl(m):
        nonlocal converted, skipped, warned
        pre, url, post = m.group(1), m.group(2), m.group(3)
        if url.startswith("data:"):
            skipped += 1
            return m.group(0)
        if re.match(r"^[a-z]+://", url, re.I):
            report.append(f"  ⚠ 外链图片（verify 会判不通过，请先下载到本地）：{url}")
            warned += 1
            return m.group(0)
        p = url if os.path.isabs(url) else os.path.join(docdir, url)
        if not os.path.exists(p):
            report.append(f"  ⚠ 找不到文件，保留原样：{url}")
            warned += 1
            return m.group(0)
        size = os.path.getsize(p)
        if size > max_bytes:
            report.append(f"  ⚠ 超过 {a.max_kb}KB（{size/1024:.0f}KB），未内嵌，请先压缩：{url}")
            warned += 1
            return m.group(0)
        mime = mimetypes.guess_type(p)[0] or "image/png"
        with open(p, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        report.append(f"  ✓ {url} → data:{mime}（{size/1024:.1f}KB）")
        converted += 1
        return f'{pre}data:{mime};base64,{b64}{post}'

    out = IMG_RE.sub(repl, src)

    print(f"file: {a.path}")
    for line in report:
        print(line)
    print(f"\n转换 {converted} 张 | 已内嵌跳过 {skipped} 张 | 警告 {warned} 条")
    print(f"体积：{len(src):,} → {len(out):,} bytes（+{len(out)-len(src):,}）")

    if a.check:
        print("--check：未写回")
        return
    if out != src:
        with open(a.path, "w", encoding="utf-8") as f:
            f.write(out)
        print(f"已写回 {a.path}")
    else:
        print("无改动")


if __name__ == "__main__":
    main()
