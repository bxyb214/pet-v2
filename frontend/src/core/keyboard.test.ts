import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  closeKeyboardHelp,
  handleKeyboardEvent,
  installKeyboardShortcuts,
  keyboardState,
  registerPageShortcuts,
  registerPlayerShortcuts,
  registerQuizShortcuts,
} from "./keyboard";

let uninstall: (() => void) | null = null;
const cleanups: Array<() => void> = [];

function track(cleanup: () => void): () => void {
  cleanups.push(cleanup);
  return cleanup;
}

function press(
  key: string,
  target: EventTarget = document.body,
  init: KeyboardEventInit = {},
): KeyboardEvent {
  const event = new KeyboardEvent("keydown", {
    key,
    bubbles: true,
    cancelable: true,
    ...init,
  });
  target.dispatchEvent(event);
  return event;
}

beforeEach(() => {
  uninstall = installKeyboardShortcuts();
});

afterEach(() => {
  while (cleanups.length) cleanups.pop()?.();
  closeKeyboardHelp();
  uninstall?.();
  uninstall = null;
  document.body.innerHTML = "";
});

describe("做题快捷键", () => {
  it("数字与字母选择选项", () => {
    const select = vi.fn();
    track(registerQuizShortcuts({
      kind: () => "choice",
      choiceCount: () => 3,
      select,
      answered: () => false,
    }));

    expect(press("2").defaultPrevented).toBe(true);
    expect(select).toHaveBeenLastCalledWith(1);
    press("C");
    expect(select).toHaveBeenLastCalledWith(2);
    press("a");
    expect(select).toHaveBeenLastCalledWith(0);

    select.mockClear();
    press("4");
    press("z");
    expect(select).not.toHaveBeenCalled();
  });

  it("Enter 提交；已作答后 Enter / 空格进入下一题", () => {
    let answered = false;
    const submit = vi.fn();
    const next = vi.fn();
    track(registerQuizShortcuts({
      kind: () => "blank",
      submit,
      next,
      answered: () => answered,
    }));

    press("Enter");
    expect(submit).toHaveBeenCalledTimes(1);
    expect(next).not.toHaveBeenCalled();

    answered = true;
    press("Enter");
    press(" ");
    expect(next).toHaveBeenCalledTimes(2);
  });

  it("输入框内不抢按键", () => {
    const input = document.createElement("input");
    input.type = "text";
    document.body.appendChild(input);
    const select = vi.fn();
    const submit = vi.fn();
    track(registerQuizShortcuts({
      kind: () => "choice",
      choiceCount: () => 3,
      select,
      submit,
      answered: () => false,
    }));

    press("2", input);
    press("Enter", input);
    press("?", input);
    expect(select).not.toHaveBeenCalled();
    expect(submit).not.toHaveBeenCalled();
    expect(keyboardState.helpOpen).toBe(false);
  });

  it("按钮上的空格保留原生点击，禁用按钮交给快捷键", () => {
    const button = document.createElement("button");
    document.body.appendChild(button);
    const next = vi.fn();
    track(registerQuizShortcuts({
      kind: () => "choice",
      answered: () => true,
      next,
    }));

    const ev = press(" ", button);
    expect(next).not.toHaveBeenCalled();
    expect(ev.defaultPrevented).toBe(false);

    button.disabled = true;
    press(" ", button);
    expect(next).toHaveBeenCalledTimes(1);
  });

  it("单选聚焦时 Enter 提交，空格保留原生选择", () => {
    const radio = document.createElement("input");
    radio.type = "radio";
    document.body.appendChild(radio);
    const submit = vi.fn();
    track(registerQuizShortcuts({
      kind: () => "choice",
      choiceCount: () => 2,
      submit,
      answered: () => false,
    }));

    const space = press(" ", radio);
    expect(space.defaultPrevented).toBe(false);
    expect(submit).not.toHaveBeenCalled();
    press("Enter", radio);
    expect(submit).toHaveBeenCalledTimes(1);
  });

  it("已作答后数字不再改答案", () => {
    const select = vi.fn();
    track(registerQuizShortcuts({
      kind: () => "choice",
      choiceCount: () => 3,
      select,
      answered: () => true,
    }));
    press("1");
    expect(select).not.toHaveBeenCalled();
  });

  it("Ctrl / Alt / Meta 组合键不拦截", () => {
    const select = vi.fn();
    track(registerQuizShortcuts({
      kind: () => "choice",
      choiceCount: () => 3,
      select,
    }));
    press("1", document.body, { ctrlKey: true });
    press("2", document.body, { metaKey: true });
    press("3", document.body, { altKey: true });
    expect(select).not.toHaveBeenCalled();
  });
});

