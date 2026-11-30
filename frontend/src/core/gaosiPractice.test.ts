import { describe, expect, it } from "vitest";
import {
  clearMistakes, emptyPractice, loadPractice, prefixStats, recordAttempt, removeMistake,
  savePractice, sectionStats, statsFor,
} from "./gaosiPractice";

const base = {
  qid: "301-X-01",
  no: 301,
  lectureTitle: "四则运算一",
  section: "兴趣篇",
  number: 1,
  answers: ["100"],
  correct: ["100"],
};

describe("gaosiPractice 做题记录", () => {
  it("答错入错题本，重做答对后移出，历史都保留", () => {
    let p = emptyPractice();
    p = recordAttempt(p, { ...base, status: "wrong" }, "2026-11-29T00:00:00Z");
    expect(p.mistakes).toHaveLength(1);
    expect(p.attempts[base.qid].status).toBe("wrong");
    expect(p.history).toHaveLength(1);
    expect(p.history[0]).toMatchObject({ qid: base.qid, status: "wrong", correct: ["100"] });

    p = recordAttempt(p, { ...base, status: "correct", answers: ["100"] }, "2026-11-29T01:00:00Z");
    expect(p.mistakes).toHaveLength(0);
    expect(p.attempts[base.qid].status).toBe("correct");
    expect(p.history).toHaveLength(2);
    expect(p.history[0]).toMatchObject({ status: "correct", at: "2026-11-29T01:00:00Z" });
  });

  it("手动移除错题不影响做题状态与历史", () => {
    let p = recordAttempt(emptyPractice(), { ...base, status: "wrong" });
    p = removeMistake(p, base.qid);
    expect(p.mistakes).toHaveLength(0);
    expect(p.attempts[base.qid].status).toBe("wrong");
    expect(p.history).toHaveLength(1);
  });

  it("清空错题本不删历史记录", () => {
    let p = recordAttempt(emptyPractice(), { ...base, status: "wrong" });
    p = recordAttempt(p, { ...base, qid: "301-X-02", status: "wrong" });
    expect(p.mistakes).toHaveLength(2);
    p = clearMistakes(p);
    expect(p.mistakes).toHaveLength(0);
    expect(p.history).toHaveLength(2);
  });

  it("讲次进度按 qid 前缀统计", () => {
    let p = emptyPractice();
    p = recordAttempt(p, { ...base, qid: "301-X-01", status: "correct" });
    p = recordAttempt(p, { ...base, qid: "301-X-02", status: "wrong" });
    p = recordAttempt(p, { ...base, qid: "302-X-01", status: "correct" });
    const st = prefixStats(p, 301, 32);
    expect(st).toEqual({ done: 2, correct: 1, wrong: 1, total: 32, percent: 6 });
    expect(statsFor(p, ["301-X-01", "301-X-02", "301-X-03"]).done).toBe(2);
  });

  it("按篇统计只算对应题号段", () => {
    let p = emptyPractice();
    p = recordAttempt(p, { ...base, qid: "301-X-01", status: "correct" });
    p = recordAttempt(p, { ...base, qid: "301-T-01", status: "wrong" });
    p = recordAttempt(p, { ...base, qid: "301-C-01", status: "correct" });
    expect(sectionStats(p, 301, "兴趣篇", 10)).toMatchObject({ done: 1, correct: 1, wrong: 0, total: 10 });
    expect(sectionStats(p, 301, "拓展篇", 14)).toMatchObject({ done: 1, correct: 0, wrong: 1 });
    expect(sectionStats(p, 301, "超越篇", 8)).toMatchObject({ done: 1, correct: 1 });
  });

  it("按账号持久化", () => {
    localStorage.clear();
    const p = recordAttempt(emptyPractice(), { ...base, status: "wrong" });
    savePractice(p, "alice");
    expect(loadPractice("alice").mistakes).toHaveLength(1);
    expect(loadPractice("alice").history).toHaveLength(1);
    expect(loadPractice("bob").mistakes).toHaveLength(0);
  });

  it("旧记录没有 history 字段时兼容", () => {
    localStorage.setItem(
      "pet_gaosi_practice:old",
      JSON.stringify({ attempts: {}, mistakes: [] }),
    );
    expect(loadPractice("old").history).toEqual([]);
  });
});
