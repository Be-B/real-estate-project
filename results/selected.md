# 질문별 선정 결과

`python analysis/build_results.py`가 만든 표입니다. 숫자는 모두 저장소 안 결과 파일에서 그대로 읽었고, 마지막 열이 그 파일입니다. 열의 뜻과 행을 만드는 규칙은 `results/README.md`에 있습니다.

- 성격: 사후·탐색적 정리입니다. 질문별 선정(보충 9)과 최종 배치(2026-12-13), 고친 계산, 질문 밖 시도를 한 표에 모았습니다.
- RQ1: 방향·사건연구 분석의 2020년 이후 4개월 결과는 지수와 시차를 결과를 본 뒤 골랐고, 기준월을 2007년으로 넓히면 사라지므로 주·둘째 결과에서 뺐습니다(역할 '빼낸 결과').
- RQ1: 같은 단지·면적 짝 가격에 따른 민감도는 RQ1의 보완(가격 측정)으로 둡니다.
- RQ2 기획안 원안(24개월)은 겹치지 않는 블록이 1개라 판정 기준을 계산할 수 없다는 사실로만 씁니다.
- RQ3 강건성: 11단계 출력의 '유형이 달라진 구 16개'는 번호를 그대로 비교한 값이라 쓰지 않고(역할 '폐기한 값'), 번호를 맞춘 값(7개, ARI 0.374)을 씁니다.
- KPI: 12c L=1(신호를 한 달 전 값으로) 값이 인용하는 값이고, 12b 값은 '신호를 같은 달 가격으로 만든 원 계산'입니다. 매수 손해 패턴 분석의 2011~2024년 표와 학습 기간 밖 검증이 공동 대표입니다.
- '고친 계산' 행: H1·H2·H3은 월 단위 값이 기준이고 행 단위 값은 README와 맞는지 확인용입니다. 14_gu24 행은 방향·사건연구 분석의 코드를 입력 일부를 바꿔 그대로 돌린 것입니다.
- 유튜브+뉴스 앙상블의 유튜브 점수는 영상 자막을 포함해 AI가 매긴 점수이고, NSI와 ax 분류기의 기사 라벨도 AI 라벨입니다.
- 방향·사건연구 분석의 결과 폴더 중 poc/out/gu24, poc/out/direction, poc/out/horizons, poc/results.txt은 입력 자료가 없어 만들 수 없으므로 실행하지 않았습니다.

## 자료

| 역할 | 분석 | 값 | 추정 [구간] | n | 판정·상태 | 출처 |
|---|---|---|---|---|---|---|
| 자료 | 기획안 재현 분석 | 구 × 월 패널 행 수(2014-01~2026-10) | 3,850 | — |  | `results/source/integrated-term-project/proposal-run-v1/01_data/result.json` |
| 자료 | 기획안 재현 분석 | 매매 거래 중 분석에 쓴 건수(60~85㎡, 해제·직거래 제외) | 3.958e+05 | — |  | `results/source/integrated-term-project/proposal-run-v1/01_data/result.json` |
| 자료 | 기획안 재현 분석 | 면적 조건(60~85㎡) 밖이라 뺀 매매 건수 | 5.263e+05 | — |  | `results/source/integrated-term-project/proposal-run-v1/01_data/result.json` |
| 자료 | 기획안 재현 분석 | 분석에 쓴 전세 거래 건수(60~85㎡) | 7.003e+05 | — |  | `results/source/integrated-term-project/proposal-run-v1/01_data/result.json` |
| 자료 | 기획안 재현 분석 | 뉴스 기사 수(빅카인즈, 중복 제거 뒤) | 4.157e+05 | — |  | `results/source/integrated-term-project/proposal-run-v1/01_data/result.json` |
| 자료 | 기획안 재현 분석 | 방향 사전으로 점수가 매겨진 제목 비율 | 0.06425 | — |  | `results/source/integrated-term-project/proposal-run-v1/01_data/result.json` |
| 자료 | 기획안 재현 분석 | 서울 전체 논조로 대체한 구·월 비율(전체 패널) | 0.9636 | — |  | `results/source/integrated-term-project/proposal-run-v1/01_data/result.json` |
| 자료 | 기획안 재현 분석 | 정책 발표 목록 건수 | 52 | — |  | `results/source/integrated-term-project/proposal-run-v1/01_data/result.json` |
| 자료 | 기획안 재현 분석 | 패널에서 서울 전체 논조를 쓴 구·월 수 / 전체 구·월 수 | 3,710 | 3,850 |  | `results/data/panel_gu_month.csv` |
| 자료 | 기획안 재현 분석 | 가격 결측률, 금리 인상기 | 0.06872 | 975 |  | `results/source/integrated-term-project/proposal-run-v1/02_quality/result.json` |
| 자료 | 기획안 재현 분석 | 가격 결측률, 금리 동결기 | 0.0006897 | 1,450 |  | `results/source/integrated-term-project/proposal-run-v1/02_quality/result.json` |
| 자료 | 기획안 재현 분석 | 가격 결측률, 금리 인하기 | 0 | 1,275 |  | `results/source/integrated-term-project/proposal-run-v1/02_quality/result.json` |
| 자료 | 기획안 재현 분석 | 가격 결측 로지스틱: 금리 인상기 오즈비 | 186.5 | — | rr_hike | `results/source/integrated-term-project/proposal-run-v1/02_quality/result.json` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 25개 구 × 2014-01~2024-10 구·월 | 3,250 | — |  | `results/source/integrated-term-project/select-v2/02b_dropped_rows/result.json` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 24개월 목표가 없는 구·월 | 135 | — |  | `results/source/integrated-term-project/select-v2/02b_dropped_rows/result.json` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 그중 기준월 가격 없음 | 68 | — |  | `results/source/integrated-term-project/select-v2/02b_dropped_rows/result.json` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 그중 24개월 뒤 가격 없음 | 68 | — |  | `results/source/integrated-term-project/select-v2/02b_dropped_rows/result.json` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 규칙 비교(12b) 표본 | 3,115 | — |  | `results/source/integrated-term-project/select-v2/02b_dropped_rows/result.json` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 신호를 한 달 앞당긴 규칙 비교(12c L=1) 표본 | 3,055 | — |  | `results/source/integrated-term-project/select-v2/02b_dropped_rows/result.json` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 목표가 없는 구·월, 금리 동결기 | 22 | 1,400 |  | `results/source/integrated-term-project/select-v2/02b_dropped_rows/dropped_by_rate_regime.csv` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 목표가 없는 구·월, 금리 인상기 | 67 | 875 |  | `results/source/integrated-term-project/select-v2/02b_dropped_rows/dropped_by_rate_regime.csv` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 목표가 없는 구·월, 금리 인하기 | 46 | 975 |  | `results/source/integrated-term-project/select-v2/02b_dropped_rows/dropped_by_rate_regime.csv` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 목표가 없는 구·월, 2020년 기준월 | 54 | 300 | 0 | `results/source/integrated-term-project/select-v2/02b_dropped_rows/dropped_by_year.csv` |
| 자료(보충 10 02b) | 기획안 재현 분석 | 목표가 없는 구·월, 2022년 기준월 | 54 | 300 | 54 | `results/source/integrated-term-project/select-v2/02b_dropped_rows/dropped_by_year.csv` |

## 측정 검증

