/**
 * Every number a takeaway shows is computed here from the exported JSON, so the
 * slides cannot drift from public_artifacts/current. Covered by derived.test.ts.
 */
import type { AppendixHCore, AppendixJ, DistrictEffects, DistrictMeasureKey, AppendixHTs, EventDirection, FormalSummaryKey, FormalTest, TsPeriodMeasure, ClassifierHorizon, Comparison, DongMatching, LocationMatching, OpinionOnly, Sopmi, OpinionOnlyHorizon, EdaExtras, EffectBounds, FeatureGroups, HorizonRq1, HistoryExtension, HorizonRun, MetricRow, PanelData, PlanTests, WorkbenchBundle, YoutubeAux } from "./data";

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

/* ---------------- news classifier run in a common shape ---------------- */

export type NewsMeasureKey = "classifier";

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

/** Classifier run of one horizon in a common shape (only if present in the bundle). */
export function newsMeasureRuns(bundle: WorkbenchBundle, months: number): NewsMeasureRun[] {
  const c = findClassifierHorizon(bundle, months);
  if (!c) return [];
  return [
    {
      key: "classifier", label: "한국어 분류 모델", n_test: c.n_test, test_start: c.test_start, test_end: c.test_end,
      vsB0: c.classifier_vs_b0, vsLexicon: c.classifier_vs_lexicon, vsMean: c.classifier_vs_mean_baseline,
      newsMae: c.news_mae.map((r) => ({ model: r.model, feature_group: r.feature_group, lexicon: r.mae_pp_lexicon, alt: r.mae_pp_classifier })),
      rq1: c.rq1,
    },
  ];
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

export const MEASURE_LABELS: Record<string, string> = { lexicon: "사전 지수", classifier: "분류 모델 지수", classifier_location: "분류 모델 위치 지수" };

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

/** Dong-name matching: coverage change and the 6-month rerun with the classifier index. */
export function dongMatchingSummary(dm: DongMatching | undefined, bundle: WorkbenchBundle) {
  if (!dm) return null;
  const h6 = dm.horizons.find((h) => h.horizon_months === 6);
  const meanMae = findHorizon(bundle, 6)?.metrics.find((m) => m.model === MEAN_BASELINE)?.mae_pp ?? null; // 6-month historical mean
  const vsB0 = h6?.dong_vs_b0 ?? [];
  const excluding = vsB0.filter((c) => ciBelowZero(c.ci_95));
  const first = excluding[0];
  const firstMae = first ? h6?.news_mae.find((m) => m.model === first.model && m.feature_group === first.feature_group)?.mae_pp_dong ?? null : null;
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
    droppedNames: dm.post_hoc_diagnostic.dropped_names,
    droppedArticles: dm.post_hoc_diagnostic.articles_matching_dropped_names,
  };
}

/* ---------- news-only / YouTube-only models (opinion_only.v1) ---------- */

const OPINION_MODELS = ["선형회귀", "랜덤포레스트", "XGBoost"];
const byModel = (rows: Comparison[] | undefined) =>
  OPINION_MODELS.map((m) => rows?.find((r) => r.model === m)).filter((r): r is Comparison => r !== undefined);

function opinionRows(h: OpinionOnlyHorizon, group: "N" | "Yo") {
  return {
    vsG0: byModel(group === "N" ? h.N_minus_G0 : h.Yo_minus_G0),
    vsMean: byModel(group === "N" ? h.N_minus_mean : h.Yo_minus_mean),
    vsB0: byModel(group === "N" ? h.N_minus_B0 : h.Yo_minus_B0),
  };
}

/**
 * Summary of the exploratory news-only (N = G0 + news) and YouTube-only (Yo = G0 + comments)
 * models. Negative differences favour N·Yo. Numbers mirror docs/research-results.md
 * "뉴스만·유튜브만 모델 (탐색적)".
 */
