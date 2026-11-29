/**
 * 数学年级偏好（按账号存在本机 localStorage）：
 * - 影响李永乐课程/学习进度、侧栏「几年级学习中」与高思导引展示的年级
 * - 未选择过默认三年级（目前唯一已上线高思数据的年级）
 */
import { ref } from "vue";

export const MATH_GRADES = [3, 4, 5, 6] as const;
export type MathGrade = (typeof MATH_GRADES)[number];

export const DEFAULT_MATH_GRADE: MathGrade = 3;
export const MATH_GRADE_KEY_PREFIX = "pet_math_grade:";

export const MATH_GRADE_LABEL: Record<MathGrade, string> = {
  3: "三年级",
  4: "四年级",
  5: "五年级",
  6: "六年级",
};

export function gradeKey(username?: string): string {
  return MATH_GRADE_KEY_PREFIX + (username || "anon");
}

export function parseMathGrade(raw: string | null | undefined): MathGrade {
  const n = Number(raw);
  return (MATH_GRADES as readonly number[]).includes(n) ? (n as MathGrade) : DEFAULT_MATH_GRADE;
}

/** 切换年级后让依赖 getMathGrade() 的 computed 重新计算（侧栏等常驻组件） */
const revision = ref(0);

export function getMathGrade(username?: string): MathGrade {
  void revision.value;
  try {
    return parseMathGrade(localStorage.getItem(gradeKey(username)));
  } catch {
    return DEFAULT_MATH_GRADE;
  }
}

export function setMathGrade(grade: MathGrade, username?: string): void {
  try {
    localStorage.setItem(gradeKey(username), String(grade));
  } catch {
    /* 隐私模式等无法持久化时，本次会话仍可切换 */
  }
  revision.value += 1;
}
