/** 阅读全文分词：只做「原文 → 可点击词块」的无损拆分，供全文页渲染与选中短语归一化。 */

/** 英文词：字母起头，可带内部 ' / ’ / - 连接（don't / well-known）。 */
const WORD_RE = /[A-Za-z]+(?:['’\-][A-Za-z]+)*/g;

/** PDF 换行拼接常缺空格：句末标点/右括号后紧跟大写开头的词时补一个空格。 */
const PUNCT_JOIN_RE = /(?<=[.!?])(?=[A-Z][a-z])|(?<=\))(?=[A-Z][a-z])/g;

export function normalizePassageSpacing(text: string): string {
  return text.replace(PUNCT_JOIN_RE, " ");
}

export interface TokenPiece {
  /** 本词之前的原文（空白、标点、换行），首词前为整段前缀 */
  lead: string;
  /** 词本身；纯标点段为 "" */
  word: string;
  /** 本词之后到下一词之前的原文；最后一段的 trail 是结尾余量 */
  trail: string;
}

/**
 * 把整段原文切成词块，拼接 lead + word + trail 可还原原文。
 * 不改变空白/换行，也不吞标点；无单词时返回空数组（调用方直接渲染原文）。
 */
export function tokenizePassage(text: string): TokenPiece[] {
  const pieces: TokenPiece[] = [];
  let prevEnd = 0;
  WORD_RE.lastIndex = 0;
  let m: RegExpExecArray | null = WORD_RE.exec(text);
  if (!m) return pieces;
  let first = true;
  while (m) {
    const lead = text.slice(prevEnd, m.index);
    pieces.push({ lead: first ? lead : "", word: m[0], trail: "" });
    if (!first) pieces[pieces.length - 2].trail = lead;
    first = false;
    prevEnd = m.index + m[0].length;
    m = WORD_RE.exec(text);
  }
  pieces[pieces.length - 1].trail = text.slice(prevEnd);
  return pieces;
}

/** 查词用的归一化：去首尾标点、合并空白、弯引号转直引号、小写。 */
export function normalizeTerm(raw: string): string {
  return raw
    .replace(/[’‘]/g, "'")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/^[^A-Za-z0-9']+/, "")
    .replace(/[^A-Za-z0-9']+$/, "")
    .toLowerCase();
}

/** 归一化后的查找候选：原形 + 去掉所有格 's 的形式。 */
export function termVariants(raw: string): string[] {
  const n = normalizeTerm(raw);
  if (!n) return [];
  const out = [n];
  const bare = n.replace(/'s$/, "");
  if (bare && bare !== n) out.push(bare);
  return out;
}
