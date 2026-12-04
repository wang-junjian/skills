#!/usr/bin/env python3
"""交付前自检 ai_daily_YYYY-MM-DD.html。

用法:
    python3 verify_cards.py /abs/path/ai_daily_2026-12-04.html
    python3 verify_cards.py file.html --strict      # 把 warn 也当失败

纯标准库、零依赖、只读本地文件，不做任何上传或网络请求。

检查三件事：
1. 结构 —— 类别与卡片能否被正确切分，字段是否齐全；
2. 质量 —— 单类是否超 6 张、标题/摘要长度、重复链接与重复标题、页脚计数；
3. 离线 —— 是否引用了任何外部资源（图片、脚本、CDN 字体），破坏离线可用。

退出码: 0 通过 / 1 有未通过项 / 2 文件问题
"""

import argparse
import os
import re
import sys
from html.parser import HTMLParser

MAX_PER_CAT = 6
PLACEHOLDER_RE = re.compile(r"__[A-Z_]+__")
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}
EXTERNAL_RESOURCE_TAGS = {"img", "script", "iframe", "video", "audio", "object", "embed", "link"}
URL_RE = re.compile(r"url\(\s*['\"]?(https?:)?//", re.I)
IMPORT_RE = re.compile(r"@import", re.I)

errors = []
warnings = []


def err(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


class Node:
    __slots__ = ("tag", "attrs", "children", "line")

    def __init__(self, tag, attrs=None, line=0):
        self.tag = tag
        self.attrs = dict(attrs or {})
        self.children = []
        self.line = line

    @property
    def classes(self):
        return self.attrs.get("class", "").split()

    def has(self, name):
        return name in self.classes


class Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root")
        self.stack = [self.root]
        self.all_nodes = []

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.getpos()[0])
        self.stack[-1].children.append(node)
        self.all_nodes.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, attrs, self.getpos()[0])
        self.stack[-1].children.append(node)
        self.all_nodes.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def walk(node):
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from walk(child)


def node_text(node):
    if node is None:
        return ""
    parts = []
    for child in node.children:
        parts.append(child if isinstance(child, str) else node_text(child))
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def find_class(node, name):
    for item in walk(node):
        if item.has(name):
            return item
    return None


def find_all_class(node, name):
    return [item for item in walk(node) if item.has(name)]


def text_of(node, name):
    return node_text(find_class(node, name))


def check_offline(builder):
    """任何外部资源引用都会让文件在断网时变样。"""
    for node in builder.all_nodes:
        if node.tag in EXTERNAL_RESOURCE_TAGS:
            if node.tag == "link":
                href = (node.attrs.get("href") or "").strip()
                rel = (node.attrs.get("rel") or "").lower()
                if href and "stylesheet" in rel:
                    err("第 %d 行引用外部样式: %s（须内联，保证离线可用）" % (node.line, href))
                continue
            err("第 %d 行出现 <%s>，本设计要求零图片零脚本" % (node.line, node.tag))
        src = (node.attrs.get("src") or "").strip()
        if src and not src.startswith("data:"):
            err("第 %d 行 <%s src=...> 引用外部资源: %s" % (node.line, node.tag, src))
        if node.tag == "style":
            css = node_text(node)
            if URL_RE.search(css):
                err("第 %d 行 <style> 内引用了远程资源（url(...)），会破坏离线可用" % node.line)
            if IMPORT_RE.search(css):
                err("第 %d 行 <style> 内出现 @import，会破坏离线可用" % node.line)
        style = node.attrs.get("style") or ""
        if URL_RE.search(style):
            err("第 %d 行内联样式中引用远程资源" % node.line)


def parse(source):
    builder = Builder()
    builder.feed(source)
    builder.close()

    root = builder.root
    cats = []
    for section in find_all_class(root, "cat"):
        color = ""
        m = re.search(r"--c\s*:\s*(#[0-9a-fA-F]{3,8})", section.attrs.get("style") or "")
        if m:
            color = m.group(1)
        cards = []
        for card in find_all_class(section, "card"):
            headline_node = find_class(card, "headline")
            cards.append({
                "url": (card.attrs.get("href") or "").strip(),
                "tag": text_of(card, "tag"),
                "src": text_of(card, "src"),
                "headline": node_text(headline_node),
                "ems": [node_text(e) for e in find_all_class(headline_node, "em")] if headline_node else [],
                "one": text_of(card, "one"),
                "hnum": text_of(card, "hnum"),
                "hlab": text_of(card, "hlab"),
            })
        cats.append({
            "name": text_of(section, "cat-title"),
            "color": color,
            "sub": text_of(section, "cat-sub"),
            "count": text_of(section, "cat-count"),
            "cards": cards,
        })

    date_line = text_of(root, "date")
    weekday = ""
    for piece in date_line.split("·"):
        if "周" in piece or "星期" in piece:
            weekday = piece.strip()
            break

    footer_node = next((n for n in walk(root) if n.tag == "footer"), None)
    footer = node_text(footer_node)
    fm = re.search(r"(\d+)\s*类\s*[·・]\s*(\d+)\s*条", footer)

    return {
        "title": node_text(next((n for n in walk(root) if n.tag == "h1"), None)),
        "date_line": date_line,
        "weekday": weekday,
        "cats": cats,
        "footer": footer,
        "declared_cats": int(fm.group(1)) if fm else None,
        "declared_total": int(fm.group(2)) if fm else None,
    }, builder


