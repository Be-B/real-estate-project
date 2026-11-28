/**
 * Every number a takeaway shows is computed here from the exported JSON, so the
 * slides cannot drift from public_artifacts/current. Covered by derived.test.ts.
 */
import type { ClassifierHorizon, Comparison, DongMatching, EdaExtras, EffectBounds, FeatureGroups, HorizonRq1, LlmHorizon, HistoryExtension, HorizonRun, MetricRow, PanelData, PlanTests, WorkbenchBundle, YoutubeAux, YoutubeLlm } from "./data";

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

/* ---------------- panel / quality ---------------- */

export interface PanelQuality {
  districts: number;
  months: number;
  rows: number;
  first: string;
  last: string;
  saleQueries: number;
  rentQueries: number;
  missingPrice: number;
  lowTrade: number;
  missingPriceWithLowTrade: number;
  seoulFallback: number;
  newsMissing: number;
  seoulArticles: number;
}

export function panelQuality(panel: PanelData): PanelQuality {
  const v = panel.values;
  const sourceCodes = panel.codes.tone_source ?? [];
  let saleQueries = 0;
  let rentQueries = 0;
  let missingPrice = 0;
  let lowTrade = 0;
  let both = 0;
  let seoulFallback = 0;
  let newsMissing = 0;
  panel.districts.forEach((_, gi) => {
    panel.months.forEach((_, mi) => {
      if (v.sale_collected?.[gi][mi] === true) saleQueries += 1;
      if (v.rent_collected?.[gi][mi] === true) rentQueries += 1;
      const missing = v.missing_price?.[gi][mi] === true;
      const trade = v.trade_cnt?.[gi][mi];
      const low = isNum(trade) && trade < 5;
      if (missing) missingPrice += 1;
      if (low) lowTrade += 1;
      if (missing && low) both += 1;
      const code = v.tone_source?.[gi][mi];
      const source = isNum(code) ? sourceCodes[code] : null;
      if (source?.startsWith("seoul")) seoulFallback += 1;
      if (source === "missing") newsMissing += 1;
    });
  });
  const seoulArticles = panel.months.reduce((sum, _, mi) => {
    const c = v.seoul_count?.[0]?.[mi];
    return sum + (isNum(c) ? c : 0);
  }, 0);
  return {
    districts: panel.districts.length,
    months: panel.months.length,
    rows: panel.districts.length * panel.months.length,
    first: panel.months[0],
    last: panel.months[panel.months.length - 1],
    saleQueries,
    rentQueries,
    missingPrice,
    lowTrade,
    missingPriceWithLowTrade: both,
    seoulFallback,
    newsMissing,
    seoulArticles,
  };
}

/** Seoul-level monthly series: article count and the (shared) Seoul fallback direction index. */
export function seoulNewsSeries(panel: PanelData) {
  const v = panel.values;
  const codes = panel.codes.tone_source ?? [];
  return panel.months.map((month, mi) => {
    let tone: number | null = null;
    for (let gi = 0; gi < panel.districts.length; gi += 1) {
      const code = v.tone_source?.[gi][mi];
      if (isNum(code) && codes[code]?.startsWith("seoul")) {
        const t = v.news_tone?.[gi][mi];
        if (isNum(t)) {
          tone = t;
          break;
        }
      }
    }
    const count = v.seoul_count?.[0]?.[mi];
    return { month, seoul_count: isNum(count) ? count : null, seoul_tone: tone };
  });
}

/** Rows per month that fall in each district status (for the quality stacked bars). */
export function monthlyStatus(panel: PanelData) {
  return panel.months.map((month, mi) => {
    let missing = 0;
    for (let gi = 0; gi < panel.districts.length; gi += 1) if (panel.values.missing_price?.[gi][mi] === true) missing += 1;
    return { month, missing, available: panel.districts.length - missing };
  });
}

/* ---------------- YouTube auxiliary ---------------- */

export interface YoutubeSummary {
  monthsTotal: number;
  monthsAvailable: number;
  missingMonths: { month: string; comments: number | null }[];
  mean: number | null;
  min: number | null;
  max: number | null;
  minMonth: string | null;
  maxMonth: string | null;
  usableComments: number | null;
  videos: number | null;
  collectedVideos: number | null;
  unavailableVideos: number | null;
  failedVideos: number | null;
  uniqueComments: number | null;
  labeled: boolean;
  sampleRows: number | null;
}