| 역할 | 분석 | 값 | 추정 [구간] | n | 판정·상태 | 출처 |
|---|---|---|---|---|---|---|
| 사람 기준 | 기획안 재현 분석 | 사람 간 Cohen κ | 0.7203 | 200 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 사람 간 일치율 | 0.84 | 200 | 32 | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 1번 라벨러 라벨 분포: 중립 | 113 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 1번 라벨러 라벨 분포: 상승 | 46 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 1번 라벨러 라벨 분포: 하락 | 41 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 2번 라벨러 라벨 분포: 중립 | 121 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 2번 라벨러 라벨 분포: 상승 | 42 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 2번 라벨러 라벨 분포: 하락 | 37 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 1번 라벨러 기준: 정확도 | 0.605 | 200 | 0.7242 | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 1번 라벨러 기준: macro-F1 | 0.5946 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 1번 라벨러 기준: Cohen κ(기획안 기준 0.6) | 0.4069 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 1번 라벨러 기준: '낙관'라고 예측한 것의 정확도 | 0.4627 | 67 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 1번 라벨러 기준: '중립'라고 예측한 것의 정확도 | 0.8806 | 67 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 1번 라벨러 기준: '비관'라고 예측한 것의 정확도 | 0.4697 | 66 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 2번 라벨러 기준: 정확도 | 0.64 | 200 | 0.7796 | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 2번 라벨러 기준: macro-F1 | 0.6291 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 2번 라벨러 기준: Cohen κ(기획안 기준 0.6) | 0.4594 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 2번 라벨러 기준: '낙관'라고 예측한 것의 정확도 | 0.5075 | 67 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 2번 라벨러 기준: '중립'라고 예측한 것의 정확도 | 0.9552 | 67 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 2번 라벨러 기준: '비관'라고 예측한 것의 정확도 | 0.4545 | 66 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 두 사람이 일치한 항목 기준: 정확도 | 0.6667 | 168 | 0.7921 | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 두 사람이 일치한 항목 기준: macro-F1 | 0.6516 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 두 사람이 일치한 항목 기준: Cohen κ(기획안 기준 0.6) | 0.4927 | — |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 두 사람이 일치한 항목 기준: '낙관'라고 예측한 것의 정확도 | 0.5094 | 53 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 두 사람이 일치한 항목 기준: '중립'라고 예측한 것의 정확도 | 0.9667 | 60 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 분류기, 두 사람이 일치한 항목 기준: '비관'라고 예측한 것의 정확도 | 0.4909 | 55 |  | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 조정 라벨이 있는가(불일치 항목) | — | 168 | False | `results/source/integrated-term-project/human-labels/more_label_scores.json` |
| 사람 기준 | 기획안 재현 분석 | 1번 라벨러만으로 낸 2026-12-03 채점: 분류기 정확도(보존본) | 0.605 | 200 | 라벨_2 없음: 사람 간 κ를 계산할 수 없음 | `results/source/integrated-term-project/human-labels/more_label_scores_labeller1_only_20261203.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13x 기획안 재현 분석의 16단어 방향 사전: 점수가 매겨진 제목 비율(사람 라벨 200건 중) | 0.04 | 8 | 200 | `results/source/integrated-term-project/select-v4/13x_measures_vs_humans/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13x 16단어 사전 대 1번 라벨러: 정확도(점수가 매겨진 제목) | 0.25 | 8 | 0 | `results/source/integrated-term-project/select-v4/13x_measures_vs_humans/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13x 16단어 사전 대 2번 라벨러: 정확도(점수가 매겨진 제목) | 0.5 | 8 | 0.2727 | `results/source/integrated-term-project/select-v4/13x_measures_vs_humans/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13x 16단어 사전 대 두 사람이 일치한 항목: 정확도(점수가 매겨진 제목) | 0.3333 | 3 | 0 | `results/source/integrated-term-project/select-v4/13x_measures_vs_humans/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13x 월 지수 신뢰도 모의실험(일치 항목 기준): 참 지수와 측정 지수의 상관(중앙값) | 0.982 [0.9533, 0.9923] | 82 |  | `results/source/integrated-term-project/select-v4/13x_measures_vs_humans/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13x 월 지수 신뢰도 모의실험(일치 항목 기준): 측정 지수의 감쇠 기울기(중앙값) | 0.569 [0.3738, 0.7315] | 82 |  | `results/source/integrated-term-project/select-v4/13x_measures_vs_humans/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13x 월 지수 신뢰도 모의실험(1번 라벨러 기준): 참 지수와 측정 지수의 상관(중앙값) | 0.9728 [0.9244, 0.9872] | 82 |  | `results/source/integrated-term-project/select-v4/13x_measures_vs_humans/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13x 월 지수 신뢰도 모의실험(1번 라벨러 기준): 측정 지수의 감쇠 기울기(중앙값) | 0.4089 [0.251, 0.5578] | 82 |  | `results/source/integrated-term-project/select-v4/13x_measures_vs_humans/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13y 분류기 대 1번 라벨러: 모집단 가중 κ | 0.4502 [0.337, 0.5571] | 200 | 0.4069 | `results/source/integrated-term-project/select-v4/13y_weighted_kappa/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13y 분류기 대 2번 라벨러: 모집단 가중 κ | 0.5408 [0.4403, 0.6326] | 200 | 0.4594 | `results/source/integrated-term-project/select-v4/13y_weighted_kappa/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13y 분류기 대 두 사람 일치 항목: 모집단 가중 κ | 0.5682 [0.4682, 0.6684] | 168 | 0.4927 | `results/source/integrated-term-project/select-v4/13y_weighted_kappa/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13y 1번 대 2번 라벨러(사람 간): 모집단 가중 κ | 0.679 [0.5647, 0.7876] | 200 | 0.7203 | `results/source/integrated-term-project/select-v4/13y_weighted_kappa/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 13y 사람 대 AI 라벨 κ: 계산하지 못함(이유) | — | — | 사용하지 않음: v2 키트 200건에는 AI 라벨이 없고, AI 라벨이 있는 v3 키트는 다른 제목이라(일치 0건) 사람 대 AI κ를 낼 수 없습니다. | `results/source/integrated-term-project/select-v4/13y_weighted_kappa/result.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 추가 100건: 사람 간 Cohen κ | 0.9312 | 100 |  | `results/source/integrated-term-project/human-labels/more_label_scores_ext100.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 추가 100건: 사람 간 일치율 | 0.96 | 100 | 4 | `results/source/integrated-term-project/human-labels/more_label_scores_ext100.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 추가 100건, 분류기, 1번 라벨러 기준: 정확도 | 0.69 | 100 | 0.8163 | `results/source/integrated-term-project/human-labels/more_label_scores_ext100.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 추가 100건, 분류기, 1번 라벨러 기준: Cohen κ(가중 안 함) | 0.5356 | 100 |  | `results/source/integrated-term-project/human-labels/more_label_scores_ext100.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 추가 100건, 분류기, 2번 라벨러 기준: 정확도 | 0.67 | 100 | 0.8051 | `results/source/integrated-term-project/human-labels/more_label_scores_ext100.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 추가 100건, 분류기, 2번 라벨러 기준: Cohen κ(가중 안 함) | 0.5057 | 100 |  | `results/source/integrated-term-project/human-labels/more_label_scores_ext100.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 추가 100건, 분류기, 두 사람이 일치한 항목 기준: 정확도 | 0.6875 | 96 | 0.8112 | `results/source/integrated-term-project/human-labels/more_label_scores_ext100.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 추가 100건, 분류기, 두 사람이 일치한 항목 기준: Cohen κ(가중 안 함) | 0.5278 | 96 |  | `results/source/integrated-term-project/human-labels/more_label_scores_ext100.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 합친 300건: 사람 간 Cohen κ | 0.7914 | 300 |  | `results/source/integrated-term-project/human-labels/more_label_scores_300.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 합친 300건: 사람 간 일치율 | 0.88 | 300 | 36 | `results/source/integrated-term-project/human-labels/more_label_scores_300.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 합친 300건, 분류기, 1번 라벨러 기준: 정확도 | 0.6333 | 300 | 0.7548 | `results/source/integrated-term-project/human-labels/more_label_scores_300.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 합친 300건, 분류기, 1번 라벨러 기준: Cohen κ(가중 안 함) | 0.4499 | 300 |  | `results/source/integrated-term-project/human-labels/more_label_scores_300.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 합친 300건, 분류기, 2번 라벨러 기준: 정확도 | 0.65 | 300 | 0.7881 | `results/source/integrated-term-project/human-labels/more_label_scores_300.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 합친 300건, 분류기, 2번 라벨러 기준: Cohen κ(가중 안 함) | 0.4749 | 300 |  | `results/source/integrated-term-project/human-labels/more_label_scores_300.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 합친 300건, 분류기, 두 사람이 일치한 항목 기준: 정확도 | 0.6742 | 264 | 0.7993 | `results/source/integrated-term-project/human-labels/more_label_scores_300.json` |
| 사람 기준(300건) | 기획안 재현 분석 | 합친 300건, 분류기, 두 사람이 일치한 항목 기준: Cohen κ(가중 안 함) | 0.5059 | 264 |  | `results/source/integrated-term-project/human-labels/more_label_scores_300.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 300건, LLM 라벨 대 1번 라벨러: 층 가중 κ | 0.5009 [0.4132, 0.5969] | 300 | 0.5377 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 300건, LLM 라벨 대 2번 라벨러: 층 가중 κ | 0.4967 [0.4131, 0.5882] | 300 | 0.5317 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 300건, LLM 라벨 대 두 사람 일치 항목: 층 가중 κ | 0.5324 [0.4421, 0.6235] | 264 | 0.5756 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 300건, 분류기 대 1번 라벨러: 층 가중 κ | 0.5059 [0.4179, 0.5896] | 300 | 0.4499 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 300건, 분류기 대 2번 라벨러: 층 가중 κ | 0.5587 [0.4776, 0.634] | 300 | 0.4749 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 300건, 분류기 대 두 사람 일치 항목: 층 가중 κ | 0.584 [0.5032, 0.659] | 264 | 0.5059 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 300건, 1번 대 2번 라벨러(사람 간): 층 가중 κ | 0.7671 [0.6857, 0.8485] | 300 | 0.7914 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 층화 300건(보조): 기획안 규칙 판정(세 비교 모두 같을 때) | — | 300 | 불허(< 0.6) | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 처음 200건, LLM 라벨 대 1번 라벨러: 층 가중 κ | 0.4865 [0.3788, 0.5962] | 200 | 0.5278 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 처음 200건, LLM 라벨 대 2번 라벨러: 층 가중 κ | 0.4956 [0.3891, 0.6041] | 200 | 0.5419 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 처음 200건, LLM 라벨 대 두 사람 일치 항목: 층 가중 κ | 0.5359 [0.4226, 0.6556] | 168 | 0.5894 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 처음 200건, 분류기 대 1번 라벨러: 층 가중 κ | 0.4502 [0.337, 0.5571] | 200 | 0.4069 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 처음 200건, 분류기 대 2번 라벨러: 층 가중 κ | 0.5408 [0.4403, 0.6326] | 200 | 0.4594 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 처음 200건, 분류기 대 두 사람 일치 항목: 층 가중 κ | 0.5682 [0.4682, 0.6684] | 168 | 0.4927 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 처음 200건, 1번 대 2번 라벨러(사람 간): 층 가중 κ | 0.679 [0.5647, 0.7876] | 200 | 0.7203 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 층화 처음 200건(보조): 기획안 규칙 판정(세 비교 모두 같을 때) | — | 200 | 불허(< 0.6) | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | LLM 배치: 보낸 제목 수 / 추정 비용(USD) | 300 | — | 0.0218 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 재현성: 원래 학습 라벨과 새 LLM 라벨의 일치율 | 0.8486 | 185 | 0.7695 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 단순 무작위 300건(주), 1번 대 2번 라벨러(사람 간): Cohen κ | 0.6863 [0.6007, 0.7753] | 300 | 0.87 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 단순 무작위 300건(주), 분류기 대 1번 라벨러: Cohen κ | 0.4475 [0.3628, 0.5368] | 300 | 0.71 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 단순 무작위 300건(주), 분류기 대 2번 라벨러: Cohen κ | 0.3962 [0.3089, 0.4909] | 300 | 0.7067 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 단순 무작위 300건(주), 분류기 대 두 사람 일치 항목: Cohen κ | 0.4773 [0.3826, 0.579] | 261 | 0.751 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 단순 무작위 300건(주), LLM 라벨 대 1번 라벨러: Cohen κ | 0.514 [0.4227, 0.5942] | 300 | 0.7367 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 단순 무작위 300건(주), LLM 라벨 대 2번 라벨러: Cohen κ | 0.3926 [0.3088, 0.4811] | 300 | 0.69 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 단순 무작위 300건(주), LLM 라벨 대 두 사람 일치 항목: Cohen κ | 0.4932 [0.3931, 0.5937] | 261 | 0.751 | `results/source/integrated-term-project/llm-kappa/result.json` |
| 사람 대 LLM 라벨(기획안 규칙) | 기획안 재현 분석 | 단순 무작위 300건(주): 기획안 규칙 판정(확정) | — | 300 | 불허(< 0.6) | `results/source/integrated-term-project/llm-kappa/result.json` |
| 보충 15(LLM 지시문 재검정) | 기획안 재현 분석 | 사람 안내문 지시문 LLM 라벨(claude-sonnet-5-5) 대 1번 라벨러: Cohen κ(무작위 300건) | 0.5829 [0.4941, 0.6675] | 300 | 0.8033 | `results/source/integrated-term-project/llm-kappa/codebook_random300.json` |
| 보충 15(LLM 지시문 재검정) | 기획안 재현 분석 | 사람 안내문 지시문 LLM 라벨(claude-sonnet-5-5) 대 2번 라벨러: Cohen κ(무작위 300건) | 0.5102 [0.406, 0.6095] | 300 | 0.7967 | `results/source/integrated-term-project/llm-kappa/codebook_random300.json` |
| 보충 15(LLM 지시문 재검정) | 기획안 재현 분석 | 사람 안내문 지시문 LLM 라벨(claude-sonnet-5-5) 대 두 사람 일치 항목: Cohen κ(무작위 300건) | 0.6214 [0.5084, 0.7258] | 261 | 0.8467 | `results/source/integrated-term-project/llm-kappa/codebook_random300.json` |
| 보충 15(LLM 지시문 재검정) | 기획안 재현 분석 | 사람 안내문 지시문 LLM 라벨(claude-opus-5-5) 대 1번 라벨러: Cohen κ(무작위 300건) | 0.6174 [0.5242, 0.7077] | 300 | 0.83 | `results/source/integrated-term-project/llm-kappa/codebook_random300.json` |
| 보충 15(LLM 지시문 재검정) | 기획안 재현 분석 | 사람 안내문 지시문 LLM 라벨(claude-opus-5-5) 대 2번 라벨러: Cohen κ(무작위 300건) | 0.5574 [0.4458, 0.6585] | 300 | 0.8333 | `results/source/integrated-term-project/llm-kappa/codebook_random300.json` |
| 보충 15(LLM 지시문 재검정) | 기획안 재현 분석 | 사람 안내문 지시문 LLM 라벨(claude-opus-5-5) 대 두 사람 일치 항목: Cohen κ(무작위 300건) | 0.6773 [0.5631, 0.7765] | 261 | 0.8812 | `results/source/integrated-term-project/llm-kappa/codebook_random300.json` |

## RQ1

| 역할 | 분석 | 값 | 추정 [구간] | n | 판정·상태 | 출처 |
|---|---|---|---|---|---|---|
| 대표 | 기획안 재현 분석 | 낙관 달의 24개월 뒤 변동률 평균(%) | 20.45 | 102 |  | `results/source/integrated-term-project/proposal-run-v1/06_rq1/result.json` |
| 대표 | 기획안 재현 분석 | 비관 달의 24개월 뒤 변동률 평균(%) | 26.53 | 28 |  | `results/source/integrated-term-project/proposal-run-v1/06_rq1/result.json` |
| 대표 | 기획안 재현 분석 | 낙관 − 비관(%p), 24개월 블록 구간 | -6.074 [-20.96, 4.95] | 130 |  | `results/source/integrated-term-project/proposal-run-v1/06_rq1/result.json` |
| 대표 | 기획안 재현 분석 | Welch t 검정 p(독립 가정) | 0.1866 | — |  | `results/source/integrated-term-project/proposal-run-v1/06_rq1/result.json` |
| 대표 | 기획안 재현 분석 | Cohen's d | -0.3468 | — |  | `results/source/integrated-term-project/proposal-run-v1/06_rq1/result.json` |
| 대표 | 기획안 재현 분석 | 겹치지 않는 24개월 블록 수 | 5 | — |  | `results/source/integrated-term-project/proposal-run-v1/06_rq1/result.json` |
| 보완 | 방향·사건연구 분석 | 뉴스 rule 지수, 상승 − 하락 우세 달 뒤 12개월 변동률 차이(%p), 2007-01~2025-09 기준월 | 0.7693 [-4.264, 5.325] | — |  | `projects/mskim-ongoing/poc/out/lag2007/event_study_intervals.csv` |
| 보완 | 방향·사건연구 분석 | 뉴스 rule 지수, 상승 우세 달 수 | 124 | — |  | `projects/mskim-ongoing/poc/out/lag2007/event_study.csv` |
| 보완 | 방향·사건연구 분석 | 뉴스 rule 지수, 하락 우세 달 수 | 73 | — |  | `projects/mskim-ongoing/poc/out/lag2007/event_study.csv` |
| 보완 | 방향·사건연구 분석 | 뉴스 rule 지수, 균형 일치율과 판정(k = 12) | 0.5197 [0.4206, 0.6173] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | 뉴스 rule 지수, Bonferroni(36개) 판정(k = 12) | — | — | 구분 불가 | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | 같은 단지·면적 짝 가격, 뉴스 rule 지수, 12개월 변동률 차이(%p) | 4.941 [0.4634, 8.834] | — |  | `projects/mskim-ongoing/poc/out/matched2007/intervals_by_price.csv` |
| 보완 | 방향·사건연구 분석 | 같은 단지·면적 짝 가격, 뉴스 rule 지수, 달별 최소 구 수와 판정 | 6 | — | 추종 | `projects/mskim-ongoing/poc/out/matched2007/event_study_by_price.csv` |
| 보완 | 방향·사건연구 분석 | 뉴스 ax 지수, 상승 − 하락 우세 달 뒤 12개월 변동률 차이(%p), 2007-01~2025-09 기준월 | 2.574 [-0.7873, 5.58] | — |  | `projects/mskim-ongoing/poc/out/lag2007/event_study_intervals.csv` |
| 보완 | 방향·사건연구 분석 | 뉴스 ax 지수, 상승 우세 달 수 | 172 | — |  | `projects/mskim-ongoing/poc/out/lag2007/event_study.csv` |
| 보완 | 방향·사건연구 분석 | 뉴스 ax 지수, 하락 우세 달 수 | 48 | — |  | `projects/mskim-ongoing/poc/out/lag2007/event_study.csv` |
| 보완 | 방향·사건연구 분석 | 뉴스 ax 지수, 균형 일치율과 판정(k = 12) | 0.5528 [0.4743, 0.6413] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | 뉴스 ax 지수, Bonferroni(36개) 판정(k = 12) | — | — | 구분 불가 | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | 같은 단지·면적 짝 가격, 뉴스 ax 지수, 12개월 변동률 차이(%p) | 4.289 [-0.5441, 9.041] | — |  | `projects/mskim-ongoing/poc/out/matched2007/intervals_by_price.csv` |
| 보완 | 방향·사건연구 분석 | 같은 단지·면적 짝 가격, 뉴스 ax 지수, 달별 최소 구 수와 판정 | 6 | — | 구분 불가 | `projects/mskim-ongoing/poc/out/matched2007/event_study_by_price.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=1 | 1.416 [0.6388, 2.201] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=2 | 2.255 [0.864, 3.688] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=3 | 3.577 [1.566, 5.673] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=4 | 4.052 [1.846, 6.441] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=5 | 3.916 [1.398, 6.522] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=6 | 3.694 [1.082, 6.481] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=7 | 3.177 [0.565, 5.949] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=8 | 2.446 [-0.3602, 5.399] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=9 | 2.17 [-0.7023, 5.089] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=10 | 2.316 [-0.661, 5.247] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=11 | 2.104 [-1.256, 5.744] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k=12 | 1.715 [-2.069, 5.744] | — |  | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 구 중위가, ax 지수, k=4 상승 − 하락 우세 차이(%p) | -1.351 [-3.77, 0.8246] | — |  | `projects/mskim-ongoing/poc/out/matched2007/intervals_by_price.csv` |
| 보완(가격 측정) | 방향·사건연구 분석 | 같은 단지·면적 짝, ax 지수, k=4 상승 − 하락 우세 차이(%p) | 2.701 [1.2, 3.953] | — |  | `projects/mskim-ongoing/poc/out/matched2007/intervals_by_price.csv` |
| 고친 계산 | 매수 손해 패턴 분석 | H2 금리 인상기 − 동결기, 12개월 뒤 변동률(%p), 행 단위(구·월을 독립으로 셈, README 방식) | -5.093 [-7.05, -3.135] | — | 4.917e-07 | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | H2 금리 인상기 − 동결기, 12개월 뒤 변동률(%p), 월 단위 블록 부트스트랩(기준 값) | -5.093 [-13.76, 6.635] | 8 | 0.1491 | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 빼낸 결과(2020년 창) | 방향·사건연구 분석 | 2020-01~ 기준월, ax 지수 k=4, 구 중위가: 상승 − 하락 우세 차이(%p) | -3.242 [-7.323, -0.8578] | — |  | `projects/mskim-ongoing/poc/out/matched2020/intervals_by_price.csv` |
| 빼낸 결과(2020년 창) | 방향·사건연구 분석 | 2020-01~ 기준월, ax 지수 k=4: 짝 − 구 중위가(C − A)(%p) | 5.806 [1.728, 8.712] | — |  | `projects/mskim-ongoing/poc/out/matched2020/price_contrasts.csv` |
| 보완 | 방향·사건연구 분석 | rule 지수, 2007-01~2025-09 기준월: 12개 시차 중 보정 전 '구분 불가' 수 | 12 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | rule 지수, 2007-01~2025-09 기준월: 12개 시차 중 보정 전 '추종' 수 | 0 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | rule 지수, 2007-01~2025-09 기준월: 12개 시차 중 Bonferroni(36개 판정) '구분 불가' 수 | 12 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | ax 지수, 2007-01~2025-09 기준월: 12개 시차 중 보정 전 '구분 불가' 수 | 11 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | ax 지수, 2007-01~2025-09 기준월: 12개 시차 중 보정 전 '추종' 수 | 1 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | ax 지수, 2007-01~2025-09 기준월: 12개 시차 중 Bonferroni(36개 판정) '구분 불가' 수 | 12 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 보완 | 방향·사건연구 분석 | 규칙 지수, 2007-01~2019-12 창: 12개 시차 중 '구분 불가' 판정 수 | 12 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 시험 33개월: 낙관 − 비관 24개월 변동률(%p), Welch 구간 | 0.5486 [-4.387, 5.484] | — | 0.8216 | `results/source/integrated-term-project/select-m-v1/14_gu24/result.json` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 같은 차이, 24개월 블록 구간 | 0.5486 [-4.702, 6.664] | — |  | `results/source/integrated-term-project/select-m-v1/14_gu24/result.json` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 Cohen's d | 0.08059 | — |  | `results/source/integrated-term-project/select-m-v1/14_gu24/result.json` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 낙관 달 수 / 비관 달 수 | 13 | 17 |  | `results/source/integrated-term-project/select-m-v1/14_gu24/result.json` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 규칙 지수 2011-01~2024-10(주): 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간 | 3.898 | 2 | computed_exploratory_proxy | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 규칙 지수 2011-01~2024-10(주): 낙관 달 수 / 비관 달 수 | 97 | 50 | 156 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 규칙 지수 2011-01~2024-10(주): Welch p(독립 가정) / Cohen's d | 0.2467 | — | 0.2183 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x ax 지수 2011-01~2024-10: 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간 | 6.422 [-17.23, 13.22] | 6 | computed_exploratory_proxy | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x ax 지수 2011-01~2024-10: 낙관 달 수 / 비관 달 수 | 131 | 32 | 166 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x ax 지수 2011-01~2024-10: Welch p(독립 가정) / Cohen's d | 0.1263 | — | 0.3635 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 규칙 지수 2014-01~2024-10: 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간 | -6.412 | 2 | computed_exploratory_proxy | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 규칙 지수 2014-01~2024-10: 낙관 달 수 / 비관 달 수 | 92 | 27 | 125 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 규칙 지수 2014-01~2024-10: Welch p(독립 가정) / Cohen's d | 0.1642 | — | -0.3628 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x ax 지수 2014-01~2024-10: 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간 | 3.31 [-23.78, 14.11] | 5 | computed_exploratory_proxy | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x ax 지수 2014-01~2024-10: 낙관 달 수 / 비관 달 수 | 108 | 20 | 130 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x ax 지수 2014-01~2024-10: Welch p(독립 가정) / Cohen's d | 0.5792 | — | 0.1864 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 06단계 사전 지수 2014-01~2024-10(재현 확인): 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간 | -6.074 [-20.96, 4.95] | 5 | computed_exploratory_proxy | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 06단계 사전 지수 2014-01~2024-10(재현 확인): 낙관 달 수 / 비관 달 수 | 102 | 28 | 130 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 06단계 사전 지수 2014-01~2024-10(재현 확인): Welch p(독립 가정) / Cohen's d | 0.1866 | — | -0.3468 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x (가) 규칙 지수, 방향 기사 5건 미만 달 제외: 계산 상태(남는 달 / 대상 달) | 82 | 166 | insufficient_news_coverage | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/rq1_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x 규칙 지수와 06단계 사전 지수의 월 분류 일치율(2014~2024) | 0.856 | 125 | 0.8992 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/result.json` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 06x ax 지수와 06단계 사전 지수의 월 분류 일치율(2014~2024) | 0.8692 | 130 | 0.8828 | `results/source/integrated-term-project/select-v3/06x_rq1_from_2011/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06p 06단계 사전 지수 2014~2024(주): 탐지 가능한 최소 차이(%p, 양측 5%·검정력 80%) | 19.17 | — | 0.881 | `results/source/integrated-term-project/select-v4/06p_rq1_mde/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06p 06단계 사전 지수 2014~2024(주): 24개월 평균 변동률(%) / 블록 부트스트랩 표준오차(%p) | 21.76 | — | 6.848 | `results/source/integrated-term-project/select-v4/06p_rq1_mde/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06p 06x ax 지수 2011~2024: 탐지 가능한 최소 차이(%p, 양측 5%·검정력 80%) | 20.39 | — | 1.154 | `results/source/integrated-term-project/select-v4/06p_rq1_mde/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06p 06x ax 지수 2011~2024: 24개월 평균 변동률(%) / 블록 부트스트랩 표준오차(%p) | 17.68 | — | 7.284 | `results/source/integrated-term-project/select-v4/06p_rq1_mde/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06단계 낙관 − 비관: Ibragimov–Müller 구간 q=4(%p) | -6.074 [-12.58, 8.263] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06단계 낙관 − 비관: Ibragimov–Müller 구간 q=5(%p) | -6.074 [-8.493, 5.29] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06단계 낙관 − 비관: Ibragimov–Müller 구간 q=6(%p) | -6.074 [-23.1, 3.926] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06단계 낙관 − 비관: 이동 블록 12개월 구간(%p) | -6.074 [-21.67, 6.386] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06단계 낙관 − 비관: 이동 블록 24개월 구간(%p) | -6.074 [-20.96, 4.95] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06단계 낙관 − 비관: 이동 블록 36개월 구간(%p) | -6.074 [-21.18, 3.419] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06x ax 지수 2011~: Ibragimov–Müller 구간 q=4(%p) | 6.422 [-29.79, 17.6] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06x ax 지수 2011~: Ibragimov–Müller 구간 q=5(%p) | 6.422 | — | 구간마다 추정치가 없어 계산 불가 | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06x ax 지수 2011~: Ibragimov–Müller 구간 q=6(%p) | 6.422 | — | 구간마다 추정치가 없어 계산 불가 | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06x ax 지수 2011~: 이동 블록 12개월 구간(%p) | 6.422 [-8.086, 15.15] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06x ax 지수 2011~: 이동 블록 24개월 구간(%p) | 6.422 [-17.23, 13.22] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j RQ1 06x ax 지수 2011~: 이동 블록 36개월 구간(%p) | 6.422 [-22.87, 13.34] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06s SO-PMI 자동 사전 지수, 상·하위 1/3 달: 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간 | 5.078 [-7.904, 14.18] | 5 |  | `results/source/integrated-term-project/select-v5/06s_rq1_sopmi/rq1_sopmi.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06s SO-PMI 자동 사전 지수, 상·하위 1/3 달: 낙관 달 수 / 비관 달 수 | 44 | 44 |  | `results/source/integrated-term-project/select-v5/06s_rq1_sopmi/rq1_sopmi.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06s SO-PMI 자동 사전 지수, 상·하위 1/3 달: Welch p(독립 가정) / Cohen's d | 0.1878 | — | 0.2832 | `results/source/integrated-term-project/select-v5/06s_rq1_sopmi/rq1_sopmi.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06s 16단어 사전 지수, 상·하위 1/3 달(애매한 달 제외): 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간 | -6.713 [-21.38, 5.239] | 5 |  | `results/source/integrated-term-project/select-v5/06s_rq1_sopmi/rq1_sopmi.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06s 16단어 사전 지수, 상·하위 1/3 달(애매한 달 제외): 낙관 달 수 / 비관 달 수 | 44 | 44 |  | `results/source/integrated-term-project/select-v5/06s_rq1_sopmi/rq1_sopmi.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06s 16단어 사전 지수, 상·하위 1/3 달(애매한 달 제외): Welch p(독립 가정) / Cohen's d | 0.09117 | — | -0.3644 | `results/source/integrated-term-project/select-v5/06s_rq1_sopmi/rq1_sopmi.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06k 로컬 KLUE 금융뉴스 감성 지수, 0 기준: 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간 | 0.5426 [-14.3, 14.67] | 5 |  | `results/source/integrated-term-project/select-v5/06k_rq1_klue/rq1_klue.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06k 로컬 KLUE 금융뉴스 감성 지수, 0 기준: 낙관 달 수 / 비관 달 수 | 62 | 68 |  | `results/source/integrated-term-project/select-v5/06k_rq1_klue/rq1_klue.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06k 로컬 KLUE 금융뉴스 감성 지수, 0 기준: Welch p(독립 가정) / Cohen's d | 0.8584 | — | 0.03067 | `results/source/integrated-term-project/select-v5/06k_rq1_klue/rq1_klue.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06k 로컬 KLUE 금융뉴스 감성 지수, 상·하위 1/3 달: 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간 | 1.075 [-19.81, 20.43] | 5 |  | `results/source/integrated-term-project/select-v5/06k_rq1_klue/rq1_klue.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06k 로컬 KLUE 금융뉴스 감성 지수, 상·하위 1/3 달: 낙관 달 수 / 비관 달 수 | 44 | 44 |  | `results/source/integrated-term-project/select-v5/06k_rq1_klue/rq1_klue.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06k 로컬 KLUE 금융뉴스 감성 지수, 상·하위 1/3 달: Welch p(독립 가정) / Cohen's d | 0.763 | — | 0.0646 | `results/source/integrated-term-project/select-v5/06k_rq1_klue/rq1_klue.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06s SO-PMI 자동 사전 지수, 0 기준: 낙관 달 수 / 비관 달 수 | 130 | 0 | insufficient_polarity_groups | `results/source/integrated-term-project/select-v5/06s_rq1_sopmi/rq1_sopmi.csv` |
| 보충 15(측정 바꾸기) | 기획안 재현 분석 | 06s 06단계 사전 지수로 같은 경로를 돌렸을 때 06단계와의 최대 차이 | 0 | — |  | `results/source/integrated-term-project/select-v5/06s_rq1_sopmi/result.json` |

