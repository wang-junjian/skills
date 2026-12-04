#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""将 AI 周报 Markdown 转换为排版精良的中文 PDF。

依赖: reportlab (pip install reportlab), 系统自带 STHeiti Medium.ttc / STSong CID 字体。
用法: python md_to_weekly_pdf.py <input.md> <output.pdf>
"""
import re
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem,
    HRFlowable, Table, TableStyle, KeepTogether,
)

# ---------- 字体注册 ----------
# STHeitiM = 黑体(中等粗细, 标题/强调); STSong-Light = 宋体(正文)
pdfmetrics.registerFont(TTFont('STHeitiM', '/System/Library/Fonts/STHeiti Medium.ttc', subfontIndex=0))
pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))

DARK = colors.HexColor('#16243f')
ACCENT = colors.HexColor('#1f6feb')
QUOTE_BG = colors.HexColor('#f1f4f9')
QUOTE_BAR = colors.HexColor('#1f6feb')
META = colors.HexColor('#6b7280')
LINK = colors.HexColor('#1a5fb4')

# ---------- 样式 ----------
body = ParagraphStyle('body', fontName='STSong-Light', fontSize=10, leading=16.5,
                      wordWrap='CJK', spaceAfter=5, alignment=TA_LEFT, leftIndent=14)
h2 = ParagraphStyle('h2', fontName='STHeitiM', fontSize=14.5, leading=20,
                    textColor=DARK, spaceBefore=14, spaceAfter=2, wordWrap='CJK')
h3 = ParagraphStyle('h3', fontName='STHeitiM', fontSize=11, leading=15,
                    textColor=colors.HexColor('#222'), spaceBefore=8, spaceAfter=2, wordWrap='CJK')
cover = ParagraphStyle('cover', fontName='STHeitiM', fontSize=22, leading=28,
                       textColor=DARK, spaceAfter=4, wordWrap='CJK')
meta = ParagraphStyle('meta', fontName='STSong-Light', fontSize=9, leading=13,
                      textColor=META, spaceAfter=2)
quote = ParagraphStyle('quote', fontName='STSong-Light', fontSize=9.3, leading=15,
                       textColor=colors.HexColor('#333'), wordWrap='CJK')
linkstyle = ParagraphStyle('link', fontName='STSong-Light', fontSize=8.6, leading=13,
                           textColor=LINK, wordWrap='CJK', leftIndent=14)
olstyle = ParagraphStyle('ol', parent=body, fontSize=10, leading=16, spaceAfter=3, leftIndent=16)


def inline(text):
    """转义并转换行内标记: **bold**→黑体, [text](url)→链接。
    中文/ASCII 用当前字体，Latin-1 重音字符(如 ñ)回退 Helvetica 以保证字形。"""
    text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    text = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)',
                  lambda m: f'<a href="{m.group(2)}" color="#1a5fb4">{m.group(1)}</a>', text)
    text = re.sub(r'\*\*([^*]+)\*\*', r'<font name="STHeitiM">\1</font>', text)
    # 把连续的非 ASCII 基础、非 CJK 字符(重音/特殊拉丁)交给 Helvetica 渲染
    text = re.sub(r'([^\x00-\x7f\u3400-\u9fff\uF900-\uFAFF\u3000-\u303f\uff00-\uffef]+)',
                  r'<font name="Helvetica">\1</font>', text)
    return text


def make_quote(text):
    p = Paragraph(inline(text), quote)
    t = Table([[p]], colWidths=[None])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), QUOTE_BG),
        ('LINEBEFORE', (0, 0), (0, 0), 2.2, QUOTE_BAR),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    return t


def make_bullets(items, style=body):
    out = []
    for t in items:
        st = linkstyle if '](http' in t else style
        out.append(Paragraph('• ' + inline(t), st))
    return out


def make_ol(items, style=olstyle):
    out = []
    for i, t in enumerate(items):
        out.append(Paragraph(f'{i + 1}. ' + inline(t), style))
    return out


def parse_frontmatter(md):
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n', md, re.S)
    meta_d = {}
    if m:
        for line in m.group(1).splitlines():
            if ':' in line:
                k, v = line.split(':', 1)
                meta_d[k.strip()] = v.strip().strip('"').strip("'")
        body = md[m.end():]
    else:
        body = md
    return meta_d, body


def build_blocks(body):
    lines = body.split('\n')
    blocks = []
    i = 0
    n = len(lines)
    while i < n:
        s = lines[i].strip()
        if s == '---':
            blocks.append(('hr', ''))
            i += 1
            continue
        if s.startswith('## '):
            blocks.append(('h2', s[3:].strip()))
            i += 1
            continue
        if s.startswith('### '):
            blocks.append(('h3', s[4:].strip()))
            i += 1
            continue
        if s.startswith('>'):
            buf = []
            while i < n and lines[i].strip().startswith('>'):
                buf.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append(('quote', ' '.join(buf)))
            continue
        if s.startswith('- '):
            blocks.append(('bullet', s[2:].strip()))
            i += 1
            continue
        if re.match(r'^\d+\.\s', s):
            blocks.append(('olist', re.sub(r'^\d+\.\s', '', s)))
            i += 1
            continue
        if s == '':
            i += 1
            continue
        buf = [s]
        i += 1
        while i < n and lines[i].strip() != '' and not lines[i].strip().startswith(('#', '>', '- ')) \
                and not re.match(r'^\d+\.\s', lines[i].strip()) and lines[i].strip() != '---':
            buf.append(lines[i].strip())
            i += 1
        blocks.append(('para', ' '.join(buf)))
    return blocks


def render(meta_d, blocks):
    story = []
    title = meta_d.get('title', 'AI 周报')
    date = meta_d.get('date', '').split(' ')[0]
    tags = meta_d.get('tags', '').strip('[]').replace(',', ', ')
    story.append(Paragraph(title, cover))
    story.append(Paragraph(f'{date}　|　{tags}', meta))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width='100%', thickness=1.2, color=ACCENT, spaceAfter=8))

    in_refs = False
    buf_ol, buf_bullet = [], []
    def flush_lists():
        nonlocal buf_ol, buf_bullet
        if buf_ol:
            story.extend(make_ol(buf_ol, olstyle))
            buf_ol = []
        if buf_bullet:
            story.extend(make_bullets(buf_bullet))
            buf_bullet = []

    for kind, txt in blocks:
        if kind == 'h2':
            flush_lists()
            in_refs = txt.startswith('参考来源')
            story.append(Paragraph(txt, h2))
            story.append(HRFlowable(width='100%', thickness=0.5,
                                    color=colors.HexColor('#d0d7e2'), spaceAfter=4))
            continue
        if kind == 'h3':
            flush_lists()
            story.append(Paragraph(txt, h3))
            continue
        if kind == 'hr':
            flush_lists()
            story.append(Spacer(1, 2))
            continue
        if kind == 'quote':
            flush_lists()
            story.append(make_quote(txt))
            story.append(Spacer(1, 4))
            continue
        if kind == 'olist':
            buf_ol.append(txt)
            continue
        if kind == 'bullet':
            buf_bullet.append(txt)
            continue
        if kind == 'para':
            flush_lists()
            story.append(Paragraph(inline(txt), body))
            story.append(Spacer(1, 2))
            continue
    flush_lists()
    return story


START_PAGE = 1  # 合并封面时设为 2, 使正文页码从「第 2 页」起算


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont('STHeitiM', 8)
    canvas.setFillColor(META)
    canvas.drawString(2 * cm, 1.1 * cm, 'AI 周报 · 本周 AI 新闻')
    canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f'第 {doc.page + START_PAGE - 1} 页')
    canvas.setStrokeColor(colors.HexColor('#e5e7eb'))
    canvas.line(2 * cm, 1.4 * cm, A4[0] - 2 * cm, 1.4 * cm)
    canvas.restoreState()


def main():
    args = sys.argv[1:]
    start_page = 1
    if '--start-page' in args:
        i = args.index('--start-page')
        start_page = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 2:
        print('用法: python md_to_weekly_pdf.py <input.md> <output.pdf> [--start-page N]')
        sys.exit(1)
    global START_PAGE
    START_PAGE = start_page
    with open(args[0], encoding='utf-8') as f:
        md = f.read()
    meta_d, body = parse_frontmatter(md)
    blocks = build_blocks(body)
    story = render(meta_d, blocks)
    doc = SimpleDocTemplate(
        args[1], pagesize=A4,
        topMargin=1.8 * cm, bottomMargin=1.8 * cm,
        leftMargin=2 * cm, rightMargin=2 * cm,
        title=meta_d.get('title', 'AI 周报'),
        author='AI Weekly',
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f'PDF 生成成功: {args[1]} ({__import__("os").path.getsize(args[1])} bytes)')


if __name__ == '__main__':
    main()
