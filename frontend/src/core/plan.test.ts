import { describe, expect, it } from "vitest";
import {
  isPlanComplete, planSourceBanks, shuffleSeedForPlan, splitPlan, validatePlan,
  buildReadingPlan, validateReadingPlan, readingDayOf, readingParts,
  planStarLevel, planWeekStarLevel, type PlanStarLevel, type WordBanks,
} from "./plan";

function makeBank(prefix: string, n: number) {
  return Array.from({ length: n }, (_, i) => ({ id: `${prefix}-${i + 1}`, en: `word${i}`, cn: `词${i}` }));
}

const banks: WordBanks = {
  bimo: makeBank("b", 23),
  gaopin: makeBank("g", 16),
  guding: makeBank("f", 8),
  tongyi: makeBank("t", 10),
};

/** 与线上 PET 词库同量级，用于验证「每种类型平均分到各天」 */
const petBanks: WordBanks = {
  bimo: makeBank("b", 712),
  gaopin: makeBank("g", 414),
  guding: makeBank("f", 254),
  tongyi: makeBank("t", 300),
};

describe("splitPlan（每种词库各自平均分到各天）", () => {
  it("30 天：每天四库都有词；第 24 天 24+14+9+10=57", () => {
    const plan = splitPlan(petBanks, 30);
    expect(plan.length).toBe(30);
    expect(
      plan.every((d) => ["bimo", "gaopin", "guding", "tongyi"].every((k) => d.banks[k].length > 0)),
    ).toBe(true);
    const d24 = plan[23];
    expect(d24.banks.bimo).toHaveLength(24);
    expect(d24.banks.gaopin).toHaveLength(14);
    expect(d24.banks.guding).toHaveLength(9);
    expect(d24.banks.tongyi).toHaveLength(10);
    expect(d24.total).toBe(57);
  });

  it("学习按词库原顺序切分：每库每天条数差 ≤1、不重不漏", () => {
    const plan = splitPlan(petBanks, 30);
    for (const key of Object.keys(petBanks)) {
      const original = petBanks[key].map((w) => w.id);
      const counts = plan.map((d) => d.banks[key].length);
      expect(Math.max(...counts) - Math.min(...counts)).toBeLessThanOrEqual(1);

      // 不重不漏：拼回来仍是原库
      const flat = plan.flatMap((d) => d.banks[key]).map((w) => w.id);
      expect(flat).toHaveLength(original.length);
      expect(new Set(flat).size).toBe(original.length);
      expect([...flat].sort()).toEqual([...original].sort());

      // 学习顺序 = 词库原顺序（每天就是原区间那一段）
      plan.forEach((d, i) => {
        const start = Math.floor((i * original.length) / plan.length);
        const end = Math.floor(((i + 1) * original.length) / plan.length);
        expect(d.banks[key].map((w) => w.id)).toEqual(original.slice(start, end));
      });
    }
    expect(validatePlan(petBanks, plan)).toBe(true);
  });

  it("同一词库/天数多次切分顺序一致（各页面与刷新不跳词）", () => {
    const a = splitPlan(petBanks, 30);
    const b = splitPlan(petBanks, 30);
    for (const key of Object.keys(petBanks)) {
      for (let d = 0; d < a.length; d++) {
        expect(a[d].banks[key].map((w) => w.id)).toEqual(b[d].banks[key].map((w) => w.id));
      }
    }
  });

  it("180 天：每个词库每天仍有词（PET 最小库 254 > 180）", () => {
    const plan = splitPlan(petBanks, 180);
    expect(plan).toHaveLength(180);
    expect(plan.every((d) => Object.values(d.banks).every((ws) => ws.length > 0))).toBe(true);
    expect(validatePlan(petBanks, plan)).toBe(true);
  });

  it("小库/天数更多时允许某些天为 0，但仍均匀且不重不漏", () => {
    const small: WordBanks = { bimo: makeBank("b", 5), tongyi: makeBank("t", 3) };
    const plan = splitPlan(small, 10);
    expect(plan).toHaveLength(10);
    expect(plan.reduce((s, d) => s + d.total, 0)).toBe(8);
    expect(validatePlan(small, plan)).toBe(true);
    for (const key of Object.keys(small)) {
      const counts = plan.map((d) => d.banks[key].length);
      expect(Math.max(...counts) - Math.min(...counts)).toBeLessThanOrEqual(1);
    }
  });

  it("库间都参与：第 1 天包含所有有词的词库", () => {
    const plan = splitPlan(banks, 3);
    expect(Object.keys(plan[0].banks).length).toBe(4);
    expect(plan[0].total).toBeGreaterThan(0);
  });

  it("非法天数抛错", () => {
    expect(() => splitPlan(banks, 0)).toThrow();
    expect(() => splitPlan(banks, -3)).toThrow();
    expect(() => splitPlan(banks, 2.5)).toThrow();
  });
});

