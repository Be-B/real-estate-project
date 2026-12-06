import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { Comparison, PanelData, WorkbenchBundle } from "./data";
import { ciBelowZero, ciIncludesZero, ciPendingText, classifierVsLexicon, findClassifierHorizon, findHorizon, newsMeasureRuns, historyExtensionSummary, pick, headlineModels, horizonSummary, panelQuality, rollingDelta, seoulNewsSeries, youtubeSummary, rq3Summary, kpiSummary, featureGroupSummary, seasonalitySummary, shapSummary, effectBoundsSummary, dongMatchingSummary, opinionOnlySummary, sopmiSummary, locationMatchingSummary, formalTestsSummary, directionSummary, newsOnlyLocationSummary, featureAdditionsSummary, seoulTimeSeriesSummary, eventStudySummary, searchTrendsSummary } from "./derived";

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

describe("news measure runs", () => {
  it("expose only the classifier measure per horizon", () => {
    for (const h of [6, 12, 24]) expect(newsMeasureRuns(bundle, h).map((r) => r.key)).toEqual(["classifier"]);
    expect(newsMeasureRuns(bundle, 6)[0].vsB0).toBe(findClassifierHorizon(bundle, 6)!.classifier_vs_b0);
  });
});

describe("history extension (2011-) matches docs/improvement-protocol.md appendix", () => {
  const ext = bundle.history_extension!;
  const h = historyExtensionSummary(ext);
  const f3 = (v?: number | null) => v?.toFixed(3);
  const ci2 = (ci?: [number, number] | null) => ci?.map((v) => v.toFixed(2));
  it("is exploratory, evaluated baseline/S0/B0 only", () => {
    expect(ext.schema).toBe("history_extension.v1");
    expect(ext.status).toBe("exploratory");
    expect(ext.news_groups_evaluated).toBe(false);
    expect(h.panelStart).toBe("2011-01");
    expect(h.panelRows).toBe(4750);
  });
  it("CSV 2014 cross-check is exact on 6 columns x 300 district-months, building age nearly exact", () => {
    expect(h.crosscheck.districtMonths).toBe(300);
    expect(h.crosscheck.exactColumns).toBe(6);
    expect(h.crosscheck.checkedColumns).toBe(6);
    expect(h.crosscheck.ageMean?.toFixed(3)).toBe("0.017");
    expect(h.crosscheck.ageMax?.toFixed(2)).toBe("0.55");
    expect(h.firstContract).toBe("2011-01-01");
  });
  it("12 folds / 12 blocks: B0 trees beat the mean, S0 trees do not", () => {
    expect(h.folds).toBe(12);
    expect(h.blocks).toBe(12);
    expect(f3(h.primaryB0Rf?.mean_error_difference_pp)).toBe("-1.280");
    expect(ci2(h.primaryB0Rf?.ci_95)).toEqual(["-2.06", "-0.61"]);
    expect(f3(h.primaryB0Xgb?.mean_error_difference_pp)).toBe("-1.143");
    expect(ci2(h.primaryB0Xgb?.ci_95)).toEqual(["-1.94", "-0.41"]);
    expect(f3(h.primaryS0Rf?.mean_error_difference_pp)).toBe("-0.119");
    expect(f3(h.primaryS0Xgb?.mean_error_difference_pp)).toBe("-0.158");
    expect(f3(h.primaryS0Linear?.mean_error_difference_pp)).toBe("1.600");
    expect(ci2(h.primaryS0Linear?.ci_95)).toEqual(["0.80", "2.74"]);
    expect(h.primaryB0TreesBeatMean).toBe(true);
    expect(h.primaryS0TreesIncludeZero).toBe(true);
  });
  it("2022+ holdout: no model excludes zero; the S0 trees no longer beat the mean", () => {
    expect(h.holdoutNoModelExcludesZero).toBe(true);
    expect(f3(h.holdoutS0Rf?.mean_error_difference_pp)).toBe("0.051");
    expect(f3(h.holdoutS0Xgb?.mean_error_difference_pp)).toBe("-0.212");
    expect(f3(h.holdoutB0Rf?.mean_error_difference_pp)).toBe("0.116");
    expect(f3(h.holdoutB0Xgb?.mean_error_difference_pp)).toBe("-0.475");
    expect(h.holdoutBlocks).toBe(8);
    expect(h.h12Pending).toBe(true);
    expect(h.h12Blocks).toBe(3);
  });
  it("the historical-mean baseline itself depends on the training window", () => {
    expect(f3(h.trainingMeanShift?.mean_error_difference_pp)).toBe("0.812");
    expect(ci2(h.trainingMeanShift?.ci_95)).toEqual(["0.33", "1.23"]);
    expect(h.trainingFolds).toBe(9);
    expect(f3(h.holdoutMeanShift?.mean_error_difference_pp)).toBe("-0.646");
    expect(ci2(h.holdoutMeanShift?.ci_95)).toEqual(["-1.01", "-0.34"]);
    expect(f3(h.holdoutS0RfShift?.mean_error_difference_pp)).toBe("0.750");
    expect(f3(h.holdoutB0RfShift?.mean_error_difference_pp)).toBe("-5.179");
    expect(f3(h.holdoutB0XgbShift?.mean_error_difference_pp)).toBe("-6.258");
  });
});

