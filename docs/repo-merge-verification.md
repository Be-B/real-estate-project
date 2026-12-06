# housing-nsi 통합 전후 결과 동일성 검증 (2026-12-05)

housing-nsi는 지금 term_project 안에 있고, pyproject·uv.lock·가상환경을 하나로 씁니다. 이 문서는 통합 전후에 결과가 바뀌지 않았음을 확인한 기록입니다.

- **바뀐 것:** 코드 위치(`housing-nsi/src/housing_nsi` → `src/housing_nsi`, 테스트 → `tests/housing_nsi/`), 의존성 파일, `housing_nsi/config.py`의 경로 세 줄입니다.
- **바뀌지 않은 것:** 분석 코드, 상수, seed, 임계값입니다. 커밋 `04b00e5`에서 옮긴 파일 26개는 내용이 100% 같은 이름 변경입니다.
- 이 문서에는 해시와 집계만 적었습니다. 기사 원문, 제목, 식별자는 없습니다.

## 환경 차이

| | 통합 전 (housing-nsi/.venv) | 통합 후 (루트 .venv) |
|---|---|---|
| Python | 3.13.7 | 3.12.11 |
| transformers | 5.25.1 | 5.24.1 |
| pandas | 3.1.2 | 3.1.1 |
| anthropic | 1.17.0 | 2.14.0 (전송 계층 httpx2) |
| torch, numpy, scikit-learn, scipy, statsmodels, matplotlib, pyarrow, openpyxl | 같음 | 같음 |

루트 쪽 버전은 하나도 바꾸지 않았습니다. 다시 잠근 uv.lock에서 달라진 패키지 버전은 0개이고, 루트 환경은 프로젝트 자체만 다시 설치했습니다.

## 검증 방법

검증 도구는 `scripts/verify_repo_merge.py`입니다. 이 도구는 `housing-nsi/data`와 `artifacts`에 쓰지 않고, API를 호출하지 않으며, 학습도 하지 않습니다.

```bash
# 1. 동결 산출물 해시
python scripts/verify_repo_merge.py hashes <out>/frozen_hashes.json
# 2. 지수 → RQ2·RQ5·주간·RQ6(가짜 뉴스 포함)·요약·그림을 임시 폴더에 재실행 (통합 전·후 환경 각각)
housing-nsi/.venv/bin/python scripts/verify_repo_merge.py rerun <out>/rerun-old   # 통합 전
.venv/bin/python scripts/verify_repo_merge.py rerun <out>/rerun-new               # 통합 후
# 3. 동결 분류기로 표본 2,000건 다시 채점 (seed 42, 같은 장치 mps)
housing-nsi/.venv/bin/python scripts/verify_repo_merge.py infer <out>/infer-old.parquet
.venv/bin/python scripts/verify_repo_merge.py infer <out>/infer-new.parquet
.venv/bin/python scripts/verify_repo_merge.py compare-infer <out>/stored <out>/infer-new.parquet
# 4. 테스트
uv run --all-extras pytest && uv run --all-extras ruff check .
```

**"내용 동일"의 기준:**
- 바이트가 같으면 "바이트 동일"입니다.
- 검증 JSON은 쓰는 시각(`created_at` 등 `*_at` 키)을 기록하므로, 그 키만 빼고 나머지 값이 모두 같으면 "내용 동일"입니다.
- parquet은 스키마 메타데이터에 쓴 pandas 버전을 기록합니다. 그래서 메타데이터를 뺀 표(열, 형식, 모든 행)가 같으면 "내용 동일"입니다.

## 1. 테스트

- 통합 환경에서 한 번에 실행: **532개 통과**(1부 471 + 2부 57 + 새 오프라인 테스트 4), ruff 통과.
- 새 테스트 `tests/housing_nsi/test_nsi_anthropic_offline.py`는 anthropic 2.x에서 실제 `mainbatch._create`·`_collect`와 `llm.count_tokens`를 돌립니다. 네트워크 대신 `httpx2.MockTransport`를 써서 키와 비용이 들지 않습니다. 확인한 내용은 다음과 같습니다.
  - 요청 본문이 그대로 전달됩니다(`thinking`, `output_config` 포함).
  - `count_tokens`에서 `max_tokens`가 빠집니다.
  - 결과 JSONL을 정상적으로 파싱합니다.
  - 결제 오류(402)가 나면 제출을 중단합니다.
- 한 테스트 프로세스에 xgboost(1부)와 torch(2부)가 같이 올라가면, 이 맥에서 두 OpenMP 런타임이 충돌해 segfault 또는 교착이 생겼습니다. `tests/conftest.py`에서 `OMP_NUM_THREADS=1`로 해결했습니다. 분석 파이프라인은 한 프로세스에서 두 라이브러리를 함께 쓰지 않습니다.

