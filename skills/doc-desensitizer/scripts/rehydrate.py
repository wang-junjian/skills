"""反脱敏：把占位符还原为原值。

只应在本地执行。映射表是唯一的还原凭据，如果把 rehydrate 暴露给智能体，
等于把钥匙交出去 —— 这个技能刻意不提供任何对外接口。

容错：模型经常会把 [[ORG_01]] 改写成 【ORG 1】/ ORG-01 / [org01]，
下面的正则把这些变体一并吃掉，避免还原遗漏。
"""
from __future__ import annotations

import re

from common import apply_spans

_OPEN_SET = r"[\[\u3010\u3008\u300a]"       # [ 【 〈 《
_CLOSE_SET = r"[\]\u3011\u3009\u300b]"     # ] 】 〉 》
_NOT_CLOSE = r"[^\]\u3011\u3009\u300b]"

# 类型名允许内部下划线（如 MY_TYPE），但不允许以下划线结尾 ——
# 否则 ORG_01 会把 'ORG_' 整个吃成类型名。
_TYPE = r"(?P<type>[A-Za-z]+(?:_[A-Za-z]+)*)"
# 分隔符允许缺失（模型常写成 【org1】）或写成 - / 空格 / 全角破折号
_SEP = r"[-_\u2014\uFF0D\s]*"
# 分档后缀，容忍 md 转义产生的反斜杠
_BAND = r"(?:\\?\|\s*" + _NOT_CLOSE + r"*)?"

PLACEHOLDER_RE = re.compile(
    _OPEN_SET + r"{1,2}\s*" + _TYPE + _SEP + r"0*(?P<num>\d{1,4})\s*" + _BAND + r"\s*" + _CLOSE_SET + r"{1,2}"
)


def build_transform(session):
    """构造符合 transform(text) -> (new_text, spans) 契约的函数。"""

    def transform(text):
        spans = []
        for m in PLACEHOLDER_RE.finditer(text):
            etype = m.group("type").upper()
            num = int(m.group("num"))
            rec = session.lookup(etype, num)
            if rec is None:
                continue
            spans.append((m.start(), m.end(), rec["value"]))
        if not spans:
            return text, []
        return apply_spans(text, spans), spans

    return transform


def find_unresolved(text, session=None):
    """还原后仍残留的占位符。这些要么映射表里没有，要么写法太离谱没匹配上。"""
    out = []
    for m in PLACEHOLDER_RE.finditer(text):
        if session is not None and session.lookup(m.group("type").upper(), int(m.group("num"))) is not None:
            continue
        out.append(m.group(0))
    return out
