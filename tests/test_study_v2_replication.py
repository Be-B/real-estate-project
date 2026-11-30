import numpy as np
import pandas as pd
import pytest
from scipy import stats

from housing_workbench import study_v2
from housing_workbench import study_v2_replication as rep
from housing_workbench import study_v2_robustness as rb


@pytest.fixture(scope="module")
def tables():
    from test_study_v2 import synthetic_inputs

    kb, panel, news = synthetic_inputs()
    base = study_v2.build_table(
        kb, panel.loc[panel.month >= "2014-01"], news, panel.loc[panel.month < "2014-01"]
    )
    rng = np.random.default_rng(0)
    post = base[["gu_code", "month"]].assign(post_survey_ret=rng.normal(size=len(base)))
    return {
        "q": study_v2.prepare(base),
        "c2": study_v2.prepare(rep.build_c2_table(base, post)),
    }


def test_widened_grid_and_seeds_follow_section_9():
    assert len(rep.ALPHAS_WIDE) == 19
    assert rep.ALPHAS_WIDE[0] == pytest.approx(1e-3) and rep.ALPHAS_WIDE[-1] == pytest.approx(1e6)
    assert rep.PLACEBO_SEEDS == tuple(range(1, 201))
    assert rep.COMPARISONS["C2"]["grids"] == ("wide",)
    assert [n for n, s in rep.COMPARISONS.items() if s["role"] == "confirmatory"] == ["C2"]


def test_comparisons_are_nested_and_added_blocks_are_the_sentiment_variables():
    for spec in rep.COMPARISONS.values():
        big, small = rep.FEATURES[spec["table"]][spec["b"]], rep.FEATURES[spec["table"]][spec["a"]]
        assert set(small) < set(big)
        assert all(column in rep.SERIES_KEY for column in rep.added(spec))
    assert rep.added(rep.COMPARISONS["C2"]) == study_v2.SURVEY
    assert rep.added(rep.COMPARISONS["R8_N+"]) == study_v2.NEWS
    assert "post_survey_ret" in rep.FEATURES["c2"]["F+"]


def test_c2_table_needs_no_news_and_stops_at_2019(tables):
    c2 = tables["c2"]
    used = c2.loc[c2.complete]
    assert used.month.min() == "2014-01" and used.month.max() == "2019-12"
    origins = rep.origins(c2, 3, rep.C2_START, rep.C2_END)
    assert study_v2.month_index(["2016-01"])[0] == origins.min()
    assert study_v2.month_index(["2019-12"])[0] == origins.max()
    blank = c2.copy()
    blank["news_tone"] = np.nan  # news is not a C2 feature
    assert blank.complete.equals(c2.complete)


def test_numpy_expanding_ridge_matches_study_v2(tables):
    q = tables["q"]
    spec = {**rep.COMPARISONS["Q1"]}
    ours = rep.real_predictions(q, spec, "S", "original")
    theirs = study_v2.expanding_predictions(q, "S", 1, "ridge")
    merged = ours.merge(theirs, on=["gu_code", "month"], validate="one_to_one")
    assert len(merged) == len(theirs)
    assert np.allclose(merged.y_pred_x, merged.y_pred_y)
    assert np.allclose(merged.alpha_x, merged.alpha_y)


def test_c2_training_uses_only_realized_targets(tables):
    c2 = tables["c2"]
    spec = rep.COMPARISONS["C2"]
    out = rep.real_predictions(c2, spec, "S+", "wide")
    altered = c2.copy()
    late = altered.t > study_v2.month_index(["2016-01"])[0] - 3
    altered.loc[late, "target_3"] += 50
    again = rep.real_predictions(altered, spec, "S+", "wide")
    first = out.month.eq("2016-01")
    assert np.allclose(out.loc[first].y_pred, again.loc[again.month.eq("2016-01")].y_pred)
    assert set(out.alpha) <= set(rep.ALPHAS_WIDE)


def test_fit_ar1_recovers_parameters_and_simulation_matches_variance():
    rng = np.random.default_rng(5)
    n, phi, c, sd = 4000, 0.8, 2.0, 0.5
    x = np.empty(n)
    x[0] = c / (1 - phi)
    for i in range(1, n):
        x[i] = c + phi * x[i - 1] + rng.normal() * sd
    params = rep.fit_ar1(x, np.arange(n) + 100)
    assert params["phi"] == pytest.approx(phi, abs=0.03)
    assert params["sigma2"] == pytest.approx(sd**2, rel=0.05)
    draw = rep.simulate_ar1(params, np.random.default_rng(1))
    assert len(draw) == n
    assert draw.var() == pytest.approx(x.var(), rel=0.15)
    again = rep.simulate_ar1(params, np.random.default_rng(1))
    assert np.array_equal(draw, again)


def test_fit_ar1_uses_consecutive_months_only():
    values = np.array([1.0, 2.0, 3.0, 50.0, 51.0, 52.0])
    months = np.array([0, 1, 2, 10, 11, 12])  # gap between 2 and 10
    params = rep.fit_ar1(values, months)
    assert params["n_pairs"] == 4
    assert params["phi"] == pytest.approx(1.0)
    assert params["last_month"] - params["first_month"] + 1 == 13


