import { describe, expect, it } from "vitest";
import type { ReadingData } from "./reading";
import { countFullOnly, mergeReadingCatalog, type FullIndex } from "./readingFull";

const reading: ReadingData = {
  grammar: { book: "b", days: [] },
  books: [
    { id: "t1", name: "Trainer 1", desc: "a" },
    { id: "t2", name: "Trainer 2", desc: "b" },
  ],
  tests: [
    {
      no: 101, book: "t1", title: "Test 1",
      parts: [{ part: 1, kind: "短文本理解", focus: "", sentences: [] }],
    },
    {
      no: 1, book: "t2", title: "Test 1",
      parts: [
        { part: 1, kind: "短文本理解", focus: "", sentences: [] },
        { part: 2, kind: "信息匹配", focus: "", sentences: [] },
      ],
    },
  ],
  meta: { sentences: 0, gq: 0, points_covered: 0, built: "" },
};

const index: FullIndex = {
  schema: 1, exam: "pet", books: [
    { id: "t1", name: "Trainer 1", desc: "a", fullOnly: false },
    { id: "t2", name: "Trainer 2", desc: "b", fullOnly: false },
    { id: "teen1", name: "PET 真题 1（校园版）", desc: "仅全文", fullOnly: true },
  ],
  tests: [
    { no: 101, book: "t1", title: "Test 1", sentence: true, full: true, fullOnly: false, partCount: 6, url: "/data/reading-full/101.json" },
    { no: 1, book: "t2", title: "Test 1", sentence: true, full: true, fullOnly: false, partCount: 6, url: "/data/reading-full/1.json" },
    { no: 201, book: "teen1", title: "Test 1", sentence: false, full: true, fullOnly: true, partCount: 6, url: "/data/reading-full/201.json" },
  ],
  meta: { tests: 3, parts: 18, built: "" },
};

describe("mergeReadingCatalog", () => {
  it("句子套题标出全文入口，仅全文套题追加到书目", () => {
    const books = mergeReadingCatalog(reading, index);
    expect(books.map((b) => b.id)).toEqual(["t1", "t2", "teen1"]);
    const t1 = books[0].tests[0];
    expect(t1.hasFull).toBe(true);
    expect(t1.fullOnly).toBe(false);
    expect(t1.partCount).toBe(6);
    const teen = books[2];
    expect(teen.fullOnly).toBe(true);
    expect(teen.tests).toHaveLength(1);
    expect(teen.tests[0].fullOnly).toBe(true);
    expect(teen.tests[0].parts).toEqual([]);
    expect(teen.tests[0].partCount).toBe(6);
    expect(books[0].sentCount).toBe(0);
    expect(countFullOnly(books)).toBe(1);
  });

  it("索引缺失时退化为原有书目", () => {
    const books = mergeReadingCatalog(reading, null);
    expect(books.map((b) => b.id)).toEqual(["t1", "t2"]);
    expect(books[1].tests[0].hasFull).toBe(false);
    expect(countFullOnly(books)).toBe(0);
  });
});