export function youtubeSummary(aux: YoutubeAux | undefined): YoutubeSummary | null {
  if (!aux?.monthly_index?.length) return null;
  const rows = aux.monthly_index;
  const valued = rows.filter((r) => isNum(r.yt_tone)) as { month: string; yt_tone: number }[];
  const tones = valued.map((r) => r.yt_tone);
  const mean = tones.length ? tones.reduce((a, b) => a + b, 0) / tones.length : null;
  let minRow = valued[0];
  let maxRow = valued[0];
  for (const r of valued) {
    if (r.yt_tone < minRow.yt_tone) minRow = r;
    if (r.yt_tone > maxRow.yt_tone) maxRow = r;
  }
  const files = aux.corpus?.files_by_status ?? {};
  const collected = files.collected ?? null;
  const unavailable = files.unavailable ?? null;
  const failed = files.failed ?? null;
  const videos = [collected, unavailable, failed].every(isNum) ? (collected as number) + (unavailable as number) + (failed as number) : null;
  return {
    monthsTotal: rows.length,
    monthsAvailable: valued.length,
    missingMonths: rows.filter((r) => !isNum(r.yt_tone)).map((r) => ({ month: r.month, comments: r.yt_comment_count ?? null })),
    mean,
    min: minRow?.yt_tone ?? null,
    max: maxRow?.yt_tone ?? null,
    minMonth: minRow?.month ?? null,
    maxMonth: maxRow?.month ?? null,
    usableComments: aux.coverage?.usable_comments ?? null,
    videos,
    collectedVideos: collected,
    unavailableVideos: unavailable,
    failedVideos: failed,
    uniqueComments: aux.corpus?.unique_comments ?? null,
    labeled: aux.human_validation?.labeled === true,
    sampleRows: aux.human_validation?.sample_rows ?? null,
  };
}

/* ---------------- models ---------------- */

export function findMetric(rows: MetricRow[], model: string, group: string) {
  return rows.find((r) => r.model === model && r.feature_group === group);
}

export function bestMetric(rows: MetricRow[], exclude: (r: MetricRow) => boolean = () => false) {
  return [...rows].filter((r) => !exclude(r)).sort((a, b) => a.mae_pp - b.mae_pp)[0];
}

export const MEAN_BASELINE = "과거 평균";

/** Holdout + rolling MAE side by side for the six rows the results doc reports. */
export function headlineModels(bundle: WorkbenchBundle) {
  const rolling = bundle.experiment.rolling_validation?.summary ?? [];
  const pick: [string, string][] = [
    [MEAN_BASELINE, "baseline"],
    ["랜덤포레스트", "S0"],
    ["XGBoost", "S0"],
    ["XGBoost", "B0"],
    ["XGBoost", "B1"],
    ["XGBoost", "B2"],
  ];
  return pick.map(([model, group]) => ({
    model,
    feature_group: group,
    holdout: findMetric(bundle.metrics, model, group)?.mae_pp ?? null,
    rolling: rolling.find((r) => r.model === model && r.feature_group === group)?.mae_pp ?? null,
  }));
}

/** Rolling difference of group vs reference for one model (pooled MAE, not paired). */
export function rollingDelta(bundle: WorkbenchBundle, model: string, group: string, reference: string) {
  const s = bundle.experiment.rolling_validation?.summary ?? [];
  const a = s.find((r) => r.model === model && r.feature_group === group)?.mae_pp;
  const b = s.find((r) => r.model === model && r.feature_group === reference)?.mae_pp;
  return isNum(a) && isNum(b) ? a - b : null;
}

/** "CI 보류" text from a comparison row, or null when an interval exists. */
export function ciPendingText(row: { ci_95?: [number, number] | null; effective_nonoverlap_blocks?: number }) {
  if (row.ci_95) return null;
  const blocks = row.effective_nonoverlap_blocks;
  return `신뢰구간 보류 (유효 블록 ${isNum(blocks) ? blocks : "?"}개 < 5)`;
}

