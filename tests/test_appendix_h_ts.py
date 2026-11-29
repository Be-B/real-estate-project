import json

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("statsmodels")

from test_clustering import panel_for_clustering

from housing_workbench.event_study import event_study, event_windows, overlap_summary
from housing_workbench.experiments import run_holdout
from housing_workbench.search_trends import (
    add_trend_features,
    fetch_google_trends,
    parse_multiline,
    run_holdout_with_trends,
)
from housing_workbench.seoul_timeseries import (
    local_projection,
    seoul_article_count,
    seoul_price_change,
    var_granger,
)

COLUMNS = ["gt_jipgap", "gt_apt_trade", "gt_realestate"]


def multiline_text(months: pd.PeriodIndex) -> str:
    rows = [
        {"time": str(int(month.to_timestamp().timestamp())), "value": [i % 3, i % 5, 50 + i % 7]}
        for i, month in enumerate(months)
    ]
    return ")]}',\n" + json.dumps({"default": {"timelineData": rows}})


def test_trends_parse_and_one_month_lag():
    months = pd.period_range("2014-01", "2014-04", freq="M")
    trends = parse_multiline(multiline_text(months), COLUMNS)
    assert trends.month.tolist() == ["2014-01", "2014-02", "2014-03", "2014-04"]
    panel = pd.DataFrame({"gu_code": ["1", "2"] * 4, "month": np.repeat(months.astype(str), 2)})
    featured = add_trend_features(panel, trends, lag=1)
    assert featured.loc[featured.month.eq("2014-01"), "gt_realestate"].isna().all()
    # March rows carry February's value for every district.
    assert featured.loc[featured.month.eq("2014-03"), "gt_realestate"].tolist() == [51.0, 51.0]


class FakeResponse:
    def __init__(self, status, text=""):
        self.status_code, self.text = status, text


class FakeSession:
    def __init__(self, responses):
        self.headers, self.responses, self.calls = {}, list(responses), 0

    def get(self, url, params, timeout):
        self.calls += 1
        return self.responses.pop(0)


def test_fetch_reports_blocked_after_retries_and_parses_success():
    blocked = fetch_google_trends(
        ["a", "b"], session=FakeSession([FakeResponse(429)] * 3), retries=3, wait_seconds=0
    )
    assert blocked["status"] == "collection_blocked" and len(blocked["attempts"]) == 3
    explore = ")]}'\n" + json.dumps(
        {"widgets": [{"id": "TIMESERIES", "request": {}, "token": "t"}]}
    )
    text = multiline_text(pd.period_range("2014-01", "2014-02", freq="M"))
    session = FakeSession([FakeResponse(429), FakeResponse(200, explore), FakeResponse(200, text)])
    collected = fetch_google_trends(["a", "b", "c"], session=session, retries=2, wait_seconds=0)
    assert collected["status"] == "collected" and collected["multiline"] == text
    assert [a["status"] for a in collected["attempts"]] == [429, 200, 200]


