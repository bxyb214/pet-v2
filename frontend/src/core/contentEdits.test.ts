import { describe, expect, it } from "vitest";
import type { GaosiLecture } from "./gaosi";
import type { ListeningData } from "./listening";
import type { PlanWord } from "./plan";
import {
  applyGaosiEdit, applyGaosiEdits, applyListeningEdits, applyWordEdits,
  type GaosiEdit, type ListeningEdit, type WordEdit,
} from "./contentEdits";

describe("单词修订合并", () => {
  it("按 bank + word_id 覆盖，未命中安全忽略", () => {
    const banks: Record<string, PlanWord[]> = {
      bimo: [
        { id: "b0", en: "accommodation", cn: "旧释义", pos: "n", phonetic: "/x/", example: "old" },
        { id: "b1", en: "address", cn: "地址" },
      ],
    };
    const edits: WordEdit[] = [
      {
        bank: "bimo", word_id: "b0", pos: "n.", cn: "住处；膳宿", phonetic: "/ə/",
        example: "We need a room.", example_cn: "我们需要一个房间。",
      },
      {
        bank: "bimo", word_id: "missing", pos: "v.", cn: "x", phonetic: "",
        example: "", example_cn: "",
      },
      {
        bank: "unknown", word_id: "b0", pos: "v.", cn: "x", phonetic: "",
        example: "", example_cn: "",
      },
    ];
    applyWordEdits(banks, edits);
    expect(banks.bimo[0]).toMatchObject({
      en: "accommodation", pos: "n.", cn: "住处；膳宿", phonetic: "/ə/",
      example: "We need a room.", example_cn: "我们需要一个房间。",
    });
    expect(banks.bimo[1].cn).toBe("地址");
  });
});

describe("听力修订合并", () => {
  it("覆盖 transcript 与指定句子的文本，时间轴不变", () => {
    const data = {
      books: [],
      tests: [{
        no: 1, book: "t1", title: "Test 1", duration: 0,
        parts: [{
          part: 1, qRange: "", label: "", kind: "picture", audio: "", duration: 0,
          transcript: "old",
          sentences: [{ t0: 0, t1: 1, text: "one", no: 1 }, { t0: 1, t1: 2, text: "two", no: 2 }],
          items: [],
        }],
      }],
      meta: { tests: 1, parts: 1, items: 0, items_by_kind: {}, sentences: 2, built: "" },
    } as unknown as ListeningData;
    const edits: ListeningEdit[] = [{
      test_no: 1, part: 1, transcript: "new",
      sentences: [{ i: 1, text: "second" }, { i: 99, text: "ignored" }],
    }];
    applyListeningEdits(data, edits);
    const part = data.tests[0].parts[0];
    expect(part.transcript).toBe("new");
    expect(part.sentences[0].text).toBe("one");
    expect(part.sentences[1]).toMatchObject({ t0: 1, t1: 2, text: "second" });
  });
});

describe("高思修订合并", () => {
  function lecture(): GaosiLecture {
    return {
      no: 301, slug: "301", title: "四则运算一", kind: "questions",
      sections: [{
        name: "兴趣篇",
        questions: [{
          id: "301-X-01", section: "兴趣篇", number: 1, stars: 1, text: "旧题干",
          items: [{ index: 1, text: "旧小问" }], images: [],
          solution: {
            knowledge: "旧知识点", analysis: "旧思路", steps: ["旧步骤"],
            verification: "旧验算", answer: ["旧答案"], official_match: "一致",
          },
        }],
      }],
    };
  }

  it("覆盖题干、小问、答案与解析字段", () => {
    const l = lecture();
    const edit: GaosiEdit = {
      question_id: "301-X-01",
      text: "计算：",
      items: [{ index: 1, text: "28+72" }],
      answer: ["100"],
      solution: {
        knowledge: "凑整法", analysis: "个位凑十", steps: ["28+72=100"], verification: "验算",
      },
    };
    applyGaosiEdits(l, [edit]);
    const q = l.sections[0].questions![0];
    expect(q.text).toBe("计算：");
    expect(q.items).toEqual([{ index: 1, text: "28+72" }]);
    expect(q.solution).toMatchObject({
      knowledge: "凑整法", analysis: "个位凑十", steps: ["28+72=100"],
      verification: "验算", answer: ["100"], official_match: "一致",
    });
  });

  it("合并富文本题干与答案占位", () => {
    const l = lecture();
    const edit: GaosiEdit = {
      question_id: "301-X-01",
      text: "计算：",
      items: [],
      answer: ["100"],
      solution: {
        knowledge: "", analysis: "", steps: [], verification: "",
      },
      stem: {
        html: '<p>计算：<span data-gaosi-slot="s1"></span></p>',
        slots: [{ id: "s1", kind: "blank", answers: ["100", "100分"], options: [], correct: 0 }],
      },
    };
    applyGaosiEdits(l, [edit]);
    const q = l.sections[0].questions![0];
    expect(q.stem).toEqual(edit.stem);
    edit.stem!.slots[0].answers.push("一百");
    expect(q.stem?.slots[0].answers).toEqual(["100", "100分"]);
  });

  it("原题没有解析时补一个空壳", () => {
    const l = lecture();
    const q = l.sections[0].questions![0];
    delete q.solution;
    applyGaosiEdit(q, {
      question_id: q.id, text: "题目", items: [], answer: ["1"],
      solution: { knowledge: "k", analysis: "a", steps: [], verification: "v" },
    });
    expect(q.solution).toMatchObject({
      knowledge: "k", analysis: "a", verification: "v", answer: ["1"], official_match: "",
    });
  });

  it("没有覆盖的题目保持不变", () => {
    const l = lecture();
    applyGaosiEdits(l, []);
    expect(l.sections[0].questions![0].text).toBe("旧题干");
  });
});
