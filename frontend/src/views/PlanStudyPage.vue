<template>
  <div class="page">
    <LoadingBlock v-if="!banksReady" plain text="词库加载中…" />

    <n-card v-else-if="!planDay" size="small">
      <n-empty description="没有找到这一天的词汇计划">
        <template #extra>
          <n-button type="primary" @click="router.push('/english/words/plan')">去创建计划</n-button>
        </template>
      </n-empty>
    </n-card>

    <template v-else>
      <div class="planbar">
        <b>第 {{ dayNo }} 天 · 学习</b>
        <span>{{ breakdown }}</span>
        <span class="total">共 {{ planDay.total }} 词</span>
      </div>

      <!-- 学习也能按四个部分分别进行 -->
      <nav class="banknav" aria-label="选择词库">
        <button
          v-for="k in bankKeys"
          :key="k"
          type="button"
          class="bankchip"
          :class="{ on: k === bank }"
          @click="switchBank(k)"
        >
          <span class="bn">{{ bankMeta[k]?.short || k }}</span>
          <span class="bc tnum">{{ planDay.banks[k]?.length ?? 0 }}</span>
          <span v-if="reachedBanks.has(k)" class="bdone" aria-label="已翻到最后一张">✓</span>
        </button>
      </nav>
      <p v-if="dayStudied" class="studied">✓ 今日学习已完成 · 学习星已记录</p>

      <n-card size="small" class="studycard">
        <template #header>
          <div class="cardhead">
            <span>{{ bankMeta[bank]?.short || bank }}</span>
            <span class="idx tnum">{{ words.length ? index + 1 : 0 }} / {{ words.length }}</span>
          </div>
        </template>

        <WordStudyCard v-if="word" :key="word.id" :word="word" @edit="editShow = true" />
        <p v-else class="muted">这个词库今天没有单词。</p>

        <div class="navrow">
          <n-button :disabled="index <= 0" @click="prev">上一张</n-button>
          <n-button :disabled="index >= words.length - 1" @click="next">下一张</n-button>
        </div>

        <div class="actions">
          <n-button type="primary" :disabled="!words.length" @click="goTest">去测试本库</n-button>
          <BackButton to="/english/words/plan" label="返回计划" variant="text" />
        </div>
      </n-card>

      <EditWordDialog
        v-if="word"
        v-model:show="editShow"
        :bank="bank"
        :word="word"
        @saved="onWordSaved"
        @reset="reloadBanks"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { NButton, NCard, NEmpty } from "naive-ui";
import WordStudyCard from "../components/WordStudyCard.vue";
import EditWordDialog from "../components/EditWordDialog.vue";
import BackButton from "../components/BackButton.vue";
import { availableBankKeys, loadBanks, EMPTY_BANKS, type BankMeta } from "../core/banks";
import type { WordEditPayload } from "../core/contentEdits";
import { shuffleSeedForPlan, splitPlan, type WordBanks } from "../core/plan";
import {
  clearStudyProgress, loadStudyReached, markStudyReached, pruneStudyProgress,
  studyProgressScope,
} from "../core/studyProgress";
import { useLearningStore } from "../stores/learning";
import { useAuthStore } from "../stores/auth";

const learning = useLearningStore();
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();

/** 与学习快照/测验续做同一归属：本地进度按用户隔离 */
const ownerName = computed(() => learning.owner || auth.username);
const planUpdatedAt = computed(() => Number(learning.data.plan.plan_updated_at) || 0);

const banks = ref<WordBanks>(EMPTY_BANKS);
const bankMeta = ref<Record<string, BankMeta>>({});
const banksReady = ref(false);
void loadBanks()
  .then((r) => {
    banks.value = r.banks;
    bankMeta.value = r.bankMeta;
  })
  .finally(() => {
    banksReady.value = true;
  });

const planLength = computed(() => learning.data.plan.length);
const activeKeys = computed(() => availableBankKeys(banks.value, bankMeta.value, auth.exam));
/** 计划创建时选中的词库；空/失效则回退当前级别全部词库（兼容老计划） */
const planKeys = computed(() => {
  const chosen = new Set(learning.data.plan.banks ?? []);
  const stored = activeKeys.value.filter((k) => chosen.has(k));
  return stored.length ? stored : activeKeys.value;
});
const planDays = computed(() =>
  planLength.value > 0
    ? splitPlan(
      banks.value,
      planLength.value,
      planKeys.value,
      shuffleSeedForPlan(learning.data.plan),
    )
    : [],
);
const dayNo = computed(() => {
  const n = Number(route.query.day ?? 0);
  if (Number.isInteger(n) && n >= 1 && n <= planLength.value) return n;
  // 先找未学习的天；老计划没有学习记录时回退到未测验的天
  const studied = new Set((learning.data.plan.study_days_done ?? []).map(String));
  for (let d = 1; d <= planLength.value; d++) {
    if (!studied.has(String(d))) return d;
  }
  const done = new Set(learning.data.plan.days_done);
  for (let d = 1; d <= planLength.value; d++) {
    if (!done.has(String(d))) return d;
  }
  return planLength.value || 0;
});
const planDay = computed(() => planDays.value[dayNo.value - 1] ?? null);
const bankKeys = computed(() =>
  planKeys.value.filter((k) => (planDay.value?.banks[k]?.length ?? 0) > 0),
);

/** 当天学习完成（已写入同步数据） */
const dayStudied = computed(() =>
  new Set((learning.data.plan.study_days_done ?? []).map(String)).has(String(dayNo.value)),
);
/** 本地临时进度：哪些词库已翻到最后一张 */
const studyScope = computed(() =>
  studyProgressScope(ownerName.value, planUpdatedAt.value, dayNo.value),
);
const reachedBanks = ref<Set<string>>(new Set());

