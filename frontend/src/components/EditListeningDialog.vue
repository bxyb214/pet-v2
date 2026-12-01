<template>
  <div v-if="show" class="mask" @click.self="close">
    <section class="dlg" role="dialog" aria-modal="true" aria-label="编辑听力原文">
      <div class="dlg-h">
        <b>编辑听力原文 · Test {{ testNo }} · Part {{ part }}</b>
        <button class="x" aria-label="关闭" @click="close">✕</button>
      </div>

      <p class="tip">保存后所有学生看到的原文 / 字幕都会替换为修订内容；音频与时间轴不变。</p>

      <label v-if="sentences.length" class="field">
        <span class="label">字幕（逐句，时间轴保持原样）</span>
        <div class="sent-list">
          <div v-for="(s, i) in sentences" :key="i" class="sent-row">
            <span class="sent-no tnum">{{ i + 1 }}</span>
            <textarea
              v-model="form.sentences[i]"
              class="input area"
              rows="1"
              maxlength="2000"
              spellcheck="false"
            ></textarea>
          </div>
        </div>
      </label>

      <label class="field">
        <span class="label">原文{{ sentences.length ? "（无时间轴片段，可留空）" : "" }}</span>
        <textarea
          v-model="form.transcript"
          class="input area transcript"
          rows="8"
          maxlength="100000"
          placeholder="听力原文"
          spellcheck="false"
        ></textarea>
      </label>

      <p v-if="error" class="err">{{ error }}</p>

      <div class="acts">
        <button class="btn danger" :disabled="busy" @click="reset">恢复默认</button>
        <span class="spacer"></span>
        <button class="btn" :disabled="busy" @click="close">取消</button>
        <button class="btn primary" :disabled="busy" @click="save">{{ busy ? "保存中…" : "保存" }}</button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
/** 管理员修订听力原文 / 字幕文本；逐句对齐原时间轴，不改音频。 */
import { reactive, ref, watch } from "vue";
import { useMessage } from "naive-ui";
import { resetListeningEdit, saveListeningEdit, type ListeningEditPayload } from "../core/contentEdits";
import type { LSentence } from "../core/listening";

const props = defineProps<{
  show: boolean;
  exam: string;
  testNo: number;
  part: number;
  transcript: string;
  sentences: LSentence[];
}>();
const emit = defineEmits<{
  "update:show": [value: boolean];
  saved: [payload: ListeningEditPayload];
  reset: [];
}>();
const message = useMessage();

const form = reactive({ transcript: "", sentences: [] as string[] });
const busy = ref(false);
const error = ref("");

watch(
  () => [props.show, props.testNo, props.part] as const,
  ([show]) => {
    if (!show) return;
    form.transcript = props.transcript ?? "";
    form.sentences = props.sentences.map((s) => s.text);
    busy.value = false;
    error.value = "";
  },
  { immediate: true },
);

function close(): void {
  if (busy.value) return;
  emit("update:show", false);
}

async function save(): Promise<void> {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  const payload: ListeningEditPayload = {
    transcript: form.transcript,
    sentences: form.sentences.map((text, i) => ({ i, text })),
  };
  try {
    await saveListeningEdit(props.exam, props.testNo, props.part, payload);
    emit("saved", payload);
    message.success("已保存听力原文");
    emit("update:show", false);
  } catch (e) {
    error.value = e instanceof Error ? e.message : "保存失败，请稍后重试";
  } finally {
    busy.value = false;
  }
}

async function reset(): Promise<void> {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    await resetListeningEdit(props.exam, props.testNo, props.part);
    emit("reset");
    message.success("已恢复默认原文");
    emit("update:show", false);
  } catch (e) {
    error.value = e instanceof Error ? e.message : "恢复失败，请稍后重试";
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.mask {
  position: fixed; inset: 0; z-index: 60;
  display: flex; align-items: center; justify-content: center;
  padding: 16px;
  background: rgba(16, 32, 24, 0.32);
}
.dlg {
  width: min(680px, 100%); max-height: min(90vh, 760px); overflow: auto;
  background: #fff; border-radius: var(--r-card);
  box-shadow: 0 18px 50px rgba(16, 40, 28, 0.24);
  padding: 18px 18px 16px;
}
.dlg-h { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.dlg-h b { font-size: var(--fs-title); color: var(--c-text); }
.x {
  width: 32px; height: 32px; border: 0; border-radius: 50%;
  background: var(--c-mint-bg, #f2faf5); color: var(--c-text-2);
  font-size: 14px; cursor: pointer;
}
.tip { margin: 0 0 12px; color: var(--c-text-2); font-size: 12.5px; line-height: 1.7; }
.field { display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px; }
.label { font-size: 12px; font-weight: 700; color: var(--c-text-2); }
.input {
  width: 100%; box-sizing: border-box;
  border: 1px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text);
  font-size: 14px; font-family: inherit;
  padding: 9px 12px; line-height: 1.6; resize: vertical;
}
.sent-list { display: flex; flex-direction: column; gap: 6px; }
.sent-row { display: flex; align-items: flex-start; gap: 8px; }
.sent-no { width: 24px; flex: none; padding-top: 10px; color: var(--c-text-3); font-size: 12px; text-align: right; }
.transcript { font-family: var(--font-en, inherit); }
.err { color: var(--c-danger); font-size: 13px; margin: 4px 0 8px; }
.acts { display: flex; align-items: center; gap: 8px; margin-top: 6px; }
.spacer { flex: 1; }
.btn {
  min-height: 40px; padding: 0 18px; border-radius: var(--r-btn);
  border: 1px solid var(--c-line-strong); background: #fff;
  color: var(--c-text); font: inherit; font-weight: 700; cursor: pointer;
}
.btn.primary { background: var(--c-primary-strong); border-color: var(--c-primary-strong); color: #fff; }
.btn.danger { color: var(--c-danger); border-color: #f3c9c9; }
.btn:disabled { opacity: 0.6; cursor: default; }
</style>
