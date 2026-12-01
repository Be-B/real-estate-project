/* Types and helpers for the JSON written by scripts/export_web_data.py. */
import type { FeatureCollection, MultiPolygon, Polygon } from "geojson";

type Num = number | null;
type Row = Record<string, unknown>;

export interface PanelData {
  schema_version: number;
  run_id: string;
  months: string[];
  districts: { code: string; name: string }[];
  columns: Record<string, { label: string; unit: string }>;
  codes: Record<string, string[]>;
  values: Record<string, (number | boolean | null)[][]>;
}

export interface MetricRow {
  model: string;
  feature_group: string;
  horizon_months: number;
  mae_pp: number;
  rmse_pp: number;
  r2?: number;
  n_train?: number;
  n_test: number;
  train_end?: string;
  test_start?: string;
  test_end?: string;
}

export interface Comparison {
  model: string;
  feature_group: string;
  reference_group?: string;
  paired_rows?: number;
  mean_error_difference_pp: number;
  interpretation?: string;
  months?: number;
  block_months?: number;
  effective_nonoverlap_blocks?: number;
  ci_95?: [number, number] | null;
  [key: string]: unknown;
}

export interface RollingValidation {
  reserved_test_start: string;
  label_cutoff: string;
  horizon_months: number;
  requested_folds: number;
  eligible_folds: number;
  validation_months: number;
  folds: { fold: number; start: string; end: string; n_train: number; n_test: number; train_months: number; test_months: number }[];
  skipped_folds: { fold: number; start: string; end: string; reason: string }[];
  method: string;
  summary: (MetricRow & { folds: number; fold_wins_against_mean: number })[];
  fold_metrics: (MetricRow & { fold: number })[];
  limitations: string[];
}

export interface Experiment {
  horizon_months: number;
  as_of_month: string;
  reporting_lag_months_assumed: number;
  train_months: number;
  test_months: number;
  evaluation_coverage?: {
    requested_start: string;
    requested_end: string;
    requested_window_rows: number;
    evaluated_rows: number;
    requested_month_count: number;
    eligible_test_months: string[];
    missing_target_rows?: number;
    missing_persistence_rows_after_target?: number;
    note?: string;
  };
  last_training_label_available_month?: string;
  target_distribution?: Record<"train" | "evaluation", { rows: number; mean_return_pct: number; median_return_pct: number; negative_share: number }>;
  seed?: number;
  features?: Record<string, string[]>;
  news_coverage?: { train: number; evaluation: number; minimum_required_share: number; b1_included: boolean; note?: string };
  information_mode?: string;
  limitations?: string[];
  rolling_validation?: RollingValidation;
  [key: string]: unknown;
}

export interface NewsMeta {
  articles: number;
  tone_method: string;
  count_definition: string;
  direction_definition: string;
  scored_articles: number;
  scored_article_share: number;
  validated_direction_measure: boolean;
  notice: string;
  original_text_public: boolean;
  quality_totals: { export_rows: number; after_provider_exclusions: number; normalized_articles: number } | null;
  coverage_month_count: number;
  coverage_start: string | null;
  coverage_end: string | null;
  acquisition: {
    start: string;
    end: string;
    verified_files: number;
    raw_rows: number;
    coverage_complete: boolean;
    query: string;
    search_scope: string;
    export_files: number;
    exports: { start: string; end: string; rows: number }[];
  };
}

export interface YoutubeCollection {
  status: "ok" | "expired" | "invalid";
  videos?: number;
  channels?: number;
  collected_comments?: number;
  unavailable_videos?: number;
  failed_videos?: number;
  start?: string;
  end?: string;
  collected_at?: string;
  delete_or_refresh_by?: string;
  complete?: boolean;
  all_comments_complete?: boolean;
  search_sample_complete?: boolean;
  policy_status?: string;
  disclaimer?: string;
}

/** Optional auxiliary block (youtube_aux.v1). See scripts/export_web_data.py docstring. */
export interface YoutubeAuxComparisonModel {
  model: string;
  paired_rows?: number;
  mae_pp?: Record<string, number>;
  rmse_pp?: Record<string, number>;
  mean_error_difference_pp: number;
  interpretation?: string;
  months?: number;
  block_months?: number;
  effective_nonoverlap_blocks?: number;
  ci_95: [number, number] | null;
  status?: string;
  note?: string;
}

export interface YoutubeAuxExperiment {
  run_id?: string;
  horizon_months: number;
  origin_start?: string;
  reporting_lag_months_assumed?: number;
  train_months?: number;
  test_months?: number;
  youtube_coverage?: Record<string, unknown> & { status?: string; reason?: string };
  metrics?: MetricRow[];
  comparison?: { loss?: string; difference?: string; notice?: string; models?: YoutubeAuxComparisonModel[] };
}

export interface YoutubeAux {
  schema?: string;
  protocol?: string;
  measurement?: string;
  validated_housing_optimism?: boolean;
  notice?: string;
  month_rule?: string;
  tone_definition?: string;
  model?: { id?: string; revision?: string; license?: string; korean_in_training_languages?: boolean };
  corpus?: {
    source_period?: { start: string; end: string };
    files_by_status?: Record<string, number>;
    unique_comments?: number;
    collected_at?: string;
  };
  coverage?: {
    start?: string;
    end?: string;
    scored_comments?: number;
    outside_requested_months?: number;
    excluded_edited_after_month?: number;
    usable_comments?: number;
    min_comments?: number;
    months_total?: number;
    months_available?: number;
  };
  human_validation?: { sample_rows?: number; labeled?: boolean };
  monthly_index?: { month: string; yt_tone: number | null; yt_comment_count?: number; yt_available?: number }[];
  experiments?: YoutubeAuxExperiment[];
  [key: string]: unknown;
}

