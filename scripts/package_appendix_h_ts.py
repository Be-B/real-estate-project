"""Appendix H items 6–8 (search interest, Seoul time series, policy event study): aggregates only."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from housing_workbench.artifacts import load_bundle
from housing_workbench.event_study import event_study
from housing_workbench.news_sentiment import compare_runs
from housing_workbench.search_trends import (
    TREND_TERMS,
    add_trend_features,
    fetch_google_trends,
    parse_multiline,
    run_holdout_with_trends,
    run_rolling_with_trends,
)
from housing_workbench.seoul_timeseries import (
    analyze_period,
    seoul_article_count,
    seoul_news_mean,
    seoul_price_change,
    summarize_series,
)

_COMPARISON_KEYS = (
    "model",
    "paired_rows",
    "mean_error_difference_pp",
    "interpretation",
    "months",
    "block_months",
    "effective_nonoverlap_blocks",
    "ci_95",
    "status",
)
_RAW_NAME = "trends_KR_2014-01_2026-10.json"


def _comparison(predictions: pd.DataFrame, horizon: int) -> list[dict]:
    result = compare_runs(
        predictions, predictions, group_a="B0", group_b="B0t", block_months=horizon, seed=42
    )
    return [{key: row[key] for key in _COMPARISON_KEYS if key in row} for row in result["models"]]


def _trends(raw_dir: Path, fetch: bool) -> tuple[dict, pd.DataFrame | None]:
    path = raw_dir / _RAW_NAME
    if not path.exists():
        if not fetch:
            return {"status": "not_fetched", "reason": "run with --fetch-trends"}, None
        raw = fetch_google_trends(list(TREND_TERMS.values()))
        raw_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(raw, ensure_ascii=False) + "\n")
    raw = json.loads(path.read_text())
    info = {
        "status": raw["status"],
        "source": "Google Trends web endpoints (explore + widgetdata/multiline), one request",
        "terms": TREND_TERMS,
        "geo": "KR",
        "attempts": raw["attempts"],
        "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    if raw["status"] != "collected":
        info["note"] = "collection blocked; item 6 stopped without substituting another source"
        return info, None
    trends = parse_multiline(raw["multiline"], list(TREND_TERMS))
    info.update(
        {
            "time": raw["time"],
            "months": len(trends),
            "first_month": trends.month.min(),
            "last_month": trends.month.max(),
            "summary": {
                column: {
                    "mean": float(trends[column].mean()),
                    "max": float(trends[column].max()),
                    "min": float(trends[column].min()),
                    "share_le_2": float(trends[column].le(2).mean()),
                }
                for column in TREND_TERMS
            },
        }
    )
    return info, trends


def _b0t(panel: pd.DataFrame, trends: pd.DataFrame, as_of: str) -> list[dict]:
    panel = add_trend_features(panel, trends, lag=1)
    output = []
    for horizon in (24, 6, 12):
        test_end = str(pd.Period(as_of, freq="M") - horizon - 1)
        metrics, predictions, context = run_holdout_with_trends(
            panel, test_start="2022-01", test_end=test_end, horizon=horizon, as_of_month=as_of
        )
        pooled, plan = run_rolling_with_trends(
            panel, reserved_test_start="2022-01", as_of_month=as_of, horizon=horizon
        )
        rolling = []
        for (model, group), rows in pooled.groupby(["model", "feature_group"], sort=False):
            if group in ("B0", "B0t", "S0") and rows.fold.nunique() == len(plan["folds"]):
                errors = rows.y_pred - rows.y_true
                rolling.append(
                    {
                        "model": model,
                        "feature_group": group,
                        "mae_pp": float(errors.abs().mean()),
                        "n_test": len(rows),
                    }
                )
        output.append(
            {
                "horizon_months": horizon,
                "test_start": "2022-01",
                "test_end": test_end,
                "as_of_month": as_of,
                "features_b0t": context["features"]["B0t"],
                "b0_replication_check": context["b0_replication_check"],
                "metrics": metrics.loc[
                    metrics.feature_group.isin(["baseline", "S0", "B0", "B0t"]),
                    ["model", "feature_group", "mae_pp", "rmse_pp", "r2", "n_train", "n_test"],
                ].to_dict(orient="records"),
                "holdout_b0t_minus_b0": _comparison(predictions, horizon),
                "rolling": {
                    "eligible_folds": plan["eligible_folds"],
                    "folds": [{k: f[k] for k in ("fold", "start", "end")} for f in plan["folds"]],
                    "summary": rolling,
                    "pooled_b0t_minus_b0": _comparison(pooled, horizon),
                },
            }
        )
    return output


def _timeseries(panel: pd.DataFrame, title_panel: pd.DataFrame) -> dict:
    series = pd.concat(
        [
            seoul_price_change(panel),
            seoul_news_mean(title_panel).rename("tone_title"),
            seoul_news_mean(panel).rename("tone_loc"),
            seoul_article_count(panel).rename("news_count"),
        ],
        axis=1,
    )
    periods = {
        "pre_test_2014_2021": series.loc[: pd.Period("2021-12", freq="M")],
        "full": series,
    }
    specs = {"title": "tone_title", "location": "tone_loc"}
    results = {}
    for period, data in periods.items():
        results[period] = {
            spec: analyze_period(
                data[["price_chg", tone, "news_count"]],
                shocks=[tone, "news_count"],
                response="price_chg",
            )
            for spec, tone in specs.items()
        }
    return {
        "definitions": {
            "price_chg": "median across districts of month-over-month % change in price_per_m2 (seoul-newskl-v1-panel)",
            "tone_title": "mean across districts of news_tone, seoul-newsk-v1-panel (local classifier, title district)",
            "tone_loc": "mean across districts of news_tone, seoul-newskl-v1-panel (local classifier, location entities)",
            "news_count": "seoul_count (total Seoul articles per month), raw level",
            "var": "levels as defined, constant, AIC lag 1..6; Granger = VAR F test of excluding the causing variable's lags",
            "local_projection": "price_chg_{t+h} on 1-SD shock_t + lags 1..p of all three variables (p = VAR AIC lag), Newey–West maxlags = h",
        },
        "series_summary": summarize_series(series.dropna()),
        "periods": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-dir", type=Path, default=Path("artifacts/seoul-newskl-v1-panel"))
    parser.add_argument(
        "--title-panel",
        type=Path,
        default=Path("artifacts/seoul-newsk-v1-panel/district_month.csv"),
    )
    parser.add_argument("--events", type=Path, default=Path("data/reference/policy_events.csv"))
    parser.add_argument("--trends-dir", type=Path, default=Path("data/raw/google-trends"))
    parser.add_argument("--fetch-trends", action="store_true")
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/appendix_h_ts.json")
    )
    args = parser.parse_args()
    bundle = load_bundle(args.panel_dir)
    panel = bundle.panel
    as_of = pd.Timestamp(bundle.manifest["data_as_of"]).strftime("%Y-%m")
    title_panel = pd.read_csv(args.title_panel, dtype={"gu_code": str})
    events = pd.read_csv(args.events, dtype=str, keep_default_na=False)

    trends_info, trends = _trends(args.trends_dir, args.fetch_trends)
    search = {"collection": trends_info}
    if trends is not None:
        search["b0t"] = _b0t(panel, trends, as_of)

    change = seoul_price_change(panel)
    payload = {
        "schema": "appendix_h_ts.v1",
        "protocol": "docs/improvement-protocol.md 부록 H 6–8 (committed d3fcc2f before any run)",
        "status": "exploratory",
        "notice": (
            "시험 기간(2022-01 이후)을 이미 확인한 뒤의 탐색적 분석이며 다중 비교를 보정하지 않았습니다. "
            "B0t−B0은 같은 모델의 월평균 절대오차 차이(음수는 B0t 쪽 오차가 작음), 블록 길이 = 예측 기간, "
            "seed 42, 비중첩 블록 5개 미만이면 CI 보류. 시계열·사건 연구는 표본 내 서술이며 인과 효과가 아닙니다."
        ),
        "deviations": [
            "6: pytrends was not used; the same public Trends web endpoints were called directly with requests (no new dependency).",
            "6: B0t was fitted by search_trends.py with a copy of run_holdout's fixed pipeline because run_holdout has no extra-feature hook (experiments.py was not edited); each fit re-fits B0 and asserts it reproduces run_holdout's B0 predictions.",
            "6: Trends values are normalized jointly over 2014-01..2026-10, so the 0–100 scale uses the full-period maximum (a scale-only look-ahead; StandardScaler removes the common factor except integer rounding). The 2014-01 row has no lagged value and is median-imputed with an indicator like other missing features.",
            "7: transformations not specified by the protocol were fixed here before results: variables in levels, count as raw seoul_count, LP shock = 1 SD of the news variable with lags 1..p of all variables as controls and Newey–West maxlags = h; LP is reported for tone and count shocks.",
            "7: 'pre-test' period is 2014-02..2021-12 because the first price change needs 2014-01 as base.",
            "8: post − pre uses k = +1..+6 minus k = −3..−1 (k = 0 excluded); events without a complete −3..+6 window are dropped; block bootstrap resamples calendar years of announcements (≥5 year blocks required).",
        ],
        "llm_excluded": (
            "부록 K에 따라 LLM 라벨 방향 지수 대신 고정 한국어 분류 모델 지수(제목 구 이름·위치 "
            "개체명)로 다시 계산했습니다."
        ),
        "search_trends": search,
        "seoul_timeseries": _timeseries(panel, title_panel),
        "event_study": event_study(change, events, seed=42),
        "inputs_sha256": {
            "panel": hashlib.sha256(
                (args.panel_dir / "district_month.csv").read_bytes()
            ).hexdigest(),
            "title_panel": hashlib.sha256(args.title_panel.read_bytes()).hexdigest(),
            "events": hashlib.sha256(args.events.read_bytes()).hexdigest(),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"부록 H 6–8 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
