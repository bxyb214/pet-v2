/** 高思导引答案判定（纯逻辑）：归一化、多小问拆分、数值等价。 */

import type { GaosiOption, GaosiQuestion } from "./gaosi";
import { orderedStemSlots, slotChoiceOptions, slotDisplayAnswer } from "./gaosiRich";

/** 选择题的一个选项；label 是作答与判分用的标识（A/B/C…） */
export type ChoiceOption = {
  label: string;
  text: string;
};

/** 富文本题干里的一个作答位（按占位在题干中的出现顺序）。 */
export type GaosiSlotPlan =
  | { id: string; kind: "blank"; expected: string[] }
  | { id: string; kind: "choice"; expected: string[]; options: ChoiceOption[]; correct: number };

export type AnswerPlan = {
  /** 每个输入框可接受的答案；多小问时按小问一一对应 */
  expected: string[][];
  /** 原答案（展示用） */
  canonical: string[];
  /** 是否可自动判分；描述性答案交给用户对照详解自评 */
  auto: boolean;
  /** 答案较长，输入框用多行 */
  long: boolean;
  /** 答案是文字说明/作图描述，改走对照步骤自评 */
  textAnswer: boolean;
  /** 选择题选项；有值时按单选处理 */
  options?: ChoiceOption[];
  /** 正确选项的 label（选项无法对上答案时为空，交自评） */
  choiceLabel?: string;
  /** 去掉内联选项后的题干 */
  stemText?: string;
  /** 富文本题干的作答位；有值时优先于上面的旧字段 */
  slots?: GaosiSlotPlan[];
};

