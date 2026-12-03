/**
 * 同步合并语义（与服务端 app/services/merge.py 保持同语义，红线）。
 * 原则：合并 = 保留「欠得多/进度多」的状态，绝不覆盖丢失。
 */

type MasteryItem = { word_id: string; mastered_dims: string[] };
type MistakeItem = { word_id: string; dims: string[]; stage: number; due_at: string; repeats: number };
type ProgressItem = { key: string; seen: string[]; idx: number };
type PlanData = {
  length: number;
  /** 测验完成的天（原有语义） */
  days_done: string[];
  /** 学习完成的天（当天每个非空词库都翻到最后一张）；缺省兼容老数据 */
  study_days_done?: string[];
  reading_length: number;
  reading_days_done: string[];
  /** 阅读计划覆盖的教材 id；空/缺省 = 全部教材（兼容老数据） */
  reading_books?: string[];
  /** 词汇计划覆盖的词库 id；空/缺省 = 当前级别全部词库（兼容老数据） */
  banks?: string[];
  /** 每个词库的测试题型 {词库: [spell/w2m/m2w]}；缺省 = 该库默认题型（兼容老数据） */
  bank_dims?: Record<string, string[]>;
  /** 词汇计划是否把每个词库整体打乱后再分天；缺省 = false（兼容老数据） */
  word_shuffle?: boolean;
  /** 词汇计划测验是否隐藏播放声音按钮；缺省 = false（兼容老数据） */
  word_silent?: boolean;
  /** 已完成计划摘要（gen=计划代际，days=天数）；新建计划不清，用于展示累计打卡 */
  completions?: PlanCompletion[];
  /** 词汇计划结构变更时间（创建/删除/改天数）；用于让“删除”覆盖服务端旧计划 */
  plan_updated_at?: number;
  /** 阅读计划结构变更时间（创建/删除） */
  reading_updated_at?: number;
};
type PlanCompletion = { gen: number; at: number; days: number };
type CustomWordItem = {
  id: number;
  word: string;
  pos: string;
  definition: string;
  example_en: string;
  example_cn: string;
  /** 管理员批量导入时标注的词库与级别（手动添加为空） */
  bank?: string;
  exam?: string;
};
type CustomSentenceItem = {
  sid: string;
  book: string;
  test_no: number;
  part: number;
  en: string;
  cn: string;
  key: string;
  note: string;
};
export type SyncData = {
  mastery: MasteryItem[];
  mistakes: MistakeItem[];
  progress: ProgressItem[];
  plan: PlanData;
  custom_words: CustomWordItem[];
  custom_sentences: CustomSentenceItem[];
};
export type { MasteryItem, MistakeItem, ProgressItem, PlanData, PlanCompletion, CustomWordItem, CustomSentenceItem };

export const EMPTY_PLAN: PlanData = {
  length: 0,
  days_done: [],
  study_days_done: [],
  reading_length: 0,
  reading_days_done: [],
  reading_books: [],
  banks: [],
  bank_dims: {},
  word_shuffle: false,
  word_silent: false,
  completions: [],
  plan_updated_at: 0,
  reading_updated_at: 0,
};

function splitDims(v: string[] | string | undefined): string[] {
  if (Array.isArray(v)) return v.filter(Boolean);
  return (v ?? "").split(",").filter(Boolean);
}

function toSeen(v: unknown): string[] {
  return Array.isArray(v) ? v.map(String) : [];
}

export function mergeMastery(server: MasteryItem[], client: MasteryItem[]): MasteryItem[] {
  const byId = new Map<string, Set<string>>();
  for (const r of [...server, ...client]) {
    const set = byId.get(r.word_id) ?? new Set<string>();
    splitDims(r.mastered_dims).forEach((d) => set.add(d));
    byId.set(r.word_id, set);
  }
  return [...byId.entries()]
    .sort(([a], [b]) => (a < b ? -1 : 1))
    .map(([word_id, dims]) => ({ word_id, mastered_dims: [...dims].sort() }));
}

function mergeOneMistake(a: MistakeItem, b: MistakeItem): MistakeItem {
  const dims = [...new Set([...a.dims, ...b.dims])].sort();
  const fallbackDue = "9999-99-99";
  return {
    word_id: a.word_id,
    dims,
    stage: Math.min(a.stage, b.stage),
    due_at: [a.due_at || fallbackDue, b.due_at || fallbackDue].sort()[0],
    repeats: Math.min(a.repeats, b.repeats),
  };
}

export function mergeMistakes(server: MistakeItem[], client: MistakeItem[]): MistakeItem[] {
  const srv = new Map(server.map((r) => [r.word_id, r]));
  const out = new Map<string, MistakeItem>();
  for (const r of client) {
    const s = srv.get(r.word_id);
    out.set(r.word_id, s ? mergeOneMistake(s, r) : { ...r });
  }
  for (const r of server) if (!out.has(r.word_id)) out.set(r.word_id, { ...r });
  return [...out.values()].sort((a, b) => (a.word_id < b.word_id ? -1 : 1));
}

