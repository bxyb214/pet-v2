<template>
  <main class="page">
    <header class="head">
      <div>
        <h1>学习进度</h1>
        <p class="sub">三年级 · 兴趣 / 拓展 / 超越，一题一题记录；换设备不带走本地记录。</p>
      </div>
    </header>

    <LoadingBlock v-if="loading" />
    <EmptyState
      v-else-if="error"
      title="进度加载失败"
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
      <section class="overview card">
        <div class="ov-main">
          <div class="big tnum">
            <b>{{ overall.done }}</b><span>/ {{ overall.total }} 题</span>
          </div>
          <div class="bar" role="progressbar" :aria-valuenow="overall.percent" aria-valuemin="0" aria-valuemax="100">
            <i :style="{ width: overall.percent + '%' }"></i>
          </div>
          <p class="ov-meta">完成 {{ overall.percent }}% · 还剩 {{ overall.total - overall.done }} 题</p>
        </div>
        <div class="ov-stats">
          <div class="st ok"><b class="tnum">{{ overall.correct }}</b><span>答对</span></div>
          <div class="st bad"><b class="tnum">{{ overall.wrong }}</b><span>答错</span></div>
          <router-link class="st mist" to="/math/gaosi/mistakes">
            <b class="tnum">{{ practice.mistakes.length }}</b><span>错题本</span>
          </router-link>
        </div>
      </section>

      <div class="cat-grid">
        <router-link
          v-for="c in categories" :key="c.name"
          :to="`/math/gaosi/${sectionSlug(c.name)}`"
          class="cat card"
        >
          <div class="cat-top">
            <b>{{ c.name }}</b>
            <span class="tnum">{{ c.done }}/{{ c.total }} 题</span>
          </div>
          <div class="bar sm"><i :style="{ width: c.percent + '%' }"></i></div>
          <p class="cat-meta">{{ c.percent }}% 完成</p>
        </router-link>
      </div>

      <section class="lec-list">
        <h2>按讲次</h2>
        <article v-for="it in lectures" :key="it.l.no" class="row card">
          <router-link :to="startLink(it)" class="row-main">
            <span class="row-no tnum">{{ it.l.no }}</span>
            <span class="row-txt">
              <b>{{ it.l.title }}</b>
              <i class="tnum">{{ it.stat.done }}/{{ it.stat.total }} 题 · {{ it.stat.percent }}%</i>
            </span>
          </router-link>
          <div class="row-secs">
            <template v-for="s in it.secs" :key="s.name">
              <router-link
                v-if="s.total"
                :to="`/math/gaosi/${sectionSlug(s.name)}/${it.l.no}`"
                class="sec tnum"
                :class="{ done: s.done === s.total }"
              >{{ s.short }} {{ s.done }}/{{ s.total }}</router-link>
              <span v-else class="sec tnum empty">{{ s.short }} 0/0</span>
            </template>
          </div>
          <div class="bar mini"><i :style="{ width: it.stat.percent + '%' }"></i></div>
        </article>
      </section>
    </template>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { NButton } from "naive-ui";
import {
  GAOSI_SECTIONS, loadGaosiIndex, sectionSlug,
  type GaosiIndex, type GaosiIndexRow,
} from "../core/gaosi";
import { getMathGrade } from "../core/mathGrade";
import {
  loadPractice, prefixStats, sectionStats,
  type GaosiPractice, type PracticeStat,
} from "../core/gaosiPractice";
import { useAuthStore } from "../stores/auth";
import LoadingBlock from "../components/LoadingBlock.vue";
import EmptyState from "../components/EmptyState.vue";

const SHORT: Record<string, string> = { 兴趣篇: "兴趣", 拓展篇: "拓展", 超越篇: "超越" };

/** 677 题时 2 题只占 0.3%，保留一位小数，避免显示成 0% */
function pct(done: number, total: number): number {
  return total ? Math.round((done / total) * 1000) / 10 : 0;
}

type SecRow = PracticeStat & { name: string; short: string };
type LecRow = { l: GaosiIndexRow; stat: PracticeStat; secs: SecRow[] };

const router = useRouter();
const auth = useAuthStore();
const grade = getMathGrade(auth.username);
const data = ref<GaosiIndex | null>(null);
const practice = ref<GaosiPractice>(loadPractice(auth.username));
const loading = ref(true);
const error = ref(false);

const lectures = computed<LecRow[]>(() => (data.value?.lectures ?? [])
  .filter((l) => l.kind === "questions")
  .map((l) => {
    const secs = GAOSI_SECTIONS.map((s) => {
      const total = l.sections.find((x) => x.name === s.name)?.count ?? 0;
      return {
        name: s.name,
        short: SHORT[s.name],
        ...sectionStats(practice.value, l.no, s.name, total),
      };
    });
    return { l, stat: prefixStats(practice.value, l.no, l.count), secs };
  }));

