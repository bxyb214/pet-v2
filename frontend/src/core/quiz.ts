/**
 * 测验生成（V2–V4）纯逻辑。
 * 朗读规则红线：w2m（看词选义）答题前有发音；spell/m2w 答题前不放。
 */
import type { BankKey, PlanWord } from "./plan";
import { mulberry32, shuffleWith } from "./shuffle";

/** 兼容既有引用：计划测试用稳定种子 */
export { seedFrom } from "./shuffle";

export type QuizDim = "spell" | "w2m" | "m2w" | "choice" | "write";

/** 普通词库的三型（也作为词库没配 dims 时的兜底） */
export const ALL_DIMS: QuizDim[] = ["w2m", "m2w", "spell"];

/** 全部题型及固定顺序：计划里保存 / 勾选都按这个顺序 */
export const ALL_DIM_KEYS: QuizDim[] = ["w2m", "m2w", "spell", "choice", "write"];

/** 动变库（不规则动词）的题型：选择题 / 默写题 */
export const IRREGULAR_DIMS: QuizDim[] = ["choice", "write"];

export const DIM_LABEL: Record<QuizDim, string> = {
  spell: "单词填空",
  w2m: "看词选义",
  m2w: "看义选词",
  choice: "选择题",
  write: "默写题",
};

/** 同义替换库的两型标签：考两个同义英文短语配对，不考中文释义 */
export type SynDim = "w2m" | "m2w";
export const SYN_DIM_LABEL: Record<SynDim, string> = {
  w2m: "看原短语选同义",
  m2w: "看同义选原短语",
};

/** 按词库类型取题型标签：同义库用短语配对说法，普通库用看词/看义 */
export function bankDimLabel(dim: QuizDim, synonym = false): string {
  if (!synonym || (dim !== "w2m" && dim !== "m2w")) return DIM_LABEL[dim];
  return SYN_DIM_LABEL[dim];
}

export interface QuizQuestion {
  word: PlanWord;
  dim: QuizDim;
  /** 选择题选项（spell / write 为空，输入作答） */
  options: string[];
  answer: string;
  /** 动变默写：两个空各自接受的形式串（「 / 」分隔多种写法） */
  blanks?: [string, string];
  /** 所属词库：错题复习/计划测试用于按库取重欠维度；自由测验可缺省 */
  bank?: BankKey;
}

function isDim(v: string): v is QuizDim {
  return (ALL_DIM_KEYS as string[]).includes(v);
}

/** 过滤并归一化题型选择：去重、按固定顺序；全部非法时返回空数组（调用方按默认处理） */
export function normalizeDims(values?: readonly string[]): QuizDim[] {
  const keep = new Set((values ?? []).filter(isDim));
  return ALL_DIM_KEYS.filter((d) => keep.has(d));
}

/** 动变词：带过去式与过去分词（bank 为 pirv / kirv） */
export function isIrregularWord(w: PlanWord): boolean {
  return (
    typeof w.past === "string" && w.past.trim().length > 0 &&
    typeof w.pp === "string" && w.pp.trim().length > 0
  );
}

const IRREGULAR_BANK_KEYS = new Set(["pirv", "kirv"]);
/** 整库按「原型 → 过去式 / 过去分词」出题的词库 */
export function isIrregularBank(key: string): boolean {
  return IRREGULAR_BANK_KEYS.has(key);
}

/** 动变库的两种题型 */
export function isVerbDim(dim: QuizDim): boolean {
  return dim === "choice" || dim === "write";
}

/** 需要输入作答的题型（普通拼写 + 动变默写） */
export function isWriteDim(dim: QuizDim): boolean {
  return dim === "spell" || dim === "write";
}

/** 同义替换词（带 alt 字段）：考「原短语 ↔ 同义短语」，不考中文释义 */
export function isSynonymWord(w: PlanWord): boolean {
  const alt = w.alt;
  return typeof alt === "string" && alt.trim().length > 0;
}

/** 整库按「原短语 ↔ 同义短语」出题/展示的词库（PET tongyi、KET ksyn） */
const SYNONYM_BANK_KEYS = new Set(["tongyi", "ksyn"]);
export function isSynonymBank(key: string): boolean {
  return SYNONYM_BANK_KEYS.has(key);
}

/** 字段里的英文部分（同义库字段是「英文 中文」混排，如「walk 走路」→「walk」） */
export function enPart(s: string): string {
  const m = s.match(/^([\s\S]*?)([㐀-鿿][\s\S]*)$/);
  return (m ? m[1] : s).trim();
}

function levenshtein(a: string, b: string): number {
  if (a === b) return 0;
  if (!a.length) return b.length;
  if (!b.length) return a.length;
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i += 1) {
    const cur = new Array<number>(b.length + 1);
    cur[0] = i;
    for (let j = 1; j <= b.length; j += 1) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
    }
    prev = cur;
  }
  return prev[b.length];
}

