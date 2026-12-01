<template>
  <article class="q card">
    <div class="q-head">
      <span class="q-no tnum">{{ q.number ?? "·" }}</span>
      <span class="q-meta">{{ section }} · 第 {{ q.number ?? "—" }} 题</span>
      <span v-if="q.stars" class="q-stars" :aria-label="`难度 ${q.stars} 星`">{{ "★".repeat(q.stars) }}</span>
      <button v-if="isAdmin && !submitted" type="button" class="redo" @click="editShow = true">
        编辑题目
      </button>
      <button v-if="canViewAnswer && !submitted" type="button" class="redo" @click="revealed = !revealed">
        {{ revealed ? "收起答案" : "查看答案" }}
      </button>
      <button v-if="submitted" type="button" class="redo" @click="redo">重做</button>
    </div>

    <GaosiAnswerStem
      ref="stem"
      v-model="inputs"
      :q="q"
      :plan="plan"
      :disabled="submitted"
      :reveal="fullVisible"
      :status="result"
      @submit="submit"
    />

    <div v-if="!submitted" class="answer-area">
      <div v-if="plan.textAnswer" class="self-start">
        <p>这道题的答案是文字说明。先写下你的想法（不必和标准答案一致），再对照答案自评。</p>
        <textarea
          v-model="draft"
          class="self-draft"
          rows="3"
          placeholder="先写下你的思路或结论"
          spellcheck="false"
        ></textarea>
        <div class="actions">
          <n-button type="primary" :disabled="!draft.trim()" @click="startSelf">对照答案自评</n-button>
          <n-button quaternary @click="notSure">不会做</n-button>
        </div>
      </div>
      <div v-else class="actions">
        <n-button type="primary" :disabled="!canSubmit" @click="submit">提交</n-button>
        <n-button quaternary @click="notSure">不会做</n-button>
        <span class="hint">{{ answerHint }}</span>
      </div>
      <div v-if="revealed" class="peek">
        <div class="compare">
          <span>正确答案</span><b>{{ correctText || "见详解" }}</b>
        </div>
        <GaosiSolution :q="q" />
      </div>
    </div>

    <div v-else class="result-area">
      <div class="verdict" :class="resultClass">
        <b>{{ verdictTitle }}</b>
        <span>{{ verdictSub }}</span>
      </div>

      <div class="compare">
        <span>你的答案</span><b>{{ userText || "（空）" }}</b>
        <template v-if="fullVisible">
          <span>正确答案</span><b>{{ correctText || "见详解" }}</b>
        </template>
      </div>

      <div v-if="result === 'self' && !selfJudged" class="selfjudge">
        <span>对照详解自评：</span>
        <n-button size="small" type="primary" @click="selfJudge(true)">做对了</n-button>
        <n-button size="small" @click="selfJudge(false)">做错了</n-button>
      </div>

      <GaosiSolution v-if="hintVisible" :q="q" part="hint" />
      <div v-if="hintVisible && canViewAnswer" class="hint-actions">
        <n-button size="small" secondary @click="revealFull">查看答案与解析</n-button>
      </div>

      <GaosiSolution v-if="fullVisible" :q="q" />
    </div>

    <EditGaosiDialog
      v-if="isAdmin"
      v-model:show="editShow"
      :lecture-no="lectureNo"
      :question="q"
      @saved="onEdited"
      @reset="emit('reset')"
    />
  </article>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { NButton } from "naive-ui";
import type { GaosiQuestion } from "../core/gaosi";
import type { AttemptStatus, GaosiAttempt } from "../core/gaosiPractice";
import { answerPlan, judgeFields, normalizeAnswer } from "../core/gaosiAnswer";
import { registerQuizShortcuts } from "../core/keyboard";
import type { GaosiEditPayload } from "../core/contentEdits";
import { useAuthStore } from "../stores/auth";
import GaosiAnswerStem from "./GaosiAnswerStem.vue";
import GaosiSolution from "./GaosiSolution.vue";

/** 编辑器（TipTap）只给管理员按需加载，不进学生主包。 */
const EditGaosiDialog = defineAsyncComponent(() => import("./EditGaosiDialog.vue"));

const props = defineProps<{
  q: GaosiQuestion;
  attempt: GaosiAttempt | null;
  section: string;
  lectureNo: number;
}>();

const emit = defineEmits<{
  (e: "answered", p: { status: AttemptStatus; answers: string[]; correct: string[] }): void;
  (e: "edited", payload: GaosiEditPayload): void;
  (e: "reset"): void;
}>();

type Result = AttemptStatus | "self" | null;

const plan = computed(() => answerPlan(props.q));
const auth = useAuthStore();
const isAdmin = computed(() => auth.isAdmin);
const stem = ref<InstanceType<typeof GaosiAnswerStem> | null>(null);
const inputs = ref<string[]>([]);
const draft = ref("");
const submitted = ref(false);
const revealed = ref(false);
const revealedFull = ref(false);
const gaveUp = ref(false);
const result = ref<Result>(null);
const selfJudged = ref(false);
const editShow = ref(false);

