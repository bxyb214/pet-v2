"""阅读全文目录：书 → Test → testNo 的映射与校验。

目录源：data-src/english/reading-full-catalog.json
句子数据：frontend/public/data/{reading.json,ket/reading.json}（可能尚未构建）
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = ROOT / "data-src" / "english" / "reading-full-catalog.json"
READING_PATHS = {
    "pet": ROOT / "frontend" / "public" / "data" / "reading.json",
    "ket": ROOT / "frontend" / "public" / "data" / "ket" / "reading.json",
}
EXAMS = ("pet", "ket")


@dataclass(frozen=True)
class Book:
    exam: str
    id: str
    name: str
    desc: str
    root: Path
    dir: str
    file: str
    test_base: int
    tests: int
    sentence: bool
    part_kinds: dict[int, str]


@dataclass(frozen=True)
class TestRef:
    exam: str
    book: Book
    local_no: int
    no: int
    title: str
    note: str
    sentence: bool
    path: Path
    part_kinds: dict[int, str]

    @property
    def full_only(self) -> bool:
        return not self.sentence


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return data if isinstance(data, dict) else {}


def load_catalog() -> dict[str, list[Book]]:
    raw = _read_json(CATALOG_PATH)
    exams = raw.get("exams")
    if not isinstance(exams, dict):
        raise SystemExit(f"目录文件缺少 exams：{CATALOG_PATH}")
    out: dict[str, list[Book]] = {}
    for exam in EXAMS:
        spec = exams.get(exam) or {}
        root = (ROOT / str(spec.get("root", ""))).resolve()
        file_tpl = str(spec.get("file", ""))
        kinds_raw = spec.get("part_kinds") or {}
        kinds = {int(k): str(v) for k, v in kinds_raw.items()}
        books: list[Book] = []
        for item in spec.get("books") or []:
            books.append(
                Book(
                    exam=exam,
                    id=str(item["id"]),
                    name=str(item["name"]),
                    desc=str(item.get("desc", "")),
                    root=root,
                    dir=str(item["dir"]),
                    file=file_tpl,
                    test_base=int(item.get("test_base", 1)),
                    tests=int(item.get("tests", 0)),
                    sentence=bool(item.get("sentence", True)),
                    part_kinds=kinds,
                )
            )
        out[exam] = books
    return out


def load_reading_index(exam: str) -> dict[int, dict]:
    """reading.json 的 testNo → {book,title,note,parts:{part:kind}}；缺失返回空。"""
    data = _read_json(READING_PATHS[exam])
    out: dict[int, dict] = {}
    for t in data.get("tests") or []:
        try:
            no = int(t.get("no"))
        except (TypeError, ValueError):
            continue
        parts = {}
        for p in t.get("parts") or []:
            try:
                parts[int(p.get("part"))] = str(p.get("kind") or "")
            except (TypeError, ValueError):
                continue
        out[no] = {
            "book": str(t.get("book") or ""),
            "title": str(t.get("title") or f"Test {no}"),
            "note": str(t.get("note") or ""),
            "parts": parts,
        }
    return out


def iter_tests(
    exam: str, *, only: set[int] | None = None, book: str | None = None
) -> list[TestRef]:
    books = load_catalog()[exam]
    reading = load_reading_index(exam)
    refs: list[TestRef] = []
    seen: set[int] = set()
    for b in books:
        if book and b.id != book:
            continue
        for i in range(b.tests):
            local_no = i + 1
            no = b.test_base + i
            if no in seen:
                raise SystemExit(f"{exam} testNo 重复：{no}（{b.id}）")
            seen.add(no)
            if only and no not in only:
                continue
            path = b.root / b.dir / f"Test{local_no}" / b.file.format(n=local_no)
            meta = reading.get(no) or {}
            parts = dict(b.part_kinds)
            parts.update({int(k): v for k, v in (meta.get("parts") or {}).items() if v})
            refs.append(
                TestRef(
                    exam=exam,
                    book=b,
                    local_no=local_no,
                    no=no,
                    title=str(meta.get("title") or f"Test {local_no}"),
                    note=str(meta.get("note") or ""),
                    sentence=bool(b.sentence),
                    path=path,
                    part_kinds=parts,
                )
            )
    return refs


def all_books() -> dict[str, list[Book]]:
    return load_catalog()
