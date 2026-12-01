/**
 * Step 10 (연구 v2). Every figure on the step is read from bundle.study_v2 through this
 * module, including the news-classifier holdout figures (bundle.study_v2.classifier).
 */
import type { StudyV2, StudyV2Comparison, StudyV2Run, StudyV2SurveyKey } from "./data";

/** Holdout (2020-01 onward) result of the TF-IDF + logistic regression direction classifier. */
export function classifierHoldout(v2: StudyV2) {
  const c = v2.classifier;
  if (!c) return null;
  return {
    accuracy: c.accuracy,
    majorityShare: c.majority_share,
    kappa: c.cohen_kappa,
    trainPeriod: c.train_period.replace(/-\d{2}/g, "").replace("~", "–"),
  };
}

export const V2_HORIZONS = [1, 3, 6] as const;
export type V2Horizon = (typeof V2_HORIZONS)[number];

export const V2_GROUP_LABELS: Record<string, string> = {
  G0: "G0 · 구 가격 수익률",
  F: "F · 기본 변수",
  S: "S · F + 설문 심리",
  N: "N · F + 뉴스 방향",
  SN: "SN · F + 설문 + 뉴스",
  "F+": "F+ · F + 월중 주간 가격",
  "S+": "S+ · 설문 + 월중 주간 가격",
  "N+": "N+ · 뉴스 + 월중 주간 가격",
  N_r2: "N · 설문 이전 기사만",
  "N+_r2": "N+ · 설문 이전 기사만",
  N_r3: "N · 가격 보도 제목 제외",
};

export const V2_SURVEY_LABELS: Record<StudyV2SurveyKey, string> = {
  buyer_superiority: "매수우위",
  price_outlook: "매매가격 전망",
  trade_activity: "매매거래활발",
};

/** One-line plain gloss of each comparison, keyed "B|A". */
export const V2_PAIR_NOTES: Record<string, string> = {
  "S|F": "설문 심리를 더하면",
  "N|F": "뉴스 방향을 더하면",
  "SN|S": "설문 위에 뉴스까지",
  "F+|F": "월중 주간 가격을 더하면",
  "S+|F+": "주간 가격을 안 뒤 설문",
  "N+|F+": "주간 가격을 안 뒤 뉴스",
  "N_r2|F": "설문 이전 기사만",
  "N+_r2|F+": "이전 기사 + 주간 가격",
  "N_r3|F": "가격 보도 제목 뺀 뉴스",
};
export const pairNote = (c: StudyV2Comparison) => V2_PAIR_NOTES[`${c.b}|${c.a}`];

/** True when the comparison passed its pre-declared correction (Holm for the primary pair, BH 10% otherwise). */
export const passes = (c: StudyV2Comparison) => c.reject_5pct_holm ?? !!c.significant_fdr_10pct;

/** Name of a comparison as read on the plot: "B − A". */
export const pairLabel = (c: StudyV2Comparison) => `${c.b} − ${c.a}`;

/** Relative MAE change of B against A (negative = B is better). */
export const relChange = (c: StudyV2Comparison) => c.diff_b_minus_a_pp / c.mae_a_pp;

export const ciBelow = (c: StudyV2Comparison) => !!c.ci_95 && c.ci_95[1] < 0;

export interface V2Verdict {
  /** 1 month: the survey/news gain is an information-timing effect */
  h1Timing: boolean;
  /** 3 months: survey and news gains survive every control (BH, exploratory) */
  h3Information: boolean;
  /** 6 months and beyond: nothing survives */
  h6None: boolean;
  /** 3 months: the survey gain passed the confirmatory test on the unseen 2016-2019 period */
  h3SurveyReplicated: boolean;
  /** 3 months: the news gain's interval touches 0 on the wide alpha grid */
  h3NewsWeak: boolean;
}

/** Seal lines and caption of the 3-month seal once the replication is known. */
const H3_REPLICATED = { seal: ["설문", "재현됨"], caption: "설문 심리 효과 재현됨 / 뉴스는 약함" };

