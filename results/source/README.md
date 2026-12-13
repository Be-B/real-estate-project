# results/source: 선정 표가 읽는 집계 파일의 사본

기획안 재현 분석 폴더(`projects/integrated-term-project`)는 실행 결과 폴더 `artifacts/`와 원자료 `data/`를 git에 넣지 않습니다. 그래서 선정 표(`results/selected.csv`)가 읽는 결과 파일 가운데 그 폴더에서 git 밖에 있던 **집계 파일만** 여기에 복사했습니다. 매수 손해 패턴 분석과 방향·사건연구 분석의 결과 파일은 그 폴더에 이미 커밋되어 있어 복사하지 않고 `projects/` 아래 파일을 그대로 읽습니다.

복사하기 전에 파일마다 기사 원문·제목·기사 ID, 유튜브 채널명·영상 ID, 개별 거래 행, KB 원 값, 절대 경로, 사람 이름이 없는지 확인했습니다.

## integrated-term-project/

| 이 저장소의 경로 | 원래 위치(기획안 재현 분석 폴더 기준) | 내용 |
|---|---|---|
| `proposal-run-v1/{06_rq1,07_clusters,10_rq2,10e_expanding,11_rq3_segments,12_decision,12b_rule_comparison}/result.json`, `report.md` | `artifacts/proposal-run-v1/` | 기획안 재현 실행의 단계별 집계 결과와 실행 보고서. 2026-12-12에 `final/results/`로 올렸던 것을 옮겼습니다. |
| `select-v1/12c_rules_lagged/`, `b_own_data/`, `cluster_match/` | `artifacts/select-v1/` | 보충 9의 고친 계산(규칙 신호 시차, 매수 손해 패턴 분석 자료로 같은 규칙과 README 값, 군집 번호 맞춤). `result.json`과 요약 CSV |
| `select-v1/selected_result.json`, `selected_owner.csv` | `artifacts/select-v1/selected/result.json`, `selected.csv` | 보충 9 `selected` 단계의 원래 출력. `analysis/test_build_results.py`가 이 저장소에서 다시 만든 표와 대조합니다. |
| `select-m-v1/14_gu24/`, `other_scripts.json` | `artifacts/select-m-v1/` | 방향·사건연구 분석의 `14_gu24.py`를 입력 일부를 바꿔 그대로 실행한 결과(보충 9 추가 2). 요약 CSV와 `result.json` |
| `nsi-validation-v1/rq2.json`, `rq5.json` | `data/nsi/validation-v1/` | 2부(한국은행식 뉴스심리지수)의 선행성 검정(상관, 그레인저)과 가격 국소 투영 반응. 상관·검정 통계·계수만 있고 월별 지수 값과 KB 원 값은 없습니다. |
| `youtube_channels/` | `data/processed/youtube-predictions-v1/`(연구 v2 §17.16–§17.17 출력) | 유튜버 채널 분석의 집계(채널은 익명 기호). 2026-12-12에 `final/results/`로 올렸던 것을 옮겼습니다. |

## 복사하지 않은 것과 이유

- `select-m-v1/14_gu24/panel.parquet`: 구 × 월 패널 원본 형식(parquet)이고 선정 표에 필요하지 않습니다.
- `select-m-v1/14_gu24/predictions.csv`, `decision_by_origin.csv`: 구 × 월 단위의 예측값과 판단 행입니다. 공공 자료에서 나온 구 × 월 값이지만 선정 표와 README가 쓰는 숫자는 모두 `result.json`·`decision.csv`·`rq1.csv`에 있어 넣지 않았습니다.
- `data/nsi/validation-v1/forecasts_private.parquet`: 항목별 예측(비공개). `rq6.json`, `summary.json`, `weekly.json`: 이 저장소의 문서가 인용하지 않아 넣지 않았습니다.
- 보충 9 `selected` 단계의 `selected.md`: 같은 내용을 `results/selected.md`가 새 경로로 다시 만듭니다.

## 원본과 다른 점

- `proposal-run-v1/12b_rule_comparison/result.json`의 설명 문구 5개 항목(6곳)과 `results/notebook02_executed/rerun_summary.json`의 설명 문구 3곳에 있던 사람 구분 표기를 분석 이름("매수 손해 패턴 분석")으로 바꿨습니다. 숫자는 바꾸지 않았습니다(숫자 값 전체가 원본과 같음을 확인).
- 이 폴더의 나머지 파일은 원본과 바이트 단위로 같습니다(`cmp`로 확인).
