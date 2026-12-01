/** 高思富文本题干（纯逻辑）：白名单清洗、按占位拆块、旧题转富文本。 */

import type { AnswerPlan, ChoiceOption } from "./gaosiAnswer";
import type { GaosiQuestion, GaosiStem, GaosiStemSlot } from "./gaosi";
import { stemParts, type StemPart } from "./gaosiStem";

export const SLOT_ATTR = "data-gaosi-slot";

const SLOT_ID_RE = /^[A-Za-z0-9_-]{1,64}$/;

/** 允许的标签：题干只需要段落、换行与行内格式；未知标签一律拆掉外壳。 */
const ALLOWED_TAGS = new Set([
  "p", "br", "strong", "b", "em", "i", "u", "s", "strike", "del", "sub", "sup",
]);

/** 危险或与题干无关的标签整段丢弃（不保留文字）。 */
const DROP_TAGS = new Set([
  "script", "style", "iframe", "object", "embed", "form", "input", "textarea",
  "select", "button", "svg", "math", "link", "meta", "img", "video", "audio",
]);

export type RichStemPart =
  | { kind: "html"; html: string }
  | { kind: "slot"; id: string };

export type RichStemBlock = { tag: "p"; parts: RichStemPart[] };

function docOf(html: string): Document {
  return new DOMParser().parseFromString(html, "text/html");
}

function isElement(node: Node): node is Element {
  return node.nodeType === 1;
}

function isSlotElement(node: Node): node is Element {
  return isElement(node)
    && node.tagName.toLowerCase() === "span"
    && node.hasAttribute(SLOT_ATTR);
}

/** 白名单重建 DOM：所有属性（含 on*、style）都会丢弃，只保留合法占位 id。 */
export function sanitizeRichHtml(html: string): string {
  if (typeof DOMParser === "undefined") return "";
  const doc = docOf(html);
  const clean = (node: Node, target: Node): void => {
    if (node.nodeType === 3) {
      target.appendChild(doc.createTextNode(node.textContent ?? ""));
      return;
    }
    if (!isElement(node)) return;
    const tag = node.tagName.toLowerCase();
    if (DROP_TAGS.has(tag)) return;
    if (tag === "span") {
      const id = node.getAttribute(SLOT_ATTR) ?? "";
      if (SLOT_ID_RE.test(id)) {
        const slot = doc.createElement("span");
        slot.setAttribute(SLOT_ATTR, id);
        target.appendChild(slot);
        return;
      }
      node.childNodes.forEach((child) => clean(child, target));
      return;
    }
    if (ALLOWED_TAGS.has(tag)) {
      const el = doc.createElement(tag);
      target.appendChild(el);
      node.childNodes.forEach((child) => clean(child, el));
      return;
    }
    node.childNodes.forEach((child) => clean(child, target));
  };
  const out = doc.createElement("div");
  doc.body.childNodes.forEach((child) => clean(child, out));
  return out.innerHTML;
}

/** 题干中占位 id 的出现顺序。 */
export function slotIdsInHtml(html: string): string[] {
  if (typeof DOMParser === "undefined") return [];
  const doc = docOf(sanitizeRichHtml(html));
  return Array.from(doc.querySelectorAll(`span[${SLOT_ATTR}]`))
    .map((el) => el.getAttribute(SLOT_ATTR) ?? "")
    .filter(Boolean);
}

function splitInline(parent: Node, doc: Document): RichStemPart[] {
  const parts: RichStemPart[] = [];
  let buffer = doc.createElement("span");
  const flush = (): void => {
    if (buffer.innerHTML) parts.push({ kind: "html", html: buffer.innerHTML });
    buffer = doc.createElement("span");
  };
  parent.childNodes.forEach((child) => {
    if (isSlotElement(child)) {
      flush();
      parts.push({ kind: "slot", id: child.getAttribute(SLOT_ATTR) ?? "" });
    } else {
      buffer.appendChild(child.cloneNode(true));
    }
  });
  flush();
  return parts;
}

