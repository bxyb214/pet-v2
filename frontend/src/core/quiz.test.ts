import { describe, expect, it } from "vitest";
import {
  makeQuestion, makeRound, makeTestRound, makeBankReviewRound, seedFrom, testDimsForBank, stemOf, enPart,
  checkAnswer, checkVariant, ALL_DIMS, bankDimLabel, isSynonymBank, isIrregularBank,
  isIrregularWord, SYN_DIM_LABEL, normalizeDims, planDimsForBank, type QuizDim,
} from "./quiz";
import type { PlanWord } from "./plan";

function makeBank(n: number): PlanWord[] {
  return Array.from({ length: n }, (_, i) => ({ id: `w${i}`, en: `word${i}`, cn: `词义${i}` }));
}

describe("makeQuestion", () => {
  const bank = makeBank(10);
  const word = bank[0];

  it("w2m：题干为英文，选项 4 个含正确中文", () => {
    const q = makeQuestion(bank, word, "w2m");
    expect(q.options.length).toBe(4);
    expect(q.options).toContain(word.cn);
    expect(q.answer).toBe(word.cn);
    expect(new Set(q.options).size).toBe(4);
  });

  it("w2m：释义只有空白差异时视为同一项，不重复出项", () => {
    const dup: PlanWord[] = [
      { id: "a", en: "feel/be proud of", cn: "为……感到骄傲 / 自豪" },
      { id: "b", en: "be proud of", cn: "为…… 感到骄傲 / 自豪" },
      { id: "c", en: "look forward to", cn: "期待" },
      { id: "d", en: "take part in", cn: "参加" },
      { id: "e", en: "give up", cn: "放弃" },
    ];
    const q = makeQuestion(dup, dup[0], "w2m");
    expect(q.options).toHaveLength(4);
    expect(q.options).toContain(dup[0].cn);
    const keys = q.options.map((o) => o.replace(/\s+/g, ""));
    expect(new Set(keys).size).toBe(4);
  });

  it("m2w：题干为中文，选项为英文", () => {
    const q = makeQuestion(bank, word, "m2w");
    expect(q.answer).toBe(word.en);
    expect(q.options).toContain(word.en);
  });

  it("spell：无选项，答案为英文", () => {
    const q = makeQuestion(bank, word, "spell");
    expect(q.options).toEqual([]);
    expect(q.answer).toBe(word.en);
  });

  it("m2w：干扰项优先形近词，不能靠长相直接排除", () => {
    const near: PlanWord[] = [
      { id: "a", en: "desert", cn: "沙漠" },
      { id: "b", en: "dessert", cn: "甜点" },
      { id: "c", en: "deserts", cn: "沙漠（复数）" },
      { id: "d", en: "deserve", cn: "值得" },
      { id: "e", en: "apple", cn: "苹果" },
      { id: "f", en: "zebra", cn: "斑马" },
      { id: "g", en: "tiger", cn: "老虎" },
    ];
    const q = makeQuestion(near, near[0], "m2w");
    expect(q.options).toContain("desert");
    expect(new Set(q.options.filter((o) => o !== "desert")))
      .toEqual(new Set(["dessert", "deserts", "deserve"]));
  });
});