describe("unfulfilled plan items match docs/research-results.md (기획안 미이행 항목)", () => {
  const f3 = (v?: number | null) => v?.toFixed(3);
  const ci = (v?: [number, number] | null, d = 3) => v?.map((x) => x.toFixed(d));
  it("RQ3: primary 24m lexicon does not reject, 6m rejects for two of three measures", () => {
    const r = rq3Summary(bundle.plan_tests)!;
    expect(r.tests).toBe(6);
    expect(r.primary.measure).toBe("lexicon");
    expect(r.primary.horizon_months).toBe(24);
    expect(r.primary.joint_wald.statistic.toFixed(2)).toBe("3.72");
    expect(f3(r.primary.joint_wald.p_value)).toBe("0.156");
    expect(r.primary.sample.rows).toBe(2709);
    expect(r.primary.sample.months).toBe(118);
    expect(r.h6AllReject).toBe(false);
    expect(r.h24NoneReject).toBe(true);
    expect(r.rejectCount).toBe(2);
    expect((100 * r.fallbackShare).toFixed(1)).toBe("98.0");
    expect(r.mostNegative.cluster_name).toBe("유형2");
    expect(r.mostNegative.news_tone_slope.toFixed(2)).toBe("-21.87");
    expect(ci(r.mostNegative.ci_95, 2)).toEqual(["-37.65", "-6.08"]);
  });
  it("RQ3 p-values of the sensitivity runs", () => {
    const r = rq3Summary(bundle.plan_tests)!;
    const p = (m: string, h: number) => f3(r.runs.find((x) => x.measure === m && x.horizon_months === h)?.joint_wald.p_value);
    expect(p("lexicon", 6)).toBe("0.028");
    expect(p("classifier", 24)).toBe("0.056");
    expect(p("classifier", 6)).toBe("0.019"); // doc prints 0.020 for 0.01948
    expect(p("classifier_location", 24)).toBe("0.205");
    expect(p("classifier_location", 6)).toBe("0.159");
    expect(r.runs.map((x) => x.measure).sort()).toEqual(["classifier", "classifier", "classifier_location", "classifier_location", "lexicon", "lexicon"]);
  });
  it("KPI: every trained model says buy, so precision equals the base rate", () => {
    const k = kpiSummary(bundle.plan_tests)!;
    expect(k.scope.district_months).toBe(748);
    expect(f3(k.baseRate)).toBe("0.623");
    expect(k.nearAllBuy).toBe(k.trainedCount);
    expect(k.primary?.buy_signals).toBe(748);
    expect(f3(k.primary?.precision)).toBe("0.623");
    expect(k.conventional.buy_signals).toBe(9);
    expect(f3(k.conventional.precision)).toBe("0.889");
    expect(f3(k.threshold)).toBe("0.738");
    expect(k.scope.primary_comparison.mean_advantage_difference_pp.toFixed(2)).toBe("4.29");
    expect(k.pooled.primary_comparison.mean_advantage_difference_pp.toFixed(2)).toBe("16.73");
    expect(k.pooled.district_months).toBe(1190);
    expect(k.blocks).toBe(1);
    expect(k.scope.primary_comparison.ci_95).toBeNull();
  });
  it("B0c: no effect; B0p: lowers B0 tree error at 6m but stays far worse than the mean and S0", () => {
    const g = featureGroupSummary(bundle.feature_groups, 6)!;
    expect(f3(g.c.xgb?.mean_error_difference_pp)).toBe("-0.001");
    expect(ci(g.c.rf?.ci_95)).toEqual(["-0.021", "-0.004"]);
    expect(Math.abs(g.c.lin?.mean_error_difference_pp ?? 1)).toBeLessThan(1e-9);
    expect(f3(g.p.xgb?.mean_error_difference_pp)).toBe("-1.180");
    expect(ci(g.p.xgb?.ci_95)).toEqual(["-1.804", "-0.721"]);
    expect(f3(g.p.rf?.mean_error_difference_pp)).toBe("-0.157");
    expect(f3(g.p.lin?.mean_error_difference_pp)).toBe("0.694");
    expect(ci(g.pRolling.xgb?.ci_95)).toEqual(["-0.384", "0.123"]);
    expect(g.b0pTreeMae.xgb?.toFixed(2)).toBe("14.16");
    expect(g.b0pTreeMae.rf?.toFixed(2)).toBe("14.69"); // doc 14.692; bundle keeps 6 significant digits
    expect(g.meanMae?.toFixed(3)).toBe("10.903");
    expect(g.s0Mae.map((v) => v.toFixed(1))).toEqual(["9.6", "9.8"]);
    expect(g.h.B0p.policy_events?.events).toBe(52);
    expect(g.h.B0p.policy_events?.direction_counts).toEqual({ tighten: 23, ease: 13, supply: 16 });
    expect(featureGroupSummary(bundle.feature_groups, 12)?.p.xgb?.ci_95).toBeNull();
  });
  it("STL: weak price seasonality, trade low in January and high in Jun-Jul", () => {
    const s = seasonalitySummary(bundle.eda_extras)!;
    expect(f3(s.priceTrend)).toBe("0.965");
    expect(f3(s.priceSeasonal)).toBe("0.128");
    expect(s.kwH.toFixed(2)).toBe("19.10");
    expect(f3(s.kwP)).toBe("0.059");
    expect(s.kwSignificant).toBe(false);
    expect(f3(s.tradeSeasonal)).toBe("0.275");
    expect(s.tradeLowest.month).toBe(1);
    expect(s.tradeLowest.pct.toFixed(0)).toBe("-22");
    expect(s.tradeHighest.month).toBe(7);
    expect(f3(s.tradeKwP)).toBe("0.081");
  });
  it("SHAP: news_tone ranks 7th with an inverse relation; refit matches saved predictions", () => {
    const sh = shapSummary(bundle.eda_extras)!;
    expect(sh.sh.refit_check.max_abs_difference).toBe(0);
    expect(sh.top3.map((r) => r.feature)).toEqual(["ret_12m", "rate_chg", "price_per_m2"]);
    expect(sh.news?.rank).toBe(7);
    expect(sh.news?.mean_abs_shap_pp.toFixed(2)).toBe("2.20");
    expect(sh.count?.mean_abs_shap_pp.toFixed(2)).toBe("0.04");
    expect(sh.years.map((y) => y.news_tone_mean_shap_pp.toFixed(2))).toEqual(["2.36", "0.50", "-0.42"]);
    expect(sh.inverse).toBe(true);
  });
});

