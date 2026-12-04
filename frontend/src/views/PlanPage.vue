<template>
  <div class="page">
    <n-card size="small">
      <template #header>
        <span class="hd">词汇计划</span>
      </template>
      <template #header-extra>
        <n-tag v-if="hasPlan" type="success" size="small" round :bordered="false">{{ planComplete ? "已完成" : "进行中" }}</n-tag>
      </template>

      <!-- 历史完成记录：新建/删除计划都不会清掉 -->
      <p v-if="completedCount" class="plan-history">
        <span class="ph-check">✓</span>
        已完成 {{ completedDays }} 天打卡<span class="ph-sep">·</span>共 {{ completedCount }} 个计划
      </p>

      <!-- 空状态：与创建表单分开，只给一个主动作 -->
      <div v-if="!hasPlan && !creating && !previewDays.length" class="empty">
        <p class="empty-t">还没有词汇计划</p>
        <p class="empty-s">按天数把词库不重不漏切好，每天学一部分，完成后自动打勾</p>
        <n-button type="primary" size="large" @click="startCreate">创建词汇计划</n-button>
      </div>

      <template v-if="hasPlan">
        <!-- 进度用「可数的格子」而不是百分比：看得出哪天做了、还剩几格 -->
        <PlanWall
          :length="planLen"
          :days-done="learning.data.plan.days_done"
          :study-days="learning.data.plan.study_days_done ?? []"
          clickable
          @pick="dayPick = $event"
        />

        <p v-if="totalQuestions" class="muted plan-gen">
          共 {{ totalQuestions }} 个单词 · {{ totalTestQuestions }} 道测试题
          （<template v-for="(t, i) in bankRules" :key="t.key"><template v-if="i">、</template>{{ t.label }} {{ t.dims }}</template>）·
          单词{{ planShuffle ? "随机打乱" : "按词库顺序" }}{{ planSilent ? "，测验无声" : "" }}，
          学习和测试都可以按词库分别进行。
        </p>

        <div v-if="!creating" class="actions">
          <n-button v-if="planComplete" type="primary" @click="startCreate">新建计划</n-button>
          <n-button secondary @click="goLearn">{{ planComplete ? "复习" : "学习" }}第 {{ nextStudyDay }} 天</n-button>
          <n-button type="primary" :secondary="planComplete" @click="goTest">{{ planComplete ? "重测" : "测试" }}第 {{ nextPlanDay }} 天</n-button>
          <n-button type="error" strong class="del-plan" @click="delOpen = true">
            <template #icon>
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M4 7h16M9 7V5h6v2M6 7l1 13h10l1-13M10 11v6M14 11v6" />
              </svg>
            </template>
            删除计划
          </n-button>
        </div>
      </template>

      <!-- 创建 / 预览 -->
      <template v-if="creating">
        <div class="genrow" :class="{ mt: hasPlan }">
          <span class="lbl">计划天数</span>
          <n-input-number v-model:value="days" :min="1" :max="180" style="width: 132px" />
        </div>
        <div class="genrow">
          <span class="lbl">单词顺序</span>
          <n-checkbox :checked="formShuffle" @update:checked="setFormShuffle">
            打乱顺序
          </n-checkbox>
          <span class="hint">勾选后先把每个词库整体打散再分天：每天分到的单词随机，刷新/换设备后不变</span>
        </div>
        <div class="genrow">
          <span class="lbl">测验声音</span>
          <n-checkbox :checked="formSilent" @update:checked="setFormSilent">
            无声
          </n-checkbox>
          <span class="hint">勾选后测验不显示播放声音按钮，也不自动朗读（学习页不受影响）</span>
        </div>
        <div class="genrow">
          <span class="lbl">词库</span>
          <span class="hint">先选词库，再为它选题型；勾选「纳入本计划」的词库才参与切分</span>
        </div>
        <n-tabs
          v-if="activeKeys.length"
          v-model:value="activeBank"
          type="line"
          animated
          class="bank-tabs"
        >
          <n-tab-pane v-for="k in activeKeys" :key="k" :name="k">
            <template #tab>
              <span class="tab-lb">{{ bankMeta[k]?.short || k }}</span>
              <span v-if="formBanks.includes(k)" class="tab-dot" aria-label="已纳入计划" />
            </template>
            <div class="bankbox">
              <div class="genrow">
                <n-checkbox
                  :checked="formBanks.includes(k)"
                  @update:checked="(v) => toggleFormBank(k, v)"
                >
                  纳入本计划
                </n-checkbox>
                <span class="hint">该词库共 {{ banks[k]?.length ?? 0 }} 词</span>
              </div>
              <div class="genrow">
                <span class="lbl">测试题型</span>
                <div class="checks">
                  <n-checkbox
                    v-for="d in bankDimOptions(k)"
                    :key="d"
                    :checked="(formBankDims[k] ?? []).includes(d)"
                    :disabled="!formBanks.includes(k)"
                    :label="DIM_LABEL[d]"
                    @update:checked="(v) => toggleBankDim(k, d, v)"
                  />
                </div>
              </div>
              <p v-if="formBanks.includes(k) && (formBankDims[k] ?? []).length" class="hint">
                已选：{{ dimsLabel(k) }}
              </p>
              <p v-else-if="formBanks.includes(k)" class="hint warn">至少选择一种测试题型</p>
              <p v-else class="hint">未纳入本计划，不参与切分</p>
            </div>
          </n-tab-pane>
        </n-tabs>
        <p v-if="hasPlan" class="hint replace-tip">
          确认新建会替换当前计划：每日打卡清零，掌握与错题记录保留。
        </p>
        <div class="genrow">
          <n-button secondary :disabled="!validForm" @click="preview">预览</n-button>
          <n-button v-if="previewDays.length && validateOk" type="primary" @click="confirmPlan">{{ hasPlan ? "确认新建" : "确认生成" }}</n-button>
          <n-button quaternary @click="cancelCreate">取消</n-button>
        </div>
        <LoadingBlock v-if="!banksReady" plain text="词库加载中…" />
        <p v-if="previewDays.length" class="muted">
          共 {{ previewDays.length }} 天，每种词库各自平均分到各天，每天约 {{ avgTotal }} 词（{{ previewBankNames }}）{{ formShuffle ? "；每天单词已随机打散" : "" }}{{ formSilent ? "；测验无声" : "" }}。
          <n-tag v-if="!validateOk" type="error" size="small">切分校验未通过，请重试</n-tag>
        </p>
        <div v-if="previewDays.length" class="grid">
          <div v-for="d in previewDays" :key="d.day" class="daycard">
            <p class="daynum">第 {{ d.day }} 天</p>
            <p class="muted">{{ d.total }} 词 · {{ dayBreakdown(d) }}</p>
          </div>
        </div>
      </template>
    </n-card>

    <DeletePlanModal
      v-model:show="delOpen"
      note="删除后学习进度保留，可重新生成新计划。"
      @confirm="deletePlan"
    />

    <!-- 点任意一天：学习或测试该天，不必按顺序等 -->
    <n-modal
      :show="dayPick > 0"
      preset="card"
      :title="`第 ${dayPick} 天`"
      class="day-modal"
      @update:show="(v) => { if (!v) dayPick = 0 }"
    >
      <p class="day-meta">
        共 {{ pickedDayTotal }} 词
        <template v-if="pickedDayBreakdown"> · {{ pickedDayBreakdown }}</template>
        <template v-if="pickedDayTestTotal"> · {{ pickedDayTestTotal }} 道测试题</template>
      </p>
      <div class="day-actions">
        <n-button type="primary" size="large" :disabled="!pickedDayTotal" @click="learnPickedDay">
          学习第 {{ dayPick }} 天
        </n-button>
        <n-button type="primary" secondary size="large" :disabled="!pickedDayTestTotal" @click="testPickedDay">
          测试第 {{ dayPick }} 天
        </n-button>
      </div>
      <p class="hint day-tip">可以随时补学或提前学习任意一天，完成记录照常累计。</p>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { NButton, NCard, NCheckbox, NInputNumber, NModal, NTabPane, NTabs, NTag, useMessage } from "naive-ui";