export function mergeProgress(server: ProgressItem[], client: ProgressItem[]): ProgressItem[] {
  const byKey = new Map<string, { seen: Set<string>; idx: number }>();
  for (const r of [...server, ...client]) {
    const cur = byKey.get(r.key) ?? { seen: new Set<string>(), idx: 0 };
    toSeen(r.seen).forEach((s) => cur.seen.add(s));
    cur.idx = Math.max(cur.idx, r.idx);
    byKey.set(r.key, cur);
  }
  return [...byKey.entries()]
    .sort(([a], [b]) => (a < b ? -1 : 1))
    .map(([key, v]) => ({ key, seen: [...v.seen].sort(), idx: v.idx }));
}

/** newer: 计划结构（创建/删除）以更新的一方为准；equal: 兼容老数据，按原并集语义 */
type PlanFreshness = "client" | "server" | "equal";

function freshness(serverAt: unknown, clientAt: unknown): PlanFreshness {
  const s = Number(serverAt) || 0;
  const c = Number(clientAt) || 0;
  if (c > s) return "client";
  if (s > c) return "server";
  return "equal";
}

function sortDays(days: Iterable<string>): string[] {
  return [...new Set(days)].sort((a, b) => Number(a) - Number(b));
}

/** {词库: 题型[]} 规范化：过滤空数组、去重排序；非对象视为空。 */
function normalizeBankDims(v: unknown): Record<string, string[]> {
  if (!v || typeof v !== "object" || Array.isArray(v)) return {};
  const out: Record<string, string[]> = {};
  for (const key of Object.keys(v as Record<string, unknown>).sort()) {
    const raw = (v as Record<string, unknown>)[key];
    if (!Array.isArray(raw)) continue;
    const dims = [...new Set(raw.filter((d): d is string => typeof d === "string" && d.length > 0))].sort();
    if (dims.length) out[key] = dims;
  }
  return out;
}

function hasBankDims(v: Record<string, string[]>): boolean {
  return Object.keys(v).length > 0;
}

function normalizeCompletions(v: unknown): PlanCompletion[] {
  if (!Array.isArray(v)) return [];
  const out: PlanCompletion[] = [];
  for (const x of v) {
    if (!x || typeof x !== "object" || Array.isArray(x)) continue;
    const r = x as Record<string, unknown>;
    const gen = Math.max(Number(r.gen) || 0, 0);
    const at = Math.max(Number(r.at) || 0, 0);
    const days = Number(r.days) || 0;
    if (!Number.isFinite(days) || days <= 0) continue;
    out.push({ gen, at, days: Math.floor(days) });
  }
  return out;
}

/** 完成记录按计划代际并集（老数据无代际时按天数去重）；与服务端同语义，绝不丢记录。 */
export function mergePlanCompletions(server: unknown, client: unknown): PlanCompletion[] {
  const byKey = new Map<string, PlanCompletion>();
  for (const c of [...normalizeCompletions(server), ...normalizeCompletions(client)]) {
    const key = c.gen > 0 ? `g${c.gen}` : `l${c.days}`;
    const prev = byKey.get(key);
    if (!prev || c.at < prev.at) byKey.set(key, c);
  }
  return [...byKey.values()].sort((a, b) => a.at - b.at || a.gen - b.gen);
}

