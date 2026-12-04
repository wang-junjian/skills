"""docx 全量部件遍历与脱敏。

覆盖的部件（这是最关键的一点：敏感信息远不止正文）：
  word/document.xml    正文
  word/header*.xml     页眉
  word/footer*.xml     页脚
  word/comments.xml    批注
  word/footnotes.xml   脚注
  word/endnotes.xml    尾注
  docProps/core.xml    标题 / 作者 / 最后修改人
  docProps/app.xml     公司名等扩展属性

难点：Word 会把一句话按格式切成多个 <w:t>，例如「北辰电力江苏」可能被拆成
三个 run。因此匹配必须在「段落拼接后的文本」上做，再把结果映射回各 run。
修订模式下被删除的原文位于 <w:delText>，它仍然存在文件里，必须一并处理。
"""
from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
CP_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC_NS = "http://purl.org/dc/elements/1.1/"
DCTERMS_NS = "http://purl.org/dc/terms/"
DCMITYPE_NS = "http://purl.org/dc/dcmitype/"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
EXT_PROPS_NS = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"
W14_NS = "http://schemas.microsoft.com/office/word/2010/wordml"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

TEXT_TAGS = ("t", "delText", "instrText")

# 属性里的敏感信息：修订/批注的作者与缩写会被写进这些属性，必须一并处理。
# （文本节点扫描不到属性，这是最容易被忽略的一处泄露面。）
ATTR_LOCALS = ("author", "initials", "userId", "providerId")

TARGET_PARTS = re.compile(
    r"^(?:"
    r"word/(?:document|header\d*|footer\d*|comments|commentsExtended|footnotes|endnotes)\.xml"
    r"|docProps/(?:core|app)\.xml"
    r")$"
)

_PREFIXES = [
    ("w", W_NS),
    ("r", R_NS),
    ("cp", CP_NS),
    ("dc", DC_NS),
    ("dcterms", DCTERMS_NS),
    ("dcmitype", DCMITYPE_NS),
    ("xsi", XSI_NS),
    ("vt", VT_NS),
    ("mc", MC_NS),
    ("w14", W14_NS),
]

for _prefix, _uri in _PREFIXES:
    try:
        ET.register_namespace(_prefix, _uri)
    except (ValueError, AttributeError):
        pass

# docProps/app.xml 使用默认命名空间（无前缀），单独注册，否则会被改写为 ns0: 前缀。
try:
    ET.register_namespace("", EXT_PROPS_NS)
except ValueError:
    pass

_XML_DECL = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


def should_process(part_name):
    return bool(TARGET_PARTS.match(part_name))


def _local(tag):
    if isinstance(tag, str) and "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _text_nodes(el):
    return [n for n in el.iter() if _local(n.tag) in TEXT_TAGS]


def _paragraphs(root):
    return [p for p in root.iter() if _local(p.tag) == "p"]


def _apply_spans(nodes, spans):
    """把 [(start, end, replacement)] 映射回被拆散的多个 run。"""
    for s, e, rep in sorted(spans, key=lambda x: -x[0]):
        offsets = []
        pos = 0
        for n in nodes:
            t = n.text or ""
            offsets.append((pos, pos + len(t), n))
            pos += len(t)

        touched = [(i, o) for i, o in enumerate(offsets) if o[1] > s and o[0] < e]
        if not touched:
            continue
        first_i = touched[0][0]
        last_i = touched[-1][0]

        for i, o in touched:
            t = o[2].text or ""
            ls = max(s, o[0]) - o[0]
            le = min(e, o[1]) - o[0]
            if i == first_i and i == last_i:
                new_text = t[:ls] + rep + t[le:]
            elif i == first_i:
                new_text = t[:ls] + rep
            elif i == last_i:
                new_text = t[le:]
            else:
                new_text = ""
            o[2].text = new_text


def _rewrite_container(container, transform, seen):
    nodes = _text_nodes(container)
    nodes = [n for n in nodes if n.text]
    if not nodes:
        return 0
    seen.update(id(n) for n in nodes)
    full = "".join(n.text or "" for n in nodes)
    if not full.strip():
        return 0
    _new_text, spans = transform(full)
    if not spans:
        return 0
    _apply_spans(nodes, spans)
    return len(spans)


def transform_part(xml_bytes, transform):
    """对单个 XML 部件做脱敏，返回 (新字节, 命中数)。"""
    root = ET.fromstring(xml_bytes)
    total = 0
    seen = set()

    for p in _paragraphs(root):
        total += _rewrite_container(p, transform, seen)

    for el in root.iter():
        if id(el) in seen:
            continue
        if el.text and el.text.strip():
            _new, spans = transform(el.text)
            if spans:
                el.text = _new
                total += len(spans)

    total += _rewrite_attributes(root, transform)

    if total == 0:
        return xml_bytes, 0

    data = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
    data = data.replace(b"<?xml version='1.0' encoding='UTF-8'?>", _XML_DECL)
    return data, total


def _rewrite_attributes(root, transform):
    """脱敏 XML 属性值，例如 <w:del w:author="李四">。"""
    count = 0
    for el in root.iter():
        if not el.attrib:
            continue
        for key in list(el.attrib.keys()):
            if _local(key) not in ATTR_LOCALS:
                continue
            value = el.attrib.get(key) or ""
            if not value.strip():
                continue
            new_value, spans = transform(value)
            if spans:
                el.attrib[key] = new_value
                count += len(spans)
    return count


def process_docx(in_path, out_path, transform):
    """遍历 zip 全部部件做脱敏，未修改的部件原样保留。"""
    stats = {"parts": [], "hits": 0}
    with zipfile.ZipFile(in_path, "r") as zin:
        infos = zin.infolist()
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in infos:
                data = zin.read(info.filename)
                if should_process(info.filename):
                    data, count = transform_part(data, transform)
                    if count:
                        stats["parts"].append((info.filename, count))
                        stats["hits"] += count
                zout.writestr(info, data)
    return stats


def iter_part_text(in_path):
    """产出 (部件名, 文本)，用于出口校验。"""
    with zipfile.ZipFile(in_path, "r") as z:
        for name in z.namelist():
            if not should_process(name):
                continue
            try:
                root = ET.fromstring(z.read(name))
            except ET.ParseError:
                continue
            chunks = []
            for el in root.iter():
                if el.text and el.text.strip():
                    chunks.append(el.text)
                if el.tail and el.tail.strip():
                    chunks.append(el.tail)
            if chunks:
                yield name, "\n".join(chunks)


def declared_parts(in_path):
    """列出文档中实际存在的可处理部件，用于向用户说明覆盖范围。"""
    with zipfile.ZipFile(in_path, "r") as z:
        return [n for n in z.namelist() if should_process(n)]