- 표에서 읽음: 짝 − 구 중위가(C − A) 구간이 0을 벗어난 시차 k = 1, 2, 3, 4, 5, 6, 7.

## RQ2

| 역할 | 분석 | 값 | 추정 [구간] | n | 판정·상태 | 출처 |
|---|---|---|---|---|---|---|
| 대표 | 기획안 재현 분석 | Q2 h=1 뉴스 증분(N − F): MAE(비교 기준, %p) | 0.3871 | 82 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | Q2 h=1 뉴스 증분(N − F): MAE(뉴스·설문 추가, %p) | 0.364 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | Q2 h=1 뉴스 증분(N − F): 차이(%p) | -0.02313 [-0.03992, -0.006704] | 82 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | Q2 h=1 Holm 보정 p | 0.01786 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=1 (N+ − F+): MAE(비교 기준, %p) | 0.2585 | 82 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=1 (N+ − F+): MAE(뉴스·설문 추가, %p) | 0.2515 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=1 (N+ − F+): 차이(%p) | -0.007006 [-0.0176, 0.003154] | 82 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=1 (N+ − F+) BH q | 0.2072 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=1 (S+ − F+): MAE(비교 기준, %p) | 0.2585 | 82 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=1 (S+ − F+): MAE(뉴스·설문 추가, %p) | 0.2464 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=1 (S+ − F+): 차이(%p) | -0.01206 [-0.02606, 0.001256] | 82 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=1 (S+ − F+) BH q | 0.1176 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=3 (N+ − F+): MAE(비교 기준, %p) | 1.201 | 80 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=3 (N+ − F+): MAE(뉴스·설문 추가, %p) | 1.123 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=3 (N+ − F+): 차이(%p) | -0.0784 [-0.1293, -0.03572] | 80 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=3 (N+ − F+) BH q | 0.005484 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=3 (S+ − F+): MAE(비교 기준, %p) | 1.201 | 80 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=3 (S+ − F+): MAE(뉴스·설문 추가, %p) | 1.122 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=3 (S+ − F+): 차이(%p) | -0.07887 [-0.1366, -0.03084] | 80 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 시점 통제 R1 h=3 (S+ − F+) BH q | 0.01458 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | Q2b h=1 설문 위 뉴스(SN − S): MAE(비교 기준, %p) | 0.3615 | 82 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | Q2b h=1 설문 위 뉴스(SN − S): MAE(뉴스·설문 추가, %p) | 0.3566 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | Q2b h=1 설문 위 뉴스(SN − S): 차이(%p) | -0.004929 [-0.01257, 0.002823] | 82 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | Q2b h=1 BH q | 0.298 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | 재현 창 2016–2019 설문 h=3 (S+ − F+, C2): MAE(비교 기준, %p) | 1.191 | 48 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | 재현 창 2016–2019 설문 h=3 (S+ − F+, C2): MAE(뉴스·설문 추가, %p) | 1.124 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | 재현 창 2016–2019 설문 h=3 (S+ − F+, C2): 차이(%p) | -0.06704 [-0.1127, -0.02036] | 48 |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | 재현 창 C2 Holm 보정 p | 0.00541 | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 기획안 원안 | 기획안 재현 분석 | 24개월 시험 MAE(%p), 과거 평균 baseline | 23.19 | 748 |  | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 기획안 원안 | 기획안 재현 분석 | 24개월 시험 MAE(%p), XGBoost B0 | 47.57 | 748 |  | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 기획안 원안 | 기획안 재현 분석 | 24개월 시험 MAE(%p), XGBoost B1 | 44.49 | 748 |  | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 기획안 원안 | 기획안 재현 분석 | XGBoost +뉴스 − 기준 오차 차이(%p) | -3.054 | 1 | insufficient_blocks | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 참고 | 방향·사건연구 분석 | 뉴스를 뺀 방향 분류 균형정확도 − 전체(h=1) | -0.005255 [-0.02828, 0.02092] | 81 |  | `projects/mskim-ongoing/poc/out/ds_supplement/ablation_drop_group.csv` |
| 참고 | 방향·사건연구 분석 | 뉴스를 뺀 방향 분류 균형정확도 − 전체(h=3) | -0.007648 [-0.02826, 0.00759] | 81 |  | `projects/mskim-ongoing/poc/out/ds_supplement/ablation_drop_group.csv` |
| 참고 | 방향·사건연구 분석 | 뉴스를 뺀 방향 분류 균형정확도 − 전체(h=6) | -0.01548 [-0.03556, 0.00264] | 81 |  | `projects/mskim-ongoing/poc/out/ds_supplement/ablation_drop_group.csv` |
| 참고 | 방향·사건연구 분석 | 뉴스를 뺀 방향 분류 균형정확도 − 전체(h=12) | 0.003759 [-0.009497, 0.01483] | 81 |  | `projects/mskim-ongoing/poc/out/ds_supplement/ablation_drop_group.csv` |
| 참고(보조 6개월) | 기획안 재현 분석 | 6개월 보조(원점 2020-01~, 시험 844행), XGBoost +뉴스 − 기준 오차 차이(%p) | 0.1012 [-0.05927, 0.2141] | 5 |  | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 참고(보조 6개월) | 기획안 재현 분석 | 6개월 보조(원점 2020-01~, 시험 844행), 랜덤포레스트 +뉴스 − 기준 오차 차이(%p) | -0.04245 [-0.1457, 0.004127] | 5 |  | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 참고(보조 6개월) | 기획안 재현 분석 | 6개월 보조(원점 2020-01~, 시험 844행), 선형회귀 +뉴스 − 기준 오차 차이(%p) | -0.1351 [-0.2667, -0.07936] | 5 |  | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 참고(보조 6개월) | 기획안 재현 분석 | 6개월 보조(원점 2020-01~, 시험 844행), 선형회귀 +유튜브 댓글 − +뉴스 오차 차이(%p) | 4.923 [4.295, 6.161] | 5 |  | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 참고(보조 6개월) | 기획안 재현 분석 | 6개월 보조(원점 2020-01~, 시험 844행), 랜덤포레스트 +유튜브 댓글 − +뉴스 오차 차이(%p) | -0.05397 [-0.07822, 0.03686] | 5 |  | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 참고(보조 6개월) | 기획안 재현 분석 | 6개월 보조(원점 2020-01~, 시험 844행), XGBoost +유튜브 댓글 − +뉴스 오차 차이(%p) | -0.203 [-0.3401, -0.06708] | 5 |  | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 ax 지수 한 변수 모형 MAE ÷ 과거 평균 MAE, 1개월 | 1.001 | 44 | 구분 불가 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 ax 지수 한 변수 모형, 1개월: DM 검정 p(홀름 보정 p) | 0.9732 | — | 1 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 ax 지수 한 변수 모형 MAE ÷ 과거 평균 MAE, 3개월 | 0.9694 | 42 | 구분 불가 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 ax 지수 한 변수 모형, 3개월: DM 검정 p(홀름 보정 p) | 0.5355 | — | 1 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 ax 지수 한 변수 모형 MAE ÷ 과거 평균 MAE, 6개월 | 1.041 | 39 | 구분 불가 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 ax 지수 한 변수 모형, 6개월: DM 검정 p(홀름 보정 p) | 0.3699 | — | 1 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 ax 지수 한 변수 모형 MAE ÷ 과거 평균 MAE, 12개월 | 0.9826 | 33 | 구분 불가 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 ax 지수 한 변수 모형, 12개월: DM 검정 p(홀름 보정 p) | 0.646 | — | 1 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 rule 지수 한 변수 모형 MAE ÷ 과거 평균 MAE, 1개월 | 0.9897 | 44 | 구분 불가 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 rule 지수 한 변수 모형, 1개월: DM 검정 p(홀름 보정 p) | 0.6438 | — | 1 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 rule 지수 한 변수 모형 MAE ÷ 과거 평균 MAE, 3개월 | 0.9087 | 42 | 통했다 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 rule 지수 한 변수 모형, 3개월: DM 검정 p(홀름 보정 p) | 0.02609 | — | 0.2609 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 rule 지수 한 변수 모형 MAE ÷ 과거 평균 MAE, 6개월 | 0.8734 | 39 | 구분 불가 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 rule 지수 한 변수 모형, 6개월: DM 검정 p(홀름 보정 p) | 0.1664 | — | 1 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 rule 지수 한 변수 모형 MAE ÷ 과거 평균 MAE, 12개월 | 1.225 | 33 | 구분 불가 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(뉴스 한 변수 모형) | 방향·사건연구 분석 | 뉴스 rule 지수 한 변수 모형, 12개월: DM 검정 p(홀름 보정 p) | 0.2455 | — | 1 | `projects/mskim-ongoing/poc/out/oos2020/news_oos_scores.csv` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 설문 위에 뉴스(SN − S), 1개월, lasso: RMSE 개선율(%) | 2.82 [0.7649, 4.734] | 82 | 0.04348 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 설문 위에 뉴스(SN − S), 1개월, en: RMSE 개선율(%) | 2.377 [-0.4304, 4.957] | 82 | 0.07567 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 설문 위에 뉴스(SN − S), 1개월, dipls: RMSE 개선율(%) | 2.905 [-0.1104, 5.521] | 82 | 0.07567 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 설문 위에 뉴스(SN − S), 3개월, lasso: RMSE 개선율(%) | 10.68 [4.458, 18.77] | 80 | 0.04355 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 설문 위에 뉴스(SN − S), 3개월, en: RMSE 개선율(%) | 8.954 [2.613, 17.43] | 80 | 0.07567 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 설문 위에 뉴스(SN − S), 3개월, dipls: RMSE 개선율(%) | 5.241 [2.083, 11.06] | 80 | 0.04348 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 뉴스 추가(FN − F), 1개월, lasso: RMSE 개선율(%) | 5.234 [1.478, 9.337] | 82 | 0.06814 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 뉴스 추가(FN − F), 1개월, en: RMSE 개선율(%) | 5.443 [1.706, 9.484] | 82 | 0.06814 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 뉴스 추가(FN − F), 1개월, dipls: RMSE 개선율(%) | 7.62 [3.923, 12.49] | 82 | 0.0169 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 뉴스 추가(FN − F), 3개월, lasso: RMSE 개선율(%) | 1.124 [-2.83, 8.362] | 80 | 0.3312 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 뉴스 추가(FN − F), 3개월, en: RMSE 개선율(%) | 5.848 [2.274, 11.63] | 80 | 0.01339 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 2부 모형 뉴스 추가(FN − F), 3개월, dipls: RMSE 개선율(%) | 7.407 [2.411, 14.81] | 80 | 0.06814 | `results/source/integrated-term-project/nsi-validation-v1/rq6.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 연결 분석: 1부 모형에서 Q2b h=1 설문 위에 뉴스, 원래 뉴스 측정(%p) | -0.004929 [-0.01257, 0.002823] | — | 0.298 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 연결 분석: 1부 모형에서 Q2b h=1 설문 위에 뉴스, 2부 NSI(%p) | -0.005006 [-0.01478, 0.00382] | — | 0.3886 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 연결 분석: 1부 모형에서 Q2b h=3 설문 위에 뉴스, 원래 뉴스 측정(%p) | -0.03116 [-0.0639, 0.002618] | — | 0.1745 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 참고(2부 모형) | 기획안 재현 분석 | 연결 분석: 1부 모형에서 Q2b h=3 설문 위에 뉴스, 2부 NSI(%p) | -0.03392 [-0.06908, 0.002405] | — | 0.1367 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | §8 통제 뒤 뉴스 3개월, 넓힌 α 격자로 다시 계산(%p) | -0.04643 [-0.09914, 0.000532] | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 고정 분할 XGBoost +뉴스, 2022년 원점: 평균 예측(%) | 56.29 | 246 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/fixed_split_by_year.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 고정 분할 XGBoost +뉴스, 2022년 원점: 평균 실제(%) | -0.01716 | — |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/fixed_split_by_year.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 고정 분할 XGBoost +뉴스, 2022년 원점: 평균 오차(예측 − 실제, %p) | 56.31 | — |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/fixed_split_by_year.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 고정 분할 XGBoost +뉴스, 2023년 원점: 평균 예측(%) | 54.97 | 293 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/fixed_split_by_year.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 고정 분할 XGBoost +뉴스, 2023년 원점: 평균 실제(%) | 10.95 | — |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/fixed_split_by_year.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 고정 분할 XGBoost +뉴스, 2023년 원점: 평균 오차(예측 − 실제, %p) | 44.02 | — |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/fixed_split_by_year.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 고정 분할 XGBoost +뉴스, 2024년 원점: 평균 예측(%) | 47.22 | 209 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/fixed_split_by_year.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 고정 분할 XGBoost +뉴스, 2024년 원점: 평균 실제(%) | 16.54 | — |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/fixed_split_by_year.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 고정 분할 XGBoost +뉴스, 2024년 원점: 평균 오차(예측 − 실제, %p) | 30.68 | — |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/fixed_split_by_year.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 매월 재학습(10e) 과거 평균 baseline, 2022년 원점: 평균 오차(%p) | 31.3 | 246 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/expanding_by_year_10e.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 매월 재학습(10e) 과거 평균 baseline, 2023년 원점: 평균 오차(%p) | 18.13 | 293 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/expanding_by_year_10e.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 매월 재학습(10e) 과거 평균 baseline, 2024년 원점: 평균 오차(%p) | 8.888 | 209 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/expanding_by_year_10e.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 매월 재학습(10e) XGBoost B1, 2022년 원점: 평균 오차(%p) | 58.33 | 246 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/expanding_by_year_10e.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 매월 재학습(10e) XGBoost B1, 2023년 원점: 평균 오차(%p) | 41.78 | 293 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/expanding_by_year_10e.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 매월 재학습(10e) XGBoost B1, 2024년 원점: 평균 오차(%p) | 19.64 | 209 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/expanding_by_year_10e.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 24개월 실제 변동률 분포, 학습 원점 2014-01~2019-11: 중앙값(%) | 26.77 [16.35, 41.03] | 1,761 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/target_distribution.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 24개월 실제 변동률 분포, 학습 원점 2014-01~2019-11: 음수 비율 | 0.01079 | — |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/target_distribution.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 24개월 실제 변동률 분포, 시험 원점 2022-01~2024-10: 중앙값(%) | 9.391 [-0.7774, 19.62] | 792 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/target_distribution.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 24개월 실제 변동률 분포, 시험 원점 2022-01~2024-10: 음수 비율 | 0.2652 | — |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/target_distribution.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 24개월 실제 변동률 분포, 2022년 원점: 중앙값(%) | -4.674 [-11.98, 9.625] | 246 |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/target_distribution.csv` |
| 참고(24개월 오차 진단) | 기획안 재현 분석 | 10f 24개월 실제 변동률 분포, 2022년 원점: 음수 비율 | 0.5691 | — |  | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/target_distribution.csv` |
| 대표 | 기획안 재현 분석 | Q1 h=1 설문 증분(S − F): 차이(%p) | -0.02561 [-0.0501, -0.003789] | 82 | 0.03176 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | Q1 h=1 Clark–West 검정 통계량 | 3.393 | — | 0.000346 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | Q2 h=1 Clark–West 검정 통계량 | 4.929 | — | 4.12e-07 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 대표 | 기획안 재현 분석 | 탐지 가능한 최소 MAE 차이(검정력 0.8, h=1, %p) | 0.02478 | 82 | 0.06401 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 나중에 한 해석(§8) | 기획안 재현 분석 | §8 공표 시세 통제(R1) h=1 (F+ − F): 차이(%p) | -0.1287 [-0.1616, -0.09736] | 82 | 1.52e-10 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 나중에 한 해석(§8) | 기획안 재현 분석 | §8 공표 시세 통제(R1) h=3 (F+ − F): 차이(%p) | -0.1351 [-0.1982, -0.07448] | 80 | 0.000619 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 나중에 한 해석(§8) | 기획안 재현 분석 | §8 조사 기준일 이전 기사만(R2) h=1 (N_r2 − F): 차이(%p) | -0.01189 [-0.02758, 0.004607] | 82 | 0.1868 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 나중에 한 해석(§8) | 기획안 재현 분석 | §8 조사 기준일 이전 기사만(R2) h=3 (N_r2 − F): 차이(%p) | -0.04534 [-0.08349, -0.0106] | 80 | 0.03562 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 나중에 한 해석(§8) | 기획안 재현 분석 | §8 조사 기준일 이전 기사만(R2) + 공표 시세 통제 h=1 (N+_r2 − F+): 차이(%p) | -0.003583 [-0.01168, 0.004791] | 82 | 0.3863 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 나중에 한 해석(§8) | 기획안 재현 분석 | §8 조사 기준일 이전 기사만(R2) + 공표 시세 통제 h=3 (N+_r2 − F+): 차이(%p) | -0.04004 [-0.07014, -0.0137] | 80 | 0.01458 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 나중에 한 해석(§8) | 기획안 재현 분석 | §8 가격 보도 기사 제외(R3) h=1 (N_r3 − F): 차이(%p) | -0.02177 [-0.0388, -0.005414] | 82 | 0.02033 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 나중에 한 해석(§8) | 기획안 재현 분석 | §8 가격 보도 기사 제외(R3) h=3 (N_r3 − F): 차이(%p) | -0.09758 [-0.1604, -0.04431] | 80 | 0.005484 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: Q2 ridge h=1 (주)(%p) | -0.02835 [-0.04783, -0.009247] | — |  | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: Q2 ridge h=3(%p) | -0.1383 [-0.2151, -0.06844] | — | 0.004031 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: §8 R1 N+ − F+ h=1(%p) | -0.01013 [-0.02171, 0.001629] | — | 0.09626 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: §8 R1 N+ − F+ h=3(%p) | -0.11 [-0.1731, -0.0548] | — | 0.001514 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: §8 R2 N_r2 − F h=1(%p) | -0.02258 [-0.04111, -0.003278] | — | 0.0266 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: §8 R2 N_r2 − F h=3(%p) | -0.08206 [-0.1346, -0.03371] | — | 0.006647 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: §8 R2 N+_r2 − F+ h=1(%p) | -0.007686 [-0.01716, 0.002346] | — | 0.1216 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: §8 R2 N+_r2 − F+ h=3(%p) | -0.06639 [-0.1032, -0.0294] | — | 0.001849 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: §8 R3 N_r3 − F h=1(%p) | -0.02714 [-0.04702, -0.008254] | — | 0.01148 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: §8 R3 N_r3 − F h=3(%p) | -0.1342 [-0.2109, -0.06462] | — | 0.001849 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(딥러닝 측정 D) | 기획안 재현 분석 | 딥러닝 뉴스 측정 D: weekly Q2(%p) | -0.01142 [-0.0198, -0.004186] | — | 0.03222 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 탐색(주간) | 기획안 재현 분석 | 주간 4주 앞 예측, 뉴스 추가(N − F): 차이(%p) | -0.009504 [-0.01714, -0.003124] | 342 | 0.0448 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, 직전 변동률 지속 baseline: 기술 점수(1 − MAE/과거 평균 MAE) | -0.3064 | — | 30.3 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, 선형회귀 B0: 기술 점수(1 − MAE/과거 평균 MAE) | -2.168 | — | 73.47 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, 선형회귀 B1: 기술 점수(1 − MAE/과거 평균 MAE) | -2.192 | — | 74.03 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, 선형회귀 B2: 기술 점수(1 − MAE/과거 평균 MAE) | -2.146 | — | 72.96 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, 랜덤포레스트 B0: 기술 점수(1 − MAE/과거 평균 MAE) | -1.11 | — | 48.93 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, 랜덤포레스트 B1: 기술 점수(1 − MAE/과거 평균 MAE) | -1.088 | — | 48.42 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, 랜덤포레스트 B2: 기술 점수(1 − MAE/과거 평균 MAE) | -1.111 | — | 48.95 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, XGBoost B0: 기술 점수(1 − MAE/과거 평균 MAE) | -1.051 | — | 47.57 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, XGBoost B1: 기술 점수(1 − MAE/과거 평균 MAE) | -0.9182 | — | 44.49 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 고정 분할, XGBoost B2: 기술 점수(1 − MAE/과거 평균 MAE) | -0.9761 | — | 45.83 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 매월 재학습(10e), 직전 변동률 지속 baseline: 기술 점수(1 − MAE/과거 평균 MAE) | -0.3668 | — | 30.3 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 매월 재학습(10e), 선형회귀 B0: 기술 점수(1 − MAE/과거 평균 MAE) | -1.891 | — | 64.09 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 매월 재학습(10e), 선형회귀 B1: 기술 점수(1 − MAE/과거 평균 MAE) | -1.608 | — | 57.81 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 매월 재학습(10e), 랜덤포레스트 B0: 기술 점수(1 − MAE/과거 평균 MAE) | -0.891 | — | 41.92 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 매월 재학습(10e), 랜덤포레스트 B1: 기술 점수(1 − MAE/과거 평균 MAE) | -0.6807 | — | 37.26 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 매월 재학습(10e), XGBoost B0: 기술 점수(1 − MAE/과거 평균 MAE) | -0.9482 | — | 43.19 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 10g 24개월 매월 재학습(10e), XGBoost B1: 기술 점수(1 − MAE/과거 평균 MAE) | -0.8724 | — | 41.51 | `results/source/integrated-term-project/select-v4/10g_skill_scores/skill_scores.csv` |
| 대표 | 기획안 재현 분석 | C2 재현 창 2016~2019 h=3 Clark–West 검정 통계량 | 2.234 | — | 0.01273 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z 16단어 사전(LLM 미사용): Q2 h=1 N − F MAE 차이(%p) | -0.005803 [-0.02646, 0.01529] | 82 | 0.6348 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/nonllm_news.csv` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z 16단어 사전(LLM 미사용): §8 R1 h=1 N+ − F+ MAE 차이(%p) | -0.004457 [-0.01514, 0.00568] | 82 | 0.6348 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/nonllm_news.csv` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z 16단어 사전(LLM 미사용): §8 R1 h=3 N+ − F+ MAE 차이(%p) | -0.05471 [-0.1102, -0.002064] | 80 | 0.1797 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/nonllm_news.csv` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z SO-PMI 자동 사전(LLM 미사용): Q2 h=1 N − F MAE 차이(%p) | -0.002112 [-0.01071, 0.006364] | 82 | 0.6348 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/nonllm_news.csv` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z SO-PMI 자동 사전(LLM 미사용): §8 R1 h=1 N+ − F+ MAE 차이(%p) | 0.001268 [-0.002556, 0.005257] | 82 | 0.6348 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/nonllm_news.csv` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z SO-PMI 자동 사전(LLM 미사용): §8 R1 h=3 N+ − F+ MAE 차이(%p) | -0.02168 [-0.04544, -0.001352] | 80 | 0.1797 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/nonllm_news.csv` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z 분류기(LLM 라벨로 학습, 참고): Q2 h=1 N − F MAE 차이(%p) | -0.02313 [-0.03992, -0.006704] | 82 | 0.01786 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/nonllm_news.csv` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z 분류기(LLM 라벨로 학습, 참고): §8 R1 h=1 N+ − F+ MAE 차이(%p) | -0.007006 [-0.0176, 0.003154] | 82 | 0.2072 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/nonllm_news.csv` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z 분류기(LLM 라벨로 학습, 참고): §8 R1 h=3 N+ − F+ MAE 차이(%p) | -0.0784 [-0.1293, -0.03572] | 80 | 0.005484 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/nonllm_news.csv` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z 16단어 사전: 점수가 매겨진 제목 비율 | 0.06425 | 4.157e+05 | 0.9636 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/result.json` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z SO-PMI: 점수가 매겨진 제목 비율 | 0.8468 | 4.157e+05 | 0.9636 | `results/source/integrated-term-project/select-v5/13z_nonllm_news/result.json` |
| 고친 계산(보충 13) | 기획안 재현 분석 | 13z 분류기 지수 경로로 저장값 재현 확인 | — | — | True | `results/source/integrated-term-project/select-v5/13z_nonllm_news/result.json` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s XGBoost B1(+뉴스) 24개월 다시 학습한 시험 MAE(%p) | 44.49 | 748 | 44.49 | `results/source/integrated-term-project/select-v5/09s_shap/result.json` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s 평균 |SHAP| 상위 10개가 09단계 저장값과 같은 순서인지 | 0 | — | True | `results/source/integrated-term-project/select-v5/09s_shap/result.json` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 시험 748행 평균 |SHAP| 1위 변수(%p) | 10.35 | — | 직전 12개월 변동률 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_b1_test.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 시험 748행 평균 |SHAP| 2위 변수(%p) | 9.239 | — | 기준금리 12개월 변화 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_b1_test.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 시험 748행 평균 |SHAP| 3위 변수(%p) | 5.499 | — | ㎡당 가격 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_b1_test.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 시험 748행 평균 |SHAP| 4위 변수(%p) | 2.693 | — | 직전 6개월 변동률 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_b1_test.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 시험 748행 평균 |SHAP| 5위 변수(%p) | 2.274 | — | 건축 연수 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_b1_test.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조: 평균 |SHAP|(%p) | 1.995 | — | 6 | `results/source/integrated-term-project/select-v5/09s_shap/result.json` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조: 전체 평균 |SHAP| 대비 비중 | 0.05047 | — |  | `results/source/integrated-term-project/select-v5/09s_shap/result.json` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 기사 수: 평균 |SHAP|(%p) | 0 | — | 22 | `results/source/integrated-term-project/select-v5/09s_shap/result.json` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 기사 수: 전체 평균 |SHAP| 대비 비중 | 0 | — |  | `results/source/integrated-term-project/select-v5/09s_shap/result.json` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조 평균 SHAP, 시험 원점 2022년(%p) | 2.026 | 246 | 올림 | `results/source/integrated-term-project/select-v5/09s_shap/shap_news_by_year.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조 평균 SHAP, 시험 원점 2023년(%p) | 0.4845 | 293 | 올림 | `results/source/integrated-term-project/select-v5/09s_shap/shap_news_by_year.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조 평균 SHAP, 시험 원점 2024년(%p) | -0.335 | 209 | 내림 | `results/source/integrated-term-project/select-v5/09s_shap/shap_news_by_year.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조 평균 SHAP, 학습 원점 2014년(%p) | -1.042 | 300 | 내림 | `results/source/integrated-term-project/select-v5/09s_shap/shap_news_by_year.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조 평균 SHAP, 학습 원점 2015년(%p) | -0.9198 | 300 | 내림 | `results/source/integrated-term-project/select-v5/09s_shap/shap_news_by_year.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조 평균 SHAP, 학습 원점 2016년(%p) | -0.2745 | 297 | 내림 | `results/source/integrated-term-project/select-v5/09s_shap/shap_news_by_year.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조 평균 SHAP, 학습 원점 2017년(%p) | -1.015 | 297 | 내림 | `results/source/integrated-term-project/select-v5/09s_shap/shap_news_by_year.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조 평균 SHAP, 학습 원점 2018년(%p) | 1.14 | 297 | 올림 | `results/source/integrated-term-project/select-v5/09s_shap/shap_news_by_year.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s B1 뉴스 논조 평균 SHAP, 학습 원점 2019년(%p) | 3.013 | 270 | 올림 | `results/source/integrated-term-project/select-v5/09s_shap/shap_news_by_year.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s 보조 B2(+뉴스·토픽) 뉴스 논조: 평균 |SHAP|(%p) | 2.025 | — | 6 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_b2_test.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s 보조 B2(+뉴스·토픽) 토픽 2 비중: 평균 |SHAP|(%p) | 0.2102 | — | 14 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_b2_test.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s 보조 B2(+뉴스·토픽) 토픽 1 비중: 평균 |SHAP|(%p) | 0.1353 | — | 16 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_b2_test.csv` |
| 참고(보충 14 모델 설명) | 기획안 재현 분석 | 09s 보조 B2(+뉴스·토픽) 뉴스 기사 수: 평균 |SHAP|(%p) | 0.01189 | — | 19 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_b2_test.csv` |
| 참고(보충 14 모델 설명) | 매수 손해 패턴 분석 | 09s 보조 노트북 02 XGBoost 다시 학습한 시험 MAE(%p) | 43.98 | 875 | 43.98 | `results/source/integrated-term-project/select-v5/09s_shap/result.json` |
| 참고(보충 14 모델 설명) | 매수 손해 패턴 분석 | 09s 보조 노트북 02 XGBoost 계약월: 평균 |SHAP|(%p) | 1.43 | — | 9 | `results/source/integrated-term-project/select-v5/09s_shap/shap_ranking_notebook02_test.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t KB 서울 매매지수: 계절 진폭(달별 평균 계절 성분의 최고 − 최저, %) | 0.7096 | 154 | 0 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t KB 서울 매매지수: 계절 성분이 가장 높은 달 | 12 | — | 8 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t KB 서울 매매지수: 계절 진폭 / 24개월 변화의 중앙 절대값 | 0.05447 | — |  | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t KB 서울 매매지수: 1개월 변화율의 달 효과 Kruskal–Wallis H | 14.16 | — | 0.2242 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t KB 서울 매매지수: h=1개월 계절 성분 변화 / 실제 변화(평균 절대값 비율) | 0.3981 | 153 | 0.2786 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_changes_by_horizon.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t KB 서울 매매지수: h=3개월 계절 성분 변화 / 실제 변화(평균 절대값 비율) | 0.2131 | 151 | 0.0696 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_changes_by_horizon.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t KB 서울 매매지수: h=24개월 계절 성분 변화 / 실제 변화(평균 절대값 비율) | 0.02443 | 130 | 0.001612 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_changes_by_horizon.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 25개 구 ㎡당 중위가의 중앙값: 계절 진폭(달별 평균 계절 성분의 최고 − 최저, %) | 11.76 | 154 | 0.1055 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 25개 구 ㎡당 중위가의 중앙값: 계절 성분이 가장 높은 달 | 8 | — | 3 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 25개 구 ㎡당 중위가의 중앙값: 계절 진폭 / 24개월 변화의 중앙 절대값 | 0.6616 | — |  | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 25개 구 ㎡당 중위가의 중앙값: 1개월 변화율의 달 효과 Kruskal–Wallis H | 18.43 | — | 0.07215 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 25개 구 ㎡당 중위가의 중앙값: h=1개월 계절 성분 변화 / 실제 변화(평균 절대값 비율) | 0.8761 | 153 | 0.7328 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_changes_by_horizon.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 25개 구 ㎡당 중위가의 중앙값: h=3개월 계절 성분 변화 / 실제 변화(평균 절대값 비율) | 0.6917 | 151 | 0.5255 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_changes_by_horizon.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 25개 구 ㎡당 중위가의 중앙값: h=24개월 계절 성분 변화 / 실제 변화(평균 절대값 비율) | 0.1148 | 130 | 0.03849 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_changes_by_horizon.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 서울 거래 수: 계절 진폭(달별 평균 계절 성분의 최고 − 최저, %) | 64.16 | 154 | 0.2799 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 서울 거래 수: 계절 성분이 가장 높은 달 | 7 | — | 1 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 서울 거래 수: 계절 진폭 / 24개월 변화의 중앙 절대값 | 0.948 | — |  | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 서울 거래 수: 1개월 변화율의 달 효과 Kruskal–Wallis H | 19.51 | — | 0.05246 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_summary.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 서울 거래 수: h=1개월 계절 성분 변화 / 실제 변화(평균 절대값 비율) | 0.7328 | 153 | 0.5002 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_changes_by_horizon.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 서울 거래 수: h=3개월 계절 성분 변화 / 실제 변화(평균 절대값 비율) | 0.6066 | 151 | 0.3643 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_changes_by_horizon.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t 서울 거래 수: h=24개월 계절 성분 변화 / 실제 변화(평균 절대값 비율) | 0.2088 | 130 | 0.04264 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/stl_changes_by_horizon.csv` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t KB 서울 h=1개월 계절 성분 변화의 평균 절대값(%p) / 연구 v2 R1 F+ 시험 MAE | 0.9836 | — | 0.2585 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/result.json` |
| 참고(보충 14 계절 분해) | 기획안 재현 분석 | 03t KB 서울 h=3개월 계절 성분 변화의 평균 절대값(%p) / 연구 v2 R1 F+ 시험 MAE | 0.3381 | — | 1.201 | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/result.json` |
| 보충 15(규칙 지수) | 기획안 재현 분석 | 13r 규칙 지수(방향·사건연구 분석) Q2 h=1: 뉴스 추가 MAE 차이(%p) | -0.007441 | 81 | 0.485 | `results/source/integrated-term-project/select-v5/13r_rq2_rule/rq2_rule.csv` |
| 보충 15(규칙 지수) | 기획안 재현 분석 | 13r 규칙 지수 Q2 h=1: 디볼드–마리아노 p | 0.3493 | — |  | `results/source/integrated-term-project/select-v5/13r_rq2_rule/rq2_rule.csv` |
| 보충 15(규칙 지수) | 기획안 재현 분석 | 13r 규칙 지수(방향·사건연구 분석) R1 h=1: 뉴스 추가 MAE 차이(%p) | -0.002659 | 81 | 0.485 | `results/source/integrated-term-project/select-v5/13r_rq2_rule/rq2_rule.csv` |
| 보충 15(규칙 지수) | 기획안 재현 분석 | 13r 규칙 지수 R1 h=1: 디볼드–마리아노 p | 0.485 | — |  | `results/source/integrated-term-project/select-v5/13r_rq2_rule/rq2_rule.csv` |
| 보충 15(규칙 지수) | 기획안 재현 분석 | 13r 규칙 지수(방향·사건연구 분석) R1 h=3: 뉴스 추가 MAE 차이(%p) | -0.08354 | 79 | 0.09352 | `results/source/integrated-term-project/select-v5/13r_rq2_rule/rq2_rule.csv` |
| 보충 15(규칙 지수) | 기획안 재현 분석 | 13r 규칙 지수 R1 h=3: 디볼드–마리아노 p | 0.03117 | — |  | `results/source/integrated-term-project/select-v5/13r_rq2_rule/rq2_rule.csv` |

