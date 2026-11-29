<template>
  <main class="page">
    <header class="head">
      <div class="htxt">
        <div class="eyebrow">
          <span class="cat-badge">{{ section }}</span>
          <span class="muted">高思导引 · 三年级</span>
        </div>
        <h1>{{ section }}练习</h1>
        <p class="sub">{{ sub }}</p>
      </div>
      <div v-if="totals.total" class="head-stat">
        <b class="tnum">{{ totals.done }}</b><span>/ {{ totals.total }} 题</span>
        <div class="bar" role="progressbar" :aria-valuenow="totals.percent" aria-valuemin="0" aria-valuemax="100">
          <i :style="{ width: totals.percent + '%' }"></i>
        </div>
      </div>
    </header>

    <LoadingBlock v-if="loading" />
    <EmptyState
      v-else-if="error"
      title="习题目录加载失败"
      desc="请刷新页面重试；如果一直失败，请稍后再来。"
    />
    <EmptyState
      v-else-if="grade !== 3 || !data"
      title="该年级内容整理中"
      desc="年级在右上角「备考」中选择。目前高思导引已上线三年级，其他年级整理好后会出现在这里。"
    >
      <template #action>
        <n-button type="primary" @click="router.push('/settings')">去备考切换</n-button>
      </template>
    </EmptyState>
    <template v-else>
      <div class="lec-grid">
        <router-link
          v-for="it in rows"
          :key="it.l.no"
          :to="`/math/gaosi/${slug}/${it.l.no}`"
          class="lec card"
          :class="{ reading: it.l.kind === 'reading', done: it.stat.percent === 100 }"
        >
          <div class="lec-top">
            <span class="lec-no tnum">{{ it.l.kind === "reading" ? "专题" : it.l.no }}</span>
            <span v-if="it.l.kind === 'reading'" class="lec-tag">阅读</span>
            <span v-else class="lec-count tnum">{{ it.stat.done }}/{{ it.stat.total }} 题</span>
          </div>
          <b class="lec-title">{{ it.l.title }}</b>
          <p class="lec-secs">
            <template v-if="it.l.kind === 'reading'">数学万花筒 · 6 页阅读</template>
            <template v-else>第 {{ it.l.no }} 讲 · {{ section }}</template>
          </p>
          <div
            v-if="it.l.kind !== 'reading'"
            class="bar" role="progressbar"
            :aria-valuenow="it.stat.percent" aria-valuemin="0" aria-valuemax="100"
          >
            <i :style="{ width: it.stat.percent + '%' }"></i>
          </div>
        </router-link>
      </div>
    </template>

    <footer class="src-note">
      <p>内容来自《高思学校竞赛数学导引（三年级）》，仅供个人学习使用，请勿对外传播。</p>
      <p>题目与详解由扫描件整理，个别公式/文字可能存在 OCR 误差，以纸质书为准。</p>
    </footer>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { NButton } from "naive-ui";
import {
  loadGaosiIndex, sectionBySlug, sectionSlug,
  type GaosiIndex,
} from "../core/gaosi";
import { getMathGrade } from "../core/mathGrade";
import {
  loadPractice, sectionStats, type GaosiPractice,
} from "../core/gaosiPractice";
import { useAuthStore } from "../stores/auth";
import LoadingBlock from "../components/LoadingBlock.vue";
import EmptyState from "../components/EmptyState.vue";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const grade = getMathGrade(auth.username);
const data = ref<GaosiIndex | null>(null);
const practice = ref<GaosiPractice>(loadPractice(auth.username));
const loading = ref(true);
const error = ref(false);

const section = computed(() => sectionBySlug(String(route.params.section ?? "interest")));
const slug = computed(() => sectionSlug(section.value));
const sub = computed(() =>
  section.value === "兴趣篇"
    ? "从基础题开始，一题一题练；答错自动进错题本。"
    : section.value === "拓展篇"
      ? "在基础上加一点变化，一题一题练；答错自动进错题本。"
      : "挑战更难的题，一题一题练；答错自动进错题本。",
);

