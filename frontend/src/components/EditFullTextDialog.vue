<template>
  <div v-if="show" class="mask" @click.self="close">
    <section class="dlg" role="dialog" aria-modal="true" aria-label="编辑全文">
      <div class="dlg-h">
        <b>编辑全文 · Part {{ part }}<span v-if="kind" class="kind">{{ kind }}</span></b>
        <button class="x" aria-label="关闭" @click="close">✕</button>
      </div>

      <p class="tip">保存后所有学生看到的这一 Part 正文都会替换为编辑后的内容；可用工具栏调整段落与强调。</p>

      <RichTextEditor v-model="html" />

      <p v-if="error" class="err">{{ error }}</p>

      <div class="acts">
        <button v-if="hasOverride" class="btn danger" :disabled="busy" @click="reset">恢复默认</button>
        <span class="spacer"></span>
        <button class="btn" :disabled="busy" @click="close">取消</button>
        <button class="btn primary" :disabled="busy" @click="save">
          {{ busy ? "保存中…" : "保存" }}
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
/** 管理员编辑某个 Part 的全文（富文本），保存到服务端覆盖默认正文。 */
import { computed, ref, watch } from "vue";
import { useMessage } from "naive-ui";
import RichTextEditor from "./RichTextEditor.vue";
import { resetFullEdit, saveFullEdit } from "../core/readingFull";

const props = defineProps<{
  show: boolean;
  exam: string;
  testNo: number;
  part: number;
  kind?: string;
  /** 当前已保存的管理员版本（空 = 未编辑过） */
  initialHtml: string;
  /** 离线生成的默认正文 HTML（未编辑过时作为初稿） */
  defaultHtml: string;
}>();
const emit = defineEmits<{
  "update:show": [value: boolean];
  saved: [part: number, html: string];
  reset: [part: number];
}>();
const message = useMessage();

const html = ref("");
const busy = ref(false);
const error = ref("");
const hasOverride = computed(() => !!props.initialHtml);

watch(
  () => [props.show, props.part] as const,
  ([show]) => {
    if (!show) return;
    html.value = props.initialHtml || props.defaultHtml;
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
  try {
    const saved = await saveFullEdit(props.exam, props.testNo, props.part, html.value);
    emit("saved", props.part, saved);
    message.success(saved ? "已保存全文" : "内容为空，已恢复默认");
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
    await resetFullEdit(props.exam, props.testNo, props.part);
    emit("reset", props.part);
    message.success("已恢复默认正文");
    emit("update:show", false);
  } catch (e) {
    error.value = e instanceof Error ? e.message : "操作失败，请稍后重试";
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
  width: min(920px, 100%); max-height: 92vh; overflow: auto;
  background: #fff; border-radius: var(--r-card);
  box-shadow: 0 20px 60px rgba(16, 40, 28, 0.26);
  padding: 18px;
}
.dlg-h { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.dlg-h b { font-size: var(--fs-title); color: var(--c-text); }
.kind { margin-left: 8px; font-size: 12px; font-weight: 400; color: var(--c-text-2); }
.x {
  width: 32px; height: 32px; border: 0; border-radius: 50%;
  background: var(--c-mint-bg, #f2faf5); color: var(--c-text-2);
  font-size: 14px; cursor: pointer;
}
.x:hover { color: var(--c-primary-strong); }
.tip { margin: 0 0 12px; color: var(--c-text-2); font-size: 12.5px; line-height: 1.7; }
.err { margin: 10px 0 0; color: #b42318; font-size: 13px; }
.acts { display: flex; align-items: center; gap: 8px; margin-top: 14px; }
.spacer { flex: 1; }
.btn {
  min-height: 42px; padding: 0 18px;
  border: 1px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text);
  font-size: 14px; font-weight: 700; font-family: inherit; cursor: pointer;
}
.btn:hover:not(:disabled) { border-color: #a9dcc0; background: #f7fdf9; }
.btn.primary { border: 0; background: var(--c-primary-strong); color: #fff; }
.btn.primary:hover:not(:disabled) { background: #166534; }
.btn.danger { color: #b42318; border-color: #f0c2bd; background: #fff7f6; }
.btn.danger:hover:not(:disabled) { background: #fdeceb; }
.btn:disabled { opacity: 0.55; cursor: not-allowed; }
@media (max-width: 767px) {
  .mask { padding: 0; align-items: stretch; }
  .dlg { width: 100%; max-height: 100vh; border-radius: 0; }
}
</style>
