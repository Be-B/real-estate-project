import { describe, expect, it } from "vitest";
import { displayText, isLabelHash, labelForKey, nextUnlabeled, tokenFromHash } from "./labeling";

describe("labeling helpers", () => {
  it("reads the token only from the hash query", () => {
    expect(tokenFromHash("#/label?t=abc-_123")).toBe("abc-_123");
    expect(tokenFromHash("#/label")).toBeNull();
    expect(tokenFromHash("#/label?t=")).toBeNull();
    expect(tokenFromHash("#/label?x=1&t=zz")).toBe("zz");
  });
  it("recognizes the label route but not steps or explore", () => {
    expect(isLabelHash("#/label")).toBe(true);
    expect(isLabelHash("#/label?t=a")).toBe(true);
    expect(isLabelHash("#/labelx")).toBe(false);
    expect(isLabelHash("#/step/3")).toBe(false);
    expect(isLabelHash("")).toBe(false);
  });
  it("jumps to the next unlabeled item, wrapping around", () => {
    expect(nextUnlabeled(["상승", "", "중립", ""], 0)).toBe(1);
    expect(nextUnlabeled(["상승", "", "중립", ""], 1)).toBe(3);
    expect(nextUnlabeled(["", "하락", "중립", "상승"], 2)).toBe(0);
    expect(nextUnlabeled(["상승", "하락"], 0)).toBe(-1);
    expect(nextUnlabeled([], 0)).toBe(-1);
  });
  it("hides only the spreadsheet-safety apostrophe", () => {
    expect(displayText("'=합성")).toBe("=합성");
    expect(displayText("'-합성")).toBe("-합성");
    expect(displayText("'합성")).toBe("'합성");
    expect(displayText("합성")).toBe("합성");
  });
  it("maps keys 1/2/3 to the label order", () => {
    const labels = ["긍정", "부정", "중립"];
    expect(labelForKey("1", labels)).toBe("긍정");
    expect(labelForKey("3", labels)).toBe("중립");
    expect(labelForKey("4", labels)).toBeNull();
    expect(labelForKey("0", labels)).toBeNull();
    expect(labelForKey("a", labels)).toBeNull();
  });
});
