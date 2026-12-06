# 뉴스를 제대로 재면 서울 집값 예측에 도움이 될까

데이터과학특론 4조 텀프로젝트(이 브랜치: `integrated-term-project`)입니다. 질문은 **"뉴스·여론 심리가 서울 25개 구 아파트값 예측에 도움이 되는가?"**이고, 이 질문을 두 번 시험했습니다.

| 부분 | 무엇을 했나 | 결과 문서 |
|---|---|---|
| **1부** 원래 연구 | 사전등록한 연구 v2입니다. KB 구별 매매가격지수를 목표로 하고, KB 설문·뉴스·유튜브 심리를 더해 표본 밖 예측을 비교했습니다(2020-01부터 매월 재학습, 82개월). | [`docs/research-results.md`](docs/research-results.md) |
| **2부** 탐색적 후속 연구 | 한국은행 이슈노트 2026-21의 신뉴스심리지수(NSI) 방법을 서울 주택시장 뉴스에 옮겼습니다. 관련성 필터, 현재·미래 시점 분리, 중립을 포함한 산식을 쓰고, 분류기는 KLUE-RoBERTa입니다. 계획서를 따로 사전등록했고, 라벨은 전부 AI가 붙였습니다. | [`docs/nsi/results.md`](docs/nsi/results.md) |
| **연결 분석** (§14) | 2부의 NSI를 1부와 같은 릿지 모형·표본·검정에 넣고 뉴스 측정만 바꿔 비교했습니다. 결과를 본 뒤 설계한 사후 분석입니다. | `docs/research-results.md` §14 |

## 결론

**"뉴스 측정이 거칠어서 약했다"는 가설은, 측정만 바꾸고 나머지를 같게 둔 검증에서 지지되지 않았습니다.**

1. **1부 결론은 측정을 바꿔도 같습니다.**
   - 1개월 예측에서 설문(−6.6%)과 뉴스(−6.0%)가 오차를 줄였습니다. 하지만 이는 이미 공개된 KB 주간 시세를 대신 전한 것이었습니다. 그 시세를 넣으면 설문 이득의 53%, 뉴스 이득의 70%가 사라집니다.
   - 끝까지 남은 것은 3개월 설문 심리 효과이고, 2016–2019년에서도 재현됐습니다(p = 0.0054).
   - 뉴스는 제목만, 발췌 포함, 딥러닝, NSI 어느 측정으로 재도 설문 위에 더한 효과가 없었습니다.
2. **NSI의 가치는 선행성입니다.** NSI는 KB 가격전망·거래활발 설문을 1개월 앞섰습니다(AI 라벨, 탐색적). 집값이 뉴스 충격에 반응한다는 증거는 없습니다.
3. **2부의 예측 개선은 측정보다 모형 차이 때문일 가능성이 높습니다.** 2부 모형에서는 설문 위 뉴스 효과가 6개 조합 중 3개에서 유의했습니다. 하지만 같은 NSI를 1부 모형에 넣으면 유의하지 않습니다. 이것은 증명이 아니라 추정입니다.

한계는 다음과 같습니다. 서울만 다룬 회고 분석이고, 인과를 주장하지 않습니다. 2부 라벨은 사람 검증 없이 AI만 붙였습니다. 2부와 연결 분석은 1부 결과를 본 뒤 설계했습니다. 빅카인즈 약관 제21조② 문제도 있습니다. 자세한 내용은 결과 문서의 한계 절에 있습니다.

## 실행

Python 3.12와 uv를 씁니다. 의존성은 `uv.lock`으로 고정했고, 환경은 하나입니다.

```bash
uv sync --all-extras
uv run pytest            # 1부·2부 테스트 전체 (2부는 tests/housing_nsi/)
uv run ruff check .
uv run housing --help        # 1부 CLI (수집·패널·학습)
uv run housing-nsi --help    # 2부 CLI (코퍼스·분류·지수·검증)
```

원자료는 git에 없습니다. 기사 원문, KB 원 값, 유튜브 원문, 라벨, 학습한 모델이 여기에 해당하고, 모두 `data/`와 `artifacts/` 아래에 있는 git 제외 파일입니다. 그래서 이 저장소만으로는 분석 전체를 다시 돌릴 수 없습니다. 공개 가능한 집계는 `public_artifacts/current/`에 있고, 결과 문서의 숫자는 여기서 확인할 수 있습니다. 단계별 재실행 명령은 각 결과 문서의 "재실행" 절에 있습니다.

## 구조