## RQ3

| 역할 | 분석 | 값 | 추정 [구간] | n | 판정·상태 | 출처 |
|---|---|---|---|---|---|---|
| 민감도(군집 2014~2021, 결과 기간과 겹침) | 기획안 재현 분석 | 부록 C 상호작용 결합 Wald χ²(자유도 2) | 3.715 | 2,709 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(군집 2014~2021, 결과 기간과 겹침) | 기획안 재현 분석 | 부록 C 결합 Wald p | 0.156 | 118 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(군집 2014~2021, 결과 기간과 겹침) | 기획안 재현 분석 | 서울 전체 논조로 대체한 구·월 비율 | 0.9804 | — |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(군집 2014~2021, 결과 기간과 겹침) | 기획안 재현 분석 | 뉴스 논조 기울기, 유형1 | -12.24 [-27.43, 2.938] | 2,036 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(군집 2014~2021, 결과 기간과 겹침) | 기획안 재현 분석 | 뉴스 논조 기울기, 유형2 | -21.87 [-37.65, -6.078] | 343 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(군집 2014~2021, 결과 기간과 겹침) | 기획안 재현 분석 | 뉴스 논조 기울기, 유형3 | -5.698 [-13.33, 1.933] | 330 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(부록 C 측정·기한) | 기획안 재현 분석 | 결합 Wald p, lexicon 6개월 | 0.02765 | 3,158 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(부록 C 측정·기한) | 기획안 재현 분석 | 결합 Wald p, classifier 24개월 | 0.05601 | 2,757 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(부록 C 측정·기한) | 기획안 재현 분석 | 결합 Wald p, classifier 6개월 | 0.01948 | 3,215 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(부록 C 측정·기한) | 기획안 재현 분석 | 결합 Wald p, classifier_location 24개월 | 0.2053 | 2,757 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 민감도(부록 C 측정·기한) | 기획안 재현 분석 | 결합 Wald p, classifier_location 6개월 | 0.1591 | 3,215 |  | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 대표(기획안 3.3: 구 유형은 학습 구간으로만) | 기획안 재현 분석 | 군집 기간을 2019-11로 바꾼 결합 Wald p(11단계) | 0.4597 | 2,709 |  | `results/source/integrated-term-project/proposal-run-v1/11_rq3_segments/result.json` |
| 대표(기획안 3.3: 구 유형은 학습 구간으로만) | 기획안 재현 분석 | 11단계 결합 Wald χ² | 1.555 | — |  | `results/source/integrated-term-project/proposal-run-v1/11_rq3_segments/result.json` |
| 강건성 | 기획안 재현 분석 | 두 군집 배정에서 번호를 맞춘 뒤 유형이 달라진 구 수 | 7 | 25 |  | `results/source/integrated-term-project/select-v1/cluster_match/result.json` |
| 강건성 | 기획안 재현 분석 | 두 군집 배정의 ARI | 0.374 | — |  | `results/source/integrated-term-project/select-v1/cluster_match/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | H3 고가권(강남·서초·송파·용산) − 나머지 21구, 24개월 뒤 변동률(%p), 행 단위(구·월을 독립으로 셈, README 방식) | 2.494 [0.6971, 4.291] | — | 0.006667 | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | H3 고가권(강남·서초·송파·용산) − 나머지 21구, 24개월 뒤 변동률(%p), 월 단위 블록 부트스트랩(기준 값) | 2.494 [-2.165, 7.701] | 5 | 0.1913 | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | H3 군집 수(실루엣 최대) | 2 | — | 용산구 | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 폐기한 값 | 기획안 재현 분석 | 번호를 그대로 비교해 '유형이 달라진 구'로 셌던 수(쓰지 않음) | 16 | — |  | `results/source/integrated-term-project/select-v1/cluster_match/result.json` |
| 고친 계산 | 방향·사건연구 분석 | 방향·사건연구 분석의 구 군집 seed ARI 평균, k=3(기준 0.7) | 0.4841 | — |  | `projects/mskim-ongoing/poc/out/ds_supplement/cluster_k_selection.csv` |
| 고친 계산 | 방향·사건연구 분석 | 방향·사건연구 분석의 구 군집 seed ARI 평균, k=4(기준 0.7) | 0.5333 | — |  | `projects/mskim-ongoing/poc/out/ds_supplement/cluster_k_selection.csv` |
| 고친 계산 | 방향·사건연구 분석 | 방향·사건연구 분석의 구 군집 seed ARI 평균, k=5(기준 0.7) | 0.5145 | — |  | `projects/mskim-ongoing/poc/out/ds_supplement/cluster_k_selection.csv` |
| 고친 계산 | 방향·사건연구 분석 | 방향·사건연구 분석의 구 군집 seed ARI 평균, k=6(기준 0.7) | 0.5311 | — |  | `projects/mskim-ongoing/poc/out/ds_supplement/cluster_k_selection.csv` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 군집 × 논조 결합 p(6개월) | 0.002629 | 33 |  | `results/source/integrated-term-project/select-m-v1/14_gu24/result.json` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 군집 seed ARI(k=3, 기준 0.7) | 0.6031 | — |  | `results/source/integrated-term-project/select-m-v1/14_gu24/cluster_k.csv` |
| 대표 | 기획안 재현 분석 | 부록 C 군집을 만든 기간의 끝(시작은 패널 첫 달 2014-01) | — | — | 2021-12 | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 대표 | 기획안 재현 분석 | 부록 C RQ3 표본의 첫 기준월 | — | — | 2015-01 | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 대표 | 기획안 재현 분석 | 부록 C RQ3 표본의 마지막 기준월 | — | — | 2024-10 | `projects/integrated-term-project/public_artifacts/current/plan_tests.json` |
| 강건성 | 기획안 재현 분석 | 11단계 군집(학습 종료 2019-11) 10개 seed 평균 ARI | 0.8952 | — |  | `results/source/integrated-term-project/proposal-run-v1/07_clusters/result.json` |
| 강건성 | 기획안 재현 분석 | 11단계 군집 실루엣 | 0.2716 | — |  | `results/source/integrated-term-project/proposal-run-v1/07_clusters/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | H3 군집(k=2) 실루엣 | 0.419 | — |  | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |

