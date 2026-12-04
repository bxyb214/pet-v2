<template>
  <div class="pw">
    <div class="pw-head">
      <div class="pw-num">
        <b class="tnum">{{ doneCount }}</b><i>/ {{ length }} 天</i>
      </div>
      <div class="pw-chip tnum">{{ chipText }}</div>
    </div>

    <div class="pw-wall" :class="{ weekly: weeklyMode }">
      <component
        :is="clickable ? 'button' : 'div'"
        v-for="(c, i) in cells"
        :key="c.key"
        :type="clickable ? 'button' : undefined"
        class="cell"
        :class="[c.state, c.level ? `lvl${c.level}` : '', {
          current: c.current,
          'has-stars': starMode && c.level > 0,
          pickable: clickable,
        }]"
        :style="{ animationDelay: `${Math.min(i * 18, 420)}ms` }"
        :title="clickable ? `${c.title} · 点击选择` : c.title"
        :aria-label="clickable ? `${c.title}，点击选择学习或测试` : undefined"
        @click="clickable && c.day > 0 ? emit('pick', c.day) : undefined"
      >
        <span class="n tnum">{{ c.label }}</span>
        <svg v-if="!starMode && c.state === 'done'" class="ck" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4.5 12.5l4.6 4.6L19.5 6.8" />
        </svg>
        <span v-if="starMode && c.level" class="stars" :aria-label="`${c.level} 星`">
          <svg v-for="s in c.level" :key="s" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 2.6l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.4l-5.8 3.1 1.1-6.5-4.7-4.6 6.5-.9z" />
          </svg>
        </span>
      </component>
    </div>

    <div class="pw-legend">
      <template v-if="starMode">
        <span><i class="dot lvl1"></i>学过（1 星）</span>
        <span><i class="dot lvl2"></i>测过（2 星）</span>
        <span><i class="dot lvl3"></i>学完+测完（3 星）</span>
        <span><i class="dot today"></i>今天</span>
        <span><i class="dot todo"></i>还没开始</span>
      </template>
      <template v-else>
        <span><i class="dot done"></i>已完成</span>
        <span><i class="dot today"></i>今天</span>
        <span><i class="dot todo"></i>还没学</span>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 计划进度墙：一格一天（>60 天改成一格一周）。
 * 比百分比进度条多给三件事：哪天做了、断没断、还剩几格。
 *
 * 两种模式：
 * - 普通模式（阅读/口语计划，不传 studyDays）：三态 done/today/todo。
 * - 星级模式（词汇计划，传入 studyDays）：只学=1 星、只测=2 星、学+测=3 星；
 *   周格取该周所有天的最低星级。
 *
 * clickable：格子变成按钮，点击某天 emit pick(day)（词汇计划用于随时学/测任意一天）。
 * 可点击时即使超过 60 天也保持一格一天，避免一周格无法定位到具体某天。
 */
import { computed } from "vue";
import { planStarLevel, planWeekStarLevel, type PlanStarLevel } from "../core/plan";

const props = defineProps<{
  /** 计划总天数 */
  length: number;
  /** 已完成测验的天（字符串或数字都行，接口给的是字符串） */
  daysDone: Array<string | number>;
  /** 学习完成的天；传入即进入星级模式，阅读/口语计划不传 */
  studyDays?: Array<string | number>;
  /** 格子可点击（词汇计划） */
  clickable?: boolean;
}>();

const emit = defineEmits<{ pick: [day: number] }>();

type CellState = "done" | "today" | "todo" | "";
interface Cell {
  key: string;
  label: string;
  state: CellState;
  level: PlanStarLevel;
  current: boolean;
  title: string;
  /** 该格代表的日（周格为 0） */
  day: number;
}

const starMode = computed(() => props.studyDays !== undefined);
const studySet = computed(() => new Set((props.studyDays ?? []).map(String)));
const quizSet = computed(() => new Set(props.daysDone.map(String)));
/** 可点击时按天铺开；否则长计划按周合并 */
const weeklyMode = computed(() => props.length > 60 && !props.clickable);

function levelOf(day: number): PlanStarLevel {
  return planStarLevel(day, props.daysDone, props.studyDays);
}

/** 星级模式：满 3 星才算完成；普通模式沿用测验完成数 */
const doneCount = computed(() => {
  if (!starMode.value) return props.daysDone.length;
  let n = 0;
  for (let d = 1; d <= props.length; d += 1) if (levelOf(d) === 3) n += 1;
  return n;
});
const left = computed(() => Math.max(props.length - doneCount.value, 0));
const chipText = computed(() => {
  if (left.value > 0) return starMode.value ? `还剩 ${left.value} 天未满星` : `还剩 ${left.value} 天`;
  return starMode.value ? "全部满星" : "全部完成";
});