describe("weakness follow-up blocks match research-results.md", () => {
  it("effect bounds: 30 news comparisons, one improving, max 2.36%p at classifier-location XGBoost B2", () => {
    const e = effectBoundsSummary(bundle.effect_bounds, bundle)!;
    expect(e.news.comparisons).toBe(30);
    expect(e.news.ci_excluding_zero_below).toBe(1);
    expect(e.news.ci_excluding_zero_above).toBe(2);
    expect(e.news.largest_compatible_improvement_pp.toFixed(2)).toBe("2.36");
    expect(e.news.median_compatible_improvement_pp.toFixed(2)).toBe("0.80");
    expect(`${e.news.at.measure} ${e.news.at.model} ${e.news.at.feature_group}`).toBe("분류 모델 지수(위치 개체명) XGBoost B2");
    expect(Math.round(e.news.largest_compatible_improvement_share * 100)).toBe(15);
    expect(e.newsRow?.reference_mae_pp.toFixed(2)).toBe("15.24");
    expect(e.meanMae?.toFixed(2)).toBe("10.90");
    expect(e.maxCaseMae).toBeCloseTo(12.88, 1);
    expect(e.maxCaseStillWorse).toBe(true);
    expect(e.youtube.largest_compatible_improvement_pp.toFixed(2)).toBe("0.31");
    expect((e.youtube.largest_compatible_improvement_share * 100).toFixed(1)).toBe("3.5");
    expect(e.newsRows.length + e.ytRows.length).toBe(33);
  });
  it("dong matching: fallback 96.4% -> 89.6%, all six vs B0 include 0", () => {
    const d = dongMatchingSummary(bundle.dong_matching, bundle)!;
    expect((d.fallbackBefore * 100).toFixed(1)).toBe("96.4");
    expect((d.fallbackAfter * 100).toFixed(1)).toBe("89.6");
    expect([d.districtRowsBefore, d.districtRowsAfter]).toEqual([140, 400]);
    expect(bundle.dong_matching?.false_positive_review.status).toBe("excluded_appendix_k");
    expect(d.droppedArticles).toBe(660);
    expect(d.excluding).toHaveLength(0);
    expect(d.first).toBeUndefined();
    expect(d.includingZero).toBe(6);
    expect(d.rq1?.difference_pp.toFixed(2)).toBe("-4.15");
    expect(ciBelowZero(d.rq1?.block_ci_95)).toBe(true);
    expect(d.rq3?.joint_wald.p_value.toFixed(3)).toBe("0.184");
  });
});

