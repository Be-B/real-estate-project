# housing-nsi — 서울 주택시장 뉴스심리지수

한국은행 「언어모형을 활용한 新뉴스심리지수」(BOK 이슈노트 2026-21)의 산출 체계(수집 → 전처리 → 관련성 필터 → 시점 분류 → 감성 분류 → 지수)를 서울 주택시장 뉴스에 옮겨 재현하고, KB 설문 심리·가격·거래와의 관계로 검증하는 연구입니다.

- 계획서(사전 등록): [`docs/protocol.md`](docs/protocol.md)
- 라벨 가이드라인(서울 주택시장판 Box 1): [`docs/labeling-guideline.md`](docs/labeling-guideline.md)
- LLM 주석 프롬프트(아직 호출하지 않음): [`prompts/annotate-v1.md`](prompts/annotate-v1.md)
- LLM 라벨 비용 추정: [`docs/cost-estimate.md`](docs/cost-estimate.md)

## 원칙

- 지수는 **로컬 모형**(KLUE-RoBERTa 미세조정, 맥 MPS)으로만 만듭니다. LLM은 학습·검증 라벨 생성에만 쓰고, 유료 호출은 사용자 승인 후에만 합니다.
- 결과를 계산하기 전에 계획과 코드를 커밋합니다. 계획 변경은 날짜를 붙여 덧붙입니다.
- 기사 원문·제목·식별자·라벨·KB 원 값은 git에 넣지 않습니다(`data/`, `artifacts/`는 git 제외).

## 자료

뉴스와 KB 자료는 형제 저장소 `../term_project`에서 **읽기만** 합니다(경로는 `HOUSING_NSI_SOURCE`로 바꿀 수 있음). 이 저장소는 그쪽에 아무것도 쓰지 않습니다.

## 사용

```bash
uv sync                      # 기본 + 개발 의존성
uv run pytest && uv run ruff check .

uv run housing-nsi status    # term_project 재수집(bigkinds-wide-v2)이 끝났는지
uv run housing-nsi goldset --copy-to ~/Desktop/부동산NSI-골드라벨.xlsx   # 사람 골드 워크북
uv run housing-nsi llm-sample   # LLM 주석 표본 목록 + 길이 통계 (API 호출 없음)
uv run housing-nsi cost         # 비용 시나리오 (API 호출 없음)
```

`goldset`과 `llm-sample`은 재수집이 끝나기 전에는 실행을 거부하고, 이미 만든 폴더를 덮어쓰지 않습니다.

## 구조

```
src/housing_nsi/
  config.py      경로·기간·seed
  corpus.py      ① 읽기 전용 코퍼스 로더, 재수집 완료 검사
  preprocess.py  ② 바이라인·연락처·저작권 문구 제거
  sampling.py    골드 셋·LLM 표본·10% 검토 표본
  goldset.py     블라인드 골드 워크북(드롭다운)
  index.py       ⑦ (긍정−부정)/(긍정+부정+중립), 평균 100·표준편차 10
  cost.py        배치 비용 계산 (공식 가격표 기준)
```
