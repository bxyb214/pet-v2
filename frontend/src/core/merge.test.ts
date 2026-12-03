import { describe, expect, it } from "vitest";
import {
  mergeMastery,
  mergeMistakes,
  mergeProgress,
  mergePlan,
  mergePlanCompletions,
  mergeSyncData,
  mergeCustomWords,
  mergeCustomSentences,
} from "./merge";

describe("mergeMastery 并集", () => {
  it("dims 并集 + 单侧保留", () => {
    const out = mergeMastery(
      [{ word_id: "w1", mastered_dims: ["spell"] }],
      [
        { word_id: "w1", mastered_dims: ["w2m"] },
        { word_id: "w2", mastered_dims: [] },
      ],
    );
    expect(Object.fromEntries(out.map((r) => [r.word_id, r.mastered_dims]))).toEqual({
      w1: ["spell", "w2m"],
      w2: [],
    });
  });
});

describe("mergeMistakes 取欠得多", () => {
  it("dims 并集、stage 取小、due 取早、repeats 取小", () => {
    const out = mergeMistakes(
      [{ word_id: "w1", dims: ["spell"], stage: 3, due_at: "2026-12-01", repeats: 2 }],
      [{ word_id: "w1", dims: ["w2m"], stage: 1, due_at: "2026-11-25", repeats: 0 }],
    );
    expect(out[0]).toEqual({
      word_id: "w1",
      dims: ["spell", "w2m"],
      stage: 1,
      due_at: "2026-11-25",
      repeats: 0,
    });
  });

  it("单侧直接保留", () => {
    const out = mergeMistakes(
      [{ word_id: "w1", dims: ["spell"], stage: 2, due_at: "2026-12-01", repeats: 1 }],
      [{ word_id: "w2", dims: [], stage: 0, due_at: "", repeats: 0 }],
    );
    expect(new Set(out.map((r) => r.word_id))).toEqual(new Set(["w1", "w2"]));
  });
});

describe("mergeProgress", () => {
  it("seen 并集 + idx 取大", () => {
    const out = mergeProgress(
      [{ key: "r101", seen: ["q1", "q2"], idx: 3 }],
      [{ key: "r101", seen: ["q2", "q3"], idx: 5 }],
    );
    expect(out[0].seen).toEqual(["q1", "q2", "q3"]);
    expect(out[0].idx).toBe(5);
  });
});

describe("mergePlan", () => {
  it("days_done 并集", () => {
    expect(
      mergePlan(
        { length: 30, days_done: ["1", "2"], reading_length: 0, reading_days_done: [] },
        { length: 30, days_done: ["2", "3"], reading_length: 0, reading_days_done: [] },
      ),
    ).toEqual({
      length: 30,
      days_done: ["1", "2", "3"],
      study_days_done: [],
      reading_length: 0,
      reading_days_done: [],
      reading_books: [],
      banks: [],
      bank_dims: {},
      word_shuffle: false,
      word_silent: false,
      completions: [],
      plan_updated_at: 0,
      reading_updated_at: 0,
    });
  });

  it("阅读计划独立合并：days 并集 + length 取非 0", () => {
    expect(
      mergePlan(
        { length: 30, days_done: [], reading_length: 20, reading_days_done: ["1"] },
        { length: 0, days_done: [], reading_length: 0, reading_days_done: ["2"] },
      ),
    ).toEqual({
      length: 30,
      days_done: [],
      study_days_done: [],
      reading_length: 20,
      reading_days_done: ["1", "2"],
      reading_books: [],
      banks: [],
      bank_dims: {},
      word_shuffle: false,
      word_silent: false,
      completions: [],
      plan_updated_at: 0,
      reading_updated_at: 0,
    });
  });

  it("删除计划（时间戳更新）覆盖服务端旧计划，不再被并回来", () => {
    const out = mergePlan(
      { length: 30, days_done: ["1", "2"], reading_length: 0, reading_days_done: [], plan_updated_at: 100 },
      { length: 0, days_done: [], reading_length: 0, reading_days_done: [], plan_updated_at: 200 },
    );
    expect(out.length).toBe(0);
    expect(out.days_done).toEqual([]);
    expect(out.plan_updated_at).toBe(200);
  });

  it("新建计划时间戳更新：旧计划打卡被重置", () => {
    const out = mergePlan(
      { length: 30, days_done: ["1", "2"], reading_length: 0, reading_days_done: [], plan_updated_at: 100 },
      { length: 45, days_done: [], reading_length: 0, reading_days_done: [], plan_updated_at: 300 },
    );
    expect(out.length).toBe(45);
    expect(out.days_done).toEqual([]);
  });

  it("词汇与阅读时间戳互不影响：删词汇不丢阅读计划", () => {
    const out = mergePlan(
      {
        length: 30, days_done: ["1"], reading_length: 20, reading_days_done: ["1"],
        reading_books: ["t1"], plan_updated_at: 100, reading_updated_at: 100,
      },
      { length: 0, days_done: [], reading_length: 20, reading_days_done: ["1"], plan_updated_at: 200 },
    );
    expect(out.length).toBe(0);
    expect(out.reading_length).toBe(20);
    expect(out.reading_days_done).toEqual(["1"]);
    expect(out.reading_books).toEqual(["t1"]);
  });
});