import { useLearningStore } from "../stores/learning";
import PlanWall from "../components/PlanWall.vue";
import LoadingBlock from "../components/LoadingBlock.vue";
import DeletePlanModal from "../components/DeletePlanModal.vue";
import { availableBankKeys, loadBanks, EMPTY_BANKS, type BankMeta } from "../core/banks";
import { useAuthStore } from "../stores/auth";
import { isPlanComplete, shuffleSeedForPlan, splitPlan, validatePlan, type PlanDay, type WordBanks } from "../core/plan";
import {
  DIM_LABEL, bankDimLabel, isSynonymBank, normalizeDims, planDimsForBank,
  testDimsForBank, type QuizDim,
} from "../core/quiz";

const learning = useLearningStore();
const router = useRouter();
const days = ref(30);
const banks = ref<WordBanks>(EMPTY_BANKS);
const bankMeta = ref<Record<string, BankMeta>>({});
const previewDays = ref<PlanDay[]>([]);
const validateOk = ref(false);
const creating = ref(false);
const delOpen = ref(false);
/** 点击计划墙上的某一天：0 = 未选 */
const dayPick = ref(0);
const auth = useAuthStore();
const message = useMessage();

/** 当前级别下要参与计划的词库（PET / KET 均为四库），顺序即切分顺序 */
const activeKeys = ref<string[]>([]);
/** 创建计划：词库为一级菜单，每个词库单独选择是否纳入与测试题型 */
const formBanks = ref<string[]>([]);
const formBankDims = ref<Record<string, string[]>>({});
/** 创建计划：是否打乱单词顺序；formSeed 只用于预览（最终种子是计划生成时间） */
const formShuffle = ref(false);
const formSilent = ref(false);
const formSeed = ref(0);
const activeBank = ref("");
const banksReady = ref(false);
void loadBanks()
  .then((r) => {
    banks.value = r.banks;
    bankMeta.value = r.bankMeta;
    activeKeys.value = availableBankKeys(r.banks, r.bankMeta, auth.exam);
    formBanks.value = [...activeKeys.value];
    formBankDims.value = Object.fromEntries(
      activeKeys.value.map((k) => [k, testDimsForBank(k, r.bankMeta[k]?.dims)]),
    );
    activeBank.value = activeKeys.value[0] ?? "";
    if (creating.value && hasPlan.value) fillFormFromPlan();
  })
  .finally(() => {
    banksReady.value = true;
  });