/** 两个选项的「像」程度：编辑距离 + 长度 + 首尾共同部分，0–1。 */
function likeness(a: string, b: string): number {
  const x = a.toLowerCase();
  const y = b.toLowerCase();
  const len = Math.max(x.length, y.length) || 1;
  const lev = 1 - levenshtein(x, y) / len;
  const lenScore = 1 - Math.abs(x.length - y.length) / len;
  let prefix = 0;
  while (prefix < Math.min(x.length, y.length) && x[prefix] === y[prefix]) prefix += 1;
  let suffix = 0;
  while (
    suffix < Math.min(x.length, y.length) - prefix &&
    x[x.length - 1 - suffix] === y[y.length - 1 - suffix]
  ) {
    suffix += 1;
  }
  return lev * 0.6 + lenScore * 0.2 + ((prefix + suffix) / len) * 0.2;
}

/** 选项去重键：忽略大小写与空白差异（同一释义在词库里可能写成「为…… 感到」/「为……感到」）。 */
function optionKey(s: string): string {
  return s.trim().toLowerCase().replace(/\s+/g, "");
}

/**
 * 干扰项挑选：优先形近/义近（编辑距离、长度、首尾）且同词性的词，避免一眼就能排除。
 * 取最像的前 count 个；选项顺序仍由调用方随机打乱。
 */
function pickAlike(
  items: Array<{ value: string; samePos?: boolean }>,
  answer: string,
  count: number,
): string[] {
  const seen = new Set([optionKey(answer)]);
  const pool: Array<{ value: string; score: number }> = [];
  for (const item of items) {
    const value = String(item.value ?? "").trim();
    if (!value) continue;
    const key = optionKey(value);
    if (seen.has(key)) continue;
    seen.add(key);
    pool.push({ value, score: likeness(answer, value) + (item.samePos ? 0.12 : 0) });
  }
  pool.sort((a, b) => b.score - a.score);
  return pool.slice(0, count).map((x) => x.value);
}


/** 题干文本：同义库 w2m 题干=原短语、m2w 题干=同义短语；动变题=原型；普通库沿用 en/cn */
export function stemOf(word: PlanWord, dim: QuizDim): string {
  if (isVerbDim(dim) && isIrregularWord(word)) return String(word.en ?? "");
  if (dim === "w2m") return isSynonymWord(word) ? enPart(String(word.en ?? "")) : String(word.en ?? "");
  if (isSynonymWord(word)) return enPart(String(word.alt ?? ""));
  return String(word.cn ?? "");
}

/**
 * 计划测试的每词题型（v1 规则）：
 * 必默三型全考；高频 / 固定搭配 / 同义替换只考两型，不考拼写。
 * 动变库考选择题 / 默写题；KET 各库沿用 bankMeta.dims。
 */
const TEST_DIMS: Record<string, QuizDim[]> = {
  bimo: ["spell", "w2m", "m2w"],
  gaopin: ["w2m", "m2w"],
  guding: ["w2m", "m2w"],
  tongyi: ["w2m", "m2w"],
  pirv: ["choice", "write"],
  kirv: ["choice", "write"],
};

export function testDimsForBank(key: string, metaDims?: string[]): QuizDim[] {
  const fixed = TEST_DIMS[key];
  if (fixed) return [...fixed];
  const dims = (metaDims ?? []).filter(isDim);
  return dims.length ? dims : [...ALL_DIMS];
}

/**
 * 计划勾选的题型按词库取交集：同义库不支持拼写、高频/固搭等库也不考拼写。
 * 选中的题型在该库都不适用时，退回该库默认题型，避免生成空题组。
 */
export function planDimsForBank(
  key: string,
  selected: readonly QuizDim[],
  metaDims?: string[],
): QuizDim[] {
  const allowed = testDimsForBank(key, metaDims);
  if (!selected.length) return allowed;
  const picked = allowed.filter((d) => selected.includes(d));
  return picked.length ? picked : allowed;
}

