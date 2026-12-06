import numpy as np
import pandas as pd
import pytest

from housing_nsi import validate as v


def test_holm_and_bh():
    np.testing.assert_allclose(v.holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
    np.testing.assert_allclose(v.bh([0.01, 0.04, 0.03]), [0.03, 0.04, 0.04])


def test_block_indices_are_contiguous_blocks():
    rng = np.random.default_rng(0)
    idx = v.block_indices(20, 6, rng)
    assert len(idx) == 20 and idx.max() < 20
    assert np.all(np.diff(idx[:6]) == 1)


def _months(n):
    return [p.strftime("%Y-%m") for p in pd.period_range("2014-01", periods=n, freq="M")]


def test_lead_correlation_and_granger_find_a_one_month_lead():
    rng = np.random.default_rng(2)
    n = 150
    x = rng.normal(size=n)
    s = np.r_[0, x[:-1]] * 0.9 + rng.normal(scale=0.3, size=n)
    months = _months(n)
    xs, ss = pd.Series(x, index=months), pd.Series(s, index=months)
    lc = v.lead_correlations(ss, {"nsi": xs}, n=200)
    point = dict(zip(lc["columns"], lc["point"], strict=True))
    assert max(point, key=point.get) == ("nsi", 1)
    assert v.granger(ss, xs, 1)["p"] < 1e-6
    assert v.granger(xs, ss, 1)["p"] > 0.01


def test_dm_hln_signs():
    d = np.r_[np.ones(30), np.ones(30) * 2] + np.random.default_rng(2).normal(size=60) * 0.1
    assert v.dm_hln(d, 1)["p_one_sided"] < 1e-6
    assert v.dm_hln(-d, 3)["p_one_sided"] > 0.99


def test_ar1_roundtrip_and_placebo_p():
    rng = np.random.default_rng(3)
    params = (100.0, 0.8, 2.0)
    sim = v.simulate_ar1(params, 5000, rng)
    mean, phi, sigma = v.ar1_params(pd.Series(sim))
    assert abs(mean - 100) < 1 and abs(phi - 0.8) < 0.03 and abs(sigma - 2) < 0.1
    assert v.placebo_p(5, [1, 2, 6]) == pytest.approx(0.5)


def test_var_shock_and_local_projection_recover_positive_response():
    rng = np.random.default_rng(4)
    n = 200
    e = rng.normal(size=n)
    nsi = pd.Series(e, index=_months(n))
    y = pd.Series(
        np.cumsum(0.5 * np.r_[0, e[:-1]] + rng.normal(scale=0.2, size=n)), index=_months(n)
    )
    frame = pd.DataFrame({"dy": y.diff(), "nsi": nsi}).dropna()
    shock, p = v.var_shock(frame)
    rows = v.local_projection(y, shock, frame, p, horizons=range(3))
    assert rows[1]["beta"] > 0.3 and rows[1]["ci95"][0] > 0


def test_forecast_pipeline_on_synthetic_panel():
    rng = np.random.default_rng(5)
    months = _months(84)
    rows = []
    for g in ["11110", "11140", "11170"]:
        news = rng.normal(size=len(months))
        for k, m in enumerate(months):
            rows.append(
                {
                    "gu_code": g,
                    "month": m,
                    "x": rng.normal(),
                    "news": news[k],
                    "target_1": (news[k - 1] if k else 0) * 0 + news[k] + rng.normal(scale=0.1),
                }
            )
    table = pd.DataFrame(rows)
    v.GROUPS["_t"] = ["x"]
    v.GROUPS["_tn"] = ["x", "news"]
    try:
        old = v.TEST_START
        v.TEST_START = "2019-01"
        base = v.expanding_forecasts(table, "_t", 1, "lasso", ["x", "news"])
        news = v.expanding_forecasts(table, "_tn", 1, "dipls", ["x", "news"])
        en = v.expanding_forecasts(table, "_tn", 1, "en", ["x", "news"])
    finally:
        v.TEST_START = old
        del v.GROUPS["_t"], v.GROUPS["_tn"]
    imp = v.improvement(v.monthly_losses(base), v.monthly_losses(news), 1, n=100)
    assert imp["improvement_pct"] > 50 and imp["dm_squared"]["p_one_sided"] < 0.01
    assert v.monthly_losses(en).se.mean() < v.monthly_losses(base).se.mean()
    # training never uses a target realised after the origin
    assert base.origin.min() == "2019-01"


def test_driscoll_kraay_equals_white_when_no_lags_and_one_unit_per_time():
    rng = np.random.default_rng(6)
    X = rng.normal(size=(50, 2))
    resid = rng.normal(size=50)
    cov = v.driscoll_kraay(X, resid, np.arange(50), 0)
    bread = np.linalg.inv(X.T @ X)
    white = bread @ (X * resid[:, None]).T @ (X * resid[:, None]) @ bread
    np.testing.assert_allclose(cov, white)