describe("makeQuestion（同义替换库：考短语配对）", () => {
  // 新数据是纯字段；这里保留旧「英文 中文」混排，验证 enPart 兼容层
  function makeSynBank(n: number): PlanWord[] {
    return Array.from({ length: n }, (_, i) => ({
      id: `t${i}`,
      en: `phrase ${i} 短语${i}`,
      cn: `短语${i}`,
      alt: `alt words ${i} 同义${i}`,
    }));
  }
  const bank = makeSynBank(10);
  const word = bank[0];

  it("w2m：题干=原短语英文，答案=同义短语英文（不含中文）", () => {
    const q = makeQuestion(bank, word, "w2m");
    expect(q.answer).toBe("alt words 0");
    expect(q.options).toContain("alt words 0");
    expect(q.options.every((o) => !/[一-鿿]/.test(o))).toBe(true);
    expect(new Set(q.options).size).toBe(4);
  });

  it("m2w：题干给同义短语，答案=原短语英文", () => {
    const q = makeQuestion(bank, word, "m2w");
    expect(q.answer).toBe("phrase 0");
    expect(q.options).toContain("phrase 0");
    expect(q.options.every((o) => !/[一-鿿]/.test(o))).toBe(true);
    expect(new Set(q.options).size).toBe(4);
  });

  it("干扰项方向正确：w2m 取他人同义短语，m2w 取他人原短语", () => {
    const w2m = makeQuestion(bank, word, "w2m");
    for (const o of w2m.options.filter((x) => x !== "alt words 0")) {
      expect(bank.some((w) => enPart(String(w.alt)) === o && w.id !== "t0")).toBe(true);
    }
    const m2w = makeQuestion(bank, word, "m2w");
    for (const o of m2w.options.filter((x) => x !== "phrase 0")) {
      expect(bank.some((w) => enPart(String(w.en)) === o && w.id !== "t0")).toBe(true);
    }
  });

  it("stemOf：同义库题干取英文部分；普通库沿用 en/cn", () => {
    expect(stemOf(word, "w2m")).toBe("phrase 0");
    expect(stemOf(word, "m2w")).toBe("alt words 0");
    const plain = bank[0];
    delete (plain as Partial<PlanWord>).alt;
    expect(stemOf(plain, "w2m")).toBe("phrase 0 短语0");
    expect(stemOf(plain, "m2w")).toBe("短语0");
  });
});

describe("makeRound", () => {
  it("按数量生成，dims 随机分布", () => {
    const round = makeRound(makeBank(50), 10, ALL_DIMS);
    expect(round.length).toBe(10);
    expect(new Set(round.map((q) => q.word.id)).size).toBe(10); // 本轮不重复
    const dims = new Set(round.map((q) => q.dim));
    expect(dims.size).toBeGreaterThan(0);
  });

  it("指定 picked（错题优先场景）", () => {
    const bank = makeBank(20);
    const picked = [bank[3], bank[7]];
    const round = makeRound(bank, 2, ["w2m" as QuizDim], picked);
    expect(round.map((q) => q.word.id)).toEqual(["w3", "w7"]);
  });

  it("错题优先也只取题量上限（不会把整库都排进来）", () => {
    const bank = makeBank(50);
    const picked = bank.slice(0, 8);
    const round = makeRound(bank, 3, ["w2m" as QuizDim], picked);
    expect(round.map((q) => q.word.id)).toEqual(["w0", "w1", "w2"]);
  });

  it("词库 <4 抛错", () => {
    expect(() => makeRound(makeBank(3), 5, ALL_DIMS)).toThrow();
  });
});

describe("isSynonymBank（按词库 id 判定）", () => {
  it("tongyi / ksyn 是同义库，其余不是", () => {
    expect(isSynonymBank("tongyi")).toBe(true);
    expect(isSynonymBank("ksyn")).toBe(true);
    expect(isSynonymBank("bimo")).toBe(false);
    expect(isSynonymBank("")).toBe(false);
  });
});

describe("bankDimLabel（同义库用英英配对说法）", () => {
  it("普通库沿用看词/看义标签", () => {
    expect(bankDimLabel("w2m")).toBe("看词选义");
    expect(bankDimLabel("m2w")).toBe("看义选词");
    expect(bankDimLabel("spell")).toBe("单词填空");
  });

  it("同义库两型都描述两个英文短语的配对", () => {
    expect(bankDimLabel("w2m", true)).toBe(SYN_DIM_LABEL.w2m);
    expect(bankDimLabel("m2w", true)).toBe(SYN_DIM_LABEL.m2w);
    expect(SYN_DIM_LABEL.w2m).toContain("原短语");
    expect(SYN_DIM_LABEL.m2w).toContain("原短语");
  });
});

describe("normalizeDims（计划题型选择）", () => {
  it("去重、按固定顺序、过滤非法值", () => {
    expect(normalizeDims(["spell", "w2m", "spell", "bad"])).toEqual(["w2m", "spell"]);
    expect(normalizeDims(["m2w"])).toEqual(["m2w"]);
  });

  it("空 / undefined → 空数组（调用方按默认题型处理）", () => {
    expect(normalizeDims([])).toEqual([]);
    expect(normalizeDims(undefined)).toEqual([]);
  });
});