describe("mergePlan · 学习完成天", () => {
  it("同代际 study_days_done 并集，且与 days_done 独立", () => {
    const out = mergePlan(
      { length: 30, days_done: ["1"], study_days_done: ["1"], reading_length: 0, reading_days_done: [] },
      { length: 30, days_done: ["2"], study_days_done: ["3"], reading_length: 0, reading_days_done: [] },
    );
    expect(out.days_done).toEqual(["1", "2"]);
    expect(out.study_days_done).toEqual(["1", "3"]);
  });

  it("新代际覆盖学习天；老数据缺失不丢服务端", () => {
    const reset = mergePlan(
      { length: 30, days_done: ["1"], study_days_done: ["1"], reading_length: 0, reading_days_done: [], plan_updated_at: 100 },
      { length: 0, days_done: [], study_days_done: [], reading_length: 0, reading_days_done: [], plan_updated_at: 200 },
    );
    expect(reset.study_days_done).toEqual([]);

    const kept = mergePlan(
      { length: 30, days_done: [], study_days_done: ["2"], reading_length: 0, reading_days_done: [] },
      { length: 30, days_done: [], reading_length: 0, reading_days_done: [] },
    );
    expect(kept.study_days_done).toEqual(["2"]);
  });

  it("去重并按数字排序", () => {
    const out = mergePlan(
      { length: 30, days_done: [], study_days_done: ["10", "2"], reading_length: 0, reading_days_done: [] },
      { length: 30, days_done: [], study_days_done: ["2", "1"], reading_length: 0, reading_days_done: [] },
    );
    expect(out.study_days_done).toEqual(["1", "2", "10"]);
  });
});

describe("mergePlan · 打乱顺序", () => {
  const base = { days_done: [], reading_length: 0, reading_days_done: [] };

  it("新代际整份覆盖；同代际客户端明确带值优先，老数据保留服务端", () => {
    const older = { ...base, length: 30, word_shuffle: false, plan_updated_at: 100 };
    const newer = { ...base, length: 30, word_shuffle: true, plan_updated_at: 200 };
    expect(mergePlan(older, newer).word_shuffle).toBe(true);

    const newerFalse = { ...base, length: 30, word_shuffle: false, plan_updated_at: 300 };
    expect(mergePlan(newerFalse, newer).word_shuffle).toBe(false);

    const same = { ...base, length: 30, word_shuffle: true, plan_updated_at: 200 };
    expect(mergePlan(same, { ...base, length: 30, word_shuffle: false, plan_updated_at: 200 })
      .word_shuffle).toBe(false);
    expect(mergePlan(same, { ...base, length: 30, plan_updated_at: 200 }).word_shuffle)
      .toBe(true);
  });
});