describe("news-only / YouTube-only models match research-results.md (뉴스만·유튜브만 모델)", () => {
  const o = opinionOnlySummary(bundle.opinion_only)!;
  const f = (v: number | null | undefined, d = 2) => (v === null || v === undefined ? "?" : v.toFixed(d));

  it("is a 6-month exploratory block with 3 measures, 8+8 news and 5 YouTube blocks", () => {
    expect(bundle.opinion_only?.schema).toBe("opinion_only.v1");
    expect(o.six.map((r) => r.label)).toEqual(["뉴스 사전 지수", "뉴스 분류 모델 위치 지수", "YouTube 모델 대리 지수"]);
    expect(o.news.map((r) => r.blocks)).toEqual([8, 8]);
    expect(o.yt.map((r) => r.blocks)).toEqual([5]);
  });

  it("MAE table rows (선형회귀 / 랜덤포레스트 / XGBoost)", () => {
    expect(o.six.map((r) => r.mae.map((m) => f(m.own)).join(" / "))).toEqual([
      "11.17 / 11.04 / 10.88",
      "11.74 / 11.71 / 11.72",
      "14.30 / 10.44 / 9.76",
    ]);
    expect(f(o.newsMeanMae)).toBe("10.90");
    expect(f(o.ytMeanMae)).toBe("9.80");
    expect(o.newsG0Range?.map((v) => f(v))).toEqual(["10.85", "10.87"]);
    expect(o.ytG0Range?.map((v) => f(v))).toEqual(["9.91", "10.11"]);
  });

  const near = (actual: (number | null | undefined)[], doc: number[]) =>
    expect(actual.map((v, i) => v !== null && v !== undefined && Math.abs(v - doc[i]) <= 0.0055)).toEqual(doc.map(() => true));
  const flat = (c: Comparison | undefined) => [c?.mean_error_difference_pp, c?.ci_95?.[0], c?.ci_95?.[1]];

  it("minus G0 with 95% block intervals", () => {
    const doc = [
      [0.415, -0.059, 0.999, 0.191, -0.447, 0.993, 0.041, -0.489, 0.623],
      [1.046, 0.217, 1.951, 0.974, 0.158, 1.791, 0.993, 0.181, 1.794],
      [4.214, 3.108, 4.99, 0.535, -0.351, 1.131, -0.212, -1.064, 0.422],
    ];
    const tol = (actual: (number | null | undefined)[], want: number[]) => expect(actual.map((v, i) => v !== null && v !== undefined && Math.abs(v - want[i]) <= 0.0011)).toEqual(want.map(() => true));
    o.six.forEach((r, i) => tol(r.vsG0.flatMap(flat), doc[i]));
    // news rows' − historical mean: the dictionary index includes 0 everywhere
    expect(o.news[0].vsMean.every((c) => c.ci_95 && c.ci_95[0] <= 0 && c.ci_95[1] >= 0)).toBe(true);
  });

  it("never beats G0 or the historical mean; the classifier-location news-only model and YouTube-only linear are significantly worse", () => {
    expect(o.comparisons).toBe(18);
    expect(o.betterThanG0OrMean).toBe(0);
    expect(o.ytWorse.map((w) => `${w.label} ${w.c.model}`)).toEqual(["YouTube 모델 대리 지수 선형회귀"]);
    expect(o.significantlyWorse.filter((w) => w.group === "N").every((w) => w.label === "뉴스 분류 모델 위치 지수")).toBe(true);
    expect(o.significantlyWorse.filter((w) => w.group === "N")).toHaveLength(3);
  });

  it("news-only beats tree B0 only because tree B0 failed after 2022; worse than linear B0", () => {
    expect(o.newsVsTreeB0.every((c) => c.ci_95 && c.ci_95[1] < 0)).toBe(true);
    expect(o.newsVsTreeB0.map((c) => Math.round(-c.mean_error_difference_pp))).toEqual([4, 5, 4, 4]);
    expect(o.treeB0MaeRange?.map((v) => f(v, 1))).toEqual(["14.8", "15.2"]);
    expect(f(o.linearB0Mae)).toBe("10.12");
    near(o.newsVsLinearB0.flatMap((r) => flat(r.c)), [1.01, 0.23, 2.17, 1.64, 0.98, 2.78]);
  });

  it("12 and 24 months: intervals withheld, news-only point estimates all worse than G0", () => {
    expect(o.h12NewsVsG0?.map((v) => f(v))).toEqual(["0.15", "2.06"]);
    expect(o.h24NewsVsG0?.map((v) => f(v))).toEqual(["3.57", "7.46"]);
    const long = bundle.opinion_only!.measures.flatMap((m) => m.horizons.filter((h) => h.horizon_months > 6).flatMap((h) => (m.opinion_group === "N" ? h.N_minus_G0 : h.Yo_minus_G0) ?? []));
    expect(long.every((c) => !c.ci_95 && c.mean_error_difference_pp > 0)).toBe(true);
  });
});

