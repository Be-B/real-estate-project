# results: 결과 표와 그 출처

| 경로 | 내용 |
|---|---|
| `selected.csv`, `selected.md`, `selected.json` | 질문별 선정 표. `python analysis/build_results.py`가 저장소 안 결과 파일에서 값을 읽어 만듭니다(다시 계산하지 않음). |
| `selection/` | 질문별 선정의 채점 기록(AI 평가자, 평가 당시의 기록) |
| `source/` | 선정 표가 읽는 결과 파일 가운데 작업 폴더에서 git에 들어 있지 않던 집계 파일의 사본. 무엇을 왜 옮겼는지는 [`source/README.md`](source/README.md) |
| `notebook02_executed/` | 매수 손해 패턴 분석 노트북 02를 문법 오류만 고쳐 실행한 사본과 재실행 요약 |
| `crosscheck_integrated/` | 한 자료 위에서 세 접근의 방법을 다시 구현한 교차 점검(대표 숫자의 출처가 아님) |
| `figures/` | 최종 보고서(v10)에 쓴 그림 29개와 보충 14 그림 2개(PNG), 그림마다의 출처(`figures/README.md`) |
| `data/` | 기획안 재현 분석의 구 × 월 집계 패널(`panel_gu_month.csv`)과 열 설명 |

## selected.csv의 열

| 열 | 뜻 |
|---|---|
| `question` | 자료, 측정 검증, RQ1, RQ2, RQ3, KPI(매수 판단), RQ 밖 |
| `role` | 자료, 사람 기준, 대표(= 주 분석), 대표(민감도), 대표(기획안에서 미리 정한 KPI), 공동 대표, 보완(= 둘째 분석과 확인 근거), 보완(가격 측정), 나중에 한 해석(§8)(= 결과를 본 뒤 더한 시점 통제), 탐색(딥러닝 측정 D), 탐색(주간), 강건성, 기획안 원안, 참고, 참고(보조 6개월), 참고(뉴스 한 변수 모형), 참고(2부 모형), 고친 계산, 고친 계산(보충 10), 고친 계산(보충 11), 고친 계산(보충 12)(= 심사 위원회 지적에 답한 계산; 질문 `측정 검증`에도 있음), 고친 계산(보충 13)(= LLM 라벨을 쓰지 않은 뉴스 지수로 다시 한 RQ2 비교), 참고(보충 14 모델 설명)(= 24개월 XGBoost의 SHAP), 참고(보충 14 계절 분해)(= STL 계절 분해), 사람 기준(300건), 사람 대 LLM 라벨(기획안 규칙), 참고(24개월 오차 진단), 자료(보충 10 02b), 빼낸 결과(2020년 창), 폐기한 값, 그 밖의 시도, 그 밖의 시도(앙상블)(= 유튜브 + 뉴스 앙상블, RQ 밖으로 옮김) |
| `analysis` | 기획안 재현 분석, 매수 손해 패턴 분석, 방향·사건연구 분석 |
| `quantity` | 무엇을 잰 값인지 |
| `estimate`, `lo`, `hi`, `n` | 추정값, 95% 구간, 표본 수(행의 `note`가 다른 뜻을 적은 경우 그 뜻) |
| `value_text` | 판정·상태 문구, 또는 `note`에 적은 다른 값(p값 등) |
| `source` | 값을 읽은 파일. 저장소 루트 기준 경로이고 모두 이 저장소 안에 있습니다. |
| `key_*` | 파일 안에서 값을 읽은 위치(`json:경로`, `csv:조건\|열`, `count:조건\|열<기준`(`\|*`이면 조건에 맞는 행 수), `re:정규식`) |

## 행을 만드는 규칙