describe("splitPlan · 打乱顺序", () => {
  const seed = 12345;

  it("同一 seed 多次切分/跨设备一致，不同 seed 顺序不同", () => {
    const a = splitPlan(petBanks, 30, undefined, seed);
    const b = splitPlan(petBanks, 30, undefined, seed);
    const c = splitPlan(petBanks, 30, undefined, 54321);
    for (const key of Object.keys(petBanks)) {
      const flat = (p: typeof a) => p.flatMap((d) => d.banks[key]).map((w) => w.id);
      expect(flat(a)).toEqual(flat(b));
      expect(flat(a)).not.toEqual(flat(c));
    }
  });

  it("每天词集随机而非原顺序切片，但词数/并集/校验不变", () => {
    const plan = splitPlan(petBanks, 30, undefined, seed);
    const source = planSourceBanks(petBanks, undefined, seed);
    for (const key of Object.keys(petBanks)) {
      const original = petBanks[key].map((w) => w.id);
      const firstSize = plan[0].banks[key].length;
      expect(plan[0].banks[key].map((w) => w.id)).not.toEqual(original.slice(0, firstSize));
      expect(plan.flatMap((d) => d.banks[key]).map((w) => w.id))
        .toEqual(source[key].map((w) => w.id));
      const counts = plan.map((d) => d.banks[key].length);
      expect(Math.max(...counts) - Math.min(...counts)).toBeLessThanOrEqual(1);
      expect(plan.reduce((s, d) => s + d.banks[key].length, 0)).toBe(original.length);
    }
    expect(validatePlan(petBanks, plan, undefined, seed)).toBe(true);
    // 用原顺序校验会失败：每日词集已不是原切片
    expect(validatePlan(petBanks, plan)).toBe(false);
  });

  it("shuffleSeedForPlan：开启时用 plan_updated_at，关闭/缺省为 0", () => {
    expect(shuffleSeedForPlan({ word_shuffle: true, plan_updated_at: 123 })).toBe(123);
    expect(shuffleSeedForPlan({ word_shuffle: false, plan_updated_at: 123 })).toBe(0);
    expect(shuffleSeedForPlan({ word_shuffle: true })).toBe(1);
  });
});

describe("validatePlan 不变量（不重不漏、集合一致、每库均匀）", () => {
  it("30/45 天均通过", () => {
    expect(validatePlan(banks, splitPlan(banks, 30))).toBe(true);
    expect(validatePlan(banks, splitPlan(banks, 45))).toBe(true);
    expect(validatePlan(banks, splitPlan(banks, 3))).toBe(true);
  });

  it("篡改后校验失败", () => {
    const plan = splitPlan(banks, 3);
    plan[0].banks.bimo.pop();
    expect(validatePlan(banks, plan)).toBe(false);
  });

  it("重复词 / 原词缺失时校验失败（顺序可变，但集合必须一致）", () => {
    const plan = splitPlan(banks, 3);
    plan[0].banks.bimo[0] = plan[1].banks.bimo[0];
    expect(validatePlan(banks, plan)).toBe(false);
  });

  it("只校验参与切分的库：别的级别词库非空也不影响（回归）", () => {
    const mixed = { ...banks, kword: makeBank("k", 100) };
    const keys = ["bimo", "gaopin", "guding", "tongyi"];
    const plan = splitPlan(mixed, 30, keys);
    expect(validatePlan(mixed, plan, keys)).toBe(true);
    // 不传 keys 会把 kword 也当成本计划的一部分，旧实现正是这样误报
    expect(validatePlan(mixed, plan)).toBe(false);
  });

  it("每库每天条数差 >1 时校验失败（防止退回全局平分）", () => {
    const plan = splitPlan(petBanks, 30);
    const extra = petBanks.bimo[0];
    plan[0].banks.bimo.push(extra);
    plan[29].banks.bimo.pop();
    expect(validatePlan(petBanks, plan)).toBe(false);
  });
});

describe("isPlanComplete（词汇计划完成判定）", () => {
  it("空计划 / 非法天数不算完成", () => {
    expect(isPlanComplete(0, [])).toBe(false);
    expect(isPlanComplete(-1, ["1"])).toBe(false);
    expect(isPlanComplete(Number.NaN, ["1"])).toBe(false);
    expect(isPlanComplete(3.5, ["1", "2", "3"])).toBe(false);
  });

  it("必须覆盖 1..length 的每一天", () => {
    expect(isPlanComplete(3, ["1", "2"])).toBe(false);
    expect(isPlanComplete(3, ["1", "2", "3"])).toBe(true);
    expect(isPlanComplete(3, [1, 2, 3])).toBe(true);
  });

  it("重复与越界值不补足缺失天", () => {
    expect(isPlanComplete(3, ["1", "1", "2"])).toBe(false);
    expect(isPlanComplete(3, ["0", "1", "2", "9"])).toBe(false);
    expect(isPlanComplete(3, ["1", "2", "3", "99"])).toBe(true);
  });

  it("计划变长后旧打卡不算完成", () => {
    expect(isPlanComplete(4, ["1", "2", "3"])).toBe(false);
  });
});

