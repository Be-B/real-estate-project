import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { PanelData, WorkbenchBundle } from "./data";
import { ciBelowZero, ciIncludesZero, ciPendingText, classifierVsLexicon, findClassifierHorizon, findHorizon, pick, headlineModels, horizonSummary, panelQuality, rollingDelta, seoulNewsSeries, youtubeSummary } from "./derived";

// Checks the derived figures against the numbers published in docs/research-results.md.
const dataDir = fileURLToPath(new URL("../../public/data/", import.meta.url));
const bundle = JSON.parse(readFileSync(dataDir + "bundle.json", "utf-8")) as WorkbenchBundle;
const panel = JSON.parse(readFileSync(dataDir + "panel.json", "utf-8")) as PanelData;

describe("panel quality matches research-results.md", () => {
  const q = panelQuality(panel);
  it("has 25 districts x 154 months and 7,700 completed queries", () => {
    expect(q.rows).toBe(3850);
    expect(q.months).toBe(154);
    expect(q.saleQueries + q.rentQueries).toBe(7700);
  });
  it("reports Seoul fallback 96.36% and missing direction 1.66%", () => {
    expect(((100 * q.seoulFallback) / q.rows).toFixed(2)).toBe("96.36");
    expect(((100 * q.newsMissing) / q.rows).toFixed(2)).toBe("1.66");
  });
  it("sums Seoul article counts to the 415,685 normalized articles", () => {
    expect(q.seoulArticles).toBe(bundle.news.articles);
    expect(q.seoulArticles).toBe(415685);
  });
  it("every missing price month is a low-trade month", () => {
    expect(q.missingPrice).toBe(q.missingPriceWithLowTrade);
  });
  it("builds a Seoul direction series with one value per month", () => {
    const s = seoulNewsSeries(panel);
    expect(s).toHaveLength(154);
  });
});

describe("YouTube summary matches research-results.md", () => {
  const y = youtubeSummary(bundle.youtube_aux);
  it("counts 81 of 82 months with 2025-02 missing", () => {
    expect(y?.monthsTotal).toBe(82);
    expect(y?.monthsAvailable).toBe(81);
    expect(y?.missingMonths.map((m) => m.month)).toEqual(["2025-02"]);
  });
  it("has mean 0.153 and range -0.052..0.353", () => {
    expect(y?.mean?.toFixed(3)).toBe("0.153");
    expect(y?.min?.toFixed(3)).toBe("-0.052");
    expect(y?.max?.toFixed(3)).toBe("0.353");
  });
  it("has 294 videos (277 collected) and 10,003 comments, unlabeled", () => {
    expect(y?.videos).toBe(294);
    expect(y?.collectedVideos).toBe(277);
    expect(y?.uniqueComments).toBe(10003);
    expect(y?.labeled).toBe(false);
  });
});

describe("model figures match research-results.md", () => {
  it("reproduces the holdout / rolling headline table", () => {
    const rows = headlineModels(bundle);
    const byKey = Object.fromEntries(rows.map((r) => [`${r.model}|${r.feature_group}`, r]));
    expect(byKey["과거 평균|baseline"].holdout?.toFixed(3)).toBe("23.193");
    expect(byKey["랜덤포레스트|S0"].holdout?.toFixed(3)).toBe("18.992");
    expect(byKey["XGBoost|B1"].rolling?.toFixed(3)).toBe("27.117");
    expect(byKey["XGBoost|B2"].holdout?.toFixed(3)).toBe("45.282");
  });
  it("reproduces rolling B1-B0 -0.433 and B2-B0 +0.490", () => {
    expect(rollingDelta(bundle, "XGBoost", "B1", "B0")?.toFixed(3)).toBe("-0.433");
    expect(rollingDelta(bundle, "XGBoost", "B2", "B0")?.toFixed(3)).toBe("0.490");
  });
  it("labels pending intervals with the effective block count", () => {
    const h12 = bundle.youtube_aux?.experiments?.find((e) => e.horizon_months === 12);
    expect(ciPendingText(h12!.comparison!.models![0])).toBe("신뢰구간 보류 (유효 블록 2개 < 5)");
  });
});

