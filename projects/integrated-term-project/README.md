# 서울 주거 의사결정 워크벤치

서울 아파트 가격·금리·뉴스를 살펴보고, **지금 매수와 전세 2년 뒤 매수**의 비용을 같은 조건에서 비교하는 데이터과학 텀 프로젝트입니다. 연구 결과를 다른 사람도 브라우저에서 탐색할 수 있는 웹 워크벤치를 목표로 합니다.

현재는 **서울 전체 실데이터·클릭 가능한 구 지도·고정 모델 비교·분석 진단·비용 시뮬레이션이 동작하는 로컬 웹 앱**입니다. 기본 실행은 검토한 `public_artifacts/current`(`seoul-full-research-v2`)를 읽습니다. 국토부 상세 매매·전월세 7,700개 구·월 조회와 BigKinds 2014-01~2026-10의 154개월 수집을 완료했습니다. 공개 패키지는 25개 구 × 154개월의 집계 3,850행, 415,685건의 정제 기사에서 만든 월 집계·토픽, 14개 고정 모델 설정의 평가 결과만 포함합니다. 기사 원문과 인증값은 포함하지 않습니다. 유튜브 지표는 v1 보조 분석과 연구 v2 §10(Q4)에서 탐색적으로만 분석했고, 공개 산출물에는 집계 통계만 둡니다. 외부 호스팅 배포는 하지 않았습니다.

## 저장소 구성 (두 연구 통합, 2026-12-05)

이 저장소에는 발표의 두 부분이 함께 들어 있습니다.

| 부분 | 위치 | 내용 | 결과 문서 |
|---|---|---|---|
| 1부: 설문·뉴스·유튜브 심리와 구별 집값 예측 | 루트 (`src/housing_workbench`) | 연구 v1·v2, §13 제목+발췌, §14 연결 분석 | [`docs/research-results.md`](docs/research-results.md) |
| 2부: 한국은행 新NSI 재현 | 루트 `src/housing_nsi`, 문서 [`docs/nsi/`](docs/nsi/README.md), 프롬프트 `prompts/nsi/` | 관련성·시점·감성 분류(KLUE-RoBERTa) → 서울 NSI, RQ1–RQ6 | [`docs/nsi/results.md`](docs/nsi/results.md) |
| 연결 분석(§14) | 루트 `study_v2_nsi.py` | 1부 v2 Ridge 파이프라인에 NSI·NSI-U·ENSI를 넣어 비교 | `docs/research-results.md` §14 |

- **환경 하나:** 2026-12-05부터 pyproject·uv.lock·가상환경이 하나입니다. `housing_workbench`와 `housing_nsi` 두 패키지가 같은 배포본에 들어 있고, `uv sync --all-extras` 한 번이면 두 부분이 모두 실행됩니다. 테스트도 `uv run --all-extras pytest` 한 번(2부 테스트는 `tests/housing_nsi/`)이고, 2부 명령은 루트에서 `uv run housing-nsi …`로 실행합니다.
- **폴더 하나:** 2026-12-06부터 2부도 루트 구조를 씁니다. 문서는 `docs/nsi/`, 프롬프트는 `prompts/nsi/`, git 제외 자료는 `data/nsi/`·`artifacts/nsi/`입니다. 2부는 루트의 `data/raw`(BigKinds·KB)를 읽기만 하고, 연결 분석은 `data/nsi/scores-v1`·`index-v1`을 읽기만 하며 입력 해시를 계획서 §14.1과 대조합니다.
- **공유 코드:** 2부의 구 목록, KB 권역, 법정동 매칭, 위치 개체명 규칙, KB·패널 경로는 1부(`housing_workbench`) 것을 그대로 가져다 씁니다. 일부러 다르게 둔 것은 하나입니다. 2부 코퍼스는 같은 날짜·같은 제목 중복을 원 제목 문자열로 판정합니다(`housing_nsi.corpus.STRIP_TITLES = False`). 1부는 제목 앞뒤 공백을 지운 뒤 판정해서 중복 기사 4건이 더 빠집니다(1부 계획서 §14.10).
- **재실행 확인:** 환경 통합(12-05)과 폴더 정리(12-06) 뒤 2부·연결 분석 결과가 바뀌지 않았음을 다시 계산해 확인한 기록은 [`docs/repo-merge-verification.md`](docs/repo-merge-verification.md)에 있습니다.