export function opinionOnlySummary(oo: OpinionOnly | undefined) {
  if (!oo) return null;
  const six = oo.measures.flatMap((m) => {
    const h = m.horizons.find((x) => x.horizon_months === 6);
    if (!h) return [];
    const maeOf = (group: string, model: string) => h.mae.find((r) => r.feature_group === group && r.model === model)?.mae_pp ?? null;
    const rows = opinionRows(h, m.opinion_group);
    return [
      {
        measure: m.measure,
        label: m.label,
        group: m.opinion_group,
        h,
        ...rows,
        mae: OPINION_MODELS.map((model) => ({ model, own: maeOf(m.opinion_group, model), g0: maeOf("G0", model), b0: maeOf("B0", model) })),
        meanMae: maeOf("baseline", MEAN_BASELINE),
        blocks: rows.vsG0[0]?.effective_nonoverlap_blocks ?? null,
      },
    ];
  });
  const news = six.filter((r) => r.group === "N");
  const yt = six.filter((r) => r.group === "Yo");
  const all = six.flatMap((r) => [...r.vsG0, ...r.vsMean]);
  const significantlyWorse = six.flatMap((r) => r.vsG0.filter((c) => ciAboveZero(c.ci_95)).map((c) => ({ label: r.label, group: r.group, c })));
  const range = (xs: (number | null)[]) => {
    const v = xs.filter(isNum);
    return v.length ? ([Math.min(...v), Math.max(...v)] as [number, number]) : null;
  };
  const treeModels = ["랜덤포레스트", "XGBoost"];
  const longPoint = (months: number) =>
    range(
      oo.measures
        .filter((m) => m.opinion_group === "N")
        .flatMap((m) => m.horizons.find((h) => h.horizon_months === months)?.N_minus_G0 ?? [])
        .map((c) => c.mean_error_difference_pp),
    );
  return {
    notice: oo.notice,
    six,
    news,
    yt,
    comparisons: all.length,
    betterThanG0OrMean: all.filter((c) => ciBelowZero(c.ci_95)).length,
    significantlyWorse,
    ytWorse: significantlyWorse.filter((w) => w.group === "Yo"),
    newsMaeRange: range(news.flatMap((r) => r.mae.map((m) => m.own))),
    newsMeanMae: news[0]?.meanMae ?? null,
    ytMeanMae: yt[0]?.meanMae ?? null,
    newsG0Range: range(news.flatMap((r) => r.mae.map((m) => m.g0))),
    ytG0Range: range(yt.flatMap((r) => r.mae.map((m) => m.g0))),
    /** news-only vs tree B0: lower only because tree B0 itself failed after 2022 */
    newsVsTreeB0: news.flatMap((r) => r.vsB0.filter((c) => treeModels.includes(c.model))),
    treeB0MaeRange: range(news.flatMap((r) => r.mae.filter((m) => treeModels.includes(m.model)).map((m) => m.b0))),
    linearB0Mae: news[0]?.mae.find((m) => m.model === "선형회귀")?.b0 ?? null,
    newsVsLinearB0: news.map((r) => ({ label: r.label, c: r.vsB0.find((c) => c.model === "선형회귀") })),
    h12NewsVsG0: longPoint(12),
    h24NewsVsG0: longPoint(24),
  };
}

/* ---------- SO-PMI automatic lexicon (sopmi.v1, appendix G) ---------- */

const SIX_MODELS = ["선형회귀", "랜덤포레스트", "XGBoost"];
const byOrder = <T extends { model: string; feature_group?: string }>(rows: T[] | undefined) =>
  [...(rows ?? [])].sort((a, b) => (a.feature_group === "B2" ? 10 : 0) + SIX_MODELS.indexOf(a.model) - ((b.feature_group === "B2" ? 10 : 0) + SIX_MODELS.indexOf(b.model)));

