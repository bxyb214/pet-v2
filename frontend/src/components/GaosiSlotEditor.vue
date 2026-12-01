<template>
  <div class="slots">
    <p v-if="!slots.length" class="empty">
      题干里还没有空位。点编辑器工具栏「插入空位」，再在这里配置答案；没有空位时按文字自评题处理。
    </p>

    <section v-for="(slot, i) in slots" :key="slot.id" class="slot">
      <header class="slot-h">
        <b>空 {{ i + 1 }}</b>
        <div class="kind" role="group" :aria-label="`空 ${i + 1} 的作答方式`">
          <button type="button" :class="{ on: slot.kind === 'blank' }" @click="setKind(slot, 'blank')">填空</button>
          <button type="button" :class="{ on: slot.kind === 'choice' }" @click="setKind(slot, 'choice')">选择</button>
        </div>
      </header>

      <div v-if="slot.kind === 'blank'" class="rows">
        <div v-for="(_, ai) in slot.answers" :key="ai" class="row">
          <span class="no tnum">{{ ai + 1 }}</span>
          <input
            v-model="slot.answers[ai]"
            class="input"
            maxlength="1000"
            spellcheck="false"
            placeholder="可接受的答案，如 100 或 100 分"
          />
          <button type="button" class="mini danger" @click="slot.answers.splice(ai, 1)">删除</button>
        </div>
        <button type="button" class="mini" @click="slot.answers.push('')">+ 添加可接受答案</button>
        <p class="hint">学生填任一答案都算对；全部留空时该空交给学生自评。</p>
      </div>

      <div v-else class="rows">
        <div v-for="(_, oi) in slot.options" :key="oi" class="row">
          <label class="pick" :title="`把 ${letter(oi)} 设为正确选项`">
            <input
              type="radio"
              :name="`correct-${slot.id}`"
              :checked="slot.correct === oi"
              @change="slot.correct = oi"
            />
            <span class="key">{{ letter(oi) }}</span>
          </label>
          <input
            v-model="slot.options[oi]"
            class="input"
            maxlength="500"
            spellcheck="false"
            placeholder="选项内容"
          />
          <button
            type="button"
            class="mini danger"
            :disabled="slot.options.length <= 2"
            @click="removeOption(slot, oi)"
          >删除</button>
        </div>
        <button
          type="button"
          class="mini"
          :disabled="slot.options.length >= 8"
          @click="slot.options.push('')"
        >+ 添加选项</button>
        <p class="hint">点左侧圆圈标记正确项；至少 2 个选项。</p>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
/** 答案占位配置：每个空位可选「填空」（多个可接受答案）或「选择」（选项 + 正确项）。 */
import type { GaosiSlotKind, GaosiStemSlot } from "../core/gaosi";

const slots = defineModel<GaosiStemSlot[]>({ required: true });

function letter(index: number): string {
  return String.fromCharCode(65 + index);
}

function setKind(slot: GaosiStemSlot, kind: GaosiSlotKind): void {
  if (slot.kind === kind) return;
  slot.kind = kind;
  if (kind === "choice" && slot.options.length < 2) slot.options = ["", ""];
  if (kind === "blank" && !slot.answers.length) slot.answers = [""];
  if (slot.correct >= slot.options.length) slot.correct = Math.max(0, slot.options.length - 1);
}

function removeOption(slot: GaosiStemSlot, index: number): void {
  if (slot.options.length <= 2) return;
  const wasCorrect = slot.correct === index;
  slot.options.splice(index, 1);
  if (wasCorrect) slot.correct = 0;
  else if (slot.correct > index) slot.correct -= 1;
  if (slot.correct >= slot.options.length) slot.correct = slot.options.length - 1;
}
</script>

<style scoped>
.slots { display: flex; flex-direction: column; gap: 10px; }
.empty {
  margin: 0; padding: 10px 12px; border-radius: var(--r-sm);
  background: var(--c-bg); color: var(--c-text-2); font-size: 12.5px; line-height: 1.7;
}
.slot { border: 1px solid var(--c-line); border-radius: var(--r-sm); padding: 10px 12px; }
.slot-h { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.slot-h b { font-size: 13px; color: var(--c-text); }
.kind { display: inline-flex; border: 1px solid var(--c-line-strong); border-radius: var(--r-pill); overflow: hidden; }
.kind button {
  min-height: 28px; padding: 0 12px; border: 0; background: #fff;
  color: var(--c-text-2); font: inherit; font-size: 12.5px; font-weight: 700; cursor: pointer;
}
.kind button.on { background: var(--c-primary-strong); color: #fff; }
.rows { display: flex; flex-direction: column; gap: 7px; }
.row { display: flex; align-items: center; gap: 8px; }
.no { width: 20px; flex: none; color: var(--c-text-3); font-size: 12px; text-align: right; }
.input {
  flex: 1; width: 100%; min-width: 0; box-sizing: border-box;
  border: 1px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text);
  font: inherit; font-size: 14px; padding: 7px 10px; line-height: 1.6;
}
.input:focus { outline: none; border-color: var(--c-primary); box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.12); }
.pick { display: inline-flex; align-items: center; gap: 5px; flex: none; cursor: pointer; }
.pick input { position: absolute; opacity: 0; pointer-events: none; }
.pick .key {
  width: 28px; height: 28px; border-radius: 50%; flex: none;
  display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid var(--c-line-strong); background: var(--c-bg);
  color: var(--c-text-2); font-size: 12px; font-weight: 800;
}
.pick:has(input:checked) .key {
  background: var(--c-primary); border-color: var(--c-primary); color: #fff;
}
.pick:has(input:focus-visible) .key { box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.16); }
.mini {
  flex: none; min-height: 34px; padding: 0 10px;
  border: 1px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; color: var(--c-text-2); font: inherit; font-size: 12.5px;
  font-weight: 700; cursor: pointer; align-self: flex-start;
}
.mini.danger { color: var(--c-danger); border-color: #f3c9c9; }
.mini:disabled { opacity: 0.5; cursor: default; }
.hint { margin: 1px 0 0; color: var(--c-text-3); font-size: 12px; line-height: 1.6; }
</style>
