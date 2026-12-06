import json

import pandas as pd
import pytest

from housing_workbench.panel import build_panel, read_snapshots


def test_pre_completion_contract_keeps_price_without_negative_building_age():
    panel, quality = build_panel(
        [record(buildYear="2021")] * 5,
        [record("rent", buildYear="2021")] * 5,
        rate_frame(),
        gu_codes=["11680"],
        start="2020-01",
        end="2020-01",
    )
    assert panel.iloc[0].price_per_m2 == 1000
    assert panel.iloc[0].jeonse_ratio == 0.5
    assert pd.isna(panel.iloc[0].bldg_age)
    assert quality["sale"]["bldg_age_unavailable"] == 5


def record(kind="sale", **overrides):
    result = {
        "sggCd": "11680",
        "dealYear": "2020",
        "dealMonth": "1",
        "dealDay": "5",
        "excluUseAr": "80",
        "buildYear": "2000",
    }
    if kind == "sale":
        result.update(dealAmount="80,000", dealingGbn="중개거래", cdealType="", cdealDay="")
    else:
        result.update(deposit="40,000", monthlyRent="0")
    return {**result, **overrides}


def rate_frame():
    return pd.DataFrame({"month": ["2020-01", "2020-02"], "base_rate": [1.25, 1.25]})


def test_same_area_cohort_median_price_and_jeonse_ratio():
    sales = [record(dealAmount=str(p)) for p in [64000, 72000, 80000, 88000, 96000]]
    sales += [record(cdealType="O"), record(dealingGbn="직거래"), record(excluUseAr="120")]
    rents = [record("rent") for _ in range(5)] + [record("rent", monthlyRent="50")]
    panel, quality = build_panel(
        sales,
        rents,
        rate_frame(),
        gu_codes=["11680"],
        start="2020-01",
        end="2020-02",
        sale_coverage={("11680", "2020-01"), ("11680", "2020-02")},
        rent_coverage={("11680", "2020-01")},
    )
    january, february = panel.iloc[0], panel.iloc[1]
    assert january.price_per_m2 == 1000  # median 80,000만원 / 80㎡
    assert january.jeonse_ratio == 0.5
    assert january.bldg_age == 20
    assert january.trade_cnt == 5
    assert february.trade_cnt == 0  # verified query with no records
    assert pd.isna(february.jeonse_cnt)  # not queried, not a false zero
    assert pd.isna(february.price_per_m2) and february.missing_price
    assert pd.isna(january.news_count)
    assert quality["sale"]["canceled"] == quality["sale"]["direct"] == 1
    assert quality["rent"]["monthly_rent"] == 1


def test_low_trade_month_is_not_interpolated_with_future_price():
    sales = [record()] * 4 + [record(dealMonth="2", dealAmount="96,000")] * 5
    panel, _ = build_panel(
        sales, [], rate_frame(), gu_codes=["11680"], start="2020-01", end="2020-02"
    )
    assert pd.isna(panel.iloc[0].price_per_m2)
    assert panel.iloc[1].price_per_m2 == 1200
    assert pd.isna(panel.iloc[0].jeonse_ratio)


def test_monthly_grid_lag_and_future_targets_are_separate():
    sales = [
        record(
            dealYear=str(2020 + t // 12),
            dealMonth=str(t % 12 + 1),
            dealAmount=str((1000 + 10 * t) * 80),
        )
        for t in range(25)
    ]
    panel, _ = build_panel(
        sales, [], rate_frame(), gu_codes=["11680"], start="2020-01", end="2022-01", min_trades=1
    )
    assert panel.iloc[0].target_ret_24m == pytest.approx(24)
    assert panel.iloc[6].ret_6m == pytest.approx(6)
    assert pd.isna(panel.iloc[-1].target_ret_24m)
    changed = [*sales[:-1], record(dealYear="2022", dealMonth="1", dealAmount="160000")]
    updated, _ = build_panel(
        changed, [], rate_frame(), gu_codes=["11680"], start="2020-01", end="2022-01", min_trades=1
    )
    pd.testing.assert_series_equal(panel.iloc[:24].ret_6m, updated.iloc[:24].ret_6m)
    assert panel.iloc[0].target_ret_24m != updated.iloc[0].target_ret_24m


@pytest.mark.parametrize(
    "overrides",
    [
        {"excluUseAr": "0"},
        {"dealAmount": "NaN"},
        {"dealMonth": "13"},
        {"sggCd": "99999"},
        {"cdealType": "unknown"},
    ],
)
def test_unrecognized_raw_fields_rejected(overrides):
    with pytest.raises(ValueError):
        build_panel(
            [record(**overrides)],
            [],
            rate_frame(),
            gu_codes=["11680"],
            start="2020-01",
            end="2020-02",
        )


def test_snapshot_repeated_download_is_not_counted_as_new_transactions(tmp_path):
    payload = {
        "source": "molit-sale",
        "is_demo": False,
        "row_count": 1,
        "collected_at": "2026-11-26T00:00:00Z",
        "query": {"gu_code": "11680", "contract_month": "202001"},
        "rows": [record()],
    }
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    for file in (a, b):
        file.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="둘 이상"):
        read_snapshots([a, b], "molit-sale")


def test_transaction_must_match_snapshot_query():
    row = record(_query={"gu_code": "11110", "contract_month": "202001"})
    with pytest.raises(ValueError, match="조회 조건"):
        build_panel([row], [], rate_frame(), gu_codes=["11680"], start="2020-01", end="2020-01")