export function ciIncludesZero(ci: [number, number] | null | undefined) {
  return !!ci && ci[0] <= 0 && ci[1] >= 0;
}

export function ciBelowZero(ci: [number, number] | null | undefined) {
  return !!ci && ci[1] < 0;
}

export function ciAboveZero(ci: [number, number] | null | undefined) {
  return !!ci && ci[0] > 0;
}

export function findHorizon(bundle: WorkbenchBundle, months: number): HorizonRun | undefined {
  return bundle.horizons?.horizons.find((h) => h.horizon_months === months);
}

const TREE_MODELS = ["랜덤포레스트", "XGBoost"];

/** Summary of one exploratory horizon run for takeaways and step 9. */
export function horizonSummary(run: HorizonRun) {
  const vs = run.vs_mean_baseline;
  const better = vs.filter((c) => ciBelowZero(c.ci_95));
  const worse = vs.filter((c) => ciAboveZero(c.ci_95));
  const pending = vs.filter((c) => !c.ci_95);
  const newsZero = run.news_vs_b0.filter((c) => ciIncludesZero(c.ci_95));
  const derivedTrees = vs.filter((c) => TREE_MODELS.includes(c.model) && ["B0", "B1", "B2"].includes(c.feature_group));
  const s0Trees = vs.filter((c) => TREE_MODELS.includes(c.model) && c.feature_group === "S0");
  const range = (rows: Comparison[]) =>
    rows.length ? ([Math.min(...rows.map((r) => r.mean_error_difference_pp)), Math.max(...rows.map((r) => r.mean_error_difference_pp))] as [number, number]) : null;
  return {
    comparisons: vs.length,
    better,
    worse,
    pending,
    newsComparisons: run.news_vs_b0.length,
    newsIncludingZero: newsZero.length,
    newsPending: run.news_vs_b0.filter((c) => !c.ci_95).length,
    derivedTreesAllWorse: derivedTrees.length > 0 && derivedTrees.every((c) => ciAboveZero(c.ci_95)),
    derivedTreeRange: range(derivedTrees),
    s0TreeRange: range(s0Trees),
    blocks: vs[0]?.effective_nonoverlap_blocks ?? null,
    meanBaseline: run.metrics.find((m) => m.model === MEAN_BASELINE)?.mae_pp ?? null,
    s0Rf: vs.find((c) => c.model === "랜덤포레스트" && c.feature_group === "S0"),
    s0Xgb: vs.find((c) => c.model === "XGBoost" && c.feature_group === "S0"),
  };
}

/* ---------------- Korean news classifier (exploratory) ---------------- */

export function findClassifierHorizon(bundle: WorkbenchBundle, months: number): ClassifierHorizon | undefined {
  return bundle.news_classifier?.horizons.find((h) => h.horizon_months === months);
}

export function pick(rows: Comparison[], model: string, group: string) {
  return rows.find((r) => r.model === model && r.feature_group === group);
}

/** Seoul monthly tone: classifier vs the lexicon index (same months), plus their Pearson r. */
export function classifierVsLexicon(bundle: WorkbenchBundle, panel: PanelData) {
  const lexicon = new Map(seoulNewsSeries(panel).map((r) => [r.month, r.seoul_tone]));
  const rows = (bundle.news_classifier?.seoul_monthly ?? []).map((r) => ({
    month: r.month,
    classifier: r.seoul_tone,
    lexicon: lexicon.get(r.month) ?? null,
  }));
  const pairs = rows.filter((r) => isNum(r.classifier) && isNum(r.lexicon)) as { classifier: number; lexicon: number }[];
  let r: number | null = null;
  if (pairs.length > 2) {
    const mx = pairs.reduce((a, p) => a + p.classifier, 0) / pairs.length;
    const my = pairs.reduce((a, p) => a + p.lexicon, 0) / pairs.length;
    let sxy = 0;
    let sxx = 0;
    let syy = 0;
    for (const p of pairs) {
      sxy += (p.classifier - mx) * (p.lexicon - my);
      sxx += (p.classifier - mx) ** 2;
      syy += (p.lexicon - my) ** 2;
    }
    r = sxy / Math.sqrt(sxx * syy);
  }
  return { rows, seoulMonthlyR: r };
}

/* ---------------- LLM tone index (exploratory) ---------------- */

