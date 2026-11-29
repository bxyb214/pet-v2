"""教材词书 / 词库解析的共用工具（build_data.py、build_wordlib.py 使用）。

处理三件事：

1. 单词规范化，以及「是否短语」判断（总库只收单词，不收含空格的短语）；
2. 教材 ``pos_meaning``（如「n 能力」「prep 关于 adv 大约」）拆成词性 + 中文释义；
3. 教材例句中英拆分、音标格式统一，以及 PET 核心词书的去重加载。

教材源多为 OCR 结果，清理只做**保守截断**（练习页、动词变形、串入音标），
无法确定时保留原文；是否覆盖现有释义由调用方决定。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

# 词性缩写；含教材 OCR 常见变体（adi/adji→adj、adr→adv、coni→conj）
_POS = r"(?:n|v|vt|vi|adj|adv|prep|conj|pron|det|num|art|int|aux|modal|phr|abbr)"
_POS_ALIAS = r"(?:adi|adji|adr|coni)"
_POS_ANY = rf"(?:{_POS}|{_POS_ALIAS})"
_POS_ALIASES = {"adi": "adj", "adji": "adj", "adr": "adv", "coni": "conj"}

# 词性标记：可带斜杠组合（n/v、pron/det），OCR 里偶见 adi./pron. 这种点号
_POS_TOKEN = re.compile(
    rf"(?<![A-Za-z/])({_POS_ANY}(?:\s*\.?\s*/\s*{_POS_ANY})*)\.?(?=\s|[一-鿿（(\[]|$)",
    re.IGNORECASE,
)

_CJK_RE = re.compile(r"[　-〿㐀-䶿一-鿿豈-﫿＀-￯]")
_CJK_CHAR = re.compile(r"[一-鿿]")
# 教材把下一页练习串进了释义：Exercise 01 / 一、 / 二、…
_EXERCISE_RE = re.compile(r"(?:Exercise|EXERCISE)\s*\d*|[一二三四五六七八九十]、")
# 动词变形 / 比较级尾巴：过 met、现 revising、比 funnier最 funniest
_FORM_TAIL_RE = re.compile(r"\s*(?:过|现|比|最)\s+[A-Za-z]")
# 串入下一个词条的音标（只认带 IPA 字符的方括号，保留 [pl.] / [常用pl.]）
_IPA_BRACKET_RE = re.compile(r"\[[^\]]*[əɪʊɔɑːˈˌæʌθðʃʒŋ][^\]]*\]")
# 动词变形括号（［sat-sat, sitting］）；保留 [pl.] 这类词法标注
_FORM_BRACKET_RE = re.compile(
    r"[［\[]\s*(?!pl\.?\s*[\]］」])[A-Za-z][A-Za-z,.;:/\s-]*?[\]］」]"
)
# 释义前粘连的 OCR 垃圾（Temptiladi空的、brlln. ［U,C食用油）；两个字母以内的 kg / TV 不动
_LEADING_LATIN_RE = re.compile(
    r"^[A-Za-z][A-Za-z.'’\s-]{3,}(?:[［\[]?[A-Za-z,;\s/-]*[\]］]?)?\s*(?=[一-鿿])"
)
# 词形括号只丢了右括号（［ate-eatenj吃）；按结尾的 j / ］ 截掉
_LEADING_FORM_RE = re.compile(r"^[［\[]?[A-Za-z][A-Za-z,./' -]*[jJ］\]]\s*")
# 紧贴中文的英文尾巴（如 药方present）
_TRAILING_LATIN_RE = re.compile(r"(?<=[一-鿿])[A-Za-z]{3,}$")
_LATIN_WORD_RE = re.compile(r"[A-Za-z]{3,}")
# 「室友rubbish bin垃圾桶」：分类词表把相邻词条串在一起，英文两侧都紧贴中文
_GLUED_EN_RE = re.compile(r"[一-鿿][A-Za-z][A-Za-z'’./()& -]*[\s（(]*[一-鿿]")
_EDGE_PUNCT_RE = re.compile(r"^[\s；;，,。.;]+|[\s；;，,。.;]+$")


def _trim_edges(value: str) -> str:
    return _EDGE_PUNCT_RE.sub("", value)


def _trim_trailing_en(cn: str) -> str:
    """去掉紧贴中文结尾的英文碎片（phone number / grand(d)ad），保留括号缩写。"""
    last = -1
    for i, ch in enumerate(cn):
        if _CJK_CHAR.match(ch):
            last = i
    if last < 0:
        return cn
    suffix = cn[last + 1 :]
    if not suffix or suffix.startswith(("（", "(")):
        return cn
    first = re.search(r"[A-Za-z]", suffix)
    if first is None or not re.search(r"[A-Za-z]{3,}", suffix[first.start() :]):
        return cn
    return cn[: last + 1 + first.start()]


def text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def norm_word(value: Any) -> str:
    """词条去重键：去首尾空格、连续空白归一、弯引号归一、转小写。"""
    s = text(value).replace("’", "'").replace("‘", "'")
    return s.lower()


# 同义库源数据把「英文 中文」混排在一个字段里（如「wonderful restaurant 绝佳餐厅」）。
# split_en_cn 按首个中文字符拆开，产出纯英文字段给题面/选项，纯中文字段给释义。
_CN_UNIT_PREFIXES = (
    "岁", "米", "世纪", "分钟", "小时", "公里", "公斤", "元", "块", "英镑", "美元",
    "年", "月", "日", "天", "个", "名", "位", "次", "倍", "折", "层", "楼",
    "号", "页", "题", "课", "班", "组", "级",
)
# 这些词虽然以「年/月/日…」开头，但不是量词，末尾数字应留在英文里
_CN_UNIT_EXCLUDE = ("年龄", "年纪", "年代", "年度", "年级", "日常", "日期", "日子")
_TRAILING_NUM_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*$")


def split_en_cn(value: str | None) -> tuple[str, str]:
    s = (value or "").strip()
    if not s:
        return "", ""
    m = _CJK_RE.search(s)
    if not m:
        return s, ""
    raw_en, tail = s[: m.start()], s[m.start() :]
    num = _TRAILING_NUM_RE.search(raw_en)
    if num:
        token = num.group(1)
        starts_unit = tail.startswith(_CN_UNIT_PREFIXES)
        excluded = tail.startswith(_CN_UNIT_EXCLUDE)
        # 中文里已重复出现同一数字（如「members aged 12-18 年龄在 12-18 岁…」），
        # 说明末尾数字属于英文，不能挪走
        duplicated = re.search(rf"(?<!\d){re.escape(token)}(?!\d)", tail) is not None
        if starts_unit and not excluded and not duplicated:
            tail = num.group(0) + tail
            raw_en = raw_en[: num.start()]
    return raw_en.strip(), tail.strip()


def is_single_word(value: Any) -> bool:
    """总库只收单词：不含空白、至少含一个英文字母。"""
    s = text(value)
    return bool(s) and not re.search(r"\s", s) and re.search(r"[A-Za-z]", s) is not None


def _norm_pos(token: str) -> str:
    parts = [p.strip().strip(".").lower() for p in re.split(r"\s*/\s*", token)]
    out: list[str] = []
    for part in parts:
        part = _POS_ALIASES.get(part, part)
        if part and part not in out:
            out.append(part)
    return "/".join(out)


def _cut_tail(raw: str) -> str:
    """截掉教材里串入的练习、变形与下一词条音标。"""
    s = text(raw)
    s = _FORM_BRACKET_RE.sub("", s)
    for pattern in (_EXERCISE_RE, _FORM_TAIL_RE, _IPA_BRACKET_RE):
        m = pattern.search(s)
        if m:
            s = s[: m.start()]
    return s.strip()


def _drop_noise_segments(segments: list[str]) -> list[str]:
    """丢掉前后纯英文碎片（音标/词形残留），但保留 kg、pl 这类短缩写。"""
    out = [_trim_edges(p) for p in segments]
    out = [p for p in out if p]
    while out and not _CJK_CHAR.search(out[0]) and len(out[0]) >= 3:
        out.pop(0)
    while out and not _CJK_CHAR.search(out[-1]) and len(out[-1]) >= 3:
        out.pop()
    deduped: list[str] = []
    for part in out:
        if part not in deduped:
            deduped.append(part)
    return deduped


def parse_pos_meaning(raw: Any) -> tuple[str, str]:
    """把「n 能力」「prep 关于 adv 大约」拆成 (词性, 中文释义)。"""
    s = _cut_tail(raw)
    if not s:
        return "", ""
    parts: list[str] = []
    poss: list[str] = []
    last = 0
    for m in _POS_TOKEN.finditer(s):
        parts.append(s[last : m.start()])
        for pos in _norm_pos(m.group(1)).split("/"):
            if pos and pos not in poss:
                poss.append(pos)
        last = m.end()
    parts.append(s[last:])
    cn = "；".join(_drop_noise_segments(parts))
    cn = _LEADING_LATIN_RE.sub("", cn)
    cn = _LEADING_FORM_RE.sub("", cn)
    cn = _TRAILING_LATIN_RE.sub("", cn)
    cn = _trim_trailing_en(cn)
    # 分类词表把相邻词条串在一起：保留粘连英文前的中文释义
    glued = _GLUED_EN_RE.search(cn)
    if glued:
        cn = cn[: glued.start() + 1]
    cn = _trim_edges(cn)
    return "/".join(poss), cn


def definition_is_clean(cn: str) -> bool:
    """保守判断一条释义是否可用；可疑时宁可保留原词库释义。"""
    if not cn:
        return False
    if len(cn) > 80:
        return False
    if _EXERCISE_RE.search(cn):
        return False
    # 形如「Temptiladi空的」：英文粘在中文释义前
    if re.match(r"^[A-Za-z]{4,}[一-鿿]", cn):
        return False
    if _GLUED_EN_RE.search(cn):
        return False
    words = _LATIN_WORD_RE.findall(cn)
    if len(words) >= 3:
        return False
    return not any(len(w) >= 12 for w in words)


def normalize_phonetic(raw: Any) -> str:
    """音标统一成 /.../。

    教材里偶有两条音标串在一起（``[əˈraɪv] [ɑːt]``），只取第一段；
    已是斜杠或无法识别时按同样规则取第一段。
    """
    s = text(raw)
    if not s:
        return ""
    parts = [p.strip() for p in re.split(r"[\[\]/［］]", s) if p.strip()]
    core = parts[0] if parts else ""
    if not core:
        return ""
    return f"/{core}/"


def split_example(raw: Any, word: str = "") -> tuple[str, str]:
    """拆分英文例句 / 中文翻译。

    部分教材在例句前重复词条与释义（如 ``psychologyn. 心理学 He…``），
    这里先去掉这段前缀，再按首个中文字符拆分。
    """
    s = text(raw)
    if not s:
        return "", ""
    if word:
        stem = re.escape(norm_word(word))
        prefix = re.match(
            rf"^{stem}\s*[A-Za-z.]{{0,8}}\s*[一-鿿][^A-Za-z]*?(?=[A-Z][A-Za-z])",
            s,
            re.IGNORECASE,
        )
        if prefix:
            s = s[prefix.end() :]
    m = _CJK_RE.search(s)
    if not m:
        return s, ""
    return s[: m.start()].strip(" ,，;；:："), s[m.start() :].strip()


def load_pet_book(path: Path | str) -> dict[str, dict[str, Any]]:
    """加载 PET 核心词书，按词去重。

    同词多条（classified / detail）时优先 detail；其余条目只补空字段。
    返回的条目额外带 ``_pos/_cn/_definition_clean/_phonetic/_example/_example_cn``。
    """
    p = Path(path)
    if not p.exists():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    groups: dict[str, list[dict[str, Any]]] = {}
    for entry in data.get("entries") or []:
        key = norm_word(entry.get("word"))
        if not key or not is_single_word(key):
            continue
        groups.setdefault(key, []).append(entry)

    def filled(item: dict[str, Any]) -> int:
        return sum(1 for v in item.values() if v not in (None, "", []))

    book: dict[str, dict[str, Any]] = {}
    for key, items in groups.items():
        details = [item for item in items if item.get("zone") == "detail"]
        base = dict(max(details or items, key=filled))
        for item in items:
            for field, value in item.items():
                if value not in (None, "", []) and not base.get(field):
                    base[field] = value
        pos, cn = parse_pos_meaning(base.get("pos_meaning"))
        base["_pos"] = pos
        base["_cn"] = cn
        base["_definition_clean"] = definition_is_clean(cn)
        base["_phonetic"] = normalize_phonetic(base.get("phonetic"))
        base["_example"], base["_example_cn"] = split_example(base.get("example"), base.get("word", ""))
        book[key] = base
    return book


def book_entry(book: dict[str, dict[str, Any]], word: Any) -> dict[str, Any] | None:
    """在核心词书里找词；兼容 OCR 吞掉词尾 n（accommodatio → accommodation）。"""
    key = norm_word(word)
    entry = book.get(key)
    if entry is not None:
        return entry
    if key.endswith("n"):
        return book.get(key[:-1])
    return None


def apply_book_fields(fields: dict[str, Any], entry: dict[str, Any]) -> dict[str, bool]:
    """用核心词书条目补 / 覆盖一个词条字段。

    - 释义干净时覆盖 ``cn`` / ``pos``；
    - 音标总是用书里的；
    - 例句只补空；
    - 扩展字段（collocation / memory_tip 等）**只补目标字典里已有的键**，
      避免给 banks.json 凭空加字段。
    """
    result = {"definition": False, "example": False, "dirty": False}
    if not entry:
        return result
    if entry.get("_definition_clean") and entry.get("_cn"):
        before = text(fields.get("cn"))
        fields["cn"] = entry["_cn"]
        if entry.get("_pos"):
            fields["pos"] = entry["_pos"]
        result["definition"] = fields["cn"] != before
    elif entry.get("_cn"):
        result["dirty"] = True

    if entry.get("_phonetic"):
        fields["phonetic"] = entry["_phonetic"]
    if not text(fields.get("example")) and entry.get("_example"):
        fields["example"] = entry["_example"]
        fields["example_cn"] = entry.get("_example_cn") or text(fields.get("example_cn"))
        result["example"] = True

    for src, dst in (
        ("collocation", "collocation"),
        ("memory_tip", "memory_tip"),
        ("derivative", "derivative"),
        ("synonym", "synonym"),
        ("antonym", "antonym"),
    ):
        if dst in fields and not text(fields.get(dst)) and entry.get(src):
            fields[dst] = text(entry[src])
    return result


def apply_book_to_rows(rows: list[dict[str, Any]], book: dict[str, dict[str, Any]]) -> dict[str, int]:
    """对一批词库行执行核心词书回填，返回计数（matched/updated/dirty/example）。"""
    stats = {"matched": 0, "updated": 0, "dirty": 0, "example": 0}
    if not book:
        return stats
    for row in rows:
        entry = book_entry(book, row.get("en"))
        if not entry:
            continue
        stats["matched"] += 1
        result = apply_book_fields(row, entry)
        if result["definition"]:
            stats["updated"] += 1
        if result["dirty"]:
            stats["dirty"] += 1
        if result["example"]:
            stats["example"] += 1
    return stats
