# 웹 연결용 표준 구×월 패널

현재 앱은 아래 형식의 CSV를 검증해 읽습니다. 이 문서는 **집계된 패널의 형식**이며 국토부 API 원본 필드의 형식이 아닙니다. `build-panel`과 `build-history`가 수집한 원본을 이 형식으로 집계합니다.

| 열 | 형식·단위 | 결측 |
| --- | --- | --- |
| `gu_code` | 서울 법정동 코드 앞 5자리 문자열. 예: 강남구 `11680` | 불가 |
| `gu` | 코드에 맞는 구 이름 | 불가 |
| `month` | `YYYY-MM` | 불가 |
| `price_per_m2` | 월 중위 면적당 가격, **만원/㎡**. 원 단위를 그대로 넣지 않음 | 허용, 대응 결측 표시 필요 |
| `jeonse_ratio` | 비율. 60%는 `0.6`, 입력 검증 범위 0..2 | 허용 |
| `base_rate` | 연 금리 %. 3.5%는 `3.5` | 허용 |
| `trade_cnt` | 0 이상의 정수 | 허용 |
| `news_tone` | -1..1의 뉴스 가격 방향 점수. 현재 사전은 미검증 탐색 지표이며 감정·정서 점수가 아님 | 허용 |
| `news_count` | 0 이상의 정수 | 허용 |
| `missing_price` | `true`/`false`. 가격 결측 여부와 일치해야 함 | 불가 |

- `(gu_code, month)`는 유일해야 합니다. 모든 25개 구의 포함을 강제하지는 않으므로 일부 구만 확보한 파일도 연결할 수 있습니다.
- 뉴스 자료가 없으면 열 자체를 삭제하거나 0으로 채우지 않고 `news_tone`, `news_count`를 빈 값으로 둡니다.
- 공식 검색을 수행한 월에 기사 0건이면 `news_count=0`으로 둘 수 있지만, 조회하지 않은 월은 결측입니다. 구별 기사 10건 미만에서 서울 월 집계를 대신 쓰면 대체 여부를 별도 표시합니다.
- 각 필드의 원본 출처·실제 가용 시점과 집계 정의를 따로 검토해야 합니다. 형식 통과가 당시 정보 재현 또는 모델 검증 완료를 뜻하지 않습니다.
- 구 코드표는 `src/housing_workbench/districts.py`에 있습니다. 공식 코드 검색: [행정표준코드관리시스템](https://www.code.go.kr/stdcode/regCodeL.do).
- 집계 시 기본 면적대는 60㎡ 이상 85㎡ 미만, 매매·순수 전세 각각 5건 이상입니다. 대여·매매가 동일 면적대의 서로 다른 거래 표본이라는 한계가 있습니다.
- `sale_collected`·`rent_collected`가 있으면 성공한 조회와 미수집을 구별합니다. 성공한 빈 조회의 거래 수는 0, 미수집은 결측입니다.
- `ret_6m`, `ret_12m`, `rate_chg`는 과거 방향 시차입니다. `target_ret_6m/12m/24m`는 미래 정답용 열로 별도 명명합니다. 학습 명령은 입력의 목표 열을 신뢰하지 않고 달력 월의 가격으로 다시 계산하며, 피처 목록에 목표 열을 넣지 않습니다.

## 가져오기

```bash
uv run housing import-panel --csv path/to/panel.csv --source "출처와 수집 조건" --run-id my-snapshot --output artifacts/my-snapshot
HOUSING_ARTIFACT_DIR=artifacts/my-snapshot uv run streamlit run app.py
```

예시·합성 입력이면 `--demo`를 추가합니다. 출력 폴더가 이미 있으면 거부합니다. 명령은 원본 CSV checksum, 생성 시각, 출처, 행 수, 단위, 예시 여부와 최종 패널 checksum을 `manifest.json`에 기록합니다. 가져온 패널만으로 예측·성능 숫자를 생성하지 않습니다.

## 다운로드

UTF-8 BOM CSV에 현재 필터의 행과 `is_demo`, `run_id`, `price_unit`, `ratio_unit`, `rate_unit`, `data_notice`를 함께 넣습니다. 외부 텍스트가 스프레드시트 수식으로 실행되지 않도록 수식 시작 문자를 이스케이프합니다. 원본 댓글이나 키를 다운로드에 포함하지 않습니다.
