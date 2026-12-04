#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「本周 AI 新闻」周报封面页(首页), 与正文 PDF 共用配色与字体。

依赖: reportlab, 系统自带 STHeiti Medium.ttc / STSong CID 字体。
用法: python make_weekly_cover.py <output.pdf> \
        --title "本周 AI 新闻" \
        --org "示例研究中心" \
        --team "示例作者 · 示例编辑" \
        --date "2026 年 8 月 30 日" \
        --period "2026.08.24 – 2026.08.30"
"""
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

# ---------- 字体 ----------
pdfmetrics.registerFont(TTFont('STHeitiM', '/System/Library/Fonts/STHeiti Medium.ttc', subfontIndex=0))
pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))

# ---------- 配色 (与 md_to_weekly_pdf.py 保持一致) ----------
DARK = colors.HexColor('#16243f')
ACCENT = colors.HexColor('#1f6feb')
META = colors.HexColor('#6b7280')
RULE = colors.HexColor('#e5e7eb')


def draw_centered(c, y, text, font, size, color):
    """在页面水平中线绘制居中文字。"""
    c.setFont(font, size)
    c.setFillColor(color)
    c.drawCentredString(A4[0] / 2.0, y, text)


def make_cover(out_pdf, title, org, team, date_str, period):
    # STSong-Light CID 对 en dash (U+2013) 渲染不佳，统一换成 em dash (U+2014)
    period = period.replace('\u2013', '\u2014')
    c = canvas.Canvas(out_pdf, pagesize=A4)
    W = A4[0]

    # ----- 顶部标识 + 蓝色横线 -----
    c.setFont('STHeitiM', 9)
    c.setFillColor(META)
    c.drawString(2 * cm, 800, '开源 AI 生态研究中心　·　AI 周报')

    c.setStrokeColor(ACCENT)
    c.setLineWidth(1.5)
    c.line(2 * cm, 788, W - 2 * cm, 788)

    # ----- 主标题 -----
    draw_centered(c, 512, title, 'STHeitiM', 40, DARK)

    # 标题下方短蓝线
    line_w = 96
    c.setStrokeColor(ACCENT)
    c.setLineWidth(2.5)
    c.line(W / 2 - line_w / 2, 494, W / 2 + line_w / 2, 494)

    # ----- 署名机构 -----
    draw_centered(c, 452, org, 'STHeitiM', 17, DARK)

    # 细分隔线
    div_w = 150
    c.setStrokeColor(RULE)
    c.setLineWidth(1)
    c.line(W / 2 - div_w / 2, 428, W / 2 + div_w / 2, 428)

    # ----- 元信息块 -----
    draw_centered(c, 396, f'团队成员：{team}', 'STHeitiM', 13, DARK)
    draw_centered(c, 370, f'日期：{date_str}', 'STSong-Light', 13, DARK)
    draw_centered(c, 344, f'本期：{period}', 'STSong-Light', 11, META)

    # ----- 页脚 (与正文一致) -----
    c.setFont('STHeitiM', 8)
    c.setFillColor(META)
    c.drawString(2 * cm, 1.1 * cm, 'AI 周报 · 本周 AI 新闻')
    c.drawRightString(W - 2 * cm, 1.1 * cm, '第 1 页')
    c.setStrokeColor(RULE)
    c.setLineWidth(0.8)
    c.line(2 * cm, 1.4 * cm, W - 2 * cm, 1.4 * cm)

    c.showPage()
    c.save()
    print(f'封面生成成功: {out_pdf} ({__import__("os").path.getsize(out_pdf)} bytes)')


def main():
    # 极简参数解析
    argv = sys.argv[1:]
    out = argv[0] if argv and not argv[0].startswith('--') else 'cover.pdf'
    opts = {
        'title': '本周 AI 新闻',
        'org': '示例研究中心',
        'team': '示例作者 · 示例编辑',
        'date': '2026 年 8 月 30 日',
        'period': '2026.08.24 — 2026.08.30',
    }
    i = 1 if argv and argv[0].startswith('--') else 0
    while i < len(argv):
        a = argv[i]
        if a == '--title':
            opts['title'] = argv[i + 1]; i += 2
        elif a == '--org':
            opts['org'] = argv[i + 1]; i += 2
        elif a == '--team':
            opts['team'] = argv[i + 1]; i += 2
        elif a == '--date':
            opts['date'] = argv[i + 1]; i += 2
        elif a == '--period':
            opts['period'] = argv[i + 1]; i += 2
        elif a.startswith('--') is False and i == 0:
            out = a; i += 1
        else:
            i += 1
    make_cover(out, opts['title'], opts['org'], opts['team'], opts['date'], opts['period'])


if __name__ == '__main__':
    main()
