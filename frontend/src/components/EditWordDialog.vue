<template>
  <div v-if="show" class="mask" @click.self="close">
    <section class="dlg" role="dialog" aria-modal="true" aria-label="编辑词条">
      <div class="dlg-h">
        <b>编辑词条 · {{ word?.en || "" }}</b>
        <button class="x" aria-label="关闭" @click="close">✕</button>
      </div>

      <p class="tip">保存后所有学生看到的这个词条都会替换为修订内容；单词本身不可改。</p>

      <div class="row">
        <label class="field grow">
          <span class="label">词性</span>
          <select v-model="form.pos" class="input select">
            <option v-for="o in posList" :key="o.value" :value="o.value">{{ o.label }}</option>
          </select>
        </label>
        <label class="field grow">
          <span class="label">音标</span>
          <input v-model="form.phonetic" class="input" maxlength="128" placeholder="/əˈkɒmədeɪʃn/" />
        </label>
      </div>

      <label class="field">
        <span class="label">释义</span>
        <input v-model="form.cn" class="input" maxlength="512" placeholder="中文释义" />
      </label>

      <label class="field">
        <span class="label">英文例句</span>
        <textarea v-model="form.example" class="input area" rows="2" maxlength="1024" placeholder="英文例句"></textarea>
      </label>

      <label class="field">
        <span class="label">例句中文翻译</span>
        <input v-model="form.example_cn" class="input" maxlength="2048" placeholder="例句的中文" />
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
/** 管理员修订词库词条：词性 / 释义 / 音标 / 例句；保存到服务端覆盖构建产物。 */
import { computed, reactive, ref, watch } from "vue";
import { useMessage } from "naive-ui";
import type { PlanWord } from "../core/plan";
import { posOptionsWith } from "../core/posOptions";
import { resetWordEdit, saveWordEdit, type WordEditPayload } from "../core/contentEdits";

const props = defineProps<{
  show: boolean;
  bank: string;
  word: PlanWord | null;
}>();
const emit = defineEmits<{
  "update:show": [value: boolean];
  saved: [payload: WordEditPayload];
  reset: [];
}>();
const message = useMessage();

const form = reactive<WordEditPayload>({
  pos: "", cn: "", phonetic: "", example: "", example_cn: "",
});
const busy = ref(false);
const error = ref("");
const posList = computed(() => posOptionsWith(form.pos));

watch(
  () => [props.show, props.word] as const,
  ([show]) => {
    if (!show || !props.word) return;
    const w = props.word;
    form.pos = String(w.pos ?? "");
    form.cn = String(w.cn ?? "");
    form.phonetic = String(w.phonetic ?? "");
    form.example = String(w.example ?? "");
    form.example_cn = String(w.example_cn ?? "");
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
  if (busy.value || !props.word) return;
  busy.value = true;
  error.value = "";
  const payload: WordEditPayload = {
    pos: form.pos.trim(),
    cn: form.cn.trim(),
    phonetic: form.phonetic.trim(),
    example: form.example.trim(),
    example_cn: form.example_cn.trim(),
  };
  try {
    await saveWordEdit(props.bank, props.word.id, payload);
    emit("saved", payload);
    message.success("已保存词条修订");
    emit("update:show", false);
  } catch (e) {
    error.value = e instanceof Error ? e.message : "保存失败，请稍后重试";
  } finally {
    busy.value = false;
  }
}

async function reset(): Promise<void> {
  if (busy.value || !props.word) return;
  busy.value = true;
  error.value = "";
  try {
    await resetWordEdit(props.bank, props.word.id);
    emit("reset");
    message.success("已恢复默认内容");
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
  width: min(560px, 100%); max-height: min(88vh, 720px); overflow: auto;
  background: #fff; border-radius: var(--r-card);
  box-shadow: 0 18px 50px rgba(16, 40, 28, 0.24);
  padding: 18px 18px 16px;
}
.dlg-h { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.dlg-h b { font-size: var(--fs-title); color: var(--c-text); overflow-wrap: anywhere; }
.x {
  width: 32px; height: 32px; border: 0; border-radius: 50%;
  background: var(--c-mint-bg, #f2faf5); color: var(--c-text-2);
  font-size: 14px; cursor: pointer;
}
.tip { margin: 0 0 12px; color: var(--c-text-2); font-size: 12.5px; line-height: 1.7; }
.field { display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; }
.grow { flex: 1; min-width: 0; }
.row { display: flex; gap: 10px; flex-wrap: wrap; }
.label { font-size: 12px; font-weight: 700; color: var(--c-text-2); }
.input {
  width: 100%; box-sizing: border-box; min-height: 42px; padding: 0 12px;
  border: 1px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text);
  font-size: 14px; font-family: inherit;
}
.select { cursor: pointer; }
.area { padding: 9px 12px; line-height: 1.6; resize: vertical; }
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
