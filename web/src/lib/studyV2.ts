/**
 * Step 10 (연구 v2). Every figure on the step is read from bundle.study_v2 through this
 * module, including the news-classifier holdout figures (bundle.study_v2.classifier).
 */
import type { StudyV2, StudyV2Comparison, StudyV2SurveyKey } from "./data";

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
}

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
  };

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
  };
}

export type V2Summary = NonNullable<ReturnType<typeof studyV2Summary>>;

/** Seal text for the three horizons, chosen from the derived verdict flags. */
export function horizonSeals(v: V2Verdict) {
  return [
    { horizon: "1개월", seal: v.h1Timing ? (["시점", "효과"] as string[]) : (["판정", "보류"] as string[]), caption: v.h1Timing ? "정보 시점 효과" : "판정 보류", tentative: false },
    { horizon: "3개월", seal: v.h3Information ? (["정보", "있음"] as string[]) : (["판정", "보류"] as string[]), caption: v.h3Information ? "심리 정보 효과 있음" : "판정 보류", tentative: v.h3Information },
    { horizon: "6개월 이상", seal: v.h6None ? (["없음"] as string[]) : (["판정", "보류"] as string[]), caption: v.h6None ? "없음" : "판정 보류", tentative: false },
  ];
}