describe("planDimsForBank（计划题型与词库能力取交集）", () => {
  it("选中的题型在该库可用时按选择出题", () => {
    expect(planDimsForBank("bimo", ["spell", "w2m"])).toEqual(["spell", "w2m"]);
    expect(planDimsForBank("gaopin", ["w2m"])).toEqual(["w2m"]);
  });

  it("同义库 / 不考拼写的库自动去掉 spell", () => {
    expect(planDimsForBank("tongyi", ["spell", "m2w"])).toEqual(["m2w"]);
    expect(planDimsForBank("ksyn", ALL_DIMS, ["w2m", "m2w"])).toEqual(["w2m", "m2w"]);
  });

  it("选中题型在该库都不适用时回退该库默认题型", () => {
    expect(planDimsForBank("gaopin", ["spell"])).toEqual(["w2m", "m2w"]);
    expect(planDimsForBank("bimo", [])).toEqual(["spell", "w2m", "m2w"]);
  });
});

describe("testDimsForBank（v1 计划测试规则）", () => {
  it("必默三型全考；高频/固搭/同义只考两型（不拼写）", () => {
    expect(testDimsForBank("bimo")).toEqual(["spell", "w2m", "m2w"]);
    for (const k of ["gaopin", "guding", "tongyi"]) {
      expect(testDimsForBank(k)).toEqual(["w2m", "m2w"]);
    }
  });

  it("KET 沿用 bankMeta.dims；异常空配置回退全三型", () => {
    expect(testDimsForBank("kword", ["m2w", "w2m"])).toEqual(["m2w", "w2m"]);
    expect(testDimsForBank("unknown")).toEqual(ALL_DIMS);
  });
});

describe("makeTestRound（计划测试按词出多题）", () => {
  const bank = makeBank(10);
  const words = bank.slice(0, 3);

  it("每个词按题型各出一题：必默 3 题/词，其他 2 题/词", () => {
    const bimo = makeTestRound(bank, words, testDimsForBank("bimo"), 1);
    const high = makeTestRound(bank, words, testDimsForBank("gaopin"), 1);
    expect(bimo.length).toBe(9);
    expect(high.length).toBe(6);
    for (const w of words) {
      const qs = bimo.filter((q) => q.word.id === w.id);
      expect(qs.map((q) => q.dim).sort()).toEqual(["m2w", "spell", "w2m"]);
    }
    for (const w of words) {
      expect(high.filter((q) => q.word.id === w.id).map((q) => q.dim).sort()).toEqual(["m2w", "w2m"]);
    }
  });

  it("测验词序乱序，且同一个词的题型拆开考，不连着出现", () => {
    const round = makeTestRound(bank, words, testDimsForBank("bimo"), 7);
    // 顺序不再按学习顺序分组（w0×3、w1×3、w2×3）
    expect(round.map((q) => q.word.id)).not.toEqual([
      "w0", "w0", "w0", "w1", "w1", "w1", "w2", "w2", "w2",
    ]);
    for (let i = 1; i < round.length; i++) {
      expect(round[i].word.id).not.toBe(round[i - 1].word.id);
    }
    // 只有一个词时允许连着考，题量不丢
    const one = makeTestRound(bank, bank.slice(0, 1), testDimsForBank("bimo"), 7);
    expect(one.map((q) => q.word.id)).toEqual(["w0", "w0", "w0"]);
  });

  it("同种子完全一致（题目顺序 + 选项顺序），不同种子选项会变化", () => {
    const a = makeTestRound(bank, words, testDimsForBank("gaopin"), seedFrom(100, 1, "gaopin"));
    const b = makeTestRound(bank, words, testDimsForBank("gaopin"), seedFrom(100, 1, "gaopin"));
    const c = makeTestRound(bank, words, testDimsForBank("gaopin"), seedFrom(200, 1, "gaopin"));
    expect(a).toEqual(b);
    // 选项在「最像的一批」里抽样，单个题可能撞同一顺序；整轮比较更稳
    expect(a.map((q) => q.options)).not.toEqual(c.map((q) => q.options));
  });
});

