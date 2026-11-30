"""Markdown 原文解析：切 Part、清理页眉、保留换行。"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .catalog import TestRef

PART_RE = re.compile(r"^##\s*Part\s*([1-6])\s*$", re.M)
_ARTIFACTS = (
    re.compile(r"^\s*\d*\s*Reading\s+and\s+Writing\b.*$", re.I),
    re.compile(r"^\s*\d*\s*Exam\s+Practice\s+Test\s*\d*\s*$", re.I),
    re.compile(r"^\s*\d*\s*Practice\s+Test\s*\d*\s*$", re.I),
)
_LETTER_DIGIT = re.compile(r"(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])")


@dataclass
class Part:
    part: int
    kind: str
    text: str


@dataclass
class ParsedTest:
    ref: TestRef
    parts: list[Part] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _clean_body(body: str) -> tuple[str, list[str]]:
    warnings: list[str] = []
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    body = body.replace(" ", " ").replace("​", "").replace("﻿", "")
    lines: list[str] = []
    for line in body.split("\n"):
        stripped = line.strip()
        if stripped and any(p.match(stripped) for p in _ARTIFACTS):
            warnings.append(stripped)
            continue
        lines.append(line.rstrip())
    # 连续空行折叠为一个
    out: list[str] = []
    blank = False
    for line in lines:
        if not line.strip():
            if blank:
                continue
            blank = True
            out.append("")
        else:
            blank = False
            out.append(line)
    text = "\n".join(out).strip()
    # 字母数字粘连只在明确边界插空格（4pm → 4 pm）
    text = _LETTER_DIGIT.sub(" ", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text, warnings


def parse_test(ref: TestRef) -> ParsedTest:
    if not ref.path.exists():
        raise SystemExit(f"缺少阅读原文：{ref.path}")
    raw = ref.path.read_text(encoding="utf-8-sig")
    chunks = PART_RE.split(raw)
    found: dict[int, str] = {}
    for i in range(1, len(chunks) - 1, 2):
        try:
            no = int(chunks[i])
        except ValueError:
            continue
        found[no] = chunks[i + 1]
    expected = sorted(ref.part_kinds)
    if sorted(found) != expected:
        raise SystemExit(
            f"{ref.exam} Test {ref.no} Part 数量不符：期望 {expected}，实际 {sorted(found)}（{ref.path}）"
        )
    parsed = ParsedTest(ref=ref)
    for no in expected:
        text, warnings = _clean_body(found[no])
        if not text:
            raise SystemExit(f"{ref.exam} Test {ref.no} Part {no} 正文为空（{ref.path}）")
        parsed.parts.append(Part(part=no, kind=ref.part_kinds.get(no, f"Part {no}"), text=text))
        parsed.warnings.extend(f"p{no}: {w}" for w in warnings)
    return parsed


def parse_exam(exam: str, refs: list[TestRef]) -> list[ParsedTest]:
    return [parse_test(r) for r in refs]