/** One row of the strong AR(1) placebo table. */
export interface PlaceboRow {
  key: string;
  label: string;
  horizon: number;
  narrow?: StudyV2Run;
  wide: StudyV2Run;
}

export const PLACEBO_LABELS: Record<string, string> = {
  Q1: "Q1 설문 S − F",
  Q2: "Q2 뉴스 N − F",
  "R8_S+": "§8 설문 S+ − F+",
  "R8_N+": "§8 뉴스 N+ − F+",
};

export function replicationSummary(s: StudyV2) {
  const r = s.replication;
  if (!r) return null;
  const c2 = r.confirmatory.C2;
  const recomputes = r.recomputes.map((x) => ({ ...x, label: PLACEBO_LABELS[x.name] ?? x.label, horizon: x.wide_grid.horizon }));
  const upper = (name: string, grid: string, group: string) => r.alpha_choice.find((a) => a.comparison === name && a.grid === grid && a.group === group)?.share_at_upper_bound;
  const placeboRows: PlaceboRow[] = [
    ...recomputes.map((x) => ({ key: x.name, label: x.label, horizon: x.horizon, narrow: x.narrow_grid, wide: x.wide_grid })),
    { key: "C2", label: "C2 설문 S+ − F+ (2016–2019)", horizon: c2.horizon, wide: c2 },
  ];
  const draws = c2.strong_placebo?.draws ?? 0;
  const beating = placeboRows.flatMap((x) => [x.narrow, x.wide]).map((c) => c?.strong_placebo?.at_least_as_good ?? 0);
  const news3 = recomputes.find((x) => x.name === "R8_N+");
  const survey3 = recomputes.find((x) => x.name === "R8_S+");
  /** limitation lines about C2, the data vintage, the weakest year */
  const c2Limit = s.limitations.find((l) => l.startsWith("C2"));
  return {
    r,
    c2,
    c2Pass: !!c2.reject_5pct_holm && !!c2.ci_95 && c2.ci_95[1] < 0 && (c2.strong_placebo?.at_least_as_good ?? 1) === 0,
    c2Rel: relChange(c2),
    recomputes,
    placeboRows,
    draws,
    maxBeating: Math.max(0, ...beating),
    beatingAny: placeboRows.filter((x) => [x.narrow, x.wide].some((c) => (c?.strong_placebo?.at_least_as_good ?? 0) > 0)),
    upper,
    news3,
    survey3,
    news3Unstable: !!news3 && (!news3.wide_grid.ci_95 || news3.wide_grid.ci_95[1] >= 0),
    c2Limit,
  };
}
export type ReplicationSummary = NonNullable<ReturnType<typeof replicationSummary>>;

export function extensionSummary(s: StudyV2) {
  const e = s.extensions;
  if (!e) return null;
  const dl = e.classifier.dl.holdout;
  const tf = e.classifier.tfidf;
  const idx = e.q2.indexes;
  const find = (k: string, h: number, b: string, a: string) => idx[k]?.comparisons.find((c) => c.horizon === h && c.b === b && c.a === a);
  const pick = (k: string) => ({ nf1: find(k, 1, "N", "F"), np1: find(k, 1, "N+", "F+"), np3: find(k, 3, "N+", "F+") });
  const dlIdx = pick("dl");
  const tfIdx = pick("tfidf_v1");
  const sub = (c?: StudyV2Run) => c?.subperiods;
  const clean = (c?: StudyV2Run) => sub(c)?.clean_2020_2021;
  const late = (c?: StudyV2Run) => sub(c)?.exploratory_2022_on;
  const classifierLimit = s.limitations.find((l) => l.includes("학습 표본 안의 점수"));
  return {
    e,
    classifierLimit,
    dl,
    tf,
    model: e.classifier.dl.base_model.id,
    gain: { accuracy: dl.accuracy - tf.accuracy, macroF1: dl.macro_f1 - tf.macro_f1, kappa: dl.cohen_kappa - tf.cohen_kappa },
    dlIdx,
    tfIdx,
    /** N − F (h=1): the gain has the same sign in both periods */
    n1Even: (clean(dlIdx.nf1) ?? 0) < 0 && (late(dlIdx.nf1) ?? 0) < 0,
    /** N+ − F+ (h=1): interval touches 0 */
    np1Zero: !dlIdx.np1?.ci_95 || dlIdx.np1.ci_95[1] >= 0,
    /** N+ − F+ (h=3): the gain comes from 2022 onward */
    np3Late: (clean(dlIdx.np3) ?? 0) >= 0 && (late(dlIdx.np3) ?? 0) < 0,
  };
}
export type ExtensionSummary = NonNullable<ReturnType<typeof extensionSummary>>;