describe("mergePlan · 教材选择", () => {
  it("客户端非空以客户端为准（同一份计划的属性，不做并集）", () => {
    const out = mergePlan(
      { length: 0, days_done: [], reading_length: 20, reading_days_done: [], reading_books: ["t1", "t2"] },
      { length: 0, days_done: [], reading_length: 20, reading_days_done: [], reading_books: ["t1"] },
    );
    expect(out.reading_books).toEqual(["t1"]);
  });

  it("客户端没带（老版本）→ 保留服务端", () => {
    const out = mergePlan(
      { length: 0, days_done: [], reading_length: 20, reading_days_done: [], reading_books: ["t2"] },
      { length: 0, days_done: [], reading_length: 20, reading_days_done: [] },
    );
    expect(out.reading_books).toEqual(["t2"]);
  });
});

describe("mergePlan · 词库与题型", () => {
  it("新时间戳一方覆盖词库/题型", () => {
    const out = mergePlan(
      { length: 30, days_done: [], reading_length: 0, reading_days_done: [], banks: ["bimo", "gaopin"], bank_dims: { bimo: ["spell"], gaopin: ["m2w"] }, plan_updated_at: 100 },
      { length: 30, days_done: [], reading_length: 0, reading_days_done: [], banks: ["tongyi"], bank_dims: { tongyi: ["spell", "m2w"] }, plan_updated_at: 200 },
    );
    expect(out.banks).toEqual(["tongyi"]);
    expect(out.bank_dims).toEqual({ tongyi: ["m2w", "spell"] });
  });

  it("同代际客户端非空优先，客户端没带则保留服务端", () => {
    const base = { length: 30, days_done: [], reading_length: 0, reading_days_done: [], plan_updated_at: 200 };
    const out = mergePlan(
      { ...base, banks: ["bimo"], bank_dims: { bimo: ["spell"] } },
      { ...base, banks: ["gaopin"], bank_dims: { gaopin: ["m2w"] } },
    );
    expect(out.banks).toEqual(["gaopin"]);
    expect(out.bank_dims).toEqual({ gaopin: ["m2w"] });
    const kept = mergePlan({ ...base, banks: ["bimo"], bank_dims: { bimo: ["spell"] } }, base);
    expect(kept.banks).toEqual(["bimo"]);
    expect(kept.bank_dims).toEqual({ bimo: ["spell"] });
  });

  it("去重排序，空题型数组不保存", () => {
    const out = mergePlan(
      { length: 0, days_done: [], reading_length: 0, reading_days_done: [] },
      {
        length: 10, days_done: [], reading_length: 0, reading_days_done: [],
        banks: ["tongyi", "bimo", "tongyi"],
        bank_dims: { bimo: ["spell", "m2w", "spell"], tongyi: [] },
      },
    );
    expect(out.banks).toEqual(["bimo", "tongyi"]);
    expect(out.bank_dims).toEqual({ bimo: ["m2w", "spell"] });
  });
});

describe("mergeCustomSentences", () => {
  it("按 sid 去重并集，冲突服务端优先", () => {
    const out = mergeCustomSentences(
      [{ sid: "a", book: "t2", test_no: 1, part: 1, en: "Server side.", cn: "服务端", key: "", note: "" }],
      [
        { sid: "a", book: "t2", test_no: 1, part: 1, en: "Client side.", cn: "客户端", key: "", note: "" },
        { sid: "b", book: "t2", test_no: 1, part: 2, en: "Only client.", cn: "", key: "", note: "" },
      ],
    );
    expect(out.length).toBe(2);
    expect(out[0].sid).toBe("a");
    expect(out[0].en).toBe("Server side.");
    expect(out[1].sid).toBe("b");
  });
});