const canViewAnswer = computed(() => auth.isAdmin || auth.gaosiAnswerEnabled);
const fullVisible = computed(() => result.value === "correct"
  || result.value === "self"
  || revealedFull.value);
const hintVisible = computed(() => result.value === "wrong" && !revealedFull.value);
/** 富文本题干只有一个选择占位时，A–F 快捷键仍然可用。 */
const singleChoice = computed(() => {
  const slots = plan.value.slots;
  return slots?.length === 1 && slots[0].kind === "choice" ? slots[0] : null;
});
const hasBlankSlot = computed(() => {
  if (plan.value.slots?.length) return plan.value.slots.some((slot) => slot.kind === "blank");
  return !plan.value.options?.length && !plan.value.textAnswer;
});
const keyboard = registerQuizShortcuts({
  active: () => !submitted.value,
  kind: () => (plan.value.options?.length || singleChoice.value
    ? "choice"
    : plan.value.textAnswer ? "text" : "blank"),
  choiceCount: () => plan.value.options?.length ?? singleChoice.value?.options.length ?? 0,
  select: (index) => {
    const opt = plan.value.options?.[index] ?? singleChoice.value?.options[index];
    if (opt) inputs.value = [opt.label];
  },
  submit,
  answered: () => submitted.value,
});
onBeforeUnmount(keyboard);

const canSubmit = computed(() => inputs.value.length > 0 && inputs.value.every((v) => v.trim()));
const answerHint = computed(() => {
  if (plan.value.slots?.length) {
    return plan.value.slots.some((slot) => slot.kind === "choice")
      ? "选择题选选项，填空题填写最终结果"
      : "在题目的空里填写最终结果，单位可省略";
  }
  return plan.value.options?.length
    ? "选一个选项后提交"
    : "在题目的空里填写最终结果，单位可省略";
});
const userText = computed(() => {
  if (gaveUp.value) return "不会做";
  const values = inputs.value.map((v) => v.trim());
  if (plan.value.textAnswer) return values.join("；").trim();
  if (plan.value.slots?.length) {
    return values.map((value, i) => {
      const slot = plan.value.slots?.[i];
      if (slot?.kind !== "choice") return value;
      const opt = slot.options.find((o) => o.label === value);
      return opt ? (opt.text ? `${opt.label}. ${opt.text}` : opt.label) : value;
    }).join("；").trim();
  }
  if (plan.value.options?.length) {
    const opt = plan.value.options.find((o) => o.label === values[0]);
    if (opt) return opt.text ? `${opt.label}. ${opt.text}` : opt.label;
  }
  return values.join("；").trim();
});
const correctText = computed(() => plan.value.canonical.join("；"));
const resultClass = computed(() => result.value ?? "");
const verdictTitle = computed(() => {
  if (result.value === "correct") return "回答正确";
  if (result.value === "wrong") return "回答错误";
  return "请自评";
});
const verdictSub = computed(() => {
  if (result.value === "correct") return "答对了，下面是完整解析";
  if (result.value === "wrong") {
    return hintVisible.value
      ? "已加入错题本；先看知识点和思路，点「重做」再试一次"
      : "已加入错题本，可稍后重做";
  }
  return "对照详解，判断是否做对";
});

function inputsFromAttempt(answers: string[]): string[] {
  if (plan.value.slots?.length) {
    return answers.length === plan.value.slots.length ? [...answers] : [answers.join("；")];
  }
  if (plan.value.options?.length) {
    const raw = answers[0] ?? "";
    const key = normalizeAnswer(raw);
    const opt = plan.value.options.find((o) => o.label === raw
      || key.startsWith(normalizeAnswer(o.label))
      || (!!o.text && key.startsWith(normalizeAnswer(o.text))));
    return [opt?.label ?? raw];
  }
  return answers.length === plan.value.expected.length
    ? [...answers]
    : [answers.join("；")];
}

function resetFromAttempt(): void {
  revealed.value = false;
  revealedFull.value = false;
  const a = props.attempt;
  if (a) {
    inputs.value = plan.value.textAnswer ? [...a.answers] : inputsFromAttempt(a.answers);
    draft.value = plan.value.textAnswer ? a.answers.join("；") : "";
    gaveUp.value = a.answers.includes("不会做");
    submitted.value = true;
    result.value = a.status;
    selfJudged.value = true;
  } else {
    inputs.value = plan.value.textAnswer
      ? []
      : Array.from({ length: plan.value.expected.length }, () => "");
    draft.value = "";
    gaveUp.value = false;
    submitted.value = false;
    result.value = null;
    selfJudged.value = false;
  }
}

watch(() => props.q, resetFromAttempt, { immediate: true });

/** 桌面端进入填空/选择题时无需先点输入框，直接可以敲键盘 */
function focusBlank(): void {
  if (submitted.value || plan.value.textAnswer || !hasBlankSlot.value) return;
  if (typeof window.matchMedia !== "function" || !window.matchMedia("(pointer: fine)").matches) return;
  void nextTick(() => stem.value?.focusFirstBlank());
}