export type NewsMeasureKey = "classifier" | "llm";

export interface NewsMeasureRun {
  key: NewsMeasureKey;
  label: string;
  n_test: number;
  test_start: string;
  test_end: string;
  vsB0: Comparison[];
  vsLexicon: Comparison[];
  vsMean: Comparison[];
  newsMae: { model: string; feature_group: string; lexicon: number; alt: number }[];
  rq1: HorizonRq1;
}

/** Classifier and LLM runs of one horizon in a common shape (only those present in the bundle). */
export function newsMeasureRuns(bundle: WorkbenchBundle, months: number): NewsMeasureRun[] {
  const out: NewsMeasureRun[] = [];
  const c = findClassifierHorizon(bundle, months);
  if (c)
    out.push({
      key: "classifier", label: "한국어 분류 모델", n_test: c.n_test, test_start: c.test_start, test_end: c.test_end,
      vsB0: c.classifier_vs_b0, vsLexicon: c.classifier_vs_lexicon, vsMean: c.classifier_vs_mean_baseline,
      newsMae: c.news_mae.map((r) => ({ model: r.model, feature_group: r.feature_group, lexicon: r.mae_pp_lexicon, alt: r.mae_pp_classifier })),
      rq1: c.rq1,
    });
  const l = findLlmHorizon(bundle, months);
  if (l)
    out.push({
      key: "llm", label: "LLM 논조", n_test: l.n_test, test_start: l.test_start, test_end: l.test_end,
      vsB0: l.llm_vs_b0, vsLexicon: l.llm_vs_lexicon, vsMean: l.llm_vs_mean_baseline,
      newsMae: l.news_mae.map((r) => ({ model: r.model, feature_group: r.feature_group, lexicon: r.mae_pp_lexicon, alt: r.mae_pp_llm })),
      rq1: l.rq1,
    });
  return out;
}

export function findLlmHorizon(bundle: WorkbenchBundle, months: number): LlmHorizon | undefined {
  return bundle.llm_tone?.horizons.find((h) => h.horizon_months === months);
}

/** Seoul monthly tone for all three measures on the same months (lexicon, classifier, LLM) and the LLM-vs-others Pearson r. */
export function toneMeasures(bundle: WorkbenchBundle, panel: PanelData) {
  const lexicon = new Map(seoulNewsSeries(panel).map((r) => [r.month, r.seoul_tone]));
  const classifier = new Map((bundle.news_classifier?.seoul_monthly ?? []).map((r) => [r.month, r.seoul_tone]));
  const rows = (bundle.llm_tone?.seoul_monthly ?? []).map((r) => ({
    month: r.month,
    llm: r.seoul_tone,
    classifier: classifier.get(r.month) ?? null,
    lexicon: lexicon.get(r.month) ?? null,
  }));
  const corr = (k: "classifier" | "lexicon") => {
    const pairs = rows.filter((r) => isNum(r.llm) && isNum(r[k])) as { llm: number; classifier: number; lexicon: number }[];
    if (pairs.length < 3) return null;
    const mx = pairs.reduce((a, p) => a + p.llm, 0) / pairs.length;
    const my = pairs.reduce((a, p) => a + p[k], 0) / pairs.length;
    let sxy = 0, sxx = 0, syy = 0;
    for (const p of pairs) {
      sxy += (p.llm - mx) * (p[k] - my);
      sxx += (p.llm - mx) ** 2;
      syy += (p[k] - my) ** 2;
    }
    return sxy / Math.sqrt(sxx * syy);
  };
  return { rows, rVsLexicon: corr("lexicon"), rVsClassifier: corr("classifier") };
}

/* ---------------- history extension (2011-, exploratory) ---------------- */

/** Rows of a vs-mean table that are models (not the persistence baseline). */
const modelRows = (rows: Comparison[]) => rows.filter((c) => c.feature_group !== "baseline");