/** 创建时选中的词库，按词库原始顺序 */
const formKeys = computed(() => activeKeys.value.filter((k) => formBanks.value.includes(k)));
const previewBankNames = computed(() =>
  formKeys.value.map((k) => bankMeta.value[k]?.short || k).join(" / "),
);
function dayBreakdown(d: PlanDay): string {
  return formKeys.value
    .map((k) => (d.banks[k]?.length ?? 0))
    .filter((n) => n > 0)
    .join("+");
}
/** 该词库支持的题型（按界面固定顺序展示） */
const DIM_DISPLAY_ORDER: QuizDim[] = ["w2m", "m2w", "spell", "choice", "write"];
function bankDimOptions(k: string): QuizDim[] {
  const allowed = testDimsForBank(k, bankMeta.value[k]?.dims);
  return DIM_DISPLAY_ORDER.filter((d) => allowed.includes(d));
}
/** 纳入 / 移出本次计划 */
function toggleFormBank(k: string, on: boolean): void {
  if (on) {
    if (!formBanks.value.includes(k)) formBanks.value = [...formBanks.value, k];
    if (!(formBankDims.value[k] ?? []).length) {
      formBankDims.value = {
        ...formBankDims.value,
        [k]: testDimsForBank(k, bankMeta.value[k]?.dims),
      };
    }
  } else {
    formBanks.value = formBanks.value.filter((x) => x !== k);
  }
  resetPreview();
}
/** 单个词库的题型开关；按展示顺序保存 */
function toggleBankDim(k: string, d: QuizDim, on: boolean): void {
  const keep = new Set(formBankDims.value[k] ?? []);
  if (on) keep.add(d);
  else keep.delete(d);
  formBankDims.value = {
    ...formBankDims.value,
    [k]: bankDimOptions(k).filter((x) => keep.has(x)),
  };
  resetPreview();
}
function dimsLabel(k: string): string {
  const syn = isSynonymBank(k);
  return (formBankDims.value[k] ?? [])
    .map((d) => bankDimLabel(d as QuizDim, syn))
    .join(" / ");
}
/** 本次创建要保存的 {词库: 题型} */
const selectedBankDims = computed(() =>
  Object.fromEntries(formKeys.value.map((k) => [k, formBankDims.value[k] ?? []])),
);

