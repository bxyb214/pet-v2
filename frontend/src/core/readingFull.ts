/** 阅读全文：静态数据加载与阅读首页目录合并（纯逻辑，可测）。 */
import { api } from "./api";
import type { ReadingData, RSentence, RTest } from "./reading";

export interface FullBook { id: string; name: string; desc: string; fullOnly?: boolean }
export interface FullTestEntry {
  no: number;
  book: string;
  title: string;
  note?: string;
  sentence: boolean;
  full: boolean;
  fullOnly: boolean;
  partCount: number;
  url: string;
}
export interface FullIndex {
  schema: number;
  exam: string;
  built?: string;
  books: FullBook[];
  tests: FullTestEntry[];
  meta: { tests: number; parts: number; built: string };
}

export interface FullPart {
  part: number;
  kind: string;
  text: string;
}
export interface FullText {
  schema: number;
  exam: string;
  test_no: number;
  book: string;
  title: string;
  parts: FullPart[];
  built: string;
}

const indexCache = new Map<string, FullIndex>();
const textCache = new Map<string, FullText>();

export function fullIndexUrl(exam: string): string {
  return exam === "ket" ? "/data/ket/reading-full-index.json" : "/data/reading-full-index.json";
}

/** 单套全文地址（构建产物固定命名，索引缺失时也能按约定取到）。 */
export function fullTextUrl(exam: string, testNo: number): string {
  return exam === "ket" ? `/data/ket/reading-full/${testNo}.json` : `/data/reading-full/${testNo}.json`;
}

async function fetchJson<T>(url: string): Promise<T | null> {
  try {
    const res = await fetch(url, { cache: "no-cache" });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

/** 阅读首页的全文索引；缺失时返回 null（不显示「全文」入口）。 */
export async function loadFullIndex(exam: string): Promise<FullIndex | null> {
  const hit = indexCache.get(exam);
  if (hit) return hit;
  const data = await fetchJson<FullIndex>(fullIndexUrl(exam));
  if (data && Array.isArray(data.tests)) indexCache.set(exam, data);
  return data;
}

/** 单套全文（按索引里给的 url 取，KET/PET 路径不同）。 */
export async function loadFullText(exam: string, url: string): Promise<FullText | null> {
  const key = `${exam}:${url}`;
  const hit = textCache.get(key);
  if (hit) return hit;
  const data = await fetchJson<FullText>(url);
  if (data && Array.isArray(data.parts)) textCache.set(key, data);
  return data;
}

/** 仅测试用：清空内存缓存。 */
export function resetReadingFullCache(): void {
  indexCache.clear();
  textCache.clear();
}

/** 管理员覆盖后的正文：part → HTML。未覆盖的 Part 用离线生成的默认正文。 */
export type FullEditMap = Record<number, string>;

export async function loadFullEdits(exam: string, testNo: number): Promise<FullEditMap> {
  try {
    const resp = await api<{ parts: Record<string, string> }>(`/reading/full/${exam}/${testNo}`);
    const out: FullEditMap = {};
    for (const [k, v] of Object.entries(resp.parts ?? {})) {
      const n = Number(k);
      if (n > 0 && typeof v === "string" && v) out[n] = v;
    }
    return out;
  } catch {
    return {};
  }
}

/** 保存一个 Part 的富文本（返回清洗后的 HTML；空串表示已清空/恢复默认）。 */
export async function saveFullEdit(
  exam: string, testNo: number, part: number, html: string,
): Promise<string> {
  const resp = await api<{ html: string }>(`/reading/full/${exam}/${testNo}/${part}`, {
    method: "PUT",
    body: JSON.stringify({ html }),
  });
  return resp.html ?? "";
}

/** 恢复该 Part 的默认正文。 */
export async function resetFullEdit(exam: string, testNo: number, part: number): Promise<void> {
  await api(`/reading/full/${exam}/${testNo}/${part}`, { method: "DELETE" });
}

export interface CatalogPart { part: number; kind: string; sentences: RSentence[] }
export interface CatalogTest {
  no: number;
  book: string;
  title: string;
  note?: string;
  parts: CatalogPart[];
  sentenceCount: number;
  partCount: number;
  hasFull: boolean;
  fullOnly: boolean;
}
export interface CatalogBook {
  id: string;
  name: string;
  desc: string;
  fullOnly: boolean;
  tests: CatalogTest[];
  testCount: number;
  sentCount: number;
}

function sentenceCount(t: RTest): number {
  return t.parts.reduce((a, p) => a + p.sentences.length, 0);
}

/**
 * 合并「有句子数据的套题」与「仅全文套题」：
 * - 句子套题保留精读/测验，索引里有全文时标 hasFull（每个 Part 加「全文」）；
 * - 仅全文套题（PET 真题 1–3）追加到所属书，不造空 part，避免污染计划/测验。
 */
export function mergeReadingCatalog(reading: ReadingData, index: FullIndex | null): CatalogBook[] {
  const fullByNo = new Map<number, FullTestEntry>();
  for (const t of index?.tests ?? []) fullByNo.set(t.no, t);
  const books: CatalogBook[] = [];
  const used = new Set<string>();

  for (const b of reading.books) {
    const tests = reading.tests
      .filter((t) => (t.book || "t2") === b.id)
      .map((t): CatalogTest => {
        const full = fullByNo.get(t.no);
        return {
          no: t.no,
          book: b.id,
          title: t.title,
          note: t.note,
          parts: t.parts.map((p) => ({ part: p.part, kind: p.kind, sentences: p.sentences })),
          sentenceCount: sentenceCount(t),
          partCount: full?.partCount ?? t.parts.length,
          hasFull: !!full?.full,
          fullOnly: false,
        };
      });
    used.add(b.id);
    books.push({
      id: b.id,
      name: b.name,
      desc: b.desc,
      fullOnly: false,
      tests,
      testCount: tests.length,
      sentCount: tests.reduce((a, t) => a + t.sentenceCount, 0),
    });
  }

  for (const b of index?.books ?? []) {
    if (used.has(b.id)) continue;
    const tests = (index?.tests ?? [])
      .filter((t) => t.book === b.id)
      .map((t): CatalogTest => ({
        no: t.no,
        book: b.id,
        title: t.title,
        note: t.note,
        parts: [],
        sentenceCount: 0,
        partCount: t.partCount,
        hasFull: t.full,
        fullOnly: true,
      }));
    if (!tests.length) continue;
    books.push({
      id: b.id,
      name: b.name,
      desc: b.desc,
      fullOnly: true,
      tests,
      testCount: tests.length,
      sentCount: 0,
    });
  }
  return books;
}

/** 仅全文套题数量（首页副标题用）。 */
export function countFullOnly(books: CatalogBook[]): number {
  return books.reduce((a, b) => a + b.tests.filter((t) => t.fullOnly).length, 0);
}