/** Optional exploratory 6/12-month reanalysis (horizons.v1, scripts/package_horizons.py). */
export interface HorizonRq1 {
  horizon_months: number;
  positive_months: number;
  negative_months: number;
  positive_mean_pct: number;
  negative_mean_pct: number;
  difference_pp: number;
  cohens_d: number | null;
  welch_p_naive: number;
  block_months: number;
  effective_nonoverlap_blocks: number;
  block_ci_95: [number, number] | null;
  status: string;
}

export interface HorizonRun {
  run_id?: string;
  horizon_months: number;
  train_end: string;
  test_start: string;
  test_end: string;
  test_months: number;
  metrics: MetricRow[];
  vs_mean_baseline: Comparison[];
  news_vs_b0: Comparison[];
  rq1: HorizonRq1;
}

export interface Horizons {
  schema: string;
  protocol?: string;
  status: string;
  notice: string;
  horizons: HorizonRun[];
}

/** Optional exploratory history extension to 2011 (history_extension.v1, scripts/package_history_extension.py). */
export interface HistoryCrosscheckColumn {
  missing_mismatch: number;
  exact_cells: number;
  max_abs_diff: number | null;
  mean_abs_diff: number | null;
}

export interface HistoryExtensionFile {
  file: string;
  kind: string;
  sha256: string;
  rows: number;
  dropped_nonpositive_area: number;
  contract_period: [string, string];
}

export interface HistoryFold {
  fold: number;
  start: string;
  end: string;
  train_months: number;
  n_test: number;
}

export interface HistoryExtension {
  schema: string;
  protocol?: string;
  status: string;
  notice: string;
  data: {
    source: string;
    files: HistoryExtensionFile[];
    crosscheck_2014: { period: string; district_months: number; columns: Record<string, HistoryCrosscheckColumn> };
    rent_available_from: string;
  };
  panel: { start: string; end: string; rows: number; price_missing_rows: number };
  primary: {
    design: string;
    folds: HistoryFold[];
    pooled_mae: MetricRow[];
    vs_mean_baseline: Comparison[];
  };
  training_history_effect: {
    design: string;
    folds: HistoryFold[];
    extended_vs_mean: Comparison[];
    base2014_vs_mean: Comparison[];
    extended_minus_base2014: Comparison[];
  };
  holdout: {
    note: string;
    h6_vs_mean: Comparison[];
    h6_extended_minus_base2014: Comparison[];
    h12_vs_mean: Comparison[];
  };
  news_groups_evaluated: boolean;
  [key: string]: unknown;
}

/** Optional exploratory Korean news classifier index (news_classifier.v1). */
export interface ClassifierHorizon {
  horizon_months: number;
  test_start: string;
  test_end: string;
  n_test: number;
  news_mae: { model: string; feature_group: string; mae_pp_lexicon: number; mae_pp_classifier: number }[];
  classifier_vs_b0: Comparison[];
  classifier_vs_lexicon: Comparison[];
  classifier_vs_mean_baseline: Comparison[];
  rq1: HorizonRq1;
}

export interface NewsClassifier {
  schema: string;
  protocol?: string;
  status: string;
  measurement: string;
  notice: string;
  validated_direction_measure: boolean;
  model: { id: string; revision: string; license: string };
  articles: {
    normalized_after_dedupe: number;
    in_coverage_months?: number;
    model_label_counts: Record<"neutral" | "negative" | "positive", number>;
    polarity_mean?: number;
    polarity_std?: number;
  };
  index_stats?: Record<string, number>;
  seoul_fallback_share: number;
  human_validation: { sample_rows: number; labeled: boolean };
  seoul_monthly: { month: string; seoul_articles: number; seoul_tone: number | null; district_rows: number }[];
  horizons: ClassifierHorizon[];
}