const hasPlan = computed(() => learning.data.plan.length > 0);
const planLen = computed(() => learning.data.plan.length);
const planComplete = computed(() => isPlanComplete(planLen.value, learning.data.plan.days_done));
/** 已完成计划摘要：新建计划不清，用于长期展示累计打卡 */
const completions = computed(() => learning.data.plan.completions ?? []);
const completedCount = computed(() => completions.value.length);
const completedDays = computed(() => completions.value.reduce((s, c) => s + c.days, 0));
/** 已生成计划实际使用的词库：优先计划创建时的选择，空/失效则回退当前级别全部词库 */
const planKeys = computed(() => {
  const chosen = new Set(learning.data.plan.banks ?? []);
  const stored = activeKeys.value.filter((k) => chosen.has(k));
  return stored.length ? stored : activeKeys.value;
});
/** 已生成计划实际使用的题型：每个词库优先用创建时的选择，缺省按该库默认 */
function planBankDims(key: string): QuizDim[] {
  const stored = normalizeDims(learning.data.plan.bank_dims?.[key]);
  return planDimsForBank(key, stored, bankMeta.value[key]?.dims);
}
/** 已生成的天/题：与学习页同一套 splitPlan（含打乱种子），保证「生成」和「开练」内容一致 */
const planDays = computed(() =>
  hasPlan.value
    ? splitPlan(
      banks.value,
      planLen.value,
      planKeys.value,
      shuffleSeedForPlan(learning.data.plan),
    )
    : [],
);
const planShuffle = computed(() => !!learning.data.plan.word_shuffle);
const planSilent = computed(() => !!learning.data.plan.word_silent);
const totalQuestions = computed(() => planDays.value.reduce((s, d) => s + d.total, 0));
/** 测试题量：每库词数 × 该库实际题型数（计划统一题型或各库默认） */
const totalTestQuestions = computed(() =>
  planDays.value.reduce(
    (sum, d) =>
      sum +
      planKeys.value.reduce(
        (s, k) => s + (d.banks[k]?.length ?? 0) * planBankDims(k).length,
        0,
      ),
    0,
  ),
);
/** 各库题型说明（页面文案用）；同义库按「原短语 ↔ 同义短语」描述 */
const bankRules = computed(() =>
  planKeys.value.map((k) => {
    const dims = planBankDims(k);
    const syn = isSynonymBank(k);
    return {
      key: k,
      label: bankMeta.value[k]?.short || k,
      dims: dims.map((d) => bankDimLabel(d, syn)).join(" / "),
    };
  }),
);
/** 下一个未完成的天；全部完成则回到最后一天 */
const nextPlanDay = computed(() => {
  const done = new Set(learning.data.plan.days_done);
  for (let d = 1; d <= planLen.value; d++) {
    if (!done.has(String(d))) return d;
  }
  return planLen.value || 1;
});
/** 下一个未学习的天（学习星独立于测验） */
const nextStudyDay = computed(() => {
  const done = new Set((learning.data.plan.study_days_done ?? []).map(String));
  for (let d = 1; d <= planLen.value; d++) {
    if (!done.has(String(d))) return d;
  }
  return planLen.value || 1;
});
/** 计划墙上选中的那一天（与学习/测试页用同一套 splitPlan 结果） */
const pickedPlanDay = computed(() => planDays.value[dayPick.value - 1] ?? null);
const pickedDayTotal = computed(() => pickedPlanDay.value?.total ?? 0);
const pickedDayBreakdown = computed(() => {
  const d = pickedPlanDay.value;
  if (!d) return "";
  return planKeys.value
    .map((k) => ({ label: bankMeta.value[k]?.short || k, n: d.banks[k]?.length ?? 0 }))
    .filter((x) => x.n > 0)
    .map((x) => `${x.label} ${x.n}`)
    .join(" · ");
});
const pickedDayTestTotal = computed(() => {
  const d = pickedPlanDay.value;
  if (!d) return 0;
  return planKeys.value.reduce(
    (s, k) => s + (d.banks[k]?.length ?? 0) * planBankDims(k).length,
    0,
  );
});
const validForm = computed(
  () =>
    Number.isInteger(days.value) &&
    days.value >= 1 &&
    days.value <= 180 &&
    formBanks.value.length > 0 &&
    formBanks.value.every((k) => (formBankDims.value[k] ?? []).length > 0),
);
const avgTotal = computed(() =>
  previewDays.value.length
    ? Math.round(previewDays.value.reduce((s, d) => s + d.total, 0) / previewDays.value.length)
    : 0,
);

