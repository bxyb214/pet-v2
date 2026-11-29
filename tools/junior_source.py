"""初中英语两本词书的清洗与词库构建（build_data / build_wordlib 共用）。

源文件是 OCR 结果，词头常有缺字母、大小写错位、前后粘连符号（xample→example、
mpty→empty、I→support 等）。这里用**静态修正表**逐条处理：能确定就改，
不能确定且释义也不可用就跳过并计数，不改写无法判断的释义。

- 高频：初中英语词汇词根+联想记忆法（23版）
- 必默：能力预备一级上词汇册-27暑
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from junior_clean import clean_definition
from vocab_source import (
    definition_is_clean,
    is_single_word,
    norm_word,
    parse_pos_meaning,
    split_example,
    text,
)

ROOT = Path(__file__).resolve().parent.parent
P23 = ROOT / "data-src" / "教材" / "初中英语" / "初中英语词汇词根+联想记忆法（23版）.json"
PREP = ROOT / "data-src" / "教材" / "初中英语" / "能力预备一级上词汇册-27暑.json"

SOURCES = [
    {"bank": "jgaopin", "path": P23, "label": "初中英语词汇词根+联想记忆法（23版）"},
    {"bank": "jbimo", "path": PREP, "label": "能力预备一级上词汇册-27暑"},
]

# 需要保留大小写的专名 / 缩写
KEEP_CASE = {
    "I", "AI", "China", "Chinese", "Christmas", "English", "French", "Jew", "Mr", "Mrs",
    "Ms", "OK", "Olympic", "PE", "X-ray",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
    "America", "American", "Australia", "Australian", "Britain", "British",
    "Canada", "Canadian", "France", "Germany", "Japanese", "London",
}

# 同一个原词在不同词条里可能是不同单词（ven = oven / even），按释义关键字区分
CONTEXT_FIXES: list[tuple[str, str, str]] = [
    ("at", "吃", "eat"),
    ("pen", "打开", "open"),
    ("ven", "烤箱", "oven"),
    ("ven", "甚至", "even"),
    ("ver", "曾经", "ever"),
    ("ver", "在", "over"),
    ("n", "在", "on"),
    ("out", "我们", "our"),
    ("tow", "一排", "row"),
    ("oy", "欢乐", "joy"),
    ("mail", "电子邮件", "email"),
    ("on", "效果", "effect"),
    ("am", "打算", "aim"),
    ("w", "犹太", "Jew"),
    ("i", "支持", "support"),
    ("i", "灌", "pour"),
    ("i", "原始", "original"),
    ("i", "缺点", "disadvantage"),
    ("i", "最初", "original"),
    ("us", "宾格", "us"),
    ("uis", "宾格", "us"),
    ("ra", "时代", "era"),
    ("ne", "一", "one"),
    ("ar", "耳朵", "ear"),
    ("range", "橙", "orange"),
    ("tose", "丢失", "lose"),
    ("tocal", "地方", "local"),
    ("plerce", "刺", "pierce"),
    ("medall", "奖牌", "medal"),
    ("rignt", "正确", "right"),
    ("wamn", "警告", "warn"),
    ("tan", "扇子", "fan"),
]

# 词头只有一个候选修正
SIMPLE_FIXES = {
    "mpty": "empty", "tantastic": "fantastic", "retuse": "refuse", "nly": "only",
    "nvironment": "environment", "ssay": "essay", "arly": "early", "utside": "outside",
    "verywhere": "everywhere", "veryday": "everyday", "ast": "east", "ld": "old",
    "gqame": "game", "njoy": "enjoy", "ouir's": "ours", "verybody": "everybody",
    "wn": "own", "neself": "oneself", "geuidebook": "guidebook", "wner": "owner",
    "quipment": "equipment", "guick": "quick", "gguest": "guest",
    "utstanding": "outstanding", "tamilar": "familiar", "asily": "easily",
    "rganise": "organise", "dge": "edge", "wite": "wife", "ffend": "offend",
    "il": "oil", "raser": "eraser", "scart": "scarf", "mbarrassed": "embarrassed",
    "nd": "end", "lectronic": "electronic", "gqreat": "great", "ducate": "educate",
    "preter": "prefer", "ither": "either", "ut": "out", "ggas": "gas",
    "suiccess": "success", "utdoor": "outdoor", "nergetic": "energetic",
    "arthquake": "earthquake", "veryone": "everyone", "urney": "journey",
    "bey": "obey", "ak": "oak", "urselves": "ourselves", "nline": "online",
    "ntertainment": "entertainment", "nter": "enter", "tollow": "follow",
    "lse": "else", "ff": "off", "uinder": "under", "pupose": "purpose",
    "ducation": "education", "rder": "order", "gqrey": "grey", "nion": "onion",
    "ther": "other", "nemy": "enemy", "bject": "object", "ffer": "offer",
    "tar": "far", "surtace": "surface", "ften": "often", "girl": "girl",
    "benetit": "benefit", "arth": "earth", "ye": "eye", "perate": "operate",
    "lbow": "elbow", "uiseful": "useful", "levator": "elevator", "asy": "easy",
    "scalator": "escalator", "cean": "ocean", "lectric": "electric",
    "nough": "enough", "stablish": "establish", "ans": "jeans",
    "pera": "opera", "touich": "touch", "fficer": "officer",
    "varlety": "variety", "pernaps": "perhaps", "juage": "judge",
    "untorgettable": "unforgettable", "especlally": "especially",
    "recelve": "receive", "harn": "harm", "ffect": "effect",
    "lder": "elder", "vent": "event", "tamiliar": "familiar", "ffice": "office",
    "nergy": "energy", "nce": "once", "vening": "evening", "pposite": "opposite",
    "pportunity": "opportunity", "pinion": "opinion", "verything": "everything",
    "tiquette": "etiquette", "giri": "girl", "iegend": "legend",
    "ianguage": "language", "iabour": "labour", "iaptop": "laptop", "ach": "each",
}

# 释义在源文件里为空、只能人工补的极少数基础词
DEFINITION_FIXES: dict[str, tuple[str, str]] = {
    "pair": ("n", "一双；一对"),
    "wind": ("n", "风；气流"),
    "person": ("n", "人；个人"),
    "win": ("v", "赢，获胜"),
    "swim": ("v/n", "游泳"),
    "burn": ("v", "燃烧；烧毁"),
    "factory": ("n", "工厂"),
    "rat": ("n", "老鼠"),
    "bean": ("n", "豆；豆荚"),
    "adverb": ("n", "副词"),
    "its": ("pron", "它的"),
    "his": ("pron", "他的"),
    "my": ("pron", "我的"),
    "your": ("pron", "你的；你们的"),
    "our": ("pron", "我们的"),
    "their": ("pron", "他们的"),
    "whose": ("pron", "谁的"),
    "me": ("pron", "我（宾格）"),
    "us": ("pron", "我们（宾格）"),
    "him": ("pron", "他（宾格）"),
    "them": ("pron", "他们（宾格）"),
    "hers": ("pron", "她的"),
    "yours": ("pron", "你的；你们的"),
    "ours": ("pron", "我们的"),
    "theirs": ("pron", "他们的"),
    "myself": ("pron", "我自己"),
    "yourself": ("pron", "你自己"),
    "himself": ("pron", "他自己"),
    "herself": ("pron", "她自己"),
    "itself": ("pron", "它自己"),
    "ourselves": ("pron", "我们自己"),
    "themselves": ("pron", "他们自己"),
    "whom": ("pron", "谁（宾格）"),
}

_PUNCT_TAIL = re.compile(r"[^A-Za-z' -]+$")
_CJK = re.compile(r"[一-鿿]")

def clean_headword(raw: Any, defs: dict[str, str]) -> str:
    s = text(raw)
    s = _PUNCT_TAIL.sub("", s).strip()
    while s and s[-1] in "Jj":
        s = s[:-1]
    s = _PUNCT_TAIL.sub("", s).strip()
    if s[:1] == "I" and len(s) > 1 and s[1:].islower():
        alt = "l" + s[1:]
        if alt.lower() in defs:
            s = alt
    if s not in KEEP_CASE:
        s = s.lower()
    return s


def _entry_meaning(entry: dict[str, Any]) -> str:
    """所有候选字段里的中文，用来判断 OCR 掉首字母的词头究竟是哪个词。"""
    out = []
    for field in ("pos_meaning", "phonetic", "example"):
        _, cn = parse_pos_meaning(entry.get(field))
        if cn:
            out.append(cn)
    return "；".join(out)


def fix_headword(raw: Any, cn: str, defs: dict[str, str]) -> str:
    word = clean_headword(raw, defs)
    low = word.lower()
    for key, needle, fixed in CONTEXT_FIXES:
        if low == key and needle in cn:
            return fixed
    if low in SIMPLE_FIXES:
        return SIMPLE_FIXES[low]
    if low.startswith("x") and low != "x-ray":
        return "e" + low
    if low == "ssay":
        return "essay"
    return word


def _short_definition(cn: str) -> str:
    """从「效果，影响 It has…」这类例句里截出前半段中文释义。"""
    cut = re.split(r"[A-Za-z]{2,}", cn)[0]
    return cut.strip(" ,，;；:：")


def parse_definition(entry: dict[str, Any], word: str, defs: dict[str, str]) -> tuple[str, str]:
    low = word.lower()
    if low in DEFINITION_FIXES:
        return DEFINITION_FIXES[low]
    for field in ("pos_meaning", "phonetic", "example"):
        pos, raw = parse_pos_meaning(entry.get(field))
        cn = clean_definition(raw)
        if cn and definition_is_clean(cn):
            return pos, cn
        short = clean_definition(_short_definition(raw))
        if short and definition_is_clean(short):
            return pos, short
    if low in defs:
        return "", defs[low]
    return "", ""


def normalize_example(entry: dict[str, Any], word: str) -> tuple[str, str]:
    """例句：跳过 OCR 残片（371、adi、Lhung-hung）与纯词性行。"""
    example, example_cn = split_example(entry.get("example"), word)
    if not example:
        return "", ""
    if not _CJK.search(example) and len(re.findall(r"[A-Za-z]+", example)) < 2:
        return "", ""
    return example, example_cn


def _merge_into(target: dict[str, Any], row: dict[str, Any]) -> None:
    if len(row["cn"]) > len(target["cn"]):
        target["cn"] = row["cn"]
    for field in ("phonetic", "example", "example_cn", "category"):
        if not target.get(field) and row.get(field):
            target[field] = row[field]
    parts = [p for p in (target.get("pos") or "").split("/") if p]
    for part in (row.get("pos") or "").split("/"):
        if part and part not in parts:
            parts.append(part)
    target["pos"] = "/".join(parts)


def _slug(word: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", word.lower()).strip("-") or "word"


def _make_id(bank: str, word: str, used: set[str]) -> str:
    base = f"junior-{bank}-{_slug(word)}"
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    used.add(candidate)
    return candidate


def load_junior_entries(path: Path, defs: dict[str, str]) -> tuple[list[dict[str, Any]], Counter]:
    """读一本词书，返回清洗后的唯一条目（按原书顺序）与统计。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    stats: Counter = Counter()
    stats["total"] = len(data.get("entries") or [])
    seen: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for entry in data.get("entries") or []:
        raw = text(entry.get("word"))
        if not raw:
            stats["skipped_empty"] += 1
            continue
        if not is_single_word(raw):
            stats["skipped_phrase"] += 1
            continue
        _, cn = parse_pos_meaning(entry.get("pos_meaning"))
        word = fix_headword(raw, _entry_meaning(entry) or cn, defs)
        if not is_single_word(word):
            stats["skipped_phrase"] += 1
            continue
        if "." in word:
            stats["skipped_abbreviation"] += 1
            continue
        pos, cn = parse_definition(entry, word, defs)
        if not cn:
            stats["skipped_no_definition"] += 1
            continue
        if word.lower() != raw.lower():
            stats["fixed"] += 1
        example, example_cn = normalize_example(entry, word)
        row = {
            "en": word,
            "cn": cn,
            "pos": pos,
            # 两本词书的音标都是 OCR 结果，错得较多（oak 成 /ack/），宁可不显示
            "phonetic": "",
            "example": example,
            "example_cn": example_cn,
            "category": text(entry.get("section")),
        }
        key = norm_word(word)
        if key in seen:
            _merge_into(seen[key], row)
            stats["merged"] += 1
        else:
            seen[key] = row
            order.append(key)
    return [seen[k] for k in order], stats