/** Summary of the 2011-start rerun for steps 1, 6 and 9. */
export function historyExtensionSummary(ext: HistoryExtension) {
  const prim = ext.primary.vs_mean_baseline;
  const hold = ext.holdout.h6_vs_mean;
  const cols = Object.values(ext.data.crosscheck_2014.columns);
  const exact = ["trade_cnt", "price_per_m2", "jeonse_cnt", "jeonse_per_m2", "jeonse_ratio", "base_rate"].map((k) => ext.data.crosscheck_2014.columns[k]);
  const trees = (rows: Comparison[], group: string) => rows.filter((c) => TREE_MODELS.includes(c.model) && c.feature_group === group);
  const baseDiffs = ext.holdout.h6_extended_minus_base2014;
  return {
    folds: ext.primary.folds.length,
    blocks: prim[0]?.effective_nonoverlap_blocks ?? null,
    originFirst: ext.primary.folds[0]?.start ?? null,
    originLast: ext.primary.folds[ext.primary.folds.length - 1]?.end ?? null,
    primaryS0Rf: pick(prim, "랜덤포레스트", "S0"),
    primaryS0Xgb: pick(prim, "XGBoost", "S0"),
    primaryB0Rf: pick(prim, "랜덤포레스트", "B0"),
    primaryB0Xgb: pick(prim, "XGBoost", "B0"),
    primaryS0Linear: pick(prim, "선형회귀", "S0"),
    primaryB0TreesBeatMean: trees(prim, "B0").length > 0 && trees(prim, "B0").every((c) => ciBelowZero(c.ci_95)),
    primaryS0TreesIncludeZero: trees(prim, "S0").length > 0 && trees(prim, "S0").every((c) => ciIncludesZero(c.ci_95)),
    holdoutS0Rf: pick(hold, "랜덤포레스트", "S0"),
    holdoutS0Xgb: pick(hold, "XGBoost", "S0"),
    holdoutB0Rf: pick(hold, "랜덤포레스트", "B0"),
    holdoutB0Xgb: pick(hold, "XGBoost", "B0"),
    holdoutBlocks: hold[0]?.effective_nonoverlap_blocks ?? null,
    /** true when no S0/B0 model has an interval entirely below or above zero in the 2022+ holdout */
    holdoutNoModelExcludesZero: modelRows(hold).length > 0 && modelRows(hold).every((c) => ciIncludesZero(c.ci_95)),
    holdoutMeanShift: baseDiffs.find((c) => c.model === MEAN_BASELINE),
    holdoutS0RfShift: pick(baseDiffs, "랜덤포레스트", "S0"),
    holdoutB0RfShift: pick(baseDiffs, "랜덤포레스트", "B0"),
    holdoutB0XgbShift: pick(baseDiffs, "XGBoost", "B0"),
    trainingMeanShift: ext.training_history_effect.extended_minus_base2014.find((c) => c.model === MEAN_BASELINE),
    trainingFolds: ext.training_history_effect.folds.length,
    h12Pending: ext.holdout.h12_vs_mean.every((c) => !c.ci_95),
    h12Blocks: ext.holdout.h12_vs_mean[0]?.effective_nonoverlap_blocks ?? null,
    crosscheck: {
      period: ext.data.crosscheck_2014.period,
      districtMonths: ext.data.crosscheck_2014.district_months,
      exactColumns: exact.filter((c) => c.missing_mismatch === 0 && c.exact_cells === ext.data.crosscheck_2014.district_months && c.max_abs_diff === 0).length,
      checkedColumns: exact.length,
      ageMean: ext.data.crosscheck_2014.columns.bldg_age?.mean_abs_diff ?? null,
      ageMax: ext.data.crosscheck_2014.columns.bldg_age?.max_abs_diff ?? null,
      totalColumns: cols.length,
    },
    csvRows: ext.data.files.reduce((a, f) => a + f.rows, 0),
    csvFiles: ext.data.files.length,
    firstContract: ext.data.files.map((f) => f.contract_period[0]).sort()[0] ?? null,
    panelStart: ext.panel.start,
    panelRows: ext.panel.rows,
  };
}

/* ---------------- plan items: RQ3 and KPI (plan_tests.v1) ---------------- */

export const MEASURE_LABELS: Record<string, string> = { lexicon: "사전 지수", classifier: "분류 모델 지수", llm: "LLM 지수" };

