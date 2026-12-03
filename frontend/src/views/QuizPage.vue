<template>
  <div class="page quiz">
    <!-- 计划模式：题目在创建计划时已按天生成，进来按词库分别测试 -->
    <div v-if="roundMode === 'plan' && planDay" class="planbar">
      <b>第 {{ planDayNo }} 天 · {{ inReview ? "复习" : "测试" }}</b>
      <span>{{ inReview ? reviewBreakdown : planBreakdown }}</span>
      <span class="planbar-total">共 {{ inReview ? round.length : planTestTotal }} 题</span>
    </div>

    <!-- 测试中也能切换四个部分：每库独立进度，完成打勾；复习轮不切库 -->
    <nav v-if="roundMode === 'plan' && !inReview && planBankNav.length > 1" class="banknav" aria-label="选择词库">
      <button
        v-for="b in planBankNav"
        :key="b.key"
        type="button"
        class="bankchip"
        :class="{ on: b.key === activeBank, done: b.finished }"
        @click="switchBank(b.key)"
      >
        <span class="bn">{{ b.label }}</span>
        <span class="bc tnum">{{ b.done }}/{{ b.total }}</span>
        <span v-if="b.finished" class="bdone" aria-label="已完成">✓</span>
      </button>
    </nav>

    <n-card v-if="planMode && !round.length && !finished && planTestTotal > 0" size="small">
      <div class="planloading">正在生成第 {{ planDayNo }} 天的题目…</div>
    </n-card>
    <n-card v-if="planMode && !round.length && !finished && planTestTotal === 0" size="small">
      <div class="planloading">今天没有可测试的单词</div>
    </n-card>

    <!-- ========== 开局设置（随机学习） ========== -->
    <n-card v-if="!planMode && !round.length && !finished" size="small">
      <template #header>
        <div class="chead">
          <h2>随机学习</h2>
          <n-tag v-if="dueInBank.length" type="warning" size="small" round :bordered="false">
            {{ dueInBank.length }} 个错题到期
          </n-tag>
        </div>
      </template>

      <div class="setrow">
        <span class="lbl">词库</span>
        <n-radio-group v-model:value="bank">
          <n-radio-button v-for="b in BANK_TABS" :key="b.key" :value="b.key">{{ b.label }}</n-radio-button>
        </n-radio-group>
      </div>
      <div class="setrow">
        <span class="lbl">考核方式</span>
        <n-checkbox
          v-for="d in dimOptions"
          :key="d"
          :checked="selectedDims.includes(d)"
          @update:checked="toggleDim(d, $event)"
        >{{ bankDimLabel(d, bankIsSyn) }}</n-checkbox>
        <span v-if="!selectedDims.length" class="hint">至少选一种</span>
      </div>
      <div class="setrow">
        <span class="lbl">题量</span>
        <n-radio-group v-model:value="count">
          <n-radio-button :value="10">10 题</n-radio-button>
          <n-radio-button :value="20">20 题</n-radio-button>
        </n-radio-group>
        <n-checkbox v-model:checked="mistakeFirst">错题优先</n-checkbox>
      </div>

      <div class="startrow">
        <n-button type="primary" size="large" :disabled="!selectedDims.length" @click="start">
          开始学习
        </n-button>
        <span class="hint">答错的词自动进错题本，按 1 / 2 / 4 / 7 / 15 天复习</span>
      </div>
    </n-card>

    <!-- ========== 答题中 ========== -->
    <template v-else-if="q && !finished">
      <div class="quizbar">
        <BackButton :to="exitTo" label="退出" variant="text" />
        <span class="quizbar-tip">进度自动保存</span>
      </div>
      <!-- 进度：可数的分段，已答的分段会变成绿/橙，能看出这一轮走到哪、对了几题 -->
      <header class="qhead">
        <div v-if="round.length <= 80" class="segs" :class="{ dense: round.length > 40 }" aria-hidden="true">
          <i
            v-for="(s, i) in segStates"
            :key="i"
            class="seg"
            :class="s"
          ></i>
        </div>
        <span class="cnt tnum"><b>{{ qIndex + 1 }}</b><i>/&nbsp;{{ round.length }}</i></span>
      </header>

      <section class="qcard" :class="{ answered }">
        <div class="qtop">
          <span class="dim">{{ dimLabel }}</span>
          <span v-if="!answered" class="tip">{{ tip }}</span>
          <n-button
            v-else
            size="small"
            type="primary"
            class="qnext"
            @click="next"
          >{{ isLast ? "看结果" : "下一题" }}</n-button>
        </div>

        <div class="stem">
          <template v-if="qIsIrregular">
            <p class="word" :style="wordStyle">{{ q.word.en }}</p>
            <p v-if="q.word.cn" class="verbcn">{{ q.word.cn }}</p>
          </template>
          <template v-else-if="q.dim === 'w2m'">
            <p class="word" :style="wordStyle">{{ qStem }}</p>
            <p v-if="q.word.phonetic" class="phon">{{ q.word.phonetic }}</p>
          </template>
          <template v-else>
            <p class="word cn" :style="wordStyle">{{ qStem }}</p>
          </template>
          <button v-if="q.word.en && !audioOff" type="button" class="stem-say" :disabled="audioPending(questionAudioText())" @click="playQuestionWord">
            <span v-if="audioPending(questionAudioText())" class="audio-spin" aria-hidden="true" />
            <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M11 5 6.5 9H3v6h3.5L11 19V5Z" />
              <path d="M15.5 8.5a5 5 0 0 1 0 7M18 6a8.5 8.5 0 0 1 0 12" />
            </svg>
            听单词
          </button>
        </div>

        <!-- 动变默写：过去式 / 过去分词两个空 -->
        <div v-if="qIsIrregular && q.dim === 'write'" class="verbrow">
          <label class="verbfield">
            <span class="verblbl">过去式</span>
            <input
              ref="verbPastEl"
              v-model="typedPast"
              class="spellinput verbinput"
              :class="{ error: answered && !pastOk }"
              type="text"
              inputmode="text"
              placeholder="写出过去式"
              autocomplete="off"
              autocapitalize="off"
              autocorrect="off"
              spellcheck="false"
              aria-label="过去式"
              :disabled="answered"
              @keyup.enter="onVerbPastEnter"
            />
          </label>
          <label class="verbfield">
            <span class="verblbl">过去分词</span>
            <input
              ref="verbPpEl"
              v-model="typedPp"
              class="spellinput verbinput"
              :class="{ error: answered && !ppOk }"
              type="text"
              inputmode="text"
              placeholder="写出过去分词"
              autocomplete="off"
              autocapitalize="off"
              autocorrect="off"
              spellcheck="false"
              aria-label="过去分词"
              :disabled="answered"
              @keyup.enter="submitVerb"
            />
          </label>
          <n-button
            v-if="!answered"
            type="primary"
            size="large"
            :disabled="!typedPast.trim() || !typedPp.trim()"
            @click="submitVerb"
          >
            提交
          </n-button>
        </div>

        <!-- 拼写：横线式大字号输入，答案居中 -->
        <div v-else-if="q.dim === 'spell'" class="spellrow">
          <input
            ref="spellEl"
            v-model="typed"
            class="spellinput"
            :class="{ error: answered && !lastCorrect }"
            type="text"
            inputmode="text"
            placeholder="拼出这个单词，回车提交"
            autocomplete="off"
            autocapitalize="off"
            autocorrect="off"
            spellcheck="false"
            aria-label="拼写单词"
            :disabled="answered"
            @keyup.enter="submit(typed)"
          />
          <n-button v-if="!answered" type="primary" size="large" :disabled="!typed.trim()" @click="submit(typed)">
            提交
          </n-button>
        </div>

        <!-- 选择题 -->
        <div v-else class="opts">
          <button
            v-for="(opt, i) in q.options"
            :key="opt + i"
            type="button"
            class="opt"
            :class="optClass(opt)"
            :disabled="answered"
            @click="submit(opt)"
          >
            <span class="okbd" aria-hidden="true">{{ i + 1 }}</span>
            <span class="otxt">{{ opt }}</span>
            <span class="omark" aria-hidden="true">
              <svg v-if="answered && opt === q.answer" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
                <path d="M5 12.5l4.5 4.5L19 6.5" />
              </svg>
              <svg v-else-if="answered && opt === picked && opt !== q.answer" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round">
                <path d="M7 7l10 10M17 7L7 17" />
              </svg>
            </span>
          </button>
        </div>

        <!-- 反馈 -->
        <transition name="fb">
          <div v-if="answered" class="fb" :class="lastCorrect ? 'ok' : 'bad'">
            <div class="fbhead">
              <span class="fbicon">
                <svg v-if="lastCorrect" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M5 12.5l4.5 4.5L19 6.5" />
                </svg>
                <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M12 8v5" /><circle cx="12" cy="16.6" r="0.6" fill="currentColor" />
                </svg>
              </span>
              <div class="fbtxt">
                <p class="fbtitle">{{ lastCorrect ? "答对了" : "这次的正确答案" }}</p>
                <p class="fbsub">{{ lastCorrect ? "保持住，下一个也稳了" : "看一眼就记住了，它会再回来一次" }}</p>
              </div>
            </div>

            <p class="fbans">
              <b>{{ qIsSyn ? synEn : q.word.en }}</b>
              <span v-if="!qIsSyn && q.word.phonetic" class="ph">{{ q.word.phonetic }}</span>
              <span v-if="!qIsSyn && q.word.pos" class="pos">{{ q.word.pos }}</span>
              <span v-if="!qIsSyn" class="cn">{{ q.word.cn }}</span>
            </p>
            <!-- 同义替换库：显示 ↔ 同义说法配对 -->
            <p v-if="qIsSyn" class="fbans alt-line">
              <span class="alt-arrow">↔</span>
              <b>{{ synAlt }}</b>
            </p>
            <!-- 动变库：同时给出过去式 / 过去分词 -->
            <p v-if="qIsIrregular" class="fbverb">
              <span>过去式 <b>{{ q.word.past }}</b></span>
              <span>过去分词 <b>{{ q.word.pp }}</b></span>
            </p>
            <p v-if="q.dim === 'spell' && !lastCorrect && typed.trim()" class="fbtyped">
              你写的是 <s>{{ typed.trim() }}</s>
            </p>
            <p v-if="qIsIrregular && q.dim === 'write' && !lastCorrect" class="fbtyped">
              你写的是 过去式 <s>{{ typedPast.trim() || "（空）" }}</s>
              · 过去分词 <s>{{ typedPp.trim() || "（空）" }}</s>
            </p>
            <p v-if="q.word.example" class="fbex">{{ q.word.example }}</p>

            <div v-if="!audioOff" class="fbactions">
              <n-button secondary type="primary" :loading="audioPending(q.word.en)" @click="playAudio(q.word)">
                <template #icon>
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M11 5 6.5 9H3v6h3.5L11 19V5Z" />
                    <path d="M15.5 8.5a5 5 0 0 1 0 7M18 6a8.5 8.5 0 0 1 0 12" />
                  </svg>
                </template>
                听发音
              </n-button>
              <n-button v-if="q.word.example" quaternary secondary @click="playExample(q.word)">
                听整句
              </n-button>
            </div>
          </div>
        </transition>
      </section>
    </template>

    <!-- ========== 结算 ========== -->
    <section v-else class="result">
      <p class="reye">
        <template v-if="inReview">{{ reviewKind === "day" ? "当天错题复习完成" : "本库错题复习完成" }}</template>
        <template v-else-if="allBanksDone">今日测试完成</template>
        <template v-else-if="roundMode === 'plan'">{{ activeBankLabel }} · 本库完成</template>
        <template v-else>本轮完成</template>
      </p>
      <p class="rbig tnum">{{ resultCorrect }}<i>/ {{ resultTotal }}</i></p>

      <!-- 单库结算：一段一题；四库总结算改由顶部词库导航呈现 -->
      <div v-if="!allBanksDone && round.length <= 80" class="segs rsegs" :class="{ dense: round.length > 40 }" aria-hidden="true">
        <i v-for="(s, i) in segStates" :key="i" class="seg" :class="s"></i>
      </div>

      <p class="rrate">
        正确率 <b class="tnum">{{ rate }}%</b>
        <span class="dotsep">·</span>
        {{ rateCopy }}
      </p>

      <div v-if="resultWrongWords.length" class="rwrong">
        <p class="rtitle">要再看的 {{ resultWrongWords.length }} 个词</p>
        <ul>
          <li v-for="w in resultWrongWords" :key="w.id" :title="`${w.en} ${w.cn}`">
            <b>{{ w.en }}</b>
            <span>{{ w.cn }}</span>
          </li>
        </ul>
      </div>

      <div class="ractions">
        <template v-if="inReview">
          <n-button v-if="resultWrongWords.length" type="primary" size="large" @click="retryReview">
            再复习一遍（{{ resultWrongWords.length }}）
          </n-button>
          <n-button secondary size="large" @click="exitReview">
            {{ resultWrongWords.length ? (reviewKind === "day" ? "返回今日结果" : "返回本库结果") : "复习全部通过" }}
          </n-button>
          <BackButton to="/english/words/plan" label="返回计划" variant="text" />
        </template>
        <template v-else-if="roundMode === 'plan'">
          <template v-if="allBanksDone">
            <n-button v-if="dayWrongCount" type="primary" size="large" @click="startDayReview">
              复习当天错题（{{ dayWrongCount }}）
            </n-button>
            <n-button
              :type="dayWrongCount ? 'default' : 'primary'"
              :secondary="dayWrongCount > 0"
              size="large"
              @click="restart"
            >
              再测一遍今天
            </n-button>
          </template>
          <template v-else>
            <n-button v-if="hasNextBank" type="primary" size="large" @click="nextUnfinishedBank">
              下一个词库
            </n-button>
            <n-button
              v-if="wrongWords.length"
              :secondary="hasNextBank"
              :type="hasNextBank ? 'default' : 'primary'"
              size="large"
              @click="startBankReview(activeBank, wrongWords)"
            >
              复习本库错题（{{ wrongWords.length }}）
            </n-button>
            <n-button secondary size="large" @click="restart">重做本库</n-button>
          </template>
          <BackButton to="/english/words/plan" label="返回计划" variant="text" />
        </template>
        <template v-else>
          <n-button type="primary" size="large" @click="restart">再来一轮</n-button>
          <router-link v-if="resultWrongWords.length" to="/english/words/mistakes" class="linkbtn">
            去错题本
          </router-link>
        </template>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, watch } from "vue";