```
src/housing_workbench/   1부: 패널, 뉴스 측정, 연구 v2와 확장(§9–§14), 연결 분석(study_v2_nsi.py)
src/housing_nsi/         2부: 코퍼스 → 관련성·시점·감성 분류 → NSI → 검증(RQ1–RQ6)
tests/                   테스트 (2부는 tests/housing_nsi/)
scripts/                 수집, 공개 집계 패키징, 재실행 스크립트 (목차: scripts/README.md)
docs/                    계획서, 결과, 검증 기록 (2부는 docs/nsi/)
prompts/nsi/             2부 LLM 주석 프롬프트
public_artifacts/current/ 공개 집계 (원문, 식별자 없음)
data/reference/          공개 참조표 (정책 이벤트, 법정동→구)
app.py, web/             처음 목표였던 웹 워크벤치 (선택, docs/workbench-guide.md)
```

## 문서 안내

| 보려는 것 | 문서 |
|---|---|
| **최종 보고서 (기획안 목차대로, 전체 요약)** | [`docs/final-report.md`](docs/final-report.md) |
| 1부 결과와 연결 분석 | [`docs/research-results.md`](docs/research-results.md) |
| 1부 계획서 (사전등록, §13·§14 추가) | [`docs/study-v2-protocol.md`](docs/study-v2-protocol.md), 앞선 개선 계획 [`docs/improvement-protocol.md`](docs/improvement-protocol.md) |
| 2부 계획서·결과·분류기·라벨 보고 | [`docs/nsi/`](docs/nsi/README.md) |
| 자료 출처와 수집 경로 | [`docs/data-sources.md`](docs/data-sources.md), [`docs/data-overview.md`](docs/data-overview.md) |
| 선행연구 | [`docs/literature-review.md`](docs/literature-review.md) |
| 출력 해시와 재실행 검증 | [`docs/study-v2-output-hashes.md`](docs/study-v2-output-hashes.md), [`docs/repo-merge-verification.md`](docs/repo-merge-verification.md) |
| 발표 준비 (통합 전 판) | [`docs/presentation-guide.md`](docs/presentation-guide.md), [`docs/qa-prep.md`](docs/qa-prep.md), [`docs/study-guide.md`](docs/study-guide.md) |
| 웹 워크벤치와 1차 연구(v1) 명령 | [`docs/workbench-guide.md`](docs/workbench-guide.md) |
| 기획안 (이름 가림 추출본) | [`docs/proposal.txt`](docs/proposal.txt) |

## 알아 둘 것

- **옛 해시와 옛 경로:** 계획서와 보고서에는 쓸 당시의 커밋 해시와 경로가 그대로 남아 있습니다. 사전등록 기록이라 고치지 않았습니다.
  - 해시: 2026-12-06 개인정보 정리 때 이력을 다시 써서 모든 해시가 바뀌었습니다. 코드, 자료, 날짜는 그대로입니다. [커밋 해시 대응표](docs/commit-hash-map.md)에서 새 해시를 찾습니다(예: 2부 사전등록 `3a004b3` → `f5be124`).
  - 경로: `housing-nsi/…`, `../housing-nsi/…`, `../term_project` 같은 옛 경로는 [2부 경로 대응표](docs/nsi/README.md)에서 찾습니다.
- **2부의 의도된 차이 하나:** 2부는 구 목록, KB 권역, 법정동 매칭 규칙을 1부 코드에서 가져다 씁니다. 다른 점은 하나입니다. 2부 코퍼스는 중복 기사를 원 제목 문자열로 판정합니다(`housing_nsi.corpus.STRIP_TITLES = False`). 그래서 1부보다 중복 기사 4건이 더 남습니다(1부 계획서 §14.10).
- **테스트 설정 `OMP_NUM_THREADS=1`:** 테스트는 한 프로세스에서 xgboost(1부)와 torch(2부)를 함께 불러오는데, 이 맥에서는 두 라이브러리가 충돌해 멈춥니다. 그래서 `tests/conftest.py`가 테스트에서만 스레드를 1개로 둡니다. 분석 실행에는 영향이 없습니다.
- **비공개 자료는 커밋하지 않습니다.** 기사 원문·제목·ID, 라벨 시트, KB 원 값, 유튜브 원문, `.env`가 그 대상입니다. 에이전트용 규칙은 [`CLAUDE.md`](CLAUDE.md)에 있습니다.
- **유튜브 원자료는 2026-12-06에 지웠습니다**(YouTube API 정책상 2026-12-27 기한). 지운 것은 `data/raw/youtube-*`(댓글·영상·검색 원자료, v1–v3)와, 댓글·영상·채널 ID나 원문이 들어 있던 파생 파일(`*_private.csv`, 라벨링 키트의 유튜브 시트 등)입니다. 월·구 단위 집계와 결과 파일, 공개 집계는 남겨 두었습니다. 그래서 유튜브 분석(§10, §10.2, §15)의 숫자는 결과 문서와 `public_artifacts`로 확인할 수 있지만, 원자료부터 다시 돌릴 수는 없습니다. 댓글 수집 스크립트(`scripts/youtube_comments_v3.py`)는 더 실행하지 않습니다.