def test_b0t_adds_a_group_and_leaves_run_holdout_outputs_unchanged():
    panel = panel_for_clustering(months=120, districts=6)
    months = pd.period_range(panel.month.min(), panel.month.max(), freq="M")
    panel = add_trend_features(panel, parse_multiline(multiline_text(months), COLUMNS))
    options = {"test_start": "2020-01", "test_end": "2020-06", "include_xgboost": False}
    as_of = str(pd.Period(panel.month.max(), freq="M"))
    metrics, predictions, context = run_holdout_with_trends(
        panel, horizon=24, as_of_month=as_of, **options
    )
    official = run_holdout(panel, horizon=24, as_of_month=as_of, feature_ablation=True, **options)
    old = predictions.feature_group.ne("B0t")
    pd.testing.assert_frame_equal(predictions.loc[old].reset_index(drop=True), official[1])
    assert context["b0_replication_check"] == "passed"
    assert context["features"]["B0t"] == [*official[2]["features"]["B0"], *COLUMNS]
    assert set(metrics.loc[metrics.feature_group.eq("B0t"), "model"]) == {
        "선형회귀",
        "랜덤포레스트",
    }
    assert predictions.loc[~old].groupby("model").size().eq(len(official[1]) // 6).all()


def test_seoul_price_change_is_district_median_and_count_is_monthly_total():
    panel = pd.DataFrame(
        {
            "gu_code": ["1", "2", "3"] * 2,
            "month": ["2020-01"] * 3 + ["2020-02"] * 3,
            "price_per_m2": [100, 100, 100, 101, 110, 90],
            "seoul_count": [5, 5, 5, 7, 7, 7],
        }
    )
    change = seoul_price_change(panel)
    assert np.isnan(change.iloc[0]) and change.iloc[1] == pytest.approx(1.0)
    assert seoul_article_count(panel).tolist() == [5.0, 7.0]


def synthetic_var(n=240, seed=0):
    rng = np.random.default_rng(seed)
    x, y = np.zeros(n), np.zeros(n)
    for t in range(1, n):
        x[t] = 0.5 * x[t - 1] + rng.normal()
        y[t] = 0.3 * y[t - 1] + 0.8 * x[t - 1] + rng.normal()
    index = pd.period_range("2000-01", periods=n, freq="M")
    return pd.DataFrame({"y": y, "x": x, "z": rng.normal(size=n)}, index=index)


def test_granger_detects_the_true_direction_only():
    result = var_granger(synthetic_var(), maxlags=6)
    p = {(row["causing"], row["caused"]): row["p_value"] for row in result["granger"]}
    assert p[("x", "y")] < 0.001
    assert p[("y", "x")] > 0.01
    assert 1 <= result["lag_order_aic"] <= 6


def test_local_projection_recovers_one_step_response():
    data = synthetic_var(n=600, seed=1)
    result = local_projection(data, shock="x", response="y", lags=2, horizons=3)
    first = result["path"][0]
    # y_{t+1} responds 0.8 per unit of x_t, so 0.8 × SD(x) per 1-SD shock.
    assert first["coef_pp"] == pytest.approx(0.8 * result["shock_scale_sd"], rel=0.15)
    assert first["ci_95"][0] < first["coef_pp"] < first["ci_95"][1]
    assert result["peak_abs"]["h"] in (1, 2, 3)


def policy_events(dates_directions):
    return pd.DataFrame(
        [
            {
                "announced_date": date,
                "name_ko": f"가상 {i}",
                "direction": direction,
                "issuer": "국토교통부",
                "source_url": "https://example.test",
                "note": "",
            }
            for i, (date, direction) in enumerate(dates_directions)
        ]
    )


def test_event_study_post_minus_pre_drops_incomplete_windows_and_counts_overlap():
    index = pd.period_range("2010-01", "2019-12", freq="M")
    change = pd.Series(0.0, index=index)
    dates = [(f"{year}-06-15", "tighten") for year in range(2010, 2019)]
    for year in range(2010, 2019):
        change.loc[pd.period_range(f"{year}-07", f"{year}-12", freq="M")] = 1.0
    events = policy_events([*dates, ("2019-11-01", "ease"), ("2010-08-01", "supply")])
    table = event_windows(change, events)
    assert table.attrs["dropped_incomplete"] == ["2019-11-01"]
    result = event_study(change, events, seed=42, repetitions=200)
    tighten = next(row for row in result["by_direction"] if row["direction"] == "tighten")
    assert tighten["post_minus_pre_pp"] == pytest.approx(1.0)
    assert tighten["ci_95"] == pytest.approx([1.0, 1.0])
    assert tighten["mean_path_pp"]["-1"] == 0.0 and tighten["mean_path_pp"]["1"] == 1.0
    supply = next(row for row in result["by_direction"] if row["direction"] == "supply")
    assert supply["status"] == "insufficient_blocks" and supply["ci_95"] is None
    overlap = overlap_summary(events)
    assert overlap["events_with_other_event_in_window"] == 2
    assert overlap["events_with_same_direction_event_in_window"] == 0
