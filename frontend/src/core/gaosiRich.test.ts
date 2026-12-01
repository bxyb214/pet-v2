import { describe, expect, it } from "vitest";
import {
  legacyStemToRich, orderedStemSlots, richHtmlText, richStemBlocks,
  sanitizeRichHtml, slotDisplayAnswer, slotIdsInHtml,
} from "./gaosiRich";
import type { GaosiQuestion, GaosiStem } from "./gaosi";
import { answerPlan } from "./gaosiAnswer";

function q(partial: Partial<GaosiQuestion>): GaosiQuestion {
  return {
    id: "301-X-01",
    section: "兴趣篇",
    number: 1,
    stars: 1,
    text: "计算：",
    items: [],
    images: [],
    ...partial,
  };
}

describe("gaosiRich 清洗", () => {
  it("保留白名单标签与占位，丢弃脚本和事件属性", () => {
    const html = '<p onclick="x()">前<strong>粗</strong><span data-gaosi-slot="s1"></span>后</p>';
    expect(sanitizeRichHtml(html)).toBe(
      '<p>前<strong>粗</strong><span data-gaosi-slot="s1"></span>后</p>',
    );
    expect(sanitizeRichHtml('<script>alert(1)</script><p>安全</p>')).toBe("<p>安全</p>");
    expect(sanitizeRichHtml('<img src=x onerror="x()"><p>图</p>')).toBe("<p>图</p>");
    expect(sanitizeRichHtml('<span style="color:red">普通</span>')).toBe("普通");
  });

  it("非法占位 id 只保留外壳内容", () => {
    expect(sanitizeRichHtml('<p><span data-gaosi-slot="bad id">x</span></p>')).toBe("<p>x</p>");
  });

  it("按出现顺序读取占位 id", () => {
    const html = '<p><span data-gaosi-slot="b"></span><span data-gaosi-slot="a"></span></p>';
    expect(slotIdsInHtml(html)).toEqual(["b", "a"]);
  });
});

describe("gaosiRich 拆块", () => {
  it("段落内按占位切成 html / slot 片段", () => {
    const blocks = richStemBlocks('<p>甲<span data-gaosi-slot="a"></span>乙</p>');
    expect(blocks).toHaveLength(1);
    expect(blocks[0].parts).toEqual([
      { kind: "html", html: "甲" },
      { kind: "slot", id: "a" },
      { kind: "html", html: "乙" },
    ]);
  });

  it("多个段落与换行都保留", () => {
    const blocks = richStemBlocks("<p>第一段</p><p>第二段<br>换行</p>");
    expect(blocks).toHaveLength(2);
    expect(blocks[1].parts).toEqual([{ kind: "html", html: "第二段<br>换行" }]);
  });
});

describe("gaosiRich 占位配置", () => {
  it("按题干顺序排列，忽略多余配置并兜底缺失配置", () => {
    const stem: GaosiStem = {
      html: '<p><span data-gaosi-slot="b"></span><span data-gaosi-slot="a"></span></p>',
      slots: [
        { id: "a", kind: "blank", answers: ["1"], options: [], correct: 0 },
        { id: "b", kind: "choice", answers: [], options: ["甲", "乙"], correct: 1 },
        { id: "ghost", kind: "blank", answers: ["9"], options: [], correct: 0 },
      ],
    };
    const ordered = orderedStemSlots(stem);
    expect(ordered.map((s) => s.id)).toEqual(["b", "a"]);
    expect(slotDisplayAnswer(ordered[0])).toBe("B. 乙");
    expect(slotDisplayAnswer(ordered[1])).toBe("1");
  });
});

describe("gaosiRich 旧题转富文本", () => {
  it("填空题沿用现有空位并带上答案", () => {
    const item = q({
      text: "28+72=",
      solution: {
        knowledge: "", analysis: "", steps: [], verification: "",
        answer: ["100"], official_match: "一致",
      },
    });
    const stem = legacyStemToRich(item, answerPlan(item));
    expect(slotIdsInHtml(stem.html)).toEqual(["s1"]);
    expect(stem.slots).toEqual([
      { id: "s1", kind: "blank", answers: ["100"], options: [], correct: 0 },
    ]);
    expect(richHtmlText(stem.html)).toBe("28+72=");
  });

  it("保留原答案里的单位与写法", () => {
    const item = q({
      text: "一共多少块？",
      solution: {
        knowledge: "", analysis: "", steps: [], verification: "",
        answer: ["15块"], official_match: "一致",
      },
    });
    const stem = legacyStemToRich(item, answerPlan(item));
    expect(stem.slots[0].answers).toEqual(["15块"]);
  });

  it("选择题转成一个选择占位并保留选项与正确项", () => {
    const item = q({
      text: "下面哪个算式正确？A.1+1=3 B.1+1=2",
      solution: {
        knowledge: "", analysis: "", steps: [], verification: "",
        answer: ["B"], official_match: "一致",
      },
    });
    const stem = legacyStemToRich(item, answerPlan(item));
    expect(stem.slots).toEqual([
      { id: "s1", kind: "choice", answers: [], options: ["1+1=3", "1+1=2"], correct: 1 },
    ]);
    expect(stem.html.startsWith("<p>下面哪个算式正确？")).toBe(true);
  });

  it("文字答案题不生成占位", () => {
    const item = q({
      text: "哪个书柜里的书多一些？",
      solution: {
        knowledge: "", analysis: "", steps: [], verification: "",
        answer: ["四个书柜同样多"], official_match: "一致",
      },
    });
    const stem = legacyStemToRich(item, answerPlan(item));
    expect(stem.slots).toEqual([]);
    expect(slotIdsInHtml(stem.html)).toEqual([]);
  });
});