const UNITS = [
  "平方厘米", "平方分米", "平方米", "立方厘米", "立方分米", "立方米",
  "千米", "厘米", "毫米", "分钟", "小时", "千克", "公里", "公斤",
  "吨", "克", "米", "元", "角", "分", "天", "年", "月", "日", "秒",
  "个", "名", "人", "只", "本", "页", "题", "种", "次", "块", "支",
  "笔", "张", "棵", "条", "袋", "瓶", "杯", "斤", "度", "°", "岁", "位", "道",
  "件", "辆", "头", "匹", "朵", "枝", "粒", "枚", "盒", "包", "套",
  "双", "对", "桶", "箱", "筐", "堆", "排", "行", "组", "棱", "面",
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

const NUMERIC_VALUES = /^-?\d+(?:\.\d+)?(?:\/-?\d+(?:\.\d+)?)?%?(?:;-?\d+(?:\.\d+)?(?:\/-?\d+(?:\.\d+)?)?%?)*$/;

/** 用户能在输入框里打出来的答案：数字、多值、算式、单个选项字母 */
function isTypedAnswer(value: string): boolean {
  const s = expectedValue(value);
  if (!s) return false;
  if (NUMERIC_VALUES.test(s)) return true;
  const parts = s.split(";").filter(Boolean);
  if (parts.length > 1 && parts.every((p) => NUMERIC_VALUES.test(p))) return true;
  if (/[=+\-*/]/.test(s) && /\d/.test(s) && !/[一-鿿]/.test(s)) return true;
  return /^[A-Fa-f]$/.test(s);
}

export function isAutoJudgeable(values: string[]): boolean {
  return values.length > 0 && values.every(
    (v) => !!v.trim() && !DESCRIPTIVE.some((w) => v.includes(w)),
  );
}

const OPTION_LETTERS = "ABCDEF";
const CHOICE_RE = /哪(?:一)?个|哪(?:一)?种/;
const MULTI_CHOICE_RE = /哪些|哪几个|哪几种/;

function optionLetter(i: number): string {
  return OPTION_LETTERS[i] ?? String(i + 1);
}

function normalizeOptions(raw: GaosiOption[] | undefined): ChoiceOption[] {
  if (!raw?.length) return [];
  return raw
    .map((o, i) => {
      if (typeof o === "string") return { label: optionLetter(i), text: o.trim() };
      return {
        label: String(o?.label ?? optionLetter(i)).trim(),
        text: String(o?.text ?? "").trim(),
      };
    })
    .filter((o) => o.label || o.text);
}

/** 题干自带「A. … B. …」选项：拆出选项，题干保留选项前的部分 */
function inlineOptions(text: string): { stem: string; options: ChoiceOption[] } | null {
  const marks = [...text.matchAll(/([A-FＡ-Ｆ])\s*[.．、]\s*/g)];
  if (marks.length < 2) return null;
  const labels = marks.map((m) => normalizeAnswer(m[1]));
  for (let i = 1; i < labels.length; i += 1) {
    if (labels[i].length !== 1 || labels[i] <= labels[i - 1]) return null;
  }
  const options = marks.map((m, i) => {
    const start = (m.index ?? 0) + m[0].length;
    const end = i + 1 < marks.length ? (marks[i + 1].index ?? text.length) : text.length;
    return {
      label: labels[i],
      text: text.slice(start, end).trim().replace(/[。；;，,]+$/, ""),
    };
  });
  if (options.some((o) => !o.text)) return null;
  return { stem: text.slice(0, marks[0].index ?? 0).trim(), options };
}

/** 「甲、乙、丙中，哪个…」：把枚举项直接当选项 */
function enumeratedOptions(text: string): ChoiceOption[] | null {
  const re = /([^，。；！？!?：:]{1,20}(?:[,，、]|和|及)[^，。；！？!?：:]{1,20}(?:(?:[,，、]|和|及)[^，。；！？!?：:]{1,20})*)(?:这|等)?[^。；！？!?]{0,8}?(?:中|里)[，,]?\s*(?:哪(?:一)?个|哪(?:一)?种)/;
  const m = re.exec(text);
  if (!m) return null;
  const parts = m[1].split(/[,，、]|和|及/).map((s) => s.trim()).filter(Boolean);
  if (parts.length < 2 || parts.length > 6) return null;
  if (parts.some((p) => p.length > 20)) return null;
  return parts.map((p, i) => ({
    label: optionLetter(i),
    text: /^[A-F]$/.test(p) ? "" : p,
  }));
}

/** 「A、B、C、D 中哪个…」但选项是图形：用题干出现的字母做选项 */
function letterOptions(text: string): ChoiceOption[] | null {
  const found = new Set<string>();
  for (const m of text.matchAll(/(^|[^A-Za-z])([A-F])(?![A-Za-z])/g)) found.add(m[2]);
  const labels = [...found].sort();
  if (labels.length < 2 || labels.length > 6) return null;
  return labels.map((label) => ({ label, text: "" }));
}

function matchOption(options: ChoiceOption[], canonical: string): ChoiceOption | null {
  const answer = normalizeAnswer(canonical);
  if (!answer) return null;
  for (const opt of options) {
    const label = normalizeAnswer(opt.label);
    if (label && answer.startsWith(label)) {
      const next = answer.charAt(label.length);
      if (label.length > 1 || !/[A-Za-z0-9]/.test(next)) return opt;
    }
    const value = normalizeAnswer(opt.text);
    if (value && answer.startsWith(value)) return opt;
    // 选项是解释性文字时，正确答案可能只是其中的一段
    if (value && answer.length >= 4 && value.includes(answer)) return opt;
  }
  return null;
}

function choicePlan(
  q: GaosiQuestion,
  canonical: string[],
): { options: ChoiceOption[]; label: string; stemText: string } | null {
  if (canonical.length !== 1) return null;
  const text = q.text;

  const explicit = normalizeOptions(q.options);
  if (explicit.length >= 2) {
    const hit = matchOption(explicit, canonical[0]);
    return { options: explicit, label: hit?.label ?? "", stemText: text };
  }

  const inline = inlineOptions(text);
  if (inline) {
    const hit = matchOption(inline.options, canonical[0]);
    if (hit) return { options: inline.options, label: hit.label, stemText: inline.stem };
  }

  if (!CHOICE_RE.test(text) || MULTI_CHOICE_RE.test(text)) return null;

  const enumerated = enumeratedOptions(text);
  if (enumerated) {
    const hit = matchOption(enumerated, canonical[0]);
    if (hit) return { options: enumerated, label: hit.label, stemText: text };
  }

  const letters = letterOptions(text);
  if (letters) {
    const hit = matchOption(letters, canonical[0]);
    if (hit) return { options: letters, label: hit.label, stemText: text };
  }

  return null;
}

/** 富文本题干：按题干里的占位顺序生成作答位；没有占位时按文字自评题处理。 */
function richAnswerPlan(q: GaosiQuestion): AnswerPlan | null {
  if (!q.stem) return null;
  const slots = orderedStemSlots(q.stem);
  if (!slots.length) {
    return {
      expected: [],
      canonical: canonicalAnswers(q),
      auto: false,
      long: false,
      textAnswer: true,
      slots: [],
    };
  }

  const plans: GaosiSlotPlan[] = slots.map((slot) => {
    if (slot.kind === "choice") {
      const options = slotChoiceOptions(slot);
      const correct = slot.correct >= 0 && slot.correct < options.length ? slot.correct : -1;
      return {
        id: slot.id,
        kind: "choice",
        expected: correct >= 0 ? [options[correct].label] : [],
        options,
        correct,
      };
    }
    return {
      id: slot.id,
      kind: "blank",
      expected: slot.answers.map((a) => a.trim()).filter(Boolean),
    };
  });
  const canonical = slots.map(slotDisplayAnswer);

  return {
    expected: plans.map((p) => p.expected),
    canonical,
    auto: plans.every((p) => p.expected.length > 0),
    long: canonical.some((v) => v.length > 18),
    textAnswer: false,
    slots: plans,
  };
}

export function answerPlan(q: GaosiQuestion): AnswerPlan {
  const rich = richAnswerPlan(q);
  if (rich) return rich;

  const canonical = canonicalAnswers(q);
  const choice = choicePlan(q, canonical);
  if (choice) {
    return {
      expected: [[choice.label]],
      canonical,
      auto: !!choice.label,
      long: false,
      textAnswer: false,
      options: choice.options,
      choiceLabel: choice.label || undefined,
      stemText: choice.stemText,
    };
  }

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
    textAnswer: canonical.length === 0 || canonical.some((v) => !isTypedAnswer(v)),
  };
}

/** 单个空可接受多个答案（任一对上即答对）。 */
export function judgeAny(user: string, accepted: string[]): boolean {
  const u = normalizeAnswer(user);
  if (!u) return false;
  return accepted.map((a) => expectedValue(a)).filter(Boolean).some((a) => equalOne(u, a));
}

/** 按输入框逐项判分；不可自动判分时返回 null */
export function judgeFields(inputs: string[], plan: AnswerPlan): boolean | null {
  if (plan.slots) {
    if (!plan.auto || inputs.length !== plan.slots.length) return null;
    return plan.slots.every((slot, i) => {
      if (slot.kind === "choice") {
        const expected = normalizeAnswer(slot.expected[0] ?? "");
        return !!expected && normalizeAnswer(inputs[i]) === expected;
      }
      return judgeAny(inputs[i], slot.expected);
    });
  }
  if (!plan.auto) return null;
  if (inputs.length !== plan.expected.length) return null;
  return plan.expected.every((exp, i) => judgeResponse(inputs[i], exp));
}
