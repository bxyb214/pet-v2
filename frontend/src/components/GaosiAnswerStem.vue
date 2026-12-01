<template>
  <div class="stem">
    <GaosiRichStem
      v-if="rich"
      ref="richStem"
      v-model="model"
      :html="richHtml"
      :slots="richSlots"
      :disabled="disabled"
      :reveal="reveal"
      :status="status"
      @submit="$emit('submit')"
    />

    <div v-else-if="plan.options?.length" class="qtext choice-stem">
      <span>{{ plan.stemText ?? q.text }}</span>
      <div class="choices" role="radiogroup" aria-label="选项">
        <label
          v-for="opt in plan.options"
          :key="opt.label"
          class="choice"
          :class="choiceClass(opt)"
        >
          <input
            class="choice-input"
            type="radio"
            :name="`gaosi-${q.id}`"
            :value="opt.label"
            :checked="model[0] === opt.label"
            :disabled="disabled"
            @change="choose(opt.label)"
          />
          <span class="choice-key">{{ opt.label }}</span>
          <span v-if="opt.text" class="choice-text">{{ opt.text }}</span>
        </label>
      </div>
    </div>

    <div v-else class="qtext">
      <template v-for="(part, pi) in parts" :key="pi">
        <br v-if="part.kind === 'break'" />
        <span v-else-if="part.kind === 'text'">{{ part.text }}</span>
        <template v-else>
          <sup v-if="part.label" class="blank-no">{{ part.label }}</sup>
          <input
            class="blank"
            :class="blankClass"
            :style="{ width: blankWidth(part.index) }"
            :value="model[part.index] ?? ''"
            :disabled="disabled"
            :aria-label="`第 ${part.index + 1} 空`"
            :ref="(el) => setBlankRef(part.index, el)"
            placeholder="填空"
            autocomplete="off"
            spellcheck="false"
            @input="onInput(part.index, $event)"
            @keyup.enter="$emit('submit')"
          />
        </template>
      </template>
    </div>

    <figure v-for="img in q.images" :key="img.src">
      <img :src="img.src" :alt="img.caption || '题目插图'" loading="lazy" />
      <figcaption v-if="img.caption">{{ img.caption }}</figcaption>
    </figure>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import type { AnswerPlan } from "../core/gaosiAnswer";
import type { GaosiQuestion } from "../core/gaosi";
import { stemParts } from "../core/gaosiStem";
import GaosiRichStem from "./GaosiRichStem.vue";

const props = defineProps<{
  q: GaosiQuestion;
  plan: AnswerPlan;
  disabled?: boolean;
  /** 是否已到可以揭示正确答案的阶段（做错后先走引导） */
  reveal?: boolean;
  status?: "correct" | "wrong" | "self" | null;
}>();
defineEmits<{ (e: "submit"): void }>();

const model = defineModel<string[]>({ required: true });
const parts = computed(() => stemParts(props.q, props.plan));
const rich = computed(() => !!props.q.stem && Array.isArray(props.plan.slots));
const richHtml = computed(() => props.q.stem?.html ?? "");
const richSlots = computed(() => props.plan.slots ?? []);
const richStem = ref<InstanceType<typeof GaosiRichStem> | null>(null);
const blankEls: HTMLInputElement[] = [];

function setBlankRef(index: number, el: unknown): void {
  if (el instanceof HTMLInputElement) blankEls[index] = el;
}

/** 桌面端键盘作答：进入题目时把光标放进第一个空 */
function focusFirstBlank(): void {
  if (rich.value) {
    richStem.value?.focusFirstBlank();
    return;
  }
  const el = blankEls.find((item) => item && !item.disabled);
  el?.focus();
  el?.select();
}

defineExpose({ focusFirstBlank });

function onInput(index: number, event: Event): void {
  const next = [...model.value];
  next[index] = (event.target as HTMLInputElement).value;
  model.value = next;
}

function choose(label: string): void {
  const next = [...model.value];
  next[0] = label;
  model.value = next;
}

function blankWidth(index: number): string {
  const len = (model.value[index] ?? "").length;
  return `${Math.min(Math.max(len + 2, 5), 24)}ch`;
}

const blankClass = computed(() => props.status ?? "");

