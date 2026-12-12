"""Proposal re-run pipeline (docs/proposal-run-plan.md): synthetic checks only."""

import numpy as np
import pandas as pd
import pytest

from housing_workbench.proposal_run import config, report
from housing_workbench.proposal_run.preparation import build_feature_frame
from housing_workbench.proposal_run.quality import (
    carry_forward,
    group_iqr_outliers,
    mnar_diagnostic,
    price_features,
    quality_scores,
)

DISTRICTS = [("11110", "종로구"), ("11140", "중구"), ("11170", "용산구"), ("11200", "성동구")]


def synthetic_panel(months=36, districts=DISTRICTS[:2], seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    periods = pd.period_range("2014-01", periods=months, freq="M")
    for d, (code, name) in enumerate(districts):
        price = 1000.0 + 100 * d
        for t, month in enumerate(periods):
            price *= 1 + rng.normal(0.004, 0.02)
            rows.append(
                {
                    "gu_code": code,
                    "gu": name,
                    "month": str(month),
                    "price_per_m2": price,
                    "jeonse_per_m2": price * 0.6,
                    "jeonse_ratio": 0.6,
                    "base_rate": 1.5 + 0.25 * ((t // 12) % 3),
                    "trade_cnt": 20,
                    "bldg_age": 15.0 + t / 12,
                    "news_tone": 0.1,
                    "news_count": 3,
                    "seoul_count": 50,
                    "missing_price": False,
                }
            )
    return pd.DataFrame(rows)


def blank(panel, code, month, columns=("price_per_m2", "jeonse_per_m2", "bldg_age")):
    rows = panel.gu_code.eq(code) & panel.month.eq(month)
    panel.loc[rows, list(columns)] = np.nan
    if "price_per_m2" in columns:
        panel.loc[rows, ["jeonse_ratio"]] = np.nan
        panel.loc[rows, "missing_price"] = True


def policy_events():
    return pd.DataFrame(
        {
            "announced_date": ["2014-03-10", "2015-01-20"],
            "name_ko": ["가", "나"],
            "direction": ["ease", "tighten"],
            "issuer": ["국토교통부", "국토교통부"],
            "source_url": ["https://example.org/a", "https://example.org/b"],
            "note": ["", ""],
        }
    )


def test_carry_forward_uses_only_the_latest_earlier_month():
    panel = synthetic_panel()
    blank(panel, "11110", "2014-01")  # leading gap: nothing earlier to use
    blank(panel, "11110", "2014-05")
    blank(panel, "11110", "2014-06")
    filled = carry_forward(panel, ["price_per_m2"])
    jongno = filled.loc[filled.gu_code.eq("11110")].set_index("month")
    observed = panel.loc[panel.gu_code.eq("11110")].set_index("month").price_per_m2
    assert pd.isna(jongno.loc["2014-01", "price_per_m2"])
    assert not jongno.loc["2014-01", "price_per_m2_filled"]
    for month in ("2014-05", "2014-06"):
        assert jongno.loc[month, "price_per_m2"] == observed.loc["2014-04"]
        assert jongno.loc[month, "price_per_m2_filled"]
    assert jongno.loc["2014-06", "price_per_m2_fill_gap"] == 2
    assert jongno.loc["2014-07", "price_per_m2"] == observed.loc["2014-07"]
    # Other districts are untouched and the original row order is kept.
    assert filled.index.equals(panel.index)
    assert not filled.loc[filled.gu_code.eq("11140"), "price_per_m2_filled"].any()


def test_carry_forward_has_no_look_ahead():
    panel = synthetic_panel()
    blank(panel, "11110", "2014-08")
    changed = panel.copy()
    later = changed.month.gt("2014-08")
    changed.loc[later, "price_per_m2"] *= 3
    changed.loc[later & changed.gu_code.eq("11110"), "price_per_m2"] = np.nan
    keys = ["gu_code", "month"]
    before = price_features(panel).set_index(keys)
    after = price_features(changed).set_index(keys)
    early = before.index.get_level_values("month") <= "2014-08"
    columns = ["price_per_m2", "jeonse_ratio", "ret_6m", "ret_12m", "cf_flag"]
    pd.testing.assert_frame_equal(before.loc[early, columns], after.loc[early, columns])


def test_price_features_recompute_returns_from_filled_prices_and_flag_lags():
    panel = synthetic_panel()
    blank(panel, "11110", "2014-07")
    features = price_features(panel).set_index(["gu_code", "month"])
    prices = panel.set_index(["gu_code", "month"]).price_per_m2
    row = features.loc[("11110", "2015-01")]
    assert row.ret_6m == pytest.approx(
        100 * (prices[("11110", "2015-01")] / prices[("11110", "2014-06")] - 1)
    )
    assert row.cf_flag == 1
    assert features.loc[("11110", "2014-07"), "jeonse_ratio"] == pytest.approx(0.6)
    assert features.loc[("11110", "2015-02"), "cf_flag"] == 0
    assert features.loc[("11140", "2015-01"), "cf_flag"] == 0


def test_targets_are_never_filled():
    panel = synthetic_panel()
    blank(panel, "11110", "2014-10")
    frame = build_feature_frame(panel, policy_events(), 6).set_index(["gu_code", "month"])
    origin = frame.loc[("11110", "2014-10")]
    assert pd.isna(origin.target)  # no observed origin price → no label
    assert origin.price_per_m2 == pytest.approx(
        panel.set_index(["gu_code", "month"]).price_per_m2[("11110", "2014-09")]
    )
    # The origin six months earlier needs the (missing) 2014-10 price as its label.
    assert pd.isna(frame.loc[("11110", "2014-04"), "target"])
    assert frame.loc[("11110", "2014-05"), "policy_gap"] == 2
    assert {"rr_hike", "rr_cut", "rr_hike_x_jeonse", "rr_cut_x_jeonse"} <= set(frame.columns)


def test_quality_scores_cover_five_criteria_with_definitions():
    panel = synthetic_panel()
    blank(panel, "11110", "2014-05")
    panel.loc[panel.month.eq("2014-09") & panel.gu_code.eq("11140"), "jeonse_ratio"] = 1.2
    scores = quality_scores(
        panel,
        trade_audit={"raw_rows": 200, "exact_duplicate_rows": 2},
        news_summary={"normalized_per_file": 100, "cross_file_duplicates_removed": 10},
        as_of_month="2017-01",
    )
    assert [s["criterion"] for s in scores] == ["완전성", "유일성", "유효성", "일관성", "적시성"]
    assert all(s["definition"] and 0 <= s["score"] <= 1 for s in scores)
    by_name = {s["criterion"]: s for s in scores}
    rows = len(panel)
    assert by_name["완전성"]["components"]["price_per_m2"] == pytest.approx(1 - 1 / rows)
    assert by_name["유일성"]["components"]["sale_rows_not_exact_duplicate"] == pytest.approx(0.99)
    assert by_name["유일성"]["components"]["news_rows_not_cross_file_duplicate"] == pytest.approx(
        0.9
    )
    assert by_name["유효성"]["components"]["0 < jeonse_ratio ≤ 1"] == pytest.approx(
        1 - 1 / (rows - 1)
    )
    # jeonse_ratio 1.2 no longer equals jeonse/price at that row.
    assert by_name["일관성"]["components"]["jeonse_ratio = jeonse_per_m2 / price_per_m2"] < 1
    assert by_name["적시성"]["components"]["lag_months"] == 1
    assert by_name["적시성"]["components"]["freshness"] == 1


def test_mnar_diagnostic_runs_and_detects_missingness_after_declines():
    panel = synthetic_panel(months=72, districts=DISTRICTS, seed=3)
    panel = panel.sort_values(["gu_code", "month"]).reset_index(drop=True)
    for code in panel.gu_code.unique():
        rows = panel.loc[panel.gu_code.eq(code)].index
        for i in range(7, len(rows)):
            past = panel.loc[rows[i - 7], "price_per_m2"]
            recent = panel.loc[rows[i - 1], "price_per_m2"]
            if pd.notna(past) and pd.notna(recent) and recent < past and i % 2 == 0:
                blank(panel, code, panel.loc[rows[i], "month"])
    result = mnar_diagnostic(panel)
    assert result["status"] == "computed"
    terms = {row["term"]: row for row in result["coefficients"]}
    assert terms["prior_ret_6m"]["estimate"] < 0
    rates = result["market_phase"]["rates"]
    assert rates["하락기"]["missing_share"] > rates["상승기"]["missing_share"]
    assert set(result["rate_regime"]) == {"인상기", "동결기", "인하기"}


def test_group_iqr_counts_outliers_without_dropping_them():
    trades = pd.DataFrame(
        {
            "gu_code": ["11110"] * 12 + ["11140"] * 2,
            "month": ["2020-01"] * 14,
            "area": [70.0] * 12 + [100.0] * 2,
            "unit_price": [100.0 + i for i in range(11)] + [500.0, 90.0, 900.0],
        }
    )
    result = group_iqr_outliers(trades)
    assert result["outside_iqr"] == 1  # the small 85–135㎡ group is too small to judge
    assert result["trades"] == len(trades)
    band = next(b for b in result["bands"] if b["band"] == "60–85㎡")
    assert band["outside_iqr"] == 1 and band["in_eligible_groups"] == 12


def test_stage_order_and_report_sections():
    from housing_workbench.proposal_run.__main__ import STAGE_FUNCTIONS

    slugs = [slug for slug, *_ in config.STAGES]
    assert [slug[:2] for slug in slugs] == [f"{i:02}" for i in range(13)]
    assert list(STAGE_FUNCTIONS) == slugs
    acts = [act for _, act, *_ in config.STAGES]
    order = ["기", "승", "전", "결"]
    assert [order.index(a) for a in acts] == sorted(order.index(a) for a in acts)
    text = report.build_report({}, {"items": []}, {})
    headers = [
        line for line in text.splitlines() if line.startswith("## ") or line.startswith("### ")
    ]
    expected = []
    current = None
    for slug, act, title, section in config.STAGES:
        if act != current:
            expected.append(f"## {config.ACTS[act]}")
            current = act
        expected.append(f"### {slug[:2]} {title} ({section})")
    assert headers[: len(expected)] == expected
    assert headers[len(expected) :] == ["## v1과 비교", "## 한계"]
    assert text.count(report.MISSING) == len(config.STAGES)  # every stage needs its result


def test_report_uses_stage_results():
    from housing_workbench.proposal_run.data import stage_problem

    problem = stage_problem({}, None)
    text = report.build_report({"00_problem": problem}, {"items": []}, {"seconds": 1.0})
    assert problem["target"] in text
    assert text.count(report.MISSING) == len(config.STAGES) - 1


def test_v1_comparison_marks_equal_values_and_explains_feature_changes(tmp_path):
    v1 = report.V1_REPORTED
    results = {
        "06_rq1": {
            "difference_pp": v1["rq1_difference_pp"],
            "cohens_d": v1["rq1_cohens_d"],
            "welch_p_naive": v1["rq1_welch_p"],
        },
        "10_rq2": {
            "holdout": {
                "metrics": [
                    {"model": "과거 평균", "feature_group": "baseline", "mae_pp": 23.193},
                    {"model": "XGBoost", "feature_group": "B0", "mae_pp": 30.0},
                ]
            }
        },
        "07_clusters": {"selected_k": 3, "selected_mean_pairwise_ari": 0.895},
    }
    comparison = report.build_comparison(results, public_dir=tmp_path)  # no public files
    items = {item["metric"]: item for item in comparison["items"]}
    assert items["rq1_welch_p"]["same_at_reported_precision"]
    assert items["holdout_mae_mean"]["same_at_reported_precision"]
    assert items["cluster_ari"]["same_at_reported_precision"]
    assert not items["holdout_mae_b0_xgb"]["same_at_reported_precision"]
    assert items["holdout_mae_b0_xgb"]["difference"] == pytest.approx(30.0 - 47.890)
    assert "구 유형" in items["holdout_mae_b0_xgb"]["explanation"]
    assert items["rq3_wald_p"]["new"] is None
    assert items["rq3_wald_p"]["v1_source"] == "docs/final-report.md §6.1"


def test_mnar_merges_a_regime_without_missing_rows_into_the_reference():
    panel = synthetic_panel(months=72, districts=DISTRICTS, seed=5)
    rates = panel.groupby("month").base_rate.first()
    periods = pd.PeriodIndex(rates.index, freq="M")
    hike = [
        m for m, p in zip(rates.index, periods, strict=True)
        if str(p - 6) in rates.index and rates[m] > rates[str(p - 6)]
    ]  # fmt: skip
    for i, month in enumerate(hike):
        blank(panel, DISTRICTS[i % len(DISTRICTS)][0], month)
    hold = [m for m, p in zip(rates.index, periods, strict=True)
            if str(p - 6) in rates.index and rates[m] == rates[str(p - 6)]]  # fmt: skip
    blank(
        panel, DISTRICTS[0][0], hold[-1]
    )  # the reference needs both outcomes, as in the real data
    result = mnar_diagnostic(panel)
    assert result["status"] == "computed"
    assert result["separation_merged_into_reference"] == ["rr_cut"]
    assert {row["term"] for row in result["coefficients"]} == {"const", "prior_ret_6m", "rr_hike"}
    assert result["converged"]
    assert result["rate_regime"]["인하기"]["missing_share"] == 0


def test_mnar_drops_all_regime_terms_when_the_reference_has_no_missing_rows():
    panel = synthetic_panel(months=72, districts=DISTRICTS, seed=5)
    rates = panel.groupby("month").base_rate.first()
    periods = pd.PeriodIndex(rates.index, freq="M")
    for i, (month, period) in enumerate(zip(rates.index, periods, strict=True)):
        if str(period - 6) in rates.index and rates[month] > rates[str(period - 6)]:
            blank(panel, DISTRICTS[i % len(DISTRICTS)][0], month)
    result = mnar_diagnostic(panel)
    assert sorted(result["separation_merged_into_reference"]) == ["rr_cut", "rr_hike"]
    assert {row["term"] for row in result["coefficients"]} == {"const", "prior_ret_6m"}


def test_youtube_forecast_signal_monthly_and_attach():
    import pandas as pd

    from housing_workbench.proposal_run import youtube_signal as ys

    rows = [{"published": f"2021-03-0{i % 9 + 1}", "is_forecast": True,
             "direction": "하락" if i < 3 else "상승", "region": "서울"} for i in range(6)]  # fmt: skip
    rows += [
        {"published": "2021-04-01", "is_forecast": True, "direction": "하락", "region": "서울"}
    ]
    rows += [{"published": "2021-03-01", "is_forecast": True, "direction": "하락", "region": "기타지역"},
             {"published": "2021-03-01", "is_forecast": True, "direction": "보합", "region": "서울"},
             {"published": "2021-03-01", "is_forecast": False, "direction": None, "region": None}]  # fmt: skip
    sig = ys.monthly_signal(pd.DataFrame(rows)).set_index("month")
    assert sig.loc["2021-03", "yf_available"] == 1 and sig.loc["2021-03", "yf_down_share"] == 0.5
    assert sig.loc["2021-04", "yf_available"] == 0 and pd.isna(sig.loc["2021-04", "yf_down_share"])
    panel = pd.DataFrame({"month": ["2021-03", "2021-05"], "gu_code": ["11110", "11110"]})
    merged = ys.attach(panel, sig.reset_index())
    assert merged["yf_available"].tolist() == [1, 0] and merged["yf_log_count"].iloc[1] == 0.0


def test_youtube_transcript_variants_swap_labels():
    import pandas as pd

    from housing_workbench.proposal_run import youtube_signal as ys

    title = pd.DataFrame({"video_id": ["a", "b", "c"], "published": ["2021-01-05", "2021-01-09", "2021-02-01"],
                          "is_forecast": [True, True, True], "direction": ["상승", "상승", "하락"],
                          "region": ["서울", "서울", "전국_불명"]})  # fmt: skip
    tr = pd.DataFrame({"video_id": ["b", "c", "z"], "is_forecast": [True, False, True],
                       "direction": ["하락", "보합", "상승"], "region": ["서울", "서울", "서울"]})  # fmt: skip
    out = ys.corrected_labels(title, tr)
    t1, t2 = out["T1_transcript_only"], out["T2_title_corrected"]
    assert sorted(t1["video_id"]) == ["b", "c"]  # z has no publish date
    assert t1.set_index("video_id").loc["b", "published"] == "2021-01-09"
    t2 = t2.set_index("video_id")
    assert t2.loc["a", "direction"] == "상승"
    assert t2.loc["b", "direction"] == "하락"
    assert not bool(t2.loc["c", "is_forecast"])
    sig = ys.monthly_signal(t2.reset_index()).set_index("month")
    assert sig.loc["2021-01", "yf_log_count"] > 0
    assert "2021-02" not in sig.index


def test_extras_verdict_and_insert_idempotent():
    from housing_workbench.proposal_run import extras as ex

    assert ex.verdict(None) == "CI 없음"
    assert ex.verdict([-0.3, -0.1]) == "**줄임**"
    assert ex.verdict([0.1, 0.3]) == "**늘림**"
    assert ex.verdict([-0.1, 0.2]) == "차이 없음"
    report = "# r\n\n## 결\n\nx\n\n## v1과 비교\n\n| a |\n"
    sec = f"{ex.START}\n## 추가\n{ex.END}\n"
    once = ex.insert(report, sec)
    assert once.index("## 추가") < once.index("## v1과 비교")
    twice = ex.insert(once, sec.replace("## 추가", "## 추가2"))
    assert twice.count(ex.START) == 1 and "## 추가2" in twice and "## 추가\n" not in twice
    assert twice.endswith("| a |\n")


def test_youtube_signal_m10_reads_extra_labels(monkeypatch, tmp_path):
    import pandas as pd

    from housing_workbench import youtube_classifier as yc
    from housing_workbench import youtube_forecast_labels as yl
    from housing_workbench.proposal_run import data
    from housing_workbench.proposal_run import youtube_signal as ys

    seen = {}
    monkeypatch.setattr(yl, "OUT", tmp_path)
    for f in [*ys.TRANSCRIPT_FILES, ys.M10_FILE]:
        pd.DataFrame(
            {"video_id": [f], "is_forecast": [True], "direction": ["상승"], "region": ["서울"]}
        ).to_parquet(tmp_path / f)
    monkeypatch.setattr(data, "stage_data", lambda ctx, out: None)
    monkeypatch.setattr(
        yc, "dataset", lambda: pd.DataFrame(columns=["video_id", "published", *ys.LABEL_COLUMNS])
    )

    def fake(ctx, out, title, transcript, slug="10c"):
        seen.update(ids=sorted(transcript["video_id"]), slug=slug)
        return {"variants": []}

    monkeypatch.setattr(ys, "run_transcript", fake)
    ys.main(["--m10", "--out", str(tmp_path / "o")])
    assert ys.M10_FILE in seen["ids"] and seen["slug"] == "10d_youtube_transcript_m10"


def test_rule_comparison_cost_bases():
    from housing_workbench.plan_tests import break_even_pct
    from housing_workbench.proposal_run import rule_comparison as rc

    prices = [700.0, 1000.0, 1200.0]  # 84 m2: 5.88억, 8.4억, 10.08억
    frame = pd.DataFrame(
        {"price_per_m2": prices, "jeonse_per_m2": [420.0, 600.0, 720.0], "base_rate": [2.0] * 3}
    )
    out = rc.add_costs(frame)
    be = [break_even_pct(p, j, 2.0) for p, j in zip(prices, frame.jeonse_per_m2, strict=True)]
    assert out.S2.tolist() == be
    assert np.allclose(out.C1, out.S2 + 0.7)
    assert np.allclose(out.S1 - out.C1, [1.1, 2.2, 3.3])
    assert rc.acquisition_tax_pct([714.0, 1071.0]).tolist() == [1.1, 2.2]


def test_rule_comparison_warning_signals_use_only_past_months():
    from housing_workbench.proposal_run import rule_comparison as rc

    panel = synthetic_panel(months=48, districts=DISTRICTS[:2], seed=1)
    panel["jeonse_ratio"] = 0.6
    t = "2016-06"
    base = rc.warning_signals(panel)
    future = panel.copy()
    later = future.month.gt(t)
    future.loc[later, "jeonse_ratio"] = 0.01
    future.loc[later, "price_per_m2"] *= 5
    future.loc[later, "base_rate"] = 9.0
    changed = rc.warning_signals(future)
    cols = ["w_jeonse", "w_rate", "w_surge", "warnings"]
    upto = base.month.le(t)
    pd.testing.assert_frame_equal(base.loc[upto, cols], changed.loc[upto, cols])
    assert changed.loc[~upto, "warnings"].max() >= 2

    # signal definitions at one origin: ratio drop, rate hike, >10% six-month jump
    panel.loc[panel.month.eq(t), "jeonse_ratio"] = 0.5
    prior = panel.month.eq(str(pd.Period(t, "M") - 6))
    panel.loc[panel.month.eq(t), "price_per_m2"] = panel.loc[prior, "price_per_m2"].to_numpy() * 1.2
    panel.loc[panel.month.le(str(pd.Period(t, "M") - 6)), "base_rate"] = 1.0
    panel.loc[panel.month.gt(str(pd.Period(t, "M") - 6)), "base_rate"] = 1.5
    row = rc.warning_signals(panel).query("month == @t and gu_code == '11110'").iloc[0]
    assert (row.w_jeonse, row.w_rate, row.w_surge, row.warnings) == (1, 1, 1, 3)
    early = rc.warning_signals(panel).query("month == '2014-03'")
    assert early.warnings.eq(0).all()  # not enough history: signals off


def test_rule_comparison_rules_and_net_gain():
    from housing_workbench.proposal_run import rule_comparison as rc

    frame = pd.DataFrame(
        {
            "month": ["2022-01"] * 4,
            "y_true": [10.0, -5.0, 3.0, 8.0],
            "y_pred": [9.0, 6.0, 1.0, 2.0],
            "C1": [4.0, 4.0, 4.0, 4.0],
            "jeonse_ratio": [0.7, 0.4, 0.6, 0.5],
            "warnings": [0, 3, 2, 1],
        }
    )
    buys = rc.rule_signals(frame, "C1", 0.55, model=True)
    assert buys["R0"].all() and not buys["R1"].any()
    assert buys["R2"].tolist() == [True, False, True, False]
    assert buys["R3"].tolist() == [True, True, False, False]
    assert buys["R4"].tolist() == [True, False, False, True]
    assert "R3" not in rc.rule_signals(frame, "C1", 0.55, model=False)
    assert rc.net_gain(frame, "C1", buys["R3"]).tolist() == [6.0, -9.0, 0.0, 0.0]
    result = rc.evaluate(frame, "C1", 0.55, model=True)
    r3 = result["rules"]["R3"]
    assert r3["mean_net_gain_pp"] == -0.75 and r3["buy_share"] == 0.5
    assert r3["loss_share_among_buys"] == 0.5
    assert r3["vs_always_buy"]["status"] == "insufficient_blocks"
    assert result["actual_buy_share"] == 0.5
