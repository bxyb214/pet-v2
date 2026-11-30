"""把解析结果 + AI 缓存 + 词表缓存写成前端静态 JSON。"""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

from .catalog import EXAMS, Book, load_catalog
from .parse import ParsedTest

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "frontend" / "public" / "data"
AI_DIR = ROOT / "data-src" / "english" / "reading-ai"


def out_dir(exam: str) -> Path:
    return OUT if exam == "pet" else OUT / "ket"


def url_prefix(exam: str) -> str:
    return "/data" if exam == "pet" else "/data/ket"


def _write_json(path: Path, data: object, *, compact: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    if compact:
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    else:
        text = json.dumps(data, ensure_ascii=False, indent=1)
    tmp.write_text(text + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_ai_cache(exam: str, no: int) -> dict:
    try:
        return json.loads((AI_DIR / exam / f"{no}.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def load_lexicon(exam: str) -> dict:
    try:
        data = json.loads((AI_DIR / exam / "lexicon.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _book_entry(b: Book) -> dict:
    return {
        "id": b.id,
        "name": b.name,
        "desc": b.desc,
        "fullOnly": not b.sentence,
    }


def emit_exam(exam: str, parsed: list[ParsedTest]) -> dict:
    today = date.today().isoformat()
    books = load_catalog()[exam]
    prefix = url_prefix(exam)
    index_tests = []
    test_files = {}
    for item in parsed:
        ref = item.ref
        no = ref.no
        cache = load_ai_cache(exam, no)
        cache_parts = cache.get("parts") if isinstance(cache.get("parts"), dict) else {}
        parts = []
        for p in item.parts:
            cp = cache_parts.get(str(p.part)) or {}
            parts.append(
                {
                    "part": p.part,
                    "kind": p.kind,
                    "text": p.text,
                    "analysis": cp.get("analysis"),
                    "phrases": cp.get("phrases") or [],
                }
            )
        test_files[no] = {
            "schema": 1,
            "exam": exam,
            "test_no": no,
            "book": ref.book.id,
            "title": ref.title,
            "note": ref.note,
            "fullOnly": ref.full_only,
            "parts": parts,
            "built": today,
        }
        index_tests.append(
            {
                "no": no,
                "book": ref.book.id,
                "title": ref.title,
                "note": ref.note,
                "sentence": ref.sentence,
                "full": True,
                "fullOnly": ref.full_only,
                "partCount": len(parts),
                "url": f"{prefix}/reading-full/{no}.json",
            }
        )

    index = {
        "schema": 1,
        "exam": exam,
        "built": today,
        "books": [_book_entry(b) for b in books],
        "tests": index_tests,
        "vocab": f"{prefix}/reading-vocab.json",
        "meta": {
            "tests": len(index_tests),
            "parts": sum(len(t["parts"]) for t in test_files.values()),
            "built": today,
        },
    }
    base = out_dir(exam)
    _write_json(base / "reading-full-index.json", index)
    for no, data in test_files.items():
        _write_json(base / "reading-full" / f"{no}.json", data)

    lex = load_lexicon(exam)
    vocab = {
        "schema": 1,
        "exam": exam,
        "built": lex.get("built") or today,
        "entries": lex.get("entries") or {},
        "lookup": lex.get("lookup") or {},
        "meta": lex.get("meta") or {},
    }
    _write_json(base / "reading-vocab.json", vocab)
    return {
        "exam": exam,
        "tests": len(index_tests),
        "parts": index["meta"]["parts"],
        "words": len(vocab["entries"]),
        "lookup": len(vocab["lookup"]),
    }


def emit_all(parsed: dict[str, list[ParsedTest]]) -> list[dict]:
    return [emit_exam(exam, parsed[exam]) for exam in EXAMS if exam in parsed]
