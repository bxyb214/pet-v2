import { afterEach, describe, expect, it } from "vitest";
import {
  DEFAULT_MATH_GRADE, gradeKey, getMathGrade, parseMathGrade, setMathGrade,
} from "./mathGrade";

afterEach(() => {
  localStorage.clear();
});

describe("mathGrade 本地年级偏好", () => {
  it("只接受 3–6，其他值回退三年级", () => {
    expect(parseMathGrade("3")).toBe(3);
    expect(parseMathGrade("6")).toBe(6);
    expect(parseMathGrade("1")).toBe(DEFAULT_MATH_GRADE);
    expect(parseMathGrade("abc")).toBe(DEFAULT_MATH_GRADE);
    expect(parseMathGrade(null)).toBe(DEFAULT_MATH_GRADE);
  });

  it("按账号分区读写，互不覆盖", () => {
    setMathGrade(4, "alice");
    setMathGrade(6, "bob");
    expect(getMathGrade("alice")).toBe(4);
    expect(getMathGrade("bob")).toBe(6);
    expect(getMathGrade("carol")).toBe(DEFAULT_MATH_GRADE);
    expect(localStorage.getItem(gradeKey("alice"))).toBe("4");
  });
});