describe("exploratory horizons match research-results.md", () => {
  const h6 = findHorizon(bundle, 6)!;
  const h12 = findHorizon(bundle, 12)!;
  const s6 = horizonSummary(h6);
  const s12 = horizonSummary(h12);
  it("is marked exploratory with a notice", () => {
    expect(bundle.horizons?.status).toBe("exploratory");
    expect(bundle.horizons?.notice).toContain("탐색적");
  });
  it("6-month S0 trees beat the mean baseline with intervals below zero", () => {
    expect(s6.s0Rf?.mean_error_difference_pp.toFixed(3)).toBe("-1.345");
    expect(s6.s0Rf?.ci_95?.map((v) => v.toFixed(3))).toEqual(["-2.091", "-0.774"]);
    expect(s6.s0Xgb?.mean_error_difference_pp.toFixed(3)).toBe("-1.185");
    expect(s6.s0Xgb?.ci_95?.map((v) => v.toFixed(3))).toEqual(["-2.109", "-0.483"]);
    expect(s6.comparisons).toBe(13);
    expect(s6.meanBaseline?.toFixed(3)).toBe("10.903");
    expect(s6.blocks).toBe(8);
  });
  it("6-month news additions all include zero", () => {
    expect(s6.newsComparisons).toBe(6);
    expect(s6.newsIncludingZero).toBe(6);
  });
  it("6-month derived-feature tree models are worse than the mean baseline (+4.5~5.1)", () => {
    expect(s6.derivedTreesAllWorse).toBe(true);
    expect(s6.derivedTreeRange?.map((v) => v.toFixed(1))).toEqual(["4.5", "5.1"]);
  });
  it("12-month intervals are withheld with 3 blocks", () => {
    expect(s12.blocks).toBe(3);
    expect(s12.pending).toHaveLength(13);
    expect(ciPendingText(h12.vs_mean_baseline[0])).toBe("신뢰구간 보류 (유효 블록 3개 < 5)");
    expect(s12.meanBaseline?.toFixed(3)).toBe("14.100");
  });
  it("RQ1 by horizon matches the reported differences", () => {
    expect(h6.rq1.difference_pp.toFixed(2)).toBe("-2.63");
    expect(h6.rq1.block_ci_95?.map((v) => v.toFixed(2))).toEqual(["-6.55", "1.18"]);
    expect(h12.rq1.difference_pp.toFixed(2)).toBe("-0.36");
    expect(h12.rq1.block_ci_95?.map((v) => v.toFixed(2))).toEqual(["-5.40", "4.48"]);
  });
});

describe("Korean news classifier matches research-results.md", () => {
  const nc = bundle.news_classifier!;
  const c6 = findClassifierHorizon(bundle, 6)!;
  const c12 = findClassifierHorizon(bundle, 12)!;
  const c24 = findClassifierHorizon(bundle, 24)!;
  const f3 = (v?: number | null) => v?.toFixed(3);
  const ci3 = (ci?: [number, number] | null) => ci?.map((v) => v.toFixed(3));
  it("scores all 415,685 titles with the reported label counts, unvalidated", () => {
    expect(nc.status).toBe("exploratory");
    expect(nc.articles.normalized_after_dedupe).toBe(415685);
    expect(nc.articles.model_label_counts).toEqual({ neutral: 181720, negative: 124357, positive: 109608 });
    expect(nc.human_validation.labeled).toBe(false);
    expect((nc.seoul_fallback_share * 100).toFixed(2)).toBe("96.36");
  });
  it("RQ1 6-month reverse association with a block CI excluding zero", () => {
    expect(c6.rq1.difference_pp.toFixed(2)).toBe("-3.52");
    expect(c6.rq1.cohens_d?.toFixed(2)).toBe("-0.52");
    expect(c6.rq1.block_ci_95?.map((v) => v.toFixed(2))).toEqual(["-7.10", "-0.10"]);
    expect(ciBelowZero(c6.rq1.block_ci_95)).toBe(true);
    expect(c12.rq1.block_ci_95?.map((v) => v.toFixed(2))).toEqual(["-8.00", "5.01"]);
    expect(c12.rq1.difference_pp.toFixed(2)).toBe("-1.64");
    expect(c24.rq1.difference_pp.toFixed(2)).toBe("0.54");
    expect(c24.rq1.block_ci_95?.map((v) => v.toFixed(2))).toEqual(["-14.30", "14.67"]);
  });
  it("6-month new B1 - B0 intervals all include zero", () => {
    expect(f3(pick(c6.classifier_vs_b0, "선형회귀", "B1")?.mean_error_difference_pp)).toBe("-0.378");
    expect(ci3(pick(c6.classifier_vs_b0, "선형회귀", "B1")?.ci_95)).toEqual(["-1.209", "0.419"]);
    expect(ci3(pick(c6.classifier_vs_b0, "랜덤포레스트", "B1")?.ci_95)).toEqual(["-0.033", "1.940"]);
    expect(ci3(pick(c6.classifier_vs_b0, "XGBoost", "B1")?.ci_95)).toEqual(["-0.966", "1.914"]);
    expect(c6.classifier_vs_b0.filter((c) => c.feature_group === "B1").every((c) => ciIncludesZero(c.ci_95))).toBe(true);
  });
  it("random forest is significantly worse with the new index than with the lexicon", () => {
    expect(ci3(pick(c6.classifier_vs_lexicon, "랜덤포레스트", "B1")?.ci_95)).toEqual(["0.298", "1.969"]);
    expect(f3(pick(c6.classifier_vs_lexicon, "랜덤포레스트", "B1")?.mean_error_difference_pp)).toBe("1.098");
    expect(ci3(pick(c6.classifier_vs_lexicon, "랜덤포레스트", "B2")?.ci_95)).toEqual(["0.723", "2.090"]);
  });
  it("new B1 linear beats the mean baseline (-1.013 [-1.896, -0.514])", () => {
    const row = pick(c6.classifier_vs_mean_baseline, "선형회귀", "B1");
    expect(f3(row?.mean_error_difference_pp)).toBe("-1.013");
    expect(ci3(row?.ci_95)).toEqual(["-1.896", "-0.514"]);
  });
  it("monthly Seoul classifier and lexicon tones are positively correlated", () => {
    const { rows, seoulMonthlyR } = classifierVsLexicon(bundle, panel);
    expect(rows).toHaveLength(154);
    expect(seoulMonthlyR?.toFixed(2)).toBe("0.54");
  });
});
