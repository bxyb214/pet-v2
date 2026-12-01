"""阅读全文 + 预生成语法分析/词表构建工具。

用法：
    python tools/build_reading_full.py extract --exam all
    python tools/build_reading_full.py analyze --exam all
    python tools/build_reading_full.py emit --exam all
    python tools/build_reading_full.py check --exam all --strict
    python tools/build_reading_full.py all

LLM 凭据：优先 ANTHROPIC_AUTH_TOKEN + ANTHROPIC_BASE_URL（Claude Code 环境），
其次 PET_LLM_API_KEY（OpenAI 兼容）。Key 只在内存中使用，不打印、不落盘。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reading_full import analyze, catalog, check, emit, lexicon, llm, parse, segment

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "_work" / "reading-full-extract.json"


def _exams(arg: str) -> list[str]:
    return list(catalog.EXAMS) if arg == "all" else [arg]


def _only(s: str | None) -> set[int] | None:
    if not s:
        return None
    out = set()
    for x in s.split(","):
        x = x.strip()
        if x:
            out.add(int(x))
    return out


def _load(parsed: dict[str, list], args: argparse.Namespace) -> tuple[dict, list[str]]:
    only = _only(args.only)
    for exam in _exams(args.exam):
        refs = catalog.iter_tests(exam, only=only, book=args.book)
        if args.limit:
            refs = refs[: args.limit]
        parsed[exam] = parse.parse_exam(exam, refs)
    return parsed, _exams(args.exam)


def _print_extract(parsed: dict[str, list]) -> None:
    report = {}
    for exam, tests in parsed.items():
        parts = sum(len(t.parts) for t in tests)
        warns = [w for t in tests for w in t.warnings]
        print(f"[{exam}] {len(tests)} 套 / {parts} Part；清理/告警 {len(warns)} 条")
        report[exam] = {
            "tests": len(tests),
            "parts": parts,
            "warnings": warns,
        }
        for t in tests:
            print(f"  Test {t.ref.no:>3} · {t.ref.book.id} · {len(t.parts)} Part")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"报告：{REPORT}")


def _provider(args: argparse.Namespace) -> llm.Provider:
    return llm.resolve_provider(args.provider, args.model)


def main() -> int:
    ap = argparse.ArgumentParser(description="阅读全文 + 预生成分析/词表")
    ap.add_argument("stage", choices=["extract", "analyze", "emit", "check", "all"])
    ap.add_argument("--exam", choices=["pet", "ket", "all"], default="all")
    ap.add_argument("--only", help="只处理指定 testNo，逗号分隔")
    ap.add_argument("--book", help="只处理指定 book id")
    ap.add_argument("--limit", type=int, default=0, help="每个级别最多处理 N 套")
    ap.add_argument("--force", action="store_true", help="忽略 hash / reviewed，重新生成")
    ap.add_argument("--refresh-words", action="store_true", help="重新生成 AI 词条")
    ap.add_argument("--dry", action="store_true", help="只统计，不写文件、不联网")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--batch-words", type=int, default=60)
    ap.add_argument("--max-requests", type=int, default=0, help="每个阶段最多请求数")
    ap.add_argument("--retry", type=int, default=3)
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--model")
    ap.add_argument("--provider", choices=["auto", "anthropic", "openai"], default="auto")
    ap.add_argument("--strict", action="store_true", help="check 有 warning 也返回非 0")
    args = ap.parse_args()

    parsed, exams = _load({}, args)
    seg = segment.repair_all(parsed)
    print(
        f"[segment] 可信词表 {seg['vocab']}，扫描 {seg['tokens']} 词，"
        f"修复 {seg['repaired']} 处粘连"
    )
    _print_extract(parsed)

    if args.stage == "extract":
        return 0

    if args.stage in ("analyze", "all"):
        provider = None
        if not args.dry:
            try:
                provider = _provider(args)
            except llm.MissingKey as exc:
                print(f"! {exc}", file=sys.stderr)
                print("  可先运行 extract / emit 生成不含分析的数据。", file=sys.stderr)
                return 2
        for exam in exams:
            partial = bool(args.only or args.book or args.limit)
            if provider:
                print(f"[{exam}] 分析 Part ...")
                r = analyze.analyze_parts(
                    provider,
                    parsed[exam],
                    force=args.force,
                    dry=args.dry,
                    workers=args.concurrency,
                    retry=args.retry,
                    timeout=args.timeout,
                    max_requests=args.max_requests or None,
                )
                print(f"  {r}")
                print(f"[{exam}] 生成词表 ...")
                w = lexicon.analyze_words(
                    provider,
                    exam,
                    parsed[exam],
                    force=args.force or args.refresh_words,
                    dry=args.dry,
                    batch_words=args.batch_words,
                    workers=args.concurrency,
                    retry=args.retry,
                    timeout=args.timeout,
                    max_requests=args.max_requests or None,
                    partial=partial,
                )
                print(f"  {w}")
            else:
                p = analyze.analyze_parts(None, parsed[exam], dry=True)  # type: ignore[arg-type]
                w = lexicon.analyze_words(  # type: ignore[arg-type]
                    None, exam, parsed[exam], dry=True, batch_words=args.batch_words
                )
                print(
                    f"[{exam}] dry：Part 分析 {p['parts']}，"
                    f"词表请求 {w['requests']}，缺失词形 {w['missing']}"
                )

    if args.stage in ("emit", "all"):
        rows = emit.emit_all(parsed)
        for r in rows:
            print(f"[emit] {r}")

    if args.stage in ("check", "all"):
        reports = [check.check_exam(exam, parsed[exam], strict=args.strict) for exam in exams]
        bad = check.print_report(reports, strict=args.strict)
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