const bank = ref(String(route.query.bank ?? ""));
const index = ref(0);
const editShow = ref(false);

async function reloadBanks(): Promise<void> {
  const r = await loadBanks();
  banks.value = r.banks;
  bankMeta.value = r.bankMeta;
}

function onWordSaved(payload: WordEditPayload): void {
  if (word.value) Object.assign(word.value, payload);
}
watch(
  [bankKeys, () => route.query.bank, dayNo],
  () => {
    if (!bankKeys.value.length) {
      bank.value = "";
    } else if (!bankKeys.value.includes(bank.value)) {
      bank.value = bankKeys.value[0];
    }
    index.value = 0;
  },
);

const words = computed(() => planDay.value?.banks[bank.value] ?? []);

/** 换天/换计划代际时重载本天的「已翻到最后」集合；已学完则填满当前词库 */
watch(
  [studyScope, bankKeys, dayStudied],
  () => {
    if (ownerName.value) pruneStudyProgress(ownerName.value, planUpdatedAt.value);
    if (!studyScope.value || !bankKeys.value.length) {
      reachedBanks.value = new Set();
      return;
    }
    reachedBanks.value = dayStudied.value
      ? new Set(bankKeys.value)
      : loadStudyReached(studyScope.value);
  },
  { immediate: true, flush: "post" },
);

/**
 * 翻到某库最后一张即记该库学完；当天所有非空词库都到达最后一张时，
 * 写入 plan.study_days_done（学习星）。flush:post 保证在切库/换天把 index 归零之后执行。
 */
watch(
  [bank, index, words, dayNo],
  () => {
    if (!studyScope.value || dayStudied.value) return;
    const list = words.value;
    if (!list.length || index.value !== list.length - 1) return;
    const key = bank.value;
    if (!key) return;
    if (!reachedBanks.value.has(key)) {
      const next = new Set(reachedBanks.value);
      next.add(key);
      reachedBanks.value = next;
      markStudyReached(studyScope.value, key);
    }
    if (bankKeys.value.length && bankKeys.value.every((k) => reachedBanks.value.has(k))) {
      learning.markPlanDayStudied(dayNo.value);
      clearStudyProgress(studyScope.value);
    }
  },
  { flush: "post" },
);
const word = computed(() => words.value[index.value] ?? null);
const breakdown = computed(() => {
  const pd = planDay.value;
  if (!pd) return "";
  return planKeys.value
    .map((k) => ({ label: bankMeta.value[k]?.short || k, n: pd.banks[k]?.length ?? 0 }))
    .filter((x) => x.n > 0)
    .map((x) => `${x.label} ${x.n}`)
    .join(" · ");
});

function switchBank(k: string): void {
  if (k === bank.value) return;
  bank.value = k;
  index.value = 0;
}
function prev(): void {
  if (index.value > 0) index.value -= 1;
}
function next(): void {
  if (index.value < words.value.length - 1) index.value += 1;
}
function goTest(): void {
  void router.push({ path: "/english/words/study", query: { day: String(dayNo.value), bank: bank.value } });
}
</script>

<style scoped>
/* 宽度由布局层（.stack）决定，页面内不再自限宽度，避免与页签条错位 */
.page { width: 100%; }
.loading { padding: 20px; text-align: center; color: var(--c-text-2); }

.planbar {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  padding: 10px 14px; margin-bottom: 12px;
  background: var(--c-primary-soft); border: 1px solid #cfeadd;
  border-radius: var(--r-btn); color: var(--c-text-2); font-size: 13px;
}
.planbar b { color: var(--c-primary-strong); font-size: 14px; }
.total { margin-left: auto; color: var(--c-primary-strong); font-weight: 700; }

.banknav { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
.bankchip {
  display: inline-flex; align-items: center; gap: 7px;
  min-height: 38px; padding: 0 13px;
  border: 1.5px solid var(--c-line); border-radius: var(--r-pill);
  background: #fff; color: var(--c-text-2);
  font: inherit; cursor: pointer;
  transition: border-color var(--dur-2) var(--ease-out),
    background var(--dur-2) var(--ease-out), color var(--dur-2) var(--ease-out);
}
.bankchip:hover { border-color: #a9dcc0; background: #fbfefc; }
.bankchip .bn { font-size: 13px; font-weight: 700; }
.bankchip .bc { font-size: 12px; color: var(--c-text-3); }
.bankchip.on {
  border-color: var(--c-primary);
  background: var(--c-primary-soft);
  color: var(--c-primary-strong);
}
.bankchip.on .bc { color: var(--c-primary-strong); }
.bankchip .bdone { font-size: 11px; font-weight: 800; color: var(--c-primary-strong); }
.bankchip:focus-visible { outline: 2px solid var(--c-primary); outline-offset: 2px; }
.studied {
  margin: -4px 0 14px; font-size: 13px; font-weight: 600;
  color: var(--c-primary-strong);
}

.studycard :deep(.n-card__content) { padding-top: 6px; }
.cardhead {
  display: flex; align-items: baseline; gap: 10px;
  font-size: 13.5px; font-weight: 700; color: var(--c-text);
}
.idx { margin-left: auto; font-size: 12.5px; font-weight: 600; color: var(--c-text-3); }

.navrow { display: flex; gap: 10px; justify-content: center; margin-top: 16px; }
.navrow :deep(.n-button) { min-width: 108px; }
.actions { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; margin-top: 16px; }
.muted { color: var(--c-text-2); font-size: 13.5px; text-align: center; padding: 28px 0; }
</style>
