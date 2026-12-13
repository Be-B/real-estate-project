# 최종보고서 그림 (v10)

최종보고서(v10)에 실제로 쓴 그림 29개와 계획 보충 14로 더한 그림 2개(표의 마지막 두 줄)입니다. 그 밖에 쓰지 않는 그림은 이 폴더에 없습니다. 파일 이름에는 그림 번호를 넣지 않았습니다. 보고서를 고치면 번호가 밀릴 수 있기 때문입니다.

- 그림에는 사람 이름, 조원을 가리키는 표시, 유튜브 채널 이름, 기사 제목이 없습니다. 유튜브 채널은 익명 기호로만 적습니다.
- 출처는 저장소 `main` 브랜치 기준 경로입니다. `results/selected.csv`는 보고서와 발표 자료가 인용한 숫자를 한 표로 모은 선정표입니다.
- "패널에서 직접 그림"이라고 적은 그림은 기획안 재현 분석의 구×월 패널에서 바로 그린 것입니다. 그 패널의 집계 열은 [`results/data/panel_gu_month.csv`](../data/README.md)에 있습니다. 그림을 그린 코드는 저장소에 없고, PCA 좌표처럼 패널에 없는 파생 값은 그 파일만으로 바로 나오지 않습니다.
- AI가 붙인 라벨로 만든 값은 AI 기준 값입니다. '사후·탐색적'이라고 적은 그림은 결과를 본 뒤에 더한 분석입니다. 투자 권유가 아닙니다.
- 발표 자료는 차트를 파워포인트 도형으로 직접 그렸고 그림 파일을 넣지 않았습니다. 그래서 슬라이드 그림은 따로 내보내지 않았고, 아래 표의 마지막 칸에는 같은 내용이 나오는 슬라이드만 적었습니다(발표 자료 38쪽 판 기준, 슬라이드의 글과 숫자로 대조).
- 보고서 그림 번호는 97쪽 판(그림 29개, 표 58개) 기준입니다.