def build_junior_bank(path: Path, bank: str, defs: dict[str, str], used: set[str]) -> tuple[list[dict], Counter]:
    entries, stats = load_junior_entries(path, defs)
    rows = []
    for entry in entries:
        row = {"id": _make_id(bank, entry["en"], used), **entry, "audio": ""}
        rows.append(row)
    stats["bank"] = len(rows)
    return rows, stats


def reference_defs(book: dict[str, dict[str, Any]], banks: dict[str, list[dict]] | None = None) -> dict[str, str]:
    """PET 核心词书 + 现有词库的释义，用来补初中词书缺失的释义 / 判断词头是否可信。"""
    defs: dict[str, str] = {}
    for key, entry in book.items():
        if entry.get("_definition_clean") and entry.get("_cn"):
            defs.setdefault(key, entry["_cn"])
    for rows in (banks or {}).values():
        for row in rows:
            key = norm_word(row.get("en"))
            cn = text(row.get("cn"))
            if key and cn:
                defs.setdefault(key, cn)
    return defs


def build_junior_banks(
    book: dict[str, dict[str, Any]], banks: dict[str, list[dict]] | None = None
) -> tuple[dict[str, list[dict]], Counter]:
    defs = reference_defs(book, banks)
    result: dict[str, list[dict]] = {}
    total: Counter = Counter()
    used: set[str] = set()
    for source in SOURCES:
        if not source["path"].exists():
            print(f"提示：未找到初中英语词书 {source['path']}，跳过 {source['bank']}")
            total["missing_sources"] += 1
            result[source["bank"]] = []
            continue
        rows, stats = build_junior_bank(source["path"], source["bank"], defs, used)
        result[source["bank"]] = rows
        total.update(stats)
        print(f"初中英语 {source['bank']}：{stats['bank']} 词（修正词头 {stats['fixed']} · 合并重复 {stats['merged']}）")
    return result, total
