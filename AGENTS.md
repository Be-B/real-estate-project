# AGENTS.md: 4조 팀 레포 공통 규칙

사람과 코딩 에이전트(Claude Code, Codex, Cursor 등)가 함께 읽는 문서입니다. 이 레포에서 작업하는 에이전트는 **무엇이든 바꾸기 전에 이 문서를 먼저 따릅니다.** 각 프로젝트 폴더에 `CLAUDE.md`나 `AGENTS.md`가 따로 있으면 그 폴더 안에서는 그 문서도 함께 따릅니다. 둘이 부딪히면 더 엄격한 쪽을 따릅니다.

## 1. 이 레포는 무엇인가

- 데이터과학특론 4조의 기말 텀프로젝트 레포입니다. 주제는 **뉴스·여론 심리로 서울 아파트값 예측**입니다.
- 조원마다 같은 주제로 **독립적으로** 작업했습니다. 각자 자기 원격 브랜치에 올리고, `main`에서 하나로 모읍니다.
- `main`은 코드를 섞는 곳이 아닙니다. 각 조원의 프로젝트를 **나란히 보관하는 곳**입니다.

## 2. main의 구조

```
main
├── AGENTS.md          ← 이 문서 (공통 규칙, 에이전트용)
├── CLAUDE.md          ← Claude Code가 자동으로 읽음. AGENTS.md를 불러옴
├── README.md          ← 사람용 안내, 프로젝트 목록
├── .gitignore         ← 공통 최소 규칙(비밀값, 가상환경)
└── projects/
    ├── <브랜치명 1>/   ← 조원 1의 브랜치 전체 (이력 포함)
    ├── <브랜치명 2>/
    └── ...
```

- **폴더 이름 = 원격 브랜치 이름**입니다. 실명을 폴더 이름에 쓰지 않습니다.
- 각 프로젝트는 자기 폴더 안에서 완결됩니다. 의존성 파일(`pyproject.toml`, `requirements.txt`, `uv.lock` 등), README, 테스트를 모두 자기 폴더에 둡니다. 루트에는 공통 가상환경이나 공통 `pyproject.toml`을 만들지 않습니다.
- 다른 프로젝트의 코드를 import하지 않습니다. 필요하면 자기 폴더로 복사하고 출처를 적습니다.

## 3. 조원 브랜치를 main에 합치는 법

조원 브랜치는 **자기 프로젝트를 브랜치 루트에 둔 채로** 유지합니다. 폴더를 옮길 필요가 없습니다. main으로 가져올 때 `git subtree`가 `projects/<브랜치명>/` 아래로 넣어 줍니다. 이 방식은 원래 커밋과 그 해시를 그대로 보존합니다.

### 처음 합칠 때

```bash
git fetch origin
git switch main && git pull --ff-only
git switch -c merge/<브랜치명>
git subtree add --prefix=projects/<브랜치명> origin/<브랜치명>    # --squash 쓰지 않음 (이력 보존)
# README.md의 프로젝트 목록 표에 한 줄 추가 후 커밋
git push -u origin merge/<브랜치명>
gh pr create --base main --head merge/<브랜치명> --title "Add projects/<브랜치명>"
```

### 브랜치가 나중에 바뀌었을 때

```bash
git fetch origin
git switch main && git pull --ff-only
git switch -c merge/<브랜치명>-update
git subtree merge --prefix=projects/<브랜치명> origin/<브랜치명>
git push -u origin merge/<브랜치명>-update   # 그리고 PR
```

### 지킬 것
- main에 **직접 push하지 않습니다.** 항상 `merge/...` 브랜치와 PR로 합칩니다. PR은 다른 조원 한 명이 확인한 뒤 합칩니다.
- **강제 push(`--force`)와 이력 다시 쓰기를 하지 않습니다.** main에서도, 남의 브랜치에서도 하지 않습니다.
- `projects/` 아래 **남의 폴더를 고치지 않습니다.** 고칠 것이 보이면 그 조원에게 알리거나, 그 조원의 원격 브랜치를 고친 뒤 위의 "바뀌었을 때" 절차로 다시 가져옵니다.
- 공통 파일(`AGENTS.md`, `CLAUDE.md`, `README.md`, `.gitignore`)을 바꿀 때는 PR 설명에 이유를 적습니다.

## 4. 올리기 전 점검 (에이전트는 반드시 실행)

합치기 전에 자기 브랜치에서 아래를 확인합니다. 하나라도 걸리면 합치지 말고 사람에게 보고합니다.

```bash
# 1) 비밀값: API 키·토큰·.env
git log -p origin/<브랜치명> | grep -nE "sk-ant-|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|ghp_[A-Za-z0-9]{30,}|api[_-]?key\s*=" | head
git ls-tree -r --name-only origin/<브랜치명> | grep -E "(^|/)\.env($|\.)" | grep -v "\.env\.example"

# 2) 큰 파일 (5MB 넘으면 확인, 100MB 넘으면 GitHub가 거부)
git ls-tree -r -l origin/<브랜치명> | awk '$4 > 5000000 {print $4, $5}'

# 3) 커밋 작성자 이메일 (개인 이메일이 보이면 본인에게 확인)
git log --format='%an <%ae>' origin/<브랜치명> | sort -u
```

다음은 커밋하지 않습니다.
- **비밀값:** `.env`, API 키, 로그인 정보
- **원문과 식별자:** 기사 원문·제목·기사 ID, 유튜브 댓글·자막 원문, 개인 식별 정보. 공개 가능한 집계 수치만 커밋합니다.
- **유료 자료의 원 값:** KB 데이터허브 등 유료·약관 제한 자료의 원 값
- **큰 파일:** 원본 데이터 파일(`*.xlsx` 원자료, `*.parquet`, 대용량 CSV), 학습한 모델 가중치(`*.pt`, `*.safetensors` 등), 가상환경
- **실명과 개인 정보:** 조원 실명·직업·연락처. 문서에는 "팀원A/B/C"처럼 역할로 씁니다.