/** Exploratory automatic lexicon: the measure failed (skewed positive, RQ1 not computable). */
export function sopmiSummary(sp: Sopmi | undefined) {
  if (!sp) return null;
  const h6 = sp.horizons.find((h) => h.horizon_months === 6);
  const vsB0 = byOrder(h6?.sopmi_vs_b0);
  const vsClassifier = byOrder(h6?.sopmi_vs_classifier);
  const generic = ["아파트", "정부", "규제", "매매"];
  const posWords = sp.lexicon.positive.map((w) => w.word);
  return {
    h6,
    vsB0,
    vsClassifier,
    trainingTitles: sp.lexicon.training_titles,
    posWords: sp.lexicon.positive_words,
    negWords: sp.lexicon.negative_words,
    topPositive: sp.lexicon.positive.slice(0, 10),
    topNegative: sp.lexicon.negative.slice(0, 10),
    genericInPositive: generic.filter((g) => posWords.includes(g)),
    nonzeroShare: sp.articles.nonzero_share_articles,
    positiveArticles: sp.articles.sign_counts.낙관,
    negativeArticles: sp.articles.sign_counts.비관,
    neutralArticles: sp.articles.sign_counts.중립,
    seoulMonths: sp.seoul_monthly.length,
    seoulPositiveMonths: sp.seoul_monthly.filter((m) => m.seoul_tone > 0).length,
    rq1Status: h6?.rq1.status ?? null,
    rq1NegativeMonths: h6?.rq1.negative_months ?? null,
    improves: vsB0.filter((c) => ciBelowZero(c.ci_95)),
    worsens: vsB0.filter((c) => ciAboveZero(c.ci_95)),
    includingZero: vsB0.filter((c) => ciIncludesZero(c.ci_95)).length,
    classifierIncludingZero: vsClassifier.filter((c) => ciIncludesZero(c.ci_95)).length,
    maeOf: (model: string, group: string) => h6?.news_mae.find((m) => m.model === model && m.feature_group === group),
  };
}

/* ---------- BigKinds location entities (location_matching.v1, appendix F) ---------- */

/** Location-entity district assignment: fallback 89.6% -> 0.3% and the 6-month rerun. Mirrors "빅카인즈 위치 개체명으로 구 배정 (탐색적)". */
export function locationMatchingSummary(lm: LocationMatching | undefined, bundle: WorkbenchBundle) {
  if (!lm) return null;
  const h6 = lm.horizons.find((h) => h.horizon_months === 6);
  const meanMae = findHorizon(bundle, 6)?.metrics.find((m) => m.model === MEAN_BASELINE)?.mae_pp ?? null;
  const vsB0 = byOrder(h6?.location_vs_b0);
  const vsTitle = byOrder(h6?.location_vs_title);
  const rq3 = lm.rq3_primary_rerun.runs.find((r) => r.role === "rerun");
  const fp = lm.false_positive_review;
  const rows = lm.seoul_fallback_share.rows;
  return {
    h6,
    meanMae,
    vsB0,
    vsTitle,
    rq1: h6?.rq1,
    rq3,
    rows,
    fallbackTitleGu: lm.seoul_fallback_share.title_gu_name,
    fallbackBefore: lm.seoul_fallback_share.title_gu_or_dong,
    fallbackAfter: lm.seoul_fallback_share.primary,
    fallbackRowsAfter: rows - lm.primary.district_rows,
    districtRowsAfter: lm.primary.district_rows,
    articles: lm.source.articles,
    articlesBefore: lm.primary.match.with_district_title_only,
    articlesAfter: lm.primary.match.with_district_after,
    locationOnly: lm.primary.match.with_district_location_only,
    fpSample: fp.sample_size,
    soleEntity: Object.entries(fp.post_hoc_descriptive.location_only_articles_whose_sole_matched_entity_is),
    includingZeroB0: vsB0.filter((c) => ciIncludesZero(c.ci_95)).length,
    worseVsTitle: vsTitle.filter((c) => ciAboveZero(c.ci_95)),
    maeOf: (model: string, group: string) => h6?.news_mae.find((m) => m.model === model && m.feature_group === group),
  };
}

/* ---------- literature-based additions (appendix H): formal tests, direction, added features ---------- */

export const FORMAL_HORIZON_ROWS: { key: FormalSummaryKey; label: string }[] = [
  { key: "h6", label: "6개월" },
  { key: "h12", label: "12개월" },
  { key: "h24", label: "24개월" },
  { key: "all", label: "전체" },
];

const hSix = (tests: FormalTest[]) => tests.filter((t) => t.horizon_months === 6);

