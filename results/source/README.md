# results/source: 선정 표가 읽는 집계 파일의 사본

기획안 재현 분석 폴더(`projects/integrated-term-project`)는 실행 출력 폴더와 원자료 폴더(`data/`)를 git에 넣지 않습니다. 그래서 선정 표(`results/selected.csv`)가 읽는 결과 파일 가운데 그 폴더에서 git 밖에 있던 **집계 파일만** 여기에 복사했습니다. 매수 손해 패턴 분석과 방향·사건연구 분석의 결과 파일은 그 폴더에 이미 커밋되어 있어 복사하지 않고 `projects/` 아래 파일을 그대로 읽습니다.

복사하기 전에 파일마다 기사 원문·제목·기사 ID, 유튜브 채널명·영상 ID, 개별 거래 행, KB 원 값, 절대 경로, 사람 이름이 없는지 확인했습니다.

## integrated-term-project/

| 이 저장소의 경로 | 원래 만든 단계 | 내용 |
|---|---|---|
| `proposal-run-v1/{01_data,02_quality,06_rq1,07_clusters,10_rq2,10e_expanding,11_rq3_segments,12_decision,12b_rule_comparison}/result.json`, `report.md` | 기획안 재현 실행(`python -m housing_workbench.proposal_run`)의 출력 `proposal-run-v1` | 기획안 재현 실행의 단계별 집계 결과와 실행 보고서. |
| `select-v1/12c_rules_lagged/`, `b_own_data/`, `cluster_match/` | 보충 9(`python -m housing_workbench.select`)의 출력 `select-v1` | 보충 9의 고친 계산(규칙 신호 시차, 매수 손해 패턴 분석 자료로 같은 규칙과 README 값, 군집 번호 맞춤). `result.json`과 요약 CSV |
| `select-v1/selected_result.json`, `selected_owner.csv` | 같은 출력의 `selected` 단계 | 보충 9 `selected` 단계의 원래 출력(출처 열만 저장소 안 경로로 바꿈, `results/README.md`). `analysis/test_build_results.py`가 이 저장소에서 다시 만든 표와 대조합니다. |
| `select-v2/12d_rule_updating_threshold/`, `12e_equity_view/`, `10f_model_error_diagnosis/`, `02b_dropped_rows/` | 계획 보충 10(`python -m housing_workbench.select`)의 출력 `select-v2` | 통념 규칙 임계 갱신, 자기자본 기준과 손실 위험, 24개월 모형 오차 진단, 목표가 빠진 구·월. 요약 CSV와 `result.json`. 월별 임계표(`thresholds.csv`)는 25개 구의 월별 중앙값 한 줄씩입니다. 같은 출력의 12c·b_own_data·cluster_match는 `select-v1`과 같아 다시 복사하지 않았습니다. |
| `select-v3/06x_rq1_from_2011/`, `12f_rules_from_2011/` | 계획 보충 11(`python -m housing_workbench.select`)의 출력 `select-v3` | RQ1 24개월 비교와 매수 규칙 비교를 2011년부터로 넓힌 결과. 요약 CSV와 `result.json` |
| `select-v4/06p_rq1_mde/`, `06q_12j_few_block_intervals/`, `10g_skill_scores/`, `12g_equity_share/`, `12h_rate_path/`, `12i_symmetric_regret/`, `12k_random_abstention/`, `13x_measures_vs_humans/`, `13y_weighted_kappa/` | 계획 보충 12와 그 추가(`python -m housing_workbench.select`)의 출력 `select-v4` | 심사 위원회 지적에 답한 계산: RQ1 탐지 가능한 최소 차이, 블록이 적을 때의 구간(Ibragimov–Müller)과 블록 길이 민감도, 24개월 모형의 기술 점수, 자기자본 비율, 금리 경로, 대칭 후회, 무작위 대기 기준선, 사전·분류기의 사람 기준 성능과 월 지수 신뢰도 모의실험, 모집단 가중 κ. 요약 CSV와 `result.json`(제목·라벨 원문 없음). 같은 출력의 앞 단계는 `select-v3`과 바이트 단위로 같아 다시 복사하지 않았습니다. |
| `llm-kappa/result.json` | 보충 13 추가(`python -m housing_workbench.llm_kappa kappa`)의 출력 `llm-kappa-v1` | 기획안 4.2절의 사람 대 LLM 라벨 κ: 단순 무작위 300건(판정 표본, 가중 없는 κ·구간·혼동 행렬·판정·파일 저장 정보)과 층화 300건에 학습 라벨과 같은 모델·지시문으로 다시 붙인 LLM 라벨과 사람 라벨의 층 가중 κ·혼동 행렬(건수), 분류기 대 사람, 사람 간, 임시 판정, 원래 학습 라벨과의 재현성. 제목과 라벨 원문은 없습니다. |
| `select-v5/13z_nonllm_news/` | 계획 보충 13(`python -m housing_workbench.select`)의 출력 `select-v5` | LLM 라벨을 쓰지 않은 두 뉴스 지수(16단어 사전, SO-PMI)로 연구 v2의 뉴스 비교(Q2 1개월, 공표 시세 통제 R1 1·3개월)를 다시 한 결과. 요약 CSV와 `result.json`. 같은 출력의 앞 단계는 `select-v4`와 바이트 단위로 같아 다시 복사하지 않았습니다. |
| `select-v5/09s_shap/`, `select-v5/03t_stl_seasonality/` | 계획 보충 14(`python -m housing_workbench.select`의 `09s_shap`·`03t_stl_seasonality` 단계)의 출력 `select-v5` | 09s: 24개월 XGBoost B1(+뉴스) 동결 적합의 TreeSHAP 순위(전체 변수), 원점 연도별 뉴스 논조 SHAP, 보조로 B2와 매수 손해 패턴 분석 노트북 02 XGBoost의 순위. 03t: KB 서울 매매지수, 25개 구 ㎡당 중위가의 중앙값, 서울 거래 수의 STL 계절 성분(%), 강도, 진폭, 1·3·24개월 변화와의 비율. KB 원 지수 값과 기사 정보는 없습니다. 요약 CSV와 `result.json`(그림 두 장은 `results/figures/`). 사후·탐색적. |
| `human-labels/more_label_scores.json`, `more_label_scores_labeller1_only_20261203.json`, `more_label_scores_ext100.json`, `more_label_scores_300.json` | 연구 v2 §12.5 키트와 추가 100건의 채점 출력(`label-score`) | 조원 2명이 라벨한 제목 200건(처음 키트), 추가 100건, 합친 300건의 사람 간 일치도와 분류기의 사람 기준 성능(혼동 행렬, 클래스별 값). 제목·라벨 원문은 없습니다. |
| `select-m-v1/14_gu24/`, `other_scripts.json` | 보충 9 추가 2(`python -m housing_workbench.select_m`)의 출력 `select-m-v1` | 방향·사건연구 분석의 `14_gu24.py`를 입력 일부를 바꿔 그대로 실행한 결과(보충 9 추가 2). 요약 CSV와 `result.json` |
| `nsi-validation-v1/rq2.json`, `rq5.json`, `rq6.json` | 2부 검증(`housing-nsi validate`)의 출력 `validation-v1` | 2부(한국은행식 뉴스심리지수)의 선행성 검정(상관, 그레인저)과 가격 국소 투영 반응. 상관·검정 통계·계수만 있고 월별 지수 값과 KB 원 값은 없습니다. |
| `youtube_channels/` | `data/processed/youtube-predictions-v1/`(연구 v2 §17의 출력) | 유튜버 예측 분석의 집계: 전체 적중률과 기준선 비교, 방향별 적중률, 채널·출연자별 표(`public_summary.json`, 채널은 "채널 A"·"채널 1", 출연자는 "출연자 1" 같은 익명 기호), 채널별 비교(`channel_vs_always_up.json`), 앞·뒤 기간 비교(`best_channel_split.json`). 영상 제목·ID·주소·자막과 실제 채널명은 없습니다. |

