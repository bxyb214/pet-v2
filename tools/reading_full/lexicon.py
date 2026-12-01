"""离线生成：级别词表（全量词形释义 + lookup，可人工审校）。"""
from __future__ import annotations

import json
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

from . import llm, words
from .parse import ParsedTest

ROOT = Path(__file__).resolve().parents[2]
AI_DIR = ROOT / "data-src" / "english" / "reading-ai"
LEVEL = {"pet": "B1", "ket": "A2"}


def _today() -> str:
    return date.today().isoformat()


def _atomic_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _s(v: object, limit: int = 500) -> str:
    if not isinstance(v, str):
        return ""
    return re.sub(r"\s+", " ", v).strip()[:limit]


def load_lexicon(exam: str) -> dict:
    try:
        data = json.loads((AI_DIR / exam / "lexicon.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {"schema": 1, "exam": exam, "entries": {}, "lookup": {}, "meta": {}}


def _word_prompt(exam: str, items: list[dict]) -> str:
    level = LEVEL.get(exam, "B1")
    return f"""你是 KET/PET 英语词典编辑。为下列在 {exam.upper()}（{level}）真题阅读中出现的单词/词形给出适合该级别学习者的中文释义。
只输出一个 JSON 对象，不要 Markdown、不要额外解释。格式：
{{"items":{{"<原样单词>":{{"lemma":"规范原形","pos":"n./v./adj./adv./prep./pron./conj./num./det.","phonetic":"可选，不确定就空字符串","cn":"不超过20字的中文释义"}}}}}}

单词与上下文：
{json.dumps(items, ensure_ascii=False)}
"""


def _word_entries(raw: object, surfaces: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    items = raw.get("items") if isinstance(raw, dict) else None
    if isinstance(items, dict):
        pairs = items.items()
    elif isinstance(items, list):
        pairs = ((x.get("w") or x.get("word"), x) for x in items if isinstance(x, dict))
    else:
        pairs = []
    wanted = {s.lower() for s in surfaces}
    for key, val in pairs:
        if not isinstance(val, dict) or not isinstance(key, str):
            continue
        surface = key.strip().lower().replace("’", "'")
        if surface not in wanted:
            continue
        cn = _s(val.get("cn"), 200)
        if not cn:
            continue
        lemma = _s(val.get("lemma"), 64).lower().replace("’", "'") or surface
        out[surface] = {
            "lemma": lemma,
            "pos": _s(val.get("pos"), 20),
            "cn": cn,
            "phonetic": _s(val.get("phonetic"), 80),
        }
    return out


def analyze_words(
    provider: llm.Provider,
    exam: str,
    parsed: list[ParsedTest],
    *,
    force: bool = False,
    dry: bool = False,
    batch_words: int = 60,
    workers: int = 3,
    retry: int = 3,
    timeout: float = 60.0,
    max_requests: int | None = None,
    partial: bool = False,
) -> dict:
    local_entries, local_lookup = words.load_local(exam)
    cache = load_lexicon(exam)
    entries: dict[str, dict] = {}
    for k, v in (cache.get("entries") or {}).items():
        if isinstance(v, dict) and v.get("cn"):
            entries[str(k)] = v
    lookup: dict[str, str] = {}
    for k, v in (cache.get("lookup") or {}).items():
        lookup[str(k)] = str(v)
    # 本地词表优先覆盖同 key
    entries.update(local_entries)
    lookup.update(local_lookup)

    text_by_surface: dict[str, str] = {}
    for test in parsed:
        for part in test.parts:
            for tok in words.tokenize(part.text):
                text_by_surface.setdefault(tok, part.text)

    missing: list[str] = []
    for surface in sorted(text_by_surface):
        resolved = words.resolve_local(surface, entries, lookup)
        if resolved:
            lookup[surface] = resolved
        elif force or surface not in lookup:
            missing.append(surface)

    if dry:
        return {
            "words": len(text_by_surface),
            "covered": len(text_by_surface) - len(missing),
            "missing": len(missing),
            "requests": math.ceil(len(missing) / max(1, batch_words)),
        }
    if max_requests is not None:
        batches_allowed = max(0, max_requests)
    else:
        batches_allowed = None
    batches = [missing[i : i + batch_words] for i in range(0, len(missing), batch_words)]
    if batches_allowed is not None:
        batches = batches[:batches_allowed]
    # 只跑部分套题（--only/--book/--limit）时不能按这批文本裁剪，否则会丢掉其它套的释义
    surfaces: set[str] | None = None if partial else set(text_by_surface)
    if not batches:
        _save_lexicon(exam, entries, lookup, provider, surfaces)
        return {"words": len(text_by_surface), "missing": len(missing), "requests": 0, "failed": 0}

    def work(batch: list[str]) -> dict:
        items = [{"w": s, "ctx": words.context_for(s, text_by_surface[s])} for s in batch]
        data, _ = llm.chat_json(
            provider,
            _word_prompt(exam, items),
            max_tokens=2600,
            temperature=0.2,
            retry=retry,
            timeout=timeout,
        )
        return _word_entries(data, batch)

    done = failed = 0
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = {ex.submit(work, b): b for b in batches}
        for fut in as_completed(futs):
            try:
                result = fut.result()
                for surface, item in result.items():
                    lemma = item["lemma"]
                    if lemma not in entries or (force and entries[lemma].get("src") == "ai"):
                        entries[lemma] = {
                            "word": lemma,
                            "lemma": lemma,
                            "pos": item.get("pos", ""),
                            "cn": item.get("cn", ""),
                            "phonetic": item.get("phonetic", ""),
                            "src": "ai",
                        }
                    lookup[surface] = lemma
                done += 1
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print(f"  ! 词表批次失败：{exc}")
    _save_lexicon(exam, entries, lookup, provider, surfaces)
    return {
        "words": len(text_by_surface),
        "missing": len(missing),
        "requests": len(batches),
        "failed": failed,
    }


def _save_lexicon(
    exam: str,
    entries: dict[str, dict],
    lookup: dict[str, str],
    provider: llm.Provider,
    surfaces: set[str] | None = None,
) -> None:
    if surfaces is not None:
        lookup = {k: v for k, v in lookup.items() if k in surfaces}
    refs = {v for v in lookup.values() if v in entries}
    pruned = {k: entries[k] for k in sorted(refs)}
    data = {
        "schema": 1,
        "exam": exam,
        "built": _today(),
        "entries": pruned,
        "lookup": dict(sorted(lookup.items())),
        "meta": {"entries": len(pruned), "lookup": len(lookup), "model": provider.label()},
    }
    _atomic_json(AI_DIR / exam / "lexicon.json", data)
