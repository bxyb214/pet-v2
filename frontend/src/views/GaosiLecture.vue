<template>
  <main class="page">
    <BackButton :to="`/math/gaosi/${slug}`" :label="`返回${section}`" />

    <LoadingBlock v-if="loading" />
    <EmptyState
      v-else-if="failed"
      title="讲次加载失败"
      desc="请刷新页面重试；如果一直失败，请稍后再来。"
    />
    <EmptyState
      v-else-if="!lecture"
      title="没有找到这一讲"
      desc="链接可能已过期，回到目录重新选择。"
    >
      <template #action>
        <n-button type="primary" @click="router.push(`/math/gaosi/${slug}`)">返回目录</n-button>
      </template>
    </EmptyState>

    <template v-else-if="lecture.kind === 'reading'">
      <header class="head">
        <div class="tagline"><span class="no">专题</span><span class="count">阅读</span></div>
        <h1>{{ lecture.title }}</h1>
        <p class="sub">数学万花筒 · 6 页阅读，没有习题</p>
      </header>
      <article v-for="(s, si) in lecture.sections" :key="si" class="reading card">
        <h2 v-if="s.name !== '阅读'">{{ s.name }}</h2>
        <section v-for="(p, pi) in s.paragraphs" :key="pi" class="para">
          <span class="page-no">{{ p.page }}</span>
          <p>{{ p.text }}</p>
        </section>
      </article>
    </template>

    <template v-else-if="!flat.length">
      <EmptyState
        :title="`本讲没有${section}题目`"
        desc="换一个篇目，或回到目录选择其他讲次。"
      >
        <template #action>
          <n-button type="primary" @click="router.push(`/math/gaosi/${slug}`)">返回{{ section }}</n-button>
        </template>
      </EmptyState>
    </template>

    <template v-else>
      <header class="head">
        <div class="tagline">
          <span class="no">第 {{ lecture.no }} 讲</span>
          <span class="count tnum">{{ section }} · {{ stat.done }}/{{ flat.length }} 题</span>
        </div>
        <h1>{{ lecture.title }}</h1>
        <div class="bar" role="progressbar" :aria-valuenow="stat.percent" aria-valuemin="0" aria-valuemax="100">
          <i :style="{ width: stat.percent + '%' }"></i>
        </div>
      </header>

      <div class="numbers" aria-label="题目导航">
        <button
          v-for="q in flat" :key="q.id"
          type="button" class="num tnum"
          :class="[numClass(q.id), { cur: q.id === currentId }]"
          :aria-current="q.id === currentId ? 'true' : undefined"
          @click="prepare(q.id)"
        >{{ q.number }}</button>
      </div>

      <GaosiPracticeCard
        v-if="currentEntry"
        :key="currentEntry.id"
        :q="currentEntry"
        :attempt="practice.attempts[currentEntry.id] ?? null"
        :section="section"
        :lecture-no="lecture.no"
        @answered="onAnswered"
        @edited="onEdited"
        @reset="onResetEdit"
      />

      <nav class="pager" aria-label="题目切换">
        <button type="button" :disabled="currentIndex <= 0" @click="step(-1)">上一题</button>
        <span class="pos tnum">{{ currentIndex + 1 }} / {{ flat.length }}</span>
        <button type="button" :disabled="currentIndex >= flat.length - 1" @click="step(1)">下一题</button>
      </nav>
    </template>
  </main>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { NButton } from "naive-ui";
import {
  loadGaosiLecture, resetGaosiLectureCache, sectionBySlug, sectionSlug,
  type GaosiLecture, type GaosiQuestion,
} from "../core/gaosi";
import { applyGaosiEdit, type GaosiEditPayload } from "../core/contentEdits";
import {
  loadPractice, recordAttempt, savePractice, statsFor,
  type AttemptStatus, type GaosiPractice,
} from "../core/gaosiPractice";
import { registerPageShortcuts } from "../core/keyboard";
import { useAuthStore } from "../stores/auth";
import BackButton from "../components/BackButton.vue";
import GaosiPracticeCard from "../components/GaosiPracticeCard.vue";
import LoadingBlock from "../components/LoadingBlock.vue";
import EmptyState from "../components/EmptyState.vue";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const lecture = ref<GaosiLecture | null>(null);
const practice = ref<GaosiPractice>(loadPractice(auth.username));
const loading = ref(true);
const failed = ref(false);
const currentId = ref("");

const section = computed(() => sectionBySlug(String(route.params.section ?? "interest")));
const slug = computed(() => sectionSlug(section.value));

const flat = computed<GaosiQuestion[]>(
  () => lecture.value?.sections.find((s) => s.name === section.value)?.questions ?? [],
);
const currentEntry = computed<GaosiQuestion | null>(
  () => flat.value.find((q) => q.id === currentId.value) ?? null,
);
const currentIndex = computed(() => flat.value.findIndex((q) => q.id === currentId.value));
const stat = computed(() => statsFor(practice.value, flat.value.map((q) => q.id)));

function numClass(qid: string): string {
  return practice.value.attempts[qid]?.status ?? "";
}
function prepare(qid: string): void {
  if (flat.value.some((q) => q.id === qid)) currentId.value = qid;
}
function step(delta: number): void {
  const q = flat.value[currentIndex.value + delta];
  if (q) prepare(q.id);
}