describe("SO-PMI automatic lexicon matches research-results.md (자동 구축한 감성 사전)", () => {
  const s = sopmiSummary(bundle.sopmi)!;
  it("is a failed measure: 207+207 words, skewed positive, every Seoul month positive so RQ1 is not computable", () => {
    expect(bundle.sopmi?.schema).toBe("sopmi.v1");
    expect([s.trainingTitles, s.posWords, s.negWords]).toEqual([236192, 207, 207]);
    expect(bundle.sopmi?.seeds.positive).toHaveLength(7);
    expect(bundle.sopmi?.seeds.negative).toHaveLength(7);
    expect((s.nonzeroShare * 100).toFixed(1)).toBe("84.7");
    expect([s.positiveArticles, s.negativeArticles]).toEqual([333387, 18613]);
    expect([s.seoulMonths, s.seoulPositiveMonths]).toEqual([154, 154]);
    expect(s.rq1Status).toBe("insufficient_polarity_groups");
    expect(s.rq1NegativeMonths).toBe(0);
    expect([...s.genericInPositive].sort()).toEqual(["규제", "매매", "아파트", "정부"]);
  });
  it("negative top words are plausible", () => {
    const neg = s.topNegative.map((w) => w.word);
    for (const w of ["장기", "늪", "먹구름", "깡통", "붕괴", "얼어붙", "빙하기"]) expect(neg).toContain(w);
  });
  it("6-month B1/B2 − B0: XGBoost B1 improves, linear B1 worsens, the rest include 0; five of six vs the classifier index include 0", () => {
    expect(s.vsB0).toHaveLength(6);
    expect(s.improves.map((c) => `${c.model} ${c.feature_group}`)).toEqual(["XGBoost B1"]);
    expect(s.improves[0].mean_error_difference_pp.toFixed(3)).toBe("-0.529");
    expect(s.improves[0].ci_95?.map((v) => v.toFixed(3))).toEqual(["-0.933", "-0.250"]);
    expect(s.worsens.map((c) => `${c.model} ${c.feature_group}`)).toEqual(["선형회귀 B1"]);
    expect(s.worsens[0].mean_error_difference_pp.toFixed(3)).toBe("0.236");
    expect(s.worsens[0].ci_95?.map((v) => v.toFixed(3))).toEqual(["0.016", "0.456"]);
    expect(s.includingZero).toBe(4);
    expect(s.vsClassifier).toHaveLength(6);
    expect(s.classifierIncludingZero).toBe(5);
  });
  it("12 and 24 months hold the interval back", () => {
    for (const h of bundle.sopmi!.horizons.filter((x) => x.horizon_months > 6)) expect(h.sopmi_vs_b0.every((c) => !c.ci_95)).toBe(true);
  });
});

