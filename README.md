# 데이터과학특론 4조 텀프로젝트

주제는 **뉴스·여론 심리로 서울 아파트값 예측**입니다. 조원마다 같은 주제로 독립적으로 작업한 프로젝트를 `projects/` 아래에 나란히 모았습니다.

- 합치는 규칙과 에이전트 작업 규칙: [`AGENTS.md`](AGENTS.md)
- Claude Code는 [`CLAUDE.md`](CLAUDE.md)를 통해 `AGENTS.md`를 자동으로 읽습니다.

## 통합 결과

세 프로젝트를 연구 질문별로 묶은 **통합 결과는 [`final/`](final/README.md)에 있습니다.** 질문과 결과, 한계, 평가 기준 대응표, 다시 실행하는 방법, 집계 자료와 그림을 한곳에 정리했습니다.

최종보고서는 [29쪽 축약본(v6)](final/deliverables/4조_부동산뉴스기반매매가격예측_최종보고서_v6_축약본_공유용.docx)([PDF 보기](final/deliverables/4조_부동산뉴스기반매매가격예측_최종보고서_v6_축약본_공유용.pdf))을 참고하세요. 부록 A~F에서 기획안의 가설과 평가 기준을 실제 결과와 비교할 수 있습니다. [버전별 변경 내용](final/deliverables/README.md)

## 프로젝트 목록

| 폴더 (= 원격 브랜치) | 질문 | 핵심 결과 | 실행 |
|---|---|---|---|
| [`projects/integrated-term-project`](projects/integrated-term-project/README.md) | 뉴스·설문·유튜브 심리가 서울 25개 구 아파트값 예측을 돕나? 한국은행식 뉴스심리지수(NSI)로 다시 재면 달라지나? | 설문 심리는 3개월 예측에 도움이 됩니다(다른 기간에서도 재현). 뉴스는 어떤 측정으로도 설문 위에 더한 효과가 없었습니다. NSI는 KB 설문을 1개월 앞섭니다. | `uv sync --all-extras && uv run pytest` |
| [`projects/apt-price-direction`](projects/apt-price-direction/README.md) | 전세가율·금리 국면이 24개월 뒤 아파트 가격 변동 방향을 예측하나? (뉴스·여론 변수 없이 실거래·기준금리만) | 전세가율이 높으면 24개월 수익이 +13.4%p 높았고(p<0.001), 금리 인상기에는 12개월 수익이 5.1%p 낮았습니다. 테스트 MAE는 XGBoost 44.0, 랜덤포레스트 45.1, 선형회귀 60.5%p입니다. | `pip install -r requirements.txt && jupyter notebook` |
| [`projects/mskim-ongoing`](projects/mskim-ongoing/README.md) | 뉴스·금리·정책·유튜브가 방향을 말한 뒤 서울 25개 구 아파트 가격은 1~12개월 사이 그 방향으로 움직였나? (2020년 이후) | 뉴스(ax 지수, 4개월)는 구 중위가로 재면 상승 우세 달 뒤 오히려 −3.24%p [−7.32, −0.86]이었고, 같은 단지·면적 짝으로 재면 결론이 달라졌습니다(두 측정 차이 +5.81%p). 정책 강화 대 무신호 12개 구간은 모두 0을 포함했고, 유튜브 3채널의 1개월 적중률(47.3%)은 "항상 상승"(63.5%)보다 낮았지만 구분 불가였습니다. 4개월 시차와 ax 지수는 결과를 본 뒤 고른 것입니다. 뉴스·금리·정책을 2007년 이후로 넓힌 사후 견고성 분석에서는 구 중위가의 뉴스 "역행"이 구분 불가가 됐습니다(하락 우세 달 18 → 48개월). | `pip install -r projects/mskim-ongoing/poc/requirements.txt` (원자료는 git에 없음, 다시 받는 법은 그 폴더 `README.md`) |
| _(다음 조원 프로젝트)_ | | | |

## 새 프로젝트를 추가하려면

```bash
git fetch origin
git switch main && git pull --ff-only
git switch -c merge/<브랜치명>
git subtree add --prefix=projects/<브랜치명> origin/<브랜치명>
# 위 표에 한 줄 추가, AGENTS.md §7에 소개 추가 후 커밋
git push -u origin merge/<브랜치명>     # 그리고 main으로 PR
```

올리기 전 점검(비밀값, 큰 파일, 개인정보)은 `AGENTS.md` §4에 있습니다.
