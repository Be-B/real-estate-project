"""Integrated run (plan 보충 8): synthetic checks of the new steps' pure helpers."""

import numpy as np
import pandas as pd
import pytest

from housing_workbench.integrated import b_groups, c_events, frozen, prices, trades


def _sale(**overrides) -> dict:
    row = {
        "sggCd": "11110", "umdNm": "청운동", "aptNm": "가단지", "jibun": "1-1",
        "excluUseAr": "84.9712", "dealYear": "2020", "dealMonth": "3", "dealDay": "15",
        "dealAmount": "100,000", "cdealType": "", "cdealDay": "", "dealingGbn": "중개거래",
        "buildYear": "2000", "floor": "3",
        "_query": {"gu_code": "11110", "contract_month": "202003"},
    }  # fmt: skip
    row.update(overrides)
    return row


def test_trade_reader_keeps_keys_and_drops_cancelled_and_direct_sales():
    rows = [
        _sale(),
        _sale(cdealType="O"),
        _sale(cdealDay="20.04.01"),
        _sale(dealingGbn="직거래"),
        _sale(excluUseAr="39.5", dealAmount="50000", aptNm="나단지"),
    ]
    frame, quality = trades.normalize_trades(rows)
    assert quality == {"input_rows": 5, "canceled": 2, "direct": 1, "trade_type_unknown": 0,
                       "accepted_rows": 2}  # fmt: skip
    assert list(frame.columns) == trades.COLUMNS
    first = frame.iloc[0]
    assert (first.gu_code, first.umd, first.apt, first.jibun, first.month) == (
        "11110", "청운동", "가단지", "1-1", "2020-03")  # fmt: skip
    assert first.area_key == 84.97
    assert first.unit_price == pytest.approx(100000 / 84.9712)
    # No area filter: the small unit is kept (the panel would drop it).
    assert set(frame.apt) == {"가단지", "나단지"}


def test_trade_reader_rejects_unknown_codes():
    with pytest.raises(ValueError):
        trades.normalize_trades([_sale(cdealType="X")])
    with pytest.raises(ValueError):
        trades.normalize_trades([_sale(dealingGbn="경매")])
    with pytest.raises(ValueError):
        trades.normalize_trades([_sale(dealMonth="4")])  # month differs from the snapshot query


def _trades(rows) -> pd.DataFrame:
    return pd.DataFrame(
        rows, columns=["gu_code", "umd", "apt", "area_key", "month", "unit_price", "area"]
    )


def test_matched_pairs_take_district_median_and_need_five_pairs():
    rows = []
    # District 11110: six complexes traded in 2020-01 and 2020-03; changes 0, 10, ..., 50 %.
    for i in range(6):
        rows += [("11110", "a", f"c{i}", 84.0, "2020-01", 100.0, 84.0),
                 ("11110", "a", f"c{i}", 84.0, "2020-03", 100.0 * (1 + 0.1 * i), 84.0)]  # fmt: skip
    # Two trades of one key in a month: the key's month median is used (100 and 120 -> 110).
    rows += [("11110", "a", "c0", 84.0, "2020-03", 120.0, 84.0)]
    # District 11140: four pairs only -> NaN.
    for i in range(4):
        rows += [("11140", "b", f"d{i}", 59.0, "2020-01", 100.0, 59.0),
                 ("11140", "b", f"d{i}", 59.0, "2020-03", 110.0, 59.0)]  # fmt: skip
    # Same complex, different area: not a pair.
    rows += [("11140", "b", "d0", 84.0, "2020-03", 999.0, 84.0)]
    cells = prices.cell_medians(_trades(rows))
    origins = pd.period_range("2020-01", "2020-01", freq="M")
    med, n = prices.matched_change(cells, origins, 2)
    # Pair changes 10 (c0: 100 -> 110), 10, 20, 30, 40, 50 -> median 25.
    assert med.loc[origins[0], "11110"] == pytest.approx(25.0)
    assert n.loc[origins[0], "11110"] == 6
    assert np.isnan(med.loc[origins[0], "11140"]) and n.loc[origins[0], "11140"] == 4
    seoul, used = prices.seoul(med)
    assert seoul[0] == pytest.approx(25.0) and used[0] == 1