/** 第一个未完成的天（全部完成为 0）；普通模式看测验，星级模式看是否满 3 星 */
const firstOpen = computed(() => {
  for (let d = 1; d <= props.length; d += 1) {
    const open = starMode.value ? levelOf(d) < 3 : !quizSet.value.has(String(d));
    if (open) return d;
  }
  return 0;
});

/** 单天格子（两种模式共用） */
function dayCell(d: number, open: number): Cell {
  if (!starMode.value) {
    return {
      key: `d${d}`,
      label: String(d),
      state: quizSet.value.has(String(d)) ? "done" : d === open ? "today" : "todo",
      level: 0 as PlanStarLevel,
      current: false,
      title: `第 ${d} 天`,
      day: d,
    };
  }
  const level = levelOf(d);
  const state: CellState = level > 0 ? "" : d === open ? "today" : "todo";
  const learned = studySet.value.has(String(d));
  const quizzed = quizSet.value.has(String(d));
  return {
    key: `d${d}`,
    label: String(d),
    state,
    level,
    current: level > 0 && d === open,
    title: `第 ${d} 天 · 学习${learned ? "✓" : "—"} · 测验${quizzed ? "✓" : "—"}`,
    day: d,
  };
}

const cells = computed<Cell[]>(() => {
  const len = props.length;
  const open = firstOpen.value;

  // 可点击时必须一格一天，否则点周格无法确定要学哪一天
  if (props.clickable || len <= 60) {
    return Array.from({ length: len }, (_, i) => dayCell(i + 1, open));
  }

  const weeks = Math.ceil(len / 7);
  return Array.from({ length: weeks }, (_, i) => {
    const days = Array.from({ length: 7 }, (_, k) => i * 7 + k + 1).filter((d) => d <= len);
    if (!starMode.value) {
      const doneN = days.filter((d) => quizSet.value.has(String(d))).length;
      const state: CellState = doneN === days.length ? "done" : open && days.includes(open) ? "today" : "todo";
      return {
        key: `w${i + 1}`, label: `W${i + 1}`, state,
        level: 0 as PlanStarLevel, current: false,
        title: `第 ${i + 1} 周 · ${doneN}/${days.length} 天`,
        day: 0,
      };
    }
    const level = planWeekStarLevel(days.map(levelOf));
    const learned = days.filter((d) => studySet.value.has(String(d))).length;
    const quizzed = days.filter((d) => quizSet.value.has(String(d))).length;
    const state: CellState = level > 0 ? "" : open && days.includes(open) ? "today" : "todo";
    return {
      key: `w${i + 1}`,
      label: `W${i + 1}`,
      state,
      level,
      current: level > 0 && open > 0 && days.includes(open),
      title: `第 ${i + 1} 周 · 学习 ${learned}/${days.length} 天 · 测验 ${quizzed}/${days.length} 天`,
      day: 0,
    };
  });
});
</script>

<style scoped>
.pw-head { display: flex; align-items: baseline; gap: 12px; margin-bottom: 14px; }
.pw-num { display: flex; align-items: baseline; gap: 4px; }
.pw-num b {
  font-size: 30px; font-weight: 800; line-height: 1;
  color: var(--c-text); font-variant-numeric: tabular-nums;
}
.pw-num i { font-style: normal; font-size: 14px; color: var(--c-text-2); }
.pw-chip {
  margin-left: auto; font-size: 13px; color: var(--c-text-2);
  background: var(--c-mint-bg); border: 1px solid var(--c-line);
  padding: 4px 10px; border-radius: var(--r-pill);
  white-space: nowrap;
}

.pw-wall { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 8px; }
.pw-wall.weekly { grid-template-columns: repeat(4, minmax(0, 1fr)); }
/* 一周一格：不做正方形，否则会被拉成大方块 */
.pw-wall.weekly .cell { aspect-ratio: auto; height: 54px; }

