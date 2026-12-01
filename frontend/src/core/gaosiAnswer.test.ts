import { describe, expect, it } from "vitest";
import {
  answerPlan, canonicalAnswers, isAutoJudgeable, judgeFields, judgeResponse, normalizeAnswer,
} from "./gaosiAnswer";
import type { GaosiQuestion } from "./gaosi";

function q(partial: Partial<GaosiQuestion>): GaosiQuestion {
  return {
    id: "301-X-01",
    section: "兴趣篇",
    number: 1,
    stars: 1,
    text: "计算",
    items: [],
    images: [],
    ...partial,
  };
}

describe("gaosiAnswer 归一化", () => {
  it("全角、空格、单位与运算符统一", () => {
    expect(normalizeAnswer(" ３天 ")).toBe("3");
    expect(normalizeAnswer("２０×５")).toBe("20*5");
    expect(normalizeAnswer("答案：100。")).toBe("100");
    expect(normalizeAnswer("5，10；15")).toBe("5;10;15");
    expect(normalizeAnswer("60°")).toBe("60");
  });
});

describe("gaosiAnswer 判分", () => {
  it("数值等价与小数量", () => {
    expect(judgeResponse("0.5", ["1/2"])).toBe(true);
    expect(judgeResponse("3天", ["3"])).toBe(true);
    expect(judgeResponse("4", ["3"])).toBe(false);
  });

  it("多个答案按分隔符逐项匹配", () => {
    expect(judgeResponse("100，300，1000", ["100", "300", "1000"])).toBe(true);
    expect(judgeResponse("100;300", ["100", "300", "1000"])).toBe(false);
  });

  it("多小问按小问拆成多个输入框", () => {
    const item = q({
      items: [{ index: 1, text: "A" }, { index: 2, text: "B" }],
      solution: {
        knowledge: "", analysis: "", steps: [], verification: "",
        answer: ["10", "20"], official_match: "一致",
      },
    });
    const plan = answerPlan(item);
    expect(plan.expected).toEqual([["10"], ["20"]]);
    expect(plan.auto).toBe(true);
  });

  it("多个答案按小问拆成多个输入框", () => {
    const item = q({
      solution: {
        knowledge: "", analysis: "", steps: [], verification: "",
        answer: ["42道", "16小时"], official_match: "一致",
      },
    });
    const plan = answerPlan(item);
    expect(plan.expected).toEqual([["42"], ["16"]]);
    expect(plan.auto).toBe(true);

    const item2 = q({
      solution: {
        knowledge: "", analysis: "", steps: [], verification: "",
        answer: ["(1)20个", "(2)21个"], official_match: "一致",
      },
    });
    const plan2 = answerPlan(item2);
    expect(plan2.expected).toEqual([["20"], ["21"]]);
    expect(plan2.auto).toBe(true);
  });

  it("题干有小问但只有一个答案时也拆框，交给自评", () => {
    const item = q({ text: "(1)求甲 (2)求乙", reference: { answers: ["见解析"], hint: "" } });
    const plan = answerPlan(item);
    expect(plan.expected).toHaveLength(2);
    expect(plan.auto).toBe(false);
  });

  it("没有答案时按题干小问数拆框", () => {
    const item = q({ text: "计算：(1)1+1；(2)2+2；(3)3+3", reference: { answers: [], hint: "" } });
    expect(answerPlan(item).expected).toHaveLength(3);
    expect(answerPlan(item).auto).toBe(false);
  });

  it("描述性答案交给自评", () => {
    expect(isAutoJudgeable(["见解析"])).toBe(false);
    expect(isAutoJudgeable(["答案不唯一"])).toBe(false);
    expect(isAutoJudgeable(["14种"])).toBe(true);
  });

  it("优先取详解答案，其次书末答案", () => {
    expect(canonicalAnswers(q({ solution: { answer: ["7"], knowledge: "", analysis: "", steps: [], verification: "", official_match: "" } }))).toEqual(["7"]);
    expect(canonicalAnswers(q({ reference: { answers: ["9"], hint: "" } }))).toEqual(["9"]);
  });
});

