# housing-nsi — 서울 주택시장 뉴스심리지수

한국은행 「언어모형을 활용한 新뉴스심리지수」(BOK 이슈노트 2026-21)의 산출 체계(수집 → 전처리 → 관련성 필터 → 시점 분류 → 감성 분류 → 지수)를 서울 주택시장 뉴스에 옮겨 재현하고, KB 설문 심리·가격·거래와의 관계로 검증하는 연구입니다.

- 계획서(사전 등록): [`docs/protocol.md`](docs/protocol.md)
- 라벨 가이드라인(서울 주택시장판 Box 1): [`docs/labeling-guideline.md`](docs/labeling-guideline.md)
- LLM 주석 프롬프트: [`prompts/annotate-v1.md`](prompts/annotate-v1.md), 가상 예시 [`prompts/examples-v1.json`](prompts/examples-v1.json)
- LLM 파일럿 보고(집계만): [`docs/pilot-report.md`](docs/pilot-report.md)
- LLM 본 배치 보고(집계만): [`docs/main-batch-report.md`](docs/main-batch-report.md)
- LLM 라벨 비용 추정: [`docs/cost-estimate.md`](docs/cost-estimate.md)
- AI 골드 채점(AI 기준): [`docs/gold-score-report.md`](docs/gold-score-report.md)
- 로컬 분류모형 보고·동결(AI·LLM 기준): [`docs/classifier-report.md`](docs/classifier-report.md)
- **결과(지수·RQ1–RQ6, 탐색적): [`docs/results.md`](docs/results.md)**

## 원칙

- 지수는 **로컬 모형**(KLUE-RoBERTa 미세조정, 맥 MPS)으로만 만듭니다. LLM은 학습·검증 라벨 생성에만 쓰고, 유료 호출은 사용자 승인 후에만 합니다(파일럿·본 배치 2026-12-04 실행, 누적 $27.75; 라벨은 AI 골드 관문(§12) 통과 후 학습에 씀).
- 결과를 계산하기 전에 계획과 코드를 커밋합니다. 계획 변경은 날짜를 붙여 덧붙입니다.
- 기사 원문·제목·식별자·라벨·KB 원 값은 git에 넣지 않습니다(`data/`, `artifacts/`는 git 제외).

## 자료

뉴스와 KB 자료는 term_project 루트의 `data/`에서 **읽기만** 합니다(경로는 `HOUSING_NSI_SOURCE`로 바꿀 수 있음). 2부 코드는 그쪽에 아무것도 쓰지 않습니다.

2026-12-05부터 코드는 term_project의 `src/housing_nsi`, 테스트는 `tests/housing_nsi/`에 있고 pyproject·가상환경은 루트 하나를 씁니다. 이 폴더(`housing-nsi/`)에는 계획서·보고서·프롬프트와 git 제외 자료(`data/`, `artifacts/`)가 원래 경로 그대로 남아 있습니다. 통합 전후 결과가 같음을 확인한 기록: [`../docs/repo-merge-verification.md`](../docs/repo-merge-verification.md).

## 사용

아래 명령은 term_project **루트**에서 실행합니다. 경로 인자(`--parts` 등)도 루트 기준입니다.

