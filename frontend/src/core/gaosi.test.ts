import { describe, expect, it } from "vitest";
import { questionCount, starsText, type GaosiLecture } from "./gaosi";

const lecture: GaosiLecture = {
  no: 301,
  slug: "301",
  title: "四则运算一",
  kind: "questions",
  sections: [
    { name: "兴趣篇", questions: [{ id: "301-X-01" } as never] },
    { name: "拓展篇", questions: [{ id: "301-T-01" } as never, { id: "301-T-02" } as never] },
    { name: "超越篇" },
  ],
};

describe("gaosi 展示辅助", () => {
  it("questionCount 累计各篇题目，阅读专题为 0", () => {
    expect(questionCount(lecture)).toBe(3);
    expect(questionCount({ ...lecture, sections: [{ name: "阅读", paragraphs: [] }] })).toBe(0);
  });

  it("starsText 只按难度输出星号，0 星不占位", () => {
    expect(starsText(0)).toBe("");
    expect(starsText(1)).toBe("★");
    expect(starsText(3)).toBe("★★★");
  });
});