/** Diebold–Mariano (HLN) and Clark–West on the saved holdout predictions. Mirrors "정식 예측력 검정". */
export function formalTestsSummary(core: AppendixHCore | undefined) {
  if (!core) return null;
  const nb = core.formal_tests.news_vs_b0;
  const rows = FORMAL_HORIZON_ROWS.map(({ key, label }) => {
    const c = nb.summary[key];
    return {
      key,
      label,
      tests: c.dm_squared.tests,
      dmSqNews: c.dm_squared.reject_favoring_model,
      dmSqRef: c.dm_squared.reject_favoring_reference,
      dmAbsNews: c.dm_absolute.reject_favoring_model,
      dmAbsRef: c.dm_absolute.reject_favoring_reference,
      cw: c.cw_squared.reject_favoring_larger_model,
    };
  });
  const by = (k: FormalSummaryKey) => rows.find((r) => r.key === k)!;
  const six = hSix(nb.tests);
  /** positive statistic = the news model has the larger absolute loss */
  const dmAbsAgainstNews = six.filter((t) => t.dm_absolute.reject_5pct && (t.dm_absolute.statistic ?? 0) > 0);
  const y1 = core.formal_tests.y1_vs_b1.summary.all;
  return {
    rows,
    h6: by("h6"),
    h12: by("h12"),
    h24: by("h24"),
    all: by("all"),
    six,
    dmAbsAgainstNews,
    cwSix: six.filter((t) => t.cw_squared.reject_5pct),
    cwH24Share: by("h24").cw / by("all").cw,
    longDmSq: by("h12").dmSqNews + by("h24").dmSqNews,
    longDmAbs: by("h12").dmAbsNews + by("h24").dmAbsNews,
    longTests: by("h12").tests + by("h24").tests,
    y1: y1 ? { tests: y1.dm_squared.tests, favorsY1: y1.dm_squared.reject_favoring_model + y1.dm_absolute.reject_favoring_model, worseSq: y1.dm_squared.reject_favoring_reference, cw: y1.cw_squared.reject_favoring_larger_model } : null,
    notice: core.notice,
    deviations: core.deviations ?? [],
  };
}

const span = (xs: number[]): [number, number] | null => (xs.length ? [Math.min(...xs), Math.max(...xs)] : null);

/** Up/down hit rates against "always up", news-built measures only. Mirrors "방향 예측". */
export function directionSummary(core: AppendixHCore | undefined) {
  if (!core) return null;
  const news = core.direction.filter((d) => d.measure.startsWith("news_"));
  const row = (h: number) => {
    const at = (g: string) => news.filter((d) => d.horizon_months === h && d.group === g);
    const hit = (g: string) => span(at(g).map((d) => d.hit_rate));
    const newsRows = [...at("B1"), ...at("B2")];
    return {
      horizon: h,
      alwaysUp: span(at("B0").map((d) => d.always_up_hit_rate)),
      b0: hit("B0"),
      b1: hit("B1"),
      b2: hit("B2"),
      newsHit: span(newsRows.map((d) => d.hit_rate)),
      predictedUpShare: span([...at("B0"), ...newsRows].map((d) => d.predicted_up_share)),
      allConstantUp: [...at("B0"), ...newsRows].every((d) => d.status === "undefined_constant_direction" && d.hit_rate === d.always_up_hit_rate),
    };
  };
  const rows = [6, 12, 24].map(row);
  return { rows, h6: rows[0], h24: rows[2] };
}

/** News-only (location index) vs district-only G0, 6 months. */
export function newsOnlyLocationSummary(core: AppendixHCore | undefined) {
  const h6 = core?.opinion_only_location.horizons.find((h) => h.horizon_months === 6);
  if (!h6) return null;
  const vsG0 = byOrder(h6.N_minus_G0);
  const mae = (group: string, model: string) => h6.mae.find((m) => m.feature_group === group && m.model === model)?.mae_pp ?? null;
  return { vsG0, better: vsG0.filter((c) => ciBelowZero(c.ci_95)), worse: vsG0.filter((c) => ciAboveZero(c.ci_95)), mae };
}