const rows = computed(() => (data.value?.lectures ?? []).flatMap((l) => {
  if (l.kind === "reading") {
    return section.value === "兴趣篇"
      ? [{ l, stat: { done: 0, correct: 0, wrong: 0, total: 0, percent: 0 } }]
      : [];
  }
  const total = l.sections.find((s) => s.name === section.value)?.count ?? 0;
  if (!total) return [];
  return [{ l, stat: sectionStats(practice.value, l.no, section.value, total) }];
}));

const totals = computed(() => {
  let done = 0;
  let total = 0;
  for (const it of rows.value) {
    done += it.stat.done;
    total += it.stat.total;
  }
  return { done, total, percent: total ? Math.round((done / total) * 100) : 0 };
});

onMounted(async () => {
  try {
    data.value = await loadGaosiIndex();
  } catch {
    error.value = true;
  } finally {
    loading.value = false;
  }
});
</script>

<style scoped>
.page { width: 100%; }
.head {
  display: flex; align-items: flex-start; gap: 16px; flex-wrap: wrap;
  margin-bottom: 16px;
}
.htxt { flex: 1 1 320px; min-width: 0; }
.eyebrow { display: flex; align-items: center; gap: 9px; margin-bottom: 6px; flex-wrap: wrap; }
.cat-badge {
  font-size: 12px; font-weight: 800; letter-spacing: 0.08em;
  color: var(--c-primary-strong); background: var(--c-primary-soft);
  padding: 3px 9px; border-radius: var(--r-pill);
}
.muted { color: var(--c-text-3); font-size: 12.5px; font-weight: 600; }
h1 { color: var(--c-text); font-size: var(--fs-display); margin: 0 0 6px; }
.sub { color: var(--c-text-2); font-size: var(--fs-sub); margin: 0; line-height: 1.65; }

.head-stat { flex: 0 1 210px; min-width: 170px; padding-top: 4px; }
.head-stat b { color: var(--c-primary-strong); font-size: 28px; font-weight: 800; }
.head-stat span { color: var(--c-text-3); font-size: 13px; font-weight: 600; margin-left: 4px; }
.bar { height: 7px; border-radius: var(--r-pill); background: var(--c-line); overflow: hidden; margin-top: 6px; }
.bar i { display: block; height: 100%; border-radius: inherit; background: var(--c-primary); transition: width var(--dur-3) var(--ease-out); }

.card {
  background: var(--c-surface); border: 1px solid var(--c-line);
  border-radius: var(--r-card); box-shadow: var(--shadow-1);
}
.lec-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(196px, 1fr)); gap: 12px;
}
.lec {
  display: flex; flex-direction: column; gap: 6px;
  padding: 15px 16px 14px; text-decoration: none;
  transition: border-color 0.15s, box-shadow 0.15s, transform 0.15s;
}
.lec:hover {
  border-color: var(--c-primary); transform: translateY(-1px);
  box-shadow: var(--shadow-2);
}
.lec.done { border-color: #bbe7c8; }
.lec-top { display: flex; align-items: center; gap: 8px; }
.lec-no {
  font-size: 12px; font-weight: 800; letter-spacing: 0.06em;
  color: var(--c-primary-strong); background: var(--c-primary-soft);
  padding: 2px 8px; border-radius: var(--r-pill);
}
.lec-count { margin-left: auto; color: var(--c-text-3); font-size: 12px; font-weight: 600; }
.lec-tag {
  margin-left: auto; font-size: 11px; font-weight: 700; color: var(--c-info);
  background: var(--c-info-soft); padding: 2px 8px; border-radius: var(--r-pill);
}
.lec-title { color: var(--c-text); font-size: 16px; font-weight: 800; line-height: 1.35; }
.lec-secs { margin: 2px 0 0; color: var(--c-text-2); font-size: 12px; }
.lec.reading .lec-no { color: var(--c-info); background: var(--c-info-soft); }
.lec.reading .bar { visibility: hidden; }

.src-note { margin-top: 26px; padding: 14px 16px; border-top: 1px solid var(--c-line); }
.src-note p { margin: 0 0 4px; color: var(--c-text-2); font-size: 12.5px; line-height: 1.7; }
.src-note p:last-child { margin-bottom: 0; }

@media (max-width: 520px) {
  .lec-grid { grid-template-columns: 1fr 1fr; gap: 10px; }
  .lec { padding: 13px 13px 12px; }
  .head-stat { flex-basis: 100%; }
}
</style>