const overall = computed(() => {
  let done = 0;
  let correct = 0;
  let wrong = 0;
  let total = 0;
  for (const it of lectures.value) {
    done += it.stat.done;
    correct += it.stat.correct;
    wrong += it.stat.wrong;
    total += it.stat.total;
  }
  return { done, correct, wrong, total, percent: pct(done, total) };
});

const categories = computed(() => GAOSI_SECTIONS.map((s) => {
  let done = 0;
  let total = 0;
  for (const it of lectures.value) {
    const sec = it.secs.find((x) => x.name === s.name);
    done += sec?.done ?? 0;
    total += sec?.total ?? 0;
  }
  return { name: s.name, done, total, percent: pct(done, total) };
}));

function firstSection(it: LecRow): SecRow | null {
  return it.secs.find((s) => s.total && s.done < s.total)
    ?? it.secs.find((s) => s.total)
    ?? null;
}
function startLink(it: LecRow): string {
  const sec = firstSection(it);
  return sec
    ? `/math/gaosi/${sectionSlug(sec.name)}/${it.l.no}`
    : `/math/gaosi/interest/${it.l.no}`;
}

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
.head { margin-bottom: 14px; }
h1 { color: var(--c-text); font-size: var(--fs-display); margin: 0 0 6px; }
.sub { color: var(--c-text-2); font-size: var(--fs-sub); margin: 0; line-height: 1.65; }
.card {
  background: var(--c-surface); border: 1px solid var(--c-line);
  border-radius: var(--r-card); box-shadow: var(--shadow-1);
}
.bar { height: 8px; border-radius: var(--r-pill); background: var(--c-line); overflow: hidden; }
.bar i { display: block; height: 100%; border-radius: inherit; background: var(--c-primary); transition: width var(--dur-3) var(--ease-out); }
.bar.sm { height: 6px; margin-top: 10px; }
.bar.mini { height: 4px; margin-top: 10px; }

.overview { display: flex; gap: 22px; align-items: center; flex-wrap: wrap; padding: 18px 20px; margin-bottom: 12px; }
.ov-main { flex: 1 1 300px; min-width: 0; }
.big b { color: var(--c-primary-strong); font-size: 38px; font-weight: 800; line-height: 1; }
.big span { color: var(--c-text-3); font-size: 14px; font-weight: 600; margin-left: 5px; }
.ov-main .bar { margin-top: 10px; }
.ov-meta { margin: 7px 0 0; color: var(--c-text-2); font-size: 12.5px; }
.ov-stats { display: flex; gap: 10px; flex-wrap: wrap; }
.st {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  min-width: 76px; min-height: 66px; padding: 8px 10px; border-radius: var(--r-btn);
  background: var(--c-bg); color: var(--c-text-2); text-decoration: none;
}
.st b { font-size: 21px; line-height: 1.2; color: var(--c-text); }
.st span { font-size: 11.5px; font-weight: 600; }
.st.ok b { color: var(--c-primary-strong); }
.st.bad b { color: var(--c-danger); }
.st.mist { background: var(--c-danger-soft); }
.st.mist b { color: var(--c-danger); }

.cat-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-bottom: 20px; }
.cat { padding: 13px 14px; text-decoration: none; transition: border-color 0.15s, transform 0.15s; }
.cat:hover { border-color: var(--c-primary); transform: translateY(-1px); }
.cat-top { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.cat-top b { color: var(--c-text); font-size: 15px; }
.cat-top span { color: var(--c-text-3); font-size: 11.5px; font-weight: 600; }
.cat-meta { margin: 6px 0 0; color: var(--c-text-3); font-size: 11.5px; }

.lec-list h2 { font-size: 17px; color: var(--c-text); margin: 0 0 10px 4px; display: flex; align-items: center; gap: 8px; }
.lec-list h2::before { content: ""; width: 6px; height: 18px; border-radius: 3px; background: var(--c-primary); }
.row { padding: 11px 14px; margin-bottom: 8px; }
.row-main { display: flex; align-items: center; gap: 10px; text-decoration: none; }
.row-no {
  flex: none; width: 38px; height: 38px; border-radius: 10px;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--c-primary-soft); color: var(--c-primary-strong); font-weight: 800; font-size: 13px;
}
.row-txt { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.row-txt b { color: var(--c-text); font-size: 14.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.row-txt i { font-style: normal; color: var(--c-text-3); font-size: 11.5px; margin-top: 2px; }
.row-secs { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
.sec {
  padding: 2px 8px; border-radius: var(--r-pill); text-decoration: none;
  background: var(--c-bg); color: var(--c-text-2);
  border: 1px solid var(--c-line); font-size: 11px; font-weight: 700;
}
.sec:hover { border-color: var(--c-primary); color: var(--c-primary-strong); }
.sec.done { background: var(--c-primary-soft); border-color: #bbe7c8; color: var(--c-primary-strong); }
.sec.empty { opacity: 0.45; }

@media (max-width: 520px) {
  .cat-grid { gap: 8px; }
  .cat { padding: 11px 10px; }
  .cat-top { flex-direction: column; gap: 2px; }
  .ov-stats { width: 100%; }
  .st { flex: 1; }
}
</style>