/** B0v (attention shock) and B0g (Gangnam spillover) minus B0, 6 months. */
export function featureAdditionsSummary(core: AppendixHCore | undefined) {
  const h6 = core?.feature_additions.horizons.find((h) => h.horizon_months === 6);
  if (!h6) return null;
  const b0v = byOrder(h6.B0v_minus_B0);
  const b0g = byOrder(h6.B0g_minus_B0);
  return {
    b0v,
    b0g,
    b0vBetter: b0v.filter((c) => ciBelowZero(c.ci_95)),
    b0gBetter: b0g.filter((c) => ciBelowZero(c.ci_95)),
    b0gIncludingZero: b0g.filter((c) => ciIncludesZero(c.ci_95)).length,
    identical: h6.identity_check.holdout.identical && h6.identity_check.rolling_audit.identical,
  };
}

/* ---------- appendix H time series: Seoul monthly VAR / Granger / local projections, event study, Google Trends ---------- */

export type TsMeasure = "location";
export type TsPeriod = "pre_test_2014_2021" | "full";
export const TS_PERIOD_LABELS: Record<TsPeriod, string> = { pre_test_2014_2021: "2022년 이전", full: "전체 기간" };
export const TS_MEASURE_LABELS: Record<TsMeasure, string> = { location: "분류 모델 지수(위치 개체명)" };
export const EVENT_LABELS: Record<EventDirection["direction"], string> = { tighten: "규제 강화", ease: "규제 완화", supply: "공급 대책" };

function tsCell(pm: TsPeriodMeasure) {
  const p = (causing: (v: string) => boolean, caused: (v: string) => boolean) => pm.var.granger.find((g) => causing(g.causing) && caused(g.caused));
  const tone = (v: string) => v.startsWith("tone");
  const lpTone = pm.local_projections.find((l) => l.shock.startsWith("tone"))!;
  return {
    start: pm.var.start,
    end: pm.var.end,
    observations: pm.var.observations,
    lags: pm.var.lag_order_aic,
    toneToPrice: p(tone, (v) => v === "price_chg")!,
    countToPrice: p((v) => v === "news_count", (v) => v === "price_chg")!,
    priceToTone: p((v) => v === "price_chg", tone)!,
    priceToCount: p((v) => v === "price_chg", (v) => v === "news_count")!,
    lpTone,
    lpAt3: lpTone.path.find((x) => x.h === 3)!,
  };
}

export function seoulTimeSeriesSummary(ts: AppendixHTs | undefined) {
  if (!ts) return null;
  const periods = Object.keys(TS_PERIOD_LABELS) as TsPeriod[];
  const measures = Object.keys(TS_MEASURE_LABELS) as TsMeasure[];
  const cells = periods.flatMap((period) =>
    measures.map((measure) => ({ period, measure, ...tsCell(ts.seoul_timeseries.periods[period][measure]) })),
  );
  const get = (period: TsPeriod, measure: TsMeasure) => cells.find((c) => c.period === period && c.measure === measure)!;
  const pre = cells.filter((c) => c.period === "pre_test_2014_2021");
  const full = cells.filter((c) => c.period === "full");
  return {
    cells,
    get,
    preTonePRange: span(pre.map((c) => c.toneToPrice.p_value)),
    fullToneCountPRange: span(full.flatMap((c) => [c.toneToPrice.p_value, c.countToPrice.p_value])),
    prePeak: span(pre.map((c) => c.lpTone.peak_abs.coef_pp)),
    fullPeak: span(full.map((c) => c.lpTone.peak_abs.coef_pp)),
    preAt3: span(pre.map((c) => c.lpAt3.coef_pp)),
    fullAt3: span(full.map((c) => c.lpAt3.coef_pp)),
    preAt3Significant: pre.every((c) => !ciIncludesZero(c.lpAt3.ci_95)),
    fullAt3Zero: full.every((c) => ciIncludesZero(c.lpAt3.ci_95)),
  };
}