**옛 해시·옛 경로.** 계획서와 보고서에는 쓸 당시의 해시와 경로가 그대로 남아 있습니다. 사전 등록 기록이라 고치지 않고, 대응표로 찾습니다.
- 커밋 해시: 2026-12-06 개인정보 정리 때 이력을 다시 쓰면서 모든 해시가 바뀌었습니다(작성자 정보, 팀원 이름, 원본 기획안 PDF 제거; 코드·자료·날짜는 그대로). 옛 해시(예: 2부 사전 등록 `3a004b3`, 동결 `22f5ccb`)는 [커밋 해시 대응표](docs/commit-hash-map.md)에서 찾습니다. 2부의 통합 전 이력만 보려면 `git log 3cb1f74^2`를 씁니다.
- 경로: `housing-nsi/docs/…`·`housing-nsi/data/…`·`../housing-nsi/…`·`../term_project` 같은 옛 경로는 [2부 경로 대응표](docs/nsi/README.md#경로-대응표-2026-12-06-폴더-정리)에서 지금 위치를 찾습니다.

**테스트 설정 `OMP_NUM_THREADS=1`.** 테스트는 한 프로세스에서 1부의 xgboost와 2부의 torch를 함께 불러옵니다. 이 맥에서는 두 라이브러리의 OpenMP 런타임이 동시에 올라가면 segfault나 교착이 생겨서, `tests/conftest.py`가 테스트에서만 OpenMP를 한 스레드로 둡니다. 분석 파이프라인은 한 프로세스에서 두 라이브러리를 함께 쓰지 않으므로 결과와는 관계없습니다.

## 실행

Python 3.12와 uv를 기준으로 검증했습니다. 의존성 버전은 `uv.lock`으로 고정합니다.

```bash
uv sync --python 3.12
uv run streamlit run app.py
```

브라우저에서 `http://localhost:8501`을 엽니다. SSH로 연결한 Mac에서 실행하고 다른 기기로 볼 때는 아래처럼 실행한 뒤 같은 네트워크 또는 Tailscale의 Mac 주소에 `:8501`을 붙여 접속할 수 있습니다. Tailscale 주소는 같은 tailnet에 연결된 기기에서 접근합니다.

```bash
uv run streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

구·기간·화면과 비용 비교 입력은 URL에 보존됩니다. 모든 예시 화면과 다운로드에는 예시 표시를 넣으며, 미학습 모델의 성능·예측 숫자는 생성하지 않습니다.

합성 예시만 확인하려면 `HOUSING_DEMO=1 uv run streamlit run app.py`를 사용합니다. 명시적인 `HOUSING_ARTIFACT_DIR`가 있으면 그 경로가 우선합니다.

### 새 웹(발표용)

`web/`은 분석 단계를 0~9 순서로 보여 주는 발표용 프런트엔드입니다(Vite + React + TypeScript + Tailwind). Streamlit 앱과 같은 공개 패키지를 읽으며, 기존 앱은 그대로 둡니다. Node 20 이상이 필요합니다.

```bash
uv run python scripts/export_web_data.py   # public_artifacts/current → web/public/data/*.json
cd web
npm ci
npm run build                              # 타입 검사 + dist/ 생성
npm run preview -- --host 0.0.0.0 --port 5173
```

`http://localhost:5173/#/step/0`을 엽니다(개발 중에는 `npm run dev`). 단계마다 `#/step/N` 주소가 있고, ←/→ 키로 이동합니다. `F` 또는 “발표 모드” 버튼은 전체 화면·큰 글씨로 바꾸며 `Esc`로 끝냅니다. 상단의 “탐색 모드”(`#/explore/market` 등)는 질의응답용 지도·시계열·모델 표와 CSV 내려받기입니다. 관심 구, 지도 지표·월, 비용 계산 입력은 주소의 쿼리로 남아 그대로 공유할 수 있습니다. 검증은 `npm run lint`, `npm run test`(비용 계산의 Python 일치와 게시 수치 재현)입니다. 웹에는 월 집계와 지표만 들어가며 기사·댓글 원문과 ID는 내보내지 않습니다.

## 문서

- 원본 기획안(18쪽 PDF)은 팀원의 이름·직무가 있어 2026-12-06 저장소와 커밋 이력에서 뺐습니다. 아래 추출본은 이름을 팀원A–C로, 직무를 [비공개]로 가렸습니다.
- [기획안 추출 텍스트](docs/proposal.txt): 요구사항의 위치를 인용하기 위한 원문 추출본입니다.
- [구현 계획](.omx/plans/workbench-plan.md): 범위, 분석 설계, 단계별 산출물과 완료 기준입니다.
- [화면·사용성 설계](DESIGN.md): 방문자 흐름, 화면 구성, 디자인과 접근성 기준입니다.
- [공식 데이터 수집 경로](docs/data-sources.md): API 제공 여부, 키 신청, 정확한 endpoint와 검증 범위입니다.
- [표준 패널 형식](docs/panel-format.md): 기존 CSV를 웹 화면에 연결하는 열·단위 계약입니다.
- [실제 수집 목록과 무결성 정보](docs/data-inventory.json): 수집 기간·행 수·누락·집계 checksum입니다.
- [뉴스 수집 inventory](docs/news-inventory.json): BigKinds 기간별 파일·행 수·SHA-256과 연속성 검증 결과입니다.
- [최종 연구 결과](docs/research-results.md): 데이터 범위, 모델·뉴스 결과, 해석과 남은 한계를 한 문서에 정리했습니다.
- 연구 v2(KB 지수·설문 심리·학습한 뉴스 분류기, 2026-11-30 사전 등록): [계획서](docs/study-v2-protocol.md), 결과는 [연구 결과](docs/research-results.md)의 "연구 v2" 절, 공개 집계는 `public_artifacts/current/study_v2.json`입니다. 재실행은 `uv run --all-extras python -m housing_workbench.study_v2 {table,base,sentiment,placebo,weekly-news,weekly,analyze}`를 순서대로, 이어서 `uv run --all-extras python -m housing_workbench.study_v2_robustness {news,run}`입니다(KB 원 파일·기사 원문 필요, 전체 명령은 연구 결과 "재실행").
- 연구 v2 §9–§10(2016–2019 서울 재현 C2, 강한 가짜 변수 검사, 넓힌 α, 딥러닝 분류기, 주간 시점 검사, 유튜브 Q4): 결과는 [연구 결과](docs/research-results.md)의 "§9 재현"~"§10 유튜브" 절, 공개 집계는 `study_v2.json`의 `replication`·`extensions`·`youtube` 키입니다. 위 단계 뒤에 순서대로 실행합니다.

```bash
uv run --all-extras python -m housing_workbench.study_v2_replication real
uv run --all-extras python -m housing_workbench.study_v2_replication placebo --jobs 8   # §9.2, 200번
uv run --all-extras python -m housing_workbench.study_v2_replication analyze
uv run --all-extras python -m housing_workbench.direction_dl train --files-list <넓힌 검색어 기사 파일 목록> --labels <부록 B 주석 라벨 파일> --output data/processed/direction-dl-v1
uv run --all-extras python -m housing_workbench.direction_dl score --files-list <넓힌 검색어 기사 파일 목록> --labels <부록 B 주석 라벨 파일> --dictionary data/reference/seoul_dong_to_gu.csv --output data/processed/direction-dl-v1
uv run --all-extras python -m housing_workbench.study_v2_extensions q2 --index dl=data/processed/direction-dl-v1/district_month_index.csv
uv run --all-extras python -m housing_workbench.study_v2_extensions weekly-timing --files-list <넓힌 검색어 기사 파일 목록> --dictionary data/reference/seoul_dong_to_gu.csv
uv run --all-extras python -m housing_workbench.study_v2_extensions analyze
uv run --all-extras python -m housing_workbench.study_v2_youtube index
uv run --all-extras python -m housing_workbench.study_v2_youtube real
uv run --all-extras python -m housing_workbench.study_v2_youtube placebo --jobs 8
uv run --all-extras python -m housing_workbench.study_v2_youtube analyze
uv run --all-extras python scripts/package_study_v2.py   # → public_artifacts/current/study_v2.json
```

`direction_dl`은 고정 revision의 공개 `klue/roberta-base` 가중치를 내려받아 맥 MPS에서 학습합니다. `study_v2_youtube`는 이미 받은 비공개 `data/raw/youtube-study-v2`(2026-12-27 삭제·갱신 기한)만 읽고 새로 수집하지 않습니다. 자막 수집 도구(비공식 `youtube-transcript-api`)는 선택 extra `youtube-content`로 분리했고 위 분석 단계는 이것을 쓰지 않습니다. `--all-extras`는 이 extra도 설치하므로, 설치하지 않으려면 필요한 extra만 `--extra`로 지정합니다. 자막은 29/294개에서 수집이 차단됐고 분석에 쓰지 않았습니다([자료 출처](docs/data-sources.md) §5).

## 만들려는 경험

1. 관심 구와 기준 월을 고르고 가격·전세가율·금리·뉴스 흐름을 함께 봅니다.
2. 가격·금리만 쓴 모델과 뉴스 변수를 더한 모델을 동일한 평가 기간에서 비교합니다.
3. 매수가·대출·금리·전세보증금 등의 가정을 바꿔 2년 비용 차이와 예측 결과를 비교합니다.
4. 사용한 데이터의 시점, 표본 수, 오차와 한계까지 확인하고 결과 링크를 공유합니다.

현재 지도는 가격·전세가율·거래 수를 월별로 색상 비교하고, 구를 클릭하면 사이드바와 차트의 관심 구가 함께 바뀝니다. 지도 지표와 기준 월도 URL에 포함합니다. 저거래·결측·미수집은 회색 계열로 구별하며 표로도 확인할 수 있습니다. 별도 지도 API 키나 배경 타일 요청은 필요하지 않습니다. 경계는 [KOSTAT 2013 / southkorea·seoul-maps](https://github.com/southkorea/seoul-maps) 단순화 자료이며 기준 연도·라이선스·고정 commit은 `assets/seoul_gu.source.json`에 기록했습니다.

## 현재 고정 실험 결과의 해석

현재 24개월 회고 시험은 요청한 2022-01~2024-10의 850개 구·월 중 성숙 정답·과거 변동률을 갖춘 **748행**을 공통 평가합니다. 34개 월이 모두 일부 구에서 포함되지만 모든 구·월이 완전한 표본은 아닙니다. 가격 결측 등으로 정답이 없는 58행과 기준선의 과거값이 없는 44행은 제외했습니다.

| 변수군 | 고정 설정 | MAE(%p) |
| --- | --- | ---: |
| 기준선 | 과거 평균 | 23.193 |
| 기준선 | 직전 변동률 지속 | 30.299 |
| S0 | 선형회귀 | 28.337 |
| S0 | 랜덤포레스트 | 18.992 |
| S0 | XGBoost | 20.018 |
| B0 | 선형회귀 | 63.679 |
| B0 | 랜덤포레스트 | 51.107 |
| B0 | XGBoost | 47.890 |
| B1 | 선형회귀 | 62.938 |
| B1 | 랜덤포레스트 | 50.425 |
| B1 | XGBoost | 46.073 |
| B2 | 선형회귀 | 62.548 |
| B2 | 랜덤포레스트 | 50.589 |
| B2 | XGBoost | 45.282 |

S0는 `가격·전세가율·금리 + 구`, B0는 거래량·6/12개월 수익률·금리 변화·건축연령 파생 변수를 추가한 변수군입니다. B1은 기사 수·가격 방향 점수, B2는 학습 기간에서만 적합한 토픽 비중을 더합니다. S0 랜덤포레스트가 18.992%p로 가장 낮았지만, 이미 holdout을 본 뒤 추가한 변수군의 **사후 탐색 결과**이므로 독립적인 성능 확인이 아닙니다. 뉴스 추가는 같은 모델의 B0보다 일부 오차를 낮췄어도 과거 평균과 S0보다 컸습니다. 고정 설정 회고 분석이며 예측 구간·최종 모델 채택·매수 권고를 제공하지 않습니다.

모델과 과거 평균의 월별 오차 차이는 구별 행을 월 안에서 먼저 평균한 뒤 24개월 블록으로 평가합니다. 시험 기간이 34개월이라 유효 비중첩 블록이 1개뿐이므로 95% 신뢰구간을 만들지 않았습니다. 행 수 748개를 독립 표본으로 간주해 신뢰구간을 부풀리지 않습니다.

별도로 **학습 구간 반복 검증**을 실행했습니다. 2022-01 이전에 정답까지 확인할 수 있었던 구간만 사용하며, 매 회 전처리와 모델을 새로 적합합니다. 6개월 구간 5회 중 2회는 purge 후 학습 월이 24개 미만이라 제외했고, 2018-06~2019-11의 3회·442행을 평가했습니다. 마지막 정답의 가용 월은 2021-12입니다.

| 고정 설정 | 반복 검증 합산 MAE(%p) | 과거 평균보다 낮은 오차 회수 |
| --- | ---: | ---: |
| 과거 평균 기준선 | 29.381 | — |
| S0 랜덤포레스트 | 27.488 | 2/3 |
| S0 XGBoost | 27.409 | 2/3 |
| B0 랜덤포레스트 | 27.119 | 2/3 |
| B0 XGBoost | 27.550 | 2/3 |
| B1 XGBoost | 27.117 | 2/3 |
| B2 XGBoost | 28.040 | 2/3 |

반복 검증에서 B1 XGBoost는 B0보다 0.433%p 낮았지만 B2 XGBoost는 0.490%p 높아 토픽의 개선이 일관되지 않았습니다. 기존 holdout 결과를 이미 확인한 뒤 구성한 **탐색 진단**이며, 미열람 최종 시험이나 튜닝 결과가 아닙니다. 검증 기준 월은 겹치지 않지만 24개월 목표 기간은 겹칠 수 있어 독립 표본이나 유의성 검정으로 해석하지 않습니다. 합산 오차는 평가 행 수로 가중하며 신뢰구간을 추정하지 않았습니다. 웹의 실험 비교 화면에서 전체 설정의 회차별 오차·기간·제외 사유를 확인할 수 있습니다.

## 구현 방향

현재 웹은 **Streamlit + Plotly + pandas + requests**로 동작합니다. scikit-learn·SciPy/statsmodels·XGBoost는 `analysis`, Kiwi 형태소 분석은 `text` 선택 의존성입니다. 웹의 `분석 결과` 화면은 목표 분포·상관, 금리 구간별 결측, 학습 구간 전용 수치형 OLS·VIF·QQ/잔차·Shapiro/Breusch–Pagan/ACF, RF/XGBoost 변수군별 permutation 재적합 검증, 구 군집과 세그먼트 오차를 보여 줍니다. 이 OLS는 구 고정효과가 없는 설명용 진단으로 예측 파이프라인과 다르며, 시계열 의존성을 보정하지 않은 p값은 참고값입니다.

```mermaid
flowchart LR
    A[실거래·금리·뉴스 원본] --> B[품질 점검·시점 정렬]
    B --> C[구 × 월 패널]
    C --> D[시간 분할·학습·평가]
    D --> E[공개 가능한 집계·예측 산출물]
    E --> F[웹 탐색·비교·비용 시뮬레이션]
```

팀원의 수집·학습 작업과 방문자의 조회를 분리합니다. 공개 웹은 검증된 산출물을 읽고, 비용 가정에 따른 계산만 수행하도록 설계합니다. 데이터가 아직 없는 화면에는 빈 상태를 표시하며, 예시 데이터를 쓰는 경우 모든 화면에 예시임을 표시합니다.

## API로 원본 가져오기

국토부는 공공데이터포털에서 **일반 매매·상세 매매·전월세를 필요한 서비스별로 활용신청**합니다. ECOS는 한국은행 API 포털에서 키를 발급받습니다. 키는 `.env.example`의 이름으로 Git에서 제외한 프로젝트 `.env`에 설정합니다. export된 환경변수가 있으면 `.env`보다 우선합니다. 실제 키는 서버에서만 사용하며 화면·다운로드·요청 로그에 출력하지 않습니다.

- `DATA_GO_KR_SERVICE_KEY`: 국토부 매매·전월세. URL-encoded/decoded 키 모두 한 번만 인코딩하도록 처리합니다.
- `ECOS_API_KEY`: 한국은행 ECOS.
- `YOUTUBE_API_KEY`: 보조 분석용. 키 인증과 제한된 상위 댓글 수집 명령을 구현했습니다. 실제 연구 대상 채널·영상 코호트는 아직 수집하지 않았습니다.

키 값을 명령 인자로 넘기지 않습니다. 설정 여부는 아래 명령으로 확인합니다.

```bash
uv run housing sources
uv run housing fetch-molit --kind sale --gu 11680 --month 202410
uv run housing fetch-molit --kind sale --sale-service detailed --gu 11680 --month 202410
uv run housing fetch-molit --kind rent --gu 11680 --month 202410
uv run housing fetch-ecos --start 201401 --end 202610
```

월·구는 원하는 범위로 바꿉니다. 각 명령은 전체 페이지를 수집해 `data/raw/` 아래에 시각이 붙은 JSON snapshot을 저장합니다. 키가 없거나 응답이 잘못되면 실패하며, 오류를 거래 0건으로 처리하지 않습니다. 기존 파일은 덮어쓰지 않습니다.

## 장기 이력 → 패널 → 초기 모델 비교

상세 매매·전월세를 구·월별로 저장하고, 같은 명령을 다시 실행하면 성공한 파일을 재사용합니다. 실패한 조회는 0건으로 바꾸지 않고 재시도 대상으로 남깁니다. 기본 병렬도는 3이며 서비스의 신청 계정 쿼터에 맞춰 범위를 조정합니다.

```bash
uv run housing collect-history --start 201401 --end 202610 --sale-service detailed --workers 3 --output data/raw/seoul-history-201401-202610
```

집계 명령은 한 번에 한 구만 원본 메모리에 올립니다. 아래 `rates.json`에는 `fetch-ecos`로 저장한 실제 파일 경로를 지정합니다.

```bash
uv run housing build-history --history data/raw/seoul-history-201401-202610 --rates path/to/rates.json --start 201401 --end 202610 --run-id seoul-panel-v1 --output artifacts/seoul-panel-v1
```

기본 면적대는 **60㎡ 이상 85㎡ 미만**입니다. `--min-area`, `--max-area`, `--min-trades`로 바꿀 수 있습니다. 매매 해제·직거래와 월세를 제외하고, 표본 5건 미만 월의 가격은 결측으로 둡니다. 전세가율은 같은 면적대의 매매·전세 중위 면적당 가격 비율이며, 서로 다른 거래 구성의 영향을 받을 수 있습니다. 준공 전 계약의 미래 건축연도는 음수 건축연수로 사용하지 않습니다.

```bash
uv sync --extra analysis --extra text --python 3.12
uv run --extra analysis --extra text housing train --bundle artifacts/seoul-panel-v1 --test-start 2022-01 --test-end 2024-10 --horizon 24 --rolling-folds 5 --rolling-months 6 --feature-ablation --run-id seoul-models --output artifacts/seoul-models
uv run --extra analysis --extra text housing analyze --bundle artifacts/seoul-models --run-id seoul-research --output artifacts/seoul-research
HOUSING_ARTIFACT_DIR=artifacts/seoul-research uv run streamlit run app.py
```

macOS에서 XGBoost의 OpenMP 런타임이 없으면 `brew install libomp`가 필요합니다. 현재 Mac에는 설치하고 실행을 확인했습니다.

학습량이 커지면 GPU를 사용합니다. 현재 Mac의 Apple M4 Pro GPU는 Metal을 지원하지만, [XGBoost GPU 학습](https://xgboost.readthedocs.io/en/stable/gpu/index.html)은 NVIDIA CUDA가 필요하므로 기존 표형 모델은 CPU로 실행했습니다. 향후 PyTorch 기반 텍스트·신경망 분석을 추가할 때는 [MPS 장치](https://docs.pytorch.org/docs/stable/notes/mps.html)의 실제 사용 가능 여부를 확인하고 로컬 GPU를 우선 사용합니다. 현재 PyTorch 설치나 GPU 학습을 수행한 상태는 아닙니다.

학습 명령은 6·12·24개월 목표와 기본 1개월 공표 지연 **가정**을 지원합니다. 각 학습 라벨은 시험 시작 전에 정답이 확인 가능한 경우만 쓰며, 모델들은 같은 성숙 라벨과 과거 변동률이 있는 시험 표본으로 비교합니다. 최소 24개 학습 월과 2개 시험 월이 필요합니다.

기본 명령은 **고정 설정 단일 holdout 회고 분석**이며, `--rolling-folds`를 지정하면 시험 이전의 반복 검증 진단을 추가합니다. `--rolling-folds 0`은 기존 동작을 유지합니다. 공표 지연과 정답 성숙도를 반영해 구성 가능한 구간 수와 제외 이유를 기록하며, 2회 미만이면 실패합니다. 각 회차의 개별 예측과 지표는 로컬 산출물의 `rolling_audit/`, 공개 가능한 요약은 manifest에 저장합니다.

현재 snapshot으로 과거 당시의 신고 이력을 복원했다고 주장하지 않습니다. 튜닝·최종 모델 선택·미래 예측 구간은 제공하지 않습니다. 학습·시험 구·월 행에서 뉴스량과 방향 지수가 함께 있는 비율이 각각 80% 이상일 때만 B1을 만듭니다. 이는 기사 점수 비율이나 감성 측정 정확도 기준이 아닙니다. 기사 중 점수를 확인한 비율은 별도로 기록하며, 방향 지수는 해당 표현이 있는 일부 제목의 미검증 대리 지표입니다. B2 토픽은 각 fold의 학습 기간에서 따로 적합합니다. 합성 예시 패널은 이 학습 명령이 거부합니다.

이미 표준화한 CSV를 가져오는 경로도 지원합니다.

```bash
uv run housing import-panel --csv path/to/panel.csv --source "검토한 자료 출처" --run-id my-snapshot --output artifacts/my-snapshot
HOUSING_ARTIFACT_DIR=artifacts/my-snapshot uv run streamlit run app.py
```

합성 파일을 가져오는 경우 `import-panel`에 `--demo`를 지정합니다. 형식·단위·필수 열은 표준 패널 문서를 따릅니다. 앱은 이 경로의 `manifest.json`, `district_month.csv`를 읽으며 checksum이 있으면 확인합니다. 손상된 지정 폴더를 자동으로 예시 결과로 바꾸지 않습니다.

## 유튜브·뉴스

```bash
uv run housing fetch-youtube --video-id VIDEO_ID_11 --max-pages 2
uv run housing collect-youtube --start 2020-01 --end 2026-10 --max-channels 20 --videos-per-query 5 --comment-pages 2 --output data/raw/youtube-study
uv run housing purge-youtube --output data/raw/youtube-study
# 위 확인 결과를 실제 삭제할 때만:
uv run housing purge-youtube --output data/raw/youtube-study --apply
```

유튜브 공개 영상·댓글 원문은 현재 API 키만으로 조회할 수 있으며 Google 사용자 로그인이나 OAuth가 필요하지 않습니다. 2020-01~2026-10을 두 검색어로 나눠 수집해 20개 채널·70개 영상의 상위 댓글 3,763건을 비공개 로컬 코퍼스에 저장했습니다. 수집 작업은 실패 0건으로 끝났고 접근 불가 영상은 1개였지만, 영상별 최대 2페이지만 가져왔으므로 전체 댓글을 망라한 자료가 아닙니다. 같은 `collect-youtube` 명령은 검증한 캐시를 재사용해 재개하며, `purge-youtube`는 기본적으로 만료 대상을 확인만 하고 `--apply`를 지정할 때만 삭제합니다. 자동 삭제 스케줄은 아직 설치하지 않았습니다.

검색은 분기별·검색어별 현재 관련도 상위 5개를 후보로 삼고, 시간·검색어 순으로 처음 나타난 20개 고유 채널을 고정한 뒤 중복을 제거했습니다. 따라서 이 표본을 전체 채널·영상·댓글이나 서울 주택 여론의 대표 표본으로 해석하지 않습니다. 댓글 수집기는 댓글 작성자의 이름·채널 ID·프로필 필드를 제외하고 댓글 ID·영상·게시/수정 시각·텍스트만 저장합니다. 별도 영상 검색 결과에는 게시 채널 ID·이름과 영상 제목·게시 시각을 비공개로 보관하며, 원문은 30일 안에 갱신하거나 삭제합니다. 현재 수집분의 기한은 manifest에 `2026-12-27T10:42:51.717118+00:00`로 기록되어 있습니다.

Viewer Sentiment 같은 신규 파생 지표는 원문 조회와 별개로 YouTube의 amendment·감사 대상이며 현재 승인 여부를 알 수 없습니다. 이번 코퍼스에는 감성 점수나 예측 피처를 만들지 않았고, 기존 14개 뉴스 모델에도 YouTube 데이터가 들어가지 않았습니다. 파생 감성 분석과 해당 파생 지표의 공개는 추가 약관 적용 여부 확인 전까지 보류합니다. 필요한 소유자 정보, 정책 조건과 제출 전 체크리스트는 [YouTube 파생 지표 승인 신청 준비](docs/youtube-access-request.md)에 정리했습니다.

빅카인즈는 로그인한 공식 UI의 다운로드 응답을 받아 허용한 5개 열만 로컬 파일로 저장합니다. 브라우저 쿠키나 프로필을 복사하지 않고 파일 SHA-256·행 수를 검사했습니다. 2014-01~2026-10의 연속 154개월을 54개 파일·원시 433,532행으로 검증했고, 제공자 제외·중복 정리 뒤 415,685건을 집계했습니다. 제목 가격 방향 표현이 확인된 기사는 26,706건(6.42%)이고 구별 표본 부족으로 서울 방향 점수를 대신 쓴 구·월은 96.36%입니다. 따라서 이 값은 검증된 감성이나 여론 지표가 아닙니다.

탐색 RQ1은 성숙한 130개월을 월 1개 서울 평균 관측으로 비교했습니다. 양의 방향 102개월의 이후 24개월 평균 변동률은 20.45%, 음의 방향 28개월은 26.53%로 차이는 -6.07%p, Cohen's d는 -0.35였습니다. 24개월 블록 95% 구간 `[-20.96, 4.95]`가 0을 포함하고 유효 블록도 5개뿐이므로 방향·유의성·인과를 결론내리지 않습니다.

이번 수집 파일은 sidecar에 기록한 날짜 범위·검색식·행 수·SHA-256을 먼저 검증합니다. 모든 날짜가 겹침·공백 없이 2014-01-01~2026-10-31을 채워야 아래 전체 실행이 시작됩니다. 동일 파일의 XLSX/CSV 두 표현을 중복 입력하지 않습니다.

```bash
uv run --extra analysis --extra text python scripts/news_pipeline.py --verify-only
uv run --extra analysis --extra text python scripts/news_pipeline.py --base artifacts/seoul-live-2014-2026-v1 --prefix seoul-full-news-v1
```

직접 다른 공식 export를 패널에 연결하는 명령은 다음과 같습니다. `<export...>`에는 실제 조회 범위를 모두 채운 CSV/XLSX 전체를 넣습니다. `--coverage-start/end`는 사용자의 조회 완료 선언이므로 파일의 최소·최대 기사 날짜만으로 정하지 않습니다. `train --news-files`는 import manifest의 파일명과 SHA-256이 정확히 같은 입력만 허용합니다.

```bash
uv run --extra analysis housing import-news --bundle artifacts/seoul-panel-v1 --files <export1.xlsx> <export2.csv> --coverage-start 2014-01 --coverage-end 2026-10 --allow-unvalidated-direction --run-id seoul-news --output artifacts/seoul-news
uv run --extra analysis --extra text housing train --bundle artifacts/seoul-news --test-start 2022-01 --test-end 2024-10 --horizon 24 --rolling-folds 5 --rolling-months 6 --feature-ablation --news-files <export1.xlsx> <export2.csv> --topic-tokenizer kiwi --run-id seoul-news-models --output artifacts/seoul-news-models
uv run --extra analysis --extra text housing analyze --bundle artifacts/seoul-news-models --news-files <export1.xlsx> <export2.csv> --topic-tokenizer kiwi --run-id seoul-news-research --output artifacts/seoul-news-research
```

`--allow-unvalidated-direction`은 원 기획안의 가격 방향 어휘를 탐색 점수로 쓸 때만 지정합니다. 이 값은 검증된 감성·정서 점수가 아닙니다. `analyze --news-files`는 학습 산출물에 토픽 적합 정보가 없을 때의 fallback입니다. 토픽 학습은 월 층화 고정 표본을 최대 20,000건 사용합니다.

## 기획안 요구 추적

| 필수 영역 | 현재 산출물 | 상태 |
| --- | --- | --- |
| EDA·품질 | 분포·상관·연도 요약, 금리 구간별 결측 | 구현·공개 |
| 구조적 통계 진단 | 학습 전용 OLS/VIF/잔차 진단, 금리 구간 대조 | 구현·탐색; 뉴스 RQ1의 대체가 아님 |
| 뉴스·텍스트 | 154개월 집계, Kiwi TF-IDF/LDA, 탐색 RQ1 | 구현·탐색; 방향 측정 미검증, 인과 결론 아님 |
| 예측·검증 | 기준선/S0/B0/B1/B2, 단일 holdout, 3개 유효 rolling fold | 구현; 사후 변수군 결과는 독립 확인 아님 |
| 구 유형·세그먼트 | K=3, 25개 구, 평균 ARI 0.895, silhouette 0.272, PCA 설명분산 0.578+0.252, 세그먼트 오차 | 구현·탐색 |
| 비용·의사결정 | 양쪽 24개월 후 동일 주택 보유, 이자·사용자 비용·여유자금 기회비용·수익률 민감도 | 구현; 명목비용·이자만 상환, 법정 기본값·자동 권고 없음 |

## 현재 검증과 다음 단계

```bash
uv run --extra analysis --extra text pytest
uv run ruff check .
uv run ruff format --check .
```

비용 계산의 고정 기대값, API 페이지네이션·오류·키 비노출, 표준 패널·다운로드 출처 표시, Streamlit의 7개 화면·필터·공유 링크를 테스트합니다. 비용 화면은 양쪽이 24개월 뒤 같은 주택을 보유한다고 놓고 이자·사용자 입력 비용·여유자금 기회비용·수익률 민감도를 명목금액으로 비교합니다. 법정 세율·대출 적격성·현재가치 할인·자동 권고를 제공하지 않습니다.

남은 연구 과제는 뉴스 방향 측정을 사람 라벨로 검증하고, 정책·군집 예측 피처와 미열람 최종 시험을 사전에 고정해 재검증하는 것입니다. 유튜브는 연구 v2 §10에서 제목·설명란·댓글로 시험했으나 표본 부족으로 판단할 수 없었습니다(자막은 쓰지 않음).

공개용 소형 산출물을 다시 만들 때는 검토한 완결 패널·실험 폴더에서 아래처럼 새 경로로 패키징합니다. 이는 로컬 파일 준비이며 외부 호스팅 배포 명령이 아닙니다.

```bash
uv run python scripts/package_public.py --source artifacts/seoul-full-research-v2 --output public_artifacts/new-snapshot
```

수집 원본 거래·기사·댓글·인증값은 포함하지 않습니다. 공개 패키지는 패널·평가 예측·지표·연구 진단·허용된 manifest만 포함합니다. 뉴스 입력 파일명과 checksum은 재현성 정보로 manifest에 남기며, 패키지를 다시 읽어 checksum·평가 표본·정답·지표의 일치를 확인합니다.

## 저장소 상태

- Git 기본 브랜치: `main`.
- 원본 PDF SHA-256: `f00effc8eaffca72e8001d7774493cfffd78dc6e32b8a5e4226dc517238e65a9`.
- 원본 데이터, 모델 파일, API 키, 로컬 실행 기록은 기본적으로 Git에서 제외합니다.
- 실제 배포 시에는 원본 데이터와 별개로 검토한 소형 공개 산출물을 배포 패키지에 포함합니다. 공개 범위와 데이터 이용 조건은 배포 전에 확정합니다.
