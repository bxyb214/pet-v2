"""离线生成：Part 语法分析/短语 + 级别词表。"""
from __future__ import annotations

import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

from . import llm
from .parse import ParsedTest, Part

ROOT = Path(__file__).resolve().parents[2]
AI_DIR = ROOT / "data-src" / "english" / "reading-ai"
LEVEL = {"pet": "B1", "ket": "A2"}
PROMPT_VERSION = "v1"
MAX_PHRASES = 20
MIN_PHRASES = 10
_CACHE_LOCK = threading.Lock()


def _today() -> str:
    return date.today().isoformat()


def _atomic_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _cache_path(exam: str, no: int) -> Path:
    return AI_DIR / exam / f"{no}.json"


def load_part_cache(exam: str, no: int) -> dict:
    try:
        data = json.loads(_cache_path(exam, no).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {"schema": 1, "exam": exam, "test_no": no, "parts": {}, "meta": {}}


def _s(v: object, limit: int = 500) -> str:
    if not isinstance(v, str):
        return ""
    return re.sub(r"\s+", " ", v).strip()[:limit]


def _rows(v: object) -> list:
    return v if isinstance(v, list) else []


def _norm(s: str) -> str:
    s = s.replace("’", "'").lower()
    s = re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", s)
    return re.sub(r"\s+", " ", s)


def _analysis(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    out = {
        "overview": _s(raw.get("overview"), 400),
        "structure": [],
        "sentences": [],
        "grammar": [],
        "tips": [_s(x, 300) for x in _rows(raw.get("tips")) if _s(x)][:6],
    }
    for x in _rows(raw.get("structure"))[:10]:
        if isinstance(x, dict) and (_s(x.get("cn")) or _s(x.get("label"))):
            out["structure"].append({"label": _s(x.get("label"), 60), "cn": _s(x.get("cn"), 400)})
    for x in _rows(raw.get("sentences"))[:8]:
        if isinstance(x, dict) and (_s(x.get("en")) or _s(x.get("analysis"))):
            out["sentences"].append(
                {
                    "en": _s(x.get("en"), 800),
                    "type": _s(x.get("type"), 160),
                    "analysis": _s(x.get("analysis"), 800),
                    "cn": _s(x.get("cn"), 800),
                }
            )
    for x in _rows(raw.get("grammar"))[:10]:
        if isinstance(x, dict) and (_s(x.get("point")) or _s(x.get("explain"))):
            out["grammar"].append(
                {
                    "point": _s(x.get("point"), 120),
                    "example": _s(x.get("example"), 400),
                    "explain": _s(x.get("explain"), 700),
                }
            )
    if not any((out["overview"], out["structure"], out["sentences"], out["grammar"], out["tips"])):
        return None
    return out


def _phrases(raw: object, text: str) -> list[dict]:
    flat = re.sub(r"\s+", " ", text.replace("’", "'")).lower()
    out: list[dict] = []
    seen: set[str] = set()
    for x in _rows(raw):
        if not isinstance(x, dict):
            continue
        en = _s(x.get("en"), 64)
        cn = _s(x.get("cn"), 160)
        if not en or not cn:
            continue
        key = _norm(en)
        if not key or key in seen:
            continue
        if key not in flat:
            continue
        seen.add(key)
        out.append({"en": en, "cn": cn, "pos": _s(x.get("pos"), 20) or "phr."})
        if len(out) >= MAX_PHRASES:
            break
    return out


def _part_prompt(exam: str, part: Part, *, compact: bool = False) -> str:
    level = LEVEL.get(exam, "B1")
    limits = (
        "1. overview 1-2 句；structure 2-4 段；sentences 3 个；grammar 4 个；tips 1-3 条。"
        if compact
        else "1. overview 1-2 句；structure 2-8 段；sentences 3-6 个；grammar 4-8 个；tips 1-4 条。"
    )
    return f"""你是 KET/PET 阅读教研老师。请对下面这篇 {exam.upper()}（{level}）阅读 Part 做全文语法分析，并提取重点短语。
忽略题干、选项、题号和页眉噪声，只分析文章正文；如果这段包含多个通知/告示，也按整体处理。

只输出一个 JSON 对象，不要 Markdown、不要额外解释。格式：
{{"analysis":{{"overview":"全文主旨与难度，1-2句","structure":[{{"label":"第1段","cn":"段意"}}],"sentences":[{{"en":"文中关键句/长难句","type":"长难句类型","analysis":"主谓宾、从句、非谓语等结构拆解","cn":"中文翻译"}}],"grammar":[{{"point":"语法点名称","example":"文中的例子","explain":"面向考生的中文解释"}}],"tips":["阅读/易错提示"]}},"phrases":[{{"en":"原文中逐字出现的短语","cn":"中文释义","pos":"phr."}}]}}

要求：
{limits}
2. phrases 10-20 个，en 必须逐字出现在下面的原文中（忽略大小写与换行）。
3. 中文面向 KET/PET 学生，简洁、准确，不编造原文没有的内容。

Part 类型：{part.kind}
原文：
{part.text}
"""


def analyze_part(
    provider: llm.Provider,
    exam: str,
    part: Part,
    *,
    max_tokens: int = 5000,
    retry: int = 3,
    timeout: float = 60.0,
) -> dict:
    try:
        data, usage = llm.chat_json(
            provider,
            _part_prompt(exam, part),
            max_tokens=max_tokens,
            temperature=0.2,
            retry=retry,
            timeout=timeout,
        )
    except llm.AuthError:
        raise
    except llm.LLMError:
        # 长文可能被截断：用更短的输出要求再试一次，避免整 Part 失败
        data, usage = llm.chat_json(
            provider,
            _part_prompt(exam, part, compact=True),
            max_tokens=max(max_tokens, 6000),
            temperature=0.1,
            retry=1,
            timeout=timeout,
        )
    analysis = _analysis(data.get("analysis") if isinstance(data, dict) else None)
    if analysis is None:
        raise llm.LLMError("返回缺少 analysis")
    phrases = _phrases(data.get("phrases"), part.text)
    if len(phrases) < MIN_PHRASES:
        # 一次补全重试
        data2, usage2 = llm.chat_json(
            provider,
            _part_prompt(exam, part, compact=True) + "\n注意：phrases 必须给满 10-20 个。",
            max_tokens=max_tokens,
            temperature=0.3,
            retry=retry,
            timeout=timeout,
        )
        more = _phrases(data2.get("phrases"), part.text)
        if len(more) > len(phrases):
            phrases = more
        usage = usage2 or usage
    return {"analysis": analysis, "phrases": phrases, "usage": usage or {}}


def analyze_parts(
    provider: llm.Provider,
    parsed: list[ParsedTest],
    *,
    force: bool = False,
    dry: bool = False,
    workers: int = 3,
    max_tokens: int = 5000,
    retry: int = 3,
    timeout: float = 60.0,
    max_requests: int | None = None,
) -> dict:
    tasks: list[tuple[ParsedTest, Part, str]] = []
    for test in parsed:
        cache = load_part_cache(test.ref.exam, test.ref.no)
        cparts = cache.get("parts") if isinstance(cache.get("parts"), dict) else {}
        for part in test.parts:
            h = llm.prompt_hash(PROMPT_VERSION, test.ref.exam, part.kind, part.text)
            cp = cparts.get(str(part.part)) or {}
            if not force and cp.get("reviewed"):
                continue
            if not force and cp.get("hash") == h and cp.get("analysis"):
                continue
            tasks.append((test, part, h))
    if dry:
        return {"parts": len(tasks), "requests": len(tasks)}
    if max_requests is not None:
        tasks = tasks[: max(0, max_requests)]
    if not tasks:
        return {"parts": 0, "requests": 0, "failed": 0}

    def work(item: tuple[ParsedTest, Part, str]) -> dict:
        test, part, _ = item
        return analyze_part(
            provider, test.ref.exam, part, max_tokens=max_tokens, retry=retry, timeout=timeout
        )

    done = failed = 0
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = {ex.submit(work, t): t for t in tasks}
        for fut in as_completed(futs):
            test, part, h = futs[fut]
            try:
                result = fut.result()
            except Exception as exc:  # noqa: BLE001 - 逐项记录失败，继续其它套
                with _CACHE_LOCK:
                    cache = load_part_cache(test.ref.exam, test.ref.no)
                    cparts = cache.setdefault("parts", {})
                    cparts.setdefault(str(part.part), {})["error"] = str(exc)[:300]
                    cache["meta"] = {"model": provider.label(), "updated_at": _today()}
                    _atomic_json(_cache_path(test.ref.exam, test.ref.no), cache)
                failed += 1
                continue
            with _CACHE_LOCK:
                cache = load_part_cache(test.ref.exam, test.ref.no)
                cparts = cache.setdefault("parts", {})
                cparts[str(part.part)] = {
                    "hash": h,
                    "kind": part.kind,
                    "analysis": result["analysis"],
                    "phrases": result["phrases"],
                    "reviewed": False,
                    "model": provider.label(),
                    "generated_at": _today(),
                }
                cache["meta"] = {"model": provider.label(), "updated_at": _today()}
                _atomic_json(_cache_path(test.ref.exam, test.ref.no), cache)
            done += 1
    return {"parts": done, "requests": len(tasks), "failed": failed}