/** 预览用种子：勾选打乱时生成一次并保持，预览与确认的每日词数一致（词集在确认时按新时间戳重洗）。 */
function previewSeed(): number {
  if (!formShuffle.value) return 0;
  if (!formSeed.value) formSeed.value = Date.now() || 1;
  return formSeed.value;
}

function setFormShuffle(on: boolean): void {
  formShuffle.value = on;
  if (on && !formSeed.value) formSeed.value = Date.now() || 1;
  resetPreview();
}
function setFormSilent(on: boolean): void {
  formSilent.value = on;
}

function preview(): void {
  if (!validForm.value) return;
  // 按词库顺序或计划种子切分，与学习/测试页保持一致
  const keys = formKeys.value;
  const seed = previewSeed();
  const plan = splitPlan(banks.value, days.value, keys, seed);
  previewDays.value = plan;
  // 只校验当前选中的词库；banks.json 同时含多个级别，不能一起校验
  validateOk.value = validatePlan(banks.value, plan, keys, seed);
}
function resetPreview(): void {
  previewDays.value = [];
  validateOk.value = false;
}
// 改天数后旧预览失效，避免「确认生成」沿用上一次的天数
watch(days, resetPreview);

/** 完成计划后新建：沿用当前计划的天数、词库、题型与顺序设置，仍可修改 */
function fillFormFromPlan(): void {
  days.value = Math.min(Math.max(planLen.value, 1), 180);
  formBanks.value = [...planKeys.value];
  formBankDims.value = Object.fromEntries(planKeys.value.map((k) => [k, planBankDims(k)]));
  formShuffle.value = !!learning.data.plan.word_shuffle;
  formSilent.value = !!learning.data.plan.word_silent;
  formSeed.value = formShuffle.value
    ? (Number(learning.data.plan.plan_updated_at) || Date.now() || 1)
    : 0;
  activeBank.value = planKeys.value[0] ?? "";
}
function startCreate(): void {
  creating.value = true;
  resetPreview();
  if (hasPlan.value && banksReady.value) fillFormFromPlan();
}
function confirmPlan(): void {
  const replacing = hasPlan.value;
  learning.setPlan(
    previewDays.value.length,
    [...formKeys.value],
    selectedBankDims.value,
    formShuffle.value,
    formSilent.value,
  );
  resetPreview();
  creating.value = false;
  message.success(
    replacing ? "新计划已生成，打卡重新开始" : "词汇计划已生成",
    { duration: 2000 },
  );
}
function cancelCreate(): void {
  creating.value = false;
  resetPreview();
}
function deletePlan(): void {
  learning.deletePlan();
}
function goLearn(): void {
  void router.push(`/english/words/study/day?day=${nextStudyDay.value}`);
}
function goTest(): void {
  void router.push(`/english/words/study?day=${nextPlanDay.value}`);
}
/** 计划墙选中的天：学习页（翻卡） */
function learnPickedDay(): void {
  const d = dayPick.value;
  if (!d) return;
  dayPick.value = 0;
  void router.push(`/english/words/study/day?day=${d}`);
}
/** 计划墙选中的天：测试页 */
function testPickedDay(): void {
  const d = dayPick.value;
  if (!d) return;
  dayPick.value = 0;
  void router.push(`/english/words/study?day=${d}`);
}
</script>

