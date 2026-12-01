/** 高思导引（三年级）：讲次索引与单讲内容（纯逻辑，静态 JSON 由 tools/build_gaosi_math.py 生成）。 */
import { applyGaosiEdits, loadGaosiEdits } from "./contentEdits";

export type GaosiRef = { answers: string[]; hint: string };

export type GaosiSolution = {
  knowledge: string;
  analysis: string;
  steps: string[];
  verification: string;
  answer: string[];
  official_match: string;
};

export type GaosiOption = string | { label?: string; text?: string };

/** 富文本题干里的答案占位：填空（可多个可接受答案）或选择（选项 + 正确项下标）。 */
export type GaosiSlotKind = "blank" | "choice";

export type GaosiStemSlot = {
  id: string;
  kind: GaosiSlotKind;
  answers: string[];
  options: string[];
  correct: number;
};

/** 管理员修订后的富文本题干；html 中每个 data-gaosi-slot 对应 slots 里的一项。 */
export type GaosiStem = {
  html: string;
  slots: GaosiStemSlot[];
};

export type GaosiQuestion = {
  id: string;
  section: string;
  number: number | null;
  stars: number;
  text: string;
  items: { index: number | null; text: string }[];
  images: { src: string; caption: string }[];
  /** 显式选择题选项；旧数据没有，前端会从题干推断 */
  options?: GaosiOption[];
  /** 管理员保存的富文本题干；存在时优先于 text/items 渲染与作答 */
  stem?: GaosiStem;
  solution?: GaosiSolution;
  reference?: GaosiRef;
};

export type GaosiParagraph = { page: string; text: string };

export type GaosiSection = {
  name: string;
  questions?: GaosiQuestion[];
  paragraphs?: GaosiParagraph[];
};

export type GaosiLecture = {
  no: number;
  slug: string;
  title: string;
  kind: "questions" | "reading";
  source?: string;
  sections: GaosiSection[];
};

export type GaosiIndexRow = {
  no: number;
  slug: string;
  title: string;
  kind: "questions" | "reading";
  count: number;
  sections: { name: string; count: number }[];
};

export type GaosiIndex = {
  grade: number;
  title: string;
  lectures: GaosiIndexRow[];
  meta: { lectures: number; questions: number; source: string };
};

/** 高思二级菜单的三个篇目；slug 用于路由，name 对应数据里的 sections.name */
export const GAOSI_SECTIONS = [
  { name: "兴趣篇", slug: "interest" },
  { name: "拓展篇", slug: "expand" },
  { name: "超越篇", slug: "advanced" },
] as const;

export type GaosiSectionName = (typeof GAOSI_SECTIONS)[number]["name"];

export function sectionSlug(name: string): string {
  return GAOSI_SECTIONS.find((s) => s.name === name)?.slug ?? GAOSI_SECTIONS[0].slug;
}

export function sectionBySlug(slug: string): GaosiSectionName {
  return GAOSI_SECTIONS.find((s) => s.slug === slug)?.name ?? GAOSI_SECTIONS[0].name;
}

let indexCache: GaosiIndex | null = null;
const lectureCache = new Map<number, GaosiLecture>();

export async function loadGaosiIndex(): Promise<GaosiIndex> {
  if (indexCache) return indexCache;
  const res = await fetch("/data/math/gaosi.json", { cache: "no-cache" });
  if (!res.ok) throw new Error("高思导引目录加载失败");
  indexCache = (await res.json()) as GaosiIndex;
  return indexCache;
}

/** 讲次不存在时返回 null（直接访问旧链接 / 未来年级） */
export async function loadGaosiLecture(no: number): Promise<GaosiLecture | null> {
  const hit = lectureCache.get(no);
  if (hit) return hit;
  const [res, edits] = await Promise.all([
    fetch(`/data/math/gaosi/${no}.json`, { cache: "no-cache" }),
    loadGaosiEdits(no),
  ]);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error("高思导引讲次加载失败");
  const data = (await res.json()) as GaosiLecture;
  applyGaosiEdits(data, edits);
  lectureCache.set(no, data);
  return data;
}

/** 管理员保存/恢复题目后清缓存，下次加载重新合并覆盖内容。 */
export function resetGaosiLectureCache(no?: number): void {
  if (no === undefined) lectureCache.clear();
  else lectureCache.delete(no);
}

export function questionCount(l: GaosiLecture): number {
  return l.sections.reduce((n, s) => n + (s.questions?.length ?? 0), 0);
}

export function starsText(n: number): string {
  return n > 0 ? "★".repeat(n) : "";
}