def test_series_layout_keeps_aggregation_level(tables):
    q = tables["q"]
    spec = rep.COMPARISONS["Q2"]
    big = rep.FEATURES["q"]["N"]
    X, y, g, t, usable = rep._arrays(q, big, 1)
    layout = rep.series_layout(q, rep.added(spec), usable)
    by_column = pd.Series([item["column"] for item in layout]).value_counts()
    assert by_column["news_tone"] == 25 and by_column["seoul_tone"] == 1
    survey = rep.series_layout(q, study_v2.SURVEY, usable)
    assert {item["series"] for item in survey} == {"강북14개구", "강남11개구"}
    # filling one draw: each survey value is shared by all gu of a zone in a month
    slots = {c: rep.FEATURES["q"]["S"].index(c) for c in study_v2.SURVEY}
    Xs, *_ = rep._arrays(q, rep.FEATURES["q"]["S"], 1)
    rng = np.random.default_rng(3)
    for item in survey:
        Xs[item["rows"], slots[item["column"]]] = rep.simulate_ar1(item["params"], rng)[
            item["offset"]
        ]
    frame = q.loc[usable, ["kb_zone", "t"]].assign(v=Xs[usable, slots["buyer_superiority"]])
    assert (frame.groupby(["kb_zone", "t"]).v.nunique() == 1).all()


def test_placebo_draws_are_seeded_and_compare_to_the_real_smaller_model(tables):
    q = tables["q"]
    spec = rep.COMPARISONS["Q1"]
    diffs, ar = rep.run_placebo(q, spec, "original", (1, 2), jobs=1)
    again, _ = rep.run_placebo(q, spec, "original", (1, 2), jobs=1)
    assert diffs == again and diffs[0] != diffs[1]
    assert {p["column"] for p in ar} == set(study_v2.SURVEY)


def test_one_sided_dm_p_points_to_improvement():
    dm = {"statistic": -2.0, "months": 48}
    p = rep.one_sided_dm_p(dm)
    assert p == pytest.approx(stats.t.cdf(-2.0, 47))
    assert p < 0.05 and rep.one_sided_dm_p({"statistic": 2.0, "months": 48}) > 0.95
    assert rep.one_sided_dm_p({"statistic": None, "months": 3}) is None


def test_analyze_families(tables):
    q = tables["q"]
    parts = []
    for name in ("Q1", "Q2"):
        spec = rep.COMPARISONS[name]
        for grid in spec["grids"]:
            for group in (spec["a"], spec["b"]):
                part = rep.real_predictions(q, spec, group, grid)
                part["comparison"], part["grid"] = name, grid
                parts.append(part)
    predictions = pd.concat(parts, ignore_index=True)
    placebo = pd.DataFrame(
        {"comparison": "Q1", "grid": "wide", "seed": [1, 2], "diff": [0.5, -9.0]}
    )
    comparisons = {
        "Q1": rep.COMPARISONS["Q1"],
        "Q2": {**rep.COMPARISONS["Q2"], "role": "confirmatory"},
    }
    result = rep.analyze(predictions, placebo, {}, comparisons, stored=lambda name, spec: None)
    q2 = result["comparisons"]["Q2"]["grids"]["wide"]
    assert q2["holm_p"] == pytest.approx(q2["dm_one_sided_p"])  # family of one
    q1 = result["comparisons"]["Q1"]["grids"]["wide"]
    assert 0 <= q1["bh_q"] <= 1
    assert q1["strong_placebo"]["draws"] == 2
    assert q1["strong_placebo"]["empirical_p"] in (1 / 3, 2 / 3)
    assert rb.GROUPS["S+"] == rep.FEATURES["c2"]["S+"]


def test_public_package_has_derived_statistics_only(tables, tmp_path, monkeypatch):
    import json
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import package_study_v2_replication as package

    q = tables["q"]
    comparisons = {
        "C2": {**rep.COMPARISONS["Q2"], "role": "confirmatory", "grids": ("wide",)},
        "Q1": rep.COMPARISONS["Q1"],
    }
    parts = []
    for name, spec in comparisons.items():
        for grid in spec["grids"]:
            for group in (spec["a"], spec["b"]):
                part = rep.real_predictions(q, spec, group, grid)
                part["comparison"], part["grid"] = name, grid
                parts.append(part)
    predictions = pd.concat(parts, ignore_index=True)
    placebo = pd.DataFrame(
        {"comparison": ["C2", "C2"], "grid": "wide", "seed": [1, 2], "diff": [0.1, 0.2]}
    )
    ar = {"C2/wide": [{"column": "news_tone", "series": "11110", "c": 9.9, "phi": 0.5}]}
    stored = {
        "diff_b_minus_a": -0.1, "ci_95": [-0.2, 0.0], "p_value": 0.03,
        "placebo": {"empirical_p": 0.05},
    }  # fmt: skip
    results = rep.analyze(
        predictions, placebo, ar, comparisons,
        stored=lambda name, spec: stored if name == "Q1" else None,
    )  # fmt: skip
    payload = {"c2_sample": {"rows": 1}, "deviations": ["d"], **results}
    source = tmp_path / "replication_results.json"
    source.write_text(json.dumps(study_v2._json_safe(payload)))
    monkeypatch.setattr(package, "SOURCE", source)
    block = package.replication()
    c2 = block["confirmatory"]["C2"]
    assert c2["holm_p"] == pytest.approx(c2["dm_one_sided_p"])
    assert c2["strong_placebo"]["draws"] == 2
    assert [r["name"] for r in block["recomputes"]] == ["Q1"]
    assert "서울" in block["scope_note"]
    text = json.dumps(block, ensure_ascii=False)
    for forbidden in ('"c":', "sigma2", "placebo_diffs", "apt_sale_index", "y_true", "title"):
        assert forbidden not in text
