/** 高思导引练习记录：做题状态、讲次进度、错题本（按账号存本机）。 */

export type AttemptStatus = "correct" | "wrong";

export type GaosiAttempt = {
  qid: string;
  status: AttemptStatus;
  answers: string[];
  at: string;
};

export type GaosiMistake = {
  qid: string;
  no: number;
  lectureTitle: string;
  section: string;
  number: number | null;
  answers: string[];
  at: string;
};

/** 做题历史：移出错题/清空错题本不会删除，用于以后分析 */
export type GaosiHistoryEntry = {
  qid: string;
  no: number;
  lectureTitle: string;
  section: string;
  number: number | null;
  status: AttemptStatus;
  answers: string[];
  correct: string[];
  at: string;
};

export type GaosiPractice = {
  attempts: Record<string, GaosiAttempt>;
  mistakes: GaosiMistake[];
  history: GaosiHistoryEntry[];
};

export type AttemptInput = {
  qid: string;
  no: number;
  lectureTitle: string;
  section: string;
  number: number | null;
  status: AttemptStatus;
  answers: string[];
  /** 正确答案（历史记录用，旧调用可不传） */
  correct?: string[];
};

export const PRACTICE_KEY_PREFIX = "pet_gaosi_practice:";
export const MAX_HISTORY = 1500;

export function practiceKey(username?: string): string {
  return PRACTICE_KEY_PREFIX + (username || "anon");
}

export function emptyPractice(): GaosiPractice {
  return { attempts: {}, mistakes: [], history: [] };
}

function validPractice(raw: unknown): GaosiPractice {
  if (!raw || typeof raw !== "object") return emptyPractice();
  const obj = raw as Partial<GaosiPractice>;
  const attempts = obj.attempts && typeof obj.attempts === "object" ? obj.attempts : {};
  const mistakes = Array.isArray(obj.mistakes) ? obj.mistakes : [];
  const history = Array.isArray(obj.history)
    ? obj.history.filter((h): h is GaosiHistoryEntry => !!h && typeof h === "object")
    : [];
  return { attempts, mistakes, history };
}

export function loadPractice(username?: string): GaosiPractice {
  try {
    const raw = localStorage.getItem(practiceKey(username));
    return raw ? validPractice(JSON.parse(raw)) : emptyPractice();
  } catch {
    return emptyPractice();
  }
}

export function savePractice(data: GaosiPractice, username?: string): void {
  try {
    localStorage.setItem(practiceKey(username), JSON.stringify(data));
  } catch {
    /* 隐私模式等无法持久化时，本次会话仍可继续 */
  }
}

export function attemptOf(data: GaosiPractice, qid: string): GaosiAttempt | null {
  return data.attempts[qid] ?? null;
}

/** 答错入错题本；之后答对自动移出。返回新对象，便于触发响应式更新。 */
export function recordAttempt(
  data: GaosiPractice,
  input: AttemptInput,
  at = new Date().toISOString(),
): GaosiPractice {
  const attempt: GaosiAttempt = {
    qid: input.qid,
    status: input.status,
    answers: [...input.answers],
    at,
  };
  const attempts = { ...data.attempts, [input.qid]: attempt };
  let mistakes = data.mistakes.filter((m) => m.qid !== input.qid);
  if (input.status === "wrong") {
    mistakes = [{
      qid: input.qid,
      no: input.no,
      lectureTitle: input.lectureTitle,
      section: input.section,
      number: input.number,
      answers: [...input.answers],
      at,
    }, ...mistakes];
  }
  const entry: GaosiHistoryEntry = {
    qid: input.qid,
    no: input.no,
    lectureTitle: input.lectureTitle,
    section: input.section,
    number: input.number,
    status: input.status,
    answers: [...input.answers],
    correct: [...(input.correct ?? [])],
    at,
  };
  const history = [entry, ...(data.history ?? [])].slice(0, MAX_HISTORY);
  return { attempts, mistakes, history };
}

export function removeMistake(data: GaosiPractice, qid: string): GaosiPractice {
  return { ...data, mistakes: data.mistakes.filter((m) => m.qid !== qid) };
}

export function clearMistakes(data: GaosiPractice): GaosiPractice {
  return { ...data, mistakes: [] };
}

export type PracticeStat = {
  done: number;
  correct: number;
  wrong: number;
  total: number;
  percent: number;
};

export function statsFor(data: GaosiPractice, qids: string[]): PracticeStat {
  let correct = 0;
  let wrong = 0;
  for (const qid of qids) {
    const a = data.attempts[qid];
    if (a?.status === "correct") correct += 1;
    else if (a?.status === "wrong") wrong += 1;
  }
  const done = correct + wrong;
  const total = qids.length;
  return {
    done, correct, wrong, total,
    percent: total ? Math.round((done / total) * 100) : 0,
  };
}

/** 目录页用：按题号前缀（301-）统计该讲已做数 */
export function prefixStats(data: GaosiPractice, no: number, total: number): PracticeStat {
  return countByPrefix(data, `${no}-`, total);
}

const SECTION_CODE: Record<string, string> = {
  兴趣篇: "X",
  拓展篇: "T",
  超越篇: "C",
};

/** 讲次内单个篇目的进度：题号形如 301-X-01 / 301-T-01 / 301-C-01 */
export function sectionStats(
  data: GaosiPractice,
  no: number,
  section: string,
  total: number,
): PracticeStat {
  const code = SECTION_CODE[section];
  return countByPrefix(data, code ? `${no}-${code}-` : `${no}-`, total);
}

function countByPrefix(data: GaosiPractice, prefix: string, total: number): PracticeStat {
  let correct = 0;
  let wrong = 0;
  for (const [qid, a] of Object.entries(data.attempts)) {
    if (!qid.startsWith(prefix)) continue;
    if (a.status === "correct") correct += 1;
    else if (a.status === "wrong") wrong += 1;
  }
  const done = correct + wrong;
  return {
    done, correct, wrong, total,
    percent: total ? Math.round((done / total) * 100) : 0,
  };
}
