<template>
  <div v-if="show" class="mask" @click.self="close">
    <section class="dlg" role="dialog" aria-modal="true" aria-label="加入生词本">
      <div class="dlg-h">
        <b>加入生词本</b>
        <button class="x" aria-label="关闭" @click="close">✕</button>
      </div>

      <label class="field">
        <span class="label">单词 / 短语</span>
        <input v-model="form.word" class="input" maxlength="64" placeholder="例如 make sure" />
      </label>

      <div class="row">
        <label class="field grow">
          <span class="label">词性（选填）</span>
          <select v-model="form.pos" class="input select">
            <option v-for="o in POS_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
          </select>
        </label>
        <label class="field grow">
          <span class="label">释义（必填）</span>
          <input v-model="form.definition" class="input" maxlength="256" placeholder="如 确保" />
        </label>
      </div>

      <label class="field">
        <span class="label">英文例句（选填）</span>
        <input v-model="form.exampleEn" class="input" maxlength="512" placeholder="原文或自编例句" />
      </label>

      <label class="field">
        <span class="label">中文翻译（选填）</span>
        <input v-model="form.exampleCn" class="input" maxlength="512" placeholder="例句的中文" />
      </label>

      <p v-if="error" class="err">{{ error }}</p>

      <div class="acts">
        <button class="btn" @click="close">取消</button>
        <button class="btn primary" :disabled="busy" @click="save">
          {{ busy ? "保存中…" : "保存到我的生词" }}
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
/** 全文选词后手动填写词义，保存到「我的生词」（复用现有 /words/custom，不走 AI）。 */
import { reactive, ref, watch } from "vue";
import { useMessage } from "naive-ui";
import { addCustomWord, buildCustomWordPayload } from "../core/customWords";
import { POS_OPTIONS } from "../core/posOptions";

const props = defineProps<{ show: boolean; word: string }>();
const emit = defineEmits<{ "update:show": [value: boolean] }>();
const message = useMessage();

const form = reactive({ word: "", pos: "", definition: "", exampleEn: "", exampleCn: "" });
const busy = ref(false);
const error = ref("");

function reset(word: string): void {
  form.word = word;
  form.pos = "";
  form.definition = "";
  form.exampleEn = "";
  form.exampleCn = "";
  busy.value = false;
  error.value = "";
}

watch(
  () => [props.show, props.word] as const,
  ([show, word]) => {
    if (show) reset(word);
  },
  { immediate: true },
);

function close(): void {
  if (busy.value) return;
  emit("update:show", false);
}

async function save(): Promise<void> {
  if (busy.value) return;
  const word = form.word.trim();
  const definition = form.definition.trim();
  if (!word) {
    error.value = "请填写单词或短语";
    return;
  }
  if (!definition) {
    error.value = "请填写释义（否则会触发服务端 AI 生成）";
    return;
  }
  busy.value = true;
  error.value = "";
  try {
    await addCustomWord(buildCustomWordPayload({ ...form, word, definition }));
    message.success("已加入我的生词");
    emit("update:show", false);
  } catch (e) {
    error.value = e instanceof Error ? e.message : "保存失败，请稍后重试";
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
  width: min(520px, 100%); max-height: min(86vh, 640px); overflow: auto;
  background: #fff; border-radius: var(--r-card);
  box-shadow: 0 18px 50px rgba(16, 40, 28, 0.24);
  padding: 18px 18px 16px;
}
.dlg-h { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.dlg-h b { font-size: var(--fs-title); color: var(--c-text); }
.x {
  width: 32px; height: 32px; border: 0; border-radius: 50%;
  background: var(--c-mint-bg, #f2faf5); color: var(--c-text-2);
  font-size: 14px; cursor: pointer;
}
.x:hover { color: var(--c-primary-strong); }
.field { display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; }
.grow { flex: 1; min-width: 0; }
.row { display: flex; gap: 10px; }
.label { font-size: 12px; font-weight: 700; color: var(--c-text-2); }
.input {
  width: 100%; box-sizing: border-box; min-height: 42px; padding: 0 12px;
  border: 1px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text);
  font-size: 14px; font-family: inherit;
}
.select { cursor: pointer; }
.input:focus { outline: none; border-color: var(--c-primary); box-shadow: 0 0 0 3px var(--c-primary-soft); }
.err { margin: 2px 0 8px; color: #b42318; font-size: 13px; }
.acts { display: flex; justify-content: flex-end; gap: 8px; margin-top: 6px; }
.btn {
  min-height: 42px; padding: 0 18px;
  border: 1px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text);
  font-size: 14px; font-weight: 700; font-family: inherit; cursor: pointer;
}
.btn:hover:not(:disabled) { border-color: #a9dcc0; background: #f7fdf9; }
.btn.primary { border: 0; background: var(--c-primary-strong); color: #fff; }
.btn.primary:hover:not(:disabled) { background: #166534; }
.btn:disabled { opacity: 0.55; cursor: not-allowed; }
@media (max-width: 520px) {
  .row { flex-direction: column; gap: 0; }
  .dlg { max-height: 92vh; }
}
</style>
