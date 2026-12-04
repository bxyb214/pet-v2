"""PET 阅读精读：选句、解析与语法题生成的纯逻辑（供 build_reading_study.py 调用）。"""
from __future__ import annotations

import hashlib
import json
import re
from difflib import SequenceMatcher

from reading_full import llm

PROMPT_VERSION = "v1"

# 与 reading.json 的 42 个考点一致（c → 名称）
POINTS = {
    1: "可数名词和不可数名词", 2: "名词前冠词的使用", 3: "名词的限定成分", 4: "名词的所有格",
    5: "人称代词和物主代词", 6: "反身代词", 7: "指示代词和相互代词", 8: "不定代词",
    9: "形容词的功能、位置和顺序", 10: "形容词的比较级和最高级", 11: "形容词比较级的修饰语",
    12: "-ed / -ing 形容词和名词作定语", 13: "副词的功能、构成和位置", 14: "频率副词",
    15: "程度副词", 16: "副词的比较级和最高级", 17: "及物动词和不及物动词", 18: "连系动词",
    19: "动词不定式", 20: "动名词", 21: "不定式作宾语 vs 动名词作宾语", 22: "短语动词",
    23: "表示能力和可能性的情态动词", 24: "表示请求、提议和许可的情态动词",
    25: "表示建议、义务、必要和禁止的情态动词", 26: "表示时间的介词",
    27: "表示地点和移动方向的介词", 28: "介词构成的短语", 29: "一般现在时和现在进行时",
    30: "一般过去时和过去进行时", 31: "现在完成时和过去完成时", 32: "一般将来时和过去将来时",
    33: "被动语态", 34: "祈使句和疑问句", 35: "陈述句变为间接引语",
    36: "祈使句和疑问句变为间接引语", 37: "引导定语从句的关系词",
    38: "限制性定语从句和非限制性定语从句", 39: "宾语从句", 40: "条件句",
    41: "表示因果关系的连接词", 42: "表示并列、转折、时间关系的连接词",
}
POINT_LIST = "；".join(f"{c} {name}" for c, name in POINTS.items())


def _norm(s: str) -> str:
    s = str(s or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def _words(s: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z'’-]*", s)


def _s(v: object, limit: int = 500) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:limit]


def _int(v: object) -> int | None:
    """模型有时把考点编号/答案下标写成字符串，统一转 int。"""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    return None


def target_count(word_count: int) -> int:
    """按文章长度定句数：短文 3 句，中篇 4 句，长篇 5 句。"""
    if word_count >= 300:
        return 5
    if word_count >= 180:
        return 4
    return 3


def part_hash(text: str, target: int) -> str:
    h = hashlib.sha1()
    for p in (PROMPT_VERSION, str(target), _norm(text)):
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:16]


def prompt(test_no: int, part: int, kind: str, text: str, target: int) -> str:
    if part == 2:
        focus = "Part 2 是信息匹配：请从 A–H 的场馆/活动介绍段落中选句，不要选开头「某人想要……」的一句话简介。"
    elif part in (3, 4):
        focus = "这两篇是长文：请优先从正文长段落中选含从句、非谓语或被动语态的句子。"
    elif part in (5, 6):
        focus = "这是短篇完形：请选含时态、从句或非谓语的完整句，不要选只有主谓宾的简单短句。"
    else:
        focus = "这是短文本理解：请从便条/通知/广告的完整句中选，不要选没有谓语动词的告示片段。"
    return f"""你是中国的 PET（B1）英语阅读教研老师，正在为「Trainer 阅读 Part {part}（{kind}）」编写精读材料。
请从下面这篇整理后的文章中选出**恰好 {target} 句**重难点句，并逐句编写解析和语法测验。

选句要求：
- 必须从文章中**逐字复制**一句完整的英文句子（保持原词、缩写和标点；不要跨段拼接；不要改词）。
- 每句 10–45 词；优先选择包含 PET/B1 核心语法的句子：定语从句、宾语从句、状语从句、非谓语（不定式/动名词/分词）、被动语态、现在完成时/过去完成时、条件句、比较级、情态动词、连接词等。
- 句子要覆盖文章关键信息，且语法点尽量分散；不要选相邻且重复的句子，不要选没有谓语动词的告示片段。
- 严格按这些句子在文章中出现的先后顺序排列。
- {focus}
- 不要连续选多句祈使句；除广告/课程介绍外优先陈述句。

每句输出一个对象，字段如下（全部用简体中文解释）：
- en: 原句（逐字复制，单行）
- cn: 准确自然的中文翻译
- key: 从 en 中逐字取出的 2–5 词重点短语（用于选词填空，不能只是主语或单个虚词）
- quiz: 固定为 ["meaning","blank","grammar"]
- point: 简短考点标签，如「现在完成时 · 定语从句」
- note: 1–2 句中文，说明本句难点和中国学生易错点
- tense: 时态/语法特征短标签
- parse: 3–6 个成分拆解对象，{{"r":"主语/谓语/宾语/表语/定语/状语/从句/非谓语…","t":"en 中的原文片段"}}，要覆盖全句
- gram: 1–3 个语法点对象，{{"c":考点编号,"g":"短名称","d":"结合本句的中文讲解"}}；c 必须从下面 42 个考点中选
- gq: 恰好 2 道语法选择题，{{"stem":"把 en 改写成带 ______ 的题干，考语法不是考词义","opts":["选项1","选项2","选项3","选项4"],"a":正确项下标0-3,"why":"中文解析：为什么对、其余为什么错","c":考点编号}}；c 必须等于该句 gram 中的一个 c；四个选项要互不相同、语法形式有干扰性
- 两道 gq 必须挖不同的空、考不同的语法位置，不要重复考同一个词；不要只考冠词或缩写形式。

考点编号：
{POINT_LIST}

只输出一个 JSON 对象，不要 Markdown：{{"sentences":[ ... ]}}
文章如下（Test {test_no} · Part {part}）：
---
{text}
---"""