describe("BigKinds location entities match research-results.md (빅카인즈 위치 개체명으로 구 배정)", () => {
  const l = locationMatchingSummary(bundle.location_matching, bundle)!;
  it("Seoul fallback 89.6% -> 0.3% (12 of 3,850 rows), districts 14,548 -> 218,014 articles", () => {
    expect(bundle.location_matching?.schema).toBe("location_matching.v1");
    expect((l.fallbackBefore * 100).toFixed(1)).toBe("89.6");
    expect((l.fallbackAfter * 100).toFixed(1)).toBe("0.3");
    expect([l.fallbackRowsAfter, l.rows]).toEqual([12, 3850]);
    expect([l.articlesBefore, l.articlesAfter]).toEqual([14548, 218014]);
    expect((l.fallbackTitleGu * 100).toFixed(1)).toBe("96.4");
  });
  it("30-article AI check is excluded (appendix K)", () => {
    expect(l.fpSample).toBe(30);
    expect(bundle.location_matching?.false_positive_review.status).toBe("excluded_appendix_k");
  });
  it("6 months: all six vs B0 include 0; XGBoost B1 and RF B1 as printed; none is significantly worse than the title index", () => {
    expect(l.vsB0).toHaveLength(6);
    expect(l.includingZeroB0).toBe(6);
    const xgb = l.vsB0.find((c) => c.model === "XGBoost" && c.feature_group === "B1")!;
    expect(xgb.mean_error_difference_pp.toFixed(3)).toBe("-0.563");
    expect(xgb.ci_95?.map((v) => v.toFixed(3))).toEqual(["-1.738", "0.293"]);
    const rf = l.vsB0.find((c) => c.model === "랜덤포레스트" && c.feature_group === "B1")!;
    expect(rf.mean_error_difference_pp.toFixed(3)).toBe("-0.309");
    expect(rf.ci_95?.map((v) => v.toFixed(3))).toEqual(["-0.910", "0.103"]);
    expect(l.worseVsTitle).toHaveLength(0);
  });
  it("RQ1 6 months −5.26 [−8.47, −2.17] (reverse direction, CI excludes 0), RQ3 p = 0.205", () => {
    expect(l.rq1?.difference_pp.toFixed(2)).toBe("-5.26");
    expect(l.rq1?.block_ci_95?.map((v) => v.toFixed(2))).toEqual(["-8.47", "-2.17"]);
    expect(l.rq3?.joint_wald.p_value.toFixed(3)).toBe("0.205");
    expect(l.rq3?.joint_wald.reject_null).toBe(false);
  });
  it("post-hoc sole-entity counts", () => {
    expect(Object.fromEntries(l.soleEntity)).toEqual({ 중동: 2051, 중구: 7372, 강서구: 2469, 목동: 1349 });
  });
});

