/** 全局键盘快捷键：做题（选择 / 填空）与播放器控制。
 *
 * 页面在 setup 时注册自己的快捷键；AppLayout 里的「键盘操作」面板负责安装唯一一份
 * window keydown 监听，并按当前注册的上下文分发。输入框、文本域里不拦截按键。
 */

import { reactive } from "vue";

export type QuizKind = "choice" | "blank" | "text";

export type QuizShortcuts = {
  /** 当前是否可作答；设置页 / 结果页返回 false */
  active?: () => boolean;
  kind: () => QuizKind;
  /** 选择题选项数；0 表示当前不是选择题 */
  choiceCount?: () => number;
  /** 选择第 index 个选项（0 起）；各页面自行决定是否立即判分 */
  select?: (index: number) => void;
  /** 未作答时按 Enter */
  submit?: () => void;
  /** 已作答时按 Enter / 空格 */
  next?: () => void;
  answered?: () => boolean;
};

export type PageShortcuts = {
  active?: () => boolean;
  prev?: () => void;
  next?: () => void;
};

export type PlayerShortcuts = {
  active?: () => boolean;
  kind: "video" | "audio";
  toggle: () => void;
  seekBy: (seconds: number) => void;
  volumeBy?: (delta: number) => void;
  toggleMute?: () => void;
  fullscreen?: () => void;
};

type KeyboardState = {
  helpOpen: boolean;
  quiz: number;
  page: number;
  player: number;
  playerKind: "video" | "audio" | null;
  playerFullscreen: boolean;
};

export const keyboardState = reactive<KeyboardState>({
  helpOpen: false,
  quiz: 0,
  page: 0,
  player: 0,
  playerKind: null,
  playerFullscreen: false,
});

const quizStack: QuizShortcuts[] = [];
const pageStack: PageShortcuts[] = [];
const playerStack: PlayerShortcuts[] = [];

export function closeKeyboardHelp(): void {
  keyboardState.helpOpen = false;
}

export function toggleKeyboardHelp(): void {
  keyboardState.helpOpen = !keyboardState.helpOpen;
}

function current<T extends { active?: () => boolean }>(stack: T[]): T | undefined {
  for (let i = stack.length - 1; i >= 0; i -= 1) {
    if (stack[i].active?.() !== false) return stack[i];
  }
  return undefined;
}

function syncPlayers(): void {
  keyboardState.player = playerStack.length;
  // 说明面板按最近注册的播放器展示；元素挂载前 active() 可能还是 false
  const top = playerStack[playerStack.length - 1];
  keyboardState.playerKind = top?.kind ?? null;
  keyboardState.playerFullscreen = !!top?.fullscreen;
}

function register<T extends { active?: () => boolean }>(
  stack: T[],
  item: T,
  onChange: () => void,
): () => void {
  stack.push(item);
  onChange();
  let done = false;
  return () => {
    if (done) return;
    done = true;
    const index = stack.indexOf(item);
    if (index >= 0) stack.splice(index, 1);
    onChange();
  };
}

export function registerQuizShortcuts(s: QuizShortcuts): () => void {
  return register(quizStack, s, () => { keyboardState.quiz = quizStack.length; });
}

export function registerPageShortcuts(s: PageShortcuts): () => void {
  return register(pageStack, s, () => { keyboardState.page = pageStack.length; });
}

export function registerPlayerShortcuts(s: PlayerShortcuts): () => void {
  return register(playerStack, s, syncPlayers);
}

function isTyping(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  if (!el?.tagName) return false;
  if (el.isContentEditable) return true;
  if (el.closest("[role='slider']")) return true;
  if (el.tagName === "TEXTAREA" || el.tagName === "SELECT") return true;
  if (el.tagName !== "INPUT") return false;
  // 单选 / 复选 / 按钮不阻塞快捷键；文本、数字、range 等输入控件要保留原生按键
  const type = (el as HTMLInputElement).type.toLowerCase();
  return !["radio", "checkbox", "button", "submit", "reset"].includes(type);
}