/** 清洗后的题干按段落拆成「HTML 片段 / 占位」序列，供 Vue 原位渲染输入框。 */
export function richStemBlocks(html: string): RichStemBlock[] {
  if (typeof DOMParser === "undefined") return [];
  const doc = docOf(sanitizeRichHtml(html));
  const blocks: RichStemBlock[] = [];
  let loose: Element | null = null;

  const flushLoose = (): void => {
    if (!loose) return;
    const parts = splitInline(loose, doc);
    if (parts.length) blocks.push({ tag: "p", parts });
    loose = null;
  };

  doc.body.childNodes.forEach((node) => {
    if (isElement(node) && node.tagName.toLowerCase() === "p") {
      flushLoose();
      const parts = splitInline(node, doc);
      if (parts.length) blocks.push({ tag: "p", parts });
      return;
    }
    if (!loose) loose = doc.createElement("p");
    loose.appendChild(node.cloneNode(true));
  });
  flushLoose();
  return blocks;
}

/** 按题干出现顺序排列占位配置；缺失配置时按空位兜底。 */
export function orderedStemSlots(stem: GaosiStem): GaosiStemSlot[] {
  const byId = new Map(stem.slots.map((slot) => [slot.id, slot]));
  const seen = new Set<string>();
  const out: GaosiStemSlot[] = [];
  for (const id of slotIdsInHtml(stem.html)) {
    if (seen.has(id)) continue;
    seen.add(id);
    out.push(byId.get(id) ?? { id, kind: "blank", answers: [], options: [], correct: 0 });
  }
  return out;
}

export function slotChoiceOptions(slot: GaosiStemSlot): ChoiceOption[] {
  return slot.options.map((text, i) => ({
    label: String.fromCharCode(65 + i),
    text,
  }));
}

/** 解析/结果区展示的正确答案。 */
export function slotDisplayAnswer(slot: GaosiStemSlot): string {
  if (slot.kind === "choice") {
    const label = String.fromCharCode(65 + slot.correct);
    const text = slot.options[slot.correct] ?? "";
    return text ? `${label}. ${text}` : label;
  }
  return slot.answers.find((a) => a.trim()) ?? "";
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function textToHtml(text: string): string {
  return escapeHtml(text).replace(/\n/g, "<br>");
}

function partsToHtml(parts: StemPart[], plan: AnswerPlan, slots: GaosiStemSlot[]): string {
  return parts.map((part) => {
    if (part.kind === "text") return textToHtml(part.text);
    if (part.kind === "break") return "<br>";
    const id = `s${part.index + 1}`;
    // 优先保留原答案（含单位），没有对应原答案时退回判分用值
    const canonical = plan.canonical.length === 1
      ? (part.index === 0 ? plan.canonical[0] : "")
      : (plan.canonical[part.index] ?? "");
    const answers = canonical
      ? [canonical]
      : [...(plan.expected[part.index] ?? [])].filter(Boolean);
    slots.push({
      id,
      kind: "blank",
      answers,
      options: [],
      correct: 0,
    });
    return `<span ${SLOT_ATTR}="${id}"></span>`;
  }).join("");
}

/**
 * 旧题（text/items/options）转成富文本 + 占位：
 * 沿用现有空位定位结果，管理员打开编辑器即可看到与做题页一致的排版。
 */
export function legacyStemToRich(q: GaosiQuestion, plan: AnswerPlan): GaosiStem {
  const slots: GaosiStemSlot[] = [];
  let body = "";

  if (plan.options?.length) {
    const correct = Math.max(0, plan.options.findIndex((o) => o.label === plan.choiceLabel));
    slots.push({
      id: "s1",
      kind: "choice",
      answers: [],
      options: plan.options.map((o) => o.text || o.label),
      correct,
    });
    body = `${textToHtml(plan.stemText ?? q.text)}<span ${SLOT_ATTR}="s1"></span>`;
  } else {
    body = partsToHtml(stemParts(q, plan), plan, slots);
  }

  return { html: `<p>${body}</p>`, slots };
}

/** 富文本题干的纯文本摘要（写回旧字段 / 列表展示用）。 */
export function richHtmlText(html: string): string {
  if (typeof DOMParser === "undefined") return "";
  const doc = docOf(sanitizeRichHtml(html).replace(/<br\s*\/?>/gi, " "));
  return (doc.body.textContent ?? "").replace(/\s+/g, " ").trim();
}