describe("literature-based additions match research-results.md (문헌 기반 추가 방법)", () => {
  const f = formalTestsSummary(bundle.appendix_h_core)!;
  it("DM: 0/24 squared at 6 months, one absolute rejection and it goes against news", () => {
    expect(bundle.appendix_h_core?.schema).toBe("appendix_h_core.v1");
    expect([f.h6.tests, f.h6.dmSqNews, f.h6.dmSqRef]).toEqual([24, 0, 0]);
    expect([f.h6.dmAbsNews, f.h6.dmAbsRef]).toEqual([0, 1]);
    expect(f.dmAbsAgainstNews).toHaveLength(1);
  });
  it("Clark–West: 5/24 at 6 months, 33/72 overall, 19 of those at 24 months", () => {
    expect([f.h6.cw, f.all.cw, f.all.tests]).toEqual([5, 33, 72]);
    expect(f.h24.cw).toBe(19);
    expect(f.cwSix).toHaveLength(5);
  });
  it("12+24 months: news better in squared 4/48, absolute 8/48", () => {
    expect([f.longDmSq, f.longDmAbs, f.longTests]).toEqual([4, 8, 48]);
  });
  it("YouTube Y1 is never significantly better than B1 by DM", () => {
    expect(f.y1?.tests).toBe(6);
    expect(f.y1?.favorsY1).toBe(0);
    expect(f.y1?.worseSq).toBe(1);
  });
  const d = directionSummary(bundle.appendix_h_core)!;
  it("direction: news 0.60-0.67, B0 0.61-0.66, always-up 0.59; 24 months is always-up", () => {
    const r = (v: [number, number] | null) => v?.map((x) => x.toFixed(2));
    expect(r(d.h6.newsHit)).toEqual(["0.60", "0.67"]);
    expect(r(d.h6.b0)).toEqual(["0.61", "0.65"]);
    expect(r(d.h6.alwaysUp)).toEqual(["0.59", "0.59"]);
    expect(d.h24.allConstantUp).toBe(true);
  });
  it("news-only (classifier location): never better than district-only, all three models significantly worse", () => {
    const n = newsOnlyLocationSummary(bundle.appendix_h_core)!;
    expect(n.better).toHaveLength(0);
    expect(n.worse.map((c) => c.model).sort()).toEqual(["XGBoost", "랜덤포레스트", "선형회귀"]);
    expect(n.worse.find((c) => c.model === "XGBoost")?.mean_error_difference_pp.toFixed(2)).toBe("0.99");
    expect(n.worse.find((c) => c.model === "XGBoost")?.ci_95?.map((v) => v.toFixed(2))).toEqual(["0.18", "1.79"]);
  });
  it("B0v: only RF is better (-0.187); B0g: all include 0", () => {
    const a = featureAdditionsSummary(bundle.appendix_h_core)!;
    expect(a.b0vBetter.map((c) => c.model)).toEqual(["랜덤포레스트"]);
    expect(a.b0vBetter[0].mean_error_difference_pp.toFixed(3)).toBe("-0.187");
    expect(a.b0vBetter[0].ci_95?.map((v) => v.toFixed(3))).toEqual(["-0.408", "-0.055"]);
    expect(a.b0gIncludingZero).toBe(3);
    expect(a.identical).toBe(true);
  });
  it("Google Trends B0t: all three include 0 at 6 months holdout; only pooled-rolling linear is better (-0.965)", () => {
    const g = searchTrendsSummary(bundle.appendix_h_ts)!;
    expect(g.holdoutIncludingZero).toBe(3);
    expect(g.rollingBetter.map((c) => c.model)).toEqual(["선형회귀"]);
    expect(g.rollingBetter[0].mean_error_difference_pp.toFixed(3)).toBe("-0.965");
    expect(g.rollingBetter[0].ci_95?.map((v) => v.toFixed(3))).toEqual(["-2.244", "-0.294"]);
    expect(g.replicated).toBe(true);
  });
});