export function eventStudySummary(ts: AppendixHTs | undefined) {
  if (!ts) return null;
  const es = ts.event_study;
  const rows = es.by_direction;
  return {
    rows,
    eventsUsed: es.events_used,
    totalEvents: es.overlap.events,
    dropped: es.dropped_incomplete_window.length,
    overlapped: es.overlap.events_with_other_event_in_window,
    sameDirection: es.overlap.events_with_same_direction_event_in_window,
    allIncludeZero: rows.every((r) => ciIncludesZero(r.ci_95)),
    path: Array.from({ length: 10 }, (_, i) => {
      const k = String(i - 3);
      return Object.fromEntries([["k", k], ...rows.map((r) => [r.direction, r.mean_path_pp[k]])]) as Record<string, number | string>;
    }),
  };
}

export function searchTrendsSummary(ts: AppendixHTs | undefined) {
  if (!ts) return null;
  const c = ts.search_trends.collection;
  const h6 = ts.search_trends.b0t.find((b) => b.horizon_months === 6);
  const holdout = byOrder(h6?.holdout_b0t_minus_b0);
  const rolling = byOrder(h6?.rolling.pooled_b0t_minus_b0);
  return {
    months: c.months,
    first: c.first_month,
    last: c.last_month,
    terms: Object.entries(c.terms).map(([key, label]) => ({ key, label, ...c.summary[key] })),
    holdout,
    rolling,
    holdoutIncludingZero: holdout.filter((x) => ciIncludesZero(x.ci_95)).length,
    holdoutBetter: holdout.filter((x) => ciBelowZero(x.ci_95)),
    rollingBetter: rolling.filter((x) => ciBelowZero(x.ci_95)),
    replicated: h6?.b0_replication_check === "passed",
  };
}

/* ---------- appendix J: broadened query, title (J1) and body-excerpt (J2) classifier index ---------- */

export const J_INDEX_LABELS: Record<"J1" | "J2", string> = { J1: "J1 · 제목 점수", J2: "J2 · 본문 앞 200자 점수" };
export const J_HORIZONS = [6, 12, 24] as const;

export function appendixJSummary(j: AppendixJ | undefined) {
  if (!j) return null;
  const keys = ["J1", "J2"] as const;
  const ov = j.download.overlap_with_original_query;
  const per = keys.map((k) => {
    const res = j.results[k];
    const at = (h: number) => res.horizons.find((x) => x.horizon_months === h);
    const h6 = at(6);
    const b1 = (rows: Comparison[] | undefined, model: string) => rows?.find((c) => c.model === model && c.feature_group === "B1");
    const placebo = (model: string) => {
      const m = res.placebo_h6_b1.models.find((x) => x.model === model)!;
      const diffs = m.shuffled.map((x) => x.diff);
      return {
        original: m.original_diff,
        ci: m.original_ci_95,
        shuffledMin: Math.min(...diffs),
        shuffledMax: Math.max(...diffs),
        shuffledDiffs: diffs,
        seeds: m.shuffled.length,
        beatsAllShuffles: m.original_diff < Math.min(...diffs),
        withinShuffleRange: m.original_diff >= Math.min(...diffs) && m.original_diff <= Math.max(...diffs),
      };
    };
    return {
      key: k,
      label: J_INDEX_LABELS[k],
      horizons: res.horizons,
      at,
      h6,
      rfB1: b1(h6?.vs_b0, "랜덤포레스트"),
      xgbB1: b1(h6?.vs_b0, "XGBoost"),
      rfVsMean: b1(h6?.vs_mean_baseline, "랜덤포레스트"),
      xgbVsMean: b1(h6?.vs_mean_baseline, "XGBoost"),
      linVsMean: b1(h6?.vs_mean_baseline, "선형회귀"),
      rfPlacebo: placebo("랜덤포레스트"),
      xgbPlacebo: placebo("XGBoost"),
      linPlacebo: placebo("선형회귀"),
      ciHorizonPending: res.horizons.filter((h) => h.horizon_months > 6).every((h) => h.vs_b0.every((c) => !c.ci_95)),
    };
  });
  const rfNeverBeatsMean = per.every((p) => p.rfVsMean && ciAboveZero(p.rfVsMean.ci_95));
  return {
    per,
    queryOriginal: ov.original_articles,
    queryWide: ov.wide_articles,
    wideOnly: ov.wide_only,
    wideRatio: ov.wide_articles / ov.original_articles,
    originalInWide: ov.original_in_wide,
    query: j.download.query,
    months: j.download.months,
    bodyChars: j.download.body_excerpt_chars,
    corr: j.body_vs_title_classifier_correlation,
    scoredTitles: j.j1_title_scoring.scored,
    rfGainsBeatShuffles: per.every((p) => p.rfPlacebo.beatsAllShuffles && ciBelowZero(p.rfB1?.ci_95)),
    xgbWithinShuffles: per.every((p) => p.xgbPlacebo.withinShuffleRange),
    rfNeverBeatsMean,
    notice: j.notice,
    limitations: j.limitations ?? [],
  };
}

