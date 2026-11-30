/** The presentation order. Each step is deep-linkable at #/step/N. */
export interface StepMeta {
  n: number;
  short: string;
  title: string;
  question: string;
  /** proposal section the step answers, shown under the title */
  ref?: string;
}

export const STEPS: StepMeta[] = [
  {
    n: 0,
    short: "표지·개요",
    title: "지금 살까, 전세로 2년 기다릴까",
    question: "누구의 어떤 결정을 돕기 위해, 무엇을 검증하려 했나?",
    ref: "기획안 §2.1–2.4",
  },
  {
    n: 1,
    short: "데이터 수집",
    title: "네 갈래 자료를 같은 구·월 축에 모으기",
    question: "어떤 자료를 어느 기간·조건으로 모았고, 수집은 완결됐나?",
    ref: "기획안 §3.1, §3.4",
  },
  {
    n: 2,
    short: "전처리·품질",
    title: "25개 구 × 154개월 패널 만들기",
    question: "무엇을 거르고, 무엇을 결측으로 남겼으며, 누수는 어떻게 막았나?",
    ref: "기획안 §3.3 · 분석 영역 1",
  },
  {
    n: 3,
    short: "탐색적 분석",
    title: "구별 가격·전세가율·거래의 지형",
    question: "구마다 가격과 전세가율은 어떻게 달랐고, 예측할 24개월 변동률은 어떻게 분포하나?",
    ref: "분석 영역 2",
  },
  {
    n: 4,
    short: "텍스트·여론 피처",
    title: "뉴스 제목과 댓글을 월별 지표로",
    question: "뉴스와 유튜브 댓글에서 어떤 월별 신호를 만들었고, 그 신호는 얼마나 믿을 만한가?",
    ref: "분석 영역 9",
  },
  {
    n: 5,
    short: "가설검정 (RQ1)",
    title: "가격 방향이 낙관적이던 달에 산 집은 달랐나",
    question: "뉴스 가격 방향이 양(+)이던 달과 음(−)이던 달, 이후 24개월 변동률이 달랐나?",
    ref: "RQ1 · 분석 영역 3·4",
  },
  {
    n: 6,
    short: "예측 모델·검증 (RQ2)",
    title: "뉴스·댓글 변수는 예측 오차를 줄였나",
    question: "가격·전세가율·금리 모델에 뉴스(그리고 댓글) 변수를 더하면 오차가 줄었나?",
    ref: "RQ2 · 분석 영역 5·7·8",
  },
  {
    n: 7,
    short: "구 유형·군집 (RQ3)",
    title: "서울 25개 구를 세 유형으로",
    question: "학습 기간 특성으로 구를 몇 가지 유형으로 묶을 수 있고, 유형별 예측 오차는 달랐나?",
    ref: "RQ3 · 분석 영역 6",
  },
  {
    n: 8,
    short: "의사결정 도구",
    title: "매수와 전세의 비용 차이 계산기",
    question: "같은 자기자본이라면 지금 매수가 전세보다 얼마나 더 들고, 가격이 얼마나 올라야 그 차이를 메우나?",
    ref: "기획안 §2.2 활용 장면",
  },
  {
    n: 9,
    short: "결론·한계",
    title: "확인한 것, 확인하지 못한 것",
    question: "세 연구 질문에 대해 무엇을 말할 수 있고, 무엇은 아직 말할 수 없나?",
    ref: "기획안 §2.4 성공 기준",
  },
  {
    n: 10,
    short: "연구 v2",
    title: "설계를 고쳐 다시 물었더니",
    question: "v1의 영(0) 결과 뒤에 설계의 약점을 고쳐 다시 시험하면, 심리와 뉴스 정보는 예측을 개선하나?",
    ref: "연구 v2 사전 등록 · §8 시점 점검",
  },
];

export const LAST_STEP = STEPS.length - 1;

export function clampStep(raw: string | undefined): number {
  const n = Number(raw);
  return Number.isInteger(n) && n >= 0 && n <= LAST_STEP ? n : 0;
}
