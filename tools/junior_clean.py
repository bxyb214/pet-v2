"""初中英语词书释义清洗（只服务 junior_source，不动 PET/KET 共用解析器）。

两本词书的释义里混了大量 OCR 串入的音标、词性残片（如
「［slept-slept睡（眠）」「D:l'rediladv. 已经」「n.［UJ惊讶」），
这里逐段去掉这些碎片，保留能读的中文义项。
"""
from __future__ import annotations

import re

_CJK = re.compile(r"[一-鿿]")

_ANNOT_RE = re.compile(r"[\[［【](?:常?\s*p[l1]\.?|[UC]J?)[\]］】]", re.IGNORECASE)
_OPEN_ANNOT_RE = re.compile(r"[\[［【](?:U|C|常?\s*p[l1]\.?)[A-Za-z0-9.]*[\]］】]?", re.IGNORECASE)
_UKUS_RE = re.compile(r"(?:n|v|adj|adv)\.\s*〈[英美]〉\s*", re.IGNORECASE)
_LATIN_SEMI_RE = re.compile(r"(?<=[一-鿿])\s+[A-Za-z]{3,}[；;]\s*(?=[一-鿿])")
_BRACKET_RE = re.compile(r"[\[［【]([^\]］】]*)[\]］】]")
_LEAD_JUNK_RE = re.compile(
    r"^(?:[\[［【][^一-鿿]*|[A-Za-z][A-Za-z0-9:'’.,/()\[\]［］（）」-]*)[\s，,；;.．:：]*"
)
_POS_HEAD_RE = re.compile(
    r"^(?:n|v|adj|adv|pron|prep|conj|num|int|modal|adi|adr|coni|abbr)\.?\s*", re.IGNORECASE
)
_MID_LATIN_RE = re.compile(
    r"(?<![A-Za-z])(?:[A-Za-z][A-Za-z'’）()]*[.:][A-Za-z.'’]*"
    r"|(?:n|v|adj|adv|pron|prep|conj|num|int|modal|adi|adr|coni)\.?)"
    r"[\s，,。.；;：:\[\]［］【】（）()]*?(?=[一-鿿])",
    re.IGNORECASE,
)
_EDGE_PUNCT = re.compile(r"^[\s；;，,。.、:：」］】]+|[\s；;，,。.、:：」］】\]]+$")

# OCR 常把「的」认成 前 / 钓 / 約；只列能确定的大概率错法，不动「向前 / 之前 / 钓鱼」
CN_FIXES = [
    ("李节", "季节"), ("买验", "实验"), ("洗深", "洗澡"), ("术柴", "木柴"),
    ("电様", "电梯"), ("扶株", "扶梯"), ("光菜", "光荣"), ("挑别", "挑剔"),
    ("副約", "副的"), ("制約", "制的"), ("亲爱钓", "亲爱的"), ("结实钓", "结实的"),
    ("神经性钓", "神经性的"), ("北方钓", "北方的"), ("珍贵钓", "珍贵的"),
    ("特别钓", "特别的"), ("极好前", "极好的"), ("平常前", "平常的"),
    ("暗色前", "暗色的"), ("深色前", "深色的"), ("酷前", "酷的"),
    ("愉快前", "愉快的"), ("孤独前", "孤独的"), ("独自前", "独自的"),
    ("未成熟前", "未成熟的"), ("危急前", "危急的"), ("重要前", "重要的"),
    ("重大前", "重大的"), ("讲究前", "讲究的"), ("内疚前", "内疚的"),
    ("外来前", "外来的"), ("短缺前", "短缺的"),
]


def _separator(m: re.Match[str]) -> str:
    """OCR 词性/音标夹在中文之间时，用分号保住两个义项。"""
    return "；" if m.start() and _CJK.match(m.string[m.start() - 1]) else ""


def _bracket(m: re.Match[str]) -> str:
    """含中文的括号保留（can的过去式）；纯音标/词性标注丢掉。"""
    inner = m.group(1)
    if not re.search(r"[A-Za-z]", inner):
        return m.group(0)
    if not _CJK.search(inner):
        return ""
    return m.group(0)


def clean_definition(cn: str) -> str:
    """清掉 OCR 音标、词性残片与首尾垃圾，保留可读中文释义。"""
    if not cn:
        return ""
    s = _ANNOT_RE.sub("", cn)
    s = _BRACKET_RE.sub(_bracket, s)
    s = _OPEN_ANNOT_RE.sub("", s)
    s = _UKUS_RE.sub(_separator, s)
    s = _LATIN_SEMI_RE.sub("", s)
    while True:
        m = _LEAD_JUNK_RE.match(s)
        if not m:
            break
        frag = m.group(0)
        has_punct = re.search(r"[.:'’，,；;\[\]［］【】（）()」/-]", frag)
        if frag[0] in "［[【" or (len(re.findall(r"[A-Za-z]", frag)) >= 2 and has_punct):
            s = s[m.end():]
        else:
            break
    s = _MID_LATIN_RE.sub(_separator, s)
    s = re.sub(r"(?<=[一-鿿])\s+(?=[一-鿿])", "", s)
    parts = [_clean_segment(p) for p in re.split(r"[；;]", s)]
    out = "；".join(p for p in parts if p and _CJK.search(p))
    for bad, good in CN_FIXES:
        out = out.replace(bad, good)
    return out


def _clean_segment(part: str) -> str:
    s = _POS_HEAD_RE.sub("", _EDGE_PUNCT.sub("", part.strip()))
    s = re.sub(r"\s*；\s*", "；", s)
    m = _LEAD_JUNK_RE.match(s)
    if m and m.group(0)[0] in "［[【":
        s = _EDGE_PUNCT.sub("", s[m.end():])
    return s