import {
  NButton, NCard, NCheckbox, NInput, NRadioButton,
  NRadioGroup, NTag, useMessage,
} from "naive-ui";
import { useRoute } from "vue-router";
import { useLearningStore } from "../stores/learning";
import BackButton from "../components/BackButton.vue";
import { useImmersive } from "../core/immersive";
import { registerQuizShortcuts } from "../core/keyboard";
import { availableBankKeys, loadBanks, type BankMeta } from "../core/banks";
import { useAuthStore } from "../stores/auth";
import {
  makeRound, makeTestRound, makeBankReviewRound, seedFrom, stemOf, isSynonymWord,
  bankDimLabel, checkAnswer, checkVariant, DIM_LABEL, SYN_DIM_LABEL, isSynonymBank,
  isIrregularWord, isWriteDim, normalizeDims, planDimsForBank, testDimsForBank,
  type QuizDim, type QuizQuestion,
} from "../core/quiz";
import { shuffleSeedForPlan, splitPlan, type WordBanks, type BankKey, type PlanWord } from "../core/plan";
import { englishOnly, audioPending, playWordAudio, say } from "../core/say";
import {
  clearQuizSession, freeScope, loadQuizSession, planDayAllDone, planScope, pruneQuizSessions,
  resumePosition, saveQuizSession, sessionMatches,
} from "../core/quizSession";

