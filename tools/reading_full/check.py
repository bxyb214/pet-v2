"""产物与覆盖率校验。"""
from __future__ import annotations

import json
from pathlib import Path

from . import analyze, lexicon, llm, words
from .parse import ParsedTest

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "frontend" / "public" / "data"


def _out_dir(exam: str) -> Path:
    return OUT if exam == "pet" else OUT / "ket"


def check_exam(exam: str, parsed: list[ParsedTest], *, strict: bool = False) -> dict:
    failures: list[str] = []
    warnings: list[str] = []
    cache_ok = 0
    for test in parsed:
        cache = analyze.load_part_cache(exam, test.ref.no)
        cparts = cache.get("parts") if isinstance(cache.get("parts"), dict) else {}
        for part in test.parts:
            cp = cparts.get(str(part.part)) or {}
            h = llm.prompt_hash(analyze.PROMPT_VERSION, exam, part.kind, part.text)
            if not cp.get("analysis"):
                failures.append(f"{exam} Test {test.ref.no} Part {part.part} 缺分析")
                continue
            if cp.get("hash") != h:
                warnings.append(f"{exam} Test {test.ref.no} Part {part.part} 分析 hash 已过期")
            if len(cp.get("phrases") or []) < analyze.MIN_PHRASES:
                n = len(cp.get("phrases") or [])
                warnings.append(f"{exam} Test {test.ref.no} Part {part.part} 短语仅 {n} 条")
            cache_ok += 1

    lex = lexicon.load_lexicon(exam)
    entries = lex.get("entries") if isinstance(lex.get("entries"), dict) else {}
    lookup = lex.get("lookup") if isinstance(lex.get("lookup"), dict) else {}
    surfaces: set[str] = set()
    for test in parsed:
        for part in test.parts:
            surfaces.update(words.tokenize(part.text))
    missing = sorted(s for s in surfaces if s not in lookup or lookup[s] not in entries)
    ratio = (len(surfaces) - len(missing)) / len(surfaces) if surfaces else 1.0
    if ratio < 0.995:
        failures.append(f"{exam} 词表覆盖 {ratio:.2%} < 99.5%（缺 {len(missing)}）")
    elif missing:
        warnings.append(f"{exam} 词表覆盖 {ratio:.2%}，未收录 {len(missing)} 个词形")

    base = _out_dir(exam)
    index_path = base / "reading-full-index.json"
    if not index_path.exists():
        failures.append(f"{exam} 缺前端索引 {index_path}")
    else:
        index = json.loads(index_path.read_text(encoding="utf-8"))
        if index.get("meta", {}).get("tests") != len(parsed):
            got = index.get("meta", {}).get("tests")
            failures.append(f"{exam} 索引套数 {got} != {len(parsed)}")
        for t in index.get("tests") or []:
            p = base / "reading-full" / f"{t['no']}.json"
            if not p.exists():
                failures.append(f"{exam} 缺全文文件 {p}")
    vocab_path = base / "reading-vocab.json"
    if not vocab_path.exists():
        failures.append(f"{exam} 缺词表 {vocab_path}")

    return {
        "exam": exam,
        "tests": len(parsed),
        "parts": sum(len(t.parts) for t in parsed),
        "analysis_ok": cache_ok,
        "surfaces": len(surfaces),
        "coverage": ratio,
        "missing": missing[:50],
        "failures": failures,
        "warnings": warnings,
    }


def print_report(reports: list[dict], *, strict: bool = False) -> int:
    bad = 0
    for r in reports:
        print(
            f"[{r['exam']}] {r['tests']} 套 / {r['parts']} Part；分析 {r['analysis_ok']}；"
            f"词形 {r['surfaces']}，覆盖 {r['coverage']:.2%}"
        )
        for msg in r["failures"]:
            print("  ✗", msg)
        for msg in r["warnings"]:
            print("  !", msg)
        if r["missing"]:
            print("  未收录示例：", ", ".join(r["missing"][:20]))
        bad += len(r["failures"]) + (len(r["warnings"]) if strict else 0)
    return bad
