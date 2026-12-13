"""10f: why the 24-month models erred far more than the historical mean (보충 10 item 3). No refit.

Stage 10 stored summaries only (``10_rq2/result.json``), not its test predictions, so the by-year
table for the fixed split exists only for XGBoost + news (stage 12 ``expected_vs_actual``). The
other models' fixed-split errors are available overall only. Stage 10e stored the same by-year
summary for every model under monthly re-fitting; it is shown separately and labelled as such.
The target distribution (training origins vs test origins) is computed from the frozen panel's
labels (no model involved).
"""

from __future__ import annotations

import json

import pandas as pd

from housing_workbench.proposal_run import config as frozen
from housing_workbench.select.common import PUBLISHED
from housing_workbench.validation import price_labels

MODELS = [
    ("과거 평균", "baseline"),
    ("XGBoost", "B0"),
    ("XGBoost", "B1"),
    ("선형회귀", "B0"),
    ("선형회귀", "B1"),
]
TRAIN = ("2014-01", "2019-11")


def _load(name: str) -> dict:
    return json.loads((PUBLISHED / name).read_text(encoding="utf-8"))


def fixed_split_tables(s10: dict, s12: dict) -> tuple[list[dict], list[dict]]:
    by_year = [{"model": "XGBoost", "feature_group": "B1", "origin_year": r["origin_year"], "rows": r["rows"],
                "mean_prediction_pp": r["mean_predicted_pct"], "mean_actual_pp": r["mean_actual_pct"],
                "mean_error_pp": r["mean_predicted_pct"] - r["mean_actual_pct"]}
               for r in s12["expected_vs_actual"]["by_origin_year"]]  # fmt: skip
    metrics = {(m["model"], m["feature_group"]): m for m in s10["holdout"]["metrics"]}
    overall = [{"model": m, "feature_group": g, "rows": metrics[(m, g)]["n_test"], "mae_pp": metrics[(m, g)]["mae_pp"],
                "rmse_pp": metrics[(m, g)]["rmse_pp"], "r2": metrics[(m, g)]["r2"]} for m, g in MODELS]  # fmt: skip
    return by_year, overall


def expanding_table(s10e: dict) -> list[dict]:
    keep = set(MODELS)
    return [{**r, "mean_error_pp": r["mean_prediction_pp"] - r["mean_actual_pp"]}
            for r in s10e["by_origin_year"] if (r["model"], r["feature_group"]) in keep]  # fmt: skip


def target_distribution(panel: pd.DataFrame) -> list[dict]:
    labels = price_labels(panel, frozen.HORIZON, frozen.REPORTING_LAG)
    labels = labels[labels.target.notna()]
    out = []
    for name, (a, b) in (
        ("train_origins", TRAIN),
        ("test_origins", (frozen.TEST_START, frozen.TEST_END)),
    ):
        t = labels.loc[labels.month.between(a, b), "target"]
        out.append({"origins": name, "first": a, "last": b, "rows": int(len(t)), "mean_pp": float(t.mean()),
                    "q25_pp": float(t.quantile(0.25)), "median_pp": float(t.median()), "q75_pp": float(t.quantile(0.75)),
                    "share_negative": float((t < 0).mean())})  # fmt: skip
    for year in ("2022", "2023", "2024"):
        t = labels.loc[
            labels.month.str.startswith(year) & labels.month.le(frozen.TEST_END), "target"
        ]
        out.append({"origins": f"test_{year}", "first": f"{year}-01", "last": min(f"{year}-12", frozen.TEST_END),
                    "rows": int(len(t)), "mean_pp": float(t.mean()), "q25_pp": float(t.quantile(0.25)),
                    "median_pp": float(t.median()), "q75_pp": float(t.quantile(0.75)), "share_negative": float((t < 0).mean())})  # fmt: skip
    return out


def run(panel: pd.DataFrame) -> tuple[dict, dict]:
    s10, s12, s10e = (
        _load("10_rq2/result.json"),
        _load("12_decision/result.json"),
        _load("10e_expanding/result.json"),
    )
    by_year, overall = fixed_split_tables(s10, s12)
    expanding = expanding_table(s10e)
    dist = target_distribution(panel)
    result = {
        "what_was_stored": "10단계는 시험 예측값을 저장하지 않았습니다(10_rq2/result.json에 요약만). 새로 학습하지 않으므로, 고정 분할의 연도별 표는 12단계가 저장한 XGBoost +뉴스 값만 있고, 다른 모델은 전체 MAE만 있습니다. 10e(시험 월마다 다시 학습)가 저장한 연도별 표를 따로 붙였습니다. 이것은 고정 분할이 아닙니다.",
        "fixed_split_by_origin_year": by_year,
        "fixed_split_overall": overall,
        "expanding_refit_by_origin_year_10e": expanding,
        "target_distribution": dist,
        "sources": ["artifacts/proposal-run-v1/12_decision/result.json (expected_vs_actual)",
                    "artifacts/proposal-run-v1/10_rq2/result.json (holdout.metrics)",
                    "artifacts/proposal-run-v1/10e_expanding/result.json (by_origin_year)",
                    "동결 패널의 24개월 목표(price_labels)"],
        "mean_error": "평균 오차 = 평균 예측 − 평균 실제(%p). 양수면 과대 예측",
    }  # fmt: skip
    files = {"fixed_split_by_year.csv": pd.DataFrame(by_year), "fixed_split_overall.csv": pd.DataFrame(overall),
             "expanding_by_year_10e.csv": pd.DataFrame(expanding), "target_distribution.csv": pd.DataFrame(dist)}  # fmt: skip
    return result, files