describe("planStarLevel（每日星级）", () => {
  it("只学=1、只测=2、学+测=3、都没做=0", () => {
    expect(planStarLevel(1, [], ["1"])).toBe(1);
    expect(planStarLevel(1, ["1"], [])).toBe(2);
    expect(planStarLevel(1, ["1"], ["1"])).toBe(3);
    expect(planStarLevel(1, [], [])).toBe(0);
  });

  it("字符串/数字混用，老计划只有测验天时是 2 星", () => {
    expect(planStarLevel("3", [3], ["3"])).toBe(3);
    expect(planStarLevel(3, ["1", "2", "3"], undefined)).toBe(2);
    expect(planStarLevel(4, ["1", "2", "3"], ["1", "2", "3"])).toBe(0);
  });
});

describe("planWeekStarLevel（周格星级）", () => {
  it("取该周所有天的最低档；空数组为 0", () => {
    expect(planWeekStarLevel([])).toBe(0);
    const full: PlanStarLevel[] = [3, 3, 3];
    expect(planWeekStarLevel(full)).toBe(3);
    expect(planWeekStarLevel([0, 3, 3])).toBe(0);
    expect(planWeekStarLevel([1, 3, 3])).toBe(1);
    expect(planWeekStarLevel([2, 3, 2])).toBe(2);
  });
});

describe("阅读计划（R9）", () => {
  const parts = Array.from({ length: 36 }, (_, i) => ({ book: "t2", testNo: Math.floor(i / 6) + 1, part: (i % 6) + 1 }));

  it("buildReadingPlan：Part 级切分不重不漏", () => {
    const plan = buildReadingPlan(parts, 12);
    expect(plan.length).toBe(12);
    expect(plan.every((d) => d.parts.length === 3)).toBe(true);
    expect(validateReadingPlan(parts, plan)).toBe(true);
  });

  it("余量吸收：末天配额少", () => {
    const plan = buildReadingPlan(parts.slice(0, 10), 3); // ceil(10/3)=4 → [4,4,2]
    expect(plan.map((d) => d.parts.length)).toEqual([4, 4, 2]);
    expect(validateReadingPlan(parts.slice(0, 10), plan)).toBe(true);
  });

  it("readingDayOf 反查所属天", () => {
    const plan = buildReadingPlan(parts.slice(0, 10), 3);
    expect(readingDayOf(plan, "t2:1:4")).toBe(1); // [0..3]
    expect(readingDayOf(plan, "t2:2:4")).toBe(3); // [8..9]
    expect(readingDayOf(plan, "t2:9:9")).toBe(0);
  });
});

describe("readingParts（教材选择）", () => {
  const tests = [
    { no: 1, book: "t1", parts: [{ part: 1 }, { part: 2 }] },
    { no: 2, book: "t1", parts: [{ part: 1 }] },
    { no: 1, book: "t2", parts: [{ part: 1 }, { part: 2 }] },
  ];

  it("空选择 = 全部教材，顺序与 tests 一致", () => {
    expect(readingParts(tests)).toEqual([
      { book: "t1", testNo: 1, part: 1 },
      { book: "t1", testNo: 1, part: 2 },
      { book: "t1", testNo: 2, part: 1 },
      { book: "t2", testNo: 1, part: 1 },
      { book: "t2", testNo: 1, part: 2 },
    ]);
    expect(readingParts(tests, [])).toHaveLength(5);
  });

  it("按选择的教材顺序排（t2 在前）", () => {
    expect(readingParts(tests, ["t2", "t1"]).map((p) => p.book)).toEqual([
      "t2", "t2", "t1", "t1", "t1",
    ]);
  });

  it("只选一本教材", () => {
    const only = readingParts(tests, ["t2"]);
    expect(only).toHaveLength(2);
    expect(only.every((p) => p.book === "t2")).toBe(true);
  });

  it("选中的教材一起切分：不重不漏", () => {
    const parts = readingParts(tests, ["t1", "t2"]);
    const plan = buildReadingPlan(parts, 2);
    expect(validateReadingPlan(parts, plan)).toBe(true);
    expect(plan.map((d) => d.parts.length)).toEqual([3, 2]);
  });
});