export interface Research {
  schema_version: number;
  training_end: string;
  news_status: string;
  limitations: string[];
  diagnostics: {
    horizon_months: number;
    target_eda: {
      rows: number;
      histogram: { counts: number[]; edges: number[] };
      quantiles: Record<string, number>;
      year_summaries: { year: string; rows: number; mean: number; median: number; std: number; q25: number; q75: number }[];
      spearman_correlations: { feature: string; rho: number; rows: number }[];
      note: string;
    };
    quality: { rate_cutpoints_pct: number[]; by_rate_regime: { rate_regime: string; rows: number; missing_prices: number; missing_share: number }[]; note: string };
    rq1_news: { status: string; note: string };
    structural_rate_contrast: Row & {
      status: string;
      note: string;
      low_rate: Row & { months: number; mean: number };
      high_rate: Row & { months: number; mean: number };
      high_minus_low: number;
      welch: { statistic: number; p_value_naive: number; ci_95_naive: [number, number] };
      levene_p_naive: number;
      mann_whitney: { statistic: number; p_value_naive: number };
      hedges_g: number;
    };
    linear_regression: {
      rows: number;
      features: string[];
      coefficients: { feature: string; coefficient_pp_per_sd: number; standard_error: number; p_value_naive: number }[];
      vif: { feature: string; vif: number }[];
      r_squared: number;
      adjusted_r_squared: number;
      residual_diagnostics: {
        qq_points: { theoretical: number; residual: number }[];
        shapiro: Row;
        breusch_pagan: Row;
        durbin_watson_row_order: number;
        monthly_mean_residual_acf: { lag_months: number; correlation: number }[];
      };
      note: string;
    };
    permutation_importance: {
      repeats: number;
      rows: { model: string; feature_group: string; feature: string; mae_increase_pp: number; repeat_std_pp: number }[];
      note: string;
    };
    model_error_comparison: { models: Comparison[]; loss: string; difference: string };
    limitations: string[];
  };
  clustering: {
    status: string;
    reason?: string;
    selected_k: number;
    selected_mean_pairwise_ari: number;
    selected_silhouette: number;
    pca_explained_variance_ratio: number[];
    assignments: { gu_code: string; gu: string; cluster: number; cluster_name: string; pc1: number; pc2: number }[];
    profiles: { cluster: number; cluster_name: string; district_count: number; mean_price_per_m2: number; mean_jeonse_ratio: number; mean_trade_cnt: number; return_volatility: number; [k: string]: unknown }[];
    candidates: { k: number; valid: boolean; silhouette: number; mean_pairwise_ari: number; stable: boolean }[];
    feature_definitions: Record<string, string>;
    model_use: string;
    training_start: string;
    training_end_actual: string;
    stability_repeats: number;
    cluster_numbering?: string;
  };
  segment_errors: { dimension: string; segment: string; model: string; feature_group: string; rows: number; months: number; mae_pp: number; rmse_pp: number }[];
  news_hypothesis: Row & {
    status: string;
    available_months: number;
    positive_months: number;
    negative_months: number;
    positive_mean_pct: number;
    negative_mean_pct: number;
    difference_pp: number;
    cohens_d: number | null;
    welch_p_naive: number;
    welch_ci_95_naive: [number, number];
    levene_p_naive: number;
    mann_whitney_p_naive: number;
    shapiro_positive_p_naive: number;
    shapiro_negative_p_naive: number;
    qq_points: { group: string; theoretical: number; observed_return_pct: number }[];
    block_months: number;
    effective_nonoverlap_blocks: number;
    valid_bootstrap_draws: number;
    block_ci_95: [number, number] | null;
    threshold_rule: string;
    note: string;
  };
  news_model_gain: { status: string; comparisons: Comparison[] };
  news_topics: {
    status: string;
    training_start_actual: string;
    training_end_actual: string;
    training_articles: number;
    eligible_training_articles: number;
    vocabulary_size: number;
    total_articles_transformed: number;
    n_topics: number;
    text_processor?: string;
    tfidf_terms: { term: string; weight: number }[];
    topics: { topic: number; terms: string[] }[];
    monthly_topic_shares: ({ month: string } & Record<string, number | string>)[];
    notice: string;
  };
}

/** Optional exploratory plan items C1 (RQ3) and C2 (KPI) (plan_tests.v1, scripts/package_plan_tests.py). */
export interface Rq3Coefficient {
  estimate: number;
  se: number;
  p_value: number;
}

export interface Rq3Run {
  measure: "lexicon" | "classifier" | "classifier_location";
  role: "primary" | "sensitivity";
  horizon_months: number;
  sample: { rows: number; months: number; districts: number; first_month: string; last_month: string; seoul_fallback_share: number };
  reference_type: string;
  coefficients: Record<string, Rq3Coefficient>;
  news_tone_slopes: { cluster_name: string; districts: number; rows: number; news_tone_slope: number; se: number; ci_95: [number, number]; p_value: number }[];
  joint_wald: { terms: string[]; statistic: number; df: number; p_value: number; alpha: number; reject_null: boolean };
  r_squared: number;
  covariance: { type: string };
}

export interface KpiModelRow {
  model: string;
  feature_group: string;
  n: number;
  buy_signals: number;
  actual_buy: number;
  true_positive: number;
  precision: number | null;
  recall: number | null;
  accuracy: number | null;
  mean_realized_advantage_pp: number;
}

export interface KpiScope {
  district_months: number;
  months: number;
  first_month: string;
  last_month: string;
  actual_buy_share: number;
  mean_break_even_pct: number;
  models: KpiModelRow[];
  conventional: Omit<KpiModelRow, "model" | "feature_group">;
  primary_comparison: {
    model: string;
    feature_group: string;
    paired_rows: number;
    mean_advantage_difference_pp: number;
    effective_nonoverlap_blocks: number;
    ci_95: [number, number] | null;
    status: string;
  };
}

export interface PlanTests {
  schema: string;
  status: string;
  notice: string;
  limitations: string[];
  deviations?: { item: string; protocol: string; actual: string; reason: string }[];
  rq3: {
    model: string;
    clustering: { training_end: string; selected_k: number; status: string; districts_per_type: Record<string, number> };
    runs: Rq3Run[];
    limitation?: string;
  };
  kpi: {
    assumptions: { area_m2: number; equity_share: number; loan_spread_pp: number; months: number };
    rules: { truth: string; model: string; conventional: string; realized_advantage: string };
    conventional_thresholds: { holdout: { train_end: string; rows: number; threshold: number } };
    primary: string;
    scopes: { holdout: KpiScope; rolling: KpiScope; pooled: KpiScope };
  };
}

/** Optional exploratory cluster-type (B0c) and policy-event (B0p) features (feature_groups.v1). */
export interface FeatureComparisons {
  models: (Comparison & { mae_pp: { a: number; b: number }; status: string })[];
}

export interface FeatureGroupRun {
  feature_group: "B0c" | "B0p";
  horizon_months: number;
  test_start: string;
  test_end: string;
  test_months: number;
  metrics: MetricRow[];
  holdout_vs_b0: FeatureComparisons;
  rolling: { eligible_folds: number; pooled_vs_b0: FeatureComparisons };
  cluster_assignments?: { folds: { training_end: string; selected_k: number }[] };
  policy_events?: { events: number; first_announced_date: string; last_announced_date: string; direction_counts: Record<string, number> };
}

export interface FeatureGroups {
  schema: string;
  status: string;
  notice: string;
  horizons: { horizon_months: number; B0c: FeatureGroupRun; B0p: FeatureGroupRun }[];
}

