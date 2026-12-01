<template>
  <div v-if="show" class="mask" @click.self="close">
    <section class="dlg" role="dialog" aria-modal="true" aria-label="编辑高思题目">
      <div class="dlg-h">
        <b>编辑题目 · {{ question?.id || "" }}</b>
        <button class="x" aria-label="关闭" @click="close">✕</button>
      </div>

      <p class="tip">
        题干中插入「空位」，每个空位可设为填空（可填多个可接受答案）或选择（选项 + 正确项）；
        选中题干里的「空」按退格可删除。保存后所有学生看到的题干、答案与解析都会替换为修订内容；图片不变。
      </p>

      <div class="field">
        <span class="label">题干（富文本）</span>
        <GaosiStemEditor v-model="form.html" @slot-added="ensureSlot" />
      </div>

      <div class="field">
        <span class="label">答案空位</span>
        <GaosiSlotEditor v-model="form.slots" />
      </div>

      <div v-if="!form.slots.length" class="field">
        <span class="label">参考答案（无空位时展示用）</span>
        <div v-for="(_, i) in form.referenceAnswer" :key="i" class="line">
          <span class="no tnum">{{ i + 1 }}</span>
          <input v-model="form.referenceAnswer[i]" class="input" maxlength="1000" spellcheck="false" />
          <button type="button" class="mini danger" @click="form.referenceAnswer.splice(i, 1)">删除</button>
        </div>
        <button type="button" class="mini" @click="form.referenceAnswer.push('')">+ 添加参考答案</button>
      </div>

      <label class="field">
        <span class="label">知识点</span>
        <textarea v-model="form.knowledge" class="input area" rows="2" maxlength="5000"></textarea>
      </label>

      <label class="field">
        <span class="label">思路</span>
        <textarea v-model="form.analysis" class="input area" rows="3" maxlength="5000"></textarea>
      </label>

      <div class="field">
        <span class="label">解题步骤</span>
        <div v-for="(_, i) in form.steps" :key="i" class="line top">
          <span class="no tnum">{{ i + 1 }}</span>
          <textarea v-model="form.steps[i]" class="input area" rows="2" maxlength="5000"></textarea>
          <button type="button" class="mini danger" @click="form.steps.splice(i, 1)">删除</button>
        </div>
        <button type="button" class="mini" @click="form.steps.push('')">+ 添加步骤</button>
      </div>

      <label class="field">
        <span class="label">验算</span>
        <textarea v-model="form.verification" class="input area" rows="2" maxlength="5000"></textarea>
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
/** 管理员修订高思题目：富文本题干 + 答案占位（填空 / 选择）+ 解析。 */
import { reactive, ref, watch } from "vue";
import { useMessage } from "naive-ui";
import type { GaosiQuestion, GaosiStemSlot } from "../core/gaosi";
import { answerPlan } from "../core/gaosiAnswer";
import {
  legacyStemToRich, richHtmlText, sanitizeRichHtml, slotDisplayAnswer, slotIdsInHtml,
} from "../core/gaosiRich";
import {
  resetGaosiEdit, saveGaosiEdit, type GaosiEditPayload,
} from "../core/contentEdits";
import GaosiStemEditor from "./GaosiStemEditor.vue";
import GaosiSlotEditor from "./GaosiSlotEditor.vue";

const props = defineProps<{
  show: boolean;
  lectureNo: number;
  question: GaosiQuestion | null;
}>();
const emit = defineEmits<{
  "update:show": [value: boolean];
  saved: [payload: GaosiEditPayload];
  reset: [];
}>();
const message = useMessage();

const form = reactive({
  html: "",
  slots: [] as GaosiStemSlot[],
  referenceAnswer: [] as string[],
  knowledge: "",
  analysis: "",
  steps: [] as string[],
  verification: "",
});
const busy = ref(false);
const error = ref("");

function cloneSlot(slot: GaosiStemSlot): GaosiStemSlot {
  return {
    id: slot.id,
    kind: slot.kind === "choice" ? "choice" : "blank",
    answers: [...slot.answers],
    options: [...slot.options],
    correct: Number(slot.correct ?? 0),
  };
}

function blankSlot(id: string): GaosiStemSlot {
  return { id, kind: "blank", answers: [""], options: [], correct: 0 };
}

/** 以题干里实际出现的空位为准：新空位补配置，删掉的空位移除配置。 */
function reconcileSlots(): void {
  const seen = new Set<string>();
  const byId = new Map(form.slots.map((slot) => [slot.id, slot]));
  const next: GaosiStemSlot[] = [];
  for (const id of slotIdsInHtml(form.html)) {
    if (seen.has(id)) continue;
    seen.add(id);
    const slot = byId.get(id);
    if (slot) next.push(slot);
    else next.push(blankSlot(id));
  }
  const same = next.length === form.slots.length
    && next.every((slot, i) => slot === form.slots[i]);
  if (!same) form.slots = next;
}