export function makeQuestion(
  bank: PlanWord[],
  word: PlanWord,
  dim: QuizDim,
  rand: () => number = Math.random,
): QuizQuestion {
  // 动变库：一题同时考过去式 + 过去分词
  if (isVerbDim(dim) && isIrregularWord(word)) {
    const past = String(word.past ?? "").trim();
    const pp = String(word.pp ?? "").trim();
    const answer = `${past} / ${pp}`;
    if (dim === "write") {
      return { word, dim, options: [], answer, blanks: [past, pp] };
    }
    // 选择题：选项是「过去式 / 过去分词」配对，干扰项优先取形态相近的其他动词
    const pairs = bank
      .filter((x) => x.id !== word.id && isIrregularWord(x))
      .map((w) => ({ value: `${String(w.past ?? "").trim()} / ${String(w.pp ?? "").trim()}` }));
    const distractors = pickAlike(pairs, answer, 3);
    return { word, dim, options: shuffleWith([answer, ...distractors], rand), answer };
  }
  if (dim === "spell") {
    return { word, dim, options: [], answer: word.en };
  }
  // 同义替换库：w2m=看原短语选同义短语，m2w=看同义短语选原短语（不考中文）
  if (isSynonymWord(word)) {
    const fromAlt = dim === "m2w"; // 题干给同义短语，选原短语
    const answer = fromAlt ? enPart(String(word.en ?? "")) : enPart(String(word.alt ?? ""));
    const candidates = bank
      .filter((w) => w.id !== word.id && isSynonymWord(w))
      .map((w) => ({ value: enPart(String(fromAlt ? w.en : w.alt)) }));
    const distractors = pickAlike(candidates, answer, 3);
    const options = shuffleWith([answer, ...distractors], rand);
    return { word, dim, options, answer };
  }
  const others = bank.filter((w) => w.id !== word.id);
  if (dim === "w2m") {
    // 看词选义：释义干扰项优先取词性相同、字数/用字相近的释义
    const candidates = others.map((w) => ({
      value: w.cn,
      samePos: Boolean(w.pos && w.pos === word.pos),
    }));
    const distractors = pickAlike(candidates, word.cn, 3);
    const options = shuffleWith([word.cn, ...distractors], rand);
    return { word, dim, options, answer: word.cn };
  }
  // 看义选词：用形近词（编辑距离/长度/首尾相近）做干扰项，不能靠长相直接排除
  const answer = word.en;
  const candidates = others.map((w) => ({
    value: w.en,
    samePos: Boolean(w.pos && w.pos === word.pos),
  }));
  const distractors = pickAlike(candidates, answer, 3);
  return { word, dim, options: shuffleWith([answer, ...distractors], rand), answer };
}

export function makeRound(
  bank: PlanWord[],
  count: number,
  dims: QuizDim[],
  picked?: PlanWord[],
): QuizQuestion[] {
  if (bank.length < 4) throw new Error("词库太少，无法生成选择题");
  // picked（错题优先）只决定顺序，仍受题量限制
  const pool = (picked ?? shuffleWith(bank, Math.random)).slice(0, Math.min(count, bank.length));
  return pool.map((word) => makeQuestion(bank, word, dims[Math.floor(Math.random() * dims.length)]));
}

/**
 * 计划测试：每个词按该库要求的题型各出一题。
 * 学习按词库原顺序翻卡；测试把当天词确定性乱序后轮流出题，
 * 同一个词的多个题型被拆开，不会「一个词连着考」。
 * 题组只由「库 + 当天词 + 题型 + 种子」决定，刷新/换设备一致。
 */
export function makeTestRound(
  bank: PlanWord[],
  words: PlanWord[],
  dims: QuizDim[],
  seed: number,
): QuizQuestion[] {
  if (bank.length < 4) throw new Error("词库太少，无法生成选择题");
  const rand = mulberry32(seed);
  // 先按种子打乱词序，再给每个词排好各题型；出题时每次挑「剩余最多且与上一题不同词」的一组
  const queues = shuffleWith(words, rand).map((word) => ({
    id: word.id,
    qs: dims.map((dim) => makeQuestion(bank, word, dim, rand)),
  }));
  const total = queues.reduce((s, q) => s + q.qs.length, 0);
  const out: QuizQuestion[] = [];
  let prev = "";
  for (let n = 0; n < total; n++) {
    let pick = -1;
    for (let i = 0; i < queues.length; i++) {
      const q = queues[i];
      if (!q.qs.length || q.id === prev) continue;
      if (pick < 0 || q.qs.length > queues[pick].qs.length) pick = i;
    }
    // 只剩同一个词（当天只有 1 个词）时才允许连着考
    if (pick < 0) pick = queues.findIndex((q) => q.qs.length > 0);
    const q = queues[pick];
    out.push(q.qs.shift() as QuizQuestion);
    prev = q.id;
  }
  return out;
}

/**
 * 错题复习轮：只给错词按该库题型重新出题，并给每题标上所属词库，
 * 便于跨词库复习时答错按各自库的题型重欠。无错词返回空数组。
 */
export function makeBankReviewRound(
  bank: PlanWord[],
  bankKey: BankKey,
  wrongWords: PlanWord[],
  dims: QuizDim[],
  seed: number,
): QuizQuestion[] {
  if (!wrongWords.length) return [];
  return makeTestRound(bank, wrongWords, dims, seed).map((q) => ({ ...q, bank: bankKey }));
}

/** 判分：忽略首尾空格，大小写不敏感 */
export function checkAnswer(input: string, answer: string): boolean {
  return input.trim().toLowerCase() === answer.trim().toLowerCase();
}

const normWritten = (s: string): string => s.trim().toLowerCase().replace(/\s+/g, " ");

/**
 * 动变默写判分：源数据里 abode / abided、was / were 这类写法用「 / 」并列，
 * 命中任一写法即正确；仍忽略大小写与多余空格。
 */
export function checkVariant(input: string, answer: string): boolean {
  const written = normWritten(input);
  if (!written) return false;
  return answer
    .split("/")
    .map(normWritten)
    .filter(Boolean)
    .includes(written);
}