const learning = useLearningStore();
const auth = useAuthStore();
const message = useMessage();
/** 续做键跟随当前登录用户，与学习快照 pet_sync_v2::<用户名> 同构 */
const ownerName = computed(() => learning.owner || auth.username);
const banks = ref<WordBanks>({});
const bankMeta = ref<Record<string, BankMeta>>({});
/** 当前级别下的词库标签（PET / KET 均为四库） */
const BANK_TABS = computed<Array<{ key: BankKey; label: string }>>(() =>
  availableBankKeys(banks.value, bankMeta.value, auth.exam).map((k) => ({
    key: k,
    label: bankMeta.value[k]?.short || k,
  })),
);

const bank = ref<BankKey>("");
// 从词库页「学习本词库」进入时带上词库
const route = useRoute();
const qBank = String(route.query.bank ?? "");
if (qBank) bank.value = qBank as BankKey;

const activeKeys = computed(() => availableBankKeys(banks.value, bankMeta.value, auth.exam));
const banksReady = ref(false);

/** 带 ?day= 才是计划测试；「学习」页签本身是随机学习（可选题库/考核方式） */
const planLength = computed(() => learning.data.plan.length);
const planMode = computed(() => planLength.value > 0 && route.query.day != null);
const planUpdatedAt = computed(() => learning.data.plan.plan_updated_at ?? 0);
const activePlanDay = ref(0);
/** 计划创建时选中的词库；空/失效则回退当前级别全部词库（兼容老计划） */
const planBankKeys = computed(() => {
  const chosen = new Set(learning.data.plan.banks ?? []);
  const stored = activeKeys.value.filter((k) => chosen.has(k));
  return stored.length ? stored : activeKeys.value;
});
const planDays = computed(() =>
  planLength.value > 0
    ? splitPlan(
      banks.value,
      planLength.value,
      planBankKeys.value,
      shuffleSeedForPlan(learning.data.plan),
    )
    : [],
);
const planDayNo = computed(() => activePlanDay.value || resolvePlanDay());
const planDay = computed(() => planDays.value[planDayNo.value - 1] ?? null);
/** 计划创建时选中的题型：每个词库独立，缺省用该库默认（兼容老计划） */
function planBankDims(key: string): QuizDim[] {
  const stored = normalizeDims(learning.data.plan.bank_dims?.[key]);
  return planDimsForBank(key, stored, bankMeta.value[key]?.dims);
}
/** 当天有词的词库 */
const planKeys = computed(() => {
  const pd = planDay.value;
  if (!pd) return [];
  return planBankKeys.value.filter((k) => (pd.banks[k]?.length ?? 0) > 0);
});
/** 当天测试总题数：各库词数 × 该库每题题型数 */
const planTestTotal = computed(() => {
  const pd = planDay.value;
  if (!pd) return 0;
  return planBankKeys.value.reduce(
    (s, k) => s + (pd.banks[k]?.length ?? 0) * planBankDims(k).length,
    0,
  );
});
const planBreakdown = computed(() => {
  const pd = planDay.value;
  if (!pd) return "";
  return planBankKeys.value
    .map((k) => ({ label: bankMeta.value[k]?.short || k, n: pd.banks[k]?.length ?? 0 }))
    .filter((x) => x.n > 0)
    .map((x) => `${x.label} ${x.n}`)
    .join(" · ");
});

function resolvePlanDay(): number {
  const n = planLength.value;
  if (!n) return 1;
  const q = Number(route.query.day ?? 0);
  if (Number.isInteger(q) && q >= 1 && q <= n) return q;
  const done = new Set(learning.data.plan.days_done);
  for (let d = 1; d <= n; d++) {
    if (!done.has(String(d))) return d;
  }
  return n;
}

void loadBanks().then((r) => {
  banks.value = r.banks;
  bankMeta.value = r.bankMeta;
  const keys = availableBankKeys(r.banks, r.bankMeta, auth.exam);
  if (!bank.value || !keys.includes(bank.value)) bank.value = (keys[0] as BankKey) ?? "";
  banksReady.value = true;
  // 计划测试按库恢复/生成；自由测验恢复单轮
  if (planMode.value) startPlanTest();
  else void tryRestoreFreeSession();
});
const count = ref(10);
const mistakeFirst = ref(true);
/** 随机学习：用户勾选的考核方式 */
const selectedDims = ref<QuizDim[]>([]);

interface BankTestState {
  round: QuizQuestion[];
  results: Array<boolean | null>;
  correctCount: number;
  wrongWords: PlanWord[];
  finished: boolean;
}

const round = ref<QuizQuestion[]>([]);
/** 本轮所属模式：与当前 URL/计划状态解耦，避免同步中途改计划污染已保存轮次 */
const roundMode = ref<"plan" | "free">("free");
/** 计划勾选「无声」：测验隐藏所有播放按钮，也不自动朗读 */
const audioOff = computed(() => roundMode.value === "plan" && !!learning.data.plan.word_silent);
/** 计划测试：每个词库一份独立题组/进度 */
const planStates = ref<Record<string, BankTestState>>({});
const activeBank = ref<BankKey>("");
const qIndex = ref(0);
const answered = ref(false);
const lastCorrect = ref(false);
const picked = ref("");
const typed = ref("");
/** 动变默写：两个空分别保存 */
const typedPast = ref("");
const typedPp = ref("");
const finished = ref(false);
const correctCount = ref(0);
/** 每题结果：true 对 / false 错 / null 未答——驱动顶部分段进度 */
const results = ref<Array<boolean | null>>([]);
const wrongWords = ref<PlanWord[]>([]);
/** 错题复习：本库或当天全天；复习轮不写计划会话/计划状态 */
type ReviewKind = "bank" | "day";
interface ReviewGroup { bank: BankKey; words: PlanWord[] }
const reviewKind = ref<ReviewKind | null>(null);
const reviewGroups = ref<ReviewGroup[]>([]);
const reviewPass = ref(0);
const inReview = computed(() => reviewKind.value !== null);
let planStarted = false;
let startedDay = 0;
let startedAt = -1;
let freeRestoreTried = false;

const q = computed(() => round.value[qIndex.value] ?? null);
const isLast = computed(() => qIndex.value >= round.value.length - 1);

/** 答题轮次进行中：隐藏布局层面包屑与页签，只留本页退出与进度 */
const testActive = computed(() => round.value.length > 0 && !finished.value);
useImmersive(testActive);
/** 退出目标：计划测试回计划页，随机学习回词库 */
const exitTo = computed(() => (roundMode.value === "plan" ? "/english/words/plan" : "/english/words/browse"));

/** 当天所有有词的词库都完成测试（复习轮不参与，保证结算显示复习本轮） */
const allBanksDone = computed(() => !inReview.value && allPlanBanksFinished());

/** 计划模式下是否每个词库都已完成（答完最后一题就算，不必等点了「看结果」） */
function allPlanBanksFinished(): boolean {
  return roundMode.value === "plan" && planDayAllDone(planStates.value, planKeys.value);
}

/** 测试页顶部四库导航：每库已答/总数与完成状态 */
const planBankNav = computed(() =>
  planKeys.value.map((k) => {
    const st = planStates.value[k];
    const total = st?.round.length ?? (planDay.value?.banks[k]?.length ?? 0) * planBankDims(k).length;
    const done = st ? st.results.filter((r) => r !== null).length : 0;
    return { key: k, label: bankMeta.value[k]?.short || k, done, total, finished: Boolean(st?.finished) };
  }),
);

/** 是否还有未完成的词库（决定是否显示「下一个词库」） */
const hasNextBank = computed(() => planKeys.value.some((k) => !planStates.value[k]?.finished));
const activeBankLabel = computed(() => bankMeta.value[activeBank.value]?.short || activeBank.value);

/** 四库全完成时的总结果 */
const overallResult = computed(() => {
  let total = 0;
  let correct = 0;
  const wrong = new Map<string, PlanWord>();
  for (const k of planKeys.value) {
    const st = planStates.value[k];
    if (!st) continue;
    total += st.round.length;
    correct += st.correctCount;
    for (const w of st.wrongWords) wrong.set(w.id, w);
  }
  return { total, correct, wrong: [...wrong.values()] };
});