def repair_prompt(raw: str, errors: list[str]) -> str:
    return f"""你上次输出的精读句子数据没有通过校验。请修正后重新输出完整 JSON（格式不变，只输出 JSON）。
校验错误：
{chr(10).join("- " + e for e in errors[:20])}
上次输出：
{raw[:12000]}"""


def _candidates(text: str) -> list[str]:
    """把全文拆成候选句（按行 + 句末标点），用于把模型的轻微改写对齐回原文。"""
    out: list[str] = []
    for line in re.split(r"\n+", text):
        for part in re.split(r"(?<=[.!?])\s+", _norm(line)):
            part = part.strip()
            if part:
                out.append(part)
    return out


def _snap(en: str, text: str) -> str:
    """模型偶尔会改写原句；用相似度对齐回文章里最接近的完整句（阈值较高）。"""
    en_n = _norm(en).lower()
    best, best_score = "", 0.0
    for cand in _candidates(text):
        if len(_words(cand)) < 6:
            continue
        c = _norm(cand).lower()
        score = SequenceMatcher(None, en_n, c).ratio()
        if c in en_n or en_n in c:
            score = max(score, 0.92)
        if score > best_score:
            best, best_score = _norm(cand), score
    return best if best_score >= 0.75 else ""


def _clean_sentence(raw: object, text: str, used: set[str]) -> tuple[dict | None, list[str]]:
    errs: list[str] = []
    if not isinstance(raw, dict):
        return None, ["句子不是对象"]
    text_norm = _norm(text).lower()
    en = _s(raw.get("en"), 800)
    cn = _s(raw.get("cn"), 800)
    key = _s(raw.get("key"), 80)
    if not en:
        return None, ["en 为空"]
    if "\n" in str(raw.get("en") or ""):
        errs.append(f"en 不是单行：{en[:60]}")
    if _norm(en).lower() not in text_norm:
        snapped = _snap(en, text)
        if snapped:
            en = snapped
        else:
            errs.append(f"en 不是文章原句：{en[:80]}")
    n_words = len(_words(en))
    if n_words < 6 or n_words > 55:
        errs.append(f"句子长度 {n_words} 词，要求 6–55：{en[:60]}")
    if key:
        m = re.search(re.escape(key), en, re.I)
        if not m or len(_words(key)) > 6:
            key = ""  # 选词填空是加分项；key 不可靠时只保留句意/语法题
        else:
            key = en[m.start():m.end()]
    if not re.search(r"[一-鿿]", cn):
        errs.append(f"cn 不是中文：{cn[:60]}")
    dup = _norm(en).lower()
    if dup in used:
        errs.append(f"句子重复：{en[:60]}")
    gram = []
    for g in (raw.get("gram") or [])[:3]:
        if not isinstance(g, dict):
            continue
        c = _int(g.get("c"))
        if c is None or c not in POINTS:
            errs.append(f"gram.c 非法：{c}")
            continue
        name, desc = _s(g.get("g"), 80), _s(g.get("d"), 700)
        if not name or not desc:
            errs.append(f"gram 缺 g/d：c={c}")
            continue
        gram.append({"c": c, "g": name, "d": desc})
    if not gram:
        errs.append("gram 为空")
    gcs = {g["c"] for g in gram}
    gq = []
    for q in (raw.get("gq") or [])[:2]:
        if not isinstance(q, dict):
            continue
        stem, why = _s(q.get("stem"), 800), _s(q.get("why"), 900)
        opts = [_s(x, 120) for x in (q.get("opts") or [])]
        a, c = _int(q.get("a")), _int(q.get("c"))
        if not stem or "______" not in stem:
            errs.append("gq.stem 缺空格 ______")
            continue
        if len(opts) != 4 or len(set(opts)) != 4 or any(not x for x in opts):
            errs.append("gq.opts 必须是 4 个不同选项")
            continue
        if a is None or not 0 <= a <= 3:
            errs.append(f"gq.a 非法：{a}")
            continue
        if c is None or c not in POINTS or c not in gcs:
            # 题目本身有效时不要丢弃；用本句第一个语法点兜底打标
            c = gram[0]["c"]
        if not why:
            errs.append("gq.why 为空")
            continue
        # 选项顺序按题干 hash 确定性重排，避免正确答案总在 A/B/C；排序后重排可重复执行
        correct = opts[a]
        opts = sorted(opts)
        off = int(hashlib.sha1(stem.encode("utf-8")).hexdigest()[:8], 16) % 4
        opts = opts[off:] + opts[:off]
        a = opts.index(correct)
        gq.append({"stem": stem, "opts": opts, "a": a, "why": why, "c": c})
    if len(gq) < 1:
        errs.append("gq 至少需要 1 道有效语法题")
    parse = []
    for x in (raw.get("parse") or [])[:8]:
        if not isinstance(x, dict):
            continue
        r, t = _s(x.get("r"), 40), _s(x.get("t"), 200)
        if r and t:
            parse.append({"r": r, "t": t})
    if len(parse) < 3:
        errs.append(f"parse 少于 3 块，实际 {len(parse)}")
    if errs:
        return None, errs
    used.add(dup)
    return {
        "en": en,
        "cn": cn,
        "key": key,
        "quiz": ["meaning"] + (["blank"] if key else []) + ["grammar"],
        "point": _s(raw.get("point"), 160),
        "note": _s(raw.get("note"), 700),
        "tense": _s(raw.get("tense"), 80),
        "parse": parse,
        "gram": gram,
        "gq": gq,
    }, []


