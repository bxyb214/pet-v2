import { describe, expect, it } from "vitest";
import { answerPlan } from "./gaosiAnswer";
import { stemParts, type StemPart } from "./gaosiStem";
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

function answer(...values: string[]): GaosiQuestion["solution"] {
  return {
    knowledge: "", analysis: "", steps: [], verification: "",
    answer: values, official_match: "一致",
  };
}

function blanks(parts: StemPart[]) {
  return parts.filter((p): p is Extract<StemPart, { kind: "blank" }> => p.kind === "blank");
}

function joined(parts: StemPart[]): string {
  return parts.map((p) => (p.kind === "text" ? p.text : p.kind === "break" ? "\n" : "＿")).join("");
}

describe("gaosiStem 题干内嵌空", () => {
  it("多个小问：每个小问后内嵌，表达式补等号", () => {
    const item = q({
      text: "计算：",
      items: [
        { index: 1, text: "28+72" },
        { index: 2, text: "123+177" },
        { index: 3, text: "220+780" },
      ],
      solution: answer("100", "300", "1000"),
    });
    const parts = stemParts(item, answerPlan(item));
    expect(blanks(parts).map((b) => b.index)).toEqual([0, 1, 2]);
    expect(parts.filter((p) => p.kind === "break")).toHaveLength(3);
    const text = joined(parts);
    expect(text).toContain("(1) 28+72 = ＿");
    expect(text).toContain("(2) 123+177 = ＿");
    expect(text).toContain("(3) 220+780 = ＿");
  });

  it("单问答案直接接在题干末尾", () => {
    const item = q({ text: "3 天吃多少块巧克力蛋糕？", solution: answer("15块") });
    const parts = stemParts(item, answerPlan(item));
    expect(blanks(parts)).toHaveLength(1);
    expect(joined(parts)).toBe("3 天吃多少块巧克力蛋糕？ ＿");
  });

  it("(1)(2) 小问标记：每段末尾内嵌", () => {
    const item = q({ text: "(1)求甲 (2)求乙", solution: answer("10", "20") });
    const parts = stemParts(item, answerPlan(item));
    expect(blanks(parts).map((b) => b.index)).toEqual([0, 1]);
    expect(joined(parts)).toBe("(1)求甲＿ (2)求乙＿");
  });

  it("多个问号：每个问句后内嵌", () => {
    const item = q({
      text: "甲是多少？乙是多少？",
      solution: answer("1", "2"),
    });
    const parts = stemParts(item, answerPlan(item));
    expect(blanks(parts).map((b) => b.index)).toEqual([0, 1]);
    expect(joined(parts)).toBe("甲是多少？＿乙是多少？＿");
  });

  it("字面（ ）空位：数量一致时原位替换", () => {
    const item = q({ text: "填（ ）和（ ）", solution: answer("1", "2") });
    const parts = stemParts(item, answerPlan(item));
    expect(blanks(parts).map((b) => b.index)).toEqual([0, 1]);
    expect(joined(parts)).toBe("填＿和＿");
  });

  it("没有可定位标记：空追加在题干末尾并编号", () => {
    const item = q({ text: "把答案填在表格里", solution: answer("1", "2", "3") });
    const parts = stemParts(item, answerPlan(item));
    expect(blanks(parts).map((b) => b.label)).toEqual(["1", "2", "3"]);
    expect(joined(parts)).toBe("把答案填在表格里 ＿；＿；＿");
  });

  it("小问只是题干的复述时不重复展示", () => {
    const item = q({
      text: "计算：364-(476-187)+213-(324-236)-150。",
      items: [{ index: 1, text: "364-(476-187)+213-(324-236)-150" }],
      solution: answer("50"),
    });
    const parts = stemParts(item, answerPlan(item));
    expect(joined(parts).match(/364-\(476-187\)/g)).toHaveLength(1);
    expect(blanks(parts)).toHaveLength(1);
  });

  it("选择题只返回题干，选项由组件单独渲染", () => {
    const item = q({
      text: "正三角形,正方形和正五边形中,哪个图形的内角最大",
      solution: answer("正五边形（内角108°）"),
    });
    const parts = stemParts(item, answerPlan(item));
    expect(blanks(parts)).toHaveLength(0);
    expect(joined(parts)).toBe(item.text);
  });

  it("文字答案不生成输入空", () => {
    const item = q({
      text: "哪个书柜里的书多一些？",
      solution: answer("四个书柜同样多"),
    });
    const parts = stemParts(item, answerPlan(item));
    expect(blanks(parts)).toHaveLength(0);
    expect(joined(parts)).toBe("哪个书柜里的书多一些？");
  });
});
