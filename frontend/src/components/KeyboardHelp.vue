<template>
  <button
    type="button"
    class="kbd-btn"
    :class="{ open: keyboardState.helpOpen }"
    :aria-expanded="keyboardState.helpOpen"
    aria-haspopup="dialog"
    aria-label="键盘操作说明"
    title="键盘操作说明（?）"
    @click="toggleKeyboardHelp"
  >
    <svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <rect x="2.5" y="5.5" width="19" height="13" rx="3" />
      <path d="M6.4 9.2h.01M9.3 9.2h.01M12.2 9.2h.01M15.1 9.2h.01M18 9.2h.01M6.4 12.3h.01M9.3 12.3h.01M12.2 12.3h.01M15.1 12.3h.01M18 12.3h.01M8.2 15.4h7.6" />
    </svg>
    <span class="kbd-q" aria-hidden="true">?</span>
  </button>

  <n-modal
    :show="keyboardState.helpOpen"
    :mask-closable="true"
    :trap-focus="true"
    transform-origin="center"
    @update:show="(v: boolean) => { if (!v) closeKeyboardHelp(); }"
  >
    <section class="kbd-card" role="dialog" aria-modal="true" aria-labelledby="kbd-title">
      <header class="k-head">
        <span class="k-badge" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <rect x="2.5" y="5.5" width="19" height="13" rx="3" />
            <path d="M6.4 9.2h.01M9.3 9.2h.01M12.2 9.2h.01M15.1 9.2h.01M18 9.2h.01M6.4 12.3h.01M9.3 12.3h.01M12.2 12.3h.01M15.1 12.3h.01M18 12.3h.01M8.2 15.4h7.6" />
          </svg>
        </span>
        <div class="k-title">
          <h2 id="kbd-title">键盘操作</h2>
          <p>按 <kbd>?</kbd> 随时打开，<kbd>Esc</kbd> 关闭</p>
        </div>
        <button type="button" class="k-close" aria-label="关闭键盘说明" @click="closeKeyboardHelp">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </header>

      <div class="k-groups">
        <section class="k-group">
          <h3>全局</h3>
          <div class="k-row">
            <span>打开 / 关闭本说明</span>
            <span class="keys"><kbd>?</kbd></span>
          </div>
          <div class="k-row">
            <span>关闭说明</span>
            <span class="keys"><kbd>Esc</kbd></span>
          </div>
        </section>

        <section v-if="keyboardState.quiz" class="k-group">
          <h3>做题</h3>
          <div class="k-row">
            <span>选择选项</span>
            <span class="keys"><kbd>1</kbd><em>–</em><kbd>9</kbd><em>或</em><kbd>A</kbd><em>–</em><kbd>F</kbd></span>
          </div>
          <div class="k-row">
            <span>提交 / 已作答后下一题</span>
            <span class="keys"><kbd>Enter</kbd></span>
          </div>
          <div class="k-row">
            <span>填空之间切换</span>
            <span class="keys"><kbd>Tab</kbd><em>/</em><kbd>Shift</kbd><em>+</em><kbd>Tab</kbd></span>
          </div>
        </section>

        <section v-if="keyboardState.page" class="k-group">
          <h3>题目导航</h3>
          <div class="k-row">
            <span>上一题 / 下一题</span>
            <span class="keys"><kbd>←</kbd><kbd>→</kbd></span>
          </div>
        </section>

        <section v-if="keyboardState.player" class="k-group">
          <h3>{{ keyboardState.playerKind === "video" ? "视频播放器" : "音频播放器" }}</h3>
          <div class="k-row">
            <span>播放 / 暂停</span>
            <span class="keys"><kbd>空格</kbd></span>
          </div>
          <div class="k-row">
            <span>快退 / 快进 5 秒</span>
            <span class="keys"><kbd>←</kbd><kbd>→</kbd></span>
          </div>
          <div class="k-row">
            <span>快退 / 快进 30 秒</span>
            <span class="keys"><kbd>Shift</kbd><em>+</em><kbd>←</kbd><kbd>→</kbd></span>
          </div>
          <div class="k-row">
            <span>音量</span>
            <span class="keys"><kbd>↑</kbd><kbd>↓</kbd></span>
          </div>
          <div class="k-row">
            <span>静音</span>
            <span class="keys"><kbd>M</kbd></span>
          </div>
          <div v-if="keyboardState.playerFullscreen" class="k-row">
            <span>全屏</span>
            <span class="keys"><kbd>F</kbd></span>
          </div>
        </section>
      </div>

      <p class="k-foot">
        输入框里直接打字，快捷键不会打断输入；填空可用 <kbd>Tab</kbd> 在空位之间移动。
      </p>
    </section>
  </n-modal>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted } from "vue";