/** Optional exploratory STL seasonality and SHAP (eda_extras.v1). */
export interface StlSeries {
  trend_strength: number;
  seasonal_strength: number;
  seasonal_by_calendar_month: { calendar_month: number; seasonal_pct_of_mean_price?: number; seasonal_pct_approx?: number }[];
}

export interface CalendarKw {
  h_statistic: number;
  p_value: number;
  n: number;
  by_calendar_month: { calendar_month: number; n: number; median: number; mean: number }[];
}

export interface ShapRanking {
  rows: number;
  ranking: { rank: number; feature: string; mean_abs_shap_pp: number; mean_shap_pp: number }[];
  news_by_origin_year: { origin_year: number; rows: number; news_tone_mean_shap_pp: number; news_tone_mean_value: number }[];
}

export interface EdaExtras {
  schema: string;
  status: string;
  notice: string;
  seasonality: {
    series: { start: string; end: string; months: number };
    price_stl: StlSeries;
    trade_stl: StlSeries;
    price_change_by_calendar_month: CalendarKw;
    trade_change_by_calendar_month: CalendarKw;
    limitations: string[];
  };
  shap: {
    model: string;
    feature_group: string;
    horizon_months: number;
    refit_check: { max_abs_difference: number };
    units: string;
    holdout: ShapRanking;
    limitations: string[];
  };
}

export interface WorkbenchBundle {
  schema_version: number;
  run: {
    run_id: string;
    is_demo: boolean;
    label?: string;
    created_at?: string;
    data_as_of?: string;
    data_complete?: boolean;
    row_count?: number;
    source_names?: string[];
    information_mode?: string;
    not_implemented?: string[];
    notice?: string;
    runtime?: Row;
    analysis_runtime?: Row;
    files_sha256?: Record<string, string>;
  };
  news: NewsMeta;
  experiment: Experiment;
  metrics: MetricRow[];
  predictions: {
    horizon_months: number;
    months: string[];
    series: { model: string; feature_group: string }[];
    by_gu: Record<string, { y_true: Num[]; y_pred: Num[][] }>;
  };
  research: Research;
  sources: { name: string; access: string; coverage: string; implemented: boolean; note: string; url: string }[];
  geo_attribution: Record<string, string | number | null>;
  optional_sections: string[];
  youtube_collection?: YoutubeCollection;
  youtube_aux?: YoutubeAux;
  horizons?: Horizons;
  news_classifier?: NewsClassifier;
  history_extension?: HistoryExtension;
  plan_tests?: PlanTests;
  feature_groups?: FeatureGroups;
  eda_extras?: EdaExtras;
  effect_bounds?: EffectBounds;
  dong_matching?: DongMatching;
  opinion_only?: OpinionOnly;
  sopmi?: Sopmi;
  location_matching?: LocationMatching;
  appendix_h_core?: AppendixHCore;
  appendix_h_ts?: AppendixHTs;
  signal_search?: SignalSearch;
  appendix_j?: AppendixJ;
  district_effects?: DistrictEffects;
  study_v2?: StudyV2;
}


/* ---------- weakness follow-up blocks (effect_bounds.v1, dong_matching.v1) ---------- */

export interface EffectBoundRow {
  measure: string;
  model: string;
  feature_group: string;
  reference: string;
  point_pp: number;
  ci_95: [number, number];
  max_improvement_pp: number;
  max_worsening_pp: number;
  reference_mae_pp: number;
  max_improvement_share_of_reference_mae: number;
  blocks: number;
}

export interface EffectBoundGroup {
  comparisons: number;
  ci_excluding_zero_below: number;
  ci_excluding_zero_above: number;
  largest_compatible_improvement_pp: number;
  largest_compatible_improvement_share: number;
  at: { measure: string; model: string; feature_group: string };
  median_compatible_improvement_pp: number;
}

export interface EffectBounds {
  schema?: string;
  status?: string;
  horizon_months: number;
  notice: string;
  news: EffectBoundGroup;
  youtube: EffectBoundGroup;
  rows: EffectBoundRow[];
}

export interface DongMatchingNewsMae {
  model: string;
  feature_group: string;
  mae_pp_gu_name: number;
  mae_pp_dong: number;
}

export interface DongMatchingHorizon {
  horizon_months: number;
  test_start: string;
  test_end: string;
  n_test: number;
  news_mae: DongMatchingNewsMae[];
  rq1: { difference_pp: number; block_ci_95?: [number, number] | null; effective_nonoverlap_blocks?: number };
  dong_vs_b0: Comparison[];
  dong_vs_gu_name: Comparison[];
}

export interface DongMatching {
  schema?: string;
  status?: string;
  notice: string;
  dictionary: { source: string; path: string; names: number; ambiguous_excluded: number; ambiguous_names: { dong: string }[] };
  match: { articles: number; with_district_before: number; with_district_after: number; gained_district: number; with_dong_match: number; top_dongs: { dong: string; articles: number }[] };
  false_positive_review: { status: string; note: string; sample_size: number };
  seoul_fallback_share: { before: number; after: number; district_rows_before: number; district_rows_after: number; rows: number };
  post_hoc_diagnostic: { dropped_names: string[]; articles_matching_dropped_names: number };
  horizons: DongMatchingHorizon[];
  rq3_primary_rerun: { runs: { measure: string; role: string; horizon_months: number; joint_wald: { statistic: number; df: number; p_value: number; reject_null: boolean } }[] };
  limitations?: string[];
}

/* ---------- news-only / YouTube-only models (opinion_only.v1, appendix E) ---------- */

export interface OpinionOnlyMae {
  model: string;
  feature_group: string;
  mae_pp: number;
  rmse_pp?: number;
  r2?: number;
}

