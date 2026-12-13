# projects: 세 분석의 원래 작업 폴더

이 폴더에는 같은 주제를 세 가지 방법으로 본 원래 작업 폴더가 그대로 들어 있습니다. 각 폴더는 조원의 작업 브랜치를 `git subtree`로 가져온 것이라 원래 커밋 이력이 함께 보존됩니다. **출처 보존용**이며, 이 저장소에서는 이 폴더 안의 파일을 고치지 않습니다. 통합본이 인용하는 코드와 결과는 모두 이 폴더 안에 있습니다.

| 폴더 | 분석 이름 | 주로 한 일 | 통합본에서의 쓰임 |
|---|---|---|---|
| [`integrated-term-project/`](integrated-term-project/README.md) | 기획안 재현 분석 | 기획안 그대로의 24개월 검정·예측·군집·KPI(재현 실행), KB 설문·뉴스 사전등록 연구(v2), 한국은행식 뉴스심리지수(2부), 유튜브 댓글·유튜버 분석, 질문별 선정과 고친 계산(보충 9) | RQ1·RQ2·RQ3의 주 분석, 매수 판단 공동 대표 (가) |
| [`apt-price-direction/`](apt-price-direction/README.md) | 매수 손해 패턴 분석 | 전세가율·금리 국면 비교, 매수 손해 패턴과 매수 규칙, 부동산 대책 이벤트 연구 | 매수 판단 공동 대표 (나), 질문 밖 시도(정책 이벤트) |
| [`mskim-ongoing/`](mskim-ongoing/README.md) | 방향·사건연구 분석 | 1~12개월 방향 분류, 뉴스·금리·정책 사건연구, 같은 단지·면적 짝 가격, 2007년 이후 확장, 유튜브 + 뉴스 앙상블 | RQ1·RQ2의 둘째 분석, RQ1의 가격 측정 민감도와 선후 관계 검정, 질문 밖 시도 |

## 어느 숫자가 기준인가

**통합해 고친 결과는 이 폴더가 아니라 저장소 루트의 [`analysis/`](../analysis/)와 [`results/selected.csv`](../results/selected.csv)에 있고, 그 값이 기준입니다.** 아래 폴더의 README나 문서에 적힌 숫자·표기가 통합본과 다르면 통합본을 따릅니다. 차이는 다음과 같습니다.

| 폴더의 문서 | 그 문서의 값·표기 | 통합본의 기준 값 | 이유 |
|---|---|---|---|
| `apt-price-direction/README.md` H1 | 전세가율 높은 쪽 +13.4%p [12.1, 14.7], p<0.001, "채택" | 월 단위 +4.16%p [−1.78, 11.25], Welch p .030 | 같은 달 25개 구를 독립으로 센 구간을 월 단위로 고침([`analysis/decision/`](../analysis/decision/README.md)) |
| 같은 README H2 | 금리 인상기 −5.1%p [−7.1, −3.1], "채택" | 월 단위 −5.09%p [−13.76, 6.63], Welch p .149 | 같은 이유, 그 README의 구간은 계산 코드가 없어 다시 계산([`analysis/rq1/`](../analysis/rq1/README.md)) |
| 같은 README H3 | "K-means 고가권(강남4구)" +2.5%p [0.7, 4.3], "채택" | 고가권은 강남·서초·송파·용산, 월 단위 +2.49%p [−2.16, 7.70], p .191 | 노트북이 만든 군집은 강동이 아니라 용산을 포함([`analysis/rq3/`](../analysis/rq3/README.md)) |
| 같은 README 6개월 방향 분류 | 균형정확도 로지스틱 52.6%, 랜덤포레스트 52.8% | 라벨 결함(미래 가격이 없는 150행이 '하락')을 고치면 54.0%, 53.0%(구간 없음) | `results/notebook02_executed/rerun_summary.json` |
| `apt-price-direction/outputs/policy_event/README.md`의 "강남4구" | 강남·서초·송파·강동 | 그대로 맞음 | 정책 이벤트 분석은 구 목록을 직접 정했으므로 H3의 군집과 다름 |
| `mskim-ongoing/README.md` 2020년 이후 뉴스 4개월 | 구 중위가 −3.24%p [−7.32, −0.86], "역행" | 주·둘째 결과에서 뺌. 기준월을 2007년으로 넓히면 −1.35%p [−3.77, 0.82] | 지수·시차를 결과를 본 뒤 고름([`analysis/rq1/`](../analysis/rq1/README.md)) |
| 같은 README 그레인저 | "가격→뉴스 방향의 그레인저가 유의" | ax 지수 기준 12개 중 6개(HAC 홀름) 또는 2개(보통 홀름), 지수에 따라 0~7개 | 기준과 지수를 밝힘 |
| 같은 README 유튜브 3채널 합산 | 1개월 적중률 47.3% 대 항상 상승 63.5% | 인용하지 않음. 16개 채널 앙상블 결과로 대체 | 자막 기반이고 생성 코드가 저장소에 없음([`analysis/extra/`](../analysis/extra/README.md)) |
| `integrated-term-project/README.md` | 뉴스는 "설문 위에 더한 효과가 없었습니다" | "근거를 얻지 못했다"(효과가 없다고 증명한 것은 아님) | 표현 |
| `integrated-term-project` 11단계 출력(`results/source/integrated-term-project/proposal-run-v1/11_rq3_segments/result.json`) | 유형이 달라진 구 16개 | 번호를 맞추면 25개 구 중 7개, ARI 0.374 | 군집 번호를 그대로 비교한 값 |

각 폴더를 다시 실행하는 방법은 그 폴더의 README에 있습니다. 원자료(개별 거래, 기사, 영상 자료)는 세 폴더 모두 git에 없고, 매수 손해 패턴 분석에는 가공한 구 × 월 표 `apt-price-direction/data/모델데이터.csv`가 들어 있습니다.