onMounted(focusBlank);

function startSelf(): void {
  revealed.value = false;
  revealedFull.value = false;
  gaveUp.value = false;
  inputs.value = draft.value.trim() ? [draft.value.trim()] : [];
  submitted.value = true;
  result.value = "self";
  selfJudged.value = false;
}

function submit(): void {
  if (!canSubmit.value) return;
  const ok = judgeFields(inputs.value, plan.value);
  submitted.value = true;
  revealed.value = false;
  revealedFull.value = false;
  gaveUp.value = false;
  if (ok === null) {
    result.value = "self";
    selfJudged.value = false;
    return;
  }
  selfJudged.value = true;
  result.value = ok ? "correct" : "wrong";
  emit("answered", {
    status: result.value,
    answers: [...inputs.value],
    correct: [...plan.value.canonical],
  });
}

function notSure(): void {
  submitted.value = true;
  revealed.value = false;
  revealedFull.value = false;
  gaveUp.value = true;
  selfJudged.value = true;
  result.value = "wrong";
  emit("answered", {
    status: "wrong",
    answers: ["不会做"],
    correct: [...plan.value.canonical],
  });
}

function selfJudge(ok: boolean): void {
  result.value = ok ? "correct" : "wrong";
  selfJudged.value = true;
  const answers = plan.value.textAnswer
    ? (inputs.value.length ? [...inputs.value] : ["自评"])
    : [...inputs.value];
  emit("answered", {
    status: result.value,
    answers,
    correct: [...plan.value.canonical],
  });
}

function revealFull(): void {
  if (canViewAnswer.value) revealedFull.value = true;
}

function onEdited(payload: GaosiEditPayload): void {
  emit("edited", payload);
  // 题干 / 占位数量可能变化，重置输入，避免沿用旧作答结构
  redo();
}

function redo(): void {
  inputs.value = plan.value.textAnswer
    ? []
    : Array.from({ length: plan.value.expected.length }, () => "");
  draft.value = "";
  submitted.value = false;
  revealed.value = false;
  revealedFull.value = false;
  gaveUp.value = false;
  result.value = null;
  selfJudged.value = false;
  focusBlank();
}
</script>

<style scoped>
.card {
  background: var(--c-surface); border: 1px solid var(--c-line);
  border-radius: var(--r-card); box-shadow: var(--shadow-1);
}
.q { padding: 15px 18px 16px; }
.q-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.q-no {
  width: 28px; height: 28px; border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--c-primary-soft); color: var(--c-primary-strong);
  font-size: 13px; font-weight: 800; flex: none;
}
.q-meta { color: var(--c-text-3); font-size: 12px; font-weight: 600; }
.q-stars { color: var(--c-accent); font-size: 13px; letter-spacing: 1px; }
.redo {
  margin-left: auto; min-height: 34px; padding: 5px 12px; border-radius: var(--r-pill);
  background: var(--c-surface); border: 1px solid var(--c-line-strong);
  color: var(--c-text-2); font: inherit; font-size: 12.5px; font-weight: 700; cursor: pointer;
}
.redo:hover { border-color: var(--c-primary); color: var(--c-primary-strong); }

.answer-area { margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--c-line-strong); }
.self-start { display: flex; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
.self-start p {
  flex: 1 1 260px; margin: 0; color: var(--c-text-2);
  font-size: 13.5px; line-height: 1.7;
}
.self-draft {
  flex: 1 1 100%; width: 100%; min-height: 84px; padding: 9px 12px;
  border: 1.5px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text); font: inherit; font-size: 14.5px;
  line-height: 1.7; resize: vertical;
}
.self-draft:focus { outline: none; border-color: var(--c-primary); box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.12); }
.hint-actions { margin-top: 10px; }
.actions { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-top: 10px; }
.hint { color: var(--c-text-3); font-size: 12px; }

.verdict {
  display: flex; align-items: baseline; gap: 9px; flex-wrap: wrap;
  margin-top: 14px; padding: 10px 13px; border-radius: var(--r-sm);
  font-size: 13px;
}
.verdict b { font-size: 15px; }
.verdict.correct { background: var(--c-primary-soft); border: 1px solid #bbe7c8; color: var(--c-primary-strong); }
.verdict.wrong { background: var(--c-danger-soft); border: 1px solid #fecaca; color: var(--c-danger); }
.verdict.self { background: var(--c-accent-soft); border: 1px solid #f4dfc2; color: var(--c-text); }
.verdict span { color: var(--c-text-2); }

.compare {
  display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap;
  margin-top: 10px; color: var(--c-text-2); font-size: 12.5px;
}
.compare b { color: var(--c-text); font-size: 14px; font-weight: 700; overflow-wrap: anywhere; }
.selfjudge { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 10px; color: var(--c-text-2); font-size: 13px; }
.peek { margin-top: 4px; }

@media (max-width: 767px) {
  .q { padding: 13px 14px 14px; }
  .redo { margin-left: 0; }
}
</style>
