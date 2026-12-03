/**
 * 学习页「已翻到该库最后一张」的本地临时进度。
 *
 * 只用于在当天尚未学完时记住哪些词库已经翻到最后一张；一旦当天所有词库
 * 都翻完，结果写入同步数据 `plan.study_days_done`，这里随即清除。
 * 按 用户 + 计划代际（plan_updated_at）+ 天 作用域，换账号/重建计划互不影响。
 */
const LS_PREFIX = "pet_study_progress::";
const VERSION = 1;

export interface StudyProgress {
  v: number;
  saved_at: number;
  banks: string[];
}

export function studyProgressScope(user: string, planUpdatedAt: number, day: number): string {
  if (!user || !Number.isInteger(day) || day < 1) return "";
  return `study:${user}:${Number(planUpdatedAt) || 0}:${day}`;
}

export function studyProgressKey(scope: string): string {
  return LS_PREFIX + scope;
}

function readBanks(scope: string): string[] {
  if (!scope) return [];
  try {
    const raw = localStorage.getItem(studyProgressKey(scope));
    if (!raw) return [];
    const parsed = JSON.parse(raw) as Partial<StudyProgress>;
    if (!parsed || parsed.v !== VERSION || !Array.isArray(parsed.banks)) return [];
    return [...new Set(parsed.banks.filter((b): b is string => typeof b === "string" && b.length > 0))];
  } catch {
    return [];
  }
}

export function loadStudyReached(scope: string): Set<string> {
  return new Set(readBanks(scope));
}

export function markStudyReached(scope: string, bank: string): void {
  if (!scope || !bank) return;
  const banks = readBanks(scope);
  if (banks.includes(bank)) return;
  banks.push(bank);
  try {
    const payload: StudyProgress = { v: VERSION, saved_at: Date.now(), banks };
    localStorage.setItem(studyProgressKey(scope), JSON.stringify(payload));
  } catch {
    /* 私密模式/配额不足：降级为不持久化 */
  }
}

export function clearStudyProgress(scope: string): void {
  if (!scope) return;
  try {
    localStorage.removeItem(studyProgressKey(scope));
  } catch {
    /* ignore */
  }
}

/**
 * 清理本用户旧计划代际的临时进度；不动其他用户与无关键。
 * 当前代际的所有天都保留（一天一个键）。
 */
export function pruneStudyProgress(user: string, planUpdatedAt: number): void {
  if (!user) return;
  const keep = `study:${user}:${Number(planUpdatedAt) || 0}:`;
  let keys: string[] = [];
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key?.startsWith(LS_PREFIX)) keys.push(key);
    }
  } catch {
    return;
  }
  for (const key of keys) {
    const scope = key.slice(LS_PREFIX.length);
    if (!scope.startsWith(`study:${user}:`)) continue;
    if (scope.startsWith(keep)) continue;
    try {
      localStorage.removeItem(key);
    } catch {
      /* ignore */
    }
  }
}
