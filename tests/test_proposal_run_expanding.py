"""Plan supplement 6 (10e expanding window): synthetic checks of the pure helpers."""

import numpy as np
import pandas as pd
import pytest

from housing_workbench.proposal_run.expanding import (
    buy_signals,
    by_origin_year,
    expected_train_end,
    mae_table,
    origin_months,
    single_month_frame,
    training_rows,
)


def _frame(start="2014-01", end="2022-06") -> pd.DataFrame:
    months = pd.period_range(start, end, freq="M")
    rows = []
    for m in months:
        for gu in ("1", "2"):
            rows.append(
                {
                    "gu_code": gu,
                    "month": str(m),
                    "target": 1.0,
                    "past_return": 1.0,
                    "label_month": str(m + 24),
                    "label_available_month": str(m + 25),
                }
            )
    return pd.DataFrame(rows)


def test_origin_months_cover_34_months():
    months = origin_months()
    assert months[0] == "2022-01" and months[-1] == "2024-10" and len(months) == 34


def test_expected_train_end_is_26_months_before():
    assert expected_train_end("2022-01") == "2019-11"
    assert expected_train_end("2024-10") == "2022-08"


def test_training_rows_exclude_labels_not_published_before_test_month():
    frame = _frame()
    for month in ("2022-01", "2022-06"):
        train = training_rows(frame, month, "2030-01")
        assert (train.label_available_month < month).all()
        assert train.month.max() == expected_train_end(month)
        # the first origin whose label is published in the test month is not used
        excluded = str(pd.Period(month, freq="M") - 25)
        assert excluded not in set(train.month)


def test_single_month_frame_adds_copy_without_later_months():
    frame = _frame()
    window = single_month_frame(frame, "2022-03")
    assert window.month.max() == "2022-04"
    assert len(window.loc[window.month.eq("2022-04")]) == len(
        window.loc[window.month.eq("2022-03")]
    )
    assert not window.month.gt("2022-04").any()


def _predictions() -> pd.DataFrame:
    rows = []
    for model, group, shift in (("XGBoost", "B0", 2.0), ("XGBoost", "B1", 1.0)):
        for month in ("2022-01", "2023-01"):
            for gu in ("1", "2"):
                rows.append(
                    {"gu_code": gu, "gu": gu, "month": month, "model": model,
                     "feature_group": group, "y_true": 10.0, "y_pred": 10.0 + shift}
                )  # fmt: skip
    return pd.DataFrame(rows)


def test_mae_and_year_table():
    p = _predictions()
    assert mae_table(p) == {"XGBoost|B0": 2.0, "XGBoost|B1": 1.0}
    years = pd.DataFrame(by_origin_year(p))
    assert set(years.origin_year) == {"2022", "2023"}
    assert years.rows.eq(2).all()
    assert years.loc[years.feature_group.eq("B1"), "mean_prediction_pp"].eq(11.0).all()


def test_buy_signals_use_break_even_and_precision():
    p = _predictions()
    p = p.loc[p.feature_group.eq("B1")].assign(y_pred=[1000.0, -1000.0, 1000.0, -1000.0])
    panel = pd.DataFrame(
        {
            "gu_code": ["1", "2"] * 2,
            "gu": ["1", "2"] * 2,
            "month": ["2022-01"] * 2 + ["2023-01"] * 2,
            "price_per_m2": 1000.0,
            "jeonse_per_m2": 600.0,
            "base_rate": 3.0,
        }
    )
    out = buy_signals(p, panel)
    assert out["buy_signals"] == 2 and out["buy_share"] == pytest.approx(0.5)
    assert np.isclose(sum(y["rows"] for y in out["by_origin_year"]), 4)