export function rq3Summary(pt: PlanTests | undefined) {
  if (!pt?.rq3?.runs?.length) return null;
  const runs = pt.rq3.runs;
  const primary = runs.find((r) => r.role === "primary") ?? runs[0];
  const sens = runs.filter((r) => r !== primary);
  const rejects = runs.filter((r) => r.joint_wald.reject_null);
  const h6 = runs.filter((r) => r.horizon_months === 6);
  const h24 = runs.filter((r) => r.horizon_months === 24);
  const slopes = primary.news_tone_slopes;
  const mostNegative = [...slopes].sort((a, b) => a.news_tone_slope - b.news_tone_slope)[0];
  return {
    runs,
    primary,
    sens,
    tests: runs.length,
    rejectCount: rejects.length,
    h6AllReject: h6.length > 0 && h6.every((r) => r.joint_wald.reject_null),
    h24NoneReject: h24.length > 0 && h24.every((r) => !r.joint_wald.reject_null),
    fallbackShare: primary.sample.seoul_fallback_share,
    mostNegative,
    districtsPerType: pt.rq3.clustering.districts_per_type,
  };
}

export function kpiSummary(pt: PlanTests | undefined) {
  const k = pt?.kpi;
  const scope = k?.scopes.holdout;
  if (!k || !scope) return null;
  const trained = scope.models.filter((m) => m.feature_group !== "baseline");
  const allBuy = trained.filter((m) => m.buy_signals === m.n);
  const nearAllBuy = trained.filter((m) => m.buy_signals / m.n >= 0.99);
  const primary = scope.models.find((m) => m.model === scope.primary_comparison.model && m.feature_group === scope.primary_comparison.feature_group);
  const mean = scope.models.find((m) => m.model === MEAN_BASELINE);
  return {
    k,
    scope,
    trained,
    nearAllBuy: nearAllBuy.length,
    allBuy: allBuy.length,
    trainedCount: trained.length,
    baseRate: scope.actual_buy_share,
    primary,
    primaryBuyShare: primary ? primary.buy_signals / primary.n : null,
    mean,
    conventional: scope.conventional,
    threshold: k.conventional_thresholds.holdout.threshold,
    breakEven: scope.mean_break_even_pct,
    blocks: scope.primary_comparison.effective_nonoverlap_blocks,
    pooled: k.scopes.pooled,
  };
}

/* ---------------- B0c / B0p (feature_groups.v1) ---------------- */

export function featureGroupSummary(fg: FeatureGroups | undefined, months: number) {
  const h = fg?.horizons.find((x) => x.horizon_months === months);
  if (!h) return null;
  const find = <T extends { model: string }>(rows: T[], model: string) => rows.find((r) => r.model === model);
  const mae = (run: typeof h.B0p, model: string, group: string) => run.metrics.find((m) => m.model === model && m.feature_group === group)?.mae_pp ?? null;
  return {
    h,
    c: { xgb: find(h.B0c.holdout_vs_b0.models, "XGBoost"), rf: find(h.B0c.holdout_vs_b0.models, "랜덤포레스트"), lin: find(h.B0c.holdout_vs_b0.models, "선형회귀") },
    p: { xgb: find(h.B0p.holdout_vs_b0.models, "XGBoost"), rf: find(h.B0p.holdout_vs_b0.models, "랜덤포레스트"), lin: find(h.B0p.holdout_vs_b0.models, "선형회귀") },
    pRolling: { xgb: find(h.B0p.rolling.pooled_vs_b0.models, "XGBoost"), rf: find(h.B0p.rolling.pooled_vs_b0.models, "랜덤포레스트"), lin: find(h.B0p.rolling.pooled_vs_b0.models, "선형회귀") },
    meanMae: mae(h.B0p, MEAN_BASELINE, "baseline"),
    s0Mae: [mae(h.B0p, "랜덤포레스트", "S0"), mae(h.B0p, "XGBoost", "S0")].filter(isNum),
    b0pTreeMae: { rf: mae(h.B0p, "랜덤포레스트", "B0p"), xgb: mae(h.B0p, "XGBoost", "B0p") },
    clusterFoldKs: (h.B0c.cluster_assignments?.folds ?? []).map((f) => f.selected_k),
  };
}

/* ---------------- STL seasonality and SHAP (eda_extras.v1) ---------------- */

