/** 高思导引答案判定（纯逻辑）：归一化、多小问拆分、数值等价。 */

import type { GaosiQuestion } from "./gaosi";

export type AnswerPlan = {
  /** 每个输入框可接受的答案；多小问时按小问一一对应 */
  expected: string[][];
  /** 原答案（展示用） */
  canonical: string[];
  /** 是否可自动判分；描述性答案交给用户对照详解自评 */
  auto: boolean;
  /** 答案较长，输入框用多行 */
  long: boolean;
};

const UNITS = [
  "平方厘米", "平方分米", "平方米", "立方厘米", "立方分米", "立方米",
  "千米", "厘米", "毫米", "分钟", "小时", "千克", "公里", "公斤",
  "吨", "克", "米", "元", "角", "分", "天", "年", "月", "日", "秒",
  "个", "名", "人", "只", "本", "页", "题", "种", "次", "块", "支",
  "张", "棵", "条", "袋", "瓶", "杯", "斤", "度", "岁", "位", "道",
  "件", "辆", "头", "匹", "朵", "枝", "粒", "枚", "盒", "包", "套",
  "双", "对", "桶", "箱", "筐", "堆", "排", "行", "组",
];
const UNIT_RE = new RegExp(`(${UNITS.join("|")})+$`);
const DESCRIPTIVE = ["见解析", "略", "不唯一", "答案合理", "言之有理", "酌情", "开放"];

/** 全角转半角、统一运算符、去空白、去末尾单位；不改变数序 */
export function normalizeAnswer(raw: string | null | undefined): string {
  let s = String(raw ?? "").trim();
  s = s.replace(/[！-～]/g, (ch) => String.fromCharCode(ch.charCodeAt(0) - 0xfee0));
  s = s.replace(/[，、；]/g, ";").replace(/：/g, ":");
  s = s.replace(/[（]/g, "(").replace(/[）]/g, ")");
  s = s.replace(/[×✕✖]/g, "*").replace(/[÷]/g, "/");
  s = s.replace(/[－—–−]/g, "-").replace(/＝/g, "=");
  s = s.replace(/\s+/g, "");
  s = s.replace(/^(答案|答)[:：]/, "");
  s = s.replace(/[。.；;]+$/, "");
  s = s.replace(UNIT_RE, "");
  s = s.replace(/,/g, ";");
  return s;
}

function numericValue(s: string): number | null {
  const t = s.trim();
  if (/^-?\d+(\.\d+)?$/.test(t)) return Number(t);
  const frac = /^(-?\d+(?:\.\d+)?)\/(-?\d+(?:\.\d+)?)$/.exec(t);
  if (frac) {
    const den = Number(frac[2]);
    return den === 0 ? null : Number(frac[1]) / den;
  }
  const pct = /^(-?\d+(?:\.\d+)?)%$/.exec(t);
  if (pct) return Number(pct[1]) / 100;
  return null;
}

function equalOne(user: string, expected: string): boolean {
  if (!user || !expected) return false;
  if (user === expected) return true;
  const u = numericValue(user);
  const e = numericValue(expected);
  if (u !== null && e !== null && Math.abs(u - e) < 1e-9) return true;
  // 同一答案的两种说法：「3或4」
  if (expected.includes("或")) {
    return expected.split("或").some((part) => equalOne(user, normalizeAnswer(part)));
  }
  return false;
}

/** 单题作答：一个输入框可容纳多个答案（如「100、300、1000」） */
export function judgeResponse(user: string, canonical: string[]): boolean {
  const norm = normalizeAnswer(user);
  const exp = canonical.map(normalizeAnswer).filter(Boolean);
  if (!norm || !exp.length) return false;
  if (exp.length === 1) return equalOne(norm, exp[0]);

  const parts = norm.split(";").filter(Boolean);
  if (parts.length === exp.length) {
    const pool = [...exp];
    for (const part of parts) {
      const idx = pool.findIndex((v) => equalOne(part, v));
      if (idx < 0) return false;
      pool.splice(idx, 1);
    }
    return true;
  }
  return norm === exp.join(";") || norm === exp.join("");
}

export function canonicalAnswers(q: GaosiQuestion): string[] {
  const sol = (q.solution?.answer ?? []).map((s) => String(s).trim()).filter(Boolean);
  if (sol.length) return sol;
  return (q.reference?.answers ?? []).map((s) => String(s).trim()).filter(Boolean);
}

/** 题干里的小问标记：(1)（2）① ② 等；用出现过的不同序号估算小问数 */
export function subquestionCount(q: GaosiQuestion): number {
  const raw = [q.text, ...(q.items ?? []).map((it) => it.text)].join(" ");
  const nums = new Set<number>();
  for (const m of raw.matchAll(/[(（]\s*([1-9１-９])\s*[)）]/g)) {
    const ch = m[1];
    nums.add(ch.charCodeAt(0) > 0xff00 ? ch.charCodeAt(0) - 0xfee0 : Number(ch));
  }
  for (const ch of raw.match(/[①②③④⑤⑥⑦⑧⑨]/g) ?? []) {
    nums.add("①②③④⑤⑥⑦⑧⑨".indexOf(ch) + 1);
  }
  return nums.size >= 2 ? nums.size : 0;
}

/** 答案里常带「(1)」小问前缀，判分时去掉；展示仍保留原答案 */
function expectedValue(value: string): string {
  return normalizeAnswer(value)
    .replace(/^\([0-9]{1,2}\)/, "")
    .replace(/^[①②③④⑤⑥⑦⑧⑨]/, "");
}

export function isAutoJudgeable(values: string[]): boolean {
  return values.length > 0 && values.every(
    (v) => !!v.trim() && !DESCRIPTIVE.some((w) => v.includes(w)),
  );
}

export function answerPlan(q: GaosiQuestion): AnswerPlan {
  const canonical = canonicalAnswers(q);
  const items = q.items?.length ?? 0;
  const marks = subquestionCount(q);
  let expected: string[][];
  let auto = isAutoJudgeable(canonical);

  if (canonical.length > 1) {
    // 多个答案 = 多个小问（含 items 已拆分的情况），一框一问
    expected = canonical.map((v) => [expectedValue(v)]);
  } else {
    // 只有一个答案但题干有多个小问：仍拆成多个框，交给用户对照详解自评
    const boxes = Math.max(1, items, marks);
    expected = Array.from({ length: boxes }, (_, i) => (
      i === 0 && canonical.length ? [expectedValue(canonical[0])] : []
    ));
    if (boxes > 1) auto = false;
  }

  return {
    expected,
    canonical,
    auto,
    long: canonical.some((v) => v.length > 18),
  };
}

/** 按输入框逐项判分；不可自动判分时返回 null */
export function judgeFields(inputs: string[], plan: AnswerPlan): boolean | null {
  if (!plan.auto) return null;
  if (inputs.length !== plan.expected.length) return null;
  return plan.expected.every((exp, i) => judgeResponse(inputs[i], exp));
}
