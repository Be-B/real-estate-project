from datetime import date

import numpy as np
import pandas as pd
import pytest

from housing_workbench import study_v2_robustness as rb
from housing_workbench.districts import DISTRICTS


def test_survey_reference_is_monday_of_week_with_15th():
    assert rb.survey_reference("2026-11") == date(2026, 11, 9)  # 15th is a Sunday
    assert rb.survey_reference("2026-10") == date(2026, 10, 12)  # 15th is a Thursday
    assert rb.survey_reference("2026-06") == date(2026, 6, 15)  # 15th is a Monday
    assert rb.survey_reference("2026-11").weekday() == 0


def _weekly(weeks, values):
    rows = []
    for week, value in zip(weeks, values, strict=True):
        for code in DISTRICTS:
            rows.append(
                {"week": week, "region": DISTRICTS[code], "level": "gu", "gu_code": code,
                 "apt_sale_index": value}
            )  # fmt: skip
    return pd.DataFrame(rows)


def test_post_survey_returns_uses_released_weeks_only():
    weeks = ["2026-10-05", "2026-10-12", "2026-10-19", "2026-10-26", "2026-11-02"]
    kb = _weekly(weeks, [100, 101, 102, 104, 110])
    out = rb.post_survey_returns(kb, ["2026-10"]).iloc[0]
    # reference = 10-12; 10-26 is released by 10-30 (<= 10-31 − 4 days = 10-27)
    assert out.ref_week == "2026-10-12" and out.end_week == "2026-10-26"
    assert out.post_survey_ret == pytest.approx(100 * np.log(104 / 101))
    assert bool(out.ref_exact)
    # a week dated 2026-11-30 (released in December) must not count for November
    weeks = ["2026-11-09", "2026-11-16", "2026-11-23", "2026-11-30"]
    kb = _weekly(weeks, [100, 101, 102, 200])
    nov = rb.post_survey_returns(kb, ["2026-11"]).iloc[0]
    assert nov.end_week == "2026-11-23"


def test_post_survey_returns_falls_back_to_previous_week_when_reference_missing():
    weeks = ["2026-10-05", "2026-10-19", "2026-10-26"]  # 10-12 holiday week missing
    out = rb.post_survey_returns(_weekly(weeks, [100, 102, 103]), ["2026-10"]).iloc[0]
    assert out.ref_week == "2026-10-05" and not out.ref_exact


def test_before_survey_filter():
    scope = pd.DataFrame(
        {"month": ["2026-11"] * 3, "published_at": ["2026-11-08", "2026-11-09", "2026-11-20"]}
    )
    assert rb.before_survey(scope).tolist() == [True, False, False]


@pytest.mark.parametrize(
    "title, expected",
    [
        ("서울 아파트값 0.05% 상승…강남 상승폭 확대", True),
        ("강남 집값 3% 올라", True),
        ("KB 주간 시황, 매수심리 위축", True),
        ("서울 아파트 매매가격지수 3주 연속 하락", True),
        ("전세가율 상승률 둔화", True),
        ("거래량 12%↓", True),
        ("집값 더 오른다는 전망 우세", False),
        ("재건축 규제 완화 기대감에 매수 문의 늘어", False),
        ("금리 인하에 부동산 시장 반등 기대", False),
    ],
)
def test_price_report_pattern(title, expected):
    assert bool(rb.price_report(pd.Series([title])).iloc[0]) is expected


def test_groups_nest_and_placebo_columns_are_the_added_block():
    for _, b, a in rb.CHECKS:
        assert set(rb.GROUPS[a]) < set(rb.GROUPS[b])
        assert set(rb.GROUPS[b]) - set(rb.GROUPS[a]) == set(rb.ADDED[b])


def test_run_and_analyze_on_synthetic_table():
    from test_study_v2 import synthetic_inputs

    from housing_workbench import study_v2

    kb, panel, news = synthetic_inputs()
    base = study_v2.build_table(
        kb, panel.loc[panel.month >= "2014-01"], news, panel.loc[panel.month < "2014-01"]
    )
    rng = np.random.default_rng(0)
    keys = base[["gu_code", "month"]].copy()
    post = keys.assign(post_survey_ret=rng.normal(size=len(keys)))
    extra = keys.copy()
    for column in [*rb.NEWS_R2, *rb.NEWS_R3]:
        extra[column] = rng.normal(size=len(keys))
    table = rb.build_table(base, post, extra)
    predictions, placebo = rb.run_predictions(table, seeds=(1, 2))
    rows = rb.analyze(predictions, placebo)
    assert len(rows) == len(rb.CHECKS) * len(rb.HORIZONS)
    assert all(row["placebo"]["shuffles"] == 2 for row in rows)
    h1 = [row for row in rows if row["horizon"] == 1]
    assert all(0 <= row["bh_q"] <= 1 for row in h1)
