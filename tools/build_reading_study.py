"""PET 阅读精读句子与测验生成（离线 LLM，结果入 data-src/english/reading-study）。

输入是整理后的全文（本地工作文件 `_work/pet-reading-study/fulltext.json`，
由生产 reading_texts 覆盖 + 离线全文兜底导出），按文章长度选 3–5 句重难点句，
每句生成翻译、成分、语法点与 2 道语法选择题；`build_reading_v2.js` 会把这些句子
覆盖进 `reading.json`（旧站数据只读，不改 `../PET`）。

用法：
    python tools/build_reading_study.py --exam pet               # 增量生成（按 hash）
    python tools/build_reading_study.py --only 101 --limit 1    # 先试一套
    python tools/build_reading_study.py --force                 # 忽略缓存全部重做
    python tools/build_reading_study.py --dry                   # 只统计，不联网

LLM 凭据与 reading-full 相同：优先 ANTHROPIC_AUTH_TOKEN + ANTHROPIC_BASE_URL，
其次 PET_LLM_API_KEY；Key 只在内存中使用，不打印、不落盘。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from reading_full import llm  # noqa: E402
from reading_study import generate_part, part_hash, target_count  # noqa: E402

OUT_DIR = ROOT / "data-src" / "english" / "reading-study"
FULLTEXT = ROOT / "_work" / "pet-reading-study" / "fulltext.json"
_LOCK = threading.Lock()


def _today() -> str:
    return date.today().isoformat()


def _cache_path(exam: str, no: int) -> Path:
    return OUT_DIR / exam / f"{no}.json"


def _atomic_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for i in range(6):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows 杀软/编辑器偶发占用
            if i == 5:
                raise
            time.sleep(0.4)


def load_cache(exam: str, no: int) -> dict:
    try:
        data = json.loads(_cache_path(exam, no).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {"schema": 1, "exam": exam, "test_no": no, "parts": {}, "meta": {}}


def _parse_nos(s: str | None) -> set[int] | None:
    return {int(x) for x in s.split(",") if x.strip()} if s else None


def main() -> int:
    ap = argparse.ArgumentParser(description="PET 阅读精读句子/测验生成")
    ap.add_argument("--exam", choices=["pet", "ket"], default="pet")
    ap.add_argument("--only", help="只处理指定 testNo，逗号分隔")
    ap.add_argument("--part", help="只处理指定 Part，逗号分隔")
    ap.add_argument("--limit", type=int, default=0, help="最多处理 N 套")
    ap.add_argument("--force", action="store_true", help="忽略 hash 重新生成")
    ap.add_argument("--dry", action="store_true", help="只统计，不联网、不写文件")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--model")
    ap.add_argument("--provider", choices=["auto", "anthropic", "openai"], default="auto")
    args = ap.parse_args()

    if not FULLTEXT.exists():
        print(f"缺少 {FULLTEXT.relative_to(ROOT)}（整理后的全文工作文件）", file=sys.stderr)
        return 2
    data = json.loads(FULLTEXT.read_text(encoding="utf-8"))
    tests = data.get("tests", [])
    if args.only:
        keep = _parse_nos(args.only) or set()
        tests = [t for t in tests if t["no"] in keep]
    if args.limit:
        tests = tests[: args.limit]
    parts_only = _parse_nos(args.part)

    jobs = []
    total_sent = 0
    for t in tests:
        cache = load_cache(args.exam, t["no"])
        for p in t["parts"]:
            if parts_only and p["part"] not in parts_only:
                continue
            target = target_count(p["word_count"])
            total_sent += target
            old = (cache.get("parts") or {}).get(str(p["part"]))
            jobs.append((t, p, old))
    print(f"{len(tests)} 套 / {len(jobs)} 个 Part；计划生成 {total_sent} 句")
    if args.dry:
        for t, p, old in jobs:
            same = old and old.get("hash") == part_hash(p["text"], target_count(p["word_count"]))
            print(f"  Test {t['no']:>3} P{p['part']} · {p['kind']} · {p['word_count']} 词 · "
                  f"{target_count(p['word_count'])} 句 · {'cached' if same else 'todo'}")
        return 0

    try:
        provider = llm.resolve_provider(args.provider, args.model)
    except llm.MissingKey as exc:
        print(f"! {exc}", file=sys.stderr)
        return 2
    print(f"LLM {provider.label()}")

    by_test: dict[int, dict] = {t["no"]: load_cache(args.exam, t["no"]) for t in tests}
    errors: list[str] = []

    def run(item):
        t, p, old = item
        merged = {**p, **{k: v for k, v in (old or {}).items()
                           if k in ("hash", "sentences", "reviewed")}}
        try:
            return t, p, generate_part(provider, t["no"], merged, args.force), ""
        except Exception as exc:  # noqa: BLE001
            return t, p, None, str(exc)

    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        futures = [pool.submit(run, item) for item in jobs]
        for fut in as_completed(futures):
            t, p, got, err = fut.result()
            label = f"Test {t['no']:>3} P{p['part']}"
            if err:
                errors.append(f"{label}: {err}")
                print(f"[fail] {label} {err[:200]}", flush=True)
                continue
            assert got is not None
            with _LOCK:
                cache = by_test[t["no"]]
                cache.setdefault("schema", 1)
                cache.update({"exam": args.exam, "test_no": t["no"],
                              "book": t["book"], "title": t["title"]})
                cache.setdefault("parts", {})
                cache["parts"][str(p["part"])] = {
                    **got, "part": p["part"], "kind": p["kind"],
                    "word_count": p["word_count"], "built": _today(),
                }
                _atomic_json(_cache_path(args.exam, t["no"]), cache)
            print(f"[ok]   {label} {got['status']} {len(got['sentences'])} 句", flush=True)

    for t in tests:
        cache = by_test[t["no"]]
        cache["meta"] = {
            "parts": len(cache.get("parts") or {}),
            "sentences": sum(len(v.get("sentences") or [])
                             for v in (cache.get("parts") or {}).values()),
            "built": _today(),
            "source": "production reading_texts + fulltext",
        }
        _atomic_json(_cache_path(args.exam, t["no"]), cache)

    if errors:
        print(f"\n失败 {len(errors)} 个 Part：")
        for e in errors:
            print("  - " + e[:300])
        return 1
    print("全部完成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
