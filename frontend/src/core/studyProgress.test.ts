import { beforeEach, describe, expect, it } from "vitest";
import {
  clearStudyProgress, loadStudyReached, markStudyReached, pruneStudyProgress,
  studyProgressKey, studyProgressScope,
} from "./studyProgress";

beforeEach(() => {
  localStorage.clear();
});

describe("studyProgress（学习页本地临时进度）", () => {
  it("scope 含用户 + 计划代际 + 天；空用户不可用", () => {
    expect(studyProgressScope("felix", 123, 4)).toBe("study:felix:123:4");
    expect(studyProgressScope("", 123, 4)).toBe("");
    expect(studyProgressScope("felix", 123, 0)).toBe("");
    expect(studyProgressKey("study:felix:123:4")).toBe("pet_study_progress::study:felix:123:4");
  });

  it("按词库记录已翻到最后一张，重复标记幂等", () => {
    const scope = studyProgressScope("felix", 100, 2);
    markStudyReached(scope, "bimo");
    markStudyReached(scope, "gaopin");
    markStudyReached(scope, "bimo");
    expect([...loadStudyReached(scope)].sort()).toEqual(["bimo", "gaopin"]);
  });

  it("clear 清掉当天记录；空 scope 安全", () => {
    const scope = studyProgressScope("felix", 100, 2);
    markStudyReached(scope, "bimo");
    clearStudyProgress(scope);
    expect(loadStudyReached(scope).size).toBe(0);
    markStudyReached("", "bimo");
    clearStudyProgress("");
    expect(loadStudyReached("").size).toBe(0);
  });

  it("prune 只清本用户旧计划代际，保留当前代际与其他用户", () => {
    const current = studyProgressScope("felix", 200, 1);
    const old = studyProgressScope("felix", 100, 1);
    const other = studyProgressScope("admin", 100, 1);
    markStudyReached(current, "bimo");
    markStudyReached(old, "bimo");
    markStudyReached(other, "bimo");

    pruneStudyProgress("felix", 200);

    expect(loadStudyReached(current).has("bimo")).toBe(true);
    expect(loadStudyReached(old).size).toBe(0);
    expect(loadStudyReached(other).has("bimo")).toBe(true);
  });

  it("损坏的 JSON 视为空，不抛错", () => {
    const scope = studyProgressScope("felix", 100, 2);
    localStorage.setItem(studyProgressKey(scope), "{not json");
    expect(loadStudyReached(scope).size).toBe(0);
    markStudyReached(scope, "bimo");
    expect(loadStudyReached(scope).has("bimo")).toBe(true);
  });
});
