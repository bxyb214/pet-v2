"""OCR 粘连词修复：只用可信词表 + 原文空格共现证据做保守切分。

可信词表 = wordlib/banks + 有句子数据的 reading.json 原文 + 常用功能词，
并补上这些词的规则词形（printed/stages/applying 等），避免把正常词拆开。
另外允许在至少 2 套全文里独立出现过的词形。
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .words import lemma_candidates

ROOT = Path(__file__).resolve().parents[2]
TOKEN_RE = re.compile(r"[A-Za-z]+(?:['’\-][A-Za-z]+)*")
_CAMEL_RE = re.compile(r"(?<=[a-z])(?=[A-Z])")
_SINGLE = {"a", "i"}
_COMMON = set(
    """
    the a an and or but if because so as that this these those there here
    is am are was were be been being do does did have has had will would shall should
    can could may might must not no yes of to in on at by for with from about into over
    under between after before during without within through across around against
    i you he she it we they me him her us them my your his its our their mine yours
    what which who whom whose when where why how all any both each few more most other
    some such only own same too very just also then than now again once ever never
    up down out off away back forward together apart please thanks thank hello hi dear
    mr mrs ms miss dr sir madam
    nowhere inside outside something anything nothing everything someone anyone everyone
    sometimes always usually often together another because before after between
    beautiful important different interesting favourite favorite holiday weekend birthday
    homework school teacher student children family friend people little middle maybe
    fisherman fishermen
    perhaps really finally probably certainly especially actually already almost enough
    quite rather soon still yet again around along across behind beside below above near
    far away back forward together apart please thanks thank hello hi dear
    one two three four five six seven eight nine ten first second third last next
    day days week weeks month months year years today tomorrow yesterday morning
    afternoon evening night time times hour hours minute minutes
    good bad big small long short old new young great little many much lot lots
    make makes made making get gets got getting go goes went going come comes came coming
    take takes took taken taking give gives gave given giving see sees saw seen seeing
    know knows knew known knowing think thinks thought thinking want wants wanted wanting
    like likes liked liking look looks looked looking find finds found finding
    tell tells told telling say says said saying ask asks asked asking
    work works worked working play plays played playing live lives lived living
    help helps helped helping start starts started starting finish finishes finished
    read reads reading write writes wrote written writing speak speaks spoke spoken
    listen listens listened listening watch watches watched watching learn learns learned
    learn learnt study studies studied studying teach teaches taught teaching
    buy buys bought buying sell sells sold selling pay pays paid paying
    bring brings brought bringing send sends sent sending put puts putting
    keep keeps kept keeping leave leaves left leaving meet meets met meeting
    run runs ran running walk walks walked walking drive drives drove driven driving
    ride rides rode ridden riding fly flies flew flown flying swim swims swam swum
    eat eats ate eaten eating drink drinks drank drunk drinking sleep sleeps slept
    sit sits sat sitting stand stands stood standing open opens opened opening
    close closes closed closing begin begins began begun beginning
    use uses used using need needs needed needing try tries tried trying
    call calls called calling turn turns turned turning move moves moved moving
    feel feels felt feeling become becomes became becoming seem seems seemed
    footpath highway lunchtime wetsuits whitewater playground notebook timetable timetables
    website websites bookshop supermarket sunglasses raincoat upstairs downstairs
    indoors outdoors however therefore whatever whenever wherever whoever
    myself yourself himself herself itself ourselves yourselves themselves
    somebody anybody nobody everybody grandparents grandmother grandfather
    classroom basketball football volleyball baseball skateboard snowboard
    bedroom bathroom kitchen garden timetable yellow red blue black white brown
    orange purple grey gray pink green gotten canteen production lighthouse
    seafront clubhouse summertime redwood redwoods overlook overlooks teenage
    elsewhere sportswear rooftop alongside seawater rainfall heatwave heatwaves
    waterproof widespread backpack wheelchair sunrise sunset seaside countryside
    hometown seafood internet keyboard newspaper anyhow somehow
    """.split()
)


@dataclass
class Trust:
    vocab: set[str]
    bigrams: set[str]
    freq: dict[str, int]
    weak: set[str] = field(default_factory=set)


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _norm(tok: str) -> str:
    return tok.lower().replace("’", "'")


def _tokens(text: str) -> list[str]:
    return [_norm(m.group(0)) for m in TOKEN_RE.finditer(text)]


def _inflect(w: str) -> set[str]:
    """规则词形：只为已知词补常见屈折，避免正常词被当成粘连。"""
    out: set[str] = set()
    if len(w) < 3 or not w.isalpha():
        return out
    if w.endswith("y") and w[-2] not in "aeiou":
        out.add(w[:-1] + "ies")
        out.add(w[:-1] + "ied")
        out.add(w[:-1] + "ily")
        out.add(w[:-1] + "ier")
        out.add(w[:-1] + "iest")
        out.add(w + "ing")
        return out
    out.add(w + "s")
    if w.endswith(("s", "x", "z", "ch", "sh", "o")):
        out.add(w + "es")
    out.add(w + "ed")
    out.add(w + "er")
    out.add(w + "est")
    out.add(w + "ly")
    if w.endswith("e"):
        out.add(w + "d")
        out.add(w[:-1] + "ing")
        out.add(w[:-1] + "er")
        out.add(w[:-1] + "est")
    out.add(w + "ing")
    if len(w) >= 3 and w[-1] not in "aeiou" and w[-2] in "aeiou" and w[-3] not in "aeiou":
        out.add(w + w[-1] + "ing")
        out.add(w + w[-1] + "ed")
    return out


def trust_vocab(parsed: dict[str, list]) -> Trust:
    vocab: set[str] = set(_COMMON)
    texts: list[str] = []
    wl = _read_json(ROOT / "frontend" / "public" / "data" / "wordlib.json")
    for w in wl.get("words") or []:
        key = _norm(str(w.get("key") or w.get("word") or ""))
        if key:
            vocab.add(key)
    banks = _read_json(ROOT / "frontend" / "public" / "data" / "banks.json").get("banks") or {}
    for arr in banks.values():
        for item in arr or []:
            en = _norm(str(item.get("en") or ""))
            if en:
                vocab.add(en)
    for exam in ("pet", "ket"):
        path = (
            ROOT / "frontend" / "public" / "data"
            / ("reading.json" if exam == "pet" else "ket/reading.json")
        )
        data = _read_json(path)
        for t in data.get("tests") or []:
            for p in t.get("parts") or []:
                for s in p.get("sentences") or []:
                    text = str(s.get("en") or "")
                    texts.append(text)
                    vocab.update(_tokens(text))
    for tests in parsed.values():
        for test in tests:
            for part in test.parts:
                texts.append(part.text)
    # 出现在至少 2 套全文里的词形也算可信（排除一次性 OCR 粘连）
    seen: Counter[str] = Counter()
    for tests in parsed.values():
        for test in tests:
            toks: set[str] = set()
            for part in test.parts:
                toks.update(_tokens(part.text))
            for t in toks:
                seen[t] += 1

    expanded: set[str] = set()
    for w in list(vocab):
        if " " not in w and "-" not in w:
            expanded |= _inflect(w)
    vocab |= expanded

    freq: Counter[str] = Counter()
    bigrams: set[str] = set()
    for text in texts:
        seq = _tokens(text)
        freq.update(seq)
        for a, b in zip(seq, seq[1:]):
            bigrams.add(f"{a} {b}")
    base = Trust(vocab=vocab, bigrams=bigrams, freq=dict(freq))
    weak: set[str] = set()
    # 出现 ≥2 次的词形若本身是可信词拼出来的，说明它也是粘连产物（如 inthe/inthes）
    for tok, n in seen.items():
        if n < 2 or len(tok) < 4 or len(tok) > 30 or tok in vocab:
            continue
        if _segment(tok, base) is not None:
            continue
        if tok.endswith("s") and _segment(tok[:-1], base) is not None:
            continue
        weak.add(tok)
    vocab |= weak
    return Trust(vocab=vocab, bigrams=bigrams, freq=dict(freq), weak=weak)


def _join_parts(tok: str, parts: list[str]) -> str:
    pos = 0
    out: list[str] = []
    for p in parts:
        seg = tok[pos : pos + len(p)]
        if seg.isupper():
            out.append(p.upper())
        elif seg[:1].isupper():
            out.append(p[:1].upper() + p[1:])
        else:
            out.append(p)
        pos += len(p)
    return " ".join(out)


def _has_evidence(parts: list[str], bigrams: set[str]) -> bool:
    return any(f"{a} {b}" in bigrams for a, b in zip(parts, parts[1:]))


def _segment(low: str, trust: Trust) -> list[str] | None:
    n = len(low)
    if n < 5 or low in trust.vocab:
        return None
    # best[i] = (弱词数, 段数, 得分, 切分段, 末段)；弱词优先少、段数其次、得分再次
    best: list[tuple[int, int, float, list[str], str] | None] = [None] * (n + 1)
    best[0] = (0, 0, 0.0, [], "")
    for i in range(1, n + 1):
        for j in range(0, i):
            base = best[j]
            if base is None:
                continue
            part = low[j:i]
            if len(part) < 2 and part not in _SINGLE:
                continue
            # 单词中间的孤立 i 基本是粘连噪声（product i on），只允许开头/结尾
            if part == "i" and j > 0 and i < n:
                continue
            # 非功能词至少 3 个字母，避免 de served / act ed 之类的假切分；
            # 三字母且原文从未独立出现过的冷词（如词库里的 ast）不参与切分
            if len(part) < 3 and part not in _COMMON and part not in _SINGLE:
                continue
            if (
                len(part) == 3
                and part not in _COMMON
                and part not in _SINGLE
                and trust.freq.get(part, 0) == 0
            ):
                continue
            if part not in trust.vocab:
                continue
            weight = math.log(1 + trust.freq.get(part, 0))
            if part in _COMMON:
                weight += 2.0
            if base[4] and f"{base[4]} {part}" in trust.bigrams:
                weight += 3.0
            cand = (
                base[0] + (1 if part in trust.weak else 0),
                base[1] + 1,
                base[2] + weight,
                base[3] + [part],
                part,
            )
            cur = best[i]
            if cur is None or (cand[0], cand[1]) < (cur[0], cur[1]) or (
                (cand[0], cand[1]) == (cur[0], cur[1]) and cand[2] > cur[2]
            ):
                best[i] = cand
    if best[n] is None or best[n][1] < 2:
        return None
    return best[n][3]


_TITLES = {"mr", "mrs", "ms", "miss", "dr", "sir", "madam"}


def _split_camel(tok: str, trust: Trust) -> str | None:
    if not _CAMEL_RE.search(tok):
        return None
    segs = _CAMEL_RE.split(tok)
    if len(segs) < 2 or any(len(s) < 2 for s in segs):
        return None
    lows = [s.lower() for s in segs]
    if all(s in trust.vocab for s in lows):
        return " ".join(segs)
    # 两个词的粘连（MrsJackson / ArtCourses）才按姓名处理，避免把整句切开
    if len(segs) == 2 and (lows[0] in _TITLES or lows[0] in trust.vocab):
        second = segs[1]
        if second.isalpha() and len(second) >= 3 and second[0].isupper():
            return " ".join(segs)
    return None


def _split_apostrophe(tok: str, trust: Trust) -> str | None:
    low = _norm(tok)
    m = re.match(r"^([a-z]{2,})'s([a-z]{3,})$", low)
    if m:
        left, right = m.group(1) + "'s", m.group(2)
        if right in trust.vocab and (m.group(1) in trust.vocab or left in trust.vocab):
            head = tok[: len(m.group(1))]
            poss = "'S" if head.isupper() else "'s"
            return f"{head}{poss} {tok[len(m.group(1)) + 2:]}"
        return None
    m = re.match(r"^([a-z]{4,})(n't|'re|'ve|'ll|'d|'m)$", low)
    if m:
        prefix = m.group(1)
        if prefix in trust.vocab:
            return None
        parts = _segment(prefix, trust)
        if parts:
            return _join_parts(tok, parts) + tok[len(prefix):]
    return None


def _repair_one(tok: str, trust: Trust) -> str:
    low = _norm(tok)
    if low in trust.vocab:
        return tok
    camel = _split_camel(tok, trust)
    if camel:
        return camel
    ap = _split_apostrophe(tok, trust)
    if ap:
        return ap
    if not low.isalpha():
        return tok
    # 规则词形（printed/stages/applying）只要能还原到可信词表，就不拆
    if any(c in trust.vocab for c in lemma_candidates(low)):
        return tok
    parts = _segment(low, trust)
    if not parts:
        return tok
    # 大写开头的整词可能是人名/地名：没有相邻词共现证据就不拆
    if tok[0].isupper() and tok[1:].islower() and not _has_evidence(parts, trust.bigrams):
        return tok
    return _join_parts(tok, parts)


def repair_all(parsed: dict[str, list]) -> dict:
    trust = trust_vocab(parsed)
    stats: dict = {"vocab": len(trust.vocab), "tokens": 0, "repaired": 0, "samples": {}}
    for pass_no in range(3):
        changed = 0
        for tests in parsed.values():
            for test in tests:
                for part in test.parts:
                    def repl(m: re.Match[str], _pass: int = pass_no) -> str:
                        if _pass == 0:
                            stats["tokens"] += 1
                        whole = m.group(0)
                        fixed = _repair_one(whole, trust)
                        if fixed != whole:
                            stats["repaired"] += 1
                            stats["samples"].setdefault(whole, fixed)
                        return fixed

                    new = TOKEN_RE.sub(repl, part.text)
                    if new != part.text:
                        changed += 1
                        part.text = new
        if not changed:
            break
    return stats
