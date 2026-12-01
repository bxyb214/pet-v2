<template>
  <div class="rich-stem">
    <p v-for="(block, bi) in blocks" :key="bi" class="line">
      <template v-for="(part, pi) in block.parts" :key="pi">
        <span v-if="part.kind === 'html'" v-html="part.html"></span>
        <template v-else>
          <span v-if="readonly" class="slot-ro">（　）</span>
          <select
            v-else-if="isChoice(part.id)"
            class="slot-choice"
            :class="choiceClass(slotFor(part.id), indexOf(part.id))"
            :value="model[indexOf(part.id)] ?? ''"
            :disabled="disabled"
            :aria-label="`第 ${indexOf(part.id) + 1} 空（选择）`"
            @change="choose(indexOf(part.id), $event)"
            @keyup.enter="$emit('submit')"
          >
            <option value="" disabled>选择</option>
            <option v-for="opt in optionsFor(part.id)" :key="opt.label" :value="opt.label">
              {{ opt.label }}. {{ opt.text }}
            </option>
          </select>
          <input
            v-else
            class="blank"
            :class="blankClass"
            :style="{ width: blankWidth(indexOf(part.id)) }"
            :value="model[indexOf(part.id)] ?? ''"
            :disabled="disabled"
            :aria-label="`第 ${indexOf(part.id) + 1} 空`"
            :ref="(el) => setBlankRef(indexOf(part.id), el)"
            :placeholder="hasAnswers(part.id) ? '填空' : '自评'"
            autocomplete="off"
            spellcheck="false"
            @input="onInput(indexOf(part.id), $event)"
            @keyup.enter="$emit('submit')"
          />
        </template>
      </template>
    </p>
  </div>
</template>

<script setup lang="ts">
/** 富文本题干渲染：白名单 HTML + 原位渲染填空 / 选择占位；只读模式显示空括号。 */
import { computed } from "vue";
import type { GaosiSlotPlan } from "../core/gaosiAnswer";
import { richStemBlocks } from "../core/gaosiRich";

const props = defineProps<{
  html: string;
  slots: GaosiSlotPlan[];
  disabled?: boolean;
  reveal?: boolean;
  status?: "correct" | "wrong" | "self" | null;
  readonly?: boolean;
}>();
defineEmits<{ (e: "submit"): void }>();

const model = defineModel<string[]>({ default: () => [] });
const blocks = computed(() => richStemBlocks(props.html));

const ids = computed(() =>
  blocks.value.flatMap((block) =>
    block.parts.filter((part) => part.kind === "slot").map((part) => part.id),
  ),
);
const indexById = computed(() => new Map(ids.value.map((id, i) => [id, i])));
const planById = computed(() => new Map(props.slots.map((slot) => [slot.id, slot])));

function indexOf(id: string): number {
  return indexById.value.get(id) ?? 0;
}

function slotFor(id: string): GaosiSlotPlan {
  return planById.value.get(id) ?? { id, kind: "blank", expected: [] };
}

function isChoice(id: string): boolean {
  return slotFor(id).kind === "choice";
}

function optionsFor(id: string): { label: string; text: string }[] {
  const slot = slotFor(id);
  return slot.kind === "choice" ? slot.options : [];
}

function hasAnswers(id: string): boolean {
  return slotFor(id).expected.length > 0;
}

const blankEls: HTMLInputElement[] = [];

function setBlankRef(index: number, el: unknown): void {
  if (el instanceof HTMLInputElement) blankEls[index] = el;
}

function focusFirstBlank(): void {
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

function choose(index: number, event: Event): void {
  const next = [...model.value];
  next[index] = (event.target as HTMLSelectElement).value;
  model.value = next;
}

function blankWidth(index: number): string {
  const len = (model.value[index] ?? "").length;
  return `${Math.min(Math.max(len + 2, 5), 24)}ch`;
}

const blankClass = computed(() => props.status ?? "");

function choiceClass(slot: GaosiSlotPlan, index: number): Record<string, boolean> {
  if (!props.disabled) return {};
  const value = model.value[index] ?? "";
  const expected = slot.expected[0] ?? "";
  return {
    correct: !!props.reveal && !!expected && value === expected,
    wrong: !!props.reveal && (!value || value !== expected),
  };
}
</script>

<style scoped>
.rich-stem { margin: 0; }
.line {
  margin: 0 0 0.6em; color: var(--c-text); font-size: 17px; line-height: 1.95;
  letter-spacing: 0.01em; white-space: pre-wrap; overflow-wrap: anywhere;
}
.line:last-child { margin-bottom: 0; }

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

.slot-choice {
  display: inline-block; vertical-align: baseline; max-width: 100%;
  margin: 0 0.15em; padding: 0.1em 1.8em 0.1em 0.6em;
  border: 1px solid var(--c-line-strong); border-bottom: 1.5px solid var(--c-primary);
  border-radius: 6px 6px 0 0;
  background: var(--c-primary-soft); color: var(--c-text);
  font: inherit; font-size: 15.5px; line-height: 1.5;
}
.slot-choice:focus { outline: none; border-color: var(--c-primary); }
.slot-choice:disabled { opacity: 1; }
.slot-choice.correct { border-color: var(--c-primary); background: var(--c-primary-soft); }
.slot-choice.wrong { border-color: var(--c-danger); background: var(--c-danger-soft); }

.slot-ro {
  display: inline-block; min-width: 4.5em; margin: 0 0.15em;
  border-bottom: 1.5px solid var(--c-line-strong); text-align: center;
  color: var(--c-text-2);
}

@media (max-width: 767px) {
  .line { font-size: 16.5px; line-height: 1.9; }
}
</style>