const resultTotal = computed(() => (allBanksDone.value ? overallResult.value.total : round.value.length));
const resultCorrect = computed(() => (allBanksDone.value ? overallResult.value.correct : correctCount.value));
const resultWrongWords = computed(() => (allBanksDone.value ? overallResult.value.wrong : wrongWords.value));
const resultRate = computed(() =>
  resultTotal.value ? Math.round((resultCorrect.value / resultTotal.value) * 100) : 0,
);
const rate = computed(() => resultRate.value);
const rateCopy = computed(() =>
  rate.value === 100 ? "全对，很稳" : rate.value >= 80 ? "不错，再巩固一轮" : "错的几个再来一次就好",
);

/** 当天各库测验错词总数（复习入口用；同一词只算一次） */
const dayWrongCount = computed(() => {
  const ids = new Set<string>();
  for (const k of planKeys.value) {
    for (const w of planStates.value[k]?.wrongWords ?? []) ids.add(w.id);
  }
  return ids.size;
});
/** 复习条上的范围说明 */
const reviewBreakdown = computed(() =>
  reviewKind.value === "day" ? "当天错题" : `${activeBankLabel.value} 错题`,
);

const dueInBank = computed(() => {
  const ids = new Set(learning.dueMistakes);
  return (banks.value[bank.value] ?? []).filter((w) => ids.has(w.id));
});

const segStates = computed(() =>
  round.value.map((_, i) => {
    const r = results.value[i];
    if (r === true) return "ok";
    if (r === false) return "bad";
    return i === qIndex.value ? "now" : "todo";
  }),
);

/** 当前词是否同义替换词（考短语配对） */
const qIsSyn = computed(() => Boolean(q.value && isSynonymWord(q.value.word)));

/** 当前题是否为动变题（不规则动词：原型 → 过去式 / 过去分词） */
const qIsIrregular = computed(() => Boolean(q.value && isIrregularWord(q.value.word)));

/** 默写两个空各自是否正确（答完后标红用） */
const pastOk = computed(() =>
  Boolean(q.value?.blanks && checkVariant(typedPast.value, q.value.blanks[0])),
);
const ppOk = computed(() =>
  Boolean(q.value?.blanks && checkVariant(typedPp.value, q.value.blanks[1])),
);

/** 同义配对显示：原短语 / 同义短语（英英对照，反馈区用） */
const synEn = computed(() => (q.value ? stemOf(q.value.word, "w2m") : ""));
const synAlt = computed(() => (q.value ? stemOf(q.value.word, "m2w") : ""));

/** 题干：同义库 w2m=原短语、m2w=同义短语；普通库 w2m=en、m2w=cn */
const qStem = computed(() => {
  if (!q.value) return "";
  return stemOf(q.value.word, q.value.dim);
});

/** 维度标签：同义库显示「选同义短语 / 看同义选短语」 */
const dimLabel = computed(() => {
  if (!q.value) return "";
  if (qIsSyn.value && (q.value.dim === "w2m" || q.value.dim === "m2w")) {
    return SYN_DIM_LABEL[q.value.dim];
  }
  return DIM_LABEL[q.value.dim];
});

/** 维度提示：告诉孩子这一步要做什么，不用猜 */
const tip = computed(() => {
  if (!q.value) return "";
  if (qIsIrregular.value) {
    return q.value.dim === "choice" ? "选择正确的过去式和过去分词" : "写出过去式和过去分词";
  }
  if (q.value.dim === "spell") return "根据中文拼出单词";
  if (qIsSyn.value) return q.value.dim === "w2m" ? "选它的同义说法" : "选对应的原短语";
  if (q.value.dim === "w2m") return "选它的意思";
  return "选对应的英文";
});

/** 长词自适应：词库里有 100+ 字符的释义，固定字号必溢出 */
const wordStyle = computed(() => {
  if (!q.value) return {};
  const text = qStem.value;
  const n = (text ?? "").length;
  const isCn = q.value.dim === "m2w" && !qIsSyn.value;
  const size = isCn
    ? n <= 8 ? 30 : n <= 14 ? 26 : n <= 24 ? 22 : 19
    : n <= 12 ? 42 : n <= 20 ? 34 : n <= 30 ? 28 : 23;
  return { fontSize: `${size}px` };
});

function optClass(opt: string): Record<string, boolean> {
  if (!answered.value) return {};
  const isAnswer = opt === q.value?.answer;
  return {
    right: isAnswer,
    wrong: !isAnswer && opt === picked.value,
    dimmed: !isAnswer && opt !== picked.value,
  };
}

function currentDay(): number {
  return activePlanDay.value || resolvePlanDay();
}

function currentScope(): string {
  const user = ownerName.value;
  if (!user) return "";
  if (roundMode.value === "plan") {
    return planScope(user, planUpdatedAt.value, currentDay(), activeBank.value);
  }
  return freeScope(user);
}

/** 当前轮次快照：每题答完即落盘，刷新后可回到第一道未答题 */
function saveSession(): void {
  // 复习轮是临时会话：不覆盖正常计划测试的续做
  if (inReview.value) return;
  const scope = currentScope();
  if (!scope || !round.value.length) return;
  saveQuizSession(scope, {
    mode: roundMode.value,
    plan_day: roundMode.value === "plan" ? currentDay() : 0,
    plan_length: planLength.value,
    plan_updated_at: planUpdatedAt.value,
    bank: roundMode.value === "plan" ? activeBank.value : bank.value,
    count: count.value,
    mistake_first: mistakeFirst.value,
    round: round.value,
    results: results.value,
    correct_count: correctCount.value,
    wrong_words: wrongWords.value,
  });
}

function clearCurrentSession(): void {
  const scope = currentScope();
  if (scope) clearQuizSession(scope);
}

function clearAllPlanSessions(): void {
  const user = ownerName.value;
  if (!user) return;
  for (const key of planKeys.value) {
    clearQuizSession(planScope(user, planUpdatedAt.value, currentDay(), key));
  }
}

function buildBankState(key: string): BankTestState {
  const words = planDay.value?.banks[key] ?? [];
  const round = words.length
    ? makeTestRound(
      banks.value[key] ?? words,
      words,
      planBankDims(key),
      seedFrom(planUpdatedAt.value, currentDay(), key),
    )
    : [];
  // 每题记住所属词库：错题复习/跨库结算时按本库题型重欠
  round.forEach((question) => { question.bank = key; });
  return {
    round,
    results: new Array(round.length).fill(null),
    correctCount: 0,
    wrongWords: [],
    finished: round.length === 0,
  };
}

function restoreBankState(key: string): BankTestState | null {
  const user = ownerName.value;
  if (!user) return null;
  const scope = planScope(user, planUpdatedAt.value, currentDay(), key);
  const saved = loadQuizSession(scope);
  if (!saved) return null;
  const matched = sessionMatches(saved, {
    mode: "plan",
    planLength: planLength.value,
    planUpdatedAt: planUpdatedAt.value,
    planDay: currentDay(),
    bank: key,
  });
  if (!matched) {
    clearQuizSession(scope);
    return null;
  }
  return {
    round: saved.round,
    results: saved.results,
    correctCount: saved.correct_count,
    wrongWords: saved.wrong_words,
    finished: resumePosition(saved).finished,
  };
}

/** 把当前词库视图写回 planStates（切库/落盘前调用） */
function saveActiveBankState(): void {
  // 复习轮不属于计划测试，不能写回各库题组/进度
  if (inReview.value) return;
  if (roundMode.value !== "plan" || !activeBank.value) return;
  const st = planStates.value[activeBank.value];
  if (!st) return;
  st.round = round.value;
  st.results = results.value;
  st.correctCount = correctCount.value;
  st.wrongWords = wrongWords.value;
  // 最后一题已答但还没点「看结果」也算本库完成，避免切库后卡住当天打勾
  st.finished = finished.value || (results.value.length > 0 && results.value.every((r) => r !== null));
}

function applyBankState(key: string): void {
  const st = planStates.value[key];
  if (!st) return;
  activeBank.value = key;
  bank.value = key;
  round.value = st.round;
  results.value = st.results;
  correctCount.value = st.correctCount;
  wrongWords.value = st.wrongWords;
  answered.value = false;
  picked.value = "";
  typed.value = "";
  typedPast.value = "";
  typedPp.value = "";
  const pos = resumePosition(st);
  qIndex.value = pos.index;
  finished.value = st.finished || pos.finished;
  st.finished = finished.value;
  if (!finished.value) playIfW2M();
}