describe("Seoul monthly time series and event study match research-results.md", () => {
  const t = seoulTimeSeriesSummary(bundle.appendix_h_ts)!;
  it("before 2022 tone does not significantly Granger-cause price (p 0.056); nor over the full period (0.23-0.36)", () => {
    expect(bundle.appendix_h_ts?.schema).toBe("appendix_h_ts.v1");
    expect(t.get("pre_test_2014_2021", "location").toneToPrice.p_value.toFixed(3)).toBe("0.056");
    expect(t.fullToneCountPRange?.map((v) => v.toFixed(2))).toEqual(["0.23", "0.36"]);
    expect(t.get("pre_test_2014_2021", "location").countToPrice.p_value).toBeGreaterThan(0.05);
    expect(Object.keys(bundle.appendix_h_ts!.seoul_timeseries.periods.full)).toEqual(["location"]);
  });
  it("local projection: 3-month response -0.90 significant before 2022; full period -0.33 not significant; full peak +0.76 at the 1-month horizon", () => {
    expect(t.preAt3?.map((v) => v.toFixed(2))).toEqual(["-0.90", "-0.90"]);
    expect(t.preAt3Significant).toBe(true);
    expect(t.fullAt3?.map((v) => v.toFixed(2))).toEqual(["-0.33", "-0.33"]);
    expect(t.fullAt3Zero).toBe(true);
    expect(t.fullPeak?.map((v) => v.toFixed(2))).toEqual(["0.76", "0.76"]);
    expect(t.get("full", "location").lpTone.peak_abs.h).toBe(1);
  });
  it("reverse direction: price -> tone is the only significant Granger direction before 2022 (p 0.026)", () => {
    expect(t.get("pre_test_2014_2021", "location").priceToTone.p_value.toFixed(3)).toBe("0.026");
    expect(t.get("pre_test_2014_2021", "location").priceToCount.p_value).toBeGreaterThan(0.05);
  });
  it("event study: 48 of 52 events, 50 overlapped, every post-pre CI includes 0", () => {
    const e = eventStudySummary(bundle.appendix_h_ts)!;
    expect([e.eventsUsed, e.totalEvents, e.overlapped]).toEqual([48, 52, 50]);
    expect(e.allIncludeZero).toBe(true);
    const r = Object.fromEntries(e.rows.map((x) => [x.direction, [x.post_minus_pre_pp.toFixed(2), ...(x.ci_95 ?? []).map((v) => v.toFixed(2))]]));
    expect(r).toEqual({ tighten: ["-0.48", "-1.42", "0.59"], ease: ["1.45", "-0.43", "2.90"], supply: ["-0.43", "-1.25", "0.24"] });
    expect(e.path).toHaveLength(10);
  });
});
