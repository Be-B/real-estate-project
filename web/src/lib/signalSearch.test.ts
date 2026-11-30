import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { WorkbenchBundle } from "./data";
import { SIGNAL_CAVEATS, signalSearchSummary, survivorVerdict } from "./signalSearch";

const bundle = JSON.parse(readFileSync(fileURLToPath(new URL("../../public/data/bundle.json", import.meta.url)), "utf-8")) as WorkbenchBundle;

describe("signal search is rebuilt from the bundle (appendix I, classifier measures only)", () => {
  const s = signalSearchSummary(bundle.signal_search)!;
  it("family 69, raw p<0.05 15, FDR survivors 6 (news 4, B0 2)", () => {
    expect([s.family, s.rawP, s.survive]).toEqual([69, 15, 6]);
    expect(s.survivors).toHaveLength(6);
    expect([s.survivorsOnNews, s.survivorsOnB0]).toEqual([4, 2]);
    expect(s.fdrPct).toBe(10);
  });
  it("measure names contain no label-model measure", () => {
    const measures = new Set(bundle.signal_search!.tests.map((t) => t.measure));
    expect([...measures].sort()).toEqual(["classifier_topic_tone", "lexicon", "location"]);
  });
  it("1-month MAE ranges derive from the tests", () => {
    expect(s.m1B0Mae?.map((v) => v.toFixed(2))).toEqual(["8.83", "9.17"]);
    expect(s.m1B1Mae?.map((v) => v.toFixed(2))).toEqual(["8.53", "8.95"]);
  });
  it("placebo: five shuffles, only the trade signal beats all of them", () => {
    expect(s.seeds).toBe(5);
    expect(s.placeboChecked).toHaveLength(4);
    expect(s.placeboPassed).toHaveLength(1);
    const t = s.placeboPassed[0];
    expect([t.target, t.horizon_months, t.model, t.measure]).toEqual(["trade", 6, "선형회귀", "lexicon"]);
  });
  it("the 1-month price survivors all failed the placebo, and tree gains are inside the shuffled range", () => {
    const price1 = s.survivors.filter((t) => t.target === "price" && t.horizon_months === 1 && t.diff < 0);
    expect(price1).toHaveLength(3);
    expect(price1.every((t) => t.placebo_pass === false)).toBe(true);
    const runs = s.shuffleRanges.filter((r) => r.run.startsWith("seoul-sig-h1"));
    for (const r of runs.filter((x) => x.model !== "선형회귀")) expect(r.original).toBeGreaterThanOrEqual(r.shuffled![0]);
  });
  it("3-month linear goes the other way and is labelled so", () => {
    const worse3 = s.survivors.filter((t) => t.target === "price" && t.horizon_months === 3);
    expect(worse3.map((t) => t.diff.toFixed(2))).toEqual(["0.95"]);
    expect(survivorVerdict(worse3[0]).text).toBe(SIGNAL_CAVEATS.worseVerdict);
  });
  it("every survivor gets a verdict derived from its own placebo flag", () => {
    for (const t of s.survivors) expect(survivorVerdict(t).text.length).toBeGreaterThan(1);
    expect(survivorVerdict({ item: 1, diff: -0.2, placebo_pass: false }).text).toBe(SIGNAL_CAVEATS.placeboFailVerdict);
    expect(survivorVerdict({ item: 2, diff: -0.2, placebo_pass: true }).text).toBe(SIGNAL_CAVEATS.placeboPassVerdict);
  });
});