## KPI

| 역할 | 분석 | 값 | 추정 [구간] | n | 판정·상태 | 출처 |
|---|---|---|---|---|---|---|
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, C1: 항상 매수 평균 순이득(%p) | 18.93 | 3,115 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, C1: 통념 − 항상 매수(%p) | -11.37 [-23.12, -1.885] | 3,115 | computed | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, C1: 경고 신호 − 항상 매수(%p) | -5.131 [-14.55, 1.934] | 3,115 | computed | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), all_2014-01_2024-10, C1: 항상 매수 평균 순이득(%p) | 19.21 | 3,055 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), all_2014-01_2024-10, C1: 통념 − 항상 매수(%p) | -11.86 [-23.2, -2.289] | 3,055 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), all_2014-01_2024-10, C1: 경고 신호 − 항상 매수(%p) | -5.987 [-15.27, 0.4371] | 3,055 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, S1: 항상 매수 평균 순이득(%p) | 16.89 | 3,115 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, S1: 통념 − 항상 매수(%p) | -9.664 [-21.41, 0.1146] | 3,115 | computed | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, S1: 경고 신호 − 항상 매수(%p) | -4.224 [-13.42, 3.15] | 3,115 | computed | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), all_2014-01_2024-10, S1: 항상 매수 평균 순이득(%p) | 17.17 | 3,055 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), all_2014-01_2024-10, S1: 통념 − 항상 매수(%p) | -10.17 [-21.53, -0.3701] | 3,055 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), all_2014-01_2024-10, S1: 경고 신호 − 항상 매수(%p) | -5.085 [-14.29, 1.839] | 3,055 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, S2: 항상 매수 평균 순이득(%p) | 19.63 | 3,115 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, S2: 통념 − 항상 매수(%p) | -11.86 [-23.61, -2.531] | 3,115 | computed | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, S2: 경고 신호 − 항상 매수(%p) | -5.389 [-14.91, 1.648] | 3,115 | computed | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), all_2014-01_2024-10, S2: 항상 매수 평균 순이득(%p) | 19.91 | 3,055 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), all_2014-01_2024-10, S2: 통념 − 항상 매수(%p) | -12.35 [-23.7, -2.846] | 3,055 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), all_2014-01_2024-10, S2: 경고 신호 − 항상 매수(%p) | -6.246 [-15.63, 0.1524] | 3,055 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), holdout_2022-01_2024-10, C1: 항상 매수 평균 순이득(%p) | 3.943 | 748 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), holdout_2022-01_2024-10, C1: 통념 − 항상 매수(%p) | -3.602 | 748 | insufficient_blocks | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), holdout_2022-01_2024-10, C1: 경고 신호 − 항상 매수(%p) | 1.963 | 748 | insufficient_blocks | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), holdout_2022-01_2024-10, C1: 항상 매수 평균 순이득(%p) | 4.134 | 719 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), holdout_2022-01_2024-10, C1: 통념 − 항상 매수(%p) | -4.072 | 719 | insufficient_blocks | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), holdout_2022-01_2024-10, C1: 경고 신호 − 항상 매수(%p) | 0.08478 | 719 | insufficient_blocks | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), holdout_2022-01_2024-10, S1: 항상 매수 평균 순이득(%p) | 1.151 | 748 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), holdout_2022-01_2024-10, S1: 통념 − 항상 매수(%p) | -0.8327 | 748 | insufficient_blocks | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), holdout_2022-01_2024-10, S1: 경고 신호 − 항상 매수(%p) | 3.256 | 748 | insufficient_blocks | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), holdout_2022-01_2024-10, S1: 항상 매수 평균 순이득(%p) | 1.343 | 719 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), holdout_2022-01_2024-10, S1: 통념 − 항상 매수(%p) | -1.311 | 719 | insufficient_blocks | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), holdout_2022-01_2024-10, S1: 경고 신호 − 항상 매수(%p) | 1.393 | 719 | insufficient_blocks | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), holdout_2022-01_2024-10, S2: 항상 매수 평균 순이득(%p) | 4.643 | 748 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), holdout_2022-01_2024-10, S2: 통념 − 항상 매수(%p) | -4.293 | 748 | insufficient_blocks | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), holdout_2022-01_2024-10, S2: 경고 신호 − 항상 매수(%p) | 1.659 | 748 | insufficient_blocks | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), holdout_2022-01_2024-10, S2: 항상 매수 평균 순이득(%p) | 4.834 | 719 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), holdout_2022-01_2024-10, S2: 통념 − 항상 매수(%p) | -4.764 | 719 | insufficient_blocks | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표 | 기획안 재현 분석 | 12c L=1(신호 한 달 앞), holdout_2022-01_2024-10, S2: 경고 신호 − 항상 매수(%p) | -0.2307 | 719 | insufficient_blocks | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 대표(기획안에서 미리 정한 KPI) | 기획안 재현 분석 | XGBoost +뉴스 매수 신호 정밀도(시험 2022-01~2024-10) | 0.623 | 748 |  | `results/source/integrated-term-project/proposal-run-v1/12_decision/result.json` |
| 대표(기획안에서 미리 정한 KPI) | 기획안 재현 분석 | XGBoost +뉴스 실현 평균 이득(%p) | 4.643 | 748 |  | `results/source/integrated-term-project/proposal-run-v1/12_decision/result.json` |
| 대표(기획안에서 미리 정한 KPI) | 기획안 재현 분석 | 통념 규칙 매수 신호 정밀도 | 0.8889 | 9 |  | `results/source/integrated-term-project/proposal-run-v1/12_decision/result.json` |
| 대표(기획안에서 미리 정한 KPI) | 기획안 재현 분석 | 모델 − 통념 실현 이득 차이(%p) | 4.293 | 1 | insufficient_blocks | `results/source/integrated-term-project/proposal-run-v1/12_decision/result.json` |
| 공동 대표 | 매수 손해 패턴 분석 | 2011년 매수: 전세보다 손해인 구·월 비율(%) | 92 | 150 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2012년 매수: 전세보다 손해인 구·월 비율(%) | 66.33 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2013년 매수: 전세보다 손해인 구·월 비율(%) | 20.33 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2014년 매수: 전세보다 손해인 구·월 비율(%) | 5.33 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2015년 매수: 전세보다 손해인 구·월 비율(%) | 1 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2016년 매수: 전세보다 손해인 구·월 비율(%) | 2.67 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2017년 매수: 전세보다 손해인 구·월 비율(%) | 0.33 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2018년 매수: 전세보다 손해인 구·월 비율(%) | 1.67 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2019년 매수: 전세보다 손해인 구·월 비율(%) | 1.67 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2020년 매수: 전세보다 손해인 구·월 비율(%) | 31.33 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2021년 매수: 전세보다 손해인 구·월 비율(%) | 79.33 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2022년 매수: 전세보다 손해인 구·월 비율(%) | 56 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2023년 매수: 전세보다 손해인 구·월 비율(%) | 41.67 | 300 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 2024년 매수: 전세보다 손해인 구·월 비율(%) | 26.67 | 225 |  | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv` |
| 고친 계산 | 매수 손해 패턴 분석 | H1 전세가율 높은 쪽 − 낮은 쪽, 24개월 뒤 변동률(%p), 행 단위(README 방식) 재실행 값 | — | — | 13.38 | `results/notebook02_executed/rerun_summary.json` |
| 고친 계산 | 매수 손해 패턴 분석 | H1 행 단위 95% 구간(재실행) | — | — | [12.1, 14.7] | `results/notebook02_executed/rerun_summary.json` |
| 고친 계산 | 매수 손해 패턴 분석 | H1 월 단위 블록 부트스트랩(기준 값) | 4.16 [-1.775, 11.25] | 5 | 0.02986 | `results/notebook02_executed/rerun_summary.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=2(신호 두 달 앞), all_2014-01_2024-10, C1: 통념 − 항상 매수(%p) | -11.78 [-22.83, -2.254] | 3,028 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=2(신호 두 달 앞), all_2014-01_2024-10, C1: 경고 신호 − 항상 매수(%p) | -5.781 [-14.64, 0.2724] | 3,028 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=2(신호 두 달 앞), all_2014-01_2024-10, S1: 통념 − 항상 매수(%p) | -10.1 [-21.14, -0.4279] | 3,028 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=2(신호 두 달 앞), all_2014-01_2024-10, S1: 경고 신호 − 항상 매수(%p) | -4.893 [-13.67, 1.616] | 3,028 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=2(신호 두 달 앞), all_2014-01_2024-10, S2: 통념 − 항상 매수(%p) | -12.28 [-23.33, -2.755] | 3,028 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=2(신호 두 달 앞), all_2014-01_2024-10, S2: 경고 신호 − 항상 매수(%p) | -6.035 [-14.95, -0.04641] | 3,028 | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12b(신호 = 같은 달 가격), all_2014-01_2024-10, C1: 항상 대기 − 항상 매수(%p) | -18.93 [-33.08, -6.457] | — | computed | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=1, all_2014-01_2024-10, C1: 항상 대기 − 항상 매수(%p) | -19.21 [-33.24, -6.368] | — | computed | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 2014-01~2024-10 매수 중 실제로 매수가 유리했던 비율(C1) | 0.8045 | 3,115 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=1 경고 0개인 구·월의 손해 비율(C1, all_2014-01_2024-10) | 0.06421 | 1,059 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12b 경고 0개인 구·월의 손해 비율(C1, all_2014-01_2024-10, 같은 달 신호) | 0.03825 | 1,072 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=1 경고 1개인 구·월의 손해 비율(C1, all_2014-01_2024-10) | 0.1669 | 863 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12b 경고 1개인 구·월의 손해 비율(C1, all_2014-01_2024-10, 같은 달 신호) | 0.16 | 894 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=1 경고 0개인 구·월의 손해 비율(C1, holdout_2022-01_2024-10) | 0.2273 | 198 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12b 경고 0개인 구·월의 손해 비율(C1, holdout_2022-01_2024-10, 같은 달 신호) | 0.1268 | 205 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12c L=1 경고 1개인 구·월의 손해 비율(C1, holdout_2022-01_2024-10) | 0.3553 | 197 |  | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json` |
| 고친 계산 | 기획안 재현 분석 | 12b 경고 1개인 구·월의 손해 비율(C1, holdout_2022-01_2024-10, 같은 달 신호) | 0.3073 | 218 |  | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=0, 그 분석의 원래 비용식: 항상 매수 평균 순이득(%p) | 15.99 | 3,125 |  | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=0, 그 분석의 원래 비용식: 통념(0.69) − 항상 매수(%p) | -7.274 [-16.5, 0.07275] | 3,125 | computed | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=0, 그 분석의 원래 비용식: 경고 신호 − 항상 매수(%p) | -3.724 [-12.29, 2.339] | 3,125 | computed | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=0, C1: 항상 매수 평균 순이득(%p) | 18.17 | 3,125 |  | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=0, C1: 통념(0.69) − 항상 매수(%p) | -9.01 [-18.08, -2.037] | 3,125 | computed | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=0, C1: 경고 신호 − 항상 매수(%p) | -4.709 [-13.34, 0.9977] | 3,125 | computed | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=1, 그 분석의 원래 비용식: 항상 매수 평균 순이득(%p) | 16.02 | 3,100 |  | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=1, 그 분석의 원래 비용식: 통념(0.69) − 항상 매수(%p) | -7.718 [-16.62, -0.7452] | 3,100 | computed | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=1, 그 분석의 원래 비용식: 경고 신호 − 항상 매수(%p) | -4.356 [-12.66, 1.13] | 3,100 | computed | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=1, C1: 항상 매수 평균 순이득(%p) | 18.22 | 3,100 |  | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=1, C1: 통념(0.69) − 항상 매수(%p) | -9.443 [-18.16, -2.748] | 3,100 | computed | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료, L=1, C1: 경고 신호 − 항상 매수(%p) | -5.347 [-13.71, -0.09917] | 3,100 | computed | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 자기자본 30%, 전세가율규칙: 평균 이득(만원) | 406.9 | 25 |  | `results/source/integrated-term-project/select-m-v1/14_gu24/decision.csv` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 자기자본 30%, 항상전세: 평균 이득(만원) | 0 | 0 |  | `results/source/integrated-term-project/select-m-v1/14_gu24/decision.csv` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 자기자본 30%, 항상매수: 평균 이득(만원) | 5,428 | 821 |  | `results/source/integrated-term-project/select-m-v1/14_gu24/decision.csv` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 자기자본 30%, 정형: 평균 이득(만원) | 5,401 | 819 |  | `results/source/integrated-term-project/select-m-v1/14_gu24/decision.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 전체 2011.07~2024.09, 항상 매수: 전세보다 손해인 구·월 비율(%) | 28.2 | 3,975 |  | `projects/apt-price-direction/outputs/loss_pattern/rule_comparison.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 체크리스트(나무): 매수 권고 중 손해(%) | 53.36 | 1,425 |  | `projects/apt-price-direction/outputs/loss_pattern/rule_comparison.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 항상 매수: 매수 권고 중 손해(%) | 48.07 | 1,425 |  | `projects/apt-price-direction/outputs/loss_pattern/rule_comparison.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 의사결정나무(2011–17 학습)의 '손해' 가지: 기준금리 > x, 전세가율 ≤ y | — | — | 2.62, 0.63 | `projects/apt-price-direction/outputs/loss_pattern/tree_rules.txt` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.0%p, 체크리스트(나무): 매수 권고 중 손해(%) | 55.68 | — |  | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.0%p, 항상 매수: 매수 권고 중 손해(%) | 46.6 | — |  | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.0%p, 체크리스트(나무): 전체 평균 순이득(%p) | 1.83 | — | 58.74 | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.0%p, 항상 매수: 전체 평균 순이득(%p) | 4.01 | — | 100 | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.0%p, 통념: 전체 평균 순이득(%p) | 1.88 | — | 5.89 | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.5%p, 체크리스트(나무): 매수 권고 중 손해(%) | 53.36 | — |  | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.5%p, 항상 매수: 매수 권고 중 손해(%) | 48.07 | — |  | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.5%p, 체크리스트(나무): 전체 평균 순이득(%p) | 2.26 | — | 63.65 | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.5%p, 항상 매수: 전체 평균 순이득(%p) | 3.56 | — | 100 | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 1.5%p, 통념: 전체 평균 순이득(%p) | 1.87 | — | 5.89 | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 2.5%p, 체크리스트(나무): 매수 권고 중 손해(%) | 54.8 | — |  | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 2.5%p, 항상 매수: 매수 권고 중 손해(%) | 50.25 | — |  | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 2.5%p, 체크리스트(나무): 전체 평균 순이득(%p) | 1.7 | — | 63.65 | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 2.5%p, 항상 매수: 전체 평균 순이득(%p) | 2.64 | — | 100 | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 공동 대표 | 매수 손해 패턴 분석 | 검증 2020.01~2024.09, 가산금리 2.5%p, 통념: 전체 평균 순이득(%p) | 1.84 | — | 5.89 | `projects/apt-price-direction/outputs/loss_pattern/sensitivity.csv` |
| 참고 | 기획안 재현 분석 | 실현 하락 구간의 MAE ÷ 전체 MAE, 과거 평균 baseline | 1.782 | 204 | 1.5배 초과: 범위로만 제시 | `results/source/integrated-term-project/proposal-run-v1/11_rq3_segments/result.json` |
| 참고 | 기획안 재현 분석 | 실현 하락 구간의 MAE ÷ 전체 MAE, 직전 변동률 지속 baseline | 1.578 | 204 | 1.5배 초과: 범위로만 제시 | `results/source/integrated-term-project/proposal-run-v1/11_rq3_segments/result.json` |
| 참고 | 기획안 재현 분석 | 실현 하락 구간의 MAE ÷ 전체 MAE, 선형회귀 B1 | 1.139 | 204 | 기준 이내 | `results/source/integrated-term-project/proposal-run-v1/11_rq3_segments/result.json` |
| 참고 | 기획안 재현 분석 | 실현 하락 구간의 MAE ÷ 전체 MAE, 랜덤포레스트 B1 | 1.187 | 204 | 기준 이내 | `results/source/integrated-term-project/proposal-run-v1/11_rq3_segments/result.json` |
| 참고 | 기획안 재현 분석 | 실현 하락 구간의 MAE ÷ 전체 MAE, XGBoost B1 | 1.251 | 204 | 기준 이내 | `results/source/integrated-term-project/proposal-run-v1/11_rq3_segments/result.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 그 분석의 자료로 본 규칙의 통념 임계(전세가율) | 0.69 | — |  | `results/source/integrated-term-project/select-v1/b_own_data/result.json` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 통념 규칙 임계(학습 기간 전세가율 중앙값, %) | 71.98 | — |  | `results/source/integrated-term-project/select-m-v1/14_gu24/decision.csv` |
| 고친 계산 | 방향·사건연구 분석 | 14_gu24 시험 기간 전세가율 평균(%) | 53.77 | 821 |  | `results/source/integrated-term-project/select-m-v1/14_gu24/test_quality.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1: 통념(임계 갱신) − 항상 매수(%p) | -11.25 [-24.47, -1.811] | 5 | 0을 벗어남 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1: 통념(임계 고정) − 항상 매수(%p) | -11.86 [-23.2, -2.289] | 5 | 0을 벗어남 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, S1: 통념(임계 갱신) − 항상 매수(%p) | -9.926 [-22.79, -0.2728] | 5 | 0을 벗어남 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, S1: 통념(임계 고정) − 항상 매수(%p) | -10.17 [-21.53, -0.3701] | 5 | 0을 벗어남 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, S2: 통념(임계 갱신) − 항상 매수(%p) | -11.63 [-24.99, -2.217] | 5 | 0을 벗어남 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, S2: 통념(임계 고정) − 항상 매수(%p) | -12.35 [-23.7, -2.846] | 5 | 0을 벗어남 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1: 통념(임계 갱신) − 항상 매수(%p) | -1.447 | 1 | 구간 없음 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1: 통념(임계 고정) − 항상 매수(%p) | -4.072 | 1 | 구간 없음 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, S1: 통념(임계 갱신) − 항상 매수(%p) | 0.1132 | 1 | 구간 없음 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, S1: 통념(임계 고정) − 항상 매수(%p) | -1.311 | 1 | 구간 없음 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, S2: 통념(임계 갱신) − 항상 매수(%p) | -1.801 | 1 | 구간 없음 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, S2: 통념(임계 고정) − 항상 매수(%p) | -4.764 | 1 | 구간 없음 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1, 항상 매수: 평균 순이득(%p) | 19.21 | 3,055 |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1, 항상 매수: 매수 비율(전체 / 2022~2024년) | 1 | — | 1 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1, 항상 매수: 매수 중 손해 비율 | 0.1925 | — |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1, 통념(임계 갱신): 평균 순이득(%p) | 7.964 | 3,055 |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1, 통념(임계 갱신): 매수 비율(전체 / 2022~2024년) | 0.4573 | — | 0.5013 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1, 통념(임계 갱신): 매수 중 손해 비율 | 0.1138 | — |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1, 통념(임계 고정): 평균 순이득(%p) | 7.357 | 3,055 |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1, 통념(임계 고정): 매수 비율(전체 / 2022~2024년) | 0.2943 | — | 0.01312 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d all_2014-01_2024-10, C1, 통념(임계 고정): 매수 중 손해 비율 | 0.01557 | — |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1, 항상 매수: 평균 순이득(%p) | 4.134 | 719 |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1, 항상 매수: 매수 비율(전체 / 2022~2024년) | 1 | — | 1 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1, 항상 매수: 매수 중 손해 비율 | 0.3908 | — |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1, 통념(임계 갱신): 평균 순이득(%p) | 2.686 | 719 |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1, 통념(임계 갱신): 매수 비율(전체 / 2022~2024년) | 0.4951 | — | 0.4951 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1, 통념(임계 갱신): 매수 중 손해 비율 | 0.3202 | — |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1, 통념(임계 고정): 평균 순이득(%p) | 0.06158 | 719 |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1, 통념(임계 고정): 매수 비율(전체 / 2022~2024년) | 0.01113 | — | 0.01113 | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d holdout_2022-01_2024-10, C1, 통념(임계 고정): 매수 중 손해 비율 | 0.375 | — |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/rules_updating.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d 고정 임계(학습 기간 전세가율 중앙값) | 0.7382 | — |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/result.json` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d 갱신 임계의 2022~2024년 평균 | 0.5393 | — |  | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/result.json` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12d 갱신 임계의 창 길이(개월) | 36 | — | True | `results/source/integrated-term-project/select-v2/12d_rule_updating_threshold/result.json` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 항상 매수: 평균 자기자본 수익률(%) | 64.05 | 3,055 | 1 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 항상 매수: 매수 중 손해 확률 | 0.1925 | — | 0.1925 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 항상 매수: 매수분 하위 10% 순이득(%p) | -10.16 | — | -33.88 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 항상 매수: 전체 구·월 하위 10% 순이득(%p) | -10.16 | — | -33.88 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 항상 대기: 평균 자기자본 수익률(%) | 0 | 3,055 | 0 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 항상 대기: − 항상 매수, 자기자본 수익률(%p) | -64.05 [-110.8, -21.23] | — | computed | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 고정): 평균 자기자본 수익률(%) | 24.52 | 3,055 | 0.2943 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 고정): 매수 중 손해 확률 | 0.01557 | — | 0.004583 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 고정): 매수분 하위 10% 순이득(%p) | 8.764 | — | 29.21 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 고정): 전체 구·월 하위 10% 순이득(%p) | 0 | — | 0 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 고정): − 항상 매수, 자기자본 수익률(%p) | -39.53 [-77.32, -7.631] | — | computed | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 갱신): 평균 자기자본 수익률(%) | 26.55 | 3,055 | 0.4573 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 갱신): 매수 중 손해 확률 | 0.1138 | — | 0.05205 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 갱신): 매수분 하위 10% 순이득(%p) | -1.349 | — | -4.496 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 갱신): 전체 구·월 하위 10% 순이득(%p) | 0 | — | 0 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 통념(임계 갱신): − 항상 매수, 자기자본 수익률(%p) | -37.5 [-81.56, -6.037] | — | computed | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 경고 규칙: 평균 자기자본 수익률(%) | 44.09 | 3,055 | 0.6291 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 경고 규칙: 매수 중 손해 확률 | 0.1103 | — | 0.06939 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 경고 규칙: 매수분 하위 10% 순이득(%p) | -1.247 | — | -4.157 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 경고 규칙: 전체 구·월 하위 10% 순이득(%p) | 0 | — | 0 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, all_2014-01_2024-10, 경고 규칙: − 항상 매수, 자기자본 수익률(%p) | -19.96 [-50.91, 1.457] | — | computed | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 항상 매수: 평균 자기자본 수익률(%) | 13.78 | 719 | 1 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 항상 매수: 매수 중 손해 확률 | 0.3908 | — | 0.3908 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 항상 매수: 매수분 하위 10% 순이득(%p) | -16.2 | — | -54.01 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 항상 매수: 전체 구·월 하위 10% 순이득(%p) | -16.2 | — | -54.01 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 항상 대기: 평균 자기자본 수익률(%) | 0 | 719 | 0 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 항상 대기: − 항상 매수, 자기자본 수익률(%p) | -13.78 | — | insufficient_blocks | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 고정): 평균 자기자본 수익률(%) | 0.2053 | 719 | 0.01113 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 고정): 매수 중 손해 확률 | 0.375 | — | 0.004172 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 고정): 매수분 하위 10% 순이득(%p) | -11.1 | — | -36.98 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 고정): 전체 구·월 하위 10% 순이득(%p) | 0 | — | 0 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 고정): − 항상 매수, 자기자본 수익률(%p) | -13.57 | — | insufficient_blocks | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 갱신): 평균 자기자본 수익률(%) | 8.955 | 719 | 0.4951 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 갱신): 매수 중 손해 확률 | 0.3202 | — | 0.1586 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 갱신): 매수분 하위 10% 순이득(%p) | -12.97 | — | -43.23 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 갱신): 전체 구·월 하위 10% 순이득(%p) | -5.094 | — | -16.98 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 통념(임계 갱신): − 항상 매수, 자기자본 수익률(%p) | -4.824 | — | insufficient_blocks | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 경고 규칙: 평균 자기자본 수익률(%) | 14.06 | 719 | 0.5494 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 경고 규칙: 매수 중 손해 확률 | 0.2911 | — | 0.1599 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 경고 규칙: 매수분 하위 10% 순이득(%p) | -10.3 | — | -34.33 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 경고 규칙: 전체 구·월 하위 10% 순이득(%p) | -5.113 | — | -17.04 | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 10) | 기획안 재현 분석 | 12e 자기자본 30%, holdout_2022-01_2024-10, 경고 규칙: − 항상 매수, 자기자본 수익률(%p) | 0.2826 | — | insufficient_blocks | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, C1: 통념(임계 고정) − 항상 매수(%p) | -9.549 [-20.51, -3.009] | 6 | 0을 벗어남 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, C1: 통념(임계 갱신) − 항상 매수(%p) | -9.315 [-21.54, -1.651] | 6 | 0을 벗어남 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, C1: 경고 규칙 − 항상 매수(%p) | -4.687 [-13.01, 0.4769] | 6 | 0 포함 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, C1: 항상 대기 − 항상 매수(%p) | -15.49 [-29.13, -6.013] | 6 | 0을 벗어남 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, S1: 통념(임계 고정) − 항상 매수(%p) | -7.962 [-18.99, -1.1] | 6 | 0을 벗어남 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, S1: 통념(임계 갱신) − 항상 매수(%p) | -8.157 [-19.92, -0.4562] | 6 | 0을 벗어남 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, S1: 경고 규칙 − 항상 매수(%p) | -3.956 [-11.95, 1.493] | 6 | 0 포함 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, S1: 항상 대기 − 항상 매수(%p) | -13.61 [-27.32, -3.829] | 6 | 0을 벗어남 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, S2: 통념(임계 고정) − 항상 매수(%p) | -10.08 [-21.07, -3.548] | 6 | 0을 벗어남 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, S2: 통념(임계 갱신) − 항상 매수(%p) | -9.654 [-21.99, -1.998] | 6 | 0을 벗어남 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, S2: 경고 규칙 − 항상 매수(%p) | -4.9 [-13.28, 0.2597] | 6 | 0 포함 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, S2: 항상 대기 − 항상 매수(%p) | -16.19 [-29.83, -6.713] | 6 | 0을 벗어남 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, C1, 항상 매수: 평균 순이득(%p) | 15.49 | 3,826 | 1 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, C1, 통념(임계 고정): 평균 순이득(%p) | 5.94 | 3,826 | 0.2446 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, C1, 통념(임계 갱신): 평균 순이득(%p) | 7.169 | 3,676 | 0.5161 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011-07~2024-10, C1, 경고 규칙: 평균 순이득(%p) | 10.8 | 3,826 | 0.6963 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/rules_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 표본: 행 수 / 매수월 수 | 3,826 | 160 | 2011-07 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/result.json` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 갱신 규칙에서 뺀 달 수(창 12개월 미만) | 6 | 150 | 2012-01 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/result.json` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 항상 매수: 평균 자기자본 수익률(%) | 51.63 | 3,826 |  | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 항상 매수: 매수 중 손해 확률 | 0.2444 | — | 0.2444 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 항상 매수: 매수분 하위 10% 순이득(%p) | -10.83 | — | -36.09 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 통념(임계 고정): 평균 자기자본 수익률(%) | 19.8 | 3,826 |  | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 통념(임계 고정): 매수 중 손해 확률 | 0.02457 | — | 0.006012 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 통념(임계 고정): 매수분 하위 10% 순이득(%p) | 7.957 | — | 26.52 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 통념(임계 고정): − 항상 매수, 자기자본 수익률(%p) | -31.83 [-68.38, -10.03] | — | computed | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 통념(임계 갱신): 평균 자기자본 수익률(%) | 23.9 | 3,676 |  | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 통념(임계 갱신): 매수 중 손해 확률 | 0.1597 | — | 0.08243 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 통념(임계 갱신): 매수분 하위 10% 순이득(%p) | -3.815 | — | -12.72 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 통념(임계 갱신): − 항상 매수, 자기자본 수익률(%p) | -31.05 [-71.81, -5.502] | — | computed | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 경고 규칙: 평균 자기자본 수익률(%) | 36.01 | 3,826 |  | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 경고 규칙: 매수 중 손해 확률 | 0.2005 | — | 0.1396 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 경고 규칙: 매수분 하위 10% 순이득(%p) | -6.777 | — | -22.59 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 경고 규칙: − 항상 매수, 자기자본 수익률(%p) | -15.62 [-43.35, 1.59] | — | computed | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 항상 대기: 평균 자기자본 수익률(%) | 0 | 3,826 |  | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 자기자본 30%, C1, 항상 대기: − 항상 매수, 자기자본 수익률(%p) | -51.63 [-97.11, -20.04] | — | computed | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/equity_from_2011.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2011년 매수: 손해 비율(공통 비용 C1) | 0.9267 | 150 | 0.9467 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2012년 매수: 손해 비율(공통 비용 C1) | 0.5709 | 296 | 0.6385 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2013년 매수: 손해 비율(공통 비용 C1) | 0.12 | 300 | 0.1633 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2014년 매수: 손해 비율(공통 비용 C1) | 0.03667 | 300 | 0.04333 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2015년 매수: 손해 비율(공통 비용 C1) | 0.006667 | 300 | 0.01 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2016년 매수: 손해 비율(공통 비용 C1) | 0.0202 | 297 | 0.02694 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2017년 매수: 손해 비율(공통 비용 C1) | 0.0101 | 297 | 0.0101 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2018년 매수: 손해 비율(공통 비용 C1) | 0.02703 | 296 | 0.03041 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2019년 매수: 손해 비율(공통 비용 C1) | 0.01031 | 291 | 0.02749 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2020년 매수: 손해 비율(공통 비용 C1) | 0.1789 | 246 | 0.2276 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2021년 매수: 손해 비율(공통 비용 C1) | 0.7595 | 291 | 0.8076 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2022년 매수: 손해 비율(공통 비용 C1) | 0.6578 | 225 | 0.7156 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2023년 매수: 손해 비율(공통 비용 C1) | 0.3253 | 289 | 0.3737 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 11) | 기획안 재현 분석 | 12f 2024년 매수: 손해 비율(공통 비용 C1) | 0.2056 | 248 | 0.2702 | `results/source/integrated-term-project/select-v3/12f_rules_from_2011/loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 고정) − 항상 매수: Ibragimov–Müller 구간 q=4(%p) | -11.86 [-22.52, -1.164] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 고정) − 항상 매수: Ibragimov–Müller 구간 q=5(%p) | -11.86 [-30.62, 7.488] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 고정) − 항상 매수: Ibragimov–Müller 구간 q=6(%p) | -11.86 [-24.2, 0.9767] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 고정) − 항상 매수: 이동 블록 12개월 구간(%p) | -11.86 [-20.68, -3.751] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 고정) − 항상 매수: 이동 블록 24개월 구간(%p) | -11.86 [-23.2, -2.289] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 고정) − 항상 매수: 이동 블록 36개월 구간(%p) | -11.86 [-24.34, -2.898] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 갱신) − 항상 매수: Ibragimov–Müller 구간 q=4(%p) | -11.25 [-27.49, 5.094] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 갱신) − 항상 매수: Ibragimov–Müller 구간 q=5(%p) | -11.25 [-31.22, 9.354] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 갱신) − 항상 매수: Ibragimov–Müller 구간 q=6(%p) | -11.25 [-24.92, 2.95] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 갱신) − 항상 매수: 이동 블록 12개월 구간(%p) | -11.25 [-21.12, -3.438] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 갱신) − 항상 매수: 이동 블록 24개월 구간(%p) | -11.25 [-24.47, -1.811] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 통념(임계 갱신) − 항상 매수: 이동 블록 36개월 구간(%p) | -11.25 [-25.86, -2.547] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 경고 규칙 − 항상 매수: Ibragimov–Müller 구간 q=4(%p) | -5.987 [-18.48, 6.674] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 경고 규칙 − 항상 매수: Ibragimov–Müller 구간 q=5(%p) | -5.987 [-18.3, 6.755] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 경고 규칙 − 항상 매수: Ibragimov–Müller 구간 q=6(%p) | -5.987 [-16.07, 4.697] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 경고 규칙 − 항상 매수: 이동 블록 12개월 구간(%p) | -5.987 [-12.71, -0.6696] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 경고 규칙 − 항상 매수: 이동 블록 24개월 구간(%p) | -5.987 [-15.27, 0.4371] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 경고 규칙 − 항상 매수: 이동 블록 36개월 구간(%p) | -5.987 [-16.22, 0.3662] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 항상 대기 − 항상 매수: Ibragimov–Müller 구간 q=4(%p) | -19.21 [-39.08, 1.334] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 항상 대기 − 항상 매수: Ibragimov–Müller 구간 q=5(%p) | -19.21 [-42.01, 4.816] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 항상 대기 − 항상 매수: Ibragimov–Müller 구간 q=6(%p) | -19.21 [-35.05, -1.984] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 항상 대기 − 항상 매수: 이동 블록 12개월 구간(%p) | -19.21 [-29.6, -9.217] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 항상 대기 − 항상 매수: 이동 블록 24개월 구간(%p) | -19.21 [-33.24, -6.368] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12c 항상 대기 − 항상 매수: 이동 블록 36개월 구간(%p) | -19.21 [-34.92, -6.871] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 고정) − 항상 매수: Ibragimov–Müller 구간 q=4(%p) | -9.549 [-27.2, 7.898] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 고정) − 항상 매수: Ibragimov–Müller 구간 q=5(%p) | -9.549 [-19.15, -0.04402] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 고정) − 항상 매수: Ibragimov–Müller 구간 q=6(%p) | -9.549 [-23.91, 5.316] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 고정) − 항상 매수: 이동 블록 12개월 구간(%p) | -9.549 [-17.51, -3.754] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 고정) − 항상 매수: 이동 블록 24개월 구간(%p) | -9.549 [-20.51, -3.009] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 고정) − 항상 매수: 이동 블록 36개월 구간(%p) | -9.549 [-20.54, -3.75] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 갱신) − 항상 매수: Ibragimov–Müller 구간 q=4(%p) | -9.315 [-28.08, 9.236] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 갱신) − 항상 매수: Ibragimov–Müller 구간 q=5(%p) | -9.315 [-23.27, 4.907] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 갱신) − 항상 매수: Ibragimov–Müller 구간 q=6(%p) | -9.315 [-25.12, 6.922] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 갱신) − 항상 매수: 이동 블록 12개월 구간(%p) | -9.315 [-17.72, -2.987] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 갱신) − 항상 매수: 이동 블록 24개월 구간(%p) | -9.315 [-21.54, -1.651] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 통념(임계 갱신) − 항상 매수: 이동 블록 36개월 구간(%p) | -9.315 [-22.44, -2.046] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 경고 규칙 − 항상 매수: Ibragimov–Müller 구간 q=4(%p) | -4.687 [-16.81, 7.356] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 경고 규칙 − 항상 매수: Ibragimov–Müller 구간 q=5(%p) | -4.687 [-13.82, 4.532] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 경고 규칙 − 항상 매수: Ibragimov–Müller 구간 q=6(%p) | -4.687 [-13.87, 4.881] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 경고 규칙 − 항상 매수: 이동 블록 12개월 구간(%p) | -4.687 [-10.76, -0.3733] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 경고 규칙 − 항상 매수: 이동 블록 24개월 구간(%p) | -4.687 [-13.01, 0.4769] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 경고 규칙 − 항상 매수: 이동 블록 36개월 구간(%p) | -4.687 [-13.5, 0.3596] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 항상 대기 − 항상 매수: Ibragimov–Müller 구간 q=4(%p) | -15.49 [-39.02, 8.083] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 항상 대기 − 항상 매수: Ibragimov–Müller 구간 q=5(%p) | -15.49 [-32.28, 1.571] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 항상 대기 − 항상 매수: Ibragimov–Müller 구간 q=6(%p) | -15.49 [-34.01, 4.026] | — | computed | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 항상 대기 − 항상 매수: 이동 블록 12개월 구간(%p) | -15.49 [-25.39, -7.578] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 항상 대기 − 항상 매수: 이동 블록 24개월 구간(%p) | -15.49 [-29.13, -6.013] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 06q·12j 12f(2011-07~) 항상 대기 − 항상 매수: 이동 블록 36개월 구간(%p) | -15.49 [-31.09, -7.037] | — |  | `results/source/integrated-term-project/select-v4/06q_12j_few_block_intervals/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12c 2014-02~2024-10, 통념(임계 고정): 규칙의 실제 평균 순이득(%p) | 7.357 | — | 5.654 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12c 2014-02~2024-10, 통념(임계 고정): 매수 달 − 대기 달 평균 순이득 차(%p), IM q=5 | 8.199 [-9.113, 17.87] | — | 0.2943 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12c 2014-02~2024-10, 통념(임계 갱신): 규칙의 실제 평균 순이득(%p) | 7.964 | — | 8.787 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12c 2014-02~2024-10, 통념(임계 갱신): 매수 달 − 대기 달 평균 순이득 차(%p), IM q=5 | -3.315 [-9.162, 11.95] | — | 0.4573 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12c 2014-02~2024-10, 경고 규칙: 규칙의 실제 평균 순이득(%p) | 13.23 | — | 12.09 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12c 2014-02~2024-10, 경고 규칙: 매수 달 − 대기 달 평균 순이득 차(%p), IM q=5 | 4.883 [-2.363, 5.21] | — | 0.6291 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12f 2011-07~2024-10, 통념(임계 고정): 규칙의 실제 평균 순이득(%p) | 5.94 | — | 3.789 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12f 2011-07~2024-10, 통념(임계 고정): 매수 달 − 대기 달 평균 순이득 차(%p), IM q=5 | 11.64 [-8.659, 20.29] | — | 0.2446 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12f 2011-07~2024-10, 통념(임계 갱신): 규칙의 실제 평균 순이득(%p) | 7.169 | — | 8.507 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12f 2011-07~2024-10, 통념(임계 갱신): 매수 달 − 대기 달 평균 순이득 차(%p), IM q=5 | -5.356 [-6.514, 5.531] | — | 0.5161 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12f 2011-07~2024-10, 경고 규칙: 규칙의 실제 평균 순이득(%p) | 10.8 | — | 10.78 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12k 12f 2011-07~2024-10, 경고 규칙: 매수 달 − 대기 달 평균 순이득 차(%p), IM q=5 | 0.07993 [-7.947, 17.27] | — | 0.6963 | `results/source/integrated-term-project/select-v4/12k_random_abstention/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12i 2014-02~2024-10, 항상 매수: 평균 후회(%p) | 2.204 | 3,055 | 10.16 | `results/source/integrated-term-project/select-v4/12i_symmetric_regret/symmetric_regret.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12i 2014-02~2024-10, 통념(임계 갱신): 평균 후회(%p) | 13.45 | 3,055 | 44.62 | `results/source/integrated-term-project/select-v4/12i_symmetric_regret/symmetric_regret.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12i 2014-02~2024-10, 경고 규칙: 평균 후회(%p) | 8.191 | 3,055 | 33.76 | `results/source/integrated-term-project/select-v4/12i_symmetric_regret/symmetric_regret.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12i 2014-02~2024-10, 항상 대기: 평균 후회(%p) | 21.42 | 3,055 | 48.76 | `results/source/integrated-term-project/select-v4/12i_symmetric_regret/symmetric_regret.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12i 2011-07~2024-10, 항상 매수: 평균 후회(%p) | 2.514 | 3,826 | 10.83 | `results/source/integrated-term-project/select-v4/12i_symmetric_regret/symmetric_regret.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12i 2011-07~2024-10, 경고 규칙: 평균 후회(%p) | 7.201 | 3,826 | 28.23 | `results/source/integrated-term-project/select-v4/12i_symmetric_regret/symmetric_regret.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12i 2011-07~2024-10, 항상 대기: 평균 후회(%p) | 18 | 3,826 | 44.94 | `results/source/integrated-term-project/select-v4/12i_symmetric_regret/symmetric_regret.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12i 2012-01~2024-10(갱신 임계 평가 달), 항상 매수: 평균 후회(%p) | 2.232 | 3,676 | 9.674 | `results/source/integrated-term-project/select-v4/12i_symmetric_regret/symmetric_regret.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12i 2012-01~2024-10(갱신 임계 평가 달), 통념(임계 갱신): 평균 후회(%p) | 11.55 | 3,676 | 41.24 | `results/source/integrated-term-project/select-v4/12i_symmetric_regret/symmetric_regret.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12g 자기자본 비율 0.3, 항상 매수: 평균 자기자본 수익률(%) | 64.05 | — | -33.88 | `results/source/integrated-term-project/select-v4/12g_equity_share/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12g 자기자본 비율 0.4, 항상 매수: 평균 자기자본 수익률(%) | 48.04 | — | -25.41 | `results/source/integrated-term-project/select-v4/12g_equity_share/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12g 자기자본 비율 0.5, 항상 매수: 평균 자기자본 수익률(%) | 38.43 | — | -20.33 | `results/source/integrated-term-project/select-v4/12g_equity_share/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12g 자기자본 비율 0.6, 항상 매수: 평균 자기자본 수익률(%) | 32.02 | — | -16.94 | `results/source/integrated-term-project/select-v4/12g_equity_share/result.json` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가(지금과 같음): 통념(임계 고정) − 항상 매수(%p) | -11.86 [-23.2, -2.289] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가(지금과 같음): 통념(임계 갱신) − 항상 매수(%p) | -11.25 [-24.47, -1.811] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가(지금과 같음): 경고 규칙 − 항상 매수(%p) | -5.987 [-15.27, 0.4371] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가(지금과 같음): 항상 매수 평균 순이득(%p) | 19.21 | 3,055 | 0.1925 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나(실현 기준금리 평균): 통념(임계 고정) − 항상 매수(%p) | -11.78 [-23.3, -1.674] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나(실현 기준금리 평균): 통념(임계 갱신) − 항상 매수(%p) | -11.15 [-24.48, -1.327] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나(실현 기준금리 평균): 경고 규칙 − 항상 매수(%p) | -5.868 [-15.31, 0.8743] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나(실현 기준금리 평균): 항상 매수 평균 순이득(%p) | 19.15 | 3,055 | 0.1954 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1(전세 대출 금리 −1%p): 통념(임계 고정) − 항상 매수(%p) | -11.47 [-22.77, -1.918] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1(전세 대출 금리 −1%p): 통념(임계 갱신) − 항상 매수(%p) | -10.96 [-24.02, -1.555] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1(전세 대출 금리 −1%p): 경고 규칙 − 항상 매수(%p) | -5.783 [-14.99, 0.6295] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1(전세 대출 금리 −1%p): 항상 매수 평균 순이득(%p) | 18.53 | 3,055 | 0.198 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2(전세 대출 금리 −2%p): 통념(임계 고정) − 항상 매수(%p) | -11.07 [-22.37, -1.548] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2(전세 대출 금리 −2%p): 통념(임계 갱신) − 항상 매수(%p) | -10.66 [-23.57, -1.3] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2(전세 대출 금리 −2%p): 경고 규칙 − 항상 매수(%p) | -5.58 [-14.66, 0.8435] | 3,055 |  | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2(전세 대출 금리 −2%p): 항상 매수 평균 순이득(%p) | 17.85 | 3,055 | 0.2016 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2014년 매수: 항상 매수 중 손해 비율 | 0.02909 | 275 | 2.925 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2015년 매수: 항상 매수 중 손해 비율 | 0.006667 | 300 | 2.197 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2016년 매수: 항상 매수 중 손해 비율 | 0.0202 | 297 | 1.953 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2017년 매수: 항상 매수 중 손해 비율 | 0.0101 | 297 | 2.068 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2018년 매수: 항상 매수 중 손해 비율 | 0.02703 | 296 | 2.569 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2019년 매수: 항상 매수 중 손해 비율 | 0.01031 | 291 | 3.094 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2020년 매수: 항상 매수 중 손해 비율 | 0.1789 | 246 | 2.546 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2021년 매수: 항상 매수 중 손해 비율 | 0.7595 | 291 | 2.774 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2022년 매수: 항상 매수 중 손해 비율 | 0.6578 | 225 | 4.054 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2023년 매수: 항상 매수 중 손해 비율 | 0.3253 | 289 | 5.492 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_가, 2024년 매수: 항상 매수 중 손해 비율 | 0.2056 | 248 | 5.226 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2014년 매수: 항상 매수 중 손해 비율 | 0.02909 | 275 | 2.582 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2015년 매수: 항상 매수 중 손해 비율 | 0.006667 | 300 | 2.068 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2016년 매수: 항상 매수 중 손해 비율 | 0.0202 | 297 | 1.95 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2017년 매수: 항상 매수 중 손해 비율 | 0.0101 | 297 | 2.176 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2018년 매수: 항상 매수 중 손해 비율 | 0.02703 | 296 | 2.478 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2019년 매수: 항상 매수 중 손해 비율 | 0.01031 | 291 | 2.535 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2020년 매수: 항상 매수 중 손해 비율 | 0.187 | 246 | 2.706 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2021년 매수: 항상 매수 중 손해 비율 | 0.7801 | 291 | 4.145 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2022년 매수: 항상 매수 중 손해 비율 | 0.6844 | 225 | 5.225 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2023년 매수: 항상 매수 중 손해 비율 | 0.3218 | 289 | 5.264 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_나, 2024년 매수: 항상 매수 중 손해 비율 | 0.1895 | 248 | 4.63 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2014년 매수: 항상 매수 중 손해 비율 | 0.03636 | 275 | 3.743 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2015년 매수: 항상 매수 중 손해 비율 | 0.01 | 300 | 3.123 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2016년 매수: 항상 매수 중 손해 비율 | 0.02357 | 297 | 2.913 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2017년 매수: 항상 매수 중 손해 비율 | 0.0101 | 297 | 2.979 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2018년 매수: 항상 매수 중 손해 비율 | 0.02703 | 296 | 3.354 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2019년 매수: 항상 매수 중 손해 비율 | 0.01031 | 291 | 3.709 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2020년 매수: 항상 매수 중 손해 비율 | 0.187 | 246 | 3.092 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2021년 매수: 항상 매수 중 손해 비율 | 0.7629 | 291 | 3.207 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2022년 매수: 항상 매수 중 손해 비율 | 0.6711 | 225 | 4.489 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2023년 매수: 항상 매수 중 손해 비율 | 0.3391 | 289 | 5.934 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_1, 2024년 매수: 항상 매수 중 손해 비율 | 0.2177 | 248 | 5.716 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2014년 매수: 항상 매수 중 손해 비율 | 0.03636 | 275 | 4.561 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2015년 매수: 항상 매수 중 손해 비율 | 0.01333 | 300 | 4.05 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2016년 매수: 항상 매수 중 손해 비율 | 0.02357 | 297 | 3.874 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2017년 매수: 항상 매수 중 손해 비율 | 0.01347 | 297 | 3.89 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2018년 매수: 항상 매수 중 손해 비율 | 0.02703 | 296 | 4.138 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2019년 매수: 항상 매수 중 손해 비율 | 0.01375 | 291 | 4.325 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2020년 매수: 항상 매수 중 손해 비율 | 0.1951 | 246 | 3.638 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2021년 매수: 항상 매수 중 손해 비율 | 0.7732 | 291 | 3.64 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2022년 매수: 항상 매수 중 손해 비율 | 0.6756 | 225 | 4.924 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2023년 매수: 항상 매수 중 손해 비율 | 0.3391 | 289 | 6.375 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |
| 고친 계산(보충 12) | 기획안 재현 분석 | 12h 비용 C1_다_2, 2024년 매수: 항상 매수 중 손해 비율 | 0.2258 | 248 | 6.207 | `results/source/integrated-term-project/select-v4/12h_rate_path/rate_path_loss_by_year.csv` |

