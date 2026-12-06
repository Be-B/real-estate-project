# scripts 목차

스크립트는 한 폴더에 둡니다. 결과 문서와 계획서가 이 경로를 그대로 인용하고, 매일 도는 유튜브 수집도 이 경로를 쓰기 때문에 하위 폴더로 옮기지 않았습니다. 모든 스크립트는 저장소 루트에서 `uv run python scripts/<이름>`으로 실행합니다.

## 수집 (원자료 → `data/raw`, git 제외)
| 스크립트 | 하는 일 |
|---|---|
| `bigkinds_collector.mjs`, `bigkinds_run.mjs`, `bigkinds_browser_bridge.js`, `bigkinds_project_export.js` | 로그인한 빅카인즈 공식 화면에서 내보내기 받기(브라우저 자동화) |
| `receive_browser_export.py` | 브라우저 내보내기 파일 받기(로그인 정보는 복사하지 않음) |
| `bigkinds_inventory.py` | 받은 빅카인즈 파일의 행 수·SHA-256 검증과 채택 |
| `bigkinds_wide_project.py`, `bigkinds_location_project.py` | 넓힌 검색어 내보내기(부록 J), 위치 개체명(부록 F)만 남기기 |
| `import_molit_csv.py` | 국토부 실거래가 공개시스템 CSV를 이력 스냅숏으로 변환 |
| `youtube_comments_v3.py` | 유튜브 공개 댓글 전체 수집(공식 API, §10.2 확대 표본). 매일 할당량이 풀리면 이어 받음 |

## 1차 연구 파이프라인
| 스크립트 | 하는 일 |
|---|---|
| `news_pipeline.py` | 빅카인즈 전체 내보내기를 검증한 뒤 고정 뉴스 실험 실행(v1) |
| `package_public.py` | 검토한 구·월 집계와 시험 출력만 `public_artifacts/`로 패키징 |
| `export_web_data.py` | 공개 집계를 웹(`web/`)용 JSON으로 내보내기 |

## 공개 집계 패키징: 개선 계획서 부록 (`docs/improvement-protocol.md`)
| 스크립트 | 부록 |
|---|---|
| `package_history_extension.py` | A: 2011년부터 이력 확장 |
| `package_llm_tone.py` | B: LLM 제목 라벨 |
| `package_plan_tests.py`, `package_youtube_llm.py` | C: RQ3 상호작용·KPI, 유튜브 댓글 LLM 라벨(C.7) |
| `package_effect_bounds.py`, `package_dong_matching.py` | D: 효과 상한(D.1), 법정동 매칭(D-2) |
| `package_opinion_only.py` | E: 뉴스만·유튜브만 모형 |
| `package_location_matching.py` | F: 빅카인즈 위치 개체명으로 구 배정 |
| `package_sopmi.py` | G: SO-PMI 자동 사전 |
| `package_appendix_h_core.py`, `package_appendix_h_ts.py` | H: 형식 검정·방향(1–5), 검색 관심·시계열·정책 이벤트(6–8) |
| `package_signal_search.py` | I: 사전등록 신호 탐색(FDR 10%) |
| `package_appendix_j.py` | J: 넓힌 검색어와 로컬 제목 분류기(J1), 발췌 논조(J2) |
| `package_district_effects.py` | L: 구별 효과와 구 특성 |
| `package_horizons.py`, `package_feature_groups.py`, `package_news_classifier.py`, `package_eda_extras.py`, `package_youtube_aux.py` | 탐색 분석: 6·12개월, 군집·정책 변수군, 한국어 뉴스 분류기, STL·SHAP, 유튜브 보조 |

## 공개 집계 패키징: 연구 v2 (`docs/study-v2-protocol.md` → `public_artifacts/current/study_v2.json`)
| 스크립트 | 절 |
|---|---|
| `package_study_v2.py` | 주 결과 |
| `package_study_v2_replication.py` | §9 2016–2019 재현 |
| `package_study_v2_youtube.py`, `package_study_v2_youtube_expanded.py` | §10 유튜브 Q4, §10.2 확대 표본 |
| `package_study_v2_classic.py` | §11 ARIMA·Prophet 기준선, DBSCAN |
| `package_study_v2_more.py` | §12 RQ5–RQ8, 사람 라벨 키트 |
| `run_study_v2_excerpt.sh`, `package_study_v2_excerpt.py` | §13 제목+발췌 재분석 (실행, 패키징) |
| `run_study_v2_bridge.sh`, `package_study_v2_bridge.py` | §14 연결 분석 (실행, 패키징) |

## 검증
| 스크립트 | 하는 일 |
|---|---|
| `verify_repo_merge.py` | 레포 통합·정리 뒤 2부와 §14 결과가 같은지 다시 계산해 해시 비교(`docs/repo-merge-verification.md`) |

2부(NSI)의 단계는 스크립트가 아니라 `uv run housing-nsi <명령>`으로 실행합니다(`docs/nsi/README.md`).