describe("makeBankReviewRound（错题复习轮）", () => {
  const bank = makeBank(10);
  const wrong = bank.slice(0, 2);

  it("只给错词按题型出题，并给每题标所属词库", () => {
    const round = makeBankReviewRound(bank, "bimo", wrong, testDimsForBank("bimo"), 5);
    expect(round.length).toBe(6); // 2 词 × 必默 3 型
    expect(new Set(round.map((q) => q.word.id))).toEqual(new Set(wrong.map((w) => w.id)));
    expect(round.every((q) => q.bank === "bimo")).toBe(true);
    expect(round.map((q) => q.dim).sort()).toEqual([
      "m2w", "m2w", "spell", "spell", "w2m", "w2m",
    ]);
  });

  it("没有错词时返回空数组", () => {
    expect(makeBankReviewRound(bank, "bimo", [], testDimsForBank("bimo"), 1)).toEqual([]);
  });
});

describe("动变库（不规则动词）", () => {
  const bank: PlanWord[] = [
    { id: "pv001", en: "go", cn: "去", past: "went", pp: "gone" },
    { id: "pv002", en: "be", cn: "是", past: "was / were", pp: "been" },
    { id: "pv003", en: "cut", cn: "切", past: "cut", pp: "cut" },
    { id: "pv004", en: "take", cn: "拿", past: "took", pp: "taken" },
  ];

  it("按词库 id 识别动变库，按字段识别动变词", () => {
    expect(isIrregularBank("pirv")).toBe(true);
    expect(isIrregularBank("kirv")).toBe(true);
    expect(isIrregularBank("bimo")).toBe(false);
    expect(isIrregularWord(bank[0])).toBe(true);
    expect(isIrregularWord({ id: "x", en: "apple", cn: "苹果" })).toBe(false);
  });

  it("动变库只考选择题 / 默写题", () => {
    expect(testDimsForBank("pirv")).toEqual(["choice", "write"]);
    expect(testDimsForBank("kirv")).toEqual(["choice", "write"]);
    expect(normalizeDims(["write", "choice", "bad"])).toEqual(["choice", "write"]);
  });

  it("题干为原型；普通库题干规则不受影响", () => {
    expect(stemOf(bank[0], "choice")).toBe("go");
    expect(stemOf(bank[0], "write")).toBe("go");
    expect(stemOf({ id: "x", en: "apple", cn: "苹果" }, "m2w")).toBe("苹果");
  });

  it("选择题：选项是「过去式 / 过去分词」配对，含正确答案且不重复", () => {
    const q = makeQuestion(bank, bank[0], "choice");
    expect(q.answer).toBe("went / gone");
    expect(q.options).toHaveLength(4);
    expect(q.options).toContain("went / gone");
    expect(new Set(q.options).size).toBe(4);
    expect(q.options.every((o) => o.includes(" / "))).toBe(true);
  });

  it("默写题：两个空分别存过去式 / 过去分词", () => {
    const q = makeQuestion(bank, bank[1], "write");
    expect(q.options).toEqual([]);
    expect(q.blanks).toEqual(["was / were", "been"]);
  });

  it("默写判分接受「 / 」并列写法，忽略大小写", () => {
    expect(checkVariant("was", "was / were")).toBe(true);
    expect(checkVariant(" Were ", "was / were")).toBe(true);
    expect(checkVariant("been", "was / were")).toBe(false);
    expect(checkVariant("", "was / were")).toBe(false);
  });

  it("计划测试：每个词一题选择 + 一题默写", () => {
    const round = makeTestRound(bank, bank, testDimsForBank("pirv"), 3);
    expect(round).toHaveLength(8);
    for (const w of bank) {
      const dims = round.filter((q) => q.word.id === w.id).map((q) => q.dim).sort();
      expect(dims).toEqual(["choice", "write"]);
    }
  });
});

describe("checkAnswer", () => {
  it("忽略大小写与首尾空格", () => {
    expect(checkAnswer(" Apple ", "apple")).toBe(true);
    expect(checkAnswer("Apple", "banana")).toBe(false);
  });
});
