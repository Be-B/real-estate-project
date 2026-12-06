import json
import math

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("statsmodels")

from housing_workbench.districts import DISTRICTS
from housing_workbench.plan_tests import (
    break_even_pct,
    conventional_threshold,
    kpi_evaluation,
    nonoverlap_blocks,
    panel_as_of_month,
    rq3_interaction_test,
)

HORIZON = 6


def interaction_panel(slopes: dict[str, float], *, months=84, per_type=3, seed=0):
    """Prices built so the 6-month forward return is planted: slope[type]·tone + noise."""
    rng = np.random.default_rng(seed)
    periods = pd.period_range("2014-01", periods=months, freq="M").astype(str)
    rate = rng.uniform(1.0, 3.5, months)
    codes = list(DISTRICTS.items())
    rows, assignments = [], []
    for type_index, (name, slope) in enumerate(slopes.items()):
        for offset in range(per_type):
            code, gu = codes[type_index * per_type + offset]
            assignments.append({"gu_code": code, "cluster_name": name})
            tone = rng.uniform(-1, 1, months)
            price = np.empty(months)
            price[:HORIZON] = 800 + rng.uniform(-20, 20, HORIZON)
            for t in range(months - HORIZON):
                planted = 2 + slope * tone[t] + rng.normal(0, 0.5)
                price[t + HORIZON] = price[t] * (1 + planted / 100)
            for t, month in enumerate(periods):
                rows.append(
                    {
                        "gu_code": code,
                        "gu": gu,
                        "month": month,
                        "price_per_m2": price[t],
                        "jeonse_ratio": rng.uniform(0.5, 0.7),
                        "base_rate": rate[t],
                        "trade_cnt": int(rng.integers(5, 60)),
                        "news_tone": tone[t],
                        "news_count": 10,
                        "missing_price": False,
                        "used_seoul_fallback": t % 2 == 0,
                    }
                )
    return pd.DataFrame(rows), pd.DataFrame(assignments)


def test_interaction_test_recovers_planted_type_slopes():
    planted = {"유형1": 0.0, "유형2": 4.0, "유형3": -4.0}
    panel, assignments = interaction_panel(planted)
    result = rq3_interaction_test(panel, assignments, horizon=HORIZON, as_of_month="2020-06")

    slopes = {row["cluster_name"]: row for row in result["news_tone_slopes"]}
    for name, value in planted.items():
        low, high = slopes[name]["ci_95"]
        assert low <= value <= high
        assert slopes[name]["news_tone_slope"] == pytest.approx(value, abs=0.5)
    wald = result["joint_wald"]
    assert wald["df"] == 2 and wald["reject_null"] and wald["p_value"] < 1e-6
    assert result["reference_type"] == "유형1"
    # Labels mature only through as_of - horizon - lag; ret_12m needs 12 months of history.
    assert result["sample"]["last_month"] == "2019-11"
    assert result["sample"]["first_month"] == "2015-01"
    assert result["sample"]["seoul_fallback_share"] == pytest.approx(0.5, abs=0.02)
    assert result["covariance"]["maxlags"] == HORIZON
    json.dumps(result, allow_nan=False)


def test_interaction_test_does_not_reject_equal_slopes():
    panel, assignments = interaction_panel({"유형1": 3.0, "유형2": 3.0, "유형3": 3.0}, seed=1)
    result = rq3_interaction_test(panel, assignments, horizon=HORIZON, as_of_month="2020-06")
    assert not result["joint_wald"]["reject_null"]
    for row in result["news_tone_slopes"]:
        assert row["ci_95"][0] <= 3.0 <= row["ci_95"][1]


def test_break_even_matches_hand_calculation():
    # 84,000만원 purchase, 50,400만원 deposit, equity 30%, both rates 2.5 + 1.5 = 4%:
    # (58,800 − 25,200) × 4% × 2 years / 84,000 = 3.2%
    assert break_even_pct(1000, 600, 2.5) == pytest.approx(3.2)