function switchBank(key: string): void {
  if (inReview.value) return;
  if (!planStates.value[key] || key === activeBank.value) return;
  saveActiveBankState();
  saveSession();
  maybeMarkPlanDone();
  applyBankState(key);
}

/**
 * 计划测试：按词库恢复/生成独立题组，默认选中 URL 指定库或第一个未完成库。
 * 题目由 plan_updated_at + 天 + 词库 作种子确定性生成。
 */
function startPlanTest(dayArg?: number): void {
  // 换天/重建计划时退出任何进行中的复习轮
  reviewKind.value = null;
  reviewGroups.value = [];
  reviewPass.value = 0;
  const day = dayArg ?? resolvePlanDay();
  activePlanDay.value = day;
  const pd = planDays.value[day - 1];
  if (!pd) return;
  roundMode.value = "plan";
  planStarted = true;
  startedDay = day;
  startedAt = planUpdatedAt.value;
  if (ownerName.value) pruneQuizSessions(ownerName.value, planUpdatedAt.value);
  const keys = planBankKeys.value.filter((k) => (pd.banks[k]?.length ?? 0) > 0);
  if (!keys.length) return;
  const states: Record<string, BankTestState> = {};
  for (const key of keys) states[key] = restoreBankState(key) ?? buildBankState(key);
  planStates.value = states;
  const requested = String(route.query.bank ?? "");
  const firstOpen = keys.find((k) => !states[k].finished) ?? keys[0];
  applyBankState(keys.includes(requested) ? requested : firstOpen);
  maybeMarkPlanDone(); // 上次已全部答完但没来得及打勾（如直接关页面）
}

/** 四库测试全部完成：打勾一次并清掉当天会话。幂等，可在任何收尾时机重复调用。 */
function markPlanAllDone(): void {
  const day = activePlanDay.value || planDayNo.value;
  if (day >= 1) learning.markPlanDayDone(day);
  clearAllPlanSessions();
}

/** 各库都答完就打卡：答完最后一题、切库、离开页面、重新进入都走这里 */
function maybeMarkPlanDone(): void {
  if (inReview.value) return;
  if (allPlanBanksFinished()) markPlanAllDone();
}

/**
 * 进入错题复习轮：只给错词按各自词库的题型重新出题。
 * 复习轮不写计划会话/planStates，也不改变测验完成与星级。
 */
function startReview(kind: ReviewKind, groups: ReviewGroup[], pass = 0): boolean {
  const cleaned = groups
    .map((g) => ({ bank: g.bank, words: [...g.words] }))
    .filter((g) => g.words.length > 0);
  const built: QuizQuestion[] = [];
  let firstBank: BankKey = "";
  for (const g of cleaned) {
    try {
      const qs = makeBankReviewRound(
        banks.value[g.bank] ?? g.words,
        g.bank,
        g.words,
        planBankDims(g.bank),
        seedFrom(planUpdatedAt.value, currentDay(), g.bank, "review", pass),
      );
      if (!qs.length) continue;
      built.push(...qs);
      if (!firstBank) firstBank = g.bank;
    } catch {
      /* 词库太小等：跳过该组，不打断其他词库的复习 */
    }
  }
  if (!built.length) {
    message.warning("没有可复习的错题");
    return false;
  }
  reviewKind.value = kind;
  reviewGroups.value = cleaned;
  reviewPass.value = pass;
  activeBank.value = firstBank;
  round.value = built;
  results.value = new Array(built.length).fill(null);
  correctCount.value = 0;
  wrongWords.value = [];
  qIndex.value = 0;
  answered.value = false;
  picked.value = "";
  typed.value = "";
  typedPast.value = "";
  typedPp.value = "";
  finished.value = false;
  playIfW2M();
  return true;
}

function startBankReview(key: BankKey, wrong: PlanWord[]): void {
  startReview("bank", [{ bank: key, words: wrong }]);
}

function startDayReview(): void {
  const groups = planKeys.value
    .map((k) => ({ bank: k, words: [...(planStates.value[k]?.wrongWords ?? [])] }))
    .filter((g) => g.words.length > 0);
  startReview("day", groups);
}

/** 再复习一遍：只考本轮剩余的错词，换一个种子避免顺序完全相同 */
function retryReview(): void {
  if (!inReview.value || !wrongWords.value.length) return;
  const remaining = [...wrongWords.value];
  if (reviewKind.value === "bank") {
    const key = reviewGroups.value[0]?.bank ?? activeBank.value;
    if (key) startReview("bank", [{ bank: key, words: remaining }], reviewPass.value + 1);
    return;
  }
  const wrongIds = new Set(remaining.map((w) => w.id));
  const byBank = new Map<BankKey, PlanWord[]>();
  for (const q of round.value) {
    if (!wrongIds.has(q.word.id)) continue;
    const key = q.bank ?? activeBank.value;
    if (!key) continue;
    const list = byBank.get(key) ?? [];
    if (!list.some((w) => w.id === q.word.id)) list.push(q.word);
    byBank.set(key, list);
  }
  const groups = [...byBank.entries()].map(([bank, words]) => ({ bank, words }));
  if (groups.length) startReview("day", groups, reviewPass.value + 1);
}

/** 退出复习，回到原来的单库/当天结算 */
function exitReview(): void {
  if (!inReview.value) return;
  reviewKind.value = null;
  reviewGroups.value = [];
  reviewPass.value = 0;
  const key = planKeys.value.includes(activeBank.value)
    ? activeBank.value
    : (planKeys.value[0] ?? "");
  if (key && planStates.value[key]) {
    applyBankState(key);
    return;
  }
  round.value = [];
  results.value = [];
  wrongWords.value = [];
  qIndex.value = 0;
  correctCount.value = 0;
  finished.value = true;
}

/** 自由测验（从词库页进入）：恢复单轮会话 */
function tryRestoreFreeSession(): void {
  if (planMode.value || freeRestoreTried || round.value.length || finished.value) return;
  const user = ownerName.value;
  if (!user) return; // 登录态未就绪：watch owner 再试
  freeRestoreTried = true;
  pruneQuizSessions(user, planUpdatedAt.value);
  const scope = freeScope(user);
  const saved = loadQuizSession(scope);
  if (!saved) return;
  if (!activeKeys.value.includes(saved.bank)) {
    clearQuizSession(scope);
    return;
  }
  const matched = sessionMatches(saved, {
    mode: "free",
    planLength: planLength.value,
    planUpdatedAt: planUpdatedAt.value,
    planDay: null,
    bank: String(route.query.bank ?? ""),
  });
  if (!matched) {
    clearQuizSession(scope);
    return;
  }
  roundMode.value = "free";
  bank.value = saved.bank as BankKey;
  round.value = saved.round;
  results.value = saved.results;
  correctCount.value = saved.correct_count;
  wrongWords.value = saved.wrong_words;
  count.value = saved.count || count.value;
  mistakeFirst.value = saved.mistake_first;
  answered.value = false;
  picked.value = "";
  typed.value = "";
  typedPast.value = "";
  typedPp.value = "";
  const pos = resumePosition(saved);
  qIndex.value = pos.index;
  finished.value = pos.finished;
  if (pos.finished) clearQuizSession(scope);
  else playIfW2M();
}

function start(): void {
  roundMode.value = "free";
  clearCurrentSession();
  freeRestoreTried = true;
  const list = banks.value[bank.value] ?? [];
  if (list.length < 4 || !selectedDims.value.length) return;
  let pickedList: PlanWord[] | undefined;
  if (mistakeFirst.value && dueInBank.value.length) {
    pickedList = [...dueInBank.value, ...list.filter((w) => !idsOf(dueInBank.value).has(w.id))];
  }
  round.value = makeRound(list, count.value, [...selectedDims.value], pickedList);
  results.value = new Array(round.value.length).fill(null);
  wrongWords.value = [];
  qIndex.value = 0;
  correctCount.value = 0;
  answered.value = false;
  picked.value = "";
  finished.value = false;
  typed.value = "";
  typedPast.value = "";
  typedPp.value = "";
  playIfW2M();
  saveSession();
}

