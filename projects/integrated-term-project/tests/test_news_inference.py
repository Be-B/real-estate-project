import json

import pandas as pd
import pytest
from test_validation import historical_panel

pytest.importorskip("scipy")

from housing_workbench.news_inference import news_direction_test, paired_news_gain


def test_partial_news_is_not_presented_as_completed_rq1():
    panel = historical_panel()
    panel.loc[panel.month.le("2014-06"), "news_tone"] = 0.5
    result = news_direction_test(panel, as_of_month="2023-12")
    assert result["status"] == "insufficient_news_coverage"
    assert result["available_months"] == 6
    assert "difference_pp" not in result


def test_direction_test_uses_months_instead_of_duplicated_district_rows():
    panel = historical_panel(end="2026-10")
    panel["news_tone"] = panel.month.str[5:].astype(int).map(lambda m: 0.5 if m <= 6 else -0.5)
    a = news_direction_test(panel, as_of_month="2026-11")
    b = news_direction_test(panel.loc[panel.gu_code.eq("11110")], as_of_month="2026-11")
    assert a["status"] == "computed_exploratory_proxy"
    assert a["positive_months"] == b["positive_months"]
    assert a["difference_pp"] == pytest.approx(b["difference_pp"])
    assert a["effective_nonoverlap_blocks"] == 5
    json.dumps(a, allow_nan=False)


def test_paired_news_gain_is_relative_to_same_model_structural_features():
    rows = []
    for month in pd.period_range("2020-01", periods=6, freq="M").astype(str):
        for group, predicted in (("B0", 14.0), ("B1", 11.0)):
            rows.append(
                {
                    "model": "선형회귀",
                    "feature_group": group,
                    "gu_code": "11110",
                    "month": month,
                    "y_true": 10.0,
                    "y_pred": predicted,
                }
            )
    result = paired_news_gain(pd.DataFrame(rows))
    comparison = result["comparisons"][0]
    assert comparison["mean_error_difference_pp"] == -3
    assert comparison["ci_95"] is None
    assert comparison["interpretation"] == "negative_favors_added_news"