def check(doc):
    cats = doc["cats"]
    if not cats:
        err("解析到 0 个类别（section.cat 不存在），页面结构不成立")
        return cats, 0

    seen_urls = {}
    seen_titles = {}
    total = 0

    for cat in cats:
        name = cat["name"] or "(未命名类别)"
        cards = cat["cards"]
        total += len(cards)

        if not cat["name"]:
            err("有类别缺少 .cat-title 文本")
        if not cat["color"]:
            warn("类别「%s」缺少 style=\"--c:#hex\" 配色，标题会失去类别色" % name)
        if not cards:
            err("类别「%s」下没有卡片" % name)
        if len(cards) > MAX_PER_CAT:
            err("类别「%s」有 %d 张卡片，超过上限 %d" % (name, len(cards), MAX_PER_CAT))
        declared = re.search(r"(\d+)", cat["count"] or "")
        if declared and int(declared.group(1)) != len(cards):
            err("类别「%s」标注 %s 条，实际 %d 张" % (name, declared.group(1), len(cards)))

        for i, card in enumerate(cards, 1):
            where = "「%s」第 %d 张" % (name, i)

            url = card["url"]
            if not url:
                err("%s 缺少 href，无法单击打开原文" % where)
            elif not url.startswith(("http://", "https://")):
                err("%s href 不是 http(s): %s" % (where, url))
            else:
                if url in seen_urls:
                    err("%s 与 %s 指向同一链接（重复新闻）" % (where, seen_urls[url]))
                seen_urls[url] = where

            headline = card["headline"]
            if not headline:
                err("%s 缺少 .headline 标题" % where)
            else:
                if len(headline) < 6:
                    warn("%s 标题过短（%d 字）: %s" % (where, len(headline), headline))
                elif len(headline) > 40:
                    warn("%s 标题偏长（%d 字），卡片会被撑高: %s" % (where, len(headline), headline))
                key = re.sub(r"\s+", "", headline)
                if key in seen_titles:
                    err("%s 标题与 %s 重复" % (where, seen_titles[key]))
                seen_titles[key] = where
                if not card["ems"]:
                    warn("%s 标题没有 <em class=\"em\"> 强调词: %s" % (where, headline))

            one = card["one"]
            if not one:
                err("%s 缺少 .one 摘要段" % where)
            elif len(one) < 40:
                warn("%s 摘要过短（%d 字），信息量不足: %s" % (where, len(one), headline))
            elif len(one) > 260:
                warn("%s 摘要偏长（%d 字），违背「浓缩」原则: %s" % (where, len(one), headline))

            if not card["hnum"]:
                warn("%s 缺少 .hnum 关键数字（检查是否误写成 class=\"hnum.txt\"）: %s"
                     % (where, headline))
            if not card["hlab"]:
                warn("%s 缺少 .hlab 数字说明: %s" % (where, headline))
            if not card["src"]:
                warn("%s 缺少 .src 来源: %s" % (where, headline))
            if not card["tag"]:
                warn("%s 缺少 .tag 标签: %s" % (where, headline))

    if doc["declared_total"] is None:
        warn("页脚未找到「N 类 · M 条」统计")
    else:
        if doc["declared_total"] != total:
            err("页脚声明 %d 条，实际 %d 条（必须一致）" % (doc["declared_total"], total))
        if doc["declared_cats"] != len(cats):
            err("页脚声明 %d 类，实际 %d 类" % (doc["declared_cats"], len(cats)))

    if not doc["date_line"]:
        warn("缺少 .date 日期行")
    elif not doc["weekday"]:
        warn("日期行里没有星期（周X），建议补上")

    return cats, total


def main():
    ap = argparse.ArgumentParser(description="交付前自检每日 AI 新闻 HTML")
    ap.add_argument("file", help="ai_daily_YYYY-MM-DD.html 路径")
    ap.add_argument("--strict", action="store_true", help="warn 也视为失败")
    args = ap.parse_args()

    path = os.path.abspath(os.path.expanduser(args.file))
    if not os.path.isfile(path):
        print("[error] 文件不存在: %s" % path, file=sys.stderr)
        return 2

    with open(path, encoding="utf-8") as fh:
        source = fh.read()

    if PLACEHOLDER_RE.search(source):
        leftover = sorted(set(PLACEHOLDER_RE.findall(source)))
        err("残留占位符未替换: %s" % ", ".join(leftover))

    doc, builder = parse(source)
    check_offline(builder)
    cats, total = check(doc)

    m = re.search(r"(\d{4}-\d{2}-\d{2})", os.path.basename(path))
    if not m:
        warn("文件名缺少 YYYY-MM-DD 日期")

    print("=" * 58)
    print("文件: %s  (%.1f KB)" % (os.path.basename(path), len(source.encode("utf-8")) / 1024))
    print("标题: %s" % (doc["title"] or "(缺失)"))
    print("日期: %s" % (doc["date_line"] or "(缺失)"))
    for cat in cats:
        print("  - %-10s %d 条  %s" % (cat["name"], len(cat["cards"]), cat["color"] or "(无配色)"))
    print("合计: %d 类 · %d 条" % (len(cats), total))
    print("=" * 58)

    for w in warnings:
        print("[warn] %s" % w)
    for e in errors:
        print("[error] %s" % e)

    failed = bool(errors) or (args.strict and bool(warnings))
    if failed:
        print("\n✗ 未通过（%d 个错误 / %d 个警告）" % (len(errors), len(warnings)))
        return 1
    print("\n✓ 通过（%d 个警告）" % len(warnings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
