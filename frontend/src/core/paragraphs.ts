/** 全文段落还原：OCR 原文按视觉行硬换行，这里按句末标点与告示/信件标记还原成段落。 */

const TERMINAL = /[.!?:"')\]]$/;
const UPPER_START = /^[A-Z0-9"'(]/;

/** 告示/书信类块的起始行：From:/To:、问候语、全大写标题。 */
function startsBlock(line: string): boolean {
  const low = line.toLowerCase();
  if (low.startsWith("from:") || low.startsWith("to:")) return true;
  if (low.startsWith("hi ") || low.startsWith("dear ")) return true;
  return line.length > 3 && /[A-Z]/.test(line) && line === line.toUpperCase();
}

function joinLines(lines: string[]): string {
  return lines
    .join(" ")
    .replace(/([.!?])([A-Z][a-z])/g, "$1 $2")
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * 把 Part 原文拆成段落（每段是一整串文本）：
 * - 前一行以句末标点结束、下一行以大写开头的词起头 → 新段；
 * - From:/To:/Hi /Dear /全大写标题 → 强制新段；
 * - 段内硬换行合并为空格，并补回 `now.Practice` 类缺少的空格。
 */
export function splitParagraphs(text: string): string[] {
  const lines = text
    .replace(/\r/g, "")
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => l.length > 0);
  const out: string[] = [];
  let cur: string[] = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const prev = i > 0 ? lines[i - 1] : "";
    if (cur.length && (startsBlock(line) || (TERMINAL.test(prev) && UPPER_START.test(line)))) {
      out.push(joinLines(cur));
      cur = [];
    }
    cur.push(line);
  }
  if (cur.length) out.push(joinLines(cur));
  return out;
}

/** 转义为富文本编辑器的初始 HTML（仅管理员编辑时使用）。 */
export function escapeHtml(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

export function paragraphsToHtml(paragraphs: string[]): string {
  return paragraphs.map((p) => `<p>${escapeHtml(p)}</p>`).join("");
}