def test_district_median_uses_band_and_five_trade_minimum():
    rows = [("11110", "a", "x", 70.0, "2020-01", float(p), 70.0) for p in (1, 2, 3, 4, 5)]
    rows += [("11110", "a", "x", 100.0, "2020-01", 50.0, 100.0)]  # outside 60-85
    rows += [("11140", "a", "x", 70.0, "2020-01", 9.0, 70.0)] * 4  # only four trades
    frame = _trades(rows)
    price = prices.district_median(frame)
    assert price.loc[pd.Period("2020-01", "M"), "11110"] == 3.0
    assert np.isnan(price.loc[pd.Period("2020-01", "M"), "11140"])
    assert price.shape[1] == 25
    every = prices.district_median(frame, band=None)
    assert every.loc[pd.Period("2020-01", "M"), "11110"] == 3.5


def test_district_change_and_common_cells():
    months = pd.period_range("2020-01", "2020-06", freq="M")
    price = pd.DataFrame(100.0, index=months, columns=prices.GUS)
    price.loc[months[2], "11110"] = 120.0
    price.loc[months[0], "11140"] = np.nan
    change = prices.district_change(price, months[:2], 2)
    assert change.loc[months[0], "11110"] == pytest.approx(20.0)
    assert np.isnan(change.loc[months[0], "11140"])


def test_event_statistic_matches_hand_computation():
    change = np.array([2.0, -1.0, 3.0, -4.0, 1.0, np.nan])
    up = np.array([True, True, False, False, False, True])
    down = np.array([False, False, True, True, False, False])
    est = c_events.mstats(change, up, down)
    # up months with a value: 2, -1 -> mean 0.5, one of two rose; down: 3, -4 -> mean -0.5, one fell.
    assert est["up_mean"] == pytest.approx(0.5)
    assert est["down_mean"] == pytest.approx(-0.5)
    assert est["diff"] == pytest.approx(1.0)
    assert est["agree_up"] == pytest.approx(0.5)
    assert est["agree_down"] == pytest.approx(0.5)
    assert est["agree_all"] == pytest.approx(0.5)
    assert est["agree_balanced"] == pytest.approx(0.5)
    assert est["base_rise"] == pytest.approx(3 / 5)


def test_event_rows_verdicts_and_minimum_events():
    n = 40
    rng = np.random.default_rng(0)
    tone = pd.Series(np.where(np.arange(n) % 2 == 0, 1.0, -1.0))
    up, down = c_events.groups(tone, "sign")
    follows = np.where(up, 1.0, -1.0) + rng.normal(
        0, 0.01, n
    )  # rises after optimism, falls after pessimism
    series = {("A", k): follows for k in c_events.KS}
    rows, _ = c_events.event_rows(series, up, down)
    assert {r["verdict"] for r in rows} == {"추종"}
    assert rows[0]["diff"] == pytest.approx(2.0, abs=0.05)
    counter = {("A", k): -follows for k in c_events.KS}
    assert {r["verdict"] for r in c_events.event_rows(counter, up, down)[0]} == {"역행"}
    few = down.copy()
    few[np.flatnonzero(down)[4:]] = False  # four pessimistic months only
    rows, _ = c_events.event_rows({("A", 1): follows}, up, few)
    assert rows[0]["verdict"] == "판단 불가" and rows[0]["down_n"] == 4


def test_verdict_rule_and_tertile_groups():
    assert c_events.verdict(0.51, 0.9, True) == "추종"
    assert c_events.verdict(0.1, 0.49, True) == "역행"
    assert c_events.verdict(0.4, 0.6, True) == "구분 불가"
    assert c_events.verdict(0.6, 0.9, False) == "판단 불가"
    tone = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, np.nan])
    up, down = c_events.groups(tone, "tertile")
    assert up.tolist() == [False, False, False, False, True, True, False]
    assert down.tolist() == [True, True, False, False, False, False, False]