## 2. housing-nsi 지수·검증·그림 재실행 (동결 산출물 대비)

| 파일 | 동결 해시(앞 12자) | 통합 전 환경 재실행 | 통합 후 환경 재실행 |
|---|---|---|---|
| `index-v1/monthly_private.csv` | `056ef50dc670` | 바이트 동일 | 바이트 동일 |
| `index-v1/gu_monthly_private.csv` | `55e3117b889f` | 바이트 동일 | 바이트 동일 |
| `index-v1/weekly_private.csv` | `b21ee5863b5e` | 바이트 동일 | 바이트 동일 |
| `index-v1/summary.json` | `2b6a145d8452` | 바이트 동일 | 바이트 동일 |
| `validation-v1/rq2.json` | `ddf83a86c1fd` | 내용 동일 | 내용 동일 |
| `validation-v1/rq5.json` | `491708d3dac9` | 내용 동일 | 내용 동일 |
| `validation-v1/weekly.json` | `f6b67a985855` | 내용 동일 | 내용 동일 |
| `validation-v1/rq6.json` | `1477c99c161e` | 내용 동일 | 내용 동일 |
| `validation-v1/summary.json` | `220cbf800618` | 내용 동일 | 내용 동일 |
| `validation-v1/forecasts_private.parquet` | `27f20f2369c7` | 바이트 동일 | 내용 동일 |
| `figures/index.png` | `42df0260f277` | 바이트 동일 | 바이트 동일 |
| `figures/lead_correlation.png` | `4617091c82df` | 바이트 동일 | 바이트 동일 |
| `figures/impulse_response.png` | `f2aeb679be29` | 바이트 동일 | 바이트 동일 |
| `figures/forecast_improvement.png` | `789db3820a47` | 바이트 동일 | 바이트 동일 |
| `figures/classifier_oot.png` | `43c26025c8d9` | 바이트 동일 | 바이트 동일 |

**결과: 통합 전 15/15, 통합 후 15/15가 내용 동일입니다.**
- JSON 5개는 `created_at`만 다르고 수치는 모두 같습니다. 통합 전 환경에서 다시 돌려도 똑같이 `created_at`만 달라집니다.
- `forecasts_private.parquet`은 메타데이터의 `pandas_version`만 3.1.2에서 3.1.1로 바뀌었고, 91,875행 × 8열이 모두 같습니다.
- `monthly_private.csv`와 `gu_monthly_private.csv`의 해시는 `docs/study-v2-output-hashes.md` §14와 계획서 §14.1에 적힌 값과 같습니다.

## 3. 분류기 추론 (transformers 5.25.1 → 5.24.1)

동결 가중치 3개를 썼고, 각 해시는 `housing-nsi/docs/classifier-report.md`와 `freeze.json`의 기록과 일치함을 실행 시 검사했습니다. 이 가중치로 `scores_private`에서 seed 42로 뽑은 기사 2,000건을 mps(fp16 autocast, 길이순 배치)에서 다시 채점했습니다.

| 비교 | 확률 최대 절대 차 | 확률 평균 절대 차 | 관련성·시점·감성 라벨 일치 | 결측 위치 불일치 |
|---|---|---|---|---|
| 통합 후 vs 저장된 점수 | 0.0 | 0.0 | 100% · 100% · 100% | 0 |
| 통합 후 vs 통합 전 환경 | 0.0 | 0.0 | 100% · 100% · 100% | 0 |
| 통합 전 환경 vs 저장된 점수 | 0.0 | 0.0 | 100% · 100% · 100% | 0 |

세 비교 모두 확률값이 비트 단위로 같습니다. 다시 학습하지는 않았습니다.

## 4. 1부 §14 연결 분석 재실행 (기록된 해시 대비)

`scripts/run_study_v2_bridge.sh`는 고정 위치에 씁니다. 그래서 같은 단계를 임시 위치에서 통합 환경으로 다시 돌렸습니다.
- 측정: `tmp/verify-merge/direction-nsi-*`
- 작업공간: `tmp/nsi-ws/verify-{NSI,NSIU,ENSI}`
- 단계 목록: 동결된 실행기(`a6c818e`·`6f4da5b`)와 같은 17단계를 측정 3개 각각에 대해 돌렸습니다.
- 측정 단계 자체 검사: 입력 해시 §14.1, 기사 묶음 §14.10-2, 라벨·산식 재현 §14.10-1을 모두 통과했습니다.
- 소요 시간: 14:36–15:05입니다.