```bash
uv sync --all-extras         # 1부·2부 공통 환경 (유료 호출 extra는 llm)
uv run --all-extras pytest tests/housing_nsi && uv run ruff check .

uv run housing-nsi status    # term_project 재수집(bigkinds-wide-v2)이 끝났는지
uv run housing-nsi goldset --copy-to ~/Desktop/부동산NSI-골드라벨.xlsx   # 사람 골드 워크북
uv run housing-nsi llm-sample   # LLM 주석 표본 목록 + 길이 통계 (API 호출 없음)
uv run housing-nsi cost         # 비용 시나리오 (API 호출 없음)

# LLM 파일럿 (승인된 유료 호출; uv sync --extra llm --extra analysis)
# 키: ANTHROPIC_API_KEY 환경변수, 또는 git 제외 .env(housing-nsi/ → 루트 순)
uv run housing-nsi pilot calibrate   # 무료 count_tokens로 글자당 토큰 실측
uv run housing-nsi pilot smoke       # 변형별 1회 표준 호출로 요청 형식 확인
uv run housing-nsi pilot submit --cap-usd 15   # 전 요청 토큰 계산 → 최대 비용이 상한 넘으면 중단
uv run housing-nsi pilot wait        # 5분 간격 폴링 → 결과 저장(data/pilot-v1/)
uv run housing-nsi pilot analyze     # 파싱률·분포·프롬프트 간 κ·다수결·실제 비용
uv run housing-nsi pilot score --labeler human --workbook ~/Desktop/부동산NSI-골드라벨.xlsx   # 사람 골드 대비 채점·관문
uv run housing-nsi ai-gold --labeler ai:claude-opus-5-5 --parts housing-nsi/data/goldset-v1/ai_labels/opus_part{1,2,3}.csv   # AI 골드 → 표시된 워크북 사본(§12)
uv run housing-nsi pilot score --labeler ai:claude-opus-5-5 --workbook housing-nsi/data/goldset-v1/부동산NSI-골드라벨_AI라벨-opus.xlsx   # AI 기준 일치도(사람 기준 아님)
uv run housing-nsi main run --cap-usd 300   # 본 배치: 청크 제출·수거, 재실행하면 이어서(미완료 항목만)
uv run housing-nsi main status       # 완료·진행 중·남은 항목, 누적 비용
uv run housing-nsi main analyze      # 파싱률·변형별/기간별 분포·변형 간 분포 검정·비용

# 로컬 모형·지수·검증 (유료 호출 없음; 순서는 docs/results.md §12)
uv run housing-nsi score prepare
uv run housing-nsi classify train|evaluate|freeze
uv run housing-nsi score run && uv run housing-nsi score index
uv run housing-nsi validate rq2|rq5|weekly|rq6|summary|figures
```

`goldset`과 `llm-sample`은 재수집이 끝나기 전에는 실행을 거부하고, 이미 만든 폴더를 덮어쓰지 않습니다.

## 구조

```
src/housing_nsi/   (term_project 루트 기준)
  config.py      경로·기간·seed
  corpus.py      ① 읽기 전용 코퍼스 로더, 재수집 완료 검사
  preprocess.py  ② 바이라인·연락처·저작권 문구 제거
  sampling.py    골드 셋·LLM 표본·10% 검토 표본
  goldset.py     블라인드 골드 워크북(드롭다운)
  index.py       ⑦ (긍정−부정)/(긍정+부정+중립), 평균 100·표준편차 10
  cost.py        배치 비용 계산 (공식 가격표 기준)
  annotate.py    LLM 프롬프트 변형 A–D, 요청 본문, 출력 파싱
  llm.py         Anthropic API: 토큰 계산, 배치 제출·수거, 비용 상한
  agreement.py   프롬프트 간 κ, 다수결, 사람 골드 채점(관문)
  mainbatch.py   본 배치: 청크·원장·상한 검사·결제 오류 중단, 분석
  classify.py    ③④⑥ KLUE-RoBERTa 학습(MiLe·focal·CE), τ 규칙, 지표, TF-IDF 기준선
  evaluate.py    OOT 평가(AI·LLM 기준), 동결 기록
  score.py       코퍼스 과제별 청크 점수, 지수 산출
  districts.py   구 배정(term_project 부록 F 주 규칙)
  market.py      KB·거래량·기준금리 읽기(읽기 전용)
  validate.py    §7 통계: 선행 상관·그레인저·LP·확장창 예측·DM-HLN·위약
  analysis.py    RQ2–RQ6 실행기
  figures.py     발표용 그림(집계만)
  report.py      집계 JSON → 마크다운 표
```