export interface OpinionOnlyHorizon {
  horizon_months: number;
  run_id: string;
  train_end: string;
  test_start: string;
  test_end: string;
  test_months: number;
  n_test: number;
  status: string;
  features?: Record<string, string[]>;
  mae: OpinionOnlyMae[];
  /** opinion group − G0 (district dummies only); news rows use N_, YouTube rows Yo_ */
  N_minus_G0?: Comparison[];
  N_minus_mean?: Comparison[];
  N_minus_B0?: Comparison[];
  Yo_minus_G0?: Comparison[];
  Yo_minus_mean?: Comparison[];
  Yo_minus_B0?: Comparison[];
  G0_minus_mean_supplementary?: Comparison[];
}

export interface OpinionOnlyMeasure {
  measure: string;
  label: string;
  opinion_group: "N" | "Yo";
  horizons: OpinionOnlyHorizon[];
}

export interface OpinionOnly {
  schema?: string;
  protocol?: string;
  status?: string;
  notice: string;
  settings?: Record<string, string>;
  deviations?: unknown[];
  measures: OpinionOnlyMeasure[];
}

/* ---------- SO-PMI automatic lexicon (sopmi.v1, appendix G) and BigKinds location entities (location_matching.v1, appendix F) ---------- */

export interface SopmiWord {
  word: string;
  so: number;
  df: number;
}

export interface SopmiHorizon {
  horizon_months: number;
  rq1: { horizon_months: number; positive_months: number; negative_months: number; status: string };
  news_mae: { model: string; feature_group: string; mae_pp_classifier: number; mae_pp_sopmi: number }[];
  sopmi_vs_b0: Comparison[];
  sopmi_vs_classifier: Comparison[];
  sopmi_vs_mean_baseline: Comparison[];
}

export interface Sopmi {
  schema?: string;
  status?: string;
  notice: string;
  seeds: { positive: string[]; negative: string[] };
  lexicon: { training_titles: number; positive_words: number; negative_words: number; positive: SopmiWord[]; negative: SopmiWord[] };
  articles: { in_coverage_months: number; nonzero_share_articles: number; sign_counts: { 낙관: number; 중립: number; 비관: number } };
  seoul_monthly: { month: string; seoul_articles: number; seoul_tone: number }[];
  horizons: SopmiHorizon[];
  deviations?: { item: string; actual: string }[];
  limitations?: string[];
}

export interface LocationHorizon {
  horizon_months: number;
  test_start: string;
  test_end: string;
  n_test: number;
  news_mae: { model: string; feature_group: string; mae_pp_title: number; mae_pp_location: number }[];
  rq1: { difference_pp: number; block_ci_95?: [number, number] | null; effective_nonoverlap_blocks?: number };
  location_vs_b0: Comparison[];
  location_vs_title: Comparison[];
  location_vs_mean_baseline: Comparison[];
}

export interface LocationRule {
  match: { articles: number; with_district_title_only: number; with_district_location_only: number; with_district_after: number };
  seoul_fallback_share: number;
  district_rows: number;
}

export interface LocationMatching {
  schema?: string;
  status?: string;
  notice: string;
  source: { location_files: number; articles: number };
  seoul_fallback_share: { title_gu_name: number; title_gu_or_dong: number; primary: number; rows: number };
  primary: LocationRule;
  false_positive_review: {
    status: string;
    note: string;
    sample_size: number;
    post_hoc_descriptive: { location_only_articles: number; location_only_articles_whose_sole_matched_entity_is: Record<string, number> };
  };
  horizons: LocationHorizon[];
  rq3_primary_rerun: { runs: { measure: string; role: string; horizon_months: number; joint_wald: { statistic: number; df: number; p_value: number; reject_null: boolean } }[] };
  limitations?: string[];
}

/* ---------- literature-based additions (appendix_h_core.v1, appendix_h_ts.v1, appendix H) ---------- */

export interface HTestStat {
  months: number;
  mean_loss_differential?: number;
  mean_adjusted_differential?: number;
  hac_lags: number;
  statistic: number | null;
  p_value: number | null;
  reject_5pct: boolean | null;
  status: string;
}

export interface FormalTest {
  measure: string;
  horizon_months: number;
  model: string;
  group: string;
  reference_group?: string;
  nested: boolean;
  months: number;
  mse: { model: number; reference: number };
  mae: { model: number; reference: number };
  dm_squared: HTestStat;
  dm_absolute: HTestStat;
  cw_squared: HTestStat;
}

export interface FormalCell {
  dm_squared: { tests: number; computed: number; reject_favoring_model: number; reject_favoring_reference: number };
  dm_absolute: { tests: number; computed: number; reject_favoring_model: number; reject_favoring_reference: number };
  cw_squared: { tests: number; computed: number; reject_favoring_larger_model: number };
}

export type FormalSummaryKey = "all" | "h6" | "h12" | "h24";

export interface DirectionRow {
  measure: string;
  horizon_months: number;
  model: string;
  group: string;
  n: number;
  hit_rate: number;
  always_up_hit_rate: number;
  predicted_up_share: number;
  pt_statistic: number | null;
  pt_p_value: number | null;
  status: string;
}

export interface AppendixHCore {
  schema?: string;
  status?: string;
  notice: string;
  deviations?: string[];
  formal_tests: {
    news_vs_b0: { summary: Record<FormalSummaryKey, FormalCell>; tests: FormalTest[] };
    y1_vs_b1: { summary: Partial<Record<FormalSummaryKey, FormalCell>>; tests: FormalTest[] };
  };
  direction: DirectionRow[];
  opinion_only_location: {
    horizons: {
      horizon_months: number;
      status: string;
      mae: { model: string; feature_group: string; mae_pp: number }[];
      N_minus_G0: Comparison[];
    }[];
  };
  feature_additions: {
    horizons: {
      horizon_months: number;
      status: string;
      mae: { model: string; feature_group: string; mae_pp: number }[];
      B0v_minus_B0: Comparison[];
      B0g_minus_B0: Comparison[];
      identity_check: { holdout: { identical: boolean }; rolling_audit: { identical: boolean } };
    }[];
  };
}