function idsOf(ws: PlanWord[]): Set<string> {
  return new Set(ws.map((w) => w.id));
}

function toggleDim(dim: QuizDim, checked: boolean): void {
  if (checked) {
    if (!selectedDims.value.includes(dim)) selectedDims.value = [...selectedDims.value, dim];
  } else {
    selectedDims.value = selectedDims.value.filter((d) => d !== dim);
  }
}

/** 判分后的公共记账：掌握度、错题本、分段进度与续做落盘 */
function finishAnswer(correct: boolean, pickedText: string): void {
  if (!q.value) return;
  answered.value = true;
  picked.value = pickedText;
  lastCorrect.value = correct;
  const wordId = q.value.word.id;
  if (correct) {
    correctCount.value += 1;
    learning.recordRight(wordId, q.value.dim); // 错题本划维度（不在错题本时无副作用）
    learning.recordMastery(wordId, [q.value.dim]);
  } else {
    // 计划测试/错题复习按该题所属库实际考的维度重欠（必默 3 维，其他库 2 维），
    // 避免非必默库永远欠一个不会考的「拼写」维度。
    const dims = q.value.bank
      ? planBankDims(q.value.bank)
      : roundMode.value === "plan"
        ? planBankDims(activeBank.value)
        : ALL_DIMS.value;
    learning.recordWrong(wordId, [...dims]); // 答错全维度重欠 + 回 1 天间隔
    if (!wrongWords.value.some((w) => w.id === wordId)) wrongWords.value.push(q.value.word);
  }
  results.value[qIndex.value] = correct;
  saveActiveBankState();
  saveSession(); // 每题保存：刷新后从下一道未答题继续
  // 最后一题答完即打卡，不依赖「看结果」；用户可能答完就退出/刷新
  maybeMarkPlanDone();
}

function submit(ans: string): void {
  if (!q.value || answered.value) return;
  finishAnswer(checkAnswer(ans, q.value.answer), ans);
}

/** 动变默写：两个空都命中任一可接受写法才算对 */
function submitVerb(): void {
  if (!q.value || answered.value || !q.value.blanks) return;
  if (!typedPast.value.trim() || !typedPp.value.trim()) return;
  const correct = pastOk.value && ppOk.value;
  finishAnswer(correct, `${typedPast.value.trim()} / ${typedPp.value.trim()}`);
}

/** 默写第一空回车：第二空没填先跳过去，否则直接提交 */
function onVerbPastEnter(): void {
  if (!typedPp.value.trim()) {
    verbPpEl.value?.focus();
    return;
  }
  submitVerb();
}

/** 防连点：答完 300ms 内不响应下一题，避免一下跳过两题 */
let lastNext = 0;
function next(): void {
  const now = Date.now();
  if (now - lastNext < 300) return;
  lastNext = now;
  if (isLast.value) {
    finished.value = true;
    if (roundMode.value === "plan") {
      saveActiveBankState();
      saveSession();
      maybeMarkPlanDone(); // 各库全部完成才打勾
    } else {
      clearCurrentSession();
    }
    return;
  }
  qIndex.value += 1;
  answered.value = false;
  picked.value = "";
  typed.value = "";
  typedPast.value = "";
  typedPp.value = "";
  saveActiveBankState();
  saveSession();
  playIfW2M();
}

function restartBank(): void {
  if (!activeBank.value) return;
  clearCurrentSession();
  planStates.value[activeBank.value] = buildBankState(activeBank.value);
  applyBankState(activeBank.value);
}

function restartDay(): void {
  clearAllPlanSessions();
  startPlanTest(activePlanDay.value || undefined);
}

function nextUnfinishedBank(): void {
  saveActiveBankState();
  saveSession();
  const key = planKeys.value.find((k) => !planStates.value[k]?.finished);
  if (key) applyBankState(key);
  else maybeMarkPlanDone();
}

function restart(): void {
  if (inReview.value) {
    retryReview();
    return;
  }
  if (roundMode.value === "plan") {
    if (allBanksDone.value) restartDay();
    else restartBank();
    return;
  }
  clearCurrentSession();
  freeRestoreTried = true;
  round.value = [];
  results.value = [];
  wrongWords.value = [];
  qIndex.value = 0;
  correctCount.value = 0;
  answered.value = false;
  picked.value = "";
  typed.value = "";
  typedPast.value = "";
  typedPp.value = "";
  finished.value = false;
}

// 登录/同步晚于页面挂载、或计划/词库到位后再开始；计划按库恢复，自由测验恢复单轮
watch([planLength, banksReady, planUpdatedAt, () => route.query.day, () => route.query.bank], () => {
  if (!banksReady.value) return;
  if (planMode.value) {
    // 换天 / 计划重建时重建题组；同一天同一计划不重复生成
    const day = resolvePlanDay();
    if (!planStarted || startedDay !== day || startedAt !== planUpdatedAt.value) startPlanTest();
  } else {
    // 从计划测试切到自由测验（同组件 query 变化）：清掉计划轮次，避免显示旧题组
    if (roundMode.value === "plan") {
      planStates.value = {};
      round.value = [];
      results.value = [];
      wrongWords.value = [];
      qIndex.value = 0;
      correctCount.value = 0;
      answered.value = false;
      picked.value = "";
      typed.value = "";
      typedPast.value = "";
      typedPp.value = "";
      finished.value = false;
      roundMode.value = "free";
      planStarted = false;
    }
    tryRestoreFreeSession();
  }
});
watch(() => ownerName.value, () => {
  if (!banksReady.value) return;
  if (planMode.value && !planStarted) startPlanTest();
  else tryRestoreFreeSession();
});

function playIfW2M(): void {
  // 朗读规则红线：仅看词选义（w2m）答题前自动播放发音；计划选「无声」时完全不发声
  if (audioOff.value) return;
  if (q.value?.dim === "w2m") playAudio(q.value.word);
}

function playAudio(word: PlanWord): void {
  // 浏览器朗读；点击内同步调用，iOS Safari 才会发声（P0-5）
  playWordAudio(word.en);
}

/** 题面上的发音按钮：普通词读目标英文词；同义配对读当前题面上的英文短语 */
function questionAudioText(): string {
  const w = q.value?.word;
  if (!w) return "";
  return isSynonymWord(w) ? qStem.value : stemOf(w, "w2m");
}

function playQuestionWord(): void {
  playWordAudio(questionAudioText());
}

function playExample(word: PlanWord): void {
  const text = englishOnly(String(word.example ?? ""));
  if (text) say(text);
}

/** 键盘：数字键选选项，Enter 提交 / 已作答后下一题（由全局快捷键面板分发） */
const keyboard = registerQuizShortcuts({
  active: () => !!q.value && !finished.value,
  kind: () => (q.value && isWriteDim(q.value.dim) ? "blank" : "choice"),
  choiceCount: () => (q.value && isWriteDim(q.value.dim) ? 0 : q.value?.options.length ?? 0),
  select: (index) => {
    const opt = q.value?.options[index];
    if (opt) submit(opt);
  },
  submit: () => {
    if (!q.value) return;
    if (q.value.dim === "spell" && typed.value.trim()) submit(typed.value);
    else if (qIsIrregular.value && q.value.dim === "write") submitVerb();
  },
  answered: () => answered.value,
  next: () => next(),
});

/** 拼写 / 默写题在桌面端自动聚焦输入框，进入下一题即可直接敲键盘 */
const spellEl = ref<HTMLInputElement | null>(null);
const verbPastEl = ref<HTMLInputElement | null>(null);
const verbPpEl = ref<HTMLInputElement | null>(null);
watch(
  [() => q.value?.dim, () => q.value?.word.id, answered, qIndex],
  () => {
    if (answered.value) return;
    // 在 nextTick 里再读 ref，避免拿上一题已卸载的输入框
    const kind = q.value?.dim === "spell"
      ? "spell"
      : qIsIrregular.value && q.value?.dim === "write"
        ? "verb"
        : null;
    if (!kind) return;
    if (typeof window.matchMedia !== "function" || !window.matchMedia("(pointer: fine)").matches) return;
    void nextTick(() => {
      const el = kind === "spell" ? spellEl.value : verbPastEl.value;
      el?.focus();
    });
  },
  { immediate: true },
);
onUnmounted(() => {
  keyboard();
  // 计划测试：退出前再确认一次当天是否已全部答完，避免只差一个收尾点击就没打勾
  if (roundMode.value === "plan") {
    saveActiveBankState();
    maybeMarkPlanDone();
  }
  // 随机学习中途退出 = 放弃本轮：清掉续做会话，重进回到开局设置（可重新选题库/题型/题量）。
  // 学习成果已由 learning store 每题落盘，这里丢的只是「本轮走到哪」。
  // 计划测试不受影响：按库续做是有意设计。
  if (roundMode.value === "free" && round.value.length && !finished.value) clearCurrentSession();
});