| 구분 | 기록된 파일(`docs/study-v2-output-hashes.md` §14) | 재실행 결과 |
|---|---|---|
| 입력 | `../housing-nsi/data/scores-v1/scores_private.parquet` | 바이트 동일 |
| 입력 | `../housing-nsi/data/scores-v1/summary.json` | 바이트 동일 |
| 입력 | `../housing-nsi/data/scores-v1/corpus_private.parquet` | 바이트 동일 |
| 입력 | `../housing-nsi/data/index-v1/monthly_private.csv` | 바이트 동일 |
| 입력 | `../housing-nsi/data/index-v1/gu_monthly_private.csv` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-nsi/summary.json` | 내용 동일(시각 키만 다름) |
| 측정 | `data/processed/direction-nsi-nsi/district_month_index.csv` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-nsi/scope_private.parquet` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-nsiu/summary.json` | 내용 동일(시각 키만 다름) |
| 측정 | `data/processed/direction-nsi-nsiu/district_month_index.csv` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-nsiu/scope_private.parquet` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-ensi/summary.json` | 내용 동일(시각 키만 다름) |
| 측정 | `data/processed/direction-nsi-ensi/district_month_index.csv` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-ensi/scope_private.parquet` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/model_table.csv` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/bridge_checks.json` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/robustness_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/replication_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/dl_q2_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/dl_weekly_timing.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/model_table.csv` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/bridge_checks.json` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/robustness_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/replication_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/dl_q2_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/dl_weekly_timing.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/model_table.csv` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/bridge_checks.json` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/robustness_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/replication_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/dl_q2_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/dl_weekly_timing.json` | 내용 동일(시각 키만 다름) |

**결과: 35/35가 동일합니다.** 바이트 동일 17개, 내용 동일 18개입니다.
- "내용 동일" 18개는 모두 JSON이고, 쓴 시각 키(`created_at`, `started_at`, `finished_at` 등)만 다르며 수치는 전부 같습니다.
- 내용을 비교하기 전에, 디스크의 원본 파일이 기록된 해시와 같은지 먼저 확인했습니다.
- 입력 5개는 새 위치(`housing-nsi/data/...`)에서 계산한 해시가 기록값과 같습니다.

## 결론

통합 후 환경에서 다시 만든 결과가 통합 전 동결 산출물과 모두 같습니다. 비교한 것은 housing-nsi 지수·검증·그림 15개, 분류기 추론 표본 2,000건(3과제), 1부 §14 연결 분석 35개입니다. 차이는 쓴 시각과 parquet 메타데이터의 pandas 버전 문자열뿐입니다. 이 확인을 마친 뒤 `housing-nsi/pyproject.toml`, `uv.lock`, `.python-version`, `.venv`를 지웠습니다.

## 2026-12-06 재확인: 공유 코드 정리·폴더 정리 뒤

**바뀐 것** (커밋 `88917dd`, `eb54f44`)
- `housing_nsi.districts`가 1부의 `DISTRICTS`, `GU_CODE`, `KB_ZONES`·`ZONE_OF_GU`, 법정동 매칭(`compile_matcher`, `match_dongs`), 위치 개체명 규칙(`entity_names`)을 가져다 씁니다. 바꾸기 전에 두 쪽 객체가 같음(사전 순서, 컴파일한 정규식 포함)을 확인했습니다.
- `housing_nsi.market`은 1부 `study_v2`의 KB·패널 경로를 씁니다.
- `housing_nsi.corpus`에 `STRIP_TITLES = False`(원 제목으로 중복 판정, 동결 규칙)를 이름 붙은 설정으로 드러냈습니다. `strip_titles=True`로 읽으면 2014-01~2026-10이 784,117건이고 빠지는 기사는 1부 계획서 §14.10의 4건(2014-07, 2014-12 2건, 2015-01)과 정확히 같습니다. 원 규칙으로는 784,121건입니다.
- 폴더: `housing-nsi/docs`→`docs/nsi`, `prompts`→`prompts/nsi`, `data`→`data/nsi`, `artifacts`→`artifacts/nsi`. 경로 대응표는 [`docs/nsi/README.md`](nsi/README.md)에 있습니다.

**방법**은 위와 같습니다(`scripts/verify_repo_merge.py`, 같은 통합 환경, 임시 폴더). 옮긴 동결 산출물 15개는 옮기기 전 해시와 모두 같았습니다.

### 2부 지수·검증·그림 재실행 (새 경로의 동결 산출물 대비)

| 파일 | 동결 해시(앞 12자) | 재실행 |
|---|---|---|
| `index-v1/monthly_private.csv` | `056ef50dc670` | 바이트 동일 |
| `index-v1/gu_monthly_private.csv` | `55e3117b889f` | 바이트 동일 |
| `index-v1/weekly_private.csv` | `b21ee5863b5e` | 바이트 동일 |
| `index-v1/summary.json` | `2b6a145d8452` | 바이트 동일 |
| `validation-v1/rq2.json` | `ddf83a86c1fd` | 내용 동일 |
| `validation-v1/rq5.json` | `491708d3dac9` | 내용 동일 |
| `validation-v1/weekly.json` | `f6b67a985855` | 내용 동일 |
| `validation-v1/rq6.json` | `1477c99c161e` | 내용 동일 |
| `validation-v1/summary.json` | `220cbf800618` | 내용 동일 |
| `validation-v1/forecasts_private.parquet` | `27f20f2369c7` | 내용 동일 |
| `figures/index.png` | `42df0260f277` | 바이트 동일 |
| `figures/lead_correlation.png` | `4617091c82df` | 바이트 동일 |
| `figures/impulse_response.png` | `f2aeb679be29` | 바이트 동일 |
| `figures/forecast_improvement.png` | `789db3820a47` | 바이트 동일 |
| `figures/classifier_oot.png` | `43c26025c8d9` | 바이트 동일 |

**결과: 15/15 동일**(바이트 동일 9, 내용 동일 6). 내용 동일 6개는 JSON의 쓴 시각 키와 parquet 메타데이터만 다릅니다.

### 분류기 추론 (표본 2,000건, seed 42, mps)

| 비교 | 확률 최대 절대 차 | 관련성·시점·감성 라벨 일치 | 결측 위치 불일치 |
|---|---|---|---|
| 지금 vs 저장된 점수 | 0.0 | 100% · 100% · 100% | 0 |
| 지금 vs 2026-12-05 재채점 | 0.0 | 100% · 100% · 100% | 0 |

### 1부 §14 연결 분석 재실행 (기록된 해시 대비)

같은 17단계를 측정 3개에 대해 임시 위치에서 다시 돌렸습니다(14:02–14:24). 입력 5개는 새 경로 `data/nsi/…`에서 읽었습니다.

| 구분 | 기록된 파일(`docs/study-v2-output-hashes.md` §14) | 재실행 결과 |
|---|---|---|
| 입력 | `../housing-nsi/data/scores-v1/scores_private.parquet` | 바이트 동일 |
| 입력 | `../housing-nsi/data/scores-v1/summary.json` | 바이트 동일 |
| 입력 | `../housing-nsi/data/scores-v1/corpus_private.parquet` | 바이트 동일 |
| 입력 | `../housing-nsi/data/index-v1/monthly_private.csv` | 바이트 동일 |
| 입력 | `../housing-nsi/data/index-v1/gu_monthly_private.csv` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-nsi/summary.json` | 내용 동일(시각 키만 다름) |
| 측정 | `data/processed/direction-nsi-nsi/district_month_index.csv` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-nsi/scope_private.parquet` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-nsiu/summary.json` | 내용 동일(시각 키만 다름) |
| 측정 | `data/processed/direction-nsi-nsiu/district_month_index.csv` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-nsiu/scope_private.parquet` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-ensi/summary.json` | 내용 동일(시각 키만 다름) |
| 측정 | `data/processed/direction-nsi-ensi/district_month_index.csv` | 바이트 동일 |
| 측정 | `data/processed/direction-nsi-ensi/scope_private.parquet` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/model_table.csv` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/bridge_checks.json` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/robustness_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/replication_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/dl_q2_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSI/data/processed/study-v2/dl_weekly_timing.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/model_table.csv` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/bridge_checks.json` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/robustness_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/replication_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/dl_q2_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/NSIU/data/processed/study-v2/dl_weekly_timing.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/model_table.csv` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/bridge_checks.json` | 바이트 동일 |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/robustness_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/replication_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/dl_q2_results.json` | 내용 동일(시각 키만 다름) |
| v2 단계 | `tmp/nsi-ws/ENSI/data/processed/study-v2/dl_weekly_timing.json` | 내용 동일(시각 키만 다름) |

**결과: 35/35 동일**(바이트 동일 17, 내용 동일 18). 임시 폴더는 확인 뒤 지웠습니다.

### 테스트

`uv run --all-extras pytest` 532개 통과(새로 커밋한 YouTube v3 수집기 테스트 3개 포함), ruff 통과.

**결론:** 공유 코드 정리와 폴더 정리 뒤에도 2부 지수·검증·그림, 분류기 추론, 1부 §14 연결 분석 결과가 모두 같습니다.