/* ---------- appendix L: per-district effects ---------- */

export const DE_MEASURE_LABELS: Record<DistrictMeasureKey, string> = {
  classifier_location: "분류 모델 위치 지수 (주 측정치)",
  classifier_title: "분류 모델 제목 지수",
  lexicon: "사전 지수",
  wide_title: "넓힌 검색어 · 제목 지수",
  wide_body: "넓힌 검색어 · 본문 발췌 지수",
};
export const DE_MEASURE_ORDER: DistrictMeasureKey[] = ["classifier_location", "classifier_title", "lexicon", "wide_title", "wide_body"];
export const DE_MODELS = ["선형회귀", "랜덤포레스트", "XGBoost"] as const;

export function districtEffectModel(de: DistrictEffects | undefined, measure: DistrictMeasureKey, model: string) {
  const m = de?.measures[measure];
  return {
    real: m?.models.find((x) => x.model === model),
    placebo: m?.placebo_seed42.models.find((x) => x.model === model),
    traitsByDistrict: m?.traits_by_district ?? [],
  };
}

export function districtEffectsSummary(de: DistrictEffects | undefined) {
  if (!de) return null;
  const primary = de.primary_measure;
  const stab = DE_MEASURE_ORDER.flatMap((measure) =>
    DE_MODELS.map((model) => {
      const { real, placebo } = districtEffectModel(de, measure, model);
      return {
        measure,
        model,
        rho: real?.stability.spearman_first_vs_second_half ?? null,
        p: real?.stability.perm_p_one_sided ?? null,
        placeboRho: placebo?.stability.spearman_first_vs_second_half ?? null,
        placeboP: placebo?.stability.perm_p_one_sided ?? null,
        improving: real?.districts_ci_excludes_zero_improving ?? 0,
        worsening: real?.districts_ci_excludes_zero_worsening ?? 0,
        placeboImproving: placebo?.districts_ci_excludes_zero_improving ?? 0,
        placeboWorsening: placebo?.districts_ci_excludes_zero_worsening ?? 0,
        stable: (real?.stability.perm_p_one_sided ?? 1) < 0.05 && (real?.stability.spearman_first_vs_second_half ?? 0) > 0,
        placeboStable: (placebo?.stability.perm_p_one_sided ?? 1) < 0.05 && (placebo?.stability.spearman_first_vs_second_half ?? 0) > 0,
      };
    }),
  );
  const cell = (measure: DistrictMeasureKey, model: string) => stab.find((x) => x.measure === measure && x.model === model)!;
  const trait = (measure: DistrictMeasureKey, model: string, key: string) => districtEffectModel(de, measure, model).real?.traits.find((t) => t.trait === key);
  return {
    primary,
    stab,
    cell,
    trait,
    primaryRf: cell(primary, "랜덤포레스트"),
    wideXgb: cell("wide_title", "XGBoost"),
    lexXgb: cell("lexicon", "XGBoost"),
    /** stable in real news but not in shuffled news = candidate for real heterogeneity */
    stableNotPlacebo: stab.filter((x) => x.stable && !x.placeboStable),
    stableAndPlacebo: stab.filter((x) => x.stable && x.placeboStable),
    cells: stab.length,
    notice: de.notice,
    limitations: de.limitations ?? [],
  };
}