export const YT_INDEX_LABELS: Record<string, string> = { title: "제목", comment: "댓글", description: "설명란", title_expanded: "제목 (확대)", desc_expanded: "설명란 (확대)" };

export function youtubeSummary(s: StudyV2) {
  const y = s.youtube;
  if (!y) return null;
  const rows = y.comparisons;
  return {
    y,
    rows,
    m: y.measurement,
    sig: rows.filter((c) => c.significant_fdr_10pct).length,
    minQ: Math.min(...rows.map((c) => c.bh_q ?? 1)),
    minOneSided: Math.min(...rows.map((c) => c.dm_one_sided_p ?? 1)),
    minPlacebo: Math.min(...rows.map((c) => c.strong_placebo?.empirical_p ?? 1)),
  };
}
export type YoutubeSummary = NonNullable<ReturnType<typeof youtubeSummary>>;

/** §10.2 expanded-sample YouTube rerun: the verdict is derived from the bundle's flags, not hard-coded. */
export const YT_X_SECTION = "§10.2";

export function youtubeExpandedSummary(s: StudyV2) {
  const x = s.youtube_expanded;
  if (!x) return null;
  const rows = x.comparisons;
  const at = (h: number) => rows.filter((c) => c.horizon === h);
  const h1 = at(1);
  const h3 = at(3);
  const sig = rows.filter((c) => c.significant_fdr_10pct).length;
  /** no improvement: no BH-significant row and no interval wholly below 0 (B better than A) */
  const noGain = (cs: StudyV2Run[]) => cs.length > 0 && cs.every((c) => !c.significant_fdr_10pct && !ciBelow(c));
  /** worse: the interval of B − A lies wholly above 0 (larger error with the YouTube index) */
  const worse = (cs: StudyV2Run[]) => cs.length > 0 && cs.every((c) => !!c.ci_95 && c.ci_95[0] > 0);
  const noGain3 = noGain(h3);
  const worse1 = worse(h1);
  return {
    x,
    rows,
    m: x.measurement,
    sig,
    minQ: Math.min(...rows.map((c) => c.bh_q ?? 1)),
    noGain3,
    worse1,
    /** verdict changes from "cannot judge" to "no effect within this measurement and design" */
    noEffect: sig === 0 && noGain3 && worse1,
    prevMedian: s.youtube?.measurement.title_coverage_from_origins.per_month_median,
  };
}
export type YoutubeExpandedSummary = NonNullable<ReturnType<typeof youtubeExpandedSummary>>;