def validate(raw: object, text: str, target: int) -> tuple[list[dict], list[str]]:
    rows = raw.get("sentences") if isinstance(raw, dict) else None
    if not isinstance(rows, list):
        return [], ["顶层 JSON 缺少 sentences 数组"]
    errs: list[str] = []
    if len(rows) != target:
        errs.append(f"句子数 {len(rows)}，要求恰好 {target}")
    out: list[dict] = []
    used: set[str] = set()
    for i, row in enumerate(rows):
        sent, e = _clean_sentence(row, text, used)
        if e:
            errs.extend(f"第 {i + 1} 句：{x}" for x in e)
        elif sent:
            out.append(sent)
    if len({g["c"] for s in out for g in s["gram"]}) < min(2, target):
        errs.append("整篇覆盖的语法考点少于 2 个")
    return out, errs


def generate_part(provider, test_no: int, part: dict, force: bool) -> dict:
    text = part["text"]
    target = target_count(part["word_count"])
    h = part_hash(text, target)
    cached = part.get("sentences") if part.get("hash") == h else None
    if cached and (part.get("reviewed") or not force):
        sent, errs = validate({"sentences": cached}, text, target)
        if not errs:
            return {"hash": h, "target": target, "sentences": sent, "status": "cached"}
    p = prompt(test_no, part["part"], part["kind"], text, target)
    last_raw = ""
    last_errs: list[str] = []
    for attempt in range(3):
        raw, _usage = llm.chat_json(
            provider, p if attempt == 0 else repair_prompt(last_raw, last_errs),
            max_tokens=12000, temperature=0.2, retry=2, timeout=300,
        )
        last_raw = json.dumps(raw, ensure_ascii=False)
        sent, errs = validate(raw, text, target)
        if not errs:
            return {"hash": h, "target": target, "sentences": sent, "status": "new"}
        last_errs = errs
    raise llm.LLMError("；".join(last_errs[:8]))