describe("mergeCustomWords", () => {
  it("按 word 小写并集，服务端优先", () => {
    const out = mergeCustomWords(
      [{ id: 1, word: "Shadow", pos: "n.", definition: "服务端修正版", example_en: "", example_cn: "" }],
      [
        { id: 9, word: "shadow", pos: "n.", definition: "客户端旧版", example_en: "", example_cn: "" },
        { id: 10, word: "apple", pos: "n.", definition: "苹果", example_en: "", example_cn: "" },
      ],
    );
    expect(out.map((w) => w.word.toLowerCase())).toEqual(["apple", "shadow"]);
    const byWord = Object.fromEntries(out.map((w) => [w.word.toLowerCase(), w]));
    expect(byWord.shadow.definition).toBe("服务端修正版");
    expect(byWord.apple.definition).toBe("苹果");
  });
});

describe("mergeSyncData 入口", () => {
  it("五类数据合并（含 custom_words）", () => {
    const out = mergeSyncData(
      { mastery: [], mistakes: [], progress: [], plan: { length: 0, days_done: [], reading_length: 0, reading_days_done: [] }, custom_words: [], custom_sentences: [] },
      {
        mastery: [{ word_id: "w1", mastered_dims: ["spell"] }],
        mistakes: [{ word_id: "w9", dims: ["w2m"], stage: 0, due_at: "", repeats: 0 }],
        progress: [{ key: "k", seen: [], idx: 0 }],
        plan: { length: 40, days_done: ["1"], reading_length: 0, reading_days_done: [] },
        custom_words: [{ id: 0, word: "apple", pos: "n.", definition: "苹果", example_en: "", example_cn: "" }],
      },
    );
    expect(out.mastery[0].word_id).toBe("w1");
    expect(out.mistakes[0].word_id).toBe("w9");
    expect(out.plan.length).toBe(40);
    expect(out.custom_words[0].word).toBe("apple");
  });
});

describe("mergePlan · 测验无声", () => {
  const base = { days_done: [], reading_length: 0, reading_days_done: [] };

  it("新代际覆盖；同代际客户端明确带值优先；老数据保留服务端", () => {
    const older = { ...base, length: 30, word_silent: false, plan_updated_at: 100 };
    const newer = { ...base, length: 30, word_silent: true, plan_updated_at: 200 };
    expect(mergePlan(older, newer).word_silent).toBe(true);

    const newerFalse = { ...base, length: 30, word_silent: false, plan_updated_at: 300 };
    expect(mergePlan(newerFalse, newer).word_silent).toBe(false);

    const same = { ...base, length: 30, word_silent: true, plan_updated_at: 200 };
    expect(mergePlan(same, { ...base, length: 30, word_silent: false, plan_updated_at: 200 })
      .word_silent).toBe(false);
    expect(mergePlan(same, { ...base, length: 30, plan_updated_at: 200 }).word_silent)
      .toBe(true);
  });
});

describe("mergePlanCompletions 完成记录", () => {
  it("按计划代际并集，同代际去重，不丢任何一边", () => {
    const srv = [{ gen: 100, at: 5000, days: 30 }];
    const cli = [
      { gen: 100, at: 6000, days: 30 },
      { gen: 200, at: 7000, days: 15 },
    ];
    expect(mergePlanCompletions(srv, cli)).toEqual([
      { gen: 100, at: 5000, days: 30 },
      { gen: 200, at: 7000, days: 15 },
    ]);
  });

  it("老数据没有代际：按天数去重；非法项丢弃", () => {
    expect(mergePlanCompletions(
      [{ gen: 0, at: 100, days: 30 }],
      [{ gen: 0, at: 200, days: 30 }, { gen: 0, at: 300, days: 0 }],
    )).toEqual([{ gen: 0, at: 100, days: 30 }]);
  });

  it("新建计划后旧完成记录仍在合并结果里", () => {
    const out = mergePlan(
      {
        length: 30, days_done: [], reading_length: 0, reading_days_done: [],
        completions: [{ gen: 100, at: 5000, days: 30 }], plan_updated_at: 100,
      },
      {
        length: 15, days_done: [], reading_length: 0, reading_days_done: [],
        plan_updated_at: 200,
      },
    );
    expect(out.completions).toEqual([{ gen: 100, at: 5000, days: 30 }]);
    expect(out.length).toBe(15);
  });
});