function ensureSlot(id: string): void {
  if (!form.slots.some((slot) => slot.id === id)) form.slots.push(blankSlot(id));
}

watch(() => form.html, reconcileSlots);

watch(
  () => [props.show, props.question?.id] as const,
  ([show]) => {
    if (!show || !props.question) return;
    const q = props.question;
    const sol = q.solution;
    const stem = q.stem
      ? {
        html: q.stem.html,
        slots: q.stem.slots.map(cloneSlot),
      }
      : legacyStemToRich(q, answerPlan(q));
    form.html = stem.html;
    form.slots = stem.slots.map(cloneSlot);
    form.referenceAnswer = [...(sol?.answer ?? q.reference?.answers ?? [])];
    form.knowledge = sol?.knowledge ?? "";
    form.analysis = sol?.analysis ?? "";
    form.steps = [...(sol?.steps ?? [])];
    form.verification = sol?.verification ?? "";
    busy.value = false;
    error.value = "";
  },
  { immediate: true },
);

function close(): void {
  if (busy.value) return;
  emit("update:show", false);
}

function orderedSlots(): GaosiStemSlot[] | null {
  const ids = slotIdsInHtml(form.html);
  if (new Set(ids).size !== ids.length) {
    error.value = "题干里有重复的空位，请删除重复的空位后重试";
    return null;
  }
  const byId = new Map(form.slots.map((slot) => [slot.id, slot]));
  const slots: GaosiStemSlot[] = [];
  for (const id of ids) {
    const slot = byId.get(id);
    if (!slot) {
      error.value = "空位配置丢失，请关闭后重试";
      return null;
    }
    slots.push({
      id,
      kind: slot.kind,
      answers: slot.answers.map((a) => a.trim()).filter(Boolean),
      options: slot.options.map((o) => o.trim()),
      correct: slot.correct,
    });
  }
  return slots;
}

function validate(slots: GaosiStemSlot[]): boolean {
  for (const [i, slot] of slots.entries()) {
    if (slot.kind !== "choice") continue;
    if (slot.options.length < 2 || slot.options.some((o) => !o)) {
      error.value = `空 ${i + 1} 是选择题，至少需要两个非空选项`;
      return false;
    }
    if (slot.correct < 0 || slot.correct >= slot.options.length) {
      error.value = `空 ${i + 1} 还没有标记正确选项`;
      return false;
    }
  }
  return true;
}

function payload(): GaosiEditPayload | null {
  const html = sanitizeRichHtml(form.html);
  if (!html.trim()) {
    error.value = "题干不能为空";
    return null;
  }
  const slots = orderedSlots();
  if (!slots || !validate(slots)) return null;
  const answer = slots.length
    ? slots.map(slotDisplayAnswer).filter(Boolean)
    : form.referenceAnswer.map((a) => a.trim()).filter(Boolean);
  return {
    text: richHtmlText(html).slice(0, 5000),
    items: [],
    answer,
    solution: {
      knowledge: form.knowledge.trim(),
      analysis: form.analysis.trim(),
      steps: form.steps.map((s) => s.trim()).filter(Boolean),
      verification: form.verification.trim(),
    },
    stem: { html, slots },
  };
}

async function save(): Promise<void> {
  if (busy.value || !props.question) return;
  busy.value = true;
  error.value = "";
  try {
    const body = payload();
    if (!body) return;
    await saveGaosiEdit(props.lectureNo, props.question.id, body);
    emit("saved", body);
    message.success("已保存题目修订");
    emit("update:show", false);
  } catch (e) {
    error.value = e instanceof Error ? e.message : "保存失败，请稍后重试";
  } finally {
    busy.value = false;
  }
}

async function reset(): Promise<void> {
  if (busy.value || !props.question) return;
  busy.value = true;
  error.value = "";
  try {
    await resetGaosiEdit(props.lectureNo, props.question.id);
    emit("reset");
    message.success("已恢复默认题目");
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
  width: min(780px, 100%); max-height: min(92vh, 900px); overflow: auto;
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
  padding: 8px 11px; line-height: 1.6; resize: vertical;
}
.area { padding: 9px 12px; }
.line { display: flex; align-items: flex-start; gap: 8px; }
.line.top { margin-bottom: 2px; }
.no {
  width: 24px; flex: none; padding-top: 9px;
  color: var(--c-text-3); font-size: 12px; text-align: right;
}
.mini {
  flex: none; min-height: 38px; padding: 0 10px; margin-top: 2px;
  border: 1px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text-2); font: inherit; font-size: 12.5px;
  font-weight: 700; cursor: pointer; align-self: flex-start;
}
.mini.danger { color: var(--c-danger); border-color: #f3c9c9; }
.field > .mini { align-self: flex-start; margin-top: 2px; }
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
