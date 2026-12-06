# CLAUDE.md: integrated-term-project

이 폴더(또는 이 브랜치의 루트)에서 일하는 에이전트가 따를 규칙입니다. 팀 레포 `main`에 있는 공통 규칙(`AGENTS.md`)과 함께 따릅니다.

## 무엇이 있나
- **1부** (`src/housing_workbench`): 뉴스·KB 설문·유튜브 심리로 서울 25개 구 아파트값 표본 밖 예측. 연구 v2는 사전등록했습니다(`docs/study-v2-protocol.md`).
- **2부** (`src/housing_nsi`, 문서 `docs/nsi/`): 한국은행 이슈노트 2026-21의 신NSI 방법을 서울 주택시장 뉴스에 옮긴 탐색적 후속 연구. 계획서를 따로 사전등록했습니다.
- **연결 분석** (`src/housing_workbench/study_v2_nsi.py`): 2부의 NSI를 1부와 같은 릿지 모형에 넣어 비교했습니다(계획서 §14).
- **결과:** `docs/research-results.md`(1부·연결 분석), `docs/nsi/results.md`(2부)
- **검증 기록:** `docs/repo-merge-verification.md`, `docs/commit-hash-map.md`

## 실행
```bash
uv sync --all-extras          # Python 3.12, 하나의 환경
uv run pytest                 # 전체 테스트
uv run ruff check .
uv run housing-nsi --help     # 2부 명령
```
원자료(`data/raw`, `data/processed`, `data/nsi` 등)는 git에 없습니다. 그래서 테스트와 공개 집계(`public_artifacts/current/`)만으로는 분석 전체를 다시 돌릴 수 없습니다.

## 지킬 것
- **사전등록 문서를 고치지 않습니다.** 계획서(`docs/study-v2-protocol.md`, `docs/nsi/protocol.md`)와 결과 문서의 기존 본문을 다시 쓰지 않습니다. 바꿀 것이 있으면 날짜를 붙인 새 절로 덧붙입니다.
- **동결된 분석 코드와 상수를 바꾸지 않습니다.** 시드, 임계값, 손실 함수, 표본이 그 대상입니다. 바꾸면 기록된 출력 해시(`docs/study-v2-output-hashes.md`)와 결과가 맞지 않게 됩니다. 리팩터링을 하면 `scripts/verify_repo_merge.py`로 결과가 같은지 증명합니다.
- **AI 라벨을 사람 라벨이라고 쓰지 않습니다.** 2부의 학습 라벨과 정답은 모두 AI가 붙였습니다. 성능은 "AI 기준 일치도"로만 씁니다.
- **사후 분석은 사후 분석이라고 씁니다.** 2부와 연결 분석은 탐색적 분석이고, 확증이라고 쓰지 않습니다.
- **비공개 자료를 커밋하지 않습니다.** 기사 원문·제목·ID, 라벨 시트, KB 원 값, 유튜브 원문, `.env`가 그 대상입니다. 공개 자료는 집계만 둡니다.
- **유료 호출은 묻고 합니다.** LLM Batch API를 다시 돌리려면 사람의 승인을 먼저 받습니다.
- **옛 해시는 대응표로 찾습니다.** 문서에 적힌 커밋 해시는 2026-12-06 이전의 옛 해시입니다. `docs/commit-hash-map.md`에서 새 해시를 찾습니다.
- **테스트 설정은 그대로 둡니다.** `tests/conftest.py`의 `OMP_NUM_THREADS=1`은 xgboost와 torch가 같은 프로세스에서 충돌하지 않게 하는 설정이므로 지우지 않습니다.