## RQ 밖

| 역할 | 분석 | 값 | 추정 [구간] | n | 판정·상태 | 출처 |
|---|---|---|---|---|---|---|
| 고친 계산 | 매수 손해 패턴 분석 | 노트북 02의 6개월 방향 분류 균형정확도, logistic, 원래 라벨 | 0.526 | 875 |  | `results/notebook02_executed/rerun_summary.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 노트북 02의 6개월 방향 분류 균형정확도, logistic, 라벨 결함을 고침 | 0.5401 | 725 |  | `results/notebook02_executed/rerun_summary.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 노트북 02의 6개월 방향 분류 균형정확도, random_forest, 원래 라벨 | 0.5278 | 875 |  | `results/notebook02_executed/rerun_summary.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 노트북 02의 6개월 방향 분류 균형정확도, random_forest, 라벨 결함을 고침 | 0.5298 | 725 |  | `results/notebook02_executed/rerun_summary.json` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 1개월: 적중률(%) | 88.2 | 51 |  | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 1개월: 평가한 예측 달(첫 달 / 끝 달) | — | 51 | 2022-02 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 1개월: 평가한 마지막 예측 달 | — | — | 2026-04 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 1개월: − 항상 상승(%p) | 19.6 [0, 41.2] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 1개월: − 직전 추세 부호(%p) | 9.8 [-3.9, 25.5] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 2개월: 적중률(%) | 80 | 50 |  | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 2개월: 평가한 예측 달(첫 달 / 끝 달) | — | 50 | 2022-03 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 2개월: 평가한 마지막 예측 달 | — | — | 2026-04 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 2개월: − 항상 상승(%p) | 14 [-6, 36] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 2개월: − 직전 추세 부호(%p) | 0 [-18, 18] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 3개월: 적중률(%) | 77.6 | 49 |  | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 3개월: 평가한 예측 달(첫 달 / 끝 달) | — | 49 | 2022-04 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 3개월: 평가한 마지막 예측 달 | — | — | 2026-04 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 3개월: − 항상 상승(%p) | 8.2 [-10.2, 28.6] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 3개월: − 직전 추세 부호(%p) | -4.1 [-22.4, 12.2] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 1개월: 적중률(%) | 73.3 | 45 |  | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 1개월: 평가한 예측 달(첫 달 / 끝 달) | — | 45 | 2022-08 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 1개월: 평가한 마지막 예측 달 | — | — | 2026-04 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 1개월: − 항상 상승(%p) | 11.1 [-8.9, 33.3] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 1개월: − 직전 추세 부호(%p) | -4.4 [-22.2, 13.3] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 2개월: 적중률(%) | 75.6 | 45 |  | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 2개월: 평가한 예측 달(첫 달 / 끝 달) | — | 45 | 2022-08 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 2개월: 평가한 마지막 예측 달 | — | — | 2026-04 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 2개월: − 항상 상승(%p) | 11.1 [-8.9, 31.1] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 2개월: − 직전 추세 부호(%p) | 0 [-13.3, 15.6] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 3개월: 적중률(%) | 77.3 | 44 |  | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 3개월: 평가한 예측 달(첫 달 / 끝 달) | — | 44 | 2022-09 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 3개월: 평가한 마지막 예측 달 | — | — | 2026-04 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 3개월: − 항상 상승(%p) | 11.4 [-6.8, 29.5] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 3개월: − 직전 추세 부호(%p) | 0 [-15.9, 15.9] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, 부동산원 지수 1개월 | -0.0131 [-0.0287, 0.0008] | 51 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, 부동산원 지수 2개월 | -0.0199 [-0.0505, 0.0132] | 50 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, 부동산원 지수 3개월 | -0.0279 [-0.0741, 0.0145] | 49 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, KB 지수 1개월 | 0.0174 [-0.0374, 0.0635] | 45 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, KB 지수 2개월 | -0.0183 [-0.0453, 0.0063] | 45 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, KB 지수 3개월 | -0.0099 [-0.0398, 0.0154] | 44 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, 구 중위가 평균 1개월 | 0.0115 [-0.0175, 0.0394] | 51 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, 구 중위가 평균 2개월 | 0.016 [-0.0302, 0.0622] | 50 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, 구 중위가 평균 3개월 | 0.0089 [-0.0426, 0.0618] | 49 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, 같은 단지·면적 짝 1개월 | -0.0616 [-0.1061, -0.0183] | 51 | 나음 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, 같은 단지·면적 짝 2개월 | -0.0691 [-0.1373, -0.0038] | 50 | 나음 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스) Brier 차이, 같은 단지·면적 짝 3개월 | -0.0713 [-0.1536, 0.0092] | 49 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 뉴스를 더한 효과(추세+뉴스+유튜브 − 추세+유튜브) Brier 차이, 부동산원 지수 1개월 | -0.0269 [-0.0848, 0.0238] | 51 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 뉴스를 더한 효과(추세+뉴스+유튜브 − 추세+유튜브) Brier 차이, 부동산원 지수 2개월 | -0.035 [-0.0922, 0.0209] | 50 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 뉴스를 더한 효과(추세+뉴스+유튜브 − 추세+유튜브) Brier 차이, 부동산원 지수 3개월 | -0.0128 [-0.0624, 0.0392] | 49 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 뉴스를 더한 효과(추세+뉴스+유튜브 − 추세+유튜브) Brier 차이, KB 지수 1개월 | 0.0064 [-0.0585, 0.0725] | 45 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 뉴스를 더한 효과(추세+뉴스+유튜브 − 추세+유튜브) Brier 차이, KB 지수 2개월 | 0.0061 [-0.043, 0.0609] | 45 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 뉴스를 더한 효과(추세+뉴스+유튜브 − 추세+유튜브) Brier 차이, KB 지수 3개월 | 0.01 [-0.0336, 0.0569] | 44 | 구분 불가 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` |
| 그 밖의 시도 | 매수 손해 패턴 분석 | 정책 이벤트 강화 거래량Δ-1 (발표 직전달): 평균(%, CAR은 %p) | 58.38 | 8 | 0 | `projects/apt-price-direction/outputs/policy_event/pooled_test.csv` |
| 그 밖의 시도 | 매수 손해 패턴 분석 | 정책 이벤트 강화 거래량Δ1 (log): 평균(%, CAR은 %p) | -31.91 | 8 | 0.038 | `projects/apt-price-direction/outputs/policy_event/pooled_test.csv` |
| 그 밖의 시도 | 매수 손해 패턴 분석 | 정책 이벤트 완화 거래량Δ1 (log): 평균(%, CAR은 %p) | 76.61 | 4 | 0.029 | `projects/apt-price-direction/outputs/policy_event/pooled_test.csv` |
| 그 밖의 시도 | 매수 손해 패턴 분석 | 정책 이벤트 강화 CAR+3: 평균(%, CAR은 %p) | -3.362 | 8 | 0.107 | `projects/apt-price-direction/outputs/policy_event/pooled_test.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 정책 2007-2025: 완화 달 직전 12개월 변동률(%) | 5.454 | 24 | 완화 | `projects/mskim-ongoing/poc/out/policy_rate2007/event_pretrend.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 정책 2007-2025: 강화 달 직전 12개월 변동률(%) | 13.06 | 27 | 강화 | `projects/mskim-ongoing/poc/out/policy_rate2007/event_pretrend.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 정책 2007-2025: 완화 − 강화 직전 12개월(%p) | -7.61 [-13.98, -1.327] | — | U 사건 전 덜 오름(더 내림) | `projects/mskim-ongoing/poc/out/policy_rate2007/event_pretrend.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 정책 2007-2019: 완화 달 직전 12개월 변동률(%) | 5.707 | 23 | 완화 | `projects/mskim-ongoing/poc/out/policy_rate2007/event_pretrend.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 정책 2007-2019: 강화 달 직전 12개월 변동률(%) | 10.72 | 17 | 강화 | `projects/mskim-ongoing/poc/out/policy_rate2007/event_pretrend.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 정책 2007-2019: 완화 − 강화 직전 12개월(%p) | -5.008 [-10.02, 1.743] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/policy_rate2007/event_pretrend.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 금리 2007-2025, 같은 단지·면적 짝 가격: 인하 뒤 12개월 변동률(%) | 13.42 | 21 |  | `projects/mskim-ongoing/poc/out/policy_rate2007/matched_event_study.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 금리 2007-2025, 같은 단지·면적 짝 가격: 인상 뒤 12개월 변동률(%) | -1.226 | 20 |  | `projects/mskim-ongoing/poc/out/policy_rate2007/matched_event_study.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 금리 2007-2025, 같은 단지·면적 짝 가격: 인하 − 인상 12개월(%p) | 14.65 [2.536, 23.85] | — | 추종 | `projects/mskim-ongoing/poc/out/policy_rate2007/matched_event_study.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 금리 2007-2019, 같은 단지·면적 짝 가격: 인하 뒤 12개월 변동률(%) | 10.38 | 15 |  | `projects/mskim-ongoing/poc/out/policy_rate2007/matched_event_study.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 금리 2007-2019, 같은 단지·면적 짝 가격: 인상 뒤 12개월 변동률(%) | 5.044 | 10 |  | `projects/mskim-ongoing/poc/out/policy_rate2007/matched_event_study.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 금리 2007-2019, 같은 단지·면적 짝 가격: 인하 − 인상 12개월(%p) | 5.34 [-6.923, 13.54] | — | 구분 불가 | `projects/mskim-ongoing/poc/out/policy_rate2007/matched_event_study.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 금리 2007-2025, 구 중위가: 인하 − 인상 12개월(%p) | 4.636 [-5.946, 14.17] | — |  | `projects/mskim-ongoing/poc/out/policy_rate2007/event_study_intervals.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 금리 2007-2019, 구 중위가: 인하 − 인상 12개월(%p) | -1.635 [-15.54, 7.517] | — |  | `projects/mskim-ongoing/poc/out/policy_rate2007/event_study_intervals.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 뉴스→가격(주), ax 지수 2007-01~: HAC 홀름 p < .05인 검정 수 | 0 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 뉴스→가격(주), ax 지수 2007-01~: 보통 홀름 p < .05인 검정 수 | 0 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 가격→뉴스(참고), ax 지수 2007-01~: HAC 홀름 p < .05인 검정 수 | 6 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 가격→뉴스(참고), ax 지수 2007-01~: 보통 홀름 p < .05인 검정 수 | 2 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 뉴스→가격(주), rule 지수 2007-01~: HAC 홀름 p < .05인 검정 수 | 0 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 뉴스→가격(주), rule 지수 2007-01~: 보통 홀름 p < .05인 검정 수 | 0 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 가격→뉴스(참고), rule 지수 2007-01~: HAC 홀름 p < .05인 검정 수 | 3 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 가격→뉴스(참고), rule 지수 2007-01~: 보통 홀름 p < .05인 검정 수 | 0 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 뉴스→가격(주), tfidf 지수 2007-01~: HAC 홀름 p < .05인 검정 수 | 0 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 뉴스→가격(주), tfidf 지수 2007-01~: 보통 홀름 p < .05인 검정 수 | 0 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 가격→뉴스(참고), tfidf 지수 2007-01~: HAC 홀름 p < .05인 검정 수 | 1 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | 그레인저 가격→뉴스(참고), tfidf 지수 2007-01~: 보통 홀름 p < .05인 검정 수 | 7 | 12 |  | `projects/mskim-ongoing/poc/out/lag2007/granger_tests.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | ax 분류기 하락 재현율, 2020-2025 기사(LLM 판정 기준, AI 기준 일치도) | 0.5385 | 300 |  | `projects/mskim-ongoing/poc/out/lag2007/past_validation.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | ax 분류기 하락 재현율, 2014-2019 기사(LLM 판정 기준, AI 기준 일치도) | 0.4 | 300 |  | `projects/mskim-ongoing/poc/out/lag2007/past_validation.csv` |
| 그 밖의 시도 | 방향·사건연구 분석 | ax 분류기 하락 재현율, 2007-2013 기사(LLM 판정 기준, AI 기준 일치도) | 0.25 | 350 |  | `projects/mskim-ongoing/poc/out/lag2007/past_validation.csv` |
| 그 밖의 시도 | 기획안 재현 분석 | NSI → KB 매매가격전망 그레인저 F (시차 1) | 18.43 | 154 | 4.759e-05 | `results/source/integrated-term-project/nsi-validation-v1/rq2.json` |
| 그 밖의 시도 | 기획안 재현 분석 | KB 매매가격전망 → NSI(역방향) 그레인저 F | 2.593 | 154 | 0.1084 | `results/source/integrated-term-project/nsi-validation-v1/rq2.json` |
| 그 밖의 시도 | 기획안 재현 분석 | NSI 충격 뒤 KB 서울 아파트 가격 누적 반응 k=1 | 0.005112 [-0.089, 0.09922] | 150 | 0.9152 | `results/source/integrated-term-project/nsi-validation-v1/rq5.json` |
| 그 밖의 시도 | 기획안 재현 분석 | NSI 충격 뒤 KB 서울 아파트 가격 누적 반응 k=2 | 0.05867 [-0.07116, 0.1885] | 149 | 0.3758 | `results/source/integrated-term-project/nsi-validation-v1/rq5.json` |
| 그 밖의 시도 | 기획안 재현 분석 | NSI 충격 뒤 KB 서울 아파트 가격 누적 반응 k=3 | 0.1295 [-0.02905, 0.288] | 148 | 0.1094 | `results/source/integrated-term-project/nsi-validation-v1/rq5.json` |
| 그 밖의 시도 | 기획안 재현 분석 | NSI 충격 뒤 KB 서울 아파트 가격 누적 반응 k=4 | 0.1546 [-0.03071, 0.3399] | 147 | 0.102 | `results/source/integrated-term-project/nsi-validation-v1/rq5.json` |
| 그 밖의 시도 | 기획안 재현 분석 | NSI 충격 뒤 KB 서울 아파트 가격 누적 반응 k=5 | 0.1643 [-0.04647, 0.3751] | 146 | 0.1265 | `results/source/integrated-term-project/nsi-validation-v1/rq5.json` |
| 그 밖의 시도 | 기획안 재현 분석 | NSI 충격 뒤 KB 서울 아파트 가격 누적 반응 k=6 | 0.1663 [-0.07694, 0.4096] | 145 | 0.1802 | `results/source/integrated-term-project/nsi-validation-v1/rq5.json` |
| 그 밖의 시도 | 기획안 재현 분석 | §8 이미 공표된 KB 주간 시세를 더한 h=1: MAE 변화(F+ − F, %p) | -0.1287 [-0.1616, -0.09736] | 82 | 0.2585 | `projects/integrated-term-project/public_artifacts/current/study_v2.json` |
| 고친 계산 | 매수 손해 패턴 분석 | 노트북 02 재실행: 선형회귀 시험 MAE(%p) | — | — | 60.49 | `results/notebook02_executed/rerun_summary.json` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 1개월: 기준선 적중률(항상 상승 / 직전 추세 부호, %) | 68.6 | — | 78.4 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 2개월: 기준선 적중률(항상 상승 / 직전 추세 부호, %) | 66 | — | 80 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 부동산원 지수 3개월: 기준선 적중률(항상 상승 / 직전 추세 부호, %) | 69.4 | — | 81.6 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 1개월: 기준선 적중률(항상 상승 / 직전 추세 부호, %) | 62.2 | — | 77.8 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 2개월: 기준선 적중률(항상 상승 / 직전 추세 부호, %) | 64.4 | — | 75.6 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도(앙상블) | 방향·사건연구 분석 | 유튜브+뉴스 앙상블 KB 지수 3개월: 기준선 적중률(항상 상승 / 직전 추세 부호, %) | 65.9 | — | 77.3 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 예측: 채점된 예측 수 / 수집 채널 수 | 3,988 | 75 | 2015H1..2025H2 | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 예측 적중률 − 직전 추세 지속 기준 적중률(12개월) | -0.0507 [-0.252, 0.1568] | 3,988 | 0.6256 | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 예측 적중률 − 항상 상승 기준 적중률(12개월) | -0.1236 [-0.383, 0.1741] | 3,988 | 0.6986 | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 예측 적중률 − 연구기관 전망 기준 적중률(12개월) | -0.1113 [-0.223, 0.028] | 3,988 | 0.6863 | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 예측 전체 적중률(12개월) | 0.575 | 3,988 |  | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 '상승' 예측의 적중률(12개월) | 0.7897 | 1,883 | 0.7897 | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 '하락' 예측의 적중률(12개월) | 0.3829 | 2,105 | 0.6171 | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 예측(서울만) − 직전 추세 지속(12개월) | -0.0655 [-0.2196, 0.1222] | 1,175 | 0.623 | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 예측 − 직전 추세 지속(6개월 기한, 민감도) | -0.1438 [-0.3045, 0.0526] | 4,034 | 0.5766 | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 예측 − 항상 상승(6개월 기한, 민감도) | -0.1113 [-0.3435, 0.1585] | 4,034 | 0.5766 | `results/source/integrated-term-project/youtube_channels/public_summary.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 채널별 비교: 대상 채널 수(예측 10건 이상) | 58 | — |  | `results/source/integrated-term-project/youtube_channels/channel_vs_always_up.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 채널별 비교: 항상 상승보다 홀름 기준 나은 채널 수 / 나쁜 채널 수 | 1 | 7 |  | `results/source/integrated-term-project/youtube_channels/channel_vs_always_up.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 채널별 비교: 한 방향 고정보다 홀름 기준 나은 채널 수 / 나쁜 채널 수 | 3 | 2 |  | `results/source/integrated-term-project/youtube_channels/channel_vs_always_up.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 앞 기간 1등 채널의 뒤 기간 판정 | — | 31 | 앞 기간 1등의 성적은 뒤 기간에 유지되지 않았다 | `results/source/integrated-term-project/youtube_channels/best_channel_split.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 앞·뒤 기간: 규칙으로 고른 앞 기간 1등의 뒤 기간 '항상 상승' 기준 적중률 | 1 | 21 | 0.619 | `results/source/integrated-term-project/youtube_channels/best_channel_split.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 앞·뒤 기간: 앞 기간 단순 적중률 1등의 뒤 기간 '항상 상승' 기준 적중률 | 0.9901 | 101 | 0.0396 | `results/source/integrated-term-project/youtube_channels/best_channel_split.json` |
| 그 밖의 시도 | 기획안 재현 분석 | 유튜버 앞·뒤 기간 성적의 순위상관 | -0.4493 [-0.7296, -0.0686] | 31 | 2023-04 | `results/source/integrated-term-project/youtube_channels/best_channel_split.json` |