import { NModal } from "naive-ui";
import {
  closeKeyboardHelp,
  installKeyboardShortcuts,
  keyboardState,
  toggleKeyboardHelp,
} from "../core/keyboard";

let uninstall: (() => void) | null = null;

onMounted(() => {
  uninstall = installKeyboardShortcuts();
});

onBeforeUnmount(() => {
  uninstall?.();
  uninstall = null;
});
</script>

<style scoped>
.kbd-btn {
  position: relative;
  display: inline-flex; align-items: center; justify-content: center;
  width: 38px; height: 38px; flex: none;
  border: 1px solid var(--c-line); border-radius: 10px;
  background: var(--c-surface); color: var(--c-text-2);
  cursor: pointer;
  transition: background var(--dur-2) var(--ease-out), color var(--dur-2) var(--ease-out), border-color var(--dur-2) var(--ease-out);
}
.kbd-btn:hover, .kbd-btn.open {
  background: var(--c-mint-bg); color: var(--c-primary-strong); border-color: var(--c-line-strong);
}
.kbd-q {
  position: absolute; top: -4px; right: -3px;
  width: 15px; height: 15px; border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--c-primary); color: #fff;
  font-size: 10px; font-weight: 800; line-height: 1;
}

.kbd-card {
  width: min(92vw, 450px); max-height: 84vh; overflow-y: auto;
  padding: 18px 20px 16px;
  background: var(--c-surface); border: 1px solid var(--c-line);
  border-radius: var(--r-card); box-shadow: var(--shadow-3);
}
.k-head { display: flex; align-items: flex-start; gap: 11px; padding-bottom: 13px; border-bottom: 1px solid var(--c-line); }
.k-badge {
  width: 38px; height: 38px; flex: none; border-radius: 12px;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--c-primary-soft); color: var(--c-primary-strong);
}
.k-title { flex: 1; min-width: 0; }
.k-title h2 { margin: 0; font-size: 18px; font-weight: 800; color: var(--c-text); letter-spacing: -0.01em; }
.k-title p { margin: 3px 0 0; color: var(--c-text-3); font-size: 12px; }
.k-close {
  width: 32px; height: 32px; flex: none; border: 0; border-radius: 9px;
  display: inline-flex; align-items: center; justify-content: center;
  background: transparent; color: var(--c-text-3); cursor: pointer;
}
.k-close:hover { background: var(--c-mint-bg); color: var(--c-text); }

.k-groups { padding-top: 4px; }
.k-group { padding: 12px 0 4px; }
.k-group + .k-group { border-top: 1px dashed var(--c-line); }
.k-group h3 {
  margin: 0 0 6px; color: var(--c-text-3);
  font-size: 11.5px; font-weight: 800; letter-spacing: 0.1em;
}
.k-row {
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  min-height: 32px; padding: 4px 0;
  color: var(--c-text-2); font-size: 13.5px;
}
.keys { display: inline-flex; align-items: center; gap: 4px; flex-wrap: wrap; justify-content: flex-end; flex: none; }
.keys em { font-style: normal; color: var(--c-text-3); font-size: 11.5px; }
kbd {
  display: inline-flex; align-items: center; justify-content: center;
  min-width: 24px; min-height: 24px; padding: 1px 7px;
  border: 1px solid var(--c-line-strong); border-bottom-width: 2px;
  border-radius: 6px; background: #fff; color: var(--c-text);
  font-family: var(--font-base); font-size: 11.5px; font-weight: 700; line-height: 1.35;
  box-shadow: 0 1px 0 rgba(16, 40, 28, 0.04);
}
.k-foot {
  margin: 10px 0 0; padding: 9px 11px; border-radius: var(--r-sm);
  background: var(--c-mint-bg); color: var(--c-text-2);
  font-size: 12px; line-height: 1.65;
}
.k-foot kbd { vertical-align: middle; }

@media (max-width: 767px) {
  .kbd-btn { width: 34px; height: 34px; border-radius: 9px; }
  .kbd-card { padding: 15px 15px 13px; }
  .k-row { font-size: 13px; gap: 10px; }
  .k-title h2 { font-size: 17px; }
}
</style>
