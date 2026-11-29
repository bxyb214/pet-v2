/**
 * 额度用尽提示的全局触发器。
 *
 * api.ts 在收到 429 AI_CREDIT_EXHAUSTED 时、付费按钮在点击置灰态时都会调用；
 * 由 App.vue 中的 GlobalQuotaPrompt 注册对话框实现，避免 api ↔ aiStatus 循环依赖。
 */

type Handler = () => void;

let handler: Handler | null = null;

export function setQuotaPromptHandler(fn: Handler | null): void {
  handler = fn;
}

/** 弹出「AI 额度已用完」提示（带 AI 计费入口）。未挂载对话框时静默忽略。 */
export function promptQuotaExhausted(): void {
  handler?.();
}
