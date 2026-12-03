/**
 * 计划切分（F-1）：每种词库各自平均分到各天，任意天数，不重不漏（V1/P1）。
 * 对每个词库，第 d 天取 [floor(d*L/N), floor((d+1)*L/N))：
 * 各天条数最多差 1，余量均匀散布；只要 L >= N，每天都有该词库的词。
 * 默认切片保持词库原始顺序；开启「打乱顺序」时先按 shuffleSeed（计划生成时间）
 * 对每个参与计划的词库做确定性洗牌再切分：每天词集随机，刷新与换设备后不变。
 * 计划测试仍在 `makeTestRound` 里按「库 + 天 + 题型」确定性乱序出题。
 */

/** 词库 id（bimo/gaopin/guding/tongyi/kword/kcore/kphrase/ksyn…），可扩展 */
export type BankKey = string;

export interface PlanWord {
  id: string;
  en: string;
  cn: string;
  /** 同义替换库：alt 为纯英文同义短语，alt_cn 为其中文释义 */
  alt?: string;
  alt_cn?: string;
  /** 动变库（不规则动词）：过去式 / 过去分词，可含「 / 」分隔的多种写法 */
  past?: string;
  pp?: string;
  /** banks.json 附加字段（phonetic/pos/example/audio 等） */
  [k: string]: unknown;
}

export type WordBanks = Record<BankKey, PlanWord[]>;

export interface PlanDay {
  day: number; // 1-based
  /** 每库当天的词；键即词库 id（PET / KET 均为四库） */
  banks: Record<BankKey, PlanWord[]>;
  total: number;
}

function chunk<T>(arr: T[], size: number): T[][] {
  if (size <= 0) return arr.length ? [arr] : [];
  const out: T[][] = [];
  for (let i = 0; i < arr.length; i += size) out.push(arr.slice(i, i + size));
  return out;
}

