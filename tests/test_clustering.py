import json

import pandas as pd
import pytest

pytest.importorskip("sklearn")

from housing_workbench.clustering import cluster_districts
from housing_workbench.districts import DISTRICTS


def panel_for_clustering(months=48, districts=10):
    rows = []
    for index, (code, gu) in enumerate(list(DISTRICTS.items())[:districts]):
        for t, month in enumerate(pd.period_range("2014-01", periods=months, freq="M")):
            price = 700 + index * 90 + t * (2 + index % 3) + ((t % 5) - 2) * (index + 1)
            rows.append(
                {
                    "gu_code": code,
                    "gu": gu,
                    "month": str(month),
                    "price_per_m2": price,
                    "jeonse_ratio": 0.45 + index * 0.025 + (t % 3) / 100,
                    "base_rate": 2.0,
                    "trade_cnt": 15 + index * 4 + t % 7,
                    "news_tone": None,
                    "news_count": None,
                    "missing_price": False,
                }
            )
    return pd.DataFrame(rows)


def test_future_rows_cannot_change_train_period_clusters():
    panel = panel_for_clustering()
    first = cluster_districts(panel, training_end="2016-12")
    changed = panel.copy()
    future = changed.month.gt("2016-12")
    changed.loc[future, "price_per_m2"] *= 50
    changed.loc[future, "trade_cnt"] *= 20
    second = cluster_districts(changed, training_end="2016-12")
    assert first == second
    assert first["training_end_actual"] == "2016-12"
    assert first["status"] in {"stable", "exploratory"}
    assert len(first["assignments"]) == 10
    json.dumps(first, allow_nan=False)


def test_results_are_deterministic_and_cluster_numbers_are_neutral():
    first = cluster_districts(panel_for_clustering(), training_end="2017-12", seed=7)
    second = cluster_districts(panel_for_clustering(), training_end="2017-12", seed=7)
    assert first == second
    assert {row["cluster_name"] for row in first["assignments"]} == {
        f"유형{number}" for number in range(1, first["selected_k"] + 1)
    }
    assert first["model_use"].endswith("연결하지 않음")
    assert len(first["candidates"]) == 4
    assert sum(first["pca_explained_variance_ratio"]) <= 1.0000001


def test_calendar_gap_is_not_counted_as_a_monthly_return():
    panel = panel_for_clustering(months=36)
    panel = panel.loc[~panel.month.eq("2015-02")].copy()
    result = cluster_districts(panel, training_end="2016-12")
    rows = {row["gu_code"]: row for row in result["feature_rows"]}
    assert rows[next(iter(DISTRICTS))]["valid_price_months"] == 35
    assert rows[next(iter(DISTRICTS))]["adjacent_returns"] == 33


def test_too_few_complete_districts_and_constant_features_are_explicit():
    too_few = cluster_districts(panel_for_clustering(districts=7), training_end="2017-12")
    assert too_few["status"] == "insufficient_data"
    assert too_few["eligible_districts"] == 7

    constant = panel_for_clustering()
    for column, value in (("price_per_m2", 1000), ("jeonse_ratio", 0.5), ("trade_cnt", 10)):
        constant[column] = value
    result = cluster_districts(constant, training_end="2017-12")
    assert result["status"] == "constant_features"
    assert set(result["constant_features"]) == {
        "mean_price_per_m2",
        "mean_jeonse_ratio",
        "mean_trade_cnt",
        "return_volatility",
    }


def test_districts_without_24_valid_price_months_are_excluded():
    panel = panel_for_clustering(districts=10)
    code = next(iter(DISTRICTS))
    mask = panel.gu_code.eq(code) & panel.month.ge("2015-12")
    panel.loc[mask, "price_per_m2"] = None
    panel.loc[mask, "missing_price"] = True
    result = cluster_districts(panel, training_end="2017-12")
    assert result["eligible_districts"] == 9
    assert result["excluded_districts"] == [
        {
            "gu_code": code,
            "gu": DISTRICTS[code],
            "reason": "관측 가격 월이 24개 미만",
            "valid_price_months": 23,
        }
    ]
