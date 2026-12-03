import { describe, expect, it, beforeEach } from "vitest";
import { setActivePinia, createPinia } from "pinia";
import { useLearningStore } from "./learning";

beforeEach(() => {
  localStorage.clear();
  setActivePinia(createPinia());
});

describe("learning store（无网络，纯本地逻辑）", () => {
  it("recordWrong：全维度重欠 + stage 回 0 + 掌握收回", () => {
    const s = useLearningStore();
    s.recordMastery("w1", ["spell"]);
    s.recordWrong("w1", ["spell", "w2m"]);
    expect(s.data.mistakes[0]).toMatchObject({ word_id: "w1", dims: ["spell", "w2m"], stage: 0, repeats: 0 });
    expect(s.data.mastery[0].mastered_dims).toEqual([]);
  });

  it("recordRight：划单维，dims 空自动移出并记掌握（红线不变量）", () => {
    const s = useLearningStore();
    s.recordWrong("w1", ["w2m", "spell"]);
    s.recordRight("w1", "w2m");
    expect(s.data.mistakes[0].dims).toEqual(["spell"]);
    s.recordRight("w1", "spell");
    expect(s.data.mistakes.length).toBe(0); // dims 空 → 移出错题本
    expect(s.data.mastery[0].mastered_dims).toContain("spell");
  });

  it("markPlanDayDone 并集 + deletePlan 清空", () => {
    const s = useLearningStore();
    s.setPlan(40, ["tongyi", "bimo", "tongyi"], {
      tongyi: ["m2w"], bimo: ["spell", "m2w", "spell"], gaopin: [],
    });
    s.markPlanDayDone(3);
    s.markPlanDayDone(1);
    expect(s.data.plan).toMatchObject({
      length: 40, days_done: ["1", "3"], reading_length: 0, reading_days_done: [], reading_books: [],
      banks: ["bimo", "tongyi"], bank_dims: { bimo: ["m2w", "spell"], tongyi: ["m2w"] },
    });
    expect(s.data.plan.plan_updated_at).toBeGreaterThan(0);
    s.deletePlan();
    expect(s.data.plan).toMatchObject({
      length: 0, days_done: [], reading_length: 0, reading_days_done: [], reading_books: [],
      banks: [], bank_dims: {},
    });
    expect(s.data.plan.plan_updated_at).toBeGreaterThan(0);
  });

  it("setPlan 保存「打乱顺序」「无声」，deletePlan 复位", () => {
    const s = useLearningStore();
    s.setPlan(30, ["bimo"], { bimo: ["spell"] }, true, true);
    expect(s.data.plan.word_shuffle).toBe(true);
    expect(s.data.plan.word_silent).toBe(true);
    s.deletePlan();
    expect(s.data.plan.word_shuffle).toBe(false);
    expect(s.data.plan.word_silent).toBe(false);
    s.setPlan(30);
    expect(s.data.plan.word_shuffle).toBe(false);
    expect(s.data.plan.word_silent).toBe(false);
  });

  it("markPlanDayStudied 独立记录学习天：去重排序、不计完成摘要、deletePlan 清空", () => {
    const s = useLearningStore();
    s.setPlan(3, ["bimo"], { bimo: ["w2m"] });
    s.markPlanDayStudied(3);
    s.markPlanDayStudied(1);
    s.markPlanDayStudied(3);
    expect(s.data.plan.study_days_done).toEqual(["1", "3"]);
    expect(s.data.plan.days_done).toEqual([]); // 学习不动测验天
    expect(s.data.plan.completions).toEqual([]); // 完成摘要仍以测验为准
    s.deletePlan();
    expect(s.data.plan.study_days_done).toEqual([]);
  });

  it("setPlan 在已完成计划上新建：重置打卡，保留掌握与错题", () => {
    const s = useLearningStore();
    s.setPlan(3, ["bimo"], { bimo: ["spell", "w2m"] });
    s.markPlanDayDone(1);
    s.markPlanDayDone(2);
    s.markPlanDayDone(3);
    s.markPlanDayStudied(1);
    s.recordMastery("w1", ["w2m"]);
    s.recordWrong("w2", ["spell"]);
    const before = s.data.plan.plan_updated_at ?? 0;

    s.setPlan(5, ["gaopin"], { gaopin: ["w2m"] });

    expect(s.data.plan).toMatchObject({
      length: 5,
      days_done: [],
      study_days_done: [],
      banks: ["gaopin"],
      bank_dims: { gaopin: ["w2m"] },
    });
    expect(s.data.plan.plan_updated_at).toBeGreaterThanOrEqual(before);
    expect(s.data.mastery).toHaveLength(1);
    expect(s.data.mistakes).toHaveLength(1);
    // 完成摘要保留：新建计划只清每日打卡，不清历史完成
    expect(s.data.plan.completions).toEqual([
      { gen: before, at: expect.any(Number), days: 3 },
    ]);
  });

  it("计划完成只记一条摘要；重测/重复打卡不重复计数", () => {
    const s = useLearningStore();
    s.setPlan(2, ["bimo"], { bimo: ["w2m"] });
    s.markPlanDayDone(1);
    s.markPlanDayDone(2);
    s.markPlanDayDone(2);
    expect(s.data.plan.completions).toHaveLength(1);
    expect(s.data.plan.completions?.[0]).toMatchObject({ days: 2 });
    expect(s.data.plan.completions?.[0].gen).toBe(s.data.plan.plan_updated_at);
  });

  it("deletePlan 只删词汇计划，阅读计划保留", () => {
    const s = useLearningStore();
    s.setReadingPlan(20, ["t1"]);
    s.setPlan(40);
    s.deletePlan();
    expect(s.data.plan.length).toBe(0);
    expect(s.data.plan.reading_length).toBe(20);
    expect(s.data.plan.reading_books).toEqual(["t1"]);
    expect(s.data.plan.reading_updated_at).toBeGreaterThan(0);
  });

  it("本地持久化：同一用户刷新后数据仍在", () => {
    let s = useLearningStore();
    s.hydrate("felix");
    s.recordMastery("w1", ["spell"]);
    // 模拟重新加载
    setActivePinia(createPinia());
    s = useLearningStore();
    s.hydrate("felix");
    expect(s.data.mastery[0]).toEqual({ word_id: "w1", mastered_dims: ["spell"] });
  });

  it("本地快照按用户隔离：换账号读不到上一个人的数据（admin 曾看到 felix 计划）", () => {
    let s = useLearningStore();
    s.hydrate("felix");
    s.setPlan(30);
    s.markPlanDayDone(1);
    s.recordMastery("w1", ["spell"]);

    setActivePinia(createPinia());
    s = useLearningStore();
    s.hydrate("admin");
    expect(s.data.plan.length).toBe(0);
    expect(s.data.mastery).toHaveLength(0);

    // 换回 felix 仍能看到自己的
    setActivePinia(createPinia());
    s = useLearningStore();
    s.hydrate("felix");
    expect(s.data.plan.length).toBe(30);
    expect(s.data.plan.days_done).toEqual(["1"]);
  });

  it("recordVideoProgress：idx 取大、seen 并集且学完不可撤销", () => {
    const s = useLearningStore();
    s.recordVideoProgress("math:v:g3-40", 30);
    expect(s.progressOf("math:v:g3-40")).toEqual({ idx: 30, seen: [] });
    s.recordVideoProgress("math:v:g3-40", 20); // 回看不倒退
    expect(s.progressOf("math:v:g3-40")?.idx).toBe(30);
    s.recordVideoProgress("math:v:g3-40", 31, true);
    expect(s.progressOf("math:v:g3-40")).toEqual({ idx: 31, seen: ["done"] });
    s.recordVideoProgress("math:v:g3-40", 5); // 学完后重看不会清除 done
    expect(s.progressOf("math:v:g3-40")).toEqual({ idx: 31, seen: ["done"] });
  });

  it("dueMistakes：到期错题筛选", () => {
    const s = useLearningStore();
    s.data.mistakes.push(
      { word_id: "a", dims: ["spell"], stage: 0, due_at: "2026-01-01", repeats: 0 },
      { word_id: "b", dims: ["spell"], stage: 1, due_at: "2099-12-31", repeats: 1 },
    );
    expect(s.dueMistakes).toEqual(["a"]);
  });
});