개인 이메일을 감추려면 커밋 전에 그 레포에서 `git config user.email "<GitHub ID 숫자>+<아이디>@users.noreply.github.com"`을 설정합니다.

## 5. 각 프로젝트 폴더에 있어야 할 것

| 파일 | 내용 |
|---|---|
| `README.md` | 질문, 자료와 출처, 방법, 주요 결과(숫자), 실행 방법, 한계 |
| 의존성 파일 | 버전을 고정합니다(`uv.lock` 또는 `requirements.txt`). |
| 테스트 또는 재현 명령 | 결과를 다시 만드는 명령 |
| `CLAUDE.md` 또는 `AGENTS.md` (권장) | 그 프로젝트에서 에이전트가 지킬 규칙 |

데이터를 커밋하지 않았다면, 같은 자료를 어떻게 받는지 README에 적습니다(출처 URL, 기간, 검색식).

## 6. 에이전트 작업 규칙

- **결과를 지어내지 않습니다.** 숫자는 코드나 문서에서 확인한 값만 씁니다. 출처(파일, 절)를 함께 적습니다.
- **유료 API는 묻고 씁니다.** LLM API나 유료 데이터 API를 호출하는 작업은 그 프로젝트 주인에게 먼저 비용을 알리고 승인을 받습니다.
- **AI 라벨을 사람 라벨이라고 쓰지 않습니다.** AI가 붙인 라벨로 잰 성능은 "AI 기준 일치도"라고 씁니다.
- 문서는 한국어로 씁니다. 코드 주석과 커밋 메시지는 영어도 괜찮습니다.
- 확신이 없으면 고치지 말고 묻습니다. 특히 남의 프로젝트, main, 공통 파일이 그렇습니다.

## 7. 지금 들어와 있는 프로젝트

프로젝트를 합칠 때마다 `README.md`의 표와 이 절을 함께 갱신합니다.

### `projects/integrated-term-project/` (원격 브랜치 `integrated-term-project`)
- **내용:** 1부, 2부, 연결 분석으로 되어 있습니다.
  - 1부: KB 설문·뉴스·유튜브 심리로 서울 25개 구 아파트값 표본 밖 예측(사전등록 연구 v2)
  - 2부: 한국은행 이슈노트 2026-21의 신뉴스심리지수(NSI) 방법을 서울 주택시장에 옮긴 탐색적 후속 연구
  - 연결 분석: NSI를 1부와 같은 모형에 넣어 비교
- **결론:** 측정을 정교하게 바꿔도, 같은 모형에서는 "설문 위에 더한 뉴스 효과 없음"이라는 결론이 같았습니다. NSI는 KB 가격전망·거래활발 설문을 1개월 앞섰습니다.
- **실행:** `cd projects/integrated-term-project && uv sync --all-extras && uv run pytest`(Python 3.12, uv).
- **문서:** 자세한 내용은 그 폴더의 `README.md`, 결과는 `docs/research-results.md`(1부·연결 분석)와 `docs/nsi/results.md`(2부)에 있습니다.
- **이 폴더에서 지킬 규칙(자세한 내용은 그 폴더의 `CLAUDE.md`):**
  - 사전등록 계획서와 결과 문서의 본문을 고치지 않습니다.
  - 동결된 분석 코드를 바꾸지 않습니다.
  - 문서 속 옛 커밋 해시는 `docs/commit-hash-map.md`에서 찾습니다.
  - 원자료(`data/raw` 등)는 git에 없으므로 이 폴더만으로는 전체 재실행이 안 됩니다. 공개 집계는 `public_artifacts/current/`에 있습니다.

### `projects/apt-price-direction/` (원격 브랜치 `apt-price-direction`)
- **내용:** 전세가율·금리 국면이 24개월 뒤 아파트 가격 변동을 예측하는지 본 분석입니다. 서울 25개 구 × 월 패널(3,275행)에 전처리, EDA, 통계적 추론, 선형회귀, 트리·앙상블, K-means를 적용했습니다. 뉴스·심리 변수는 넣지 않았습니다.
- **결론(그 폴더 `README.md`의 숫자):** 전세가율이 높은 쪽의 24개월 수익이 +13.4%p 높았습니다(95% CI [12.1, 14.7], p<0.001). 금리 인상기의 12개월 수익은 동결기보다 5.1%p 낮았습니다. 테스트(2022.01–2024.11) MAE는 XGBoost 44.0, 랜덤포레스트 45.1, 선형회귀 60.5%p이고 R²는 모두 음수입니다.
- **실행:** `cd projects/apt-price-direction && pip install -r requirements.txt && jupyter notebook`. `data/모델데이터.csv`가 들어 있어 `02_분석.ipynb`부터 바로 실행할 수 있습니다.
- **문서:** 그 폴더의 `README.md`에 자료 출처, 방법, 한계가 있습니다.
- **공개 전에 확인할 것:** 이 폴더의 기획안 docx에는 조원 실명과 직무가 들어 있습니다(§4의 "실명과 개인 정보"). 저장소를 공개로 바꾸거나 외부에 주소를 내기 전에 그 조원이 원격 브랜치에서 파일을 빼거나 이름을 가린 뒤 §3 "바뀌었을 때" 절차로 다시 가져와야 합니다. 한국은행 이슈노트 PDF는 외부 저작물입니다.