def test_blocks_are_circular_and_reproducible():
    a = c_events.blocks(10, 4, np.random.default_rng(42), reps=50)
    b = c_events.blocks(10, 4, np.random.default_rng(42), reps=50)
    assert a.shape == (50, 10) and (a == b).all() and a.max() <= 9
    steps = np.diff(a[:, :4], axis=1) % 10
    assert (steps == 1).all()


def _panel(months, prices_by_gu, jeonse=None, rate_chg=None) -> pd.DataFrame:
    rows = []
    for gu, series in prices_by_gu.items():
        for i, m in enumerate(months):
            rows.append({"gu_code": gu, "month": str(m), "price_per_m2": series[i],
                         "jeonse_ratio": None if jeonse is None else jeonse[gu][i],
                         "rate_chg": None if rate_chg is None else rate_chg[i]})  # fmt: skip
    return pd.DataFrame(rows)


def test_h1_month_aggregation_averages_districts_within_group():
    months = pd.period_range("2011-07", "2016-06", freq="M")
    n = len(months)
    grow = {gu: 100 * (1 + 0.01 * g) ** np.arange(n) for g, gu in enumerate(("a", "b", "c", "d"))}
    jeonse = {"a": [0.4] * n, "b": [0.5] * n, "c": [0.7] * n, "d": [0.8] * n}
    panel = _panel(months, grow, jeonse)
    frame, median = b_groups.h1_frame(panel)
    assert median == pytest.approx(0.6)
    assert set(frame.loc[frame.gu_code.isin(["c", "d"]), "grp"]) == {"high"}
    result, monthly = b_groups.h1(panel)
    # Only the first 36 months have a 24-month-ahead price.
    assert len(monthly) == 36 and result["months_total"] == 36
    expect_high = 100 * ((1.02**24 - 1) + (1.03**24 - 1)) / 2
    expect_low = 100 * ((1.00**24 - 1) + (1.01**24 - 1)) / 2
    assert monthly.mean_high.iloc[0] == pytest.approx(expect_high)
    assert monthly.mean_low.iloc[0] == pytest.approx(expect_low)
    assert result["difference_a_minus_b"] == pytest.approx(expect_high - expect_low)
    assert result["row_level"]["n_a"] == 72
    assert result["buy_months"] == ["2011-07", "2014-06"]


def test_rate_regime_boundaries():
    r = b_groups.regime(pd.Series([0.25, 0.01, 0.0, -0.01, -0.25, np.nan]))
    assert r.tolist()[:5] == ["인상기", "동결기", "동결기", "동결기", "인하기"]
    assert pd.isna(r.iloc[5])


def test_moving_block_indices_follow_b_rerun():
    rng = np.random.default_rng(42)
    idx = b_groups.moving_block_indices(30, 12, rng)
    assert len(idx) == 30 and idx.max() < 30
    assert (np.diff(idx[:12]) == 1).all()


def test_reproduction_compare_uses_tolerance_and_ignores_timing():
    published = {"a": 1.0, "b": [1, 2], "c": "x", "seconds": 5.0, "d": {"e": 2.0}}
    rerun = {"a": 1.0004, "b": [1, 2], "c": "x", "seconds": 99.0, "d": {"e": 2.001}}
    count, bad = frozen.compare_values(published, rerun)
    assert count == 5
    assert [m["path"] for m in bad] == ["/d/e"]
    _, bad = frozen.compare_values({"a": [1, 2]}, {"a": [1]})
    assert bad[0]["kind"] == "length"