/** 把计划种子和词库 id 混成一个 32 位种子，避免各库洗出同一排列。 */
function mixSeed(seed: number, key: string): number {
  let h = (2166136261 ^ (seed >>> 0)) >>> 0;
  for (let i = 0; i < key.length; i += 1) {
    h ^= key.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  return h >>> 0;
}

/** mulberry32：小、快、跨设备确定性的 PRNG。 */
function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** 确定性洗牌（Fisher–Yates）：同一 seed 在任何设备得到同一顺序。 */
export function shuffledWords(words: PlanWord[], seed: number): PlanWord[] {
  const out = [...words];
  const next = rng(seed);
  for (let i = out.length - 1; i > 0; i -= 1) {
    const j = Math.floor(next() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

/**
 * 切分用的词库：seed=0 保持原顺序；否则对参与计划的每个词库独立确定性打乱。
 * 不修改传入对象。
 */
export function planSourceBanks(
  banks: WordBanks,
  keys?: BankKey[],
  shuffleSeed = 0,
): WordBanks {
  if (!shuffleSeed) return banks;
  const out: WordBanks = { ...banks };
  const order = keys ?? Object.keys(banks);
  for (const key of order) {
    out[key] = shuffledWords(banks[key] ?? [], mixSeed(shuffleSeed, key));
  }
  return out;
}

/** 计划切分种子：开启打乱时用计划结构时间（plan_updated_at），否则 0。 */
export function shuffleSeedForPlan(plan: {
  word_shuffle?: boolean;
  plan_updated_at?: number;
}): number {
  return plan.word_shuffle ? Number(plan.plan_updated_at) || 1 : 0;
}

export function splitPlan(
  banks: WordBanks,
  days: number,
  keys?: BankKey[],
  shuffleSeed = 0,
): PlanDay[] {
  if (!Number.isInteger(days) || days <= 0) throw new Error("天数必须为正整数");
  const source = planSourceBanks(banks, keys, shuffleSeed);
  const order = (keys ?? Object.keys(source)).filter((k) => (source[k] ?? []).length > 0);

  const out: PlanDay[] = Array.from({ length: days }, (_, i) => ({
    day: i + 1,
    banks: {},
    total: 0,
  }));

  for (const key of order) {
    const words = source[key] ?? [];
    for (let d = 0; d < days; d++) {
      // 均匀散布余量：各天条数差 ≤1，且每天尽量都有该库
      const start = Math.floor((d * words.length) / days);
      const end = Math.floor(((d + 1) * words.length) / days);
      // 默认保持原顺序；打乱时 source 已是确定性洗牌后的顺序
      const slice = words.slice(start, end);
      out[d].banks[key] = slice;
      out[d].total += slice.length;
    }
  }
  return out;
}

/** 不变量校验：各库拼回 = 原库（集合一致、无重复）；每天词集仍与切分区一致；每库每天条数差 ≤1。 */
export function validatePlan(
  banks: WordBanks,
  plan: PlanDay[],
  keys?: BankKey[],
  shuffleSeed = 0,
): boolean {
  const source = planSourceBanks(banks, keys, shuffleSeed);
  const order = (keys ?? Object.keys(source)).filter((k) => (source[k] ?? []).length > 0);
  for (const key of order) {
    const original = (source[key] ?? []).map((w) => w.id);
    const originalSet = new Set(original);
    if (originalSet.size !== original.length) return false;
    const rebuilt = plan.flatMap((d) => d.banks[key] ?? []).map((w) => w.id);
    if (original.length !== rebuilt.length) return false;
    if (new Set(rebuilt).size !== rebuilt.length) return false;
    if (!rebuilt.every((id) => originalSet.has(id))) return false;
    // 每天词集必须与切分区间一致（顺序由调用方决定，测验另做乱序）
    for (let d = 0; d < plan.length; d++) {
      const start = Math.floor((d * original.length) / plan.length);
      const end = Math.floor(((d + 1) * original.length) / plan.length);
      const expected = new Set(original.slice(start, end));
      const actual = (plan[d].banks[key] ?? []).map((w) => w.id);
      if (actual.length !== expected.size) return false;
      if (!actual.every((id) => expected.has(id))) return false;
    }
    const counts = plan.map((d) => (d.banks[key] ?? []).length);
    if (counts.length && Math.max(...counts) - Math.min(...counts) > 1) return false;
  }
  return true;
}

/** 词汇计划是否已完成：1..length 的每一天都有打卡；无计划或天数非法返回 false。 */
export function isPlanComplete(
  length: number,
  daysDone: ReadonlyArray<string | number> | undefined,
): boolean {
  if (!Number.isInteger(length) || length <= 0) return false;
  const done = new Set((daysDone ?? []).map(String));
  for (let d = 1; d <= length; d += 1) {
    if (!done.has(String(d))) return false;
  }
  return true;
}

/** 单日星级：只学=1 星，只测=2 星，学+测=3 星，都没做=0。 */
export type PlanStarLevel = 0 | 1 | 2 | 3;

export function planStarLevel(
  day: number | string,
  quizDaysDone: ReadonlyArray<string | number> | undefined,
  studyDaysDone: ReadonlyArray<string | number> | undefined,
): PlanStarLevel {
  const key = String(day);
  const studied = (studyDaysDone ?? []).some((d) => String(d) === key);
  const quizzed = (quizDaysDone ?? []).some((d) => String(d) === key);
  if (studied && quizzed) return 3;
  if (quizzed) return 2;
  if (studied) return 1;
  return 0;
}

/** 周格星际取该周所有有效天的最低档：整周每天都到该档才点亮。 */
export function planWeekStarLevel(levels: ReadonlyArray<PlanStarLevel>): PlanStarLevel {
  if (!levels.length) return 0;
  return Math.min(...levels) as PlanStarLevel;
}

/** 阅读计划（R9）：单位是 Part，按顺序 ceil(parts/N) 切分，末天吸收余量。 */
export interface ReadingPartRef {
  book: string;
  testNo: number;
  part: number;
}

export interface ReadingPlanDay {
  day: number; // 1-based
  parts: ReadingPartRef[];
}

export function partKey(p: ReadingPartRef): string {
  return `${p.book}:${p.testNo}:${p.part}`;
}

/**
 * 计划覆盖的 Part 序列。
 * bookIds 有值：先按选择顺序排教材，再按 tests 顺序排套与 Part；
 * bookIds 为空：按 tests 顺序走全部教材（兼容未选教材的老计划）。
 */
export function readingParts(
  tests: { no: number; book?: string; parts: { part: number }[] }[],
  bookIds?: string[],
): ReadingPartRef[] {
  const bookOf = (t: { book?: string }): string => t.book || "t2";
  const order = bookIds && bookIds.length ? bookIds : [...new Set(tests.map(bookOf))];
  const out: ReadingPartRef[] = [];
  for (const book of order) {
    for (const t of tests) {
      if (bookOf(t) !== book) continue;
      for (const p of t.parts) out.push({ book, testNo: t.no, part: p.part });
    }
  }
  return out;
}

export function buildReadingPlan(parts: ReadingPartRef[], days: number): ReadingPlanDay[] {
  if (!Number.isInteger(days) || days <= 0) throw new Error("天数必须为正整数");
  const quota = Math.ceil(parts.length / days);
  return chunk(parts, quota).map((chunks, i) => ({ day: i + 1, parts: chunks }));
}

/** 反查 PartKey 属于第几天（1-based；不在计划中返回 0） */
export function readingDayOf(plan: ReadingPlanDay[], key: string): number {
  for (const d of plan) {
    if (d.parts.some((p) => partKey(p) === key)) return d.day;
  }
  return 0;
}

export function validateReadingPlan(parts: ReadingPartRef[], plan: ReadingPlanDay[]): boolean {
  const original = parts.map(partKey);
  const rebuilt = plan.flatMap((d) => d.parts.map(partKey));
  if (original.length !== rebuilt.length) return false;
  if (new Set(rebuilt).size !== rebuilt.length) return false;
  for (let i = 0; i < original.length; i++) {
    if (original[i] !== rebuilt[i]) return false;
  }
  return true;
}
