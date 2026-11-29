import type { SignalSearch, SignalSearchTest } from "./data";

/**
 * Verification caveats that are NOT in signal_search.json: the placebo (shuffled-news) check and the
 * historical-mean MAE come from docs/research-results.md, section "신호 탐색 (가설 발굴, 탐색적)".
 * signalSearch.test.ts pins every string below to that document. Everything else comes from the bundle.
 */
export const SIGNAL_CAVEATS = {
  /** 1-month MAE of the historical-mean baseline (doc: "과거 평균(MAE 7.68)") */
  meanMae1m: "7.68",
  /** only the linear + location 1-month signal passed the placebo check (doc: "−0.19%p") */
  placeboPassGain: "−0.19%p",
  treeVerdict: "가짜 변수(뉴스를 무작위로 섞은 것)로도 같은 크기로 재현되어 뉴스 정보가 아님",
  linearVerdict: "가짜 변수 검사는 통과했지만 LLM 측정에서만 나와 LLM 사후 지식 가능성이 남음",
  threeMonthVerdict: "1개월과 반대 방향(뉴스가 오히려 나쁨)",
  tradeVerdict: "서울 공통 논조가 이끄는 신호로 1개월 늦춰도 대부분 유지",
  trade6mNote: "다만 6개월은 뉴스를 넣어도 과거 평균보다 나쁨",
  topicVerdict: "1개 검정",
  conclusion: "장기(6~24개월) 가격 예측에는 뉴스 신호가 없고, 단기(1개월)와 거래량에는 약한 신호의 흔적이 있습니다",
  hypothesisOnly: "탐색적 가설이며 새 자료로 확인해야 합니다",
} as const;

export const SS_MEASURES: Record<string, string> = { location: "위치 지수(LLM)", lexicon: "사전 지수", llm_topic_tone: "주제별 LLM 논조" };
export const SS_TARGETS: Record<string, string> = { price: "집값", trade: "거래량", jeonse: "전세가" };
export const SS_SUBGROUPS: Record<string, string> = {
  all: "전체",
  gangnam3: "강남 3구",
  mapo_yongsan_seongdong: "마·용·성",
  nowon_dobong_gangbuk: "노·도·강",
  other: "그 외 구",
  regime_positive: "상승기",
  regime_negative: "하락기",
};
export const SS_FAVORS: Record<string, string> = { B1: "뉴스(B1)", B0: "B0", B0topic: "주제 논조" };

export const isTree = (model: string) => model === "랜덤포레스트" || model === "XGBoost";

/** "검증 뒤 판단" for one FDR survivor. */
export function survivorVerdict(t: Pick<SignalSearchTest, "item" | "measure" | "model" | "horizon_months" | "target">): { text: string; tone: "worse" | "muted" | "caution" } {
  const c = SIGNAL_CAVEATS;
  if (t.item === 4) return { text: c.topicVerdict, tone: "muted" };
  if (t.target === "price" && t.horizon_months === 1) {
    return isTree(t.model) ? { text: c.treeVerdict, tone: "worse" } : { text: c.linearVerdict, tone: "caution" };
  }
  if (t.target === "price") return { text: c.threeMonthVerdict, tone: "worse" };
  if (t.target === "trade") return { text: c.tradeVerdict + (t.horizon_months === 6 ? `. ${c.trade6mNote}` : ""), tone: "caution" };
  return { text: "—", tone: "muted" };
}

const range = (xs: number[]): [number, number] => [Math.min(...xs), Math.max(...xs)];

export function signalSearchSummary(ss: SignalSearch | undefined) {
  if (!ss) return null;
  const survivors = ss.tests.filter((t) => t.survives_fdr_10pct).sort((a, b) => a.item - b.item || a.horizon_months - b.horizon_months || (a.dm_p ?? 1) - (b.dm_p ?? 1));
  const m1 = ss.tests.filter((t) => t.target === "price" && t.horizon_months === 1 && t.subgroup === "all");
  const treeSurv = survivors.filter((t) => t.target === "price" && t.horizon_months === 1 && isTree(t.model));
  const linearPass = survivors.find((t) => t.target === "price" && t.horizon_months === 1 && t.model === "선형회귀");
  const worse3 = survivors.filter((t) => t.target === "price" && t.horizon_months === 3 && t.diff > 0);
  const trade = survivors.filter((t) => t.target === "trade");
  return {
    family: ss.family_size,
    rawP: ss.raw_p_below_0_05.count,
    survive: ss.surviving_fdr_10pct,
    survivors,
    fdrPct: Math.round(ss.fdr_level * 100),
    m1B0Mae: range(m1.map((t) => t.mae_reference)),
    m1B1Mae: range(m1.map((t) => t.mae_model)),
    treeSurv,
    linearPass,
    worse3,
    trade,
    treeGainRange: treeSurv.length ? range(treeSurv.map((t) => t.diff)) : null,
    survivorsOnNews: survivors.filter((t) => t.favors !== "B0").length,
    survivorsOnB0: survivors.filter((t) => t.favors === "B0").length,
    notice: ss.notice,
  };
}
