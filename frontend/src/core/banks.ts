/** 词库数据加载：静态产物 /data/banks.json（tools/build_data.py 生成）。 */
import { applyWordEdits, loadWordEdits } from "./contentEdits";
import type { PlanWord, WordBanks } from "./plan";

export type WordGroups = Record<string, Array<{ key: string; name: string; audio?: string }>>;

/** 每个词库属于哪个考试、显示名、考哪些维度 */
export interface BankMeta {
  exam: string;
  name: string;
  short: string;
  dims: string[];
  desc?: string;
}

/** 考试级别（KET / PET / 未来的 FCE、初中英语） */
export interface ExamMeta {
  id: string;
  name: string;
  desc?: string;
  soon?: boolean;
}

const PET_BANKS = ["bimo", "gaopin", "guding", "tongyi", "pirv"];
/** KET 四库：核心词 + 易混词已合并为必默（kconfuse 不再输出）；kirv 为不规则动词 */
const KET_BANKS = ["kword", "kcore", "kphrase", "ksyn", "kirv"];
/** 初中英语两库（词书 OCR 整理，暂只有单词） */
const JUNIOR_BANKS = ["jbimo", "jgaopin"];

export const ALL_BANK_KEYS = [...PET_BANKS, ...KET_BANKS, ...JUNIOR_BANKS];

/** 旧词库 key 的显示名兜底（历史生词带 kconfuse） */
const LEGACY_BANK_LABELS: Record<string, string> = { kconfuse: "必默" };

export function bankShortLabel(key: string, meta?: Record<string, BankMeta>): string {
  return meta?.[key]?.short || LEGACY_BANK_LABELS[key] || key;
}

export const EMPTY_BANKS: WordBanks = Object.fromEntries(ALL_BANK_KEYS.map((k) => [k, []]));

export const DEFAULT_EXAMS: ExamMeta[] = [
  { id: "pet", name: "PET" },
  { id: "ket", name: "KET" },
  { id: "junior", name: "初中英语" },
];

/**
 * 兼容旧版 banks.json：同义替换库曾把中英混在一个字段（如「a DVD you can keep 你可以拥有的 DVD」），
 * 且 cn 为 null。这里拆成英文 / 中文；新构建产物已是纯字段，本函数只做兜底。
 */
const CN_UNIT_PREFIXES = [
  "岁", "米", "世纪", "分钟", "小时", "公里", "公斤", "元", "块", "英镑", "美元",
  "年", "月", "日", "天", "个", "名", "位", "次", "倍", "折", "层", "楼",
  "号", "页", "题", "课", "班", "组", "级",
];
const CN_UNIT_EXCLUDE = ["年龄", "年纪", "年代", "年度", "年级", "日常", "日期", "日子"];

export function splitTermMeaning(term: string): { en: string; cn: string } {
  const s = String(term ?? "").trim();
  if (!s) return { en: "", cn: "" };
  const m = s.match(/^([\s\S]*?)([㐀-鿿][\s\S]*)$/);
  if (!m) return { en: s, cn: "" };
  let en = m[1];
  let cn = m[2];
  // 「10-metre cliff... 10 米高…」：末尾数字实际属于中文量词，挪回中文侧
  const num = en.match(/(\d+(?:[.,]\d+)?)\s*$/);
  if (num) {
    const token = num[1];
    const startsUnit = CN_UNIT_PREFIXES.some((u) => cn.startsWith(u));
    const excluded = CN_UNIT_EXCLUDE.some((u) => cn.startsWith(u));
    const duplicated = new RegExp(
      `(?<!\\d)${token.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?!\\d)`,
    ).test(cn);
    if (startsUnit && !excluded && !duplicated) {
      cn = num[0] + cn;
      en = en.slice(0, num.index ?? 0);
    }
  }
  return { en: en.trim(), cn: cn.trim() };
}

function normalizeWord(w: PlanWord): PlanWord {
  const out: PlanWord = { ...w };
  const altRaw = typeof w.alt === "string" ? w.alt.trim() : "";
  const altCnRaw = typeof w.alt_cn === "string" ? w.alt_cn.trim() : "";

  const cnRaw = typeof w.cn === "string" ? w.cn.trim() : "";
  if (!cnRaw || altRaw) {
    const { en, cn } = splitTermMeaning(String(w.en ?? ""));
    out.en = en || String(w.en ?? "");
    // 同义词本身可能只有英文题面，不要把英文塞进中文释义
    if (!cnRaw) out.cn = cn || (altRaw ? "" : String(w.en ?? ""));
  }

  if (altRaw) {
    const { en, cn } = splitTermMeaning(altRaw);
    out.alt = en || altRaw;
    if (!altCnRaw) out.alt_cn = cn;
  }
  return out;
}

export interface LoadedBanks {
  banks: WordBanks;
  groups: WordGroups;
  bankMeta: Record<string, BankMeta>;
  exams: ExamMeta[];
}

/** 取某个级别下的词库 id（保持 banks.json 里的顺序） */
export function bankKeysOf(meta: Record<string, BankMeta>, exam: string): string[] {
  return Object.keys(meta).filter((k) => meta[k].exam === exam);
}

/** 该级别下「有内容」的词库 id */
export function availableBankKeys(
  banks: WordBanks,
  meta: Record<string, BankMeta>,
  exam: string,
): string[] {
  return bankKeysOf(meta, exam).filter((k) => (banks[k] ?? []).length > 0);
}

export async function loadBanks(): Promise<LoadedBanks> {
  try {
    const [res, edits] = await Promise.all([
      fetch("/data/banks.json", { cache: "no-cache" }),
      loadWordEdits(),
    ]);
    if (!res.ok) return { banks: EMPTY_BANKS, groups: {}, bankMeta: {}, exams: DEFAULT_EXAMS };
    const json = await res.json();
    const banks: WordBanks = { ...EMPTY_BANKS, ...(json.banks ?? {}) };
    for (const key of Object.keys(banks)) {
      banks[key] = (banks[key] ?? []).map(normalizeWord);
    }
    // 管理员修订（按 bank + word_id）覆盖构建产物
    applyWordEdits(banks as Record<string, PlanWord[]>, edits);
    const bankMeta: Record<string, BankMeta> = json.bankMeta ?? {};
    // 老数据没有 bankMeta 时兜底：全部当 PET
    if (!Object.keys(bankMeta).length) {
      for (const k of PET_BANKS) bankMeta[k] = { exam: "pet", name: k, short: k, dims: ["m2w", "w2m", "spell"] };
    }
    return {
      banks,
      groups: json.groups ?? {},
      bankMeta,
      exams: json.exams?.length ? json.exams : DEFAULT_EXAMS,
    };
  } catch {
    return { banks: EMPTY_BANKS, groups: {}, bankMeta: {}, exams: DEFAULT_EXAMS };
  }
}

export type { PlanWord };