.cell {
  position: relative;
  aspect-ratio: 1 / 1;
  min-height: 44px;
  padding: 0;
  font: inherit;
  color: inherit;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  border: 1px solid var(--c-line);
  background: #fff;
  animation: cell-in var(--dur-3) var(--ease-out) both;
}
/* 可点击的格子：整格都是按钮，鼠标/键盘都有明确反馈 */
.cell.pickable {
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}
.cell.pickable:hover { outline: 2px solid var(--c-primary); outline-offset: 1px; }
.cell.pickable:focus-visible { outline: 2px solid var(--c-primary-strong); outline-offset: 2px; }
.cell .n {
  font-size: 12px; font-weight: 700; color: var(--c-text-3);
  font-variant-numeric: tabular-nums; letter-spacing: 0.2px;
}
.cell .ck {
  position: absolute; inset: 0; margin: auto;
  width: 15px; height: 15px;
  fill: none; stroke: #fff; stroke-width: 2.6;
  stroke-linecap: round; stroke-linejoin: round;
}
.cell.done {
  background: linear-gradient(180deg, #1cb257 0%, #16a34a 100%);
  border-color: #148f41;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.16);
}
.cell.done .n {
  position: absolute; top: 6px; left: 8px;
  font-size: 11.5px; font-weight: 700; color: rgba(255, 255, 255, 0.9);
}
.cell.today {
  background: var(--c-primary-soft);
  border: 1.5px solid var(--c-primary);
  box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.1);
}
.cell.today .n { color: var(--c-primary-strong); font-size: 13px; }
.cell.today::after {
  content: ""; position: absolute; bottom: 6px;
  width: 4px; height: 4px; border-radius: 50%;
  background: var(--c-primary);
  animation: breathe 1.8s var(--ease-out) infinite;
}

/* ---------- 星级模式 ---------- */
.cell.has-stars .n {
  position: absolute; top: 6px; left: 8px;
  font-size: 11.5px; font-weight: 700; color: var(--c-text-2);
}
.cell.has-stars .stars {
  display: inline-flex; align-items: center; justify-content: center;
  gap: 1px; margin-top: 12px;
}
.cell .stars svg {
  width: 11px; height: 11px;
  fill: currentColor; stroke: none;
}
.cell.lvl1 { background: #f4fdf7; border-color: #d8f3e1; }
.cell.lvl1 .stars { color: var(--c-primary-light); }
.cell.lvl2 { background: var(--c-primary-soft); border-color: #cfeadd; }
.cell.lvl2 .stars { color: var(--c-primary); }
.cell.lvl3 { background: #dcf5e6; border-color: #b7e6c9; }
.cell.lvl3 .stars { color: var(--c-primary-strong); }
.cell.lvl3 .n { color: var(--c-primary-strong); }
/* 下一个要做的天：已在星级中时只加一圈提示，不改底色 */
.cell.current {
  box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.1);
  border-color: var(--c-primary);
}
/* 周格里星星略小，保证三颗放得下 */
.pw-wall.weekly .cell .stars { margin-top: 2px; }
.pw-wall.weekly .cell .stars svg { width: 10px; height: 10px; }

@keyframes cell-in {
  from { opacity: 0; transform: translateY(4px) scale(0.94); }
  to { opacity: 1; transform: none; }
}
@keyframes breathe {
  0%, 100% { opacity: 0.35; transform: scale(0.9); }
  50% { opacity: 1; transform: scale(1.15); }
}

.pw-legend {
  display: flex; flex-wrap: wrap; gap: 14px;
  margin-top: 12px; font-size: 12px; color: var(--c-text-2);
}
.pw-legend span { display: inline-flex; align-items: center; gap: 6px; }
.dot {
  width: 10px; height: 10px; border-radius: 3px; display: inline-block;
  border: 1px solid var(--c-line); background: #fff;
}
.dot.done { background: var(--c-primary); border-color: var(--c-primary); }
.dot.today { background: var(--c-primary-soft); border-color: var(--c-primary); }
.dot.lvl1 { background: #f4fdf7; border-color: #b7e6c9; }
.dot.lvl2 { background: var(--c-primary-soft); border-color: var(--c-primary); }
.dot.lvl3 { background: #dcf5e6; border-color: var(--c-primary-strong); }

@media (min-width: 768px) {
  .pw-wall { grid-template-columns: repeat(10, minmax(0, 1fr)); gap: 10px; }
  .pw-wall.weekly { grid-template-columns: repeat(6, minmax(0, 1fr)); }
}
@media (min-width: 1024px) {
  .pw-wall { grid-template-columns: repeat(15, minmax(0, 1fr)); }
  .pw-wall.weekly { grid-template-columns: repeat(8, minmax(0, 1fr)); }
}
@media (prefers-reduced-motion: reduce) {
  .cell { animation: none; }
  .cell.today::after { animation: none; opacity: 1; }
}
</style>
