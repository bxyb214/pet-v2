import { describe, expect, it } from "vitest";
import { normalizePassageSpacing, normalizeTerm, termVariants, tokenizePassage } from "./textTokens";

function rebuild(text: string): string {
  return tokenizePassage(text).map((p) => p.lead + p.word + p.trail).join("");
}

describe("tokenizePassage", () => {
  it("把原文无损拆成词块", () => {
    const text = "Hello, world!\nDon't stop — it's well-known.";
    const pieces = tokenizePassage(text);
    expect(rebuild(text)).toBe(text);
    expect(pieces.map((p) => p.word)).toEqual([
      "Hello", "world", "Don't", "stop", "it's", "well-known",
    ]);
  });

  it("保留首尾空白与换行", () => {
    const text = "  line one\nline two  ";
    const pieces = tokenizePassage(text);
    expect(rebuild(text)).toBe(text);
    expect(pieces[0].lead).toBe("  ");
    expect(pieces[0].trail).toBe(" ");
    expect(pieces[1].trail).toBe("\n");
    expect(pieces[2].trail).toBe(" ");
    expect(pieces[3].trail).toBe("  ");
  });

  it("无单词时返回空数组", () => {
    expect(tokenizePassage("—— 123 ！")).toEqual([]);
    expect(tokenizePassage("")).toEqual([]);
  });

  it("单个词也能还原", () => {
    const text = "word";
    const pieces = tokenizePassage(text);
    expect(pieces).toEqual([{ lead: "", word: "word", trail: "" }]);
    expect(rebuild(text)).toBe(text);
  });
});

describe("normalizePassageSpacing", () => {
  it("给句末标点/右括号后粘连的大写词补空格", () => {
    expect(normalizePassageSpacing("left now.Practice evenings")).toBe("left now. Practice evenings");
    expect(normalizePassageSpacing("Friday (tomorrow).There are")).toBe("Friday (tomorrow). There are");
    expect(normalizePassageSpacing("(see below)This is")).toBe("(see below) This is");
  });

  it("不破坏缩写、小数与已有空格", () => {
    expect(normalizePassageSpacing("the U.S.A. is big")).toBe("the U.S.A. is big");
    expect(normalizePassageSpacing("only 3.5 left")).toBe("only 3.5 left");
    expect(normalizePassageSpacing("already fine. Good")).toBe("already fine. Good");
  });
});

describe("normalizeTerm", () => {
  it("去首尾标点、合并空白、弯引号转直引号、小写", () => {
    expect(normalizeTerm("  “Make   SURE”. ")).toBe("make sure");
    expect(normalizeTerm("Don’t")).toBe("don't");
    expect(normalizeTerm("…sports bag…")).toBe("sports bag");
    expect(normalizeTerm("   ")).toBe("");
  });

  it("termVariants 额外给出所有格原型", () => {
    expect(termVariants("Brown's")).toEqual(["brown's", "brown"]);
    expect(termVariants("make sure")).toEqual(["make sure"]);
    expect(termVariants(".")).toEqual([]);
  });
});
