<template>
  <section class="detail">
    <header class="d-head">
      <span class="dot" aria-hidden="true"></span>
      <b>{{ part === "hint" ? "提示" : "解析" }}</b>
      <span class="d-sub">{{ q.section }}<template v-if="q.number"> · 第 {{ q.number }} 题</template></span>
    </header>

    <div v-if="knowledge" class="blk">
      <h4>知识点</h4>
      <span class="kn">{{ knowledge }}</span>
    </div>

    <div v-if="analysis || part !== 'full' || !steps.length" class="blk">
      <h4>思路</h4>
      <p>{{ analysis || (part === 'hint' ? "先回忆相关知识点，再自己试着推导；点「重做」再试一次。" : "这题以画图或操作为主，先按题目要求画一画、摆一摆，再对照答案检查。") }}</p>
    </div>

    <div v-if="part === 'full' && steps.length" class="blk">
      <h4>步骤</h4>
      <ol class="steps">
        <li v-for="(st, si) in steps" :key="si">
          <span class="sn tnum" aria-hidden="true">{{ si + 1 }}</span>
          <p>{{ st }}</p>
        </li>
      </ol>
    </div>

    <div v-if="part === 'full' && verification && hasContent" class="blk">
      <h4>检验</h4>
      <p class="verify">{{ verification }}</p>
    </div>

    <div v-if="part === 'full' && answerText && showAnswer" class="answer">
      <span>答案</span><b>{{ answerText }}</b>
    </div>

    <p v-if="part === 'full' && !hasContent" class="no-sol">这题暂无整理好的详解，可先自己推导，再对照答案。</p>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import type { GaosiQuestion } from "../core/gaosi";

const props = withDefaults(defineProps<{
  q: GaosiQuestion;
  showAnswer?: boolean;
  part?: "full" | "hint";
}>(), {
  showAnswer: true,
  part: "full",
});

const knowledge = computed(() => props.q.solution?.knowledge ?? "");
const analysis = computed(() => props.q.solution?.analysis ?? "");
const steps = computed(() => props.q.solution?.steps ?? []);
const verification = computed(() => props.q.solution?.verification ?? "");
const answerText = computed(() => (props.q.solution?.answer ?? []).join("；"));
const hasContent = computed(() => !!(
  answerText.value || steps.value.length
));
</script>

<style scoped>
.detail {
  margin-top: 16px; padding: 14px 16px 15px;
  border: 1px solid var(--c-line); border-radius: 14px;
  background: #fbfdfb;
}
.d-head {
  display: flex; align-items: center; gap: 8px;
  padding-bottom: 10px; margin-bottom: 12px;
  border-bottom: 1px solid var(--c-line);
}
.dot { width: 7px; height: 7px; border-radius: 50%; background: var(--c-primary); flex: none; }
.d-head b { font-size: 13.5px; font-weight: 800; letter-spacing: 0.08em; color: var(--c-text); }
.d-sub { margin-left: auto; color: var(--c-text-3); font-size: 12px; }

.blk { margin-bottom: 13px; }
.blk h4 {
  margin: 0 0 7px; font-size: 12px; font-weight: 700;
  letter-spacing: 0.06em; color: var(--c-text-2);
}
.blk p {
  margin: 0; color: var(--c-text); font-size: 14.5px; line-height: 1.85;
  white-space: pre-wrap; overflow-wrap: anywhere;
}

/* 知识点：像阅读解析里的语法点一样，做成一枚轻量标签 */
.kn {
  display: inline-block; max-width: 100%;
  padding: 7px 12px; border-radius: 999px;
  background: var(--c-primary-soft); border: 1px solid #bbe7c8;
  color: var(--c-primary-strong);
  font-size: 13.5px; font-weight: 600; line-height: 1.55;
  overflow-wrap: anywhere;
}

.steps { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 9px; }
.steps li { display: flex; align-items: flex-start; gap: 10px; }
.sn {
  flex: none; width: 22px; height: 22px; margin-top: 1px;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 50%; background: var(--c-primary-soft);
  color: var(--c-primary-strong); font-size: 11.5px; font-weight: 800;
}

.verify {
  padding: 8px 11px; border-radius: 9px;
  background: #f2f7f4; border-left: 3px solid #c8e6d4;
  color: var(--c-text-2) !important; font-size: 13.5px !important;
}

.answer {
  display: flex; align-items: baseline; gap: 9px; flex-wrap: wrap;
  margin-top: 14px; padding: 9px 12px; border-radius: var(--r-sm);
  background: var(--c-primary-soft); border: 1px solid #bbe7c8;
}
.answer span {
  color: var(--c-primary-strong); font-size: 12px; font-weight: 800; letter-spacing: 0.08em;
}
.answer b { color: var(--c-text); font-size: 15px; line-height: 1.7; overflow-wrap: anywhere; }
.no-sol { margin: 10px 0 0; color: var(--c-text-3); font-size: 13px; }

@media (max-width: 767px) {
  .detail { padding: 12px 13px 13px; border-radius: 12px; }
  .blk p { font-size: 14px; }
  .d-sub { display: none; }
}
</style>