| 파일 | 무엇을 보여 주나 | 출처 | 보고서 그림 번호 | 발표 자료에서 같은 내용이 나오는 곳 |
|---|---|---|---|---|
| `price_and_base_rate.png` | 서울 25개 구 중위 면적당 매매가(60~85㎡)와 한국은행 기준금리. 색칠한 구간은 학습 원점과 시험 원점 | 기획안 재현 분석의 구×월 패널에서 직접 그림(패널: `results/data/panel_gu_month.csv`). 자료 요약은 `results/source/integrated-term-project/proposal-run-v1/01_data/result.json` | 그림 1 | 없음 |
| `target_24m_change_by_origin_year.png` | 원점(매수) 연도별 24개월 뒤 변동률의 분포(상자 그림) | 기획안 재현 분석의 구×월 패널에서 직접 그림(패널: `results/data/panel_gu_month.csv`) | 그림 2 | 없음 |
| `news_tone_index_monthly.png` | 월별 뉴스 논조 지수(검증되지 않은 사전 방식). 0보다 크면 낙관, 작으면 비관 | 기획안 재현 분석의 구×월 패널에서 직접 그림(패널: `results/data/panel_gu_month.csv`) | 그림 3 | 없음 |
| `missing_prices_by_rate_phase_and_year.png` | 금리 국면별 가격 결측률과 연도별 가격 결측 구·월 수 | `results/source/integrated-term-project/proposal-run-v1/02_quality/result.json` | 그림 4 | 부록 "품질과 전처리"(28쪽)에 같은 내용. 결측률 6.87%는 부록 21쪽에도 있음 |
| `data_quality_five_criteria.png` | 데이터 품질 5대 기준 점수 | `results/source/integrated-term-project/proposal-run-v1/02_quality/result.json` | 그림 5 | 부록 "품질과 전처리"(28쪽) |
| `train_test_split_timeline.png` | 학습 원점, 시험 원점, 정답이 나오는 기간을 시간 축에 그린 분할 도식 | 도식. 행 수(학습 1,761, 시험 748)는 `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` | 그림 6 | 본편 3쪽이 같은 설계를 설명(같은 그림은 없음) |
| `rq1_optimistic_vs_pessimistic_months.png` | RQ1 주 분석: 매수 시점별 2년 뒤 변동률(낙관적인 달과 비관적인 달)과 두 그룹의 평균 | 그룹 평균과 구간은 `results/source/integrated-term-project/proposal-run-v1/06_rq1/result.json`, `results/selected.csv`의 RQ1 주 분석 행. 왼쪽 산점도의 월별 값은 기획안 재현 분석의 구×월 패널에서 직접 그림(패널: `results/data/panel_gu_month.csv`) | 그림 7 | 본편 5쪽 |
| `rq1_event_study_2007_window.png` | RQ1 둘째 분석: 2007년 이후 225개월에서 뉴스 신호 뒤 1~12개월의 가격 변동 차이와 95% 구간(규칙 지수, ax 지수) | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` | 그림 8 | 본편 5쪽, 부록 "RQ1 시도 상세"(14쪽) |
| `rq1_matched_pair_vs_district_median.png` | 짝 가격으로 잰 사건연구 차이에서 구 중위가로 잰 차이를 뺀 값(2007년 이후 창, ax 지수) | `projects/mskim-ongoing/poc/out/matched2007/price_contrasts.csv` | 그림 9 | 부록 "RQ1 시도 상세"(14쪽), "기간을 넓히면 사라진 결과"(17쪽) |
| `rq2_news_effect_after_published_price_control.png` | RQ2 주 분석: 뉴스나 설문을 더했을 때의 MAE 차이와 95% 구간. 공표된 가격을 통제한 뒤의 값 포함(통제는 사후) | `projects/integrated-term-project/public_artifacts/current/study_v2.json`, `results/selected.csv`의 RQ2 주 분석 행 | 그림 10 | 본편 6쪽 |
| `rq2_youtube_news_ensemble.png` | 질문 밖 시도(보고서 v10에서는 RQ2 둘째 분석으로 실었으나 심사 뒤 옮김): 유튜브 + 뉴스 앙상블의 방향 적중률과 두 기준선, 입력을 더한 효과(Brier 점수 차이). 유튜브 점수는 자막을 포함한 AI 채점 | `projects/mskim-ongoing/poc/out/youtube_news_ensemble/model_scores.csv`, `projects/mskim-ongoing/poc/out/youtube_news_ensemble/input_ablation.csv` | 그림 11 | 부록 "RQ2 시도 상세"(15쪽), "그 밖의 시도 2"(21쪽) |
| `rq2_24m_test_mae_by_model.png` | 기획안 원안(24개월) 예측의 시험 기간 모델별 평균 절대 오차 | `results/source/integrated-term-project/proposal-run-v1/10_rq2/result.json` | 그림 12 | 부록 "모델 성능"(29쪽), "시험 시점마다 다시 학습"(24쪽) |
| `rq2_24m_fixed_split_vs_monthly_refit_mae.png` | 고정 분할과 시험 시점마다 다시 학습한 평가의 24개월 MAE(사후·탐색적) | `results/source/integrated-term-project/proposal-run-v1/10e_expanding/result.json` | 그림 13 | 부록 "시험 시점마다 다시 학습"(24쪽) |
| `rq2_24m_error_diagnosis_target_shift.png` | 보충 10의 10f: 학습 원점과 시험 원점의 목표 변수 분포, 원점 연도별 평균 오차(사후·탐색적, 새 학습 없음) | `results/source/integrated-term-project/select-v2/10f_model_error_diagnosis/`의 `target_distribution.csv`, `fixed_split_by_year.csv`, `expanding_by_year_10e.csv`. `results/selected.csv`의 10f 행 | 그림 14 | 부록 "손익분기 민감도, 모형 오차 진단(10f), 빠진 행(02b)"(36쪽) |
| `direction_classifier_vs_always_up_logistic.png` | 방향 분류: 로지스틱 모형의 "항상 상승" 대비 균형정확도 차이와 동시 95% 구간(1·3·6·12개월) | `projects/mskim-ongoing/poc/out/ds_supplement/boost_compare.csv` | 그림 15 | 부록 "RQ2 시도 상세"(15쪽)에 같은 표의 값이 한 줄로 있음 |
| `direction_classifier_hits_by_year.png` | 연도별 실제 하락 구·월 수와 6개월 방향 모델이 맞힌 수 | `projects/mskim-ongoing/poc/out/ds_supplement/logit_downside_by_year_6m.csv` | 그림 16 | 부록 "RQ2 시도 상세"(15쪽)에 합계(176건)가 있음 |
| `rq3_tone_slope_by_district_type.png` | RQ3 주 분석: 구 유형별 뉴스 논조 기울기와 95% 신뢰구간 | `projects/integrated-term-project/public_artifacts/current/plan_tests.json`, `results/selected.csv`의 RQ3 주 분석 행 | 그림 17 | 본편 7쪽, 부록 "RQ3·매수 판단 시도 상세"(16쪽) |
| `rq3_cluster_assignment_match.png` | 군집을 만든 기간에 따른 구 유형 배정의 대응(번호를 맞춘 뒤, 일치도 0.374) | `results/source/integrated-term-project/select-v1/cluster_match/result.json` | 그림 18 | 본편 7쪽, 부록 "RQ3·매수 판단 시도 상세"(16쪽), "보완 계산 결과 (보충 9)"(18쪽) |
| `rq3_district_type_pca_map.png` | 구 유형의 PCA 2차원 지도(군집 기간 2019-11까지의 배정) | 유형 배정은 `results/source/integrated-term-project/proposal-run-v1/07_clusters/result.json`. 좌표는 파이프라인이 패널 변수로 계산(패널: `results/data/panel_gu_month.csv`) | 그림 19 | 없음 |
| `decision_buy_beat_cost_share_by_year.png` | 매수 연도별 "매수가 2년 비용을 넘은" 구·월의 비율과 평균 비용(공통 비용 기준, 2014~2024년, 사후·탐색적) | `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` | 그림 20 | 부록 "매수 규칙의 원 계산"(22쪽) |
| `decision_rules_vs_always_buy_lagged_signal.png` | 기다리는 규칙에서 항상 매수를 뺀 평균 순이득 차이와 95% 구간(24개월 블록 구간: 블록이 적어 실제보다 좁을 수 있음. 블록이 적을 때의 구간(보충 12)으로는 모두 0을 포함, `analysis/decision/`). 신호를 한 달 전 값으로 계산한 값과 같은 달 신호의 원 계산(사후·탐색적) | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json`, `results/selected.csv`의 매수 판단 주 분석 행 | 그림 21 | 본편 11쪽, 부록 "보완 계산 결과 (보충 9)"(18쪽) |
| `decision_equity_mean_vs_downside.png` | 보충 10의 12e: 규칙별 평균 자기자본 수익률, 전세보다 손해였던 구·월의 비율, 매수분 가운데 나쁜 쪽 10%(자기자본 30%, 사후·탐색적) | `results/source/integrated-term-project/select-v2/12e_equity_view/equity_view.csv`, `results/selected.csv`의 12e 행 | 그림 22 | 부록 "계획 보충 10 결과"(38쪽). 본편 11쪽 아래 띠에 같은 문장 |
| `decision_loss_share_by_purchase_year_2011_2024.png` | 매수 연도별 "전세보다 손해"였던 구·월의 비율(2011~2024년, 취득세를 매수 쪽에 포함) | `projects/apt-price-direction/outputs/loss_pattern/loss_by_year.csv`, `projects/apt-price-direction/outputs/loss_pattern/rule_comparison.csv` | 그림 23 | 본편 11쪽, 부록 "2011~2024년·취득세 포함 기준"(23쪽) |
| `decision_four_rules_out_of_training_period.png` | 학습 기간 밖(2020.01~2024.09 매수분) 매수 규칙 네 가지의 평균 순이득과 "사라" 중 손해 비율 | `projects/apt-price-direction/outputs/loss_pattern/rule_comparison.csv` | 그림 24 | 본편 11쪽, 부록 "2011~2024년·취득세 포함 기준"(23쪽) |
| `decision_loss_share_by_warning_count_lagged.png` | 경고 신호 개수별 "매수가 비용에 못 미친" 비율. 한 달 전 신호(전체, 시험 기간)와 같은 달 신호의 원 계산(공통 비용 기준, 사후·탐색적) | `results/source/integrated-term-project/select-v1/12c_rules_lagged/result.json`, `results/source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json` | 그림 25 | 부록 "보완 계산 결과 (보충 9)"(18쪽) |
| `decision_loss_share_by_warning_count_four_periods.png` | 네 시기(2011.07~2024.09)의 경고 신호 개수별 손해 비율(사후 서술, 취득세 포함 기준) | `projects/apt-price-direction/outputs/loss_pattern/loss_by_warning_count.csv` | 그림 26 | 없음 |
| `decision_predicted_vs_actual_vs_breakeven.png` | 시험 원점 연도별 모델 예측 2년 변동률, 실제 변동률, 손익분기(XGBoost + 뉴스) | `results/source/integrated-term-project/proposal-run-v1/12_decision/result.json` | 그림 27 | 부록 36쪽에 같은 값(예측 56.3%)이 있음 |
| `policy_announcements_volume_and_price.png` | 대책 발표 앞뒤의 거래량 변화와 가격의 누적 초과 변동(대책 12건, 인과 아님) | `projects/apt-price-direction/outputs/policy_event/pooled_test.csv` | 그림 28 | 부록 "그 밖의 시도 1"(20쪽) |
| `window_2020_vs_2007_event_study.png` | 2020년 이후 창과 2007년 이후 창의 사건연구 차이(ax 지수, 구별 중위가). 기간을 넓히면 4개월 결과가 사라짐 | `projects/mskim-ongoing/poc/out/lag2007/verdicts.csv` | 그림 29 | 부록 "기간을 넓히면 사라진 결과"(17쪽) |
| `rq2_24m_xgboost_shap_beeswarm.png` | 보충 14의 09s: 24개월 XGBoost B1(+뉴스) 시험 원점 748행의 SHAP beeswarm(상위 변수와 뉴스 변수, 색은 변수 값). 모델 설명이지 예측력·인과의 증거가 아님(사후·탐색적) | `results/source/integrated-term-project/select-v5/09s_shap/`, `results/selected.csv`의 09s 행 | 보고서 v10에 없음(보충 14로 더함) | 없음 |
| `stl_seasonal_profile_kb_price_trades.png` | 보충 14의 03t: KB 서울 매매지수, 25개 구 ㎡당 중위가의 중앙값, 서울 거래 수의 STL 달별 계절 성분(2014-01~2026-10, KB 원 지수 값은 그리지 않음, 사후·탐색적) | `results/source/integrated-term-project/select-v5/03t_stl_seasonality/`, `results/selected.csv`의 03t 행 | 보고서 v10에 없음(보충 14로 더함) | 없음 |
