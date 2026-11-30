/** 高思题干排版（纯逻辑）：把作答空位内嵌进题干文字。 */

import type { AnswerPlan } from "./gaosiAnswer";
import type { GaosiQuestion } from "./gaosi";

export type StemPart =
  | { kind: "text"; text: string }
  | { kind: "blank"; index: number; label?: string }
  | { kind: "break" };

const LITERAL_BLANK_RE = /[（]\s*[）]|[（(]\s+[）)]|_{2,}|＿+/g;
const MARKER_RE = /[(（]\s*[1-9１-９]\s*[)）]|[①②③④⑤⑥⑦⑧⑨]/g;
const QUESTION_RE = /[？?]/g;

function push(parts: StemPart[], part: StemPart | null): void {
  if (part) parts.push(part);
}

function textPart(text: string): StemPart | null {
  return text ? { kind: "text", text } : null;
}

function blank(index: number, label?: string): StemPart {
  return { kind: "blank", index, label };
}

function squash(s: string): string {
  return s.replace(/[\s。.．，,；;：:？?！!（）()]/g, "");
}

/** 小问只是题干的复述（如「计算：364-…」+ item「364-…」）时不再重复展示 */
function isDuplicate(item: string, stem: string): boolean {
  const value = squash(item);
  return value.length >= 6 && squash(stem).includes(value);
}

function itemPrefix(index: number | null): string {
  return index == null ? "" : `(${index}) `;
}

/** 表达式类小问补「=」；文字小问直接在后面留空 */
function blankLead(value: string): string {
  const s = value.trim();
  if (!s || /[=＝]\s*$/.test(s)) return " ";
  if (/[一-鿿？?。！!]/.test(s)) return " ";
  return " = ";
}

function withItems(stem: string, items: GaosiQuestion["items"]): StemPart[] {
  const parts: StemPart[] = [];
  push(parts, textPart(stem));
  items.forEach((it, i) => {
    if (stem || i > 0) parts.push({ kind: "break" });
    push(parts, textPart(`${itemPrefix(it.index)}${it.text}`));
    push(parts, textPart(blankLead(it.text)));
    parts.push(blank(i));
  });
  return parts;
}

/** 文字答案：小问只作为题目内容展示，不生成输入空 */
function withItemText(stem: string, items: GaosiQuestion["items"]): StemPart[] {
  const parts: StemPart[] = [];
  push(parts, textPart(stem));
  items.forEach((it, i) => {
    if (stem || i > 0) parts.push({ kind: "break" });
    push(parts, textPart(`${itemPrefix(it.index)}${it.text}`));
  });
  return parts;
}

function appendEnd(stem: string, count: number): StemPart[] {
  const parts: StemPart[] = [];
  push(parts, textPart(stem));
  for (let i = 0; i < count; i += 1) {
    push(parts, textPart(i === 0 ? " " : "；"));
    parts.push(blank(i, count > 1 ? String(i + 1) : undefined));
  }
  return parts;
}

/** 题干里有「（ ）」「____」，数量与空数一致时原位替换 */
function replaceLiteralBlanks(stem: string, count: number): StemPart[] | null {
  const matches = [...stem.matchAll(LITERAL_BLANK_RE)];
  if (matches.length !== count) return null;
  const parts: StemPart[] = [];
  let last = 0;
  matches.forEach((m, i) => {
    push(parts, textPart(stem.slice(last, m.index)));
    parts.push(blank(i));
    last = (m.index ?? 0) + m[0].length;
  });
  push(parts, textPart(stem.slice(last)));
  return parts;
}

/** 按 (1)(2) / ①② 分段，每段末尾放一个空 */
function splitAtMarkers(stem: string, count: number): StemPart[] | null {
  const marks = [...stem.matchAll(MARKER_RE)];
  if (marks.length !== count) return null;
  const parts: StemPart[] = [];
  for (let i = 0; i < marks.length; i += 1) {
    const start = i === 0 ? 0 : (marks[i].index ?? 0);
    const end = i + 1 < marks.length ? (marks[i + 1].index ?? stem.length) : stem.length;
    push(parts, textPart(stem.slice(start, end).trimEnd()));
    parts.push(blank(i));
    if (i + 1 < marks.length) push(parts, textPart(" "));
  }
  return parts;
}

/** 问号数量与空数一致时，每个问句后放一个空 */
function splitAtQuestions(stem: string, count: number): StemPart[] | null {
  const marks = [...stem.matchAll(QUESTION_RE)];
  if (marks.length !== count) return null;
  const parts: StemPart[] = [];
  let last = 0;
  marks.forEach((m, i) => {
    const end = (m.index ?? 0) + m[0].length;
    push(parts, textPart(stem.slice(last, end)));
    parts.push(blank(i));
    last = end;
  });
  push(parts, textPart(stem.slice(last)));
  return parts;
}

export function stemParts(q: GaosiQuestion, plan: AnswerPlan): StemPart[] {
  const stem = plan.stemText ?? q.text;
  const count = plan.expected.length;
  if (plan.options?.length) return [{ kind: "text", text: stem }];

  const items = q.items ?? [];

  if (plan.textAnswer) {
    if (items.length === 1 && isDuplicate(items[0].text, stem)) {
      const parts: StemPart[] = [];
      push(parts, textPart(stem));
      return parts;
    }
    return withItemText(stem, items);
  }

  if (items.length === 1 && count === 1) {
    return isDuplicate(items[0].text, stem)
      ? appendEnd(stem, 1)
      : withItems(stem, items);
  }
  if (items.length > 0 && items.length === count) return withItems(stem, items);
  if (count <= 1) return appendEnd(stem, count);

  const literal = replaceLiteralBlanks(stem, count);
  if (literal) return literal;
  const marked = splitAtMarkers(stem, count);
  if (marked) return marked;
  const questioned = splitAtQuestions(stem, count);
  if (questioned) return questioned;

  // 没有可定位的标记：小问文字保留，空统一追加在最后
  const parts: StemPart[] = [];
  push(parts, textPart(stem));
  items.forEach((it) => {
    parts.push({ kind: "break" });
    push(parts, textPart(`${itemPrefix(it.index)}${it.text}`));
  });
  for (let i = 0; i < count; i += 1) {
    push(parts, textPart(i === 0 ? " " : "；"));
    parts.push(blank(i, String(i + 1)));
  }
  return parts;
}
