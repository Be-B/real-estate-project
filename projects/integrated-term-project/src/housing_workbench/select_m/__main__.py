"""실행: uv run --extra analysis python -m housing_workbench.select_m [--m-dir <projects/mskim-ongoing>]

--m-dir 는 방향·사건연구 분석 폴더입니다. 팀 저장소의 projects/integrated-term-project/ 안에서 실행하면
이웃 폴더 projects/mskim-ongoing 을 기본값으로 씁니다.

1) 입력 만들기: data/processed/select-m-v1/poc/ (git 제외, 거래 단위 자료가 있어 비공개)
2) 14_gu24.py 바이트 그대로 복사 후 구 뉴스가 필요 없는 부분 실행
3) 결과 복사: artifacts/select-m-v1/14_gu24/ + result.json, artifacts/select-m-v1/other_scripts.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

import pandas as pd

from housing_workbench.integrated.__main__ import write_json
from housing_workbench.select_m import adapters, gu24

WORK = adapters.ROOT / "data/processed/select-m-v1/poc"
OUT = adapters.ROOT / "artifacts/select-m-v1"
LABEL = "방향·사건연구 분석의 코드, 입력 일부는 이 저장소의 원자료로 대신함 (사후·탐색적)"
NATURE = "사후·탐색적(보충 9 추가 2). 그 분석의 스크립트와 폴더는 고치지 않았습니다."

OTHER_SCRIPTS = [
    {
        "script": "projects/mskim-ongoing/poc/src/16_matched_prices.py",
        "writes": "out/gu24/matched_*.csv, matched_comparison.png",
        "run": False,
        "missing": "out/gu24/panel.parquet 의 TONE·TOPICS 열(구 뉴스 out/seoul_news/district_monthly.csv, 기사 원문 필요). "
        "정형·논조·논조+토픽 비교가 한 함수 안에 있어 뉴스 없는 부분만 떼려면 코드를 고쳐야 합니다.",
    },
    {
        "script": "projects/mskim-ongoing/poc/src/17_annual_backtest.py",
        "writes": "out/gu24/annual_*.csv",
        "run": False,
        "missing": "구 뉴스 TONE 열(같은 이유). 모든 모델이 정형·논조 짝으로 돌아갑니다.",
    },
    {
        "script": "projects/mskim-ongoing/poc/src/18_news_horizons.py",
        "writes": "out/horizons/*",
        "run": False,
        "missing": "구 뉴스 TONE 열(get_predictions·matched_observations의 '뉴스' 모델). "
        "16_matched_prices.paired_targets 도 같은 실행 안에서 부릅니다.",
    },
    {
        "script": "projects/mskim-ongoing/poc/src/25_review_price_definition.py, 30_news_story_figure.py",
        "writes": "out/horizons/*",
        "run": False,
        "missing": "18번 출력(out/horizons/predictions.csv, matched_predictions.csv, simultaneous.csv, scores.csv)",
    },
    {
        "script": "projects/mskim-ongoing/poc/src/33_direction_classification.py",
        "writes": "out/direction/*",
        "run": False,
        "missing": "data/datasets/news_price/district_month.parquet(19번이 기사 원문·12번 기사 라벨로 만듦), "
        "data/proc/policy_monthly.csv(정책 보도자료 원문, 09번), data/datasets/youtube_news_price/videos.parquet(유튜브 원문)",
    },
    {
        "script": "projects/mskim-ongoing/poc/src/34_direction_figures.py, 35_direction_diagrams.py, 36_direction_paper_checks.py, "
        "37_compare_price_labels.py, 42_explain_direction_models.py",
        "writes": "out/direction/*",
        "run": False,
        "missing": "33번 출력(out/direction/panel.parquet, predictions.parquet, models/*.joblib) 또는 18번 출력",
    },
    {
        "script": "projects/mskim-ongoing/poc/src/06_analysis.py",
        "writes": "out/results.txt",
        "run": False,
        "missing": "data/proc 의 법정동 패널 텍스트 특성(05·09·11번, 기사 원문·정책 원문·LLM 라벨)",
    },
]


CAVEATS = [
    "RQ1·RQ3의 논조는 기준월 t의 서울 지수를 그대로 씁니다(14_gu24.py:60, 143-144, 166). 정형 특성은 2개월 늦추지만"
    "(14_gu24.py:47-53) 논조는 늦추지 않고, 목표 ret24의 기준 가격도 같은 달 t의 중위가입니다(14_gu24.py:55). "
    "그 달 가격의 잡음과 그 달 기사가 함께 움직이면 목표와 논조가 기계적으로 연결될 수 있습니다.",
    "시험 33개월의 24개월 수익률은 서로 23개월씩 겹칩니다. Welch 검정(14_gu24.py:147)은 달을 독립으로 보므로 p값이 과장됩니다. "
    "블록 부트스트랩(14_gu24.py:155-163)이 함께 나오지만 33개월에 24개월 블록은 표본 전체에 가깝습니다.",
    "RQ1 집단은 학습 기간(2014-01~2019-10) 논조의 사분위로 자르고 시험 달만 나눕니다(14_gu24.py:142-146). 집단 크기는 시험 기간 논조 분포에 달려 있습니다.",
    "금리(rate, rate_change)는 늦추지 않은 t월 월말 값입니다(14_gu24.py:56-58).",
    "판단 비교의 실현 손익분기는 t월 가격·전세(늦추지 않음)로, 판단 기준은 2개월 늦춘 값으로 계산합니다(14_gu24.py:193-195). "
    "59㎡, 세율·중개 비용·고정비 150만원은 스크립트의 가정입니다(14_gu24.py:182-188).",
    "패널은 서울 뉴스 월 지수와 내부 결합하므로(14_gu24.py:60) 행은 2014-01부터입니다. 가격 시차 특성은 그 전(2011~2013) 거래를 씁니다.",
    "가격은 면적 제한 없는 전체 거래의 ㎡당 중위가입니다(구·월 거래 5건 미만은 결측, 14_gu24.py:45). 이 저장소의 패널(60~85㎡)과 다릅니다.",
]


def _build_inputs(work: Path, m_dir: Path) -> dict:
    proc = work / "data/proc"
    news = work / "out/seoul_news"
    proc.mkdir(parents=True, exist_ok=True)
    news.mkdir(parents=True, exist_ok=True)
    frames, counts = [], []
    for _, rows in adapters.iter_history_rows("sale"):
        frame, count = adapters.trades_clean(rows)
        frames.append(frame)
        counts.append(count)
    trades = pd.concat(frames, ignore_index=True)
    trades.to_parquet(proc / "trades_clean.parquet", index=False)
    trade_counts = {key: int(sum(c.get(key, 0) for c in counts)) for key in counts[0]}
    jeonse = pd.concat(
        [adapters.jeonse_gu_month(rows) for _, rows in adapters.iter_history_rows("rent")],
        ignore_index=True,
    )
    jeonse.to_csv(proc / "jeonse_gu_month.csv", index=False)
    rate = adapters.base_rate_monthly(json.loads(adapters.RATES_PATH.read_text(encoding="utf-8")))
    rate.to_csv(proc / "base_rate_monthly.csv", index=False)
    city = adapters.city_news_monthly(pd.read_csv(adapters.rule_monthly_path(m_dir)))
    city.to_csv(news / "monthly.csv", index=False)
    adapters.district_placeholder(city.ym.tolist()).to_csv(
        news / "district_monthly.csv", index=False
    )
    rel = lambda p: str(p.relative_to(adapters.ROOT))  # noqa: E731
    return {
        "data/proc/trades_clean.parquet": {
            "source": "(b) 국토교통부 아파트 매매 실거래(상세) 구×계약월 snapshot, "
            + rel(adapters.HISTORY_DIR)
            + "/sale",
            "rule": "04_build_panel.py:14-39 와 같은 규칙: 해제·직거래 제외, 지번·면적·층·계약일·금액 중복 제거(해제 아닌 행), "
            "금액·면적 결측 제외, 계약월 ≤ 2026-09, ppm2 = 거래금액(만원)/전용면적(㎡), age = 계약연도 − 건축연도, 면적 제한 없음",
            "columns": ["gu", "ym", "ppm2", "age"],
            "rows": len(trades),
            "months": [trades.ym.min(), trades.ym.max(), int(trades.ym.nunique())],
            "counts": trade_counts,
            "substitution": "원래는 rt.molit.go.kr 연 단위 CSV(2006~, 2026-11-29 수집). 여기서는 2011-01~2026-09 snapshot "
            "(2011~2013은 같은 사이트 CSV를 snapshot 형식으로 옮긴 것, 2014~ 는 국토부 API, 2026-11-26~27 수집). "
            "패널 격자가 2011-01부터라 2006~2010 거래는 원래도 쓰이지 않습니다(14_gu24.py:42).",
        },
        "data/proc/jeonse_gu_month.csv": {
            "source": "(b) 국토교통부 아파트 전월세 실거래 구×계약월 snapshot, "
            + rel(adapters.HISTORY_DIR)
            + "/rent",
            "rule": "13_collect_jeonse.py:43-48: 월세 0·보증금>0·면적>0 인 행의 보증금/면적 중위값(jeonse_ppm), 건수(jeonse_n), "
            "전체 행 수(rent_total); 계약월 2013-01~2026-09(원래 수집 범위 2013Q1~2026Q3로 자름)",
            "rows": len(jeonse),
            "months": [jeonse.ym.min(), jeonse.ym.max(), int(jeonse.ym.nunique())],
            "substitution": "원래는 rt.molit.go.kr 분기 CSV의 '전월세구분'=='전세' & 월세 0. snapshot에는 전월세구분 열이 없어 월세 0으로만 판정",
        },
        "data/proc/base_rate_monthly.csv": {
            "source": "(b) 한국은행 ECOS 722Y001/0101000 월별 기준금리, "
            + rel(adapters.RATES_PATH),
            "rule": "ym, base_rate(연%)",
            "rows": len(rate),
            "months": [rate.ym.min(), rate.ym.max()],
            "substitution": "원래는 BOK 변경 이력에서 만든 월말 금리(2005-01~). ECOS 월값은 월중 변경(예: 2020-05-28, 2024-11-28, "
            "2025-05-29) 달에 변경 후 값이라 월말 금리와 같은 정의로 보입니다. 2011-01부터라 rate_change(12개월 차)는 2011년에 결측이나 "
            "그 달들은 뉴스 결합(2014-01~)에서 빠집니다.",
        },
        "out/seoul_news/monthly.csv": {
            "source": "(a) 그 분석의 커밋된 결과 projects/mskim-ongoing/poc/out/lag2007/rule_monthly.csv (sha256 "
            + adapters.sha256(adapters.rule_monthly_path(m_dir))
            + ")",
            "rule": "2014-01~2026-11만(12_seoul_news.py:77-78). tone_index 그대로, tone_coverage = (상승+하락+보합)/n (12_seoul_news.py:145-146)",
            "rows": len(city),
            "months": [city.ym.min(), city.ym.max()],
            "substitution": "원래 파일은 12_seoul_news.py 출력. 72_news_corpus_2007.py가 2014년 이후 tone_index가 원래 monthly.csv와 "
            "최대 절대차 0으로 같음을 확인했고(projects/mskim-ongoing/poc/out/lag2007/corpus_checks.csv), 2014년 이후 기사 45,548건의 후보·방향 라벨도 같다고 확인했으므로 "
            "n·상승·하락·보합과 tone_coverage도 같은 값입니다(tone_coverage 자체를 대조한 기록은 없음).",
        },
        "out/seoul_news/district_monthly.csv": {
            "source": "없음 — 자리 표시",
            "rule": "달(2014-01~2026-11) × 25개 구 행, use_city=True, 특성 열(tone_coverage, tone_index_feature, "
            "outlook_tone_index_feature, topic_1~3_feature)은 모두 결측",
            "rows": len(city) * 25,
            "substitution": "구별 기사 논조·전망 논조·LDA 토픽은 기사 원문(poc/data/raw/news)이 있어야 만들 수 있어 만들지 않았습니다. "
            "panel()의 결합(14_gu24.py:60-61)이 이 파일을 요구해서 행만 둡니다. 이 열을 쓰는 모델·출력은 실행하지 않았고 panel.parquet 저장본에서도 뺐습니다.",
        },
    }


def _headline(directory) -> dict:
    rq1 = pd.read_csv(directory / "rq1.csv").iloc[0].to_dict()
    rq3 = pd.read_csv(directory / "rq3_interaction.csv")
    decision = pd.read_csv(directory / "decision.csv")
    joint = (
        rq3.groupby("lag")
        .agg(joint_p=("joint_p", "first"), n_month=("n_month", "first"))
        .reset_index()
    )
    interaction = rq3[rq3.term.str.contains(":tone")]
    return {
        "rq1": rq1,
        "rq3_joint": joint.to_dict("records"),
        "rq3_interaction_terms": interaction.to_dict("records"),
        "decision": decision.to_dict("records"),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m housing_workbench.select_m", description=__doc__
    )
    parser.add_argument("--m-dir", type=Path, default=adapters.DEFAULT_M_DIR,
                        help="방향·사건연구 분석 폴더(팀 저장소 projects/mskim-ongoing, 읽기만 함)")  # fmt: skip
    args = parser.parse_args(argv)
    if args.m_dir is None:
        parser.error(
            "방향·사건연구 분석 폴더를 찾지 못했습니다. --m-dir <팀 저장소>/projects/mskim-ongoing 을 주세요."
        )
    m_dir = args.m_dir
    if not adapters.script_path(m_dir).exists():
        parser.error(f"{adapters.script_path(m_dir)} 가 없습니다. --m-dir 를 확인하세요.")
    target = OUT / "14_gu24"
    if (target / "result.json").exists():
        raise SystemExit(f"이미 결과가 있습니다: {target}. 덮어쓰지 않습니다.")
    started = time.time()
    if WORK.exists():
        shutil.rmtree(WORK)
    inputs = _build_inputs(WORK, m_dir)
    script = adapters.script_path(m_dir)
    copy = adapters.copy_script(script, WORK)
    module = gu24.load_module(copy)
    run = gu24.run_partial(module)
    target.mkdir(parents=True, exist_ok=True)
    produced = sorted(p.name for p in module.OUT.iterdir())
    for name in produced:
        shutil.copyfile(module.OUT / name, target / name)
    result = {
        "label": LABEL,
        "nature": NATURE,
        "analysis": "방향·사건연구 분석",
        "script": "projects/mskim-ongoing/poc/src/14_gu24.py",
        "script_sha256": adapters.sha256(script),
        "script_copy_sha256": adapters.sha256(copy),
        "script_source": "팀 저장소 projects/mskim-ongoing/poc/src/14_gu24.py (위 해시는 그 파일의 해시)",
        "how_run": "복사본을 importlib로 모듈 '14_gu24'로 불러옴(ROOT=복사본 위치, 경로 상수 패치 없음). main()은 부르지 않고, "
        "housing_workbench/select_m/gu24.py:run_partial 이 main()(14_gu24.py:282-372)의 문장을 같은 순서로 따라가며 "
        "특성 묶음을 '정형'(BASE) 하나로 줄여 실행. 모듈 함수 panel·crossvalidate·clustering·design·metrics·inference·decisions는 그대로 호출.",
        "deviations": [
            "특성 묶음 '논조'·'논조+토픽' 생략(구 뉴스 입력 없음). 그래서 decisions()의 모델 전략은 선택 모델의 '정형' 예측 하나뿐입니다.",
            "14_gu24.py:306 의 len(test)==823 단언은 그 분석의 자료 기준 값이라 단언하지 않고 기록만 합니다(아래 checks).",
            "figures()·plot_segments()는 논조 예측이 필요해 생략.",
            "panel.parquet 저장본에서 자리 표시 구 뉴스 열(use_city, tone_coverage, TONE, TOPICS)을 뺌.",
            "라이브러리 판: 원래 statsmodels 0.14.6·scipy 1.17.1·numpy 2.3.5·pandas 3.1.1·scikit-learn 1.9.1, "
            "여기서는 statsmodels 0.15.0·scipy 1.18.1·numpy 2.5.5·pandas 3.1.1·scikit-learn 1.9.1.",
        ],
        "inputs": inputs,
        "skipped": gu24.PARTIAL_SKIPPED,
        "caveats": CAVEATS,
        "run": run,
        "checks": {
            "test_rows": run["n_test"],
            "test_rows_in_original_assert": 823,
            "train_rows": run["n_train"],
            "train_rows_in_16_matched_prices_assert": 1750,
        },
        "outputs": produced,
        "headline": _headline(target),
        "other_scripts": OTHER_SCRIPTS,
        "seconds": round(time.time() - started, 1),
    }
    write_json(target / "result.json", result)
    write_json(
        OUT / "other_scripts.json", {"label": LABEL, "nature": NATURE, "scripts": OTHER_SCRIPTS}
    )
    print(json.dumps(result["run"], ensure_ascii=False))


if __name__ == "__main__":
    main()
