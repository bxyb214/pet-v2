/** 管理员内容修订：单词 / 听力 / 高思的覆盖读写与合并（纯逻辑 + API）。 */
import { api } from "./api";
import type { GaosiLecture, GaosiQuestion, GaosiStem } from "./gaosi";
import type { ListeningData } from "./listening";
import type { PlanWord } from "./plan";

/* ---------------------------------------------------------------- 单词 */
export interface WordEditPayload {
  pos: string;
  cn: string;
  phonetic: string;
  example: string;
  example_cn: string;
}

export interface WordEdit extends WordEditPayload {
  bank: string;
  word_id: string;
}

export async function loadWordEdits(): Promise<WordEdit[]> {
  try {
    const resp = await api<{ edits: WordEdit[] }>("/content/words");
    return Array.isArray(resp.edits) ? resp.edits : [];
  } catch {
    return [];
  }
}

export async function saveWordEdit(
  bank: string,
  wordId: string,
  payload: WordEditPayload,
): Promise<WordEdit> {
  return api<WordEdit>(`/content/words/${encodeURIComponent(bank)}/${encodeURIComponent(wordId)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function resetWordEdit(bank: string, wordId: string): Promise<void> {
  await api(`/content/words/${encodeURIComponent(bank)}/${encodeURIComponent(wordId)}`, {
    method: "DELETE",
  });
}

/** 把覆盖字段写回词库（按 bank + word_id 精确定位；未命中的覆盖安全忽略）。 */
export function applyWordEdits(
  banks: Record<string, PlanWord[]>,
  edits: WordEdit[],
): void {
  for (const e of edits) {
    const list = banks[e.bank];
    if (!list) continue;
    const word = list.find((w) => w.id === e.word_id);
    if (!word) continue;
    word.pos = e.pos;
    word.cn = e.cn;
    word.phonetic = e.phonetic;
    word.example = e.example;
    word.example_cn = e.example_cn;
  }
}

/* ---------------------------------------------------------------- 听力 */
export interface ListeningSentenceEdit {
  i: number;
  text: string;
}

export interface ListeningEditPayload {
  transcript: string;
  sentences: ListeningSentenceEdit[];
}

export interface ListeningEdit extends ListeningEditPayload {
  test_no: number;
  part: number;
}

export async function loadListeningEdits(exam: string): Promise<ListeningEdit[]> {
  try {
    const resp = await api<{ edits: ListeningEdit[] }>(
      `/content/listening/${encodeURIComponent(exam)}`,
    );
    return Array.isArray(resp.edits) ? resp.edits : [];
  } catch {
    return [];
  }
}

export async function saveListeningEdit(
  exam: string,
  testNo: number,
  part: number,
  payload: ListeningEditPayload,
): Promise<ListeningEdit> {
  return api<ListeningEdit>(
    `/content/listening/${encodeURIComponent(exam)}/${testNo}/${part}`,
    { method: "PUT", body: JSON.stringify(payload) },
  );
}

export async function resetListeningEdit(exam: string, testNo: number, part: number): Promise<void> {
  await api(`/content/listening/${encodeURIComponent(exam)}/${testNo}/${part}`, {
    method: "DELETE",
  });
}

/** 覆盖原文 / 字幕文本；时间轴与其它字段保持静态数据不变。 */
export function applyListeningEdits(data: ListeningData, edits: ListeningEdit[]): void {
  for (const e of edits) {
    const test = data.tests.find((t) => t.no === e.test_no);
    const part = test?.parts.find((p) => p.part === e.part);
    if (!part) continue;
    if (typeof e.transcript === "string") part.transcript = e.transcript;
    for (const s of e.sentences ?? []) {
      const line = part.sentences[s.i];
      if (line) line.text = s.text;
    }
  }
}

/* ---------------------------------------------------------------- 高思 */
export interface GaosiItemEdit {
  index: number | null;
  text: string;
}

export interface GaosiSolutionEdit {
  knowledge: string;
  analysis: string;
  steps: string[];
  verification: string;
}

export interface GaosiEditPayload {
  text: string;
  items: GaosiItemEdit[];
  answer: string[];
  solution: GaosiSolutionEdit;
  /** 富文本题干（含答案占位）；旧数据没有此字段 */
  stem?: GaosiStem | null;
}

export interface GaosiEdit extends GaosiEditPayload {
  question_id: string;
}

export async function loadGaosiEdits(lectureNo: number): Promise<GaosiEdit[]> {
  try {
    const resp = await api<{ edits: GaosiEdit[] }>(`/content/gaosi/${lectureNo}`);
    return Array.isArray(resp.edits) ? resp.edits : [];
  } catch {
    return [];
  }
}

export async function saveGaosiEdit(
  lectureNo: number,
  questionId: string,
  payload: GaosiEditPayload,
): Promise<GaosiEdit> {
  return api<GaosiEdit>(
    `/content/gaosi/${lectureNo}/${encodeURIComponent(questionId)}`,
    { method: "PUT", body: JSON.stringify(payload) },
  );
}

export async function resetGaosiEdit(lectureNo: number, questionId: string): Promise<void> {
  await api(`/content/gaosi/${lectureNo}/${encodeURIComponent(questionId)}`, {
    method: "DELETE",
  });
}

/** 把覆盖字段写到题目对象；解析字段缺失时补一个空解析壳。 */
export function applyGaosiEdit(q: GaosiQuestion, edit: GaosiEdit): void {
  if (typeof edit.text === "string") q.text = edit.text;
  if (Array.isArray(edit.items)) q.items = edit.items.map((it) => ({ index: it.index ?? null, text: it.text ?? "" }));
  if (edit.stem && typeof edit.stem.html === "string" && Array.isArray(edit.stem.slots)) {
    q.stem = {
      html: edit.stem.html,
      slots: edit.stem.slots.map((slot) => ({
        id: slot.id,
        kind: slot.kind === "choice" ? "choice" : "blank",
        answers: [...(slot.answers ?? [])],
        options: [...(slot.options ?? [])],
        correct: Number(slot.correct ?? 0),
      })),
    };
  } else if (edit.stem === null) {
    delete q.stem;
  }
  const sol = q.solution ?? {
    knowledge: "", analysis: "", steps: [], verification: "", answer: [], official_match: "",
  };
  if (Array.isArray(edit.answer)) sol.answer = edit.answer;
  if (edit.solution) {
    sol.knowledge = edit.solution.knowledge ?? sol.knowledge;
    sol.analysis = edit.solution.analysis ?? sol.analysis;
    sol.steps = edit.solution.steps ?? sol.steps;
    sol.verification = edit.solution.verification ?? sol.verification;
  }
  q.solution = sol;
}

/** 按 question_id 合并整讲的覆盖内容。 */
export function applyGaosiEdits(lecture: GaosiLecture, edits: GaosiEdit[]): void {
  if (!edits.length) return;
  const byId = new Map<string, GaosiEdit>();
  for (const e of edits) if (e.question_id) byId.set(e.question_id, e);
  for (const section of lecture.sections) {
    for (const q of section.questions ?? []) {
      const edit = byId.get(q.id);
      if (edit) applyGaosiEdit(q, edit);
    }
  }
}