describe("播放器与题目导航", () => {
  it("空格播放暂停，方向键快退快进，Shift 30 秒，音量 / 静音 / 全屏", () => {
    const toggle = vi.fn();
    const seekBy = vi.fn();
    const volumeBy = vi.fn();
    const toggleMute = vi.fn();
    const fullscreen = vi.fn();
    track(registerPlayerShortcuts({
      kind: "video", toggle, seekBy, volumeBy, toggleMute, fullscreen,
    }));

    press(" ");
    expect(toggle).toHaveBeenCalledTimes(1);
    press("ArrowRight");
    expect(seekBy).toHaveBeenLastCalledWith(5);
    press("ArrowLeft", document.body, { shiftKey: true });
    expect(seekBy).toHaveBeenLastCalledWith(-30);
    press("ArrowUp");
    expect(volumeBy).toHaveBeenLastCalledWith(0.1);
    press("ArrowDown");
    expect(volumeBy).toHaveBeenLastCalledWith(-0.1);
    press("m");
    expect(toggleMute).toHaveBeenCalledTimes(1);
    press("F");
    expect(fullscreen).toHaveBeenCalledTimes(1);
    expect(keyboardState.playerKind).toBe("video");
    expect(keyboardState.playerFullscreen).toBe(true);
  });

  it("方向键切换题目；有播放器时优先控制播放器", () => {
    const prev = vi.fn();
    const next = vi.fn();
    track(registerPageShortcuts({ prev, next }));

    press("ArrowLeft");
    press("ArrowRight");
    expect(prev).toHaveBeenCalledTimes(1);
    expect(next).toHaveBeenCalledTimes(1);

    const seekBy = vi.fn();
    track(registerPlayerShortcuts({ kind: "audio", toggle: vi.fn(), seekBy }));
    prev.mockClear();
    next.mockClear();
    press("ArrowRight");
    expect(seekBy).toHaveBeenCalledWith(5);
    expect(next).not.toHaveBeenCalled();
  });
});

describe("快捷键说明", () => {
  it("? 开关说明，打开后屏蔽做题键，Esc 关闭", () => {
    const select = vi.fn();
    track(registerQuizShortcuts({
      kind: () => "choice",
      choiceCount: () => 3,
      select,
    }));

    expect(press("?").defaultPrevented).toBe(true);
    expect(keyboardState.helpOpen).toBe(true);
    press("1");
    expect(select).not.toHaveBeenCalled();
    press("Escape");
    expect(keyboardState.helpOpen).toBe(false);

    press("？");
    expect(keyboardState.helpOpen).toBe(true);
    press("?");
    expect(keyboardState.helpOpen).toBe(false);
  });

  it("注销后不再响应，计数归零", () => {
    const select = vi.fn();
    const off = registerQuizShortcuts({
      kind: () => "choice",
      choiceCount: () => 3,
      select,
    });
    expect(keyboardState.quiz).toBe(1);
    off();
    expect(keyboardState.quiz).toBe(0);
    press("1");
    expect(select).not.toHaveBeenCalled();
  });

  it("原始事件处理函数可直接调用", () => {
    const event = new KeyboardEvent("keydown", { key: "?", cancelable: true });
    expect(handleKeyboardEvent(event)).toBe(true);
    expect(keyboardState.helpOpen).toBe(true);
    closeKeyboardHelp();
  });
});