describe("gaosiAnswer 选择题", () => {
  function sol(answer: string[]) {
    return {
      knowledge: "", analysis: "", steps: [], verification: "",
      answer, official_match: "一致",
    };
  }

  it("枚举项几选一 → 选项为枚举项，按字母判分", () => {
    const item = q({
      text: "正三角形,正方形和正五边形中,哪个图形的内角最大",
      solution: sol(["正五边形（内角108°）"]),
    });
    const plan = answerPlan(item);
    expect(plan.options?.map((o) => [o.label, o.text])).toEqual([
      ["A", "正三角形"], ["B", "正方形"], ["C", "正五边形"],
    ]);
    expect(plan.expected).toEqual([["C"]]);
    expect(plan.auto).toBe(true);
    expect(judgeFields(["C"], plan)).toBe(true);
    expect(judgeFields(["A"], plan)).toBe(false);
  });

  it("题干提到 A–E、答案是字母时 → 字母选项", () => {
    const item = q({
      text: "将自然数从1开始顺次写在A,B,C,D,E这五个字母下面.问:208会出现在哪个字母下面？",
      reference: { answers: ["C字母下面"], hint: "" },
    });
    const plan = answerPlan(item);
    expect(plan.options?.map((o) => o.label)).toEqual(["A", "B", "C", "D", "E"]);
    expect(plan.expected).toEqual([["C"]]);
  });

  it("题干内联 A./B. 选项 → 拆成选项并保留选项前的题干", () => {
    const item = q({
      text: "下面哪个算式正确？A.1+1=3 B.1+1=2",
      solution: sol(["B"]),
    });
    const plan = answerPlan(item);
    expect(plan.options?.map((o) => [o.label, o.text])).toEqual([
      ["A", "1+1=3"], ["B", "1+1=2"],
    ]);
    expect(plan.stemText).toBe("下面哪个算式正确？");
    expect(plan.expected).toEqual([["B"]]);
  });

  it("数据显式 options 优先", () => {
    const item = q({
      text: "选择正确答案",
      options: ["3", "4", "5"],
      solution: sol(["4"]),
    });
    const plan = answerPlan(item);
    expect(plan.options?.map((o) => [o.label, o.text])).toEqual([
      ["A", "3"], ["B", "4"], ["C", "5"],
    ]);
    expect(plan.expected).toEqual([["B"]]);
  });

  it("解释性选项包含标准答案时也能匹配", () => {
    const item = q({
      text: "请你说一说他们是怎么想的？",
      options: ["逐个把书加起来", "四个书柜同样多：十位和个位组合相同", "只比十位", "只比个位"],
      solution: sol(["四个书柜同样多"]),
    });
    const plan = answerPlan(item);
    expect(plan.expected).toEqual([["B"]]);
    expect(plan.textAnswer).toBe(false);
  });

  it("只是「有多少种选择」或多选问法时不改为选择题", () => {
    const counting = q({
      text: "从甲,乙,丙3人中选出2人,有多少种选择？",
      solution: sol(["3种"]),
    });
    expect(answerPlan(counting).options).toBeUndefined();

    const multi = q({
      text: "A,B,C,D中哪些是偶数？",
      solution: sol(["A", "C"]),
    });
    expect(answerPlan(multi).options).toBeUndefined();
  });

  it("枚举项与答案对不上时退回填空", () => {
    const item = q({
      text: "苹果,香蕉和橘子中,哪个最甜",
      solution: sol(["西瓜"]),
    });
    expect(answerPlan(item).options).toBeUndefined();
  });
});

describe("gaosiAnswer 富文本占位", () => {
  const stem = {
    html: '<p>甲<span data-gaosi-slot="a"></span>乙<span data-gaosi-slot="b"></span></p>',
    slots: [
      { id: "a", kind: "blank" as const, answers: ["5", "五"], options: [], correct: 0 },
      {
        id: "b", kind: "choice" as const, answers: [],
        options: ["一样多", "不一样多"], correct: 0,
      },
    ],
  };

  it("按占位生成填空 / 选择作答位", () => {
    const plan = answerPlan(q({ stem }));
    expect(plan.slots?.map((s) => s.kind)).toEqual(["blank", "choice"]);
    expect(plan.expected).toEqual([["5", "五"], ["A"]]);
    expect(plan.canonical).toEqual(["5", "A. 一样多"]);
    expect(plan.auto).toBe(true);
    expect(plan.textAnswer).toBe(false);
  });

  it("填空接受任一可接受答案，选择按字母判分", () => {
    const plan = answerPlan(q({ stem }));
    expect(judgeFields(["5", "A"], plan)).toBe(true);
    expect(judgeFields(["五", "A"], plan)).toBe(true);
    expect(judgeFields(["6", "A"], plan)).toBe(false);
    expect(judgeFields(["5", "B"], plan)).toBe(false);
  });

  it("占位答案带小问前缀也能判分", () => {
    const plan = answerPlan(q({
      stem: {
        html: '<p>甲<span data-gaosi-slot="a"></span>乙<span data-gaosi-slot="b"></span></p>',
        slots: [
          { id: "a", kind: "blank", answers: ["(1)20个"], options: [], correct: 0 },
          { id: "b", kind: "blank", answers: ["(2)21个"], options: [], correct: 0 },
        ],
      },
    }));
    expect(judgeFields(["20", "21"], plan)).toBe(true);
    expect(plan.canonical).toEqual(["(1)20个", "(2)21个"]);
  });

  it("占位没有答案时交给自评", () => {
    const plan = answerPlan(q({
      stem: {
        html: '<p><span data-gaosi-slot="a"></span></p>',
        slots: [{ id: "a", kind: "blank", answers: [], options: [], correct: 0 }],
      },
    }));
    expect(plan.auto).toBe(false);
    expect(judgeFields([""], plan)).toBeNull();
  });

  it("富文本题干没有占位时按文字自评题处理", () => {
    const plan = answerPlan(q({
      stem: { html: "<p>请说明理由</p>", slots: [] },
    }));
    expect(plan.textAnswer).toBe(true);
    expect(plan.slots).toEqual([]);
  });
});

describe("gaosiAnswer 文字答案", () => {
  function sol(answer: string[]) {
    return {
      knowledge: "", analysis: "", steps: [], verification: "",
      answer, official_match: "一致",
    };
  }

  it("文字说明答案走自评", () => {
    const item = q({
      text: "哪个书柜里的书多一些？",
      solution: sol(["四个书柜同样多"]),
    });
    expect(answerPlan(item).textAnswer).toBe(true);
  });

  it("数字和带单位答案仍可输入", () => {
    expect(answerPlan(q({ solution: sol(["31笔"]) })).textAnswer).toBe(false);
    expect(answerPlan(q({ solution: sol(["(1)20个", "(2)21个"]) })).textAnswer).toBe(false);
    expect(answerPlan(q({ solution: sol(["26，30"]) })).textAnswer).toBe(false);
    expect(answerPlan(q({ solution: sol(["16条棱", "9个面"]) })).textAnswer).toBe(false);
  });

  it("文字与数字混合也走自评", () => {
    const item = q({
      solution: sol(["9种", "小高1分、墨莫9分；小高2分、墨莫8分"]),
    });
    expect(answerPlan(item).textAnswer).toBe(true);
  });
});