export function seasonalitySummary(eda: EdaExtras | undefined) {
  const s = eda?.seasonality;
  if (!s) return null;
  const tradePct = s.trade_stl.seasonal_by_calendar_month.map((m) => ({ month: m.calendar_month, pct: m.seasonal_pct_approx ?? 0 }));
  const lowest = [...tradePct].sort((a, b) => a.pct - b.pct)[0];
  const highest = [...tradePct].sort((a, b) => b.pct - a.pct)[0];
  const pricePct = s.price_stl.seasonal_by_calendar_month.map((m) => ({ month: m.calendar_month, pct: m.seasonal_pct_of_mean_price ?? 0 }));
  return {
    s,
    tradePct,
    pricePct,
    tradeLowest: lowest,
    tradeHighest: highest,
    priceSeasonal: s.price_stl.seasonal_strength,
    priceTrend: s.price_stl.trend_strength,
    tradeSeasonal: s.trade_stl.seasonal_strength,
    kwP: s.price_change_by_calendar_month.p_value,
    kwH: s.price_change_by_calendar_month.h_statistic,
    kwSignificant: s.price_change_by_calendar_month.p_value < 0.05,
    tradeKwP: s.trade_change_by_calendar_month.p_value,
  };
}

export function shapSummary(eda: EdaExtras | undefined) {
  const sh = eda?.shap;
  if (!sh) return null;
  const ranking = sh.holdout.ranking;
  const news = ranking.find((r) => r.feature === "news_tone");
  const count = ranking.find((r) => r.feature === "news_count");
  const years = sh.holdout.news_by_origin_year;
  return {
    sh,
    ranking,
    news,
    count,
    years,
    top3: ranking.slice(0, 3),
    // low tone -> higher forecast: the year with the lowest mean tone has the largest positive SHAP
    inverse: years.length > 1 && [...years].sort((a, b) => a.news_tone_mean_value - b.news_tone_mean_value)[0].news_tone_mean_shap_pp > 0 && [...years].sort((a, b) => b.news_tone_mean_value - a.news_tone_mean_value)[0].news_tone_mean_shap_pp < 0,
  };
}

/* ---------------- YouTube LLM labels (youtube_llm.v1) ---------------- */

export function youtubeLlmSummary(y: YoutubeLlm | undefined) {
  if (!y) return null;
  const h6 = y.horizons.find((h) => h.horizon_months === 6);
  const h12 = y.horizons.find((h) => h.horizon_months === 12);
  const cm = y.llm_agreement.confusion;
  const valued = y.monthly_index.filter((r) => isNum(r.yt_tone)) as { month: string; yt_tone: number }[];
  const six = h6?.y1_vs_b1 ?? [];
  return {
    y,
    h6,
    h12,
    six,
    xgb6: six.find((m) => m.model === "XGBoost"),
    anyBetter6: six.some((m) => ciBelowZero(m.ci_95)),
    anyWorse6: six.some((m) => ciAboveZero(m.ci_95)),
    h12Pending: !!h12 && h12.y1_vs_b1.every((m) => !m.ci_95),
    opposite: (cm["낙관"]?.["비관"] ?? 0) + (cm["비관"]?.["낙관"] ?? 0),
    months: valued.length,
    first: valued[0]?.month,
    last: valued[valued.length - 1]?.month,
    labelTotal: y.comments.label_counts["낙관"] + y.comments.label_counts["중립"] + y.comments.label_counts["비관"],
  };
}

/** Monthly LLM comment index next to the earlier YouTube proxy index (same months), plus their Pearson r. */
export function youtubeLlmVsProxy(bundle: WorkbenchBundle) {
  const proxy = new Map((bundle.youtube_aux?.monthly_index ?? []).map((r) => [r.month, isNum(r.yt_tone) ? r.yt_tone : null]));
  const rows = (bundle.youtube_llm?.monthly_index ?? []).map((r) => ({
    month: r.month,
    llm: isNum(r.yt_tone) ? r.yt_tone : null,
    proxy: proxy.get(r.month) ?? null,
    count: r.yt_comment_count ?? null,
  }));
  const both = rows.filter((r) => r.llm !== null && r.proxy !== null) as { month: string; llm: number; proxy: number }[];
  let r: number | null = null;
  if (both.length > 2) {
    const mx = both.reduce((a, b) => a + b.llm, 0) / both.length;
    const my = both.reduce((a, b) => a + b.proxy, 0) / both.length;
    const sxy = both.reduce((a, b) => a + (b.llm - mx) * (b.proxy - my), 0);
    const sxx = both.reduce((a, b) => a + (b.llm - mx) ** 2, 0);
    const syy = both.reduce((a, b) => a + (b.proxy - my) ** 2, 0);
    r = sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : null;
  }
  return { rows, r, pairedMonths: both.length };
}

