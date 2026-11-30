import math

import numpy as np
import pandas as pd
import pytest

from housing_workbench import kb_data, study_v2
from housing_workbench.districts import DISTRICTS

CODES = sorted(DISTRICTS)


def synthetic_inputs(start="2012-01", end="2020-06", seed=0):
    rng = np.random.default_rng(seed)
    months = pd.period_range(start, end, freq="M").astype(str).tolist()
    rows = []
    level = {code: 100.0 for code in CODES}
    for i, month in enumerate(months):
        for code in CODES:
            level[code] *= math.exp(rng.normal(0.003, 0.01))
            rows.append(
                {
                    "month": month,
                    "region": DISTRICTS[code],
                    "level": "gu",
                    "gu_code": code,
                    "apt_sale_index": level[code],
                    "buyer_superiority": np.nan,
                    "trade_activity": np.nan,
                    "price_outlook": np.nan,
                    "apt_sale_jeonse_ratio": 60 + i * 0.01,
                }
            )
        seoul = float(np.mean(list(level.values())))
        rows.append(
            {"month": month, "region": "서울", "level": "seoul", "gu_code": None,
             "apt_sale_index": seoul, "buyer_superiority": 50 + i + i % 3, "trade_activity": 20 + i % 5,
             "price_outlook": 100 + i % 7, "apt_sale_jeonse_ratio": 60}
        )  # fmt: skip
        for zone, value in (("강북14개구", 10.0), ("강남11개구", 20.0)):
            rows.append(
                {"month": month, "region": zone, "level": "권역", "gu_code": None,
                 "apt_sale_index": seoul, "buyer_superiority": value + i,
                 "trade_activity": value, "price_outlook": 100 + value,
                 "apt_sale_jeonse_ratio": 60}
            )  # fmt: skip
    kb = pd.DataFrame(rows)
    panel = pd.DataFrame(
        [
            {
                "gu_code": c,
                "month": m,
                "trade_cnt": 100 + 10 * j,
                "base_rate": 1.0 + 0.25 * (j // 12),
            }
            for j, m in enumerate(months)
            for c in CODES
        ]
    )
    news = pd.DataFrame(
        [
            {"gu_code": c, "month": m, "news_tone": rng.normal(), "news_count": 20,
             "seoul_tone": 0.1 + 0.01 * (months.index(m) % 7), "used_seoul_fallback": False}
            for m in months
            for c in CODES
        ]
    )  # fmt: skip
    return kb, panel, news


@pytest.fixture(scope="module")
def table():
    kb, panel, news = synthetic_inputs()
    history = panel.loc[panel.month < "2014-01"]
    return study_v2.build_table(kb, panel.loc[panel.month >= "2014-01"], news, history)


def test_build_table_timing_and_attachment(table):
    assert table.month.min() == "2014-01"
    row = table.loc[table.gu_code.eq("11680") & table.month.eq("2015-03")].iloc[0]
    # trade change uses t-1 vs t-13 counts: j(2015-02)=37, j(2014-02)=25
    assert row.trade_chg == pytest.approx(np.log1p(100 + 370) - np.log1p(100 + 250))
    # base rate of month t vs t-12 (j=38 -> 1.0+0.75, j=26 -> 1.0+0.5)
    assert row.rate_chg == pytest.approx(0.25)
    assert row.buyer_superiority == 20 + 38  # 강남11개구 value for 강남구
    north = table.loc[table.gu_code.eq("11110") & table.month.eq("2015-03")].iloc[0]
    assert north.buyer_superiority == 10 + 38
    gu = table.loc[table.gu_code.eq("11680")].set_index("month").apt_sale_index
    assert row.target_1 == pytest.approx(100 * math.log(gu["2015-04"] / gu["2015-03"]))
    assert row.ret_3m == pytest.approx(100 * math.log(gu["2015-03"] / gu["2014-12"]))
    assert table.loc[table.month.eq("2020-06"), "target_1"].isna().all()


def test_fixed_effect_ridge_matches_unpenalized_dummies():
    rng = np.random.default_rng(1)
    n, p, k = 300, 4, 5
    groups = rng.integers(0, k, n)
    X = rng.normal(size=(n, p)) + groups[:, None]
    y = X @ np.array([1.0, -0.5, 0.0, 0.3]) + groups * 2.0 + rng.normal(size=n)
    alpha = 3.0
    model = study_v2.FixedEffectRidge(k).fit(X, y, groups, alpha)
    # explicit solution: dummies unpenalized, standardized within-gu features penalized
    xd = X - model.mean_x[groups]
    xs = xd / model.scale
    design = np.hstack([np.eye(k)[groups], xs])
    penalty = np.diag([0.0] * k + [alpha] * p)
    coef = np.linalg.solve(design.T @ design + penalty, design.T @ y)
    expected = np.eye(k)[groups] @ coef[:k] + xs @ coef[k:]
    fitted = model.mean_y[groups] + xs @ model.coef
    # same fitted values up to the absorbed within-group mean of xs (zero by construction)
    assert np.allclose(fitted, expected, atol=1e-8)
    assert np.allclose(model.coef, coef[k:], atol=1e-8)


def test_choose_alpha_returns_grid_value():
    rng = np.random.default_rng(2)
    months = np.repeat(np.arange(60), 25)
    groups = np.tile(np.arange(25), 60)
    X = rng.normal(size=(len(months), 3))
    y = rng.normal(size=len(months))
    alpha, mae = study_v2.choose_alpha(X, y, groups, months, horizon=1)
    assert alpha in study_v2.ALPHAS
    assert len(mae) == len(study_v2.ALPHAS)


def test_expanding_predictions_never_train_on_unrealized_targets(table):
    prepared = study_v2.prepare(table)
    out = study_v2.expanding_predictions(prepared, "F", 3, "ridge")
    assert out.month.min() == "2020-01"
    origin = study_v2.month_index(out.month)
    last = study_v2.month_index(out.train_last_month)
    assert (last <= origin - 3).all()
    # perturbing targets realized after the origin leaves that origin's forecast unchanged
    altered = prepared.copy()
    late = altered.t > study_v2.month_index(["2020-01"])[0] - 3
    altered.loc[late, "target_3"] += 50
    again = study_v2.expanding_predictions(altered, "F", 3, "ridge")
    first = out.loc[out.month.eq("2020-01")].y_pred.to_numpy()
    assert np.allclose(first, again.loc[again.month.eq("2020-01")].y_pred.to_numpy())


def test_baselines_and_tree_models_run(table):
    prepared = study_v2.prepare(table)
    zero = study_v2.expanding_predictions(prepared, "baseline", 1, "zero", features=study_v2.G0)
    assert (zero.y_pred == 0).all()
    mean = study_v2.expanding_predictions(prepared, "baseline", 1, "gu_mean", features=study_v2.G0)
    assert mean.groupby("month").y_pred.nunique().max() > 1
    rf = study_v2.expanding_predictions(prepared, "G0", 1, "rf")
    assert len(rf) == len(zero)


def test_shuffle_within_gu_preserves_gu_values(table):
    shuffled = study_v2.shuffle_within_gu(table, study_v2.NEWS, seed=3)
    for code in CODES[:3]:
        a = table.loc[table.gu_code.eq(code), "news_tone"].sort_values().to_numpy()
        b = shuffled.loc[shuffled.gu_code.eq(code), "news_tone"].sort_values().to_numpy()
        assert np.allclose(a, b)
    assert not np.allclose(table.news_tone, shuffled.news_tone)
    assert table.ret_1m.equals(shuffled.ret_1m)
    again = study_v2.shuffle_within_gu(table, study_v2.NEWS, seed=3)
    assert again.news_tone.equals(shuffled.news_tone)


def _fake_predictions(diff_scale=0.1, months=40, seed=4):
    rng = np.random.default_rng(seed)
    month_list = pd.period_range("2020-01", periods=months, freq="M").astype(str)
    rows = []
    for m in month_list:
        for code in CODES:
            truth = rng.normal()
            for group, noise in (("G0", 1.0), ("F", 1.0), ("S", 1.0 - diff_scale)):
                rows.append(
                    {"gu_code": code, "gu": DISTRICTS[code], "month": m, "model": "ridge",
                     "feature_group": group, "horizon": 1, "y_true": truth,
                     "y_pred": truth + rng.normal(0, noise)}
                )  # fmt: skip
    return pd.DataFrame(rows)


def test_power_analysis_formula():
    predictions = _fake_predictions()
    power = study_v2.power_analysis(predictions)
    f = predictions.loc[predictions.feature_group.eq("F")].reset_index(drop=True)
    g = predictions.loc[predictions.feature_group.eq("G0")].reset_index(drop=True)
    d = ((f.y_pred - f.y_true).abs() - (g.y_pred - g.y_true).abs()).groupby(f.month).mean()
    se = math.sqrt(((d - d.mean()) ** 2).mean() / len(d))
    assert power["mde_mae_difference_pp"] == pytest.approx((1.959964 + 0.841621) * se, rel=1e-5)
    assert power["months"] == 40


def test_compare_detects_better_model():
    result = study_v2.compare(_fake_predictions(diff_scale=0.5), "ridge", "S", "F", 1)
    assert result["diff_b_minus_a"] < 0
    assert result["ci_95"][1] < 0
    assert result["p_value"] < 0.05
    assert result["clark_west"]["status"] == "computed"
    assert set(result["subperiods"]) == {"clean_2020_2021", "exploratory_2022_on"}


def test_holm_and_placebo_p():
    assert np.allclose(study_v2.holm([0.01, 0.04]), [0.02, 0.04])
    assert np.allclose(study_v2.holm([0.03, 0.02]), [0.04, 0.04])
    result = study_v2.placebo_p(-0.1, [-0.2, -0.1, 0.0, 0.1])
    assert result["at_least_as_good"] == 2
    assert result["empirical_p"] == pytest.approx(3 / 5)


def test_weekly_news_index_assigns_weeks_and_falls_back():
    weeks = ["2026-11-02", "2026-11-09"]
    articles = pd.DataFrame(
        {
            "published_at": ["2026-11-02"] * 5 + ["2026-11-03", "2026-11-09", "2026-11-12"],
            "gu_mentions": [("강남구",)] * 5 + [("종로구",), (), ("강남구",)],
            "polarity": [0.5] * 5 + [-1.0, 0.0, 1.0],
        }
    )
    index = study_v2.weekly_news_index(articles, weeks).set_index(["week", "gu_code"])
    first = index.loc[("2026-11-02", "11680")]
    assert first.news_count_w == 5 and not first.used_seoul_fallback_w
    assert first.news_tone_w == pytest.approx(0.5)
    jongno = index.loc[("2026-11-09", "11110")]  # 2026-11-03 belongs to the week ending 11-09
    assert jongno.news_count_w == 1 and jongno.used_seoul_fallback_w
    assert jongno.news_tone_w == pytest.approx(-0.5)  # Seoul mean of that week
    assert "2026-11-16" not in index.index.get_level_values("week")  # after last KB week


def test_q3_correlations_shape():
    kb, _, news = synthetic_inputs(start="2014-01", end="2016-12")
    result = study_v2.q3_correlations(kb, news)
    assert set(result) == set(study_v2.SURVEY)
    assert len(result["buyer_superiority"]["cross_correlation_levels"]) == 13


def test_zone_membership_constant_matches_districts():
    members = [gu for zone in kb_data.KB_ZONES.values() for gu in zone]
    assert sorted(members) == sorted(DISTRICTS.values())