def kpi_inputs():
    panel = pd.DataFrame(
        {
            "gu_code": ["11110"] * 4,
            "month": ["2022-01", "2022-02", "2022-03", "2022-04"],
            "price_per_m2": [1000.0] * 4,
            "jeonse_per_m2": [600.0] * 4,
            "jeonse_ratio": [0.7, 0.5, 0.7, 0.7],
            "base_rate": [2.5] * 4,
        }
    )
    predictions = pd.DataFrame(
        {
            "gu_code": ["11110"] * 4,
            "month": panel.month,
            "model": "XGBoost",
            "feature_group": "B1",
            "y_true": [10.0, 1.0, 5.0, -2.0],
            "y_pred": [4.0, 4.0, 1.0, 0.0],
        }
    )
    return panel, predictions


def test_kpi_metrics_on_hand_checkable_example():
    panel, predictions = kpi_inputs()
    result = kpi_evaluation(predictions, panel, {None: 0.6})
    # break-even 3.2 → actual buy T F T F; model buy T T F F; conventional buy T F T T
    (model,) = result["models"]
    assert (model["buy_signals"], model["actual_buy"], model["true_positive"]) == (2, 2, 1)
    assert model["precision"] == 0.5 and model["recall"] == 0.5 and model["accuracy"] == 0.5
    assert model["mean_realized_advantage_pp"] == pytest.approx((6.8 - 2.2) / 4)
    conventional = result["conventional"]
    assert conventional["precision"] == pytest.approx(2 / 3)
    assert conventional["recall"] == 1.0 and conventional["accuracy"] == 0.75
    assert conventional["mean_realized_advantage_pp"] == pytest.approx((6.8 + 1.8 - 5.2) / 4)
    primary = result["primary_comparison"]
    assert primary["mean_advantage_difference_pp"] == pytest.approx(1.15 - 0.85)
    assert primary["effective_nonoverlap_blocks"] == 0
    assert primary["status"] == "insufficient_blocks" and primary["ci_95"] is None
    json.dumps(result, allow_nan=False)


def test_kpi_uses_each_folds_own_threshold_and_handles_no_buy_signal():
    panel, predictions = kpi_inputs()
    predictions["fold"] = [1, 1, 2, 2]
    predictions["y_pred"] = -10.0
    result = kpi_evaluation(predictions, panel, {1: 0.6, 2: 0.75})
    assert result["conventional"]["buy_signals"] == 1  # only fold 1's 0.7 ≥ 0.6
    (model,) = result["models"]
    assert model["precision"] is None and model["mean_realized_advantage_pp"] == 0


def test_kpi_drops_rows_without_jeonse_price():
    panel, predictions = kpi_inputs()
    panel.loc[1, "jeonse_per_m2"] = math.nan
    result = kpi_evaluation(predictions, panel, {None: 0.6})
    assert result["rows_dropped_missing_panel_values"] == 1
    assert result["district_months"] == 3


def test_blocks_count_only_full_blocks_inside_contiguous_runs():
    months = [
        *pd.period_range("2018-06", "2019-11", freq="M").astype(str),
        *pd.period_range("2022-01", "2024-10", freq="M").astype(str),
    ]
    assert nonoverlap_blocks(months, 24) == 1
    assert nonoverlap_blocks(months, 6) == 3 + 5


def test_threshold_and_as_of_helpers():
    panel = pd.DataFrame(
        {"month": ["2016-01", "2016-02", "2016-03"], "jeonse_ratio": [0.6, 0.8, 0.1]}
    )
    assert conventional_threshold(panel, "2016-02") == {
        "train_end": "2016-02",
        "rows": 2,
        "threshold": pytest.approx(0.7),
    }
    assert panel_as_of_month({"data_as_of": "2026-11-26T06:51:22.467631+00:00"}) == "2026-11"
