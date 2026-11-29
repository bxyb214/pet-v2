<template>
  <article class="q card">
    <div class="q-head">
      <span class="q-no tnum">{{ q.number ?? "·" }}</span>
      <span class="q-meta">{{ section }} · 第 {{ q.number ?? "—" }} 题</span>
      <span v-if="q.stars" class="q-stars" :aria-label="`难度 ${q.stars} 星`">{{ "★".repeat(q.stars) }}</span>
      <button v-if="isAdmin && !submitted" type="button" class="redo" @click="revealed = !revealed">
        {{ revealed ? "收起答案" : "查看答案" }}
      </button>
      <button v-if="submitted" type="button" class="redo" @click="redo">重做</button>
    </div>

    <GaosiStem :q="q" />

    <div v-if="!submitted" class="answer-area">
      <label v-for="(_, fi) in inputs" :key="fi" class="field">
        <span class="flabel">{{ inputs.length > 1 ? `(${fi + 1})` : "你的答案" }}</span>
        <textarea
          v-if="plan.long"
          v-model="inputs[fi]"
          class="ans-input area"
          rows="2"
          placeholder="写下最终结果"
          autocomplete="off"
          spellcheck="false"
        ></textarea>
        <input
          v-else
          v-model="inputs[fi]"
          class="ans-input"
          type="text"
          :placeholder="inputs.length > 1 ? `第 ${fi + 1} 个答案` : '填最终结果'"
          autocomplete="off"
          spellcheck="false"
          @keyup.enter="submit"
        />
      </label>
      <div class="actions">
        <n-button type="primary" :disabled="!canSubmit" @click="submit">提交</n-button>
        <span class="hint">{{ answerHint }}</span>
      </div>
      <div v-if="revealed" class="peek">
        <div class="compare">
          <span>正确答案</span><b>{{ correctText || "见详解" }}</b>
        </div>
        <GaosiSolution :q="q" :show-answer="!correctText" />
      </div>
    </div>

    <div v-else class="result-area">
      <div class="verdict" :class="resultClass">
        <b>{{ verdictTitle }}</b>
        <span>{{ verdictSub }}</span>
      </div>

      <div class="compare">
        <span>你的答案</span><b>{{ userText || "（空）" }}</b>
        <span>正确答案</span><b>{{ correctText || "见详解" }}</b>
      </div>

      <div v-if="result === 'self' && !selfJudged" class="selfjudge">
        <span>对照详解自评：</span>
        <n-button size="small" type="primary" @click="selfJudge(true)">做对了</n-button>
        <n-button size="small" @click="selfJudge(false)">做错了</n-button>
      </div>

      <GaosiSolution :q="q" :show-answer="!correctText" />
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { NButton } from "naive-ui";
import type { GaosiQuestion } from "../core/gaosi";
import type { AttemptStatus, GaosiAttempt } from "../core/gaosiPractice";
import { answerPlan, judgeFields } from "../core/gaosiAnswer";
import { useAuthStore } from "../stores/auth";
import GaosiStem from "./GaosiStem.vue";
import GaosiSolution from "./GaosiSolution.vue";

const props = defineProps<{
  q: GaosiQuestion;
  attempt: GaosiAttempt | null;
  section: string;
}>();

const emit = defineEmits<{
  (e: "answered", p: { status: AttemptStatus; answers: string[] }): void;
}>();

type Result = AttemptStatus | "self" | null;

const plan = computed(() => answerPlan(props.q));
const auth = useAuthStore();
const isAdmin = computed(() => auth.isAdmin);
const inputs = ref<string[]>([]);
const submitted = ref(false);
const revealed = ref(false);
const result = ref<Result>(null);
const selfJudged = ref(false);

const canSubmit = computed(() => inputs.value.length > 0 && inputs.value.every((v) => v.trim()));
const answerHint = computed(() => (plan.value.expected.length > 1
  ? "按小问分别填写最终结果，单位可省略"
  : "填最终结果即可，单位可省略"));
const userText = computed(() => inputs.value.join("；").trim());
const correctText = computed(() => plan.value.canonical.join("；"));
const resultClass = computed(() => result.value ?? "");
const verdictTitle = computed(() => {
  if (result.value === "correct") return "回答正确";
  if (result.value === "wrong") return "回答错误";
  return "请自评";
});
const verdictSub = computed(() => {
  if (result.value === "correct") return "答对了，继续保持";
  if (result.value === "wrong") return "已加入错题本，可稍后重做";
  return "对照下方详解，给每一问判分";
});

function resetFromAttempt(): void {
  revealed.value = false;
  const a = props.attempt;
  if (a) {
    inputs.value = a.answers.length === plan.value.expected.length
      ? [...a.answers]
      : [a.answers.join("；")];
    submitted.value = true;
    result.value = a.status;
    selfJudged.value = true;
  } else {
    inputs.value = Array.from({ length: plan.value.expected.length }, () => "");
    submitted.value = false;
    result.value = null;
    selfJudged.value = false;
  }
}

watch([() => props.q.id, () => props.attempt], resetFromAttempt, { immediate: true });

function submit(): void {
  if (!canSubmit.value) return;
  const ok = judgeFields(inputs.value, plan.value);
  if (ok === null) {
    submitted.value = true;
    result.value = "self";
    selfJudged.value = false;
    return;
  }
  submitted.value = true;
  selfJudged.value = true;
  result.value = ok ? "correct" : "wrong";
  emit("answered", { status: result.value, answers: [...inputs.value] });
}

function selfJudge(ok: boolean): void {
  result.value = ok ? "correct" : "wrong";
  selfJudged.value = true;
  emit("answered", { status: result.value, answers: [...inputs.value] });
}

function redo(): void {
  inputs.value = Array.from({ length: plan.value.expected.length }, () => "");
  submitted.value = false;
  revealed.value = false;
  result.value = null;
  selfJudged.value = false;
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
.field { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.flabel { flex: none; min-width: 44px; color: var(--c-text-2); font-size: 12.5px; font-weight: 700; }
.ans-input {
  flex: 1; min-width: 0; min-height: 44px; padding: 9px 12px;
  border: 1.5px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text); font: inherit; font-size: 15px;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.ans-input.area { resize: vertical; line-height: 1.6; }
.ans-input:focus { outline: none; border-color: var(--c-primary); box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.12); }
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
