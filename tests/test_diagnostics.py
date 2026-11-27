import json

import pandas as pd
import pytest

pytest.importorskip("scipy")
pytest.importorskip("sklearn")
pytest.importorskip("statsmodels")

from test_validation import historical_panel

from housing_workbench.diagnostics import build_diagnostics, monthly_block_bootstrap
from housing_workbench.experiments import run_holdout


def test_monthly_block_bootstrap_reports_direction_and_withholds_short_series_ci():
    values = pd.Series([-3.0, -1.0, 2.0, -2.0], index=["2020-01", "2020-02", "2020-03", "2020-04"])
    short = monthly_block_bootstrap(values, block_months=2, seed=7)
    assert short["mean_error_difference_pp"] == pytest.approx(-1.0)
    assert short["interpretation"] == "negative_favors_model"
    assert short["effective_nonoverlap_blocks"] == 2
    assert short["ci_95"] is None
    assert short["status"] == "insufficient_blocks"

    long = pd.Series(
        [-2.0] * 12, index=pd.period_range("2020-01", periods=12, freq="M").astype(str)
    )
    enough = monthly_block_bootstrap(long, block_months=2, seed=7, repetitions=200)
    assert enough["effective_nonoverlap_blocks"] == 6
    assert enough["ci_95"] == pytest.approx([-2.0, -2.0])


def test_monthly_blocks_do_not_join_months_across_a_calendar_gap():
    months = pd.period_range("2020-01", periods=13, freq="M").astype(str)
    values = pd.Series([-2.0] * 13, index=months).drop("2020-07")
    result = monthly_block_bootstrap(values, block_months=2, seed=7)
    assert result["months"] == 12
    assert result["missing_calendar_months"] == 1
    assert result["status"] == "calendar_gaps"
    assert result["ci_95"] is None
    assert result["mean_error_difference_pp"] == -2.0


def test_diagnostics_are_json_safe_and_do_not_claim_news_rq1_without_news():
    panel = historical_panel()
    _, predictions, _ = run_holdout(
        panel, test_start="2020-01", test_end="2020-06", include_xgboost=False
    )
    result = build_diagnostics(
        panel,
        predictions,
        test_start="2020-01",
        horizon=24,
        reporting_lag=1,
        as_of_month="2023-12",
        seed=9,
    )
    json.dumps(result, allow_nan=False)
    assert result["rq1_news"]["status"] == "needs_news"
    assert result["linear_regression"]["fit_scope"] == "training rows only"
    assert (
        result["linear_regression"]["coefficient_unit"]
        == "target percentage points per 1 training SD"
    )
    assert result["model_error_comparison"]["models"]
    assert all(row["ci_95"] is None for row in result["model_error_comparison"]["models"])


def test_future_holdout_price_changes_cannot_change_train_only_coefficients():
    original = historical_panel()
    _, predictions, _ = run_holdout(
        original, test_start="2020-01", test_end="2020-06", include_xgboost=False
    )
    first = build_diagnostics(original, predictions, test_start="2020-01", as_of_month="2023-12")
    changed = original.copy()
    changed.loc[changed.month.ge("2022-01"), "price_per_m2"] *= 4
    _, changed_predictions, _ = run_holdout(
        changed, test_start="2020-01", test_end="2020-06", include_xgboost=False
    )
    second = build_diagnostics(
        changed, changed_predictions, test_start="2020-01", as_of_month="2023-12"
    )
    assert first["linear_regression"]["coefficients"] == second["linear_regression"]["coefficients"]
    assert first["linear_regression"]["train_digest"] == second["linear_regression"]["train_digest"]


def test_model_vs_mean_error_difference_uses_paired_gu_month_rows():
    months = pd.period_range("2020-01", periods=120, freq="M").astype(str)
    rows = []
    for month in months:
        for code in ("11110", "11680"):
            rows.extend(
                [
                    {
                        "gu_code": code,
                        "month": month,
                        "model": "과거 평균",
                        "feature_group": "baseline",
                        "y_true": 10.0,
                        "y_pred": 14.0,
                    },
                    {
                        "gu_code": code,
                        "month": month,
                        "model": "선형회귀",
                        "feature_group": "B0",
                        "y_true": 10.0,
                        "y_pred": 11.0,
                    },
                ]
            )
    predictions = pd.DataFrame(rows)
    from housing_workbench.diagnostics import paired_error_differences

    result = paired_error_differences(predictions, block_months=24, seed=1)
    learned = next(row for row in result["models"] if row["model"] == "선형회귀")
    assert learned["mean_error_difference_pp"] == pytest.approx(-3.0)
    assert learned["paired_rows"] == 240
    assert learned["ci_95"] == pytest.approx([-3.0, -3.0])