function choiceClass(opt: { label: string; text: string }): Record<string, boolean> {
  const selected = model.value[0] === opt.label;
  const done = !!props.disabled;
  return {
    selected,
    correct: done && !!props.reveal && (props.plan.choiceLabel === opt.label
      || (!props.plan.choiceLabel && selected && props.status === "correct")),
    wrong: done && selected && (
      (!!props.plan.choiceLabel && props.plan.choiceLabel !== opt.label)
      || (!props.plan.choiceLabel && props.status === "wrong")
    ),
  };
}
</script>

<style scoped>
.stem { margin-top: 12px; }
.qtext {
  margin: 0; color: var(--c-text); font-size: 17px; line-height: 1.95;
  letter-spacing: 0.01em;
  white-space: pre-wrap; overflow-wrap: anywhere;
}
.choice-stem { white-space: pre-wrap; }

.blank {
  display: inline-block; vertical-align: baseline;
  min-width: 4.5em; max-width: 100%; margin: 0 0.15em;
  padding: 0.08em 0.5em 0.05em;
  border: 0; border-bottom: 1.5px solid var(--c-primary);
  border-radius: 4px 4px 0 0;
  background: var(--c-primary-soft);
  color: var(--c-text); font: inherit; font-size: 16px; line-height: 1.55;
  text-align: center;
  transition: border-color 0.15s, background 0.15s;
}
.blank::placeholder { color: var(--c-text-3); font-size: 13px; font-weight: 500; }
.blank:focus {
  outline: none; border-bottom-color: var(--c-primary-strong);
  box-shadow: 0 2px 0 rgba(22, 163, 74, 0.18);
}
.blank:disabled { opacity: 1; color: var(--c-text); background: var(--c-bg); }
.blank.correct { border-bottom-color: var(--c-primary); background: var(--c-primary-soft); }
.blank.wrong { border-bottom-color: var(--c-danger); background: var(--c-danger-soft); }
.blank.self { border-bottom-color: var(--c-accent); background: var(--c-accent-soft); }
.blank-no {
  color: var(--c-text-3); font-size: 11px; font-weight: 700;
  margin: 0 2px 0 6px;
}

.choices { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; white-space: normal; }
.choice {
  display: flex; align-items: center; gap: 10px;
  padding: 10px 13px; border-radius: var(--r-btn);
  border: 1.5px solid var(--c-line-strong); background: var(--c-surface);
  color: var(--c-text); cursor: pointer;
  transition: border-color 0.15s, background 0.15s, box-shadow 0.15s;
}
.choice:hover { border-color: var(--c-primary); }
.choice-input { position: absolute; opacity: 0; pointer-events: none; }
.choice-key {
  width: 28px; height: 28px; border-radius: 50%; flex: none;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--c-bg); border: 1px solid var(--c-line-strong);
  color: var(--c-text-2); font-size: 13px; font-weight: 800;
}
.choice-text { font-size: 15.5px; line-height: 1.6; }
.choice.selected { border-color: var(--c-primary); background: var(--c-primary-soft); }
.choice.selected .choice-key { background: var(--c-primary); border-color: var(--c-primary); color: #fff; }
.choice.correct { border-color: var(--c-primary); background: var(--c-primary-soft); }
.choice.correct .choice-key { background: var(--c-primary); border-color: var(--c-primary); color: #fff; }
.choice.wrong { border-color: var(--c-danger); background: var(--c-danger-soft); }
.choice.wrong .choice-key { background: var(--c-danger); border-color: var(--c-danger); color: #fff; }
.choice:has(.choice-input:disabled) { cursor: default; }
.choice:has(.choice-input:focus-visible) { box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.16); }

figure { margin: 16px 0 0; text-align: center; }
img {
  display: block; max-width: 100%; max-height: 320px; width: auto; height: auto;
  margin: 0 auto; border: 1px solid var(--c-line); border-radius: var(--r-sm);
  background: #fff; object-fit: contain;
}
figcaption { color: var(--c-text-3); font-size: 12px; margin-top: 7px; }

@media (max-width: 767px) {
  .qtext { font-size: 16.5px; line-height: 1.9; }
  .choice { padding: 9px 11px; }
  .choice-text { font-size: 15px; }
  img { max-height: 260px; }
}
</style>