export function studyV2Summary(s: StudyV2 | undefined) {
  if (!s) return null;
  const rob = s.robustness.comparisons;
  const ridge = s.secondary.filter((c) => c.model === "ridge");
  const find = (list: StudyV2Comparison[], h: number, b: string, a: string) => list.find((c) => c.horizon === h && c.b === b && c.a === a);
  const q = { Q1: s.primary.Q1, Q2: s.primary.Q2 };

  /** All ridge comparisons shown for one horizon, primary first. */
  const horizonRows = (h: number): StudyV2Comparison[] => {
    const prim = h === 1 ? [q.Q1, q.Q2] : [];
    const sec = ridge.filter((c) => c.horizon === h && c.question !== "Q2b");
    const q2b = ridge.filter((c) => c.horizon === h && c.question === "Q2b");
    return [...prim, ...sec, ...q2b, ...rob.filter((c) => c.horizon === h)];
  };

  const fPlus1 = find(rob, 1, "F+", "F")!;
  const sPlus1 = find(rob, 1, "S+", "F+")!;
  const nPlus1 = find(rob, 1, "N+", "F+")!;
  const nR2h1 = find(rob, 1, "N_r2", "F")!;
  const nPlusR2h1 = find(rob, 1, "N+_r2", "F+")!;
  const nR3h1 = find(rob, 1, "N_r3", "F")!;
  const s3 = find(ridge, 3, "S", "F")!;
  const n3 = find(ridge, 3, "N", "F")!;
  const rob3 = rob.filter((c) => c.horizon === 3);
  const rob3Gains = rob3.filter((c) => c.b !== "F+");
  const ridge6 = ridge.filter((c) => c.horizon === 6);

  const verdict: V2Verdict = {
    h1Timing: !!q.Q1.reject_5pct_holm && !!q.Q2.reject_5pct_holm && !!fPlus1.significant_fdr_10pct && !sPlus1.significant_fdr_10pct && !nPlus1.significant_fdr_10pct && !nPlusR2h1.significant_fdr_10pct,
    h3Information: !!s3.significant_fdr_10pct && !!n3.significant_fdr_10pct && rob3.every((c) => c.significant_fdr_10pct),
    h6None: ridge6.every((c) => !c.significant_fdr_10pct),
    h3SurveyReplicated: false,
    h3NewsWeak: false,
  };
  const rep = replicationSummary(s);
  if (rep) {
    verdict.h3SurveyReplicated = rep.c2Pass;
    verdict.h3NewsWeak = rep.news3Unstable;
  }

  const q3 = (Object.keys(V2_SURVEY_LABELS) as StudyV2SurveyKey[]).map((k) => ({ key: k, label: V2_SURVEY_LABELS[k], ...s.q3[k] }));

  return {
    s,
    q,
    power: s.power,
    horizons: s.design.horizons,
    months: s.primary.Q1.months,
    horizonRows,
    fPlus1,
    sPlus1,
    nPlus1,
    nR2h1,
    nPlusR2h1,
    nR3h1,
    s3,
    n3,
    rob3,
    /** the survey and news gains over F+ (and the news variants) at 3 months */
    rob3Gains,
    ridge6,
    q2bMaxP: Math.max(...ridge.filter((c) => c.question === "Q2b").map((c) => c.dm_absolute.p_value ?? 0)),
    q2b: ridge.filter((c) => c.question === "Q2b").sort((a, b) => a.horizon - b.horizon),
    q3,
    price: q3.find((x) => x.key === "price_outlook")!,
    districts: s.districts,
    r1: s.robustness.r1_definition,
    keptShareR2: s.robustness.r2_kept_article_share,
    droppedShareR3: s.robustness.r3_dropped_article_share,
    levels: s.levels,
    verdict,
    rep,
    ext: extensionSummary(s),
    yt: youtubeSummary(s),
    ytx: youtubeExpandedSummary(s),
  };
}

export type V2Summary = NonNullable<ReturnType<typeof studyV2Summary>>;

/** Seal text for the three horizons, chosen from the derived verdict flags. */
export function horizonSeals(v: V2Verdict) {
  return [
    { horizon: "1개월", seal: v.h1Timing ? (["시점", "효과"] as string[]) : (["판정", "보류"] as string[]), caption: v.h1Timing ? "정보 시점 효과" : "판정 보류", tentative: false },
    v.h3SurveyReplicated
      ? { horizon: "3개월", seal: H3_REPLICATED.seal, caption: v.h3NewsWeak ? H3_REPLICATED.caption : "설문 심리 효과 재현됨", tentative: false }
      : { horizon: "3개월", seal: v.h3Information ? (["정보", "있음"] as string[]) : (["판정", "보류"] as string[]), caption: v.h3Information ? "심리 정보 효과 있음" : "판정 보류", tentative: v.h3Information },
    { horizon: "6개월 이상", seal: v.h6None ? (["없음"] as string[]) : (["판정", "보류"] as string[]), caption: v.h6None ? "없음" : "판정 보류", tentative: false },
  ];
}