/** 本次要考的维度：按词库声明的题型（动变为选择/默写；KET 不考拼写） */
const ALL_DIMS = computed<QuizDim[]>(() =>
  testDimsForBank(bank.value, bankMeta.value[bank.value]?.dims),
);

/** 随机学习可选的考核方式：按该词库允许的维度展示（顺序固定） */
const DIM_ORDER: QuizDim[] = ["spell", "w2m", "m2w", "choice", "write"];
/** 当前词库是否为同义替换库（整库都是成对短语），题型标签改用英英配对说法 */
const bankIsSyn = computed(() => isSynonymBank(String(bank.value)));
const dimOptions = computed<QuizDim[]>(() => {
  const allowed = new Set(ALL_DIMS.value);
  return DIM_ORDER.filter((d) => allowed.has(d));
});
watch(
  dimOptions,
  (opts) => {
    const kept = selectedDims.value.filter((d) => opts.includes(d));
    selectedDims.value = kept.length ? kept : [...opts];
  },
  { immediate: true },
);
</script>

<style scoped>
.page { width: 100%; }

/* ---------- 计划模式 ---------- */
.planbar {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  padding: 10px 14px; margin-bottom: 12px;
  background: var(--c-primary-soft); border: 1px solid #cfeadd;
  border-radius: var(--r-btn); color: var(--c-text-2); font-size: 13px;
}
.planbar b { color: var(--c-primary-strong); font-size: 14px; }
.planbar-total { margin-left: auto; color: var(--c-primary-strong); font-weight: 700; }
.planloading { padding: 18px; text-align: center; color: var(--c-text-2); }

/* 四库测试导航 */
.banknav {
  display: flex; gap: 8px; flex-wrap: wrap;
  margin-bottom: 14px;
}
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
.bankchip.done .bdone {
  display: inline-flex; align-items: center; justify-content: center;
  width: 17px; height: 17px; border-radius: 50%;
  background: var(--c-primary); color: #fff;
  font-size: 11px; font-weight: 800;
}
.bankchip:focus-visible { outline: 2px solid var(--c-primary); outline-offset: 2px; }

/* ---------- 开局 ---------- */
.chead { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.chead h2 { margin: 0; font-size: 15px; font-weight: 800; color: var(--c-text); }
.setrow { display: flex; gap: 14px; align-items: center; margin-bottom: 16px; flex-wrap: wrap; }
.lbl {
  font-size: 12.5px; color: var(--c-text-3); font-weight: 700;
  min-width: 34px; letter-spacing: 0.04em;
}
.startrow { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; margin-top: 4px; }
.hint { font-size: 12.5px; color: var(--c-text-2); line-height: 1.6; }

/* ---------- 顶部分段进度 ---------- */
.qhead { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
.quizbar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 2px; }
.quizbar-tip { font-size: 12.5px; color: var(--c-text-3); }
.segs { display: flex; gap: 4px; flex: 1; min-width: 0; }
.segs.dense { gap: 2px; }
.seg {
  flex: 1 1 0;
  height: 6px;
  border-radius: 999px;
  background: var(--c-line);
  transition: background var(--dur-2) var(--ease-out), transform var(--dur-2) var(--ease-out);
}
.seg.ok { background: var(--c-primary); }
.seg.bad { background: #e5a13c; }
/* 当前题用流动的浅绿，与「已完成」的实色区分开 */
.seg.now {
  background: linear-gradient(90deg, #86efac 0%, #d9f7e5 50%, #86efac 100%);
  background-size: 220% 100%;
  animation: segflow 1.8s linear infinite;
  box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.1);
}
@keyframes segflow {
  from { background-position: 120% 0; }
  to { background-position: -120% 0; }
}
.cnt {
  display: inline-flex; align-items: baseline; gap: 1px;
  flex: none; letter-spacing: 0.01em;
}
.cnt b { font-size: 15px; font-weight: 800; color: var(--c-text); }
.cnt i { font-style: normal; font-size: 12.5px; font-weight: 600; color: var(--c-text-3); }

/* ---------- 题卡 ---------- */
.qcard {
  background: var(--c-card);
  border: 1px solid var(--c-line);
  border-radius: var(--r-card);
  box-shadow: var(--shadow-1);
  padding: 20px 22px 22px;
}
.qtop { display: flex; align-items: center; gap: 10px; }
.qnext { margin-left: auto; flex: none; }
.dim {
  font-size: 11.5px; font-weight: 700; letter-spacing: 0.04em;
  color: var(--c-primary-strong);
  background: var(--c-primary-soft);
  padding: 3px 9px; border-radius: var(--r-pill);
}
.tip { font-size: 12px; color: var(--c-text-3); }

.stem { text-align: center; padding: 26px 4px 24px; }
.word {
  margin: 0;
  font-family: var(--font-word);
  font-weight: 800;
  line-height: 1.28;
  letter-spacing: 0.2px;
  color: var(--c-text);
  word-break: break-word;
  overflow-wrap: anywhere;
}
.word.cn { font-family: var(--font-base); }
.phon {
  margin: 8px 0 0;
  font-size: 14px;
  color: var(--c-text-3);
  font-family: var(--font-en);
  letter-spacing: 0.02em;
}
.stem-say {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 14px;
  padding: 6px 14px;
  border: 1px solid color-mix(in srgb, var(--c-primary) 28%, transparent);
  border-radius: var(--r-pill);
  background: var(--c-primary-soft);
  color: var(--c-primary-strong);
  font: inherit;
  font-size: 12.5px;
  font-weight: 700;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}
.stem-say:hover { background: color-mix(in srgb, var(--c-primary) 14%, transparent); }
.stem-say:active { transform: scale(0.96); }
.stem-say:focus-visible { outline: 2px solid var(--c-primary); outline-offset: 2px; }

/* ---------- 拼写 ---------- */
.spellrow {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  max-width: 560px;
  margin: 0 auto;
}
.spellinput {
  width: 100%;
  min-width: 0;
  padding: 6px 14px 10px;
  border: 0;
  border-bottom: 2px solid var(--c-line);
  border-radius: 0;
  background: transparent;
  appearance: none;
  -webkit-appearance: none;
  color: var(--c-text);
  font-family: var(--font-en);
  font-size: clamp(28px, 7vw, 40px);
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: 0.06em;
  text-align: center;
  outline: none;
  transition: border-color var(--dur-2) var(--ease-out);
}
.spellinput::placeholder {
  font-size: 14px;
  font-weight: 400;
  letter-spacing: normal;
  color: var(--c-text-3);
}
.spellinput:focus { border-bottom-color: var(--c-primary); }
.spellinput:disabled { opacity: 1; -webkit-text-fill-color: var(--c-text); }
.spellinput.error {
  border-bottom-color: #d92d20;
  color: #b42318;
  -webkit-text-fill-color: #b42318;
}

/* ---------- 动变默写（两个空） ---------- */
.verbcn {
  margin: 8px 0 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--c-text-2);
  line-height: 1.5;
}
.verbrow {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: center;
  gap: 16px 22px;
  max-width: 760px;
  margin: 0 auto;
}
.verbfield {
  display: flex;
  flex: 1 1 220px;
  min-width: 0;
  flex-direction: column;
  gap: 6px;
}
.verblbl {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--c-text-3);
  text-align: center;
}
.verbinput {
  font-size: clamp(22px, 5vw, 32px);
  letter-spacing: 0.03em;
}

