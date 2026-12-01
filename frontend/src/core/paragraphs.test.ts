import { describe, expect, it } from "vitest";
import { paragraphsToHtml, splitParagraphs } from "./paragraphs";

describe("splitParagraphs", () => {
  it("段内硬换行合并，句末+大写起头处分段", () => {
    const text = [
      "to buy a boat and sail round the world. When they",
      "first told him of the plan, he was sad.",
      "The boat has two cabins",
      "and a small desk.",
    ].join("\n");
    expect(splitParagraphs(text)).toEqual([
      "to buy a boat and sail round the world. When they first told him of the plan, he was sad.",
      "The boat has two cabins and a small desk.",
    ]);
  });

  it("告示/信件：标题行与 From:/To: 强制开新段", () => {
    const text = [
      "School Badminton",
      "Club Membership",
      "If you'd like to join, sign below.",
      "Recycling",
      "Put paper in the green bin.",
    ].join("\n");
    expect(splitParagraphs(text)).toEqual([
      "School Badminton Club Membership If you'd like to join, sign below.",
      "Recycling Put paper in the green bin.",
    ]);

    const letter = ["really busy?", "Mum", "From:Library", "Summer reading", "challenge."].join("\n");
    expect(splitParagraphs(letter)).toEqual([
      "really busy?",
      "Mum",
      "From:Library Summer reading challenge.",
    ]);
  });

  it("补回句末标点后粘连的大小写空格，保留全大写标题", () => {
    const text = ["Friday (tomorrow).There are", "only 18 places.", "OUTDOOR COURTS", "All players need shoes."].join("\n");
    expect(splitParagraphs(text)).toEqual([
      "Friday (tomorrow). There are only 18 places.",
      "OUTDOOR COURTS All players need shoes.",
    ]);
  });

  it("空文本返回空数组", () => {
    expect(splitParagraphs("")).toEqual([]);
    expect(splitParagraphs("\n  \n")).toEqual([]);
  });
});

describe("paragraphsToHtml", () => {
  it("每段包成 p 并转义 HTML，供管理员编辑器初始化", () => {
    expect(paragraphsToHtml(["a & b", "<tag> don't"])).toBe(
      "<p>a &amp; b</p><p>&lt;tag&gt; don't</p>",
    );
    expect(paragraphsToHtml([])).toBe("");
  });
});
