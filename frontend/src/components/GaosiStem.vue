<template>
  <div class="stem">
    <GaosiRichStem v-if="q.stem" :html="q.stem.html" :slots="richSlots" readonly />
    <template v-else>
      <p class="qtext">{{ q.text }}</p>
      <ol v-if="q.items.length" class="qitems">
        <li v-for="(it, ii) in q.items" :key="ii">
          <span v-if="it.index != null" class="item-idx">({{ it.index }})</span>{{ it.text }}
        </li>
      </ol>
    </template>
    <figure v-for="img in q.images" :key="img.src">
      <img :src="img.src" :alt="img.caption || '题目插图'" loading="lazy" />
      <figcaption v-if="img.caption">{{ img.caption }}</figcaption>
    </figure>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import type { GaosiSlotPlan } from "../core/gaosiAnswer";
import type { GaosiQuestion } from "../core/gaosi";
import { orderedStemSlots, slotChoiceOptions } from "../core/gaosiRich";
import GaosiRichStem from "./GaosiRichStem.vue";

const props = defineProps<{ q: GaosiQuestion }>();

/** 只读渲染只关心占位顺序与类型；正确答案不在这里展示。 */
const richSlots = computed<GaosiSlotPlan[]>(() => {
  if (!props.q.stem) return [];
  return orderedStemSlots(props.q.stem).map((slot) => (
    slot.kind === "choice"
      ? {
        id: slot.id,
        kind: "choice" as const,
        expected: [String.fromCharCode(65 + slot.correct)],
        options: slotChoiceOptions(slot),
        correct: slot.correct,
      }
      : { id: slot.id, kind: "blank" as const, expected: slot.answers }
  ));
});
</script>

<style scoped>
.stem { margin-top: 12px; }
.qtext {
  margin: 0; color: var(--c-text); font-size: 17px; line-height: 1.95;
  letter-spacing: 0.01em;
  white-space: pre-wrap; overflow-wrap: anywhere;
}
.qitems { margin: 9px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; }
.qitems li { color: var(--c-text); font-size: 16px; line-height: 1.85; padding-left: 2px; }
.item-idx { color: var(--c-primary-strong); font-weight: 700; margin-right: 6px; }
figure { margin: 16px 0 0; text-align: center; }
img {
  display: block; max-width: 100%; max-height: 320px; width: auto; height: auto;
  margin: 0 auto; border: 1px solid var(--c-line); border-radius: var(--r-sm);
  background: #fff; object-fit: contain;
}
figcaption { color: var(--c-text-3); font-size: 12px; margin-top: 7px; }

@media (max-width: 767px) {
  .qtext { font-size: 16.5px; line-height: 1.9; }
  .qitems li { font-size: 15.5px; line-height: 1.8; }
  img { max-height: 260px; }
}
</style>
