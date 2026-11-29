<template>
  <main class="page">
    <BackButton to="/math/gaosi/interest" label="返回高思导引" />

    <header class="head">
      <div>
        <h1>高思错题本</h1>
        <p class="sub">做错的题自动收在这里；重做答对后自动移出，也可以手动移除。</p>
      </div>
      <n-button v-if="items.length" quaternary @click="confirmClear">清空</n-button>
    </header>

    <LoadingBlock v-if="loading" />
    <EmptyState
      v-else-if="!items.length"
      title="错题本是空的"
      desc="去高思导引做几道题，答错的会自动出现在这里。"
    >
      <template #action>
        <n-button type="primary" @click="router.push('/math/gaosi/interest')">去做题</n-button>
      </template>
    </EmptyState>

    <template v-else>
      <p class="count tnum">共 {{ items.length }} 题</p>
      <article v-for="it in items" :key="it.m.qid" class="q card">
        <div class="q-head">
          <span class="q-no tnum">{{ it.m.number ?? "·" }}</span>
          <span class="q-meta">
            {{ it.lecture?.title ?? it.m.lectureTitle }} · {{ it.m.section }} · 第 {{ it.m.number ?? "—" }} 题
          </span>
          <span class="date tnum">{{ (it.m.at || "").slice(0, 10) }}</span>
        </div>

        <template v-if="it.q">
          <GaosiStem :q="it.q" />
          <div class="wrong">
            <span>你的答案</span><b>{{ it.m.answers.join("；") || "（空）" }}</b>
          </div>
          <div class="acts">
            <n-button size="small" type="primary" @click="go(it)">去重做</n-button>
            <n-button size="small" quaternary @click="removeOne(it.m.qid)">移出错题本</n-button>
            <n-button size="small" text @click="toggle(it.m.qid)">
              {{ open[it.m.qid] ? "收起详解" : "查看详解" }}
            </n-button>
          </div>
          <GaosiSolution v-if="open[it.m.qid]" :q="it.q" />
        </template>
        <p v-else class="missing">
          题目内容加载失败，可点「去重做」重新打开这一讲。
        </p>
      </article>
    </template>
  </main>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { NButton, useDialog } from "naive-ui";
import { loadGaosiLecture, sectionSlug, type GaosiLecture, type GaosiQuestion } from "../core/gaosi";
import {
  clearMistakes, loadPractice, removeMistake, savePractice,
  type GaosiMistake, type GaosiPractice,
} from "../core/gaosiPractice";
import { useAuthStore } from "../stores/auth";
import BackButton from "../components/BackButton.vue";
import GaosiStem from "../components/GaosiStem.vue";
import GaosiSolution from "../components/GaosiSolution.vue";
import LoadingBlock from "../components/LoadingBlock.vue";
import EmptyState from "../components/EmptyState.vue";

type Item = { m: GaosiMistake; lecture: GaosiLecture | null; q: GaosiQuestion | null };

const router = useRouter();
const auth = useAuthStore();
const dialog = useDialog();
const practice = ref<GaosiPractice>(loadPractice(auth.username));
const items = ref<Item[]>([]);
const loading = ref(true);
const open = reactive<Record<string, boolean>>({});

function findQuestion(l: GaosiLecture | null, qid: string): GaosiQuestion | null {
  if (!l) return null;
  for (const s of l.sections) {
    const hit = (s.questions ?? []).find((q) => q.id === qid);
    if (hit) return hit;
  }
  return null;
}

async function loadAll(): Promise<void> {
  loading.value = true;
  practice.value = loadPractice(auth.username);
  const nos = [...new Set(practice.value.mistakes.map((m) => m.no))];
  const loaded = new Map<number, GaosiLecture | null>();
  await Promise.all(nos.map(async (no) => {
    try {
      loaded.set(no, await loadGaosiLecture(no));
    } catch {
      loaded.set(no, null);
    }
  }));
  items.value = practice.value.mistakes.map((m) => {
    const lecture = loaded.get(m.no) ?? null;
    return { m, lecture, q: findQuestion(lecture, m.qid) };
  });
  loading.value = false;
}

function toggle(qid: string): void {
  open[qid] = !open[qid];
}
function go(it: Item): void {
  void router.push({
    path: `/math/gaosi/${sectionSlug(it.m.section)}/${it.m.no}`,
    query: { q: it.m.qid },
  });
}
function removeOne(qid: string): void {
  practice.value = removeMistake(practice.value, qid);
  savePractice(practice.value, auth.username);
  items.value = items.value.filter((it) => it.m.qid !== qid);
}
function confirmClear(): void {
  dialog.warning({
    title: "清空错题本？",
    content: "所有高思错题记录都会删除，做得对错进度不受影响。",
    positiveText: "清空",
    negativeText: "取消",
    onPositiveClick: () => {
      practice.value = clearMistakes(practice.value);
      savePractice(practice.value, auth.username);
      items.value = [];
    },
  });
}

onMounted(() => { void loadAll(); });
</script>

<style scoped>
.page { width: 100%; }
.head {
  display: flex; align-items: flex-start; gap: 16px; flex-wrap: wrap;
  margin-bottom: 12px;
}
.head > div { flex: 1 1 320px; }
h1 { color: var(--c-text); font-size: var(--fs-display); margin: 0 0 6px; }
.sub { color: var(--c-text-2); font-size: var(--fs-sub); margin: 0; line-height: 1.65; }
.count { margin: 0 0 10px; color: var(--c-text-3); font-size: 12.5px; font-weight: 600; }

.card {
  background: var(--c-surface); border: 1px solid var(--c-line);
  border-radius: var(--r-card); box-shadow: var(--shadow-1);
}
.q { padding: 15px 18px 16px; margin-bottom: 12px; }
.q-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.q-no {
  width: 28px; height: 28px; border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--c-danger-soft); color: var(--c-danger);
  font-size: 13px; font-weight: 800; flex: none;
}
.q-meta { color: var(--c-text); font-size: 13px; font-weight: 700; }
.date { margin-left: auto; color: var(--c-text-3); font-size: 11.5px; }
.wrong {
  display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap;
  margin-top: 12px; padding: 8px 12px; border-radius: var(--r-sm);
  background: var(--c-danger-soft); border: 1px solid #fecaca;
  color: var(--c-danger); font-size: 12.5px;
}
.wrong b { color: var(--c-text); font-size: 14px; overflow-wrap: anywhere; }
.acts { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
.missing { margin: 10px 0 0; color: var(--c-text-3); font-size: 13px; }

@media (max-width: 767px) {
  .q { padding: 13px 14px 14px; }
  .date { margin-left: 0; }
}
</style>
