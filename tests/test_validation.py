import pandas as pd
import pytest

from housing_workbench.validation import holdout_masks, price_labels


def historical_panel(end="2023-12"):
    rows = []
    for code, name, multiplier in [("11110", "종로구", 1), ("11680", "강남구", 2)]:
        for t, month in enumerate(pd.period_range("2014-01", end, freq="M")):
            rows.append(
                {
                    "gu_code": code,
                    "gu": name,
                    "month": str(month),
                    "price_per_m2": (1000 + t * 10) * multiplier,
                    "jeonse_ratio": 0.6,
                    "base_rate": 2 + t / 100,
                    "trade_cnt": 10,
                    "news_tone": None,
                    "news_count": None,
                    "missing_price": False,
                }
            )
    return pd.DataFrame(rows)


def test_holdout_uses_calendar_months_and_mature_training_labels():
    frame = price_labels(historical_panel(), 24, 1)
    train, test = holdout_masks(frame, "2020-01", "2020-06")
    assert frame.loc[train].month.max() == "2017-11"
    assert frame.loc[train].label_available_month.max() == "2019-12"
    assert frame.loc[test].month.nunique() == 6
    assert len(frame.loc[test]) == 6 * 2
    assert not (train & test).any()


def test_missing_calendar_month_does_not_turn_24_rows_into_24_months():
    panel = historical_panel()
    panel = panel.loc[~panel.month.eq("2014-02")]
    labeled = price_labels(panel)
    first = labeled.loc[labeled.month.eq("2014-01") & labeled.gu_code.eq("11110")].iloc[0]
    assert first.target == pytest.approx(24)
    feb2016 = labeled.loc[labeled.month.eq("2016-02") & labeled.gu_code.eq("11110")].iloc[0]
    assert pd.isna(feb2016.past_return)


def test_short_or_immature_evaluation_is_rejected():
    frame = price_labels(historical_panel())
    with pytest.raises(ValueError, match="학습 월"):
        holdout_masks(frame, "2015-01", "2015-06")
    with pytest.raises(ValueError, match="시험 월"):
        holdout_masks(frame, "2023-01", "2023-06")


def test_test_labels_must_be_available_by_snapshot_as_of_month():
    frame = price_labels(historical_panel(), 24, 12)
    _, test = holdout_masks(frame, "2020-01", "2020-06", as_of_month="2023-03")
    assert frame.loc[test].label_available_month.max() == "2023-03"
    assert set(frame.loc[test].month) == {"2020-01", "2020-02", "2020-03"}
