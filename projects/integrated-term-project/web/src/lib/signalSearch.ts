import type { SignalSearch, SignalSearchTest } from "./data";

/**
 * Wording that is not a number. Every figure on the signal-search panel (family size, survivors, MAE ranges,
 * placebo pass/fail, shuffled ranges) is computed from signal_search.json; nothing numeric is hardcoded here.
 */
export const SIGNAL_CAVEATS = {
  placeboFailVerdict: "뉴스를 무작위로 섞은 가짜 변수로도 같은 크기 이상 재현되어 뉴스 정보로 볼 수 없음",
  placeboPassVerdict: "가짜 변수 검사는 통과했지만 한 개 항목이며, 새 자료로 확인하기 전에는 가설",
  worseVerdict: "뉴스를 넣으면 오히려 나빠지는 방향이라 뉴스 신호가 아님",
  topicVerdict: "1개 검정",
  hypothesisOnly: "탐색적 가설이며 새 자료로 확인해야 합니다",
} as const;

export const SS_MEASURES: Record<string, string> = { location: "분류 모델 위치 지수", lexicon: "사전 지수", classifier_topic_tone: "주제별 분류 모델 논조" };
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

type VerdictKey = Pick<SignalSearchTest, "item" | "diff"> & { placebo_pass?: boolean };

/** "검증 뒤 판단" for one FDR survivor, from its own diff sign and the shuffled-news placebo flag in the bundle. */
export function survivorVerdict(t: VerdictKey): { text: string; tone: "worse" | "muted" | "caution" } {
  const c = SIGNAL_CAVEATS;
  if (t.item === 4) return { text: c.topicVerdict, tone: "muted" };
  if (t.diff > 0) return { text: c.worseVerdict, tone: "worse" };
  if (t.placebo_pass === false) return { text: c.placeboFailVerdict, tone: "worse" };
  if (t.placebo_pass === true) return { text: c.placeboPassVerdict, tone: "caution" };
  return { text: "—", tone: "muted" };
}

const range = (xs: number[]): [number, number] | null => (xs.length ? [Math.min(...xs), Math.max(...xs)] : null);

export function signalSearchSummary(ss: SignalSearch | undefined) {
  if (!ss) return null;
  const same = (a: SignalSearchTest, b: SignalSearchTest) =>
    a.item === b.item && a.measure === b.measure && a.model === b.model && a.horizon_months === b.horizon_months && a.target === b.target && a.subgroup === b.subgroup && a.group === b.group;
  const survivors = ss.tests
    .filter((t) => t.survives_fdr_10pct)
    .sort((a, b) => a.item - b.item || a.horizon_months - b.horizon_months || (a.dm_p ?? 1) - (b.dm_p ?? 1))
    .map((t) => ({ ...t, placebo_pass: ss.survivors.find((x) => same(x, t))?.placebo_pass }));
  const m1 = ss.tests.filter((t) => t.target === "price" && t.horizon_months === 1 && t.subgroup === "all");
  const placeboChecked = survivors.filter((t) => t.placebo_pass !== undefined && t.diff < 0);
  const placeboPassed = placeboChecked.filter((t) => t.placebo_pass);
  const shuffleRanges = ss.placebo.runs.flatMap((r) => r.models.map((m) => ({ run: r.run_id, model: m.model, original: m.original_diff, shuffled: range(m.shuffled_diffs), pass: m.placebo_pass })));
  return {
    family: ss.family_size,
    rawP: ss.raw_p_below_0_05.count,
    survive: ss.surviving_fdr_10pct,
    survivors,
    fdrPct: Math.round(ss.fdr_level * 100),
    m1B0Mae: range(m1.map((t) => t.mae_reference)),
    m1B1Mae: range(m1.map((t) => t.mae_model)),
    placeboChecked,
    placeboPassed,
    seeds: ss.placebo.runs[0]?.seeds.length ?? 0,
    shuffleRanges,
    survivorsOnNews: survivors.filter((t) => t.favors !== "B0").length,
    survivorsOnB0: survivors.filter((t) => t.favors === "B0").length,
    notice: ss.notice,
  };
}