<style scoped>
.page { width: 100%; }
.hd {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-weight: 700;
  font-size: 16px;
  color: var(--c-text);
}
/* 标题前导细条：替代 emoji，安静但有标记感 */
.hd::before {
  content: "";
  width: 3px;
  height: 14px;
  border-radius: 2px;
  background: var(--c-primary);
  flex: none;
}
.empty { text-align: center; padding: 22px 8px 10px; }
.empty-t { margin: 0 0 4px; font-weight: 700; font-size: 17px; color: var(--c-text); }
.empty-s { margin: 0 0 16px; font-size: 13.5px; color: var(--c-text-2); }
.muted { color: var(--c-text-2); font-size: 13.5px; }
.plan-gen { margin: 10px 0 0; line-height: 1.6; }
.actions { display: flex; gap: 12px; margin-top: 14px; align-items: center; flex-wrap: wrap; }
/* 历史完成记录：安静的一行摘要，不抢当前计划进度 */
.plan-history {
  display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
  margin: 0 0 12px; font-size: 13.5px; color: var(--c-primary-strong);
}
.ph-check {
  display: inline-grid; place-items: center; width: 18px; height: 18px;
  border-radius: 50%; background: var(--c-primary-soft); color: var(--c-primary-strong);
  font-size: 12px; font-weight: 700;
}
.ph-sep { color: var(--c-text-3, var(--c-text-2)); }
.replace-tip { margin: 12px 0 0; color: var(--c-accent); }
/* 删除计划：填充红 + 图标 + 投影，避免被当成普通文字按钮 */
.del-plan { min-height: 42px; padding: 0 18px; box-shadow: 0 6px 14px rgba(220, 38, 38, 0.18); }
.del-plan:hover { box-shadow: 0 8px 18px rgba(220, 38, 38, 0.26); }
.genrow { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 10px; }
.genrow.mt { margin-top: 18px; padding-top: 16px; border-top: 1px dashed var(--c-line); }
.checks { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }
.hint { font-size: 12.5px; color: var(--c-text-3, var(--c-text-2)); }
.hint.warn { color: var(--c-danger); }
.lbl { font-size: 14px; color: var(--c-text-2); }
.bank-tabs { margin-top: 2px; }
.tab-lb { font-weight: 600; }
.tab-dot {
  display: inline-block; width: 6px; height: 6px; margin-left: 6px;
  border-radius: 50%; background: var(--c-primary); vertical-align: middle;
}
.bankbox { padding: 2px 2px 4px; }
.bankbox .genrow:first-child { margin-top: 0; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-top: 12px; }
.daycard { background: var(--c-mint-bg, #f6faf7); border-radius: 10px; padding: 10px 12px; }
.daynum { margin: 0 0 2px; font-weight: 700; font-size: 13.5px; }
/* 点某一天后的选择弹窗 */
.day-meta { margin: 0 0 14px; color: var(--c-text-2); font-size: 13.5px; line-height: 1.6; }
.day-actions { display: flex; gap: 12px; flex-wrap: wrap; }
.day-actions :deep(.n-button) { min-width: 132px; }
.day-tip { margin: 14px 0 0; }

</style>