## 복사하지 않은 것과 이유

- `select-m-v1/14_gu24/panel.parquet`: 구 × 월 패널 원본 형식(parquet)이고 선정 표에 필요하지 않습니다.
- `select-m-v1/14_gu24/predictions.csv`, `decision_by_origin.csv`: 구 × 월 단위의 예측값과 판단 행입니다. 공공 자료에서 나온 구 × 월 값이지만 선정 표와 README가 쓰는 숫자는 모두 `result.json`·`decision.csv`·`rq1.csv`에 있어 넣지 않았습니다.
- 2부 검증 출력의 `forecasts_private.parquet`: 항목별 예측(비공개). `summary.json`, `weekly.json`: 이 저장소의 문서가 인용하지 않아 넣지 않았습니다.
- 보충 9 `selected` 단계의 `selected.md`: 같은 내용을 `results/selected.md`가 새 경로로 다시 만듭니다.

## 원본과 다른 점

숫자는 바꾸지 않았습니다. 설명 문자열과 출처 열만 바꿨고, 목록은 [`results/README.md`](../README.md)의 "사본에서 고친 문자열"에 있습니다. 그 밖의 파일은 원래 출력과 바이트 단위로 같습니다(`cmp`로 확인).

## 해시 목록 (`SHA256.csv`)

[`SHA256.csv`](SHA256.csv)는 `integrated-term-project/` 아래 사본 96개마다 SHA-256을 적은 표입니다.

- `sha256`: 이 저장소에 있는 사본의 해시입니다. `pytest analysis/`가 사본이 이 값과 같은지, 목록에 빠진 파일이 없는지 확인합니다.
- `original`, `original_sha256`: 사본을 만든 원래 출력(기획안 재현 분석 작업 폴더의 출력 폴더 기준 상대 경로)과 그 파일의 해시입니다. 2026-12-13에 원래 출력에서 계산했습니다. 원래 출력은 원자료와 함께 저장소 밖에 있으므로, 이 열은 저장소만으로 다시 확인할 수 없는 기록입니다.
- `note`: 85개는 원본과 같고, 11개는 위 "원본과 다른 점"대로 설명 문자열이나 출처 열을 고친 사본이라 해시가 다릅니다. 원본 해시를 구할 수 없었던 파일은 없습니다.
- 매수 손해 패턴 분석과 방향·사건연구 분석의 결과 파일은 사본을 만들지 않고 `projects/` 아래 원래 자리에서 읽으므로 이 목록에 없습니다. 그 파일들의 원래 해시는 git 이력(subtree로 가져온 커밋)이 대신합니다.
