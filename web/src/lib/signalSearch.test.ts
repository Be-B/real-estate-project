import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { WorkbenchBundle } from "./data";
import { SIGNAL_CAVEATS, signalSearchSummary, survivorVerdict } from "./signalSearch";

const bundle = JSON.parse(readFileSync(fileURLToPath(new URL("../../public/data/bundle.json", import.meta.url)), "utf-8")) as WorkbenchBundle;
const doc = readFileSync(fileURLToPath(new URL("../../../docs/research-results.md", import.meta.url)), "utf-8");
const section = doc.slice(doc.indexOf("## 신호 탐색 (가설 발굴, 탐색적)"), doc.indexOf("## 완료 범위와 남은 한계"));
const norm = (s: string) => s.replace(/\*\*/g, "").replace(/\s+/g, " ");
const text = norm(section);
const fmtRange = (r: [number, number]) => `${r[0].toFixed(2)}~${r[1].toFixed(2)}`;

describe("signal search matches the 신호 탐색 section of research-results.md", () => {
  const s = signalSearchSummary(bundle.signal_search)!;
  it("has the section in the doc", () => expect(section.length).toBeGreaterThan(500));
  it("family 69, raw p<0.05 18, FDR survivors 11 (news 9, B0 2)", () => {
    expect([s.family, s.rawP, s.survive]).toEqual([69, 18, 11]);
    expect(s.survivors).toHaveLength(11);
    expect([s.survivorsOnNews, s.survivorsOnB0]).toEqual([9, 2]);
    expect(text).toContain("69개 검정");
    expect(text).toContain("p<0.05는 18개");
    expect(text).toContain("11개(뉴스 쪽 9, B0 쪽 2)");
  });
  it("1-month MAE ranges derive from the bundle and equal the doc", () => {
    expect(text).toContain(`B0 ${fmtRange(s.m1B0Mae)}`);
    expect(text).toContain(`B1 ${fmtRange(s.m1B1Mae)}`);
    expect(text).toContain(`MAE ${SIGNAL_CAVEATS.meanMae1m})`);
  });
  it("placebo-passing linear signal is the doc's −0.19%p and comes from the bundle", () => {
    expect(text).toContain(SIGNAL_CAVEATS.placeboPassGain);
    expect(`−${Math.abs(s.linearPass!.diff).toFixed(2)}%p`).toBe(SIGNAL_CAVEATS.placeboPassGain);
    expect(s.linearPass!.measure).toBe("location");
  });
  it("5 of 6 price 1-month tests favour news, tree gains span −0.05 to −0.45", () => {
    expect(text).toContain("6개 중 5개");
    expect(s.treeSurv).toHaveLength(4);
    expect(s.treeGainRange!.map((v) => Math.abs(v).toFixed(2)).sort()).toEqual(["0.05", "0.45"]);
    expect(text).toContain("−0.05~−0.45%p");
  });
  it("3-month linear goes the other way (+0.38, +0.95)", () => {
    expect(s.worse3.map((t) => t.diff.toFixed(2)).sort()).toEqual(["0.38", "0.95"]);
    expect(text).toContain("+0.38, +0.95%p");
  });
  it("verdict wording is pinned to the doc", () => {
    expect(text).toContain("무작위로 섞은 가짜 변수로도 같은 크기로 재현");
    expect(text).toContain("가짜 변수 검사를 통과");
    expect(text).toContain("LLM 라벨 측정에서만");
    expect(text).toContain("사후 지식 가능성");
    expect(text).toContain("서울 공통 논조가 이끄는 신호로 1개월 늦춰도 대부분 유지");
    expect(text).toContain(SIGNAL_CAVEATS.trade6mNote);
    expect(text).toContain("1개 검정");
    expect(text).toContain(SIGNAL_CAVEATS.conclusion);
    expect(text).toContain(SIGNAL_CAVEATS.tradeVerdict);
    expect(text).toContain(SIGNAL_CAVEATS.hypothesisOnly);
  });
  it("every survivor gets a verdict", () => {
    for (const t of s.survivors) expect(survivorVerdict(t).text.length).toBeGreaterThan(1);
  });
});
