import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from housing_workbench.forecast_tests import (
    clark_west,
    compare_forecasts,
    diebold_mariano,
    newey_west_variance,
    pesaran_timmermann,
)


def test_newey_west_variance_matches_hand_computed_bartlett_sum():
    # Demeaned [-1.5, -0.5, 0.5, 1.5]: gamma0 = 1.25, gamma1 = 0.3125, weight 1/2.
    assert newey_west_variance([1, 2, 3, 4], 0) == pytest.approx(1.25)
    assert newey_west_variance([1, 2, 3, 4], 1) == pytest.approx(1.25 + 0.3125)


def test_dm_with_one_step_horizon_equals_the_one_sample_t_test():
    rng = np.random.default_rng(0)
    d = rng.normal(0.3, 1.0, 40)
    result = diebold_mariano(d, 1)
    expected = stats.ttest_1samp(d, 0.0)
    assert result["statistic"] == pytest.approx(expected.statistic)
    assert result["p_value"] == pytest.approx(expected.pvalue)
    assert result["hac_lags"] == 0


def test_dm_hln_with_three_step_horizon_matches_hand_computation():
    # mean 1; gamma0 = 3.5, gamma1 = -2.125, gamma2 = 1.25; Bartlett LRV = 1.5.
    # HLN factor sqrt((8 + 1 - 6 + 6/8) / 8) so DM = sqrt(3.75/8) / sqrt(1.5/8) = sqrt(2.5).
    d = [1, -2, 3, 0, 2, -1, 4, 1]
    assert newey_west_variance(d, 2) == pytest.approx(1.5)
    result = diebold_mariano(d, 3)
    assert result["statistic"] == pytest.approx(math.sqrt(2.5))
    assert result["p_value"] == pytest.approx(2 * stats.t.sf(math.sqrt(2.5), 7))
    assert result["reject_5pct"] is False


def test_dm_reports_degenerate_and_short_series_without_a_statistic():
    assert diebold_mariano([0.0] * 10, 6)["status"] == "degenerate_variance"
    # T + 1 - 2h + h(h-1)/T <= 0 makes the HLN factor undefined.
    assert diebold_mariano([1.0, -1.0, 2.0, 0.5], 4)["status"] == "insufficient_months"


def test_clark_west_is_one_sided_normal():
    f = [0.5, 1.0, -0.2, 0.8, 0.3, 0.1]
    result = clark_west(f, 1)
    statistic = np.mean(f) / math.sqrt(np.var(f) / len(f))
    assert result["statistic"] == pytest.approx(statistic)
    assert result["p_value"] == pytest.approx(stats.norm.sf(statistic))
    flipped = clark_west([-value for value in f], 1)
    assert flipped["p_value"] == pytest.approx(1 - result["p_value"])


def _predictions(predicted, actual, months, districts=("11110", "11140")):
    rows = []
    for t, month in enumerate(months):
        for j, code in enumerate(districts):
            rows.append(
                {"gu_code": code, "month": month, "y_true": actual[t][j], "y_pred": predicted[t][j]}
            )
    return pd.DataFrame(rows)


def test_compare_forecasts_averages_districts_within_month_before_testing():
    months = ["2022-01", "2022-02", "2022-03", "2022-04"]
    actual = [[1.0, 3.0], [2.0, 2.0], [0.0, 4.0], [5.0, 1.0]]
    small = [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]
    large = [[1.0, 2.0], [2.0, 1.0], [1.0, 3.0], [4.0, 1.0]]
    result = compare_forecasts(
        _predictions(large, actual, months),
        _predictions(small, actual, months)[["gu_code", "month", "y_true", "y_pred"]],
        horizon=1,
        nested=True,
    )
    error_l = np.array(large) - np.array(actual)
    error_s = np.array(small) - np.array(actual)
    squared = (error_l**2 - error_s**2).mean(axis=1)
    absolute = (np.abs(error_l) - np.abs(error_s)).mean(axis=1)
    adjusted = (error_s**2 - (error_l**2 - (np.array(small) - np.array(large)) ** 2)).mean(axis=1)
    assert result["dm_squared"]["mean_loss_differential"] == pytest.approx(squared.mean())
    assert result["dm_squared"]["statistic"] == pytest.approx(
        stats.ttest_1samp(squared, 0).statistic
    )
    assert result["dm_absolute"]["mean_loss_differential"] == pytest.approx(absolute.mean())
    assert result["cw_squared"]["mean_adjusted_differential"] == pytest.approx(adjusted.mean())
    assert result["paired_rows"] == 8 and result["months"] == 4
    assert "cw_squared" not in compare_forecasts(
        _predictions(large, actual, months),
        _predictions(small, actual, months),
        horizon=1,
        nested=False,
    )


def test_compare_forecasts_requires_identical_keys_and_truth():
    months = ["2022-01", "2022-02", "2022-03"]
    actual = [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]]
    a = _predictions(actual, actual, months)
    b = a.copy()
    b.loc[0, "y_true"] = 99.0
    with pytest.raises(ValueError, match="같은 구·월·정답"):
        compare_forecasts(a, b, horizon=1, nested=False)
    with pytest.raises(ValueError, match="같은 구·월·정답"):
        compare_forecasts(a, a.iloc[1:], horizon=1, nested=False)


def test_pesaran_timmermann_matches_hand_computed_example():
    # Hits 6/8, P(actual up) = P(predicted up) = 5/8, P* = 0.53125.
    result = pesaran_timmermann([1, 1, 1, -1, -1, 1, -1, 1], [1, 1, -1, -1, -1, 1, 1, 1])
    assert result["hit_rate"] == 0.75
    assert result["always_up_hit_rate"] == 0.625
    assert result["expected_hit_rate_independent"] == pytest.approx(0.53125)
    var_hit = 0.53125 * 0.46875 / 8
    var_expected = 2 * (0.25**2 * 0.625 * 0.375 / 8) + 4 * (0.625 * 0.375) ** 2 / 64
    statistic = (0.75 - 0.53125) / math.sqrt(var_hit - var_expected)
    assert result["pt_statistic"] == pytest.approx(statistic)
    assert result["pt_p_value"] == pytest.approx(stats.norm.sf(statistic))


def test_constant_direction_forecast_has_no_pt_statistic():
    result = pesaran_timmermann([2.0, 1.0, 3.0, 0.5], [1.0, -1.0, 2.0, 3.0])
    assert result["status"] == "undefined_constant_direction"
    assert result["hit_rate"] == result["always_up_hit_rate"] == 0.75
