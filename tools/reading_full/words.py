"""本地词表 + 词形还原候选。"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORDLIB = ROOT / "frontend" / "public" / "data" / "wordlib.json"
BANKS = ROOT / "frontend" / "public" / "data" / "banks.json"

TOKEN_RE = re.compile(r"[A-Za-z]+(?:['’\-][A-Za-z]+)*")
_IRREGULAR = {
    "am": "be", "is": "be", "are": "be", "was": "be", "were": "be", "been": "be",
    "went": "go", "gone": "go", "had": "have", "has": "have", "made": "make",
    "children": "child", "men": "man", "women": "woman", "feet": "foot",
    "teeth": "tooth", "mice": "mouse", "people": "person", "better": "good",
    "best": "good", "worse": "bad", "worst": "bad", "knew": "know", "known": "know",
    "thought": "think", "bought": "buy", "brought": "bring", "caught": "catch",
    "taught": "teach", "found": "find", "gave": "give", "given": "give",
    "took": "take", "taken": "take", "saw": "see", "seen": "see", "said": "say",
    "told": "tell", "felt": "feel", "left": "leave", "kept": "keep",
    "slept": "sleep", "ran": "run", "came": "come", "became": "become",
    "began": "begin", "begun": "begin", "drank": "drink", "drunk": "drink",
    "ate": "eat", "eaten": "eat", "wrote": "write", "written": "write",
    "spoke": "speak", "spoken": "speak", "broke": "break", "broken": "break",
    "chose": "choose", "chosen": "choose", "drove": "drive", "driven": "drive",
    "flew": "fly", "flown": "fly", "grew": "grow", "grown": "grow",
    "threw": "throw", "thrown": "throw", "wore": "wear", "worn": "wear",
    "won": "win", "lost": "lose", "paid": "pay", "met": "meet", "sent": "send",
    "spent": "spend", "built": "build", "heard": "hear", "held": "hold",
    "stood": "stand", "understood": "understand", "swam": "swim", "swum": "swim",
    "sang": "sing", "sung": "sing", "drew": "draw", "drawn": "draw",
    "fell": "fall", "fallen": "fall", "rose": "rise", "risen": "rise",
    "lay": "lie", "lain": "lie", "led": "lead", "fed": "feed", "fought": "fight",
}
_CONTRACTIONS = {
    "can't": "can", "cannot": "can", "couldn't": "could", "won't": "will",
    "wouldn't": "would", "shouldn't": "should", "don't": "do", "doesn't": "does",
    "didn't": "do", "isn't": "be", "aren't": "be", "wasn't": "be", "weren't": "be",
    "haven't": "have", "hasn't": "have", "hadn't": "have", "mustn't": "must",
    "needn't": "need", "daren't": "dare",
}


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _entry(word: str, pos: str, cn: str, phonetic: str, src: str) -> dict:
    return {
        "word": word,
        "lemma": word,
        "pos": pos,
        "cn": cn,
        "phonetic": phonetic,
        "src": src,
    }


def load_local(exam: str) -> tuple[dict[str, dict], dict[str, str]]:
    """本地 wordlib + banks → (entries[key], lookup[surface])。"""
    entries: dict[str, dict] = {}
    lookup: dict[str, str] = {}
    wl = read_json(WORDLIB)
    for w in wl.get("words") or []:
        key = str(w.get("key") or w.get("word") or "").strip().lower()
        if not key or " " in key:
            continue
        pos = str(w.get("pos") or "")
        cn = str(w.get("cn") or "")
        phonetic = str(w.get("phonetic") or "")
        for sense in w.get("senses") or []:
            if str(sense.get("level") or "") == exam:
                pos = str(sense.get("pos") or pos)
                cn = str(sense.get("cn") or cn)
                phonetic = str(sense.get("phonetic") or phonetic)
                break
        if not cn:
            continue
        entries.setdefault(key, _entry(key, pos, cn, phonetic, "wordlib"))
        lookup[key] = key
    banks = read_json(BANKS).get("banks") or {}
    for arr in banks.values():
        for item in arr or []:
            en = str(item.get("en") or "").strip()
            key = en.lower()
            if not key or " " in key or not key.replace("-", "").isalpha():
                continue
            cn = str(item.get("cn") or "").strip()
            if not cn:
                continue
            entries.setdefault(
                key,
                _entry(
                    key,
                    str(item.get("pos") or ""),
                    cn,
                    str(item.get("phonetic") or ""),
                    "banks",
                ),
            )
            lookup.setdefault(key, key)
    return entries, lookup


def lemma_candidates(surface: str) -> list[str]:
    s = surface.lower().strip()
    s = s.replace("’", "'")
    if s.endswith("'s"):
        s = s[:-2]
    if s in _CONTRACTIONS:
        return [_CONTRACTIONS[s]]
    if s in _IRREGULAR:
        return [_IRREGULAR[s]]
    out: list[str] = []

    def add(*xs: str) -> None:
        for x in xs:
            if x and x not in out and x != s:
                out.append(x)

    if s.endswith("ies") and len(s) > 4:
        add(s[:-3] + "y")
    if s.endswith("ied") and len(s) > 4:
        add(s[:-3] + "y")
    if s.endswith("es") and len(s) > 3:
        add(s[:-2], s[:-1])
    if s.endswith("s") and len(s) > 2:
        add(s[:-1])
    if s.endswith("ed") and len(s) > 3:
        base = s[:-2]
        add(base, base + "e", base[:-1] if len(base) > 2 and base[-1] == base[-2] else "")
    if s.endswith("ing") and len(s) > 4:
        base = s[:-3]
        add(base, base + "e", base[:-1] if len(base) > 2 and base[-1] == base[-2] else "")
    if s.endswith("er") and len(s) > 3:
        add(s[:-2], s[:-2] + "e")
    if s.endswith("est") and len(s) > 4:
        add(s[:-3], s[:-3] + "e")
    if s.endswith("ly") and len(s) > 3:
        add(s[:-2])
    return out


def resolve_local(surface: str, entries: dict[str, dict], lookup: dict[str, str]) -> str | None:
    s = surface.lower().replace("’", "'")
    if s in lookup:
        return lookup[s]
    for cand in lemma_candidates(s):
        if cand in lookup:
            return lookup[cand]
        if cand in entries:
            return cand
    return None


def tokenize(text: str) -> list[str]:
    return [m.group(0).lower().replace("’", "'") for m in TOKEN_RE.finditer(text)]


def context_for(surface: str, text: str, width: int = 80) -> str:
    m = re.search(rf"(?<![A-Za-z]){re.escape(surface)}(?![A-Za-z])", text, re.I)
    if not m:
        return ""
    start = max(0, m.start() - width)
    end = min(len(text), m.end() + width)
    return re.sub(r"\s+", " ", text[start:end]).strip()
