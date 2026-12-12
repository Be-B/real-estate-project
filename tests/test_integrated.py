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
    }
    r15 = {"H1": h1, "H2": {**h1, "difference_a_minus_b": -2.0}}
    r19, table, text = compare.build(r15, r16)
    b = table[table.topic.eq("팀원B 집단 비교")]
    assert len(b) == 4 and b.ours_verdict.eq("0 포함").all()
    assert b.teammate_verdict.tolist() == ["0을 벗어남", "0 포함", "0을 벗어남", "0 포함"]
    assert text.startswith("# 19 나란히 보기")


def test_zero_reading():
    from housing_workbench.integrated.compare import zero_reading

    assert zero_reading([-1, 2]) == "0 포함"
    assert zero_reading([0.5, 2]) == "0을 벗어남"
    assert zero_reading(None) == "구간 없음"
