/**
 * The verdict stamped on each step (인주 seal). Words only, no result numbers:
 * each seal restates the step's "알게 된 것" in lib/easy.ts (and the 판정 column of
 * step 9) in a few characters, so it can never disagree with the bundle.
 */
export interface StepVerdict {
  /** seal text, one or two short lines */
  seal: [string] | [string, string];
  /** one-line reason printed beside the seal, in ink */
  note: string;
}

export const STEP_VERDICTS: Record<number, StepVerdict> = {
  0: { seal: ["기준", "미달"], note: "결론 미리보기: 세 연구 질문 모두 사전에 정한 기준을 넘지 못했습니다(9단계)." },
  1: { seal: ["수집", "확인"], note: "실거래가와 뉴스는 빠짐없이 모였는지 파일 단위로 확인했습니다." },
  2: { seal: ["빈칸", "보존"], note: "매매 거래가 5건 미만인 달은 억지로 채우지 않고 빈칸으로 남겼습니다." },
  3: { seal: ["기간", "의존"], note: "2년 뒤 변동률은 예측을 시작한 해에 따라 크게 달랐습니다." },
  4: { seal: ["미검증"], note: "모든 뉴스 지수는 사람 정답과 비교하지 않은 대리 지표입니다." },
  5: { seal: ["근거", "없음"], note: "RQ1: 주 결과는 이웃한 달의 겹침을 반영한 신뢰구간이 0을 포함했습니다. 일부 분류 모델 지수의 역방향 신호는 재검증 전입니다." },
  6: { seal: ["이득", "미확인"], note: "RQ2: 뉴스를 더해 쓸 만한 예측 이득이 생겼다는 근거가 어느 설정에서도 없었습니다." },
  7: { seal: ["근거", "없음"], note: "RQ3: 주 분석에서 구 유형마다 다르다는 근거가 없었습니다." },
  8: { seal: ["미충족"], note: "KPI: 모델이 거의 항상 ‘매수’라고 답해 통념보다 낫다고 볼 수 없습니다." },
  9: { seal: ["기준", "미달"], note: "세 연구 질문, 성공 기준, KPI 모두 사전 기준을 넘지 못했습니다." },
  10: { seal: ["시점", "효과"], note: "1개월 이득은 정보 시점 때문이었고, 3개월 설문 이득은 새 기간에서 재현됐으며 뉴스는 약했습니다." },
};