/** 高思讲次没有播放器，左右方向键用于切题；输入框聚焦时让给光标 */
const keyboardNav = registerPageShortcuts({
  active: () => lecture.value?.kind === "questions",
  prev: () => step(-1),
  next: () => step(1),
});
onBeforeUnmount(keyboardNav);

function onAnswered(p: { status: AttemptStatus; answers: string[]; correct: string[] }): void {
  if (!lecture.value || !currentEntry.value) return;
  const q = currentEntry.value;
  practice.value = recordAttempt(practice.value, {
    qid: q.id,
    no: lecture.value.no,
    lectureTitle: lecture.value.title,
    section: section.value,
    number: q.number,
    status: p.status,
    answers: p.answers,
    correct: p.correct,
  });
  savePractice(practice.value, auth.username);
}

/** 管理员保存题目修订：直接合并到当前讲次对象（也是模块缓存里的同一对象）。 */
function onEdited(payload: GaosiEditPayload): void {
  const q = currentEntry.value;
  if (q) applyGaosiEdit(q, { ...payload, question_id: q.id });
}

/** 恢复默认题目：清讲次缓存并重新加载，保持当前题号。 */
async function onResetEdit(): Promise<void> {
  const no = lecture.value?.no;
  if (!no) return;
  const qid = currentEntry.value?.id;
  resetGaosiLectureCache(no);
  lecture.value = await loadGaosiLecture(no);
  if (qid) prepare(qid);
}

async function fetchLecture(): Promise<void> {
  loading.value = true;
  failed.value = false;
  lecture.value = null;
  currentId.value = "";
  practice.value = loadPractice(auth.username);
  const no = Number(route.params.lectureNo);
  if (!Number.isInteger(no) || no <= 0) {
    loading.value = false;
    return;
  }
  try {
    lecture.value = await loadGaosiLecture(no);
    if (lecture.value?.kind === "questions") {
      const qid = String(route.query.q ?? "");
      const firstTodo = flat.value.find((q) => !practice.value.attempts[q.id]);
      const entry = flat.value.find((q) => q.id === qid) ?? firstTodo ?? flat.value[0];
      if (entry) prepare(entry.id);
    }
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}

watch(
  () => [route.params.lectureNo, route.params.section, route.query.q],
  () => { void fetchLecture(); },
  { immediate: true },
);
</script>

<style scoped>
.page { width: 100%; }
.head { margin-bottom: 14px; }
.tagline { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; flex-wrap: wrap; }
.no {
  font-size: 12px; font-weight: 800; letter-spacing: 0.08em;
  color: var(--c-primary-strong); background: var(--c-primary-soft);
  padding: 3px 9px; border-radius: var(--r-pill);
}
.count { color: var(--c-text-3); font-size: 12.5px; font-weight: 600; }
h1 { color: var(--c-text); font-size: var(--fs-display); margin: 0 0 8px; }
.sub { color: var(--c-text-2); font-size: var(--fs-sub); margin: 0; line-height: 1.65; }
.bar { height: 8px; border-radius: var(--r-pill); background: var(--c-line); overflow: hidden; max-width: 420px; }
.bar i { display: block; height: 100%; border-radius: inherit; background: var(--c-primary); transition: width var(--dur-3) var(--ease-out); }

.card {
  background: var(--c-surface); border: 1px solid var(--c-line);
  border-radius: var(--r-card); box-shadow: var(--shadow-1);
}

.numbers {
  display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 14px;
  padding: 10px 12px; background: var(--c-surface);
  border: 1px solid var(--c-line); border-radius: var(--r-btn);
}
.num {
  width: 34px; height: 34px; border-radius: 9px; flex: none;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--c-bg); border: 1.5px solid transparent;
  color: var(--c-text-2); font: inherit; font-size: 13px; font-weight: 700; cursor: pointer;
}
.num:hover { border-color: var(--c-line-strong); color: var(--c-text); }
.num.correct { background: var(--c-primary-soft); color: var(--c-primary-strong); }
.num.wrong { background: var(--c-danger-soft); color: var(--c-danger); }
.num.cur { border-color: var(--c-primary); box-shadow: 0 0 0 2px rgba(22, 163, 74, 0.14); }

.pager { display: flex; align-items: center; justify-content: center; gap: 14px; margin-top: 16px; }
.pager button {
  min-height: 44px; padding: 0 18px; border-radius: var(--r-btn);
  background: var(--c-surface); border: 1.5px solid var(--c-line-strong);
  color: var(--c-text); font: inherit; font-size: 14px; font-weight: 700; cursor: pointer;
}
.pager button:hover:not(:disabled) { border-color: var(--c-primary); color: var(--c-primary-strong); }
.pager button:disabled { opacity: 0.4; cursor: not-allowed; }
.pos { color: var(--c-text-3); font-size: 13px; font-weight: 600; }

.reading { padding: 6px 26px 20px; }
.reading h2 { font-size: 18px; margin: 20px 0 10px; color: var(--c-text); }
.para { padding: 12px 0; border-bottom: 1px solid var(--c-line); }
.para:last-child { border-bottom: 0; }
.page-no {
  display: inline-block; margin-bottom: 6px; padding: 1px 8px; border-radius: var(--r-pill);
  background: var(--c-info-soft); color: var(--c-info); font-size: 11.5px; font-weight: 700;
}
.para p { margin: 0; color: var(--c-text); font-size: 15.5px; line-height: 1.95; text-align: justify; }

@media (max-width: 767px) {
  .num { width: 32px; height: 32px; }
  .reading { padding: 4px 16px 16px; }
}
</style>
