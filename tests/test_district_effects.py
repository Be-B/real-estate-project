import numpy as np
import pandas as pd
import pytest

from housing_workbench import district_effects as de


def _predictions(gain_by_gu):
    rows = []
    months = pd.period_range("2022-01", "2026-04", freq="M").strftime("%Y-%m")
    for code, gain in gain_by_gu.items():
        for k, month in enumerate(months):
            truth = float(k % 7)
            for group, error in (("B0", 1.0), ("B1", 1.0 + gain)):
                rows.append(
                    {
                        "gu_code": code,
                        "gu": f"구{code}",
                        "month": month,
                        "model": "선형회귀",
                        "feature_group": group,
                        "y_true": truth,
                        "y_pred": truth + error,
                    }
                )
    return pd.DataFrame(rows)


def test_monthly_gain_is_b1_minus_b0_absolute_error():
    gains = de.monthly_gain(_predictions({"1": -0.5, "2": 0.25}), "선형회귀")
    by_gu = gains.groupby("gu_code").gain.mean()
    assert by_gu["1"] == pytest.approx(-0.5) and by_gu["2"] == pytest.approx(0.25)


def test_per_district_halves_and_ci():
    frame = de.per_district(de.monthly_gain(_predictions({"1": -0.5, "2": 0.2}), "선형회귀"))
    row = frame.set_index("gu_code").loc["1"]
    assert row.months == 52 and row.diff_first_half == pytest.approx(-0.5)
    assert row.ci_95 == pytest.approx([-0.5, -0.5])


def test_block_ci_withheld_with_fewer_than_five_blocks():
    assert de.block_ci(np.zeros(29)) is None and de.block_ci(np.zeros(30)) is not None


def test_permutation_spearman_detects_perfect_order():
    x = np.arange(25)
    rho, p = de.permutation_spearman(x, x * 2, reps=2000, alternative="greater")
    assert rho == pytest.approx(1.0) and p < 0.01
    rho, p = de.permutation_spearman(x, -x, reps=2000, alternative="greater")
    assert p > 0.9


def test_traits_use_training_period_only():
    months = pd.period_range("2014-01", "2022-06", freq="M").strftime("%Y-%m")
    panel = pd.DataFrame(
        {
            "gu_code": "1",
            "month": months,
            "price_per_m2": [100.0 if m <= "2021-12" else 10_000.0 for m in months],
            "trade_cnt": 1.0,
            "jeonse_ratio": 0.5,
            "news_count": 3.0,
            "used_seoul_fallback": False,
            "bldg_age": 10.0,
        }
    )
    result = de.traits(panel).loc["1"]
    assert result.price_level == pytest.approx(100.0) and result.own_tone_share == 1.0
