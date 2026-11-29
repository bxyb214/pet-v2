#!/usr/bin/env python3
"""构建跨级别单词总库：data-src → frontend/public/data/wordlib.json

用法：
  backend/.venv/Scripts/python.exe tools/build_wordlib.py --dry
  backend/.venv/Scripts/python.exe tools/build_wordlib.py

数据范围（2026-11-30 与用户确认）：
- KET / PET / FCE 的「必默」「高频」两库，仅收单词（不含含空格的短语）；
- 初中英语两本词书（data-src/教材/初中英语/*.json，本地资料、不入 git）；
- PET / KET 词条用《PET核心词图解+联想巧记速练》更新释义：中文释义 / 音标 / 词性
  以书为准，例句只补空；释义明显是 OCR 脏数据时保留原释义并计数。

输出结构：
{
  "schema": 1, "generated": "…", "levels": [{id,name}],
  "meta": {words, senses, by_level, by_src, skipped…, pet_book…},
  "words": [{
     key, word, levels[], phonetic, pos, cn, example, example_cn,
     collocation, memory_tip, derivative, synonym, antonym,
     sources[], senses[{level, src, …}]
  }]
}
同一个英文跨级别 / 跨词书合并为一条，levels 记录出现过的级别，senses 保留各来源释义。

教材目录缺失时只跳过该来源并打印提示，不中断构建；`--dry` 只校验不写文件。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vocab_source import (
    apply_book_fields,
    book_entry,
    is_single_word,
    load_pet_book,
    norm_word,
    normalize_phonetic,
    parse_pos_meaning,
    split_example,
    text,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "frontend" / "public" / "data" / "wordlib.json"
PET_BOOK = ROOT / "data-src" / "教材" / "PET" / "PET核心词图解+联想巧记速练.json"
JUNIOR_DIR = ROOT / "data-src" / "教材" / "初中英语"

LEVELS = [
    {"id": "ket", "name": "KET"},
    {"id": "pet", "name": "PET"},
    {"id": "fce", "name": "FCE"},
    {"id": "junior", "name": "初中英语"},
]
LEVEL_ORDER = {level["id"]: i for i, level in enumerate(LEVELS)}
# 展示 / 释义优先级：PET 词条经过核心词书回填，优先于 KET，最后才是初中英语
SENSE_PRIORITY = {"pet": 0, "ket": 1, "fce": 2, "junior": 3}

XLSX_SOURCES = [
    {"exam": "ket", "level": "ket", "path": ROOT / "data-src/english/ket/words.xlsx"},
    {"exam": "pet", "level": "pet", "path": ROOT / "data-src/english/pet/words.xlsx"},
    {"exam": "fce", "level": "fce", "path": ROOT / "data-src/english/fce/words.xlsx"},
]
SHEETS = [("必默", "必默"), ("高频", "高频")]
SENSE_FIELDS = (
    "pos",
    "cn",
    "phonetic",
    "example",
    "example_cn",
    "collocation",
    "memory_tip",
    "derivative",
    "synonym",
    "antonym",
    "synonym_antonym",
)
TOP_FIELDS = ("phonetic", "pos", "cn", "collocation", "memory_tip", "derivative", "synonym", "antonym", "synonym_antonym")


def rows_of(worksheet) -> list[dict[str, Any]]:
    it = worksheet.iter_rows(values_only=True)
    try:
        header = next(it)
    except StopIteration:
        return []
    names = [text(cell) for cell in header]
    rows: list[dict[str, Any]] = []
    for row in it:
        record = {names[i]: row[i] for i in range(min(len(names), len(row))) if names[i]}
        if any(text(value) for value in record.values()):
            rows.append(record)
    return rows


def blank_sense(level: str, src: str) -> dict[str, Any]:
    sense: dict[str, Any] = {"level": level, "src": src}
    for field in SENSE_FIELDS:
        sense[field] = ""
    return sense


def merge_sense(target: dict[str, Any], source: dict[str, Any]) -> None:
    """同一来源的重复词：空字段互补；释义都非空时保留更长的一条。"""
    for field in SENSE_FIELDS:
        old = text(target.get(field))
        new = text(source.get(field))
        if new and (not old or (field == "cn" and len(new) > len(old))):
            target[field] = new


def xlsx_senses(stats: Counter) -> list[tuple[str, dict[str, Any]]]:
    book = load_pet_book(PET_BOOK)
    if not book:
        print(f"提示：未找到 PET 核心词书 {PET_BOOK}，PET/KET 释义只用词库模板原值")
    out: list[tuple[str, dict[str, Any]]] = []
    for source in XLSX_SOURCES:
        path: Path = source["path"]
        if not path.exists():
            print(f"警告：缺少词库文件 {path}，跳过 {source['exam']}")
            stats["missing_sources"] += 1
            continue
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            for sheet, bank in SHEETS:
                if sheet not in workbook.sheetnames:
                    print(f"警告：{path.name} 缺少工作表「{sheet}」")
                    continue
                for row in rows_of(workbook[sheet]):
                    word = text(row.get("英文"))
                    cn = text(row.get("中文"))
                    if not word or not cn:
                        stats["skipped_empty"] += 1
                        continue
                    if not is_single_word(word):
                        stats["skipped_phrase"] += 1
                        continue
                    sense = blank_sense(source["level"], f"{source['exam']}:{bank}")
                    sense.update(
                        pos=text(row.get("词性")),
                        cn=cn,
                        phonetic=normalize_phonetic(row.get("音标")),
                        example=text(row.get("英文例句")),
                        example_cn=text(row.get("例句中文")),
                        collocation=text(row.get("用法/辨析")),
                    )
                    if source["level"] in ("ket", "pet"):
                        entry = book_entry(book, word)
                        if entry:
                            stats["book_matched"] += 1
                            result = apply_book_fields(sense, entry)
                            sense["book"] = text(entry.get("source")) or "PET核心词图解+联想巧记速练"
                            if result["definition"]:
                                stats["book_updated"] += 1
                            if result["dirty"]:
                                stats["book_dirty"] += 1
                            if result["example"]:
                                stats["book_example"] += 1
                    stats["by_src"][sense["src"]] += 1
                    out.append((word, sense))
        finally:
            workbook.close()
    return out


def junior_senses(stats: Counter) -> list[tuple[str, dict[str, Any]]]:
    if not JUNIOR_DIR.exists():
        print(f"提示：未找到初中英语词书目录 {JUNIOR_DIR}，跳过 junior")
        stats["missing_sources"] += 1
        return []
    out: list[tuple[str, dict[str, Any]]] = []
    for path in sorted(JUNIOR_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        source = text(data.get("source")) or path.stem
        src = f"junior:{source}"
        seen: dict[str, tuple[str, dict[str, Any]]] = {}
        for entry in data.get("entries") or []:
            word = text(entry.get("word"))
            if not word:
                stats["skipped_empty"] += 1
                continue
            if not is_single_word(word):
                stats["skipped_phrase"] += 1
                continue
            pos, cn = parse_pos_meaning(entry.get("pos_meaning"))
            if not cn:
                stats["skipped_empty"] += 1
                continue
            example, example_cn = split_example(entry.get("example"), word)
            sense = blank_sense("junior", src)
            sense.update(
                pos=pos,
                cn=cn,
                phonetic=normalize_phonetic(entry.get("phonetic")),
                example=example,
                example_cn=example_cn,
                collocation=text(entry.get("collocation")),
                memory_tip=text(entry.get("memory_tip")),
                derivative=text(entry.get("derivative")),
                synonym_antonym=text(entry.get("synonym_antonym")),
            )
            key = norm_word(word)
            if key in seen:
                merge_sense(seen[key][1], sense)
                stats["merged_duplicates"] += 1
            else:
                seen[key] = (word, sense)
        print(f"初中英语词书：{source} → {len(seen)} 词")
        stats["by_src"][src] += len(seen)
        out.extend(seen.values())
    return out


def source_rank(sense: dict[str, Any]) -> int:
    return SENSE_PRIORITY.get(sense["level"], len(LEVELS))


def compact(sense: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in sense.items() if value not in (None, "", [])}


def build(senses: list[tuple[str, dict[str, Any]]], stats: Counter) -> dict[str, Any]:
    words: dict[str, dict[str, Any]] = {}
    for word, sense in senses:
        key = norm_word(word)
        entry = words.get(key)
        if entry is None:
            entry = {"key": key, "word": word, "levels": [], "senses": [], "_rank": source_rank(sense)}
            words[key] = entry
        rank = source_rank(sense)
        if rank < entry["_rank"]:
            entry["word"] = word
            entry["_rank"] = rank
        if sense["level"] not in entry["levels"]:
            entry["levels"].append(sense["level"])
        entry["senses"].append(sense)

    output: list[dict[str, Any]] = []
    for entry in words.values():
        entry["senses"].sort(key=lambda item: (source_rank(item), item["src"]))
        entry["levels"].sort(key=lambda level: LEVEL_ORDER.get(level, len(LEVELS)))
        if not any(item.get("cn") for item in entry["senses"]):
            stats["skipped_no_definition"] += 1
            continue
        for field in TOP_FIELDS:
            value = next((text(item.get(field)) for item in entry["senses"] if text(item.get(field))), "")
            if value:
                entry[field] = value
        example = next(
            (item for item in entry["senses"] if item.get("example") or item.get("example_cn")),
            None,
        )
        if example is not None:
            if example.get("example"):
                entry["example"] = example["example"]
            if example.get("example_cn"):
                entry["example_cn"] = example["example_cn"]
        sources = {item["src"] for item in entry["senses"]}
        if any(item.get("book") for item in entry["senses"]):
            sources.add("pet-book")
        entry["sources"] = sorted(sources)
        entry["senses"] = [compact(item) for item in entry["senses"]]
        entry.pop("_rank", None)
        output.append(entry)
        for level in entry["levels"]:
            stats["by_level"][level] += 1

    output.sort(key=lambda item: item["key"])
    stats["words"] = len(output)
    stats["senses"] = sum(len(item["senses"]) for item in output)
    return {"schema": 1, "generated": date.today().isoformat(), "levels": LEVELS, "meta": {}, "words": output}


def validate(doc: dict[str, Any]) -> None:
    keys = [item["key"] for item in doc["words"]]
    assert len(keys) == len(set(keys)), "总库出现重复 key"
    assert keys == sorted(keys), "总库未按 key 排序"
    valid_levels = {level["id"] for level in LEVELS}
    for item in doc["words"]:
        assert item["key"] and not any(ch.isspace() for ch in item["key"]), f"非法 key: {item['key']}"
        assert item["key"] == norm_word(item["key"]), f"key 未规范化: {item['key']}"
        assert item["levels"], f"{item['key']} 缺少 levels"
        assert set(item["levels"]) <= valid_levels, f"{item['key']} levels 非法"
        assert item["senses"], f"{item['key']} 缺少 senses"
        assert item.get("cn"), f"{item['key']} 缺少释义"
        for sense in item["senses"]:
            assert sense["level"] in valid_levels, f"{item['key']} sense level 非法"
            assert sense.get("src"), f"{item['key']} sense 缺少 src"
    assert doc["meta"]["words"] == len(doc["words"]), "meta.words 与条目数不一致"
    assert doc["meta"]["senses"] == sum(len(item["senses"]) for item in doc["words"]), "meta.senses 不一致"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只构建校验，不写文件")
    args = ap.parse_args()

    stats: Counter = Counter()
    stats["by_level"] = Counter()
    stats["by_src"] = Counter()
    senses = xlsx_senses(stats) + junior_senses(stats)
    doc = build(senses, stats)
    doc["meta"] = {
        "words": stats["words"],
        "senses": stats["senses"],
        "by_level": {level["id"]: stats["by_level"][level["id"]] for level in LEVELS},
        "by_src": dict(sorted(stats["by_src"].items())),
        "skipped_phrase": stats["skipped_phrase"],
        "skipped_empty": stats["skipped_empty"],
        "skipped_no_definition": stats["skipped_no_definition"],
        "merged_duplicates": stats["merged_duplicates"],
        "missing_sources": stats["missing_sources"],
        "pet_book": {
            "levels": ["ket", "pet"],
            "matched": stats["book_matched"],
            "updated": stats["book_updated"],
            "dirty_skipped": stats["book_dirty"],
            "example_filled": stats["book_example"],
        },
    }
    validate(doc)

    by_level = " · ".join(f"{level['name']} {stats['by_level'][level['id']]}" for level in LEVELS)
    print(f"总库：{stats['words']} 词 / {stats['senses']} 条释义来源（{by_level}）")
    print(
        f"跳过：短语 {stats['skipped_phrase']} · 空词条 {stats['skipped_empty']} · "
        f"无释义 {stats['skipped_no_definition']}；同来源重复合并 {stats['merged_duplicates']}"
    )
    print(
        f"核心词书回填（KET/PET）：命中 {stats['book_matched']} · 释义更新 {stats['book_updated']} · "
        f"脏释义跳过 {stats['book_dirty']} · 补空例句 {stats['book_example']}"
    )
    if args.dry:
        print("dry run，未写出")
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"已写出 {OUT}（{OUT.stat().st_size // 1024} KB）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