export function mergePlan(server: PlanData | undefined, client: PlanData | undefined): PlanData {
  const srv = server ?? EMPTY_PLAN;
  const cli = client ?? EMPTY_PLAN;
  const srvAt = Number(srv.plan_updated_at) || 0;
  const cliAt = Number(cli.plan_updated_at) || 0;

  // 词汇计划：创建/删除是结构性变更，新的时间戳覆盖旧的；同代际仍按 days_done 并集
  const vFresh = freshness(srvAt, cliAt);
  const length = vFresh === "client"
    ? cli.length || 0
    : vFresh === "server"
      ? srv.length || 0
      : cli.length || srv.length || 0;
  const days = vFresh === "client"
    ? toSeen(cli.days_done)
    : vFresh === "server"
      ? toSeen(srv.days_done)
      : [...toSeen(srv.days_done), ...toSeen(cli.days_done)];
  // 学习完成天与测验完成天同代际并集：两者独立记账，绝不由 days_done 推导
  const studyDays = vFresh === "client"
    ? toSeen(cli.study_days_done)
    : vFresh === "server"
      ? toSeen(srv.study_days_done)
      : [...toSeen(srv.study_days_done), ...toSeen(cli.study_days_done)];
  // 词库及其题型是同一份词汇计划的属性，不做并集：同代际客户端非空以客户端为准
  const vbanks = vFresh === "client"
    ? cli.banks ?? []
    : vFresh === "server"
      ? srv.banks ?? []
      : (cli.banks?.length ? cli.banks : srv.banks) ?? [];
  const cliBankDims = normalizeBankDims(cli.bank_dims);
  const srvBankDims = normalizeBankDims(srv.bank_dims);
  const vbankDims = vFresh === "client"
    ? cliBankDims
    : vFresh === "server"
      ? srvBankDims
      : (hasBankDims(cliBankDims) ? cliBankDims : srvBankDims);
  // 打乱顺序是同一份词汇计划的属性：新代际整份覆盖；同代际客户端明确带值优先
  const vShuffle = vFresh === "client"
    ? !!cli.word_shuffle
    : vFresh === "server"
      ? !!srv.word_shuffle
      : (cli.word_shuffle !== undefined ? !!cli.word_shuffle : !!srv.word_shuffle);
  // 测验无声同理：属于同一份计划的属性，不做并集
  const vSilent = vFresh === "client"
    ? !!cli.word_silent
    : vFresh === "server"
      ? !!srv.word_silent
      : (cli.word_silent !== undefined ? !!cli.word_silent : !!srv.word_silent);

  // 阅读计划独立时间戳
  const srvRAt = Number(srv.reading_updated_at) || 0;
  const cliRAt = Number(cli.reading_updated_at) || 0;
  const rFresh = freshness(srvRAt, cliRAt);
  const rlength = rFresh === "client"
    ? cli.reading_length || 0
    : rFresh === "server"
      ? srv.reading_length || 0
      : cli.reading_length || srv.reading_length || 0;
  const rdays = rFresh === "client"
    ? toSeen(cli.reading_days_done)
    : rFresh === "server"
      ? toSeen(srv.reading_days_done)
      : [...toSeen(srv.reading_days_done), ...toSeen(cli.reading_days_done)];
  // 教材选择是同一份计划的属性，不做并集：同代际客户端非空以客户端为准
  const rbooks = rFresh === "client"
    ? cli.reading_books ?? []
    : rFresh === "server"
      ? srv.reading_books ?? []
      : (cli.reading_books?.length ? cli.reading_books : srv.reading_books) ?? [];

  return {
    length,
    days_done: sortDays(days),
    study_days_done: sortDays(studyDays),
    reading_length: rlength,
    reading_days_done: sortDays(rdays),
    reading_books: [...new Set(rbooks)].sort(),
    banks: [...new Set(vbanks)].sort(),
    bank_dims: vbankDims,
    word_shuffle: vShuffle,
    word_silent: vSilent,
    // 完成记录与计划代际无关：新建计划只重置打卡，不丢历史完成
    completions: mergePlanCompletions(srv.completions, cli.completions),
    plan_updated_at: Math.max(srvAt, cliAt),
    reading_updated_at: Math.max(srvRAt, cliRAt),
  };
}

export function mergeCustomWords(server: CustomWordItem[], client: CustomWordItem[]): CustomWordItem[] {
  /** 按 word 小写为业务键取并集；同词双侧内容不同 → 服务端优先。 */
  const byWord = new Map<string, CustomWordItem>();
  for (const r of client) byWord.set(r.word.toLowerCase(), { ...r });
  for (const r of server) byWord.set(r.word.toLowerCase(), { ...r });
  return [...byWord.values()].sort((a, b) => (a.word.toLowerCase() < b.word.toLowerCase() ? -1 : 1));
}

export function mergeCustomSentences(server: CustomSentenceItem[], client: CustomSentenceItem[]): CustomSentenceItem[] {
  /** 按 sid 业务键取并集；冲突服务端优先（与 custom_words 一致）。 */
  const bySid = new Map<string, CustomSentenceItem>();
  for (const r of client) bySid.set(r.sid, { ...r });
  for (const r of server) bySid.set(r.sid, { ...r });
  return [...bySid.values()].sort((a, b) => (a.sid < b.sid ? -1 : 1));
}

export function mergeSyncData(server: SyncData, client: Partial<SyncData>): SyncData {
  return {
    mastery: mergeMastery(server.mastery ?? [], client.mastery ?? []),
    mistakes: mergeMistakes(server.mistakes ?? [], client.mistakes ?? []),
    progress: mergeProgress(server.progress ?? [], client.progress ?? []),
    plan: mergePlan(server.plan, client.plan),
    custom_words: mergeCustomWords(server.custom_words ?? [], client.custom_words ?? []),
    custom_sentences: mergeCustomSentences(server.custom_sentences ?? [], client.custom_sentences ?? []),
  };
}
