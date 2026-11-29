import { describe, expect, it } from "vitest";
import { EASY_SUMMARIES } from "./easy";
import { STEPS } from "./steps";
import { STEP_VERDICTS } from "./verdicts";

describe("step verdict seals", () => {
  // Fixed protocol rules such as "5건 미만" may appear; result figures (%, %p, decimals) may not.
  it("stamp every step with a short seal that carries no result figures", () => {
    for (const s of STEPS) {
      const v = STEP_VERDICTS[s.n];
      expect(v, `step ${s.n}`).toBeDefined();
      for (const line of v.seal) expect(line.length, `step ${s.n} "${line}"`).toBeLessThanOrEqual(3);
      expect(v.seal.join("") + v.note, `step ${s.n}`).not.toMatch(/\d\s*%|\d\.\d/);
    }
  });

  it("agree with the null findings of the hypothesis steps", () => {
    expect(EASY_SUMMARIES[5].found).toContain("근거가 없었습니다");
    expect(STEP_VERDICTS[5].seal.join(" ")).toBe("근거 없음");
    expect(EASY_SUMMARIES[6].found).toContain("근거는 어느 설정에서도 없었습니다");
    expect(STEP_VERDICTS[6].seal.join(" ")).toBe("이득 미확인");
    expect(EASY_SUMMARIES[9].found).toContain("모두 기준을 넘지 못했습니다");
    expect(STEP_VERDICTS[9].seal.join(" ")).toBe("기준 미달");
  });
});
