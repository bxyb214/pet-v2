import { describe, expect, it } from "vitest";
import {
  answerPlan, canonicalAnswers, isAutoJudgeable, judgeResponse, normalizeAnswer,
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
