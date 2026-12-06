import numpy as np
import pandas as pd
import pytest

from housing_workbench import study_v2_classic as classic


def test_knee_index_finds_the_elbow():
    curve = np.array([0.5, 0.52, 0.55, 0.57, 0.6, 0.62, 0.65, 2.0, 3.0, 3.1])
    assert classic.knee_index(curve) == 6
    assert classic.knee_index(np.ones(5)) == 4


def test_dbscan_types_two_blobs_and_noise():
    rng = np.random.default_rng(0)
    blobs = np.vstack([rng.normal(0, 0.1, (8, 2)), rng.normal(5, 0.1, (8, 2)), [[20.0, 20.0]]])
    result = classic.dbscan_types(blobs)
    assert result["clusters"] == 2
    assert result["noise"] == 1
    assert result["usable"] is True
    assert result["labels"][-1] == -1
    assert result["eps"] == result["k_distance_curve"][result["knee_rank"]]


def test_dbscan_types_single_cluster_is_not_usable():
    rng = np.random.default_rng(1)
    result = classic.dbscan_types(rng.normal(0, 1, (25, 4)))
    assert result["usable"] is (
        result["clusters"] >= 2 and min(result["cluster_sizes"].values()) >= 3
    )


def test_arima_forecast_ar1_path_and_bookkeeping():
    rng = np.random.default_rng(42)
    x = np.zeros(120)
    for i in range(1, 120):
        x[i] = 0.2 + 0.7 * x[i - 1] + rng.normal(0, 0.3)
    out = classic.arima_forecast(x)
    assert out["path"].shape == (3,)
    assert out["order"] in classic.ORDERS
    assert out["fallback_rank"] >= -1
    # the 1-step forecast is close to the AR(1) conditional mean
    assert abs(out["path"][0] - (0.2 + 0.7 * x[-1])) < 0.3


def test_monthly_series_log_changes_and_start():
    months = pd.period_range("2013-11", periods=6, freq="M").astype(str)
    kb = pd.DataFrame(
        {
            "level": ["gu"] * 6 + ["seoul"] * 6,
            "gu_code": ["11110"] * 6 + [None] * 6,
            "month": list(months) * 2,
            "apt_sale_index": [100, 101, 102, 101, 103, 104] * 2,
        }
    )
    out = classic.monthly_series(kb, "2014-01")
    assert list(out.index) == ["2014-01", "2014-02", "2014-03", "2014-04"]
    assert out.loc["2014-01", "11110"] == pytest.approx(100 * np.log(102 / 101))
    assert len(classic.monthly_series(kb, None)) == 5


def _synthetic_frame():
    rng = np.random.default_rng(3)
    months = pd.period_range("2020-01", periods=30, freq="M").astype(str)
    rows = []
    for gu in ("11110", "11140"):
        for month in months:
            truth = rng.normal(0.3, 1.0)
            for name, noise in (("S+", 0.3), ("ARIMA", 1.0), ("Prophet", 1.2), ("G0", 0.6)):
                for horizon in (1, 3):
                    rows.append(
                        {
                            "gu_code": gu,
                            "gu": gu,
                            "month": month,
                            "horizon": horizon,
                            "y_true": truth,
                            "y_pred": truth + rng.normal(0, noise),
                            "model": "cmp",
                            "feature_group": name,
                        }
                    )
    return pd.DataFrame(rows)


def test_analyze_window_holm_and_direction():
    result = classic.analyze_window(_synthetic_frame())
    tests = result["tests"]
    assert set(tests) == {"H4a", "H4b", "H4c_h1", "H4c_h3"}
    for name in ("H4a", "H4b"):
        assert tests[name]["diff_b_minus_a"] < 0
        assert tests[name]["dm_one_sided_p"] < 0.05
        assert tests[name]["holm_p"] >= tests[name]["dm_one_sided_p"]
    assert "holm_p" not in tests["H4c_h1"]
    maes = {(r["model"], r["horizon"]): r["mae_pp"] for r in result["mae"]}
    assert maes[("S+", 3)] < maes[("ARIMA", 3)]


def test_analyze_window_without_prophet_skips_h4b():
    frame = _synthetic_frame()
    result = classic.analyze_window(frame.loc[~frame.feature_group.eq("Prophet")])
    assert "H4b" not in result["tests"]
    assert result["tests"]["H4a"]["holm_p"] == pytest.approx(
        result["tests"]["H4a"]["dm_one_sided_p"]
    )
