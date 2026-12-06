"""Study v2 §16 (proposal §5 leftovers): synthetic checks only."""

import pandas as pd
import pytest

from housing_workbench.experiments import RATE_REGIME_COLUMNS, rate_regime_features
from housing_workbench.proposal_s5 import (
    _kpi_scope,
    existing_check,
    knee,
    rate_regimes,
    ratio_table,
)


def _rates():
    months = pd.period_range("2021-01", "2022-12", freq="M").astype(str)
    values = [1.0] * 6 + [1.5] * 6 + [1.5] * 6 + [1.25] * 6
    return pd.Series(values, index=months)


def test_rate_regimes_sign_of_six_month_change():
    r = rate_regimes(_rates(), ["2021-07", "2021-12", "2022-06", "2022-07", "2022-12"])
    assert r == {"2021-07": "인상기", "2021-12": "인상기", "2022-06": "동결기",
                 "2022-07": "인하기", "2022-12": "인하기"}  # fmt: skip


def test_rate_regimes_requires_lookback():
    with pytest.raises(ValueError):
        rate_regimes(_rates(), ["2021-03"])


def _samples():
    rows = []
    for model, group in [("A", "g"), ("B", "g")]:
        for i, month in enumerate(["2022-01", "2022-02", "2022-03", "2022-04"]):
            for gu in ("1", "2"):
                err = 10.0 if (model == "A" and month == "2022-04") else 1.0
                rows.append({"gu_code": gu, "month": month, "model": model, "feature_group": group,
                             "y_true": 0.0, "y_pred": err, "seg": "late" if i == 3 else "early",
                             "big": "x"})  # fmt: skip
    return pd.DataFrame(rows)


def test_ratio_table_flags_and_holds_short_segments():
    rows = pd.DataFrame(ratio_table(_samples(), dimensions=("seg", "big")))
    late_a = rows[(rows.segment == "late") & (rows.model == "A")].iloc[0]
    assert late_a.ratio == pytest.approx(10.0 / 3.25)
    assert late_a.verdict.startswith("판정 보류")  # one origin month < 3
    big_a = rows[(rows.segment == "x") & (rows.model == "A")].iloc[0]
    assert big_a.ratio == pytest.approx(1.0) and big_a.verdict == "기준 이내"


def test_existing_check_detects_mismatch():
    s = _samples().assign(cluster_name="유형1", origin_year="2022", realized_regime="실현 비하락")
    published = [{"dimension": "origin_year", "segment": "2022", "model": "A", "feature_group": "g",
                  "rows": 8, "mae_pp": 3.25}]  # fmt: skip
    assert existing_check(s, published)["reproduced"]
    published[0]["mae_pp"] = 3.3
    assert not existing_check(s, published)["reproduced"]


def test_knee_picks_largest_second_difference_ties_small_k():
    sse = {2: 100.0, 3: 50.0, 4: 40.0, 5: 35.0, 6: 31.0, 7: 28.0}
    k, second = knee(sse)
    assert k == 3 and second[3] == pytest.approx(40.0)
    flat = {k: 100.0 - 10 * k for k in range(2, 8)}
    assert knee(flat)[0] == 3


def test_rate_regime_features_use_only_past_rates():
    months = pd.period_range("2021-01", "2022-12", freq="M").astype(str)
    frame = pd.DataFrame({"month": list(months) * 2, "gu_code": ["1"] * 24 + ["2"] * 24,
                          "base_rate": list(_rates()) * 2, "jeonse_ratio": [0.6] * 48})  # fmt: skip
    full = rate_regime_features(frame)
    assert list(full.columns) == RATE_REGIME_COLUMNS
    assert full.loc[frame.month.lt("2021-07")].isna().all().all()
    row = frame.index[(frame.month == "2021-08") & (frame.gu_code == "1")][0]
    assert full.loc[row, "rr_hike"] == 1.0 and full.loc[row, "rr_hike_x_jeonse"] == pytest.approx(
        0.6
    )
    cut = frame.loc[frame.month.le("2021-08")]
    assert rate_regime_features(cut).loc[row].equals(full.loc[row])


def test_kpi_margin_only_reduces_model_buys():
    preds = pd.DataFrame({"gu_code": ["1", "2"], "month": ["2022-01"] * 2, "model": ["M"] * 2,
                          "feature_group": ["g"] * 2, "y_true": [30.0, -5.0], "y_pred": [10.0, 30.0]})  # fmt: skip
    panel = pd.DataFrame({"gu_code": ["1", "2"], "month": ["2022-01"] * 2, "price_per_m2": [1000.0] * 2,
                          "jeonse_per_m2": [600.0] * 2, "jeonse_ratio": [0.6, 0.8], "base_rate": [1.0] * 2})  # fmt: skip
    base = _kpi_scope(preds, panel, {None: 0.7}, 0.3, 1.5, 0.0)
    strict = _kpi_scope(preds, panel, {None: 0.7}, 0.3, 1.5, 100.0)
    assert base["models"][0]["buy_signals"] >= strict["models"][0]["buy_signals"] == 0
    assert base["conventional"] == strict["conventional"]