/* ---------- 选项 ---------- */
.opts { display: grid; gap: 10px; }
.opt {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 58px;
  padding: 13px 44px 13px 16px;
  border: 1.5px solid var(--c-line);
  border-radius: var(--r-btn);
  background: #fff;
  cursor: pointer;
  text-align: left;
  transition: border-color var(--dur-2) var(--ease-out),
    background var(--dur-2) var(--ease-out),
    transform var(--dur-1) var(--ease-out),
    box-shadow var(--dur-2) var(--ease-out);
}
.opt:hover:not(:disabled) {
  border-color: #a9dcc0;
  background: #fbfefc;
  box-shadow: var(--shadow-1);
}
.opt:active:not(:disabled) { transform: scale(0.994); }

.otxt {
  font-size: 16px;
  line-height: 1.5;
  color: var(--c-text);
  word-break: break-word;
  overflow-wrap: anywhere;
}
/* 选项序号只在有鼠标的设备上出现：触屏上纯噪音 */
.okbd {
  display: none;
  flex: none;
  width: 21px; height: 21px;
  border-radius: 6px;
  background: #f1f6f3;
  color: var(--c-text-3);
  font-size: 11px; font-weight: 700;
  align-items: center; justify-content: center;
  font-variant-numeric: tabular-nums;
}
@media (hover: hover) and (pointer: fine) {
  .okbd { display: inline-flex; }
}
.omark {
  position: absolute;
  right: 14px; top: 50%;
  transform: translateY(-50%);
  width: 20px; height: 20px;
  display: flex; align-items: center; justify-content: center;
}
.omark svg { width: 18px; height: 18px; }

.opt.right {
  border-color: var(--c-primary);
  background: var(--c-primary-soft);
  color: var(--c-primary-strong);
  animation: pop var(--dur-2) var(--ease-spring) both;
}
.opt.right .otxt { color: #14532d; font-weight: 700; }
.opt.right .omark { color: var(--c-primary); }

.opt.wrong {
  border-color: #e8a13c;
  background: #fdf6ec;
  animation: shake 260ms var(--ease-out) both;
}
.opt.wrong .otxt { color: #8a5a13; }
.opt.wrong .omark { color: #d97706; }

.opt.dimmed { opacity: 0.52; }
.opt:disabled { cursor: default; }

@keyframes pop {
  0% { transform: scale(1); }
  55% { transform: scale(1.012); }
  100% { transform: scale(1); }
}
@keyframes shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-3px); }
  50% { transform: translateX(3px); }
  75% { transform: translateX(-1.5px); }
}

/* ---------- 反馈 ---------- */
.fb {
  margin-top: 16px;
  padding: 16px;
  border-radius: var(--r-sm);
  border: 1px solid transparent;
}
.fb.ok { background: #f2fbf6; border-color: #cdebd9; }
.fb.bad { background: #fffaf3; border-color: #f3e0c4; }

.fbhead { display: flex; gap: 10px; align-items: flex-start; }
.fbicon {
  flex: none;
  width: 22px; height: 22px;
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  margin-top: 1px;
}
.fb.ok .fbicon { background: var(--c-primary); color: #fff; }
.fb.bad .fbicon { background: #e8a13c; color: #fff; }
.fbicon svg { width: 14px; height: 14px; }

.fbtxt { min-width: 0; }
.fbtitle { margin: 0; font-size: 15px; font-weight: 800; letter-spacing: 0.02em; }
.fb.ok .fbtitle { color: #14532d; }
.fb.bad .fbtitle { color: #7c4a0b; }
.fbsub { margin: 2px 0 0; font-size: 12.5px; color: var(--c-text-2); line-height: 1.5; }

.fbans {
  margin: 12px 0 0;
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 15px;
}
.fbans b { font-family: var(--font-word); font-size: 18px; color: var(--c-text); }
.fbans .ph { font-size: 12.5px; color: var(--c-text-3); font-family: var(--font-en); }
.fbans .pos { font-size: 12px; color: var(--c-accent); font-weight: 600; }
.fbans .cn { color: var(--c-text-2); }
.alt-line { margin-top: 6px; }
.alt-line b { font-size: 15.5px; color: var(--c-primary-strong); }
.alt-arrow { color: var(--c-text-3); font-weight: 700; }
.fbtyped { margin: 8px 0 0; font-size: 13px; color: var(--c-text-2); }
.fbtyped s { color: #b42318; opacity: 0.85; }
.fbverb {
  margin: 8px 0 0;
  display: flex;
  gap: 18px;
  flex-wrap: wrap;
  font-size: 14px;
  color: var(--c-text-2);
}
.fbverb b { font-family: var(--font-word); font-size: 15px; color: var(--c-text); }
.fbex {
  margin: 8px 0 0;
  font-size: 13px;
  line-height: 1.65;
  color: var(--c-text-2);
  font-family: var(--font-en);
}
.fbactions { display: flex; gap: 10px; margin-top: 14px; flex-wrap: wrap; }
.fbactions :deep(.n-button) { flex: 1; min-width: 120px; }

.fb-enter-active { transition: opacity var(--dur-2) var(--ease-out), transform var(--dur-2) var(--ease-out); }
.fb-leave-active { transition: opacity 120ms var(--ease-out); }
.fb-enter-from { opacity: 0; transform: translateY(6px); }
.fb-leave-to { opacity: 0; }

/* ---------- 结算 ---------- */
.result {
  width: 100%;
  max-width: 620px;
  margin: 0 auto;
  background: var(--c-card);
  border: 1px solid var(--c-line);
  border-radius: var(--r-card);
  box-shadow: var(--shadow-1);
  padding: 30px 24px 22px;
  text-align: center;
  animation: rin var(--dur-3) var(--ease-out) both;
}
.reye {
  margin: 0 0 4px;
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: var(--c-primary-strong);
}
.rbig {
  margin: 0;
  font-size: 54px;
  font-weight: 800;
  line-height: 1.1;
  letter-spacing: -0.02em;
  color: var(--c-text);
}
.rbig i {
  font-style: normal;
  font-size: 20px;
  font-weight: 700;
  color: var(--c-text-3);
  margin-left: 2px;
}
.rsegs { margin: 18px 0 0; }
.rrate { margin: 12px 0 0; font-size: 13px; color: var(--c-text-2); }
.rrate b { color: var(--c-primary-strong); font-weight: 800; }
.dotsep { margin: 0 6px; color: var(--c-line-strong); }

.rwrong {
  margin: 20px 0 0;
  text-align: left;
  border-top: 1px dashed var(--c-line);
  padding-top: 14px;
}
.rtitle { margin: 0 0 10px; font-size: 12.5px; font-weight: 700; color: var(--c-text-2); }
.rwrong ul {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(158px, 1fr));
  gap: 7px;
}
.rwrong li {
  display: flex;
  align-items: baseline;
  gap: 7px;
  padding: 8px 10px;
  border-radius: var(--r-sm);
  background: #fffaf3;
  border: 1px solid #f4e4cd;
  font-size: 12.5px;
  min-width: 0;
}
.rwrong li b {
  font-family: var(--font-word);
  font-size: 14px;
  color: var(--c-text);
  flex: none;
  max-width: 55%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rwrong li span {
  color: var(--c-text-2);
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ractions {
  display: flex;
  gap: 12px;
  justify-content: center;
  align-items: center;
  margin-top: 22px;
  flex-wrap: wrap;
}
.linkbtn {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--c-primary-strong);
  text-decoration: none;
  padding: 10px 14px;
  border-radius: var(--r-pill);
}
.linkbtn:hover { background: var(--c-primary-soft); }

@keyframes rin {
  from { opacity: 0; transform: translateY(8px) scale(0.99); }
  to { opacity: 1; transform: none; }
}

@media (max-width: 767px) {
  .qcard { padding: 16px 14px 18px; border-radius: 16px; }
  .stem { padding: 20px 2px 18px; }
  .fbactions :deep(.n-button) { min-width: 0; }
  .rbig { font-size: 46px; }
  .result { padding: 26px 16px 20px; }
}

@media (prefers-reduced-motion: reduce) {
  .seg.now { animation: none; background: var(--c-primary); }
  .opt.right, .opt.wrong, .result { animation: none; }
}
</style>