/* ---------------- weakness follow-up (effect_bounds, dong_matching) ---------------- */

/** Largest compatible improvement per news / YouTube comparison, with the historical-mean MAE for context. */
export function effectBoundsSummary(eb: EffectBounds | undefined, bundle: WorkbenchBundle) {
  if (!eb) return null;
  const meanMae = findHorizon(bundle, 6)?.metrics.find((m) => m.model === MEAN_BASELINE)?.mae_pp ?? null; // 6-month historical mean
  const atRow = (g: EffectBounds["news"]) => eb.rows.find((r) => r.measure === g.at.measure && r.model === g.at.model && r.feature_group === g.at.feature_group);
  const newsRow = atRow(eb.news);
  const ytRow = atRow(eb.youtube);
  const newsRows = eb.rows.filter((r) => r.reference === "같은 모델 B0");
  const ytRows = eb.rows.filter((r) => r.reference !== "같은 모델 B0");
  return {
    news: eb.news,
    youtube: eb.youtube,
    newsRow,
    ytRow,
    newsRows,
    ytRows,
    meanMae,
    /** MAE of the max-improvement model if it really improved by the largest compatible amount */
    maxCaseMae: newsRow ? newsRow.reference_mae_pp - eb.news.largest_compatible_improvement_pp : null,
    maxCaseStillWorse: newsRow && meanMae !== null ? newsRow.reference_mae_pp - eb.news.largest_compatible_improvement_pp > meanMae : null,
    noNewsImprovement: eb.news.ci_excluding_zero_below === 0,
    axisMax: Math.max(0, ...eb.rows.map((r) => r.max_improvement_pp)),
    rowsWorseSide: eb.rows.filter((r) => r.max_improvement_pp < 0).length,
  };
}

/** Dong-name matching: coverage change and the 6-month rerun with the new LLM index. */
export function dongMatchingSummary(dm: DongMatching | undefined, bundle: WorkbenchBundle) {
  if (!dm) return null;
  const h6 = dm.horizons.find((h) => h.horizon_months === 6);
  const meanMae = findHorizon(bundle, 6)?.metrics.find((m) => m.model === MEAN_BASELINE)?.mae_pp ?? null; // 6-month historical mean
  const vsB0 = h6?.dong_vs_b0 ?? [];
  const excluding = vsB0.filter((c) => ciBelowZero(c.ci_95));
  const first = excluding[0];
  const firstMae = first ? h6?.news_mae.find((m) => m.model === first.model && m.feature_group === first.feature_group)?.mae_pp_llm_dong ?? null : null;
  const rq3 = dm.rq3_primary_rerun.runs.find((r) => r.role === "rerun");
  const f = dm.seoul_fallback_share;
  return {
    h6,
    meanMae,
    vsB0,
    excluding,
    first,
    firstMae,
    includingZero: vsB0.filter((c) => ciIncludesZero(c.ci_95)).length,
    rq1: h6?.rq1,
    rq3,
    fallbackBefore: f.before,
    fallbackAfter: f.after,
    districtRowsBefore: f.district_rows_before,
    districtRowsAfter: f.district_rows_after,
    articlesBefore: dm.match.with_district_before,
    articlesAfter: dm.match.with_district_after,
    dictNames: dm.dictionary.names,
    dictAmbiguous: dm.dictionary.ambiguous_excluded,
    fpSample: dm.false_positive_review.sample_size,
    fpCount: dm.false_positive_review.false_positives,
    droppedNames: dm.post_hoc_diagnostic.dropped_names,
    droppedArticles: dm.post_hoc_diagnostic.articles_matching_dropped_names,
    fallbackWithoutDropped: dm.post_hoc_diagnostic.index_without_dropped_names.seoul_fallback_share,
  };
}