export interface LpPoint {
  h: number;
  coef_pp: number;
  ci_95: [number, number];
  p_value: number;
}

export interface LpResult {
  shock: string;
  response: string;
  shock_scale_sd: number;
  path: LpPoint[];
  peak_abs: LpPoint;
}

export interface GrangerRow {
  causing: string;
  caused: string;
  f_stat: number;
  p_value: number;
}

export interface TsPeriodMeasure {
  var: { start: string; end: string; observations: number; lag_order_aic: number; stable: boolean; granger: GrangerRow[] };
  local_projections: LpResult[];
}

export interface EventDirection {
  direction: "tighten" | "ease" | "supply";
  events: number;
  mean_path_pp: Record<string, number>;
  pre_mean_pp: number;
  post_mean_pp: number;
  post_minus_pre_pp: number;
  year_blocks: number;
  ci_95: [number, number] | null;
  status: string;
}

export interface AppendixHTs {
  schema?: string;
  status?: string;
  notice: string;
  deviations?: string[];
  search_trends: {
    collection: {
      status: string;
      terms: Record<string, string>;
      months: number;
      first_month: string;
      last_month: string;
      summary: Record<string, { mean: number; max: number; min: number; share_le_2: number }>;
    };
    b0t: { horizon_months: number; b0_replication_check: string; holdout_b0t_minus_b0: Comparison[]; rolling: { pooled_b0t_minus_b0: Comparison[] } }[];
  };
  seoul_timeseries: {
    periods: Record<"pre_test_2014_2021" | "full", Record<"location", TsPeriodMeasure>>;
  };
  event_study: {
    events_used: number;
    dropped_incomplete_window: string[];
    by_direction: EventDirection[];
    overlap: { events: number; events_with_other_event_in_window: number; events_with_same_direction_event_in_window: number };
  };
}

/* ---------- signal_search.v1 (appendix I, exploratory hypothesis search) ---------- */
export interface SignalSearchTest {
  item: number;
  measure: string;
  horizon_months: number;
  target: string;
  subgroup: string;
  model: string;
  group: string;
  reference_group: string;
  mae_reference: number;
  mae_model: number;
  diff: number;
  ci_95: [number, number] | null;
  dm_p: number | null;
  bh_q: number | null;
  survives_fdr_10pct: boolean;
  favors: string;
}

export interface SignalSearchPlaceboRun {
  run_id: string;
  seeds: number[];
  models: { model: string; original_diff: number; shuffled_diffs: number[]; shuffled_mean_diff: number; shuffled_min_diff: number; placebo_pass: boolean }[];
}

export interface SignalSearch {
  schema: string;
  status?: string;
  notice: string;
  family_size: number;
  fdr_level: number;
  raw_p_below_0_05: { count: number; favoring_news: number; favoring_b0: number };
  surviving_fdr_10pct: number;
  limitations?: string[];
  placebo: { rule: string; runs: SignalSearchPlaceboRun[] };
  survivors: (SignalSearchTest & { run_id: string; placebo_pass: boolean })[];
  tests: SignalSearchTest[];
}

/* ---------- appendix_j.v1 (broadened query, title / body-excerpt classifier index) ---------- */
export interface AppendixJPlaceboModel {
  model: string;
  original_diff: number;
  original_ci_95: [number, number] | null;
  shuffled: { seed: number; diff: number; ci_95: [number, number] | null; dm_p: number | null }[];
  shuffled_seed42_diff: number;
  shuffled_mean_diff: number;
}

export interface AppendixJHorizon {
  horizon_months: number;
  test_start: string;
  test_end: string;
  n_test: number;
  news_mae: { model: string; feature_group: string; mae_pp_existing_location: number; mae_pp_new: number }[];
  rq1: HorizonRq1;
  vs_b0: Comparison[];
  vs_existing_location_index: Comparison[];
  vs_mean_baseline: Comparison[];
}

export interface AppendixJIndex {
  horizons: AppendixJHorizon[];
  placebo_h6_b1: { placebo: string; horizon_months: number; feature_group: string; models: AppendixJPlaceboModel[] };
}

export interface AppendixJ {
  schema: string;
  status: string;
  notice: string;
  download: {
    query: string;
    months: number;
    rows_total: number;
    rows_with_body: number;
    body_excerpt_chars: number;
    overlap_with_original_query: { original_articles: number; wide_articles: number; original_in_wide: number; wide_only: number };
  };
  j1_title_scoring: { scored: number };
  index: Record<"J1" | "J2", { scored_articles: number; match: { with_district_title_only: number; with_district_after: number }; seoul_fallback_share_title_only: number; seoul_fallback_share: number }>;
  body_vs_title_classifier_correlation: {
    district_month: { rows: number; pearson: number; spearman: number };
    seoul_month_mean: { months: number; pearson: number };
    article: { rows: number; pearson: number; spearman: number };
  };
  results: Record<"J1" | "J2", AppendixJIndex>;
  limitations?: string[];
}

/* ---------- district_effects.v1 (appendix L, per-district B1 - B0 at 6 months) ---------- */
export interface DistrictEffectDistrict {
  gu_code: string;
  gu: string;
  months: number;
  complete_months?: boolean;
  diff: number;
  ci_95: [number, number] | null;
  dm_p: number | null;
  diff_first_half: number | null;
  diff_second_half: number | null;
  fdr_q: number | null;
}

