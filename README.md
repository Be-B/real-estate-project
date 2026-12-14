# 부동산 뉴스 기반 서울 아파트 매매가격 예측

데이터과학특론 2026-2학기 4조 텀프로젝트 코드입니다. 뉴스·유튜브 여론이 서울 25개 구 아파트값과 관계가 있는지 세 가지 질문으로 확인했습니다.

- **RQ1:** 긍정 뉴스(집값이 오른다는 뉴스)가 많던 달에 산 집과 부정 뉴스가 많던 달에 산 집의 2년 뒤 상승폭이 다른가
- **RQ2:** 여론 변수를 더하면 아파트값 예측 오차가 줄어드는가
- **RQ3:** 뉴스와 가격의 관계가 구 유형마다 다른가

## 구성

| 경로 | 내용 |
|---|---|
| `projects/integrated-term-project/` | 수집·전처리·분석 파이프라인 (Python 패키지, 테스트 포함) |
| `projects/apt-price-direction/` | 가설검정·정책 이벤트·매수 손해 패턴 분석 (노트북) |
| `projects/mskim-ongoing/poc/` | 방향·사건연구 분석과 유튜브·뉴스 앙상블 (스크립트와 집계 결과) |
| `analysis/build_results.py` | 세 분석의 결과 파일을 모아 `results/selected.csv`를 만드는 스크립트 |
| `results/` | 결과 집계 (`selected.csv`가 모든 숫자의 출처), 그림, 교차 점검 |

## 실행

```bash
cd projects/integrated-term-project
uv sync --all-extras        # Python 3.12
uv run pytest               # 테스트
cd ../..
uv run --project projects/integrated-term-project python analysis/build_results.py   # results/selected.csv 다시 만들기
```

기사 원문, 라벨, 유튜브 원문 같은 원자료는 이용 조건 때문에 저장소에 넣지 않았습니다. 그래서 공개된 집계와 테스트만으로는 수집부터 다시 돌릴 수 없습니다.
