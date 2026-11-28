import math

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("statsmodels")
pytest.importorskip("scipy")

from housing_workbench.seasonality import seasonality_report, seoul_monthly, stl_strength


def seasonal_panel(amplitude: float, months: int = 96, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for code, name, scale in [
        ("11110", "종로구", 1.0),
        ("11680", "강남구", 2.0),
        ("11440", "마포구", 1.5),
    ]:
        for t, month in enumerate(pd.period_range("2015-01", periods=months, freq="M")):
            season = amplitude * math.sin(2 * math.pi * (month.month - 1) / 12)
            price = scale * 1000 * (1 + 0.004 * t) * (1 + season) * (1 + rng.normal(0, 0.002))
            trades = round(100 * (1 + 2 * season) * scale + rng.integers(0, 3))
            rows.append(
                {
                    "gu_code": code,
                    "gu": name,
                    "month": str(month),
                    "price_per_m2": price,
                    "jeonse_ratio": 0.6,
                    "base_rate": 2.0,
                    "trade_cnt": max(trades, 1),
                    "news_tone": None,
                    "news_count": None,
                    "missing_price": False,
                }
            )
    return pd.DataFrame(rows)


def test_seoul_series_uses_district_median_price_and_summed_trades():
    panel = seasonal_panel(0.0, months=30)
    monthly = seoul_monthly(panel).set_index("month")
    first = panel.loc[panel.month.eq("2015-01")]
    assert monthly.loc["2015-01", "price_median"] == pytest.approx(first.price_per_m2.median())
    assert monthly.loc["2015-01", "trade_cnt"] == first.trade_cnt.sum()
    assert len(monthly) == 30


def test_gap_in_months_is_rejected():
    panel = seasonal_panel(0.0, months=30)
    with pytest.raises(ValueError, match="빠진 달"):
        seoul_monthly(panel.loc[panel.month.ne("2016-03")])


def test_strengths_follow_hyndman_definition_on_known_signals():
    index = pd.period_range("2010-01", periods=120, freq="M").astype(str)
    rng = np.random.default_rng(1)
    t = np.arange(120)
    seasonal = 10 * np.sin(2 * np.pi * t / 12)
    strong = stl_strength(pd.Series(0.5 * t + seasonal + rng.normal(0, 0.5, 120), index=index))
    flat = stl_strength(pd.Series(rng.normal(0, 1, 120), index=index))
    assert strong["seasonal_strength"] > 0.9
    assert strong["trend_strength"] > 0.9
    assert flat["seasonal_strength"] < 0.5
    assert 0 <= flat["trend_strength"] <= 1
    peak = max(strong["seasonal_by_calendar_month"], key=lambda row: row["seasonal_mean"])
    assert peak["calendar_month"] == 4  # sin peaks three months after January


def test_report_detects_calendar_month_effect_only_when_present():
    seasonal = seasonality_report(seasonal_panel(0.05))
    flat = seasonality_report(seasonal_panel(0.0, seed=3))
    assert seasonal["price_change_by_calendar_month"]["p_value"] < 0.01
    assert flat["price_change_by_calendar_month"]["p_value"] > 0.01
    assert seasonal["price_stl"]["seasonal_strength"] > flat["price_stl"]["seasonal_strength"]
    assert len(seasonal["trade_stl"]["seasonal_by_calendar_month"]) == 12
    assert seasonal["status"] == "exploratory"