export interface DistrictTraitRow {
  trait: string;
  label: string;
  spearman: number;
  perm_p: number;
  fdr_q: number;
}

export interface DistrictStability {
  spearman_first_vs_second_half: number;
  perm_p_one_sided: number;
  first_half: string;
  second_half: string;
}

export interface DistrictEffectModel {
  model: string;
  stability: DistrictStability;
  stage2_significant?: boolean;
  trait_interpretation?: "descriptive_only" | "confirmatory_candidate";
  near_constant_traits?: string[];
  districts_fdr_10pct: number;
  districts_ci_excludes_zero_improving: number;
  districts_ci_excludes_zero_worsening: number;
  traits: DistrictTraitRow[];
  districts?: DistrictEffectDistrict[];
  district_diff_sd?: number;
  best_district_diff?: number;
}

export type DistrictMeasureKey = "lexicon" | "classifier_title" | "classifier_location" | "wide_title" | "wide_body";

export interface DistrictEffectMeasure {
  run_id: string;
  models: DistrictEffectModel[];
  traits_by_district: Record<string, number | string>[];
  placebo_seed42: { run_id: string; models: DistrictEffectModel[] };
}

export interface DistrictEffects {
  schema: string;
  status: string;
  notice: string;
  conventions: { test_start: string; first_half: string; second_half: string; permutations: number; traits_period: string };
  primary_measure: DistrictMeasureKey;
  measures: Record<DistrictMeasureKey, DistrictEffectMeasure>;
  limitations?: string[];
}

export type SeoulGeo = FeatureCollection<Polygon | MultiPolygon, { gu_code: string; gu: string }>;

export interface WorkbenchData {
  bundle: WorkbenchBundle;
  panel: PanelData;
  geo: SeoulGeo;
}

export async function loadWorkbench(base = "./data/"): Promise<WorkbenchData> {
  const get = async <T,>(name: string): Promise<T> => {
    const response = await fetch(base + name);
    if (!response.ok) throw new Error(`${name}: HTTP ${response.status}`);
    return (await response.json()) as T;
  };
  const [bundle, panel, geo] = await Promise.all([
    get<WorkbenchBundle>("bundle.json"),
    get<PanelData>("panel.json"),
    get<SeoulGeo>("seoul_gu.geojson"),
  ]);
  if (bundle.schema_version !== 1 || panel.schema_version !== 1) {
    throw new Error("웹 데이터 schema_version이 1이 아닙니다. 내보내기 스크립트를 다시 실행하세요.");
  }
  return { bundle, panel, geo };
}

/* ---------- panel helpers ---------- */

export interface MonthRow {
  month: string;
  [column: string]: number | boolean | string | null;
}

export function districtIndex(panel: PanelData, gu: string): number {
  return panel.districts.findIndex((d) => d.name === gu);
}

export function numAt(panel: PanelData, column: string, gi: number, mi: number): number | null {
  const v = panel.values[column]?.[gi]?.[mi];
  return typeof v === "number" ? v : null;
}

/** Rows for one district within [start, end], with tone_source decoded. */
export function districtRows(panel: PanelData, gu: string, start: string, end: string): MonthRow[] {
  const gi = districtIndex(panel, gu);
  if (gi < 0) return [];
  const rows: MonthRow[] = [];
  panel.months.forEach((month, mi) => {
    if (month < start || month > end) return;
    const row: MonthRow = { month };
    for (const [col, matrix] of Object.entries(panel.values)) {
      const v = matrix[gi][mi];
      if (panel.codes[col] && typeof v === "number") row[col] = panel.codes[col][v] ?? null;
      else row[col] = v;
    }
    rows.push(row);
  });
  return rows;
}

/** One month across all districts. */
export function monthRows(panel: PanelData, month: string) {
  const mi = panel.months.indexOf(month);
  return panel.districts.map((d, gi) => ({
    gu_code: d.code,
    gu: d.name,
    price_per_m2: mi < 0 ? null : numAt(panel, "price_per_m2", gi, mi),
    jeonse_ratio: mi < 0 ? null : numAt(panel, "jeonse_ratio", gi, mi),
    trade_cnt: mi < 0 ? null : numAt(panel, "trade_cnt", gi, mi),
    present: mi >= 0,
  }));
}

export function countWhere(panel: PanelData, column: string, predicate: (v: number | boolean | null) => boolean) {
  let n = 0;
  for (const row of panel.values[column] ?? []) for (const v of row) if (predicate(v)) n += 1;
  return n;
}

export const FEATURE_LABELS: Record<string, string> = {
  price_per_m2: "면적당 가격",
  jeonse_ratio: "전세가율",
  base_rate: "기준금리",
  trade_cnt: "거래 건수",
  ret_6m: "직전 6개월 변동률",
  ret_12m: "직전 12개월 변동률",
  rate_chg: "12개월 금리 변화",
  bldg_age: "건축 연수",
  gu_code: "자치구",
  news_tone: "가격 방향 지수",
  news_count: "뉴스 기사 수",
  topic_1_share: "토픽 1 비중",
  topic_2_share: "토픽 2 비중",
};

export const GROUP_LABELS: Record<string, string> = {
  baseline: "단순 기준선",
  S0: "S0 · 가격·전세가율·금리·구",
  B0: "B0 · S0+거래·시차·건축연령",
  B1: "B1 · B0+기사 수·방향 점수",
  B2: "B2 · B1+학습 기간 토픽",
};

/* ---------- study_v2.v1 (KB index panel, survey ceiling, trained news classifier, ridge with gu fixed effects) ---------- */
export interface StudyV2Test {
  statistic: number | null;
  p_value: number | null;
  status: string;
}