- 처음 139행은 2026-12-13의 질문별 선정(`projects/integrated-term-project/docs/proposal-run-plan.md` 보충 9, `selected` 단계)을 이 저장소 경로로 옮긴 것입니다. 값과 읽은 위치는 원래 출력(`source/integrated-term-project/select-v1/selected_owner.csv`)과 같고, 최종 배치에 따라 옮긴 행만 질문·역할이 다릅니다: 가격 측정 민감도 14행은 RQ3 보완 → RQ1 보완(가격 측정), 매수 연도별 손해 비율 14행은 KPI 보완 → KPI 공동 대표, 역할 이름 '대표(사전 지정 KPI)' 4행은 '대표(기획안에서 미리 정한 KPI)'로(용어 통일). 테스트가 이것 말고 다른 차이가 없는지 확인합니다.
- 나머지 행은 이 저장소에서 더했습니다: 보충 9의 고친 계산과 `14_gu24.py` 실행, 보충 10의 계산(12d·12e·10f·02b), 보충 11의 계산(06x·12f), 보충 14의 계산(09s SHAP·03t STL 계절 분해, 사후·탐색적; 표의 맨 끝 49행), 매수 손해 패턴 분석의 공동 대표 표, 6개월 보조 비교의 모든 칸, 뉴스 한 변수 모형, 2020년 창에서 빼낸 결과, 유튜브 + 뉴스 앙상블, 질문 밖 시도.
- 모든 값은 출처 파일에서 그대로 읽습니다. `analysis/test_build_results.py`가 각 값을 별도 코드로 다시 읽어 같은지, 출처 파일이 저장소 안에 있는지 확인합니다.
- 이 표의 행 대부분은 사후·탐색적입니다. 사전등록한 검정은 기획안 재현 분석 연구 v2의 Q2·Q2b와 재현 창의 확증 검정 C2입니다. 12단계 KPI는 기획안에서 미리 정했고, 부록 C의 RQ3 검정은 계산 전에 적어 둔 것(자체 기록)입니다.
- 표에 행이 없고 문서에서 인용한 값은 인용한 README에 "문서 인용"이라고 적었습니다(기획안 재현 분석의 정책 사건 연구 값, 기사 분류 일치도, 방향·사건연구 분석 정책 목록의 사람 검토 건수).
- `자료` 행은 루트 README의 자료 절에 쓴 규모·결측 숫자입니다.

## 사본에서 고친 문자열

`source/` 아래 사본과 교차 점검 폴더의 파일은 숫자를 바꾸지 않았습니다. 설명 문자열만 다음처럼 바꿨습니다.

- 사람 구분 표기를 분석 이름으로: `source/integrated-term-project/proposal-run-v1/12b_rule_comparison/result.json`(5개 항목), `notebook02_executed/rerun_summary.json`(3곳).
- 저장소 밖을 가리키던 문자열을 저장소 안 경로로: `source/integrated-term-project/proposal-run-v1/01_data/result.json`의 `v1_panel_check.source`(→ 설명 문구), `source/integrated-term-project/select-m-v1/14_gu24/result.json`의 `script_source`(→ `projects/mskim-ongoing/poc/src/14_gu24.py`와 해시가 같음; 해시는 `script_sha256`과 일치함을 확인), `crosscheck_integrated/reproduction_check/result.json`의 `published`, `source/integrated-term-project/select-v2/10f_model_error_diagnosis/result.json`의 `sources`(원래 실행 폴더 경로 → 이 저장소의 사본 경로).
- `source/integrated-term-project/human-labels/*.json`: 라벨 시트의 로컬 파일 이름이 들어 있던 `sheets` 키를 `labeller1`·`labeller2`로 바꾸고 해시만 남겼으며, JSON을 다시 저장했습니다(값은 그대로). 1번 라벨러만으로 낸 2026-12-03 채점본은 파일 이름을 `more_label_scores_labeller1_only_20261203.json`으로 바꿨습니다.
- `source/integrated-term-project/human-labels/more_label_scores_300.json`, `more_label_scores_ext100.json`(보충 13 무렵의 300건 채점): 같은 방식으로 `sheets` 키를 `labeller1_first200`·`labeller2_first200`·`labeller1_ext100`·`labeller2_ext100`로, 비공개 키 파일 경로가 들어 있던 `keys` 키를 `key_first200`·`key_ext100`로 바꾸고 해시만 남겼습니다.
- `source/integrated-term-project/llm-kappa/result.json`: `scope_300_provenance`와 `random_300.provenance`의 라벨 시트 파일 이름을 `labeller1_ext100`·`labeller2_ext100`·`labeller1_random300`·`labeller2_random300`로 바꿨습니다.
- `source/integrated-term-project/select-v5/13z_nonllm_news/result.json`: `coverage.dictionary.source`의 저장소 밖 출력 폴더 경로를 설명 문구로 바꿨습니다.
- `source/integrated-term-project/select-v1/selected_owner.csv`: 원래 출력의 `root`·`source` 두 열을 저장소 루트 기준 경로 하나(`source`)로 바꿨습니다. 값과 읽은 위치(`key_*`)는 그대로입니다.