def _synthetic_market(seed=0):
    """Trades for 25 districts, 2013-07..2021-12: six complexes each, one or two trades a month."""
    rng = np.random.default_rng(seed)
    months = pd.period_range("2013-07", "2021-12", freq="M")
    level = 100 * np.cumprod(1 + rng.normal(0.004, 0.01, len(months)))
    rows = []
    for gu in prices.GUS:
        for c in range(6):
            for i, m in enumerate(months):
                for _ in range(1 + (c + i) % 2):
                    rows.append((gu, "동", f"단지{c}", 84.0 if c % 2 else 59.0, str(m),
                                 level[i] * (1 + rng.normal(0, 0.02)), 70.0 if c % 2 else 84.0))  # fmt: skip
    frame = _trades(rows)
    price = prices.district_median(frame)
    counts = prices.trade_counts(frame)
    panel = price.stack(future_stack=True).rename("price_per_m2").reset_index()
    panel.columns = ["month", "gu_code", "price_per_m2"]
    panel["month"] = panel.month.astype(str)
    panel["trade_cnt"] = [counts.get(g, pd.Series(dtype=float)).get(pd.Period(m, "M"), 0)
                          for g, m in zip(panel.gu_code, panel.month, strict=True)]  # fmt: skip
    panel["news_tone"] = np.sin(np.arange(len(panel)) // 25)
    return frame.assign(jibun="1"), panel


def test_steps_14_16_19_run_end_to_end_on_synthetic_data():
    from housing_workbench.integrated import compare

    frame, panel = _synthetic_market()
    r14, f14, state = prices.run(frame, panel)
    assert r14["panel_check"]["identical"]
    assert set(r14["k4"]) == {"2020", "2014"}
    assert r14["k4"]["2020"]["common_cells"] > 0
    assert len(state["origins"]["2020"]) == 12  # 2020-01 .. 2021-12 minus 12
    r16, f16 = c_events.run(state["series"], state["origins"], c_events.monthly_tone(panel))
    assert set(f16["event_study.csv"].price) == {"A", "B", "C"}
    assert {"balanced_bonf_lo", "verdict_bonf"} <= set(f16["event_study.csv"].columns)
    h1 = {
        "difference_a_minus_b": 1.0,
        "bootstrap_ci_95": [-1.0, 3.0],
        "buy_months": ["2011-07", "2024-10"],
        "row_level": {"difference": 9.0, "ci_95_normal": [8.0, 10.0]},
    }
    r15 = {"H1": h1, "H2": {**h1, "difference_a_minus_b": -2.0}}
    r19, table, text = compare.build(r15, r16)
    b = table[table.topic.eq("매수 손해 패턴 분석: 집단 비교")]
    # README (row level) against our row-level values, re-run (month level) against month level.
    assert b.item.str.contains(r"\[행 단위 대 행 단위\]").sum() == 2
    assert b.item.str.contains(r"\[월 단위 대 월 단위\]").sum() == 2
    assert b.ours_value.tolist() == [9.0, 1.0, 9.0, -2.0]
    assert b.ours_verdict.tolist() == ["0을 벗어남", "0 포함", "0을 벗어남", "0 포함"]
    assert b.teammate_verdict.tolist() == ["0을 벗어남", "0 포함", "0을 벗어남", "0 포함"]
    events = table[table.topic.str.contains("사건연구")]
    if len(events):
        assert events.ours_verdict_interval.notna().all()
        assert "판정 근거 구간" in text
    assert text.startswith("# 19 나란히 보기")


def test_zero_reading():
    from housing_workbench.integrated.compare import zero_reading

    assert zero_reading([-1, 2]) == "0 포함"
    assert zero_reading([0.5, 2]) == "0을 벗어남"
    assert zero_reading(None) == "구간 없음"


def _direction_panel():
    _, panel = _synthetic_market(1)
    rng = np.random.default_rng(1)
    panel = panel.sort_values(["gu_code", "month"]).reset_index(drop=True)
    g = panel.groupby("gu_code").price_per_m2
    panel["ret_6m"] = 100 * (panel.price_per_m2 / g.shift(6) - 1)
    panel["ret_12m"] = 100 * (panel.price_per_m2 / g.shift(12) - 1)
    panel["jeonse_ratio"] = rng.uniform(0.4, 0.8, len(panel))
    panel["bldg_age"] = rng.uniform(5, 30, len(panel))
    panel["base_rate"] = 1.5
    panel["rate_chg"] = 0.0
    return panel


def test_direction_training_labels_are_known_before_the_test_year():
    from housing_workbench.integrated import c_direction

    frame = c_direction.build_frame(_direction_panel())
    for h in c_direction.HORIZONS:
        for lag in c_direction.LAGS:
            train, test = c_direction.split(frame, h, 2019, lag)
            known = pd.PeriodIndex(train.month, freq="M") + h + lag
            assert known.max() < pd.Period("2019-01", "M")
            assert known.max() == pd.Period("2018-12", "M")  # the latest allowed origin is used
            assert test.month.str.startswith("2019").all() and test[f"y{h}"].ne(0).all()
    row = frame[frame.gu_code.eq("11110")].set_index("month")
    p = row.price_per_m2
    assert row.loc["2019-01", "y3"] == pytest.approx(100 * (p["2019-04"] / p["2019-01"] - 1))
    assert row.loc["2019-01", "past1"] == pytest.approx(100 * (p["2019-01"] / p["2018-12"] - 1))


def test_direction_run_and_majority_baseline():
    from housing_workbench.integrated import c_direction

    result, files = c_direction.run(_direction_panel())
    scores = files["direction_scores.csv"]
    majority = scores[scores.model.eq("majority")]
    assert np.allclose(majority.balanced_accuracy, 0.5)
    others = scores[scores.model.ne("majority")]
    assert others.delta_vs_majority.notna().all()
    assert set(others.model) == {
        "momentum", "momentum_flip", "logit_B0", "logit_B1", "forest_B0", "forest_B1"
    }  # fmt: skip
    assert (scores.note.dropna() == c_direction.ARTEFACT).all() and scores.note.notna().all()
    flip = scores[scores.model.eq("momentum_flip")].set_index(["lag", "h"]).balanced_accuracy
    mom = scores[scores.model.eq("momentum")].set_index(["lag", "h"]).balanced_accuracy
    assert np.allclose(flip + mom, 1.0, atol=0.02)  # opposite rules (NaN past1 aside)
    assert set(scores.lag) == {1, 2}


def test_news_oos_uses_only_published_outcomes():
    from housing_workbench.integrated import c_oos

    months = pd.period_range("2019-01", "2025-12", freq="M")
    rng = np.random.default_rng(3)
    price = pd.DataFrame(100 * np.cumprod(1 + rng.normal(0.003, 0.01, (len(months), 25)), axis=0),
                         index=months, columns=prices.GUS)  # fmt: skip
    tone = pd.Series(rng.normal(0, 1, len(months)), index=months)
    for k in (1, 3, 12):
        change = c_oos.change_series(price, k)
        p = c_oos.expanding(tone, change, k, months[-1])
        t = pd.PeriodIndex(p.t, freq="M")
        last_origin = pd.PeriodIndex(p.train_last_origin, freq="M")
        assert (last_origin + k + 1 <= t).all()
        assert (last_origin == t - k - 1).all()  # nothing usable is left out
        assert p.t.iloc[0] == "2023-01" and pd.Period(p.t.iloc[-1], "M") == months[-1] - k
    result, files = c_oos.run(price, tone)
    scores = files["news_oos_scores.csv"]
    assert scores.k.tolist() == [1, 3, 6, 12, 4]
    assert (scores.dm_p_holm >= scores.dm_p - 1e-12).all()
    assert set(scores.verdict) <= {"통했다", "나빠졌다", "구분 불가"}


def test_loss_by_year_counts_rows_below_cost():
    from housing_workbench.integrated import rule_ext

    frame = pd.DataFrame({"month": ["2011-07", "2011-08", "2012-01"], "y_true": [1.0, 10.0, 3.0],
                          "C1": [5.0, 5.0, 2.0], "S1": [6.0, 11.0, 4.0]})  # fmt: skip
    table = rule_ext.loss_by_year(frame).set_index("purchase_year")
    assert table.loc["2011", "loss_share_C1"] == 0.5 and table.loc["2011", "loss_share_S1"] == 1.0
    assert table.loc["2012", "rows"] == 1 and table.loc["2012", "loss_share_C1"] == 0.0


def test_rule_extension_frame_starts_in_2011_and_keeps_the_12b_threshold_window():
    from housing_workbench.districts import DISTRICTS
    from housing_workbench.integrated import rule_ext

    months = pd.period_range("2011-01", "2026-10", freq="M").astype(str)
    rows = []
    for g, gu in enumerate(prices.GUS):
        for i, m in enumerate(months):
            ratio = 0.5 + 0.1 * (m < "2014-01") + 0.001 * g  # 2011-2013 ratios must not move R2
            rows.append({"gu_code": gu, "gu": DISTRICTS[gu], "month": m, "price_per_m2": 1000 * 1.003**i,
                         "jeonse_per_m2": 1000 * 1.003**i * ratio, "jeonse_ratio": ratio,
                         "base_rate": 1.5 + (i % 30 > 15), "trade_cnt": 10, "news_tone": np.nan,
                         "news_count": np.nan, "missing_price": False})  # fmt: skip
    frame, threshold = rule_ext.build_frame(pd.DataFrame(rows))
    assert threshold == pytest.approx(0.512)
    assert frame.month.min() == "2011-07" and frame.month.max() == "2024-10"
    assert {"C1", "S1", "S2", "warnings"} <= set(frame.columns)
    result, files = rule_ext.run(pd.DataFrame(rows), threshold)
    assert result["conventional_threshold"]["same_as_12b"]
    assert set(result["scopes"]) == {"all_2011-07_2024-10", "added_2011-07_2013-12"}
    assert files["loss_by_year.csv"].purchase_year.iloc[0] == "2011"


def test_17b_features_use_no_price_from_month_t_or_later():
    from housing_workbench.integrated import c_direction

    panel = _direction_panel()
    priced = [
        "price_per_m2",
        "ret_6m",
        "ret_12m",
        "jeonse_ratio",
        "trade_cnt",
        "bldg_age",
        "news_tone",
    ]
    panel[priced] = panel[priced].astype(float)
    for cut in ("2018-06", "2020-01", "2021-03"):
        changed = panel.copy()
        later = changed.month.ge(cut)
        changed.loc[later, priced] = (
            changed.loc[later, priced] * 1.7 + 3.0
        )  # alter month t and after
        for lag in c_direction.LAGS:
            a = c_direction.lag_features(c_direction.build_frame(panel), lag)
            b = c_direction.lag_features(c_direction.build_frame(changed), lag)
            rows = a.month.eq(cut)
            assert rows.sum() == 25
            pd.testing.assert_frame_equal(
                a.loc[rows, c_direction.LAGGED].reset_index(drop=True),
                b.loc[rows, c_direction.LAGGED].reset_index(drop=True),
            )
    # Without the lag (step 17) the same check fails: month-t prices enter the features.
    a = c_direction.build_frame(panel)
    b = c_direction.build_frame(changed)
    rows = a.month.eq("2021-03")
    assert not np.allclose(a.loc[rows, "past1"], b.loc[rows, "past1"])


def test_17b_shift_is_within_district_and_by_calendar_month():
    from housing_workbench.integrated import c_direction

    frame = c_direction.build_frame(_direction_panel())
    lagged = c_direction.lag_features(frame, 2)
    gu = frame.gu_code.eq("11140")
    assert lagged.loc[gu, "price_per_m2"].iloc[2] == frame.loc[gu, "price_per_m2"].iloc[0]
    assert (
        lagged.loc[gu, "price_per_m2"].iloc[:2].isna().all()
    )  # never borrowed from another district
    assert (lagged.base_rate == frame.base_rate).all()  # rate variables are not lagged
    with pytest.raises(ValueError):
        c_direction.lag_features(frame.drop(index=frame.index[5]), 1)


def test_17b_run_reports_both_lags_and_flipped_trend():
    from housing_workbench.integrated import c_direction

    result, files = c_direction.run(_direction_panel(), lagged=True)
    scores = files["direction_scores.csv"]
    assert set(scores.lag) == {1, 2} and "momentum_flip" in set(scores.model)
    assert "note" not in scores.columns
    assert result["status"].startswith("정정한 결과")


def test_h1_bootstrap_skips_draws_with_an_empty_group():
    high = np.array([1.0] * 30 + [np.nan] * 30)
    low = np.array([np.nan] * 30 + [0.0] * 30)
    boot, skipped = b_groups.paired_month_bootstrap(high, low, 24)
    assert skipped > 0 and len(boot) + skipped == b_groups.DRAWS
    assert np.isfinite(boot).all() and np.allclose(boot, 1.0)


def test_oos_verdict_reading_carries_holm_p():
    from housing_workbench.integrated import c_oos

    row = {"verdict": "나빠졌다", "dm_p_holm": 0.44, "n_eval": 34}
    text = c_oos.verdict_reading(row)
    assert text != "나빠졌다" and "부트스트랩 구간만" in text and "0.44" in text and "34" in text
    assert c_oos.verdict_reading({**row, "verdict": "구분 불가"}).startswith(
        "구분 불가 (Holm DM p 0.44"
    )


def test_readme_reports_minimum_districts_over_all_lags():
    from housing_workbench.integrated import readme

    by_k = [
        {"window": "2020", "k": k, "min_districts": m} for k, m in ((1, 1), (2, 3), (4, 3), (7, 1))
    ]
    by_k += [{"window": "2014", "k": 4, "min_districts": 2.0}]
    text = readme.min_districts_sentence(by_k)
    assert "2020 창 1개(k = 1, 7; k = 4에서는 3개)" in text
    assert "2014 창 2개(k = 4; k = 4에서는 2개)" in text


def test_direction_rows_carry_lag2_and_notes_without_reference_path():
    from housing_workbench.integrated import compare

    if not (compare.REFERENCE_OUT / "ds_supplement/boost_compare.csv").exists():
        pytest.skip("reference tables not available")
    scores = []
    for lag in (1, 2):
        for h in (1, 3, 6, 12):
            for model in ("majority", "logit_B1", "forest_B1"):
                if model == "majority":
                    scores.append({"lag": lag, "h": h, "model": model})
                    continue
                good = lag == 1 and model == "forest_B1"
                scores.append({"lag": lag, "h": h, "model": model, "delta_vs_majority": 0.03,
                               "lo": 0.01 if good else -0.01, "hi": 0.05,
                               "reading": "다수 기준보다 나음" if good else "구분 불가"})  # fmt: skip
    h1 = {"difference_a_minus_b": 1.0, "bootstrap_ci_95": [-1.0, 3.0],
          "buy_months": ["2011-07", "2024-10"], "row_level": {"difference": 9.0, "ci_95_normal": [8.0, 10.0]}}  # fmt: skip
    _, panel = _synthetic_market()
    r14, _, state = prices.run(_synthetic_market()[0], panel)
    r16, _ = c_events.run(state["series"], state["origins"], c_events.monthly_tone(panel))
    result, table, text = compare.build(
        {"H1": h1, "H2": h1}, r16, {"17b_c_direction_lagged": {"scores": scores}}
    )
    rows = table[table.topic.eq(compare.DIRECTION_TOPIC)]
    assert len(rows) == 8 and rows.ours_lag2_verdict.notna().all()
    assert rows.ours_verdict.eq("구분 불가").sum() == 4  # logistic at lag 1
    notes = result["direction_notes"]
    assert notes[0].count("1개월 '다수 기준보다 나음' → 2개월 '구분 불가'") == 4
    assert (
        "모형 2개 × 기간 4개 × 지연 2개 = 16개" in notes[1]
        and "다중 비교 보정을 하지 않았" in notes[1]
    )
    assert "우리, 2개월 지연 [구간] 판정" in text and notes[0] in text
    import json

    dumped = json.dumps(result, ensure_ascii=False)
    assert ".worktrees" not in dumped and "mskim" not in dumped and "team_c" not in dumped
    assert result["reference_tables"][0].startswith("poc/out/")