export interface StudyV2Comparison {
  model: string;
  horizon: number;
  b: string;
  a: string;
  months: number;
  mae_a_pp: number;
  mae_b_pp: number;
  diff_b_minus_a_pp: number;
  ci_95: [number, number] | null;
  dm_absolute: StudyV2Test;
  subperiods?: Record<string, number>;
  /** primary only */
  holm_p?: number;
  reject_5pct_holm?: boolean;
  /** secondary and robustness */
  question?: string;
  check?: string;
  bh_q?: number;
  significant_fdr_10pct?: boolean;
}

export interface StudyV2Level {
  model: string;
  feature_group: string;
  rows: number;
  mae_pp: number;
}

export interface StudyV2Correlation {
  n: number;
  r: number;
  n_effective: number;
  p_value_adjusted: number;
}

export type StudyV2SurveyKey = "buyer_superiority" | "price_outlook" | "trade_activity";

export interface StudyV2District {
  model: string;
  horizon: number;
  b: string;
  a: string;
  first_half: string;
  second_half: string;
  stability_spearman: number;
  stability_perm_p_one_sided: number;
  placebo_share_at_least_real: number;
  districts_improving: number;
  districts_fdr_10pct: number;
  districts_ci_excludes_zero_improving: number;
  districts_ci_excludes_zero_worsening: number;
  districts: { gu_code: string; gu: string }[];
}

export interface StudyV2Classifier {
  method: string;
  train_period: string;
  chosen_C: number;
  holdout_period: string;
  holdout_n: number;
  accuracy: number;
  macro_f1: number;
  cohen_kappa: number;
  majority_share: number;
  per_class_recall: Record<string, number>;
  note: string;
}

export interface StudyV2 {
  schema: string;
  classifier?: StudyV2Classifier;
  status: string;
  design: { groups: Record<string, string>; horizons: number[]; baselines: string[] };
  power: {
    months: number;
    standard_error_pp: number;
    alpha_two_sided: number;
    power: number;
    mde_mae_difference_pp: number;
    f_mae_pp: number;
    mde_relative_to_f_mae: number;
  };
  primary: { Q1: StudyV2Comparison; Q2: StudyV2Comparison };
  f_vs_g0: Record<string, StudyV2Comparison>;
  levels: Record<string, StudyV2Level[]>;
  secondary: StudyV2Comparison[];
  q3: Record<StudyV2SurveyKey, { level: StudyV2Correlation; change: StudyV2Correlation; months: string; bh_q_level: number; bh_q_change: number }>;
  districts: { Q1: StudyV2District; Q2: StudyV2District };
  robustness: {
    label: string;
    comparisons: StudyV2Comparison[];
    r1_definition: { survey_reference: string; ref_week_exact_share: number; corr_post_survey_ret_target_1: number; corr_post_survey_ret_news_tone: number };
    r2_kept_article_share: number;
    r3_dropped_article_share: number;
  };
  deviations: string[];
  limitations: string[];
  replication?: StudyV2Replication;
  extensions?: StudyV2Extensions;
  youtube?: StudyV2Youtube;
  youtube_expanded?: StudyV2YoutubeExpanded;
}

/* ---------- study_v2 §9–§10 (replication, extensions, YouTube) ---------- */
export interface StudyV2Placebo {
  draws: number;
  at_least_as_good: number;
  empirical_p: number;
  placebo_median: number;
  placebo_q05: number;
}

/** A comparison from the §9/§10 runs: the base fields plus one-sided p and the strong AR(1) placebo. */
export interface StudyV2Run extends StudyV2Comparison {
  name?: string;
  label?: string;
  grid?: string;
  role?: string;
  index?: string;
  dm_one_sided_p?: number;
  strong_placebo?: StudyV2Placebo;
  direction_a?: { hit_rate: number; always_up_hit_rate: number };
  direction_b?: { hit_rate: number; always_up_hit_rate: number };
}

export interface StudyV2Replication {
  scope_note: string;
  c2_sample: { train_from: string; origins: string; rows: number };
  confirmatory: { C2: StudyV2Run };
  recomputes: { name: string; label: string; narrow_grid: StudyV2Run; wide_grid: StudyV2Run }[];
  alpha_choice: { comparison: string; grid: string; group: string; share_at_upper_bound: number }[];
}

export interface StudyV2ClassifierScore {
  n: number;
  accuracy: number;
  macro_f1: number;
  cohen_kappa: number;
}

export interface StudyV2Extensions {
  classifier: {
    dl: { base_model: { id: string }; hyperparameters: { epochs: number }; counts: { fit: number; labeled_holdout: number }; holdout: StudyV2ClassifierScore };
    tfidf: StudyV2ClassifierScore;
    title_polarity_corr_dl_tfidf: number;
  };
  q2: { indexes: Record<string, { comparisons: StudyV2Run[] }> };
}

export interface StudyV2Youtube {
  measurement: {
    videos: number;
    comments_usable: number;
    title_coverage_from_origins: { months: number; months_with_items: number; per_month_median: number };
  };
  comparisons: StudyV2Run[];
}

/** §10.2: the YouTube comparison rerun on a larger official-API sample (exploratory). */
export interface StudyV2YoutubeExpanded {
  collection: {
    order: string;
    months: number;
    videos_selected: number;
    excluded_channels: number;
    months_more_available: number;
    method: string;
  };
  measurement: {
    videos: number;
    count_distribution_from_origins: { months: number; median: number; min: number; max: number };
    title_coverage_from_origins: { per_month_median: number };
    description_coverage_from_origins: { per_month_median: number };
  };
  sample: { train_from: string; rows_to: string; rows: number; origins_from: string };
  comparisons: StudyV2Run[];
  bh_family: string[];
  deviations: string[];
}