/** 空格 / 回车在按钮和链接上保留原生点击；禁用按钮已无原生动作，可交给快捷键前进 */
function isNativeActivation(target: EventTarget | null, key: string): boolean {
  const el = target as HTMLElement | null;
  if (!el?.closest) return false;
  const control = el.closest("button, a, input, select, textarea, [role='button'], [role='link']");
  if (!control) return false;
  if (control instanceof HTMLButtonElement && control.disabled) return false;
  // 单选 / 复选：空格是原生选择，回车没有原生动作，交给做题快捷键提交
  if (control instanceof HTMLInputElement) {
    const type = control.type.toLowerCase();
    if (type === "radio" || type === "checkbox") return key === " ";
  }
  return true;
}

function tryQuiz(e: KeyboardEvent, q: QuizShortcuts): boolean {
  const answered = q.answered?.() === true;
  if (e.key === "Enter" || e.key === " ") {
    if (isNativeActivation(e.target, e.key)) return false;
    if (answered) {
      if (!q.next) return false;
      q.next();
      return true;
    }
    if (e.key !== "Enter" || !q.submit) return false;
    q.submit();
    return true;
  }
  if (answered) return false;
  const count = q.choiceCount?.() ?? 0;
  if (!count || !q.select) return false;
  let index = -1;
  if (/^[1-9]$/.test(e.key)) index = Number(e.key) - 1;
  else if (/^[a-fA-F]$/.test(e.key)) index = e.key.toUpperCase().charCodeAt(0) - 65;
  if (index < 0 || index >= count) return false;
  q.select(index);
  return true;
}

function tryPlayer(e: KeyboardEvent, p: PlayerShortcuts, shift: boolean): boolean {
  if (e.key === " ") {
    if (isNativeActivation(e.target, e.key)) return false;
    p.toggle();
    return true;
  }
  const step = shift ? 30 : 5;
  if (e.key === "ArrowLeft") {
    p.seekBy(-step);
    return true;
  }
  if (e.key === "ArrowRight") {
    p.seekBy(step);
    return true;
  }
  if (e.key === "ArrowUp" && p.volumeBy) {
    p.volumeBy(0.1);
    return true;
  }
  if (e.key === "ArrowDown" && p.volumeBy) {
    p.volumeBy(-0.1);
    return true;
  }
  if ((e.key === "m" || e.key === "M") && p.toggleMute) {
    p.toggleMute();
    return true;
  }
  if ((e.key === "f" || e.key === "F") && p.fullscreen) {
    void p.fullscreen();
    return true;
  }
  return false;
}

/** 返回 true 表示已消费该按键（调用方负责 preventDefault） */
export function handleKeyboardEvent(e: KeyboardEvent): boolean {
  if (e.defaultPrevented || e.isComposing) return false;
  const typing = isTyping(e.target);
  const plain = !e.ctrlKey && !e.metaKey && !e.altKey;
  const helpKey = e.key === "?" || e.key === "？";

  if (e.key === "Escape" && keyboardState.helpOpen) {
    closeKeyboardHelp();
    return true;
  }
  if (helpKey && plain && !typing) {
    toggleKeyboardHelp();
    return true;
  }
  if (keyboardState.helpOpen || typing || !plain) return false;

  const quiz = current(quizStack);
  if (quiz && tryQuiz(e, quiz)) return true;

  const player = current(playerStack);
  if (player && tryPlayer(e, player, e.shiftKey)) return true;

  if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
    const page = current(pageStack);
    const fn = e.key === "ArrowLeft" ? page?.prev : page?.next;
    if (fn) {
      fn();
      return true;
    }
  }
  return false;
}

/** 由 AppLayout 的键盘说明面板安装一次 */
export function installKeyboardShortcuts(): () => void {
  const onKey = (e: KeyboardEvent): void => {
    if (handleKeyboardEvent(e)) e.preventDefault();
  };
  window.addEventListener("keydown", onKey);
  return () => window.removeEventListener("keydown", onKey);
}
