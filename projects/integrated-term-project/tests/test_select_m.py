"""보충 9 추가 2: 방향·사건연구 분석 스크립트용 입력 어댑터(형식, 미래 정보 없음, 결정성)와 부분 실행기."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from housing_workbench.select_m import adapters, gu24

# Team repo: the direction/event-study analysis is projects/mskim-ongoing next to this project,
# else the folder named in SELECT_M_DIR (same variable as tests/test_select.py).
M_DIR = adapters.DEFAULT_M_DIR or (
    Path(os.environ["SELECT_M_DIR"]) if os.environ.get("SELECT_M_DIR") else None
)
NO_M_DIR = (
    "projects/mskim-ongoing 이 이웃 폴더로 없고 SELECT_M_DIR도 없습니다(팀 저장소 밖 체크아웃)"
)


def _sale(gu="11680", ym="2015-03", day=5, amount="80,000", area="84.97", build="2005", **extra):
    year, month = ym.split("-")
    row = {
        "sggCd": gu,
        "umdNm": "개포동",
        "jibun": "12",
        "aptNm": "A",
        "excluUseAr": area,
        "dealYear": year,
        "dealMonth": str(int(month)),
        "dealDay": str(day),
        "dealAmount": amount,
        "floor": "3",
        "buildYear": build,
        "cdealType": "",
        "cdealDay": "",
        "dealingGbn": "중개거래",
    }
    row.update(extra)
    return row


def _rent(gu="11680", ym="2015-03", deposit="40,000", monthly="0", area="84.97"):
    year, month = ym.split("-")
    return {
        "sggCd": gu,
        "dealYear": year,
        "dealMonth": str(int(month)),
        "deposit": deposit,
        "monthlyRent": monthly,
        "excluUseAr": area,
    }


def test_trades_clean_format_and_rules():
    rows = [
        _sale(),
        _sale(),  # same key -> duplicate
        _sale(day=6, cdealType="O"),  # cancelled
        _sale(day=7, cdealDay="26.01.02"),  # cancelled by date
        _sale(day=8, dealingGbn="직거래"),  # direct sale
        _sale(day=9, amount=""),  # missing price
        _sale(ym="2026-10", day=1),  # after LAST_FULL
        _sale(day=10, amount="60,000", area="59.9", build=""),  # missing build year
        _sale(gu="11110", day=11, amount="50,000", area="50", build="2020"),
    ]
    out, counts = adapters.trades_clean(rows)
    assert list(out.columns) == ["gu", "ym", "ppm2", "age"]
    assert out.ppm2.dtype == "float64" and out.age.dtype == "float64"
    assert len(out) == 3
    assert counts["duplicate"] == 1 and counts["canceled"] == 2 and counts["direct"] == 1
    assert counts["after_last_full"] == 1 and counts["kept"] == 3
    assert out.gu.tolist() == ["강남구", "강남구", "종로구"]
    assert out.ym.eq("2015-03").all()
    assert out.ppm2.tolist() == pytest.approx([80000 / 84.97, 60000 / 59.9, 1000.0])
    assert out.age.iloc[0] == 10 and np.isnan(out.age.iloc[1]) and out.age.iloc[2] == -5


def test_trades_clean_duplicate_of_cancelled_row_is_dropped_like_original():
    # 04_build_panel.py:23: dup = duplicated(key, keep='first') & ~cancel
    out, counts = adapters.trades_clean([_sale(cdealType="O"), _sale()])
    assert len(out) == 0 and counts["duplicate"] == 1


def test_trades_clean_rejects_unknown_codes():
    with pytest.raises(ValueError):
        adapters.trades_clean([_sale(cdealType="?")])
    with pytest.raises(ValueError):
        adapters.trades_clean([_sale(gu="26110")])


def test_trades_clean_no_look_ahead_and_deterministic():
    early = [_sale(ym="2015-03", day=d, amount=f"{70000 + d * 100:,}") for d in range(1, 9)]
    late = [_sale(ym="2015-04", day=d, amount=f"{90000 + d:,}") for d in range(1, 9)]
    alone, _ = adapters.trades_clean(early)
    both, _ = adapters.trades_clean(early + late)
    pd.testing.assert_frame_equal(both[both.ym.le("2015-03")].reset_index(drop=True), alone)
    again, _ = adapters.trades_clean(early + late)
    pd.testing.assert_frame_equal(both, again)


def test_jeonse_format_rules_and_range():
    rows = [
        _rent(deposit="40,000"),
        _rent(deposit="50,000"),
        _rent(deposit="10,000", monthly="100"),  # monthly rent -> not jeonse
        _rent(deposit="0"),
        _rent(ym="2012-12"),  # before 2013-01
        _rent(ym="2026-10"),  # after 2026-09
    ]
    out = adapters.jeonse_gu_month(rows)
    assert list(out.columns) == ["gu", "ym", "rent_total", "jeonse_n", "jeonse_ppm"]
    assert out.jeonse_ppm.dtype == "float64"
    assert len(out) == 1
    row = out.iloc[0]
    assert (row.gu, row.ym, row.rent_total, row.jeonse_n) == ("강남구", "2015-03", 4, 2)
    assert row.jeonse_ppm == pytest.approx(45000 / 84.97)


def test_jeonse_no_look_ahead_and_order_invariant():
    early = [_rent(deposit=f"{30000 + i * 1000:,}") for i in range(7)]
    late = [_rent(ym="2015-04", deposit=f"{60000 + i:,}") for i in range(7)]
    alone = adapters.jeonse_gu_month(early)
    both = adapters.jeonse_gu_month(late + early)
    pd.testing.assert_frame_equal(both[both.ym.eq("2015-03")].reset_index(drop=True), alone)
    shuffled = adapters.jeonse_gu_month(list(reversed(early + late)))
    pd.testing.assert_frame_equal(shuffled, both)


def test_base_rate_monthly():
    payload = {
        "source": "ecos-base-rate",
        "is_demo": False,
        "rows": [
            {"month": "2020-02", "base_rate": 1.25, "unit": "연%"},
            {"month": "2020-03", "base_rate": 0.75, "unit": "연%"},
        ],
    }
    out = adapters.base_rate_monthly(payload)
    assert list(out.columns) == ["ym", "base_rate"]
    assert out.base_rate.tolist() == [1.25, 0.75]
    gap = {
        **payload,
        "rows": [payload["rows"][0], {"month": "2020-05", "base_rate": 0.5, "unit": "연%"}],
    }
    with pytest.raises(ValueError):
        adapters.base_rate_monthly(gap)


def _rule_monthly():
    return pd.DataFrame(
        {
            "ym": ["2013-12", "2014-01", "2014-02", "2014-03"],
            "up": [1, 3, 0, 0],
            "down": [0, 1, 0, 2],
            "flat": [0, 0, 0, 2],
            "n": [10, 20, 5, 0],
            "tone_index": [1.0, 0.5, np.nan, -0.5],
            "rule_n_directional": [1, 4, 0, 4],
        }
    )


def test_city_news_monthly_format_and_rowwise():
    out = adapters.city_news_monthly(_rule_monthly())
    assert list(out.columns) == ["ym", "n", "up", "down", "flat", "tone_index", "tone_coverage"]
    assert out.ym.tolist() == ["2014-01", "2014-02", "2014-03"]
    assert out.tone_coverage.iloc[0] == pytest.approx(0.2)
    assert out.tone_coverage.iloc[1] == 0 and np.isnan(out.tone_coverage.iloc[2])
    # each month uses only its own row: dropping a later month leaves earlier months unchanged
    shorter = adapters.city_news_monthly(_rule_monthly().iloc[:3])
    pd.testing.assert_frame_equal(shorter, out.iloc[:2])


def test_city_news_monthly_rejects_inconsistent_index():
    bad = _rule_monthly()
    bad.loc[1, "tone_index"] = 0.4
    with pytest.raises(ValueError):
        adapters.city_news_monthly(bad)


def test_city_news_from_committed_rule_monthly():
    if M_DIR is None:
        pytest.skip(NO_M_DIR)
    out = adapters.city_news_monthly(pd.read_csv(adapters.rule_monthly_path(M_DIR)))
    assert (out.ym.iloc[0], out.ym.iloc[-1], len(out)) == ("2014-01", "2026-11", 155)


def test_district_placeholder_has_no_values():
    out = adapters.district_placeholder(["2014-01", "2014-02"])
    assert len(out) == 50 and out.gu.nunique() == 25 and not out.duplicated(["ym", "gu"]).any()
    assert out.use_city.all()
    assert out[adapters.PLACEHOLDER_COLUMNS].isna().all().all()


def test_copy_script_is_byte_identical(tmp_path):
    source = tmp_path / "orig" / "14_gu24.py"
    source.parent.mkdir()
    source.write_bytes(b"print('x')\n")
    copy = adapters.copy_script(source, tmp_path / "work")
    assert copy == tmp_path / "work" / "src" / "14_gu24.py"
    assert copy.read_bytes() == source.read_bytes()


def _synthetic_inputs(work):
    rng = np.random.default_rng(0)
    months = pd.period_range("2011-01", "2026-09", freq="M").astype(str)
    gus = adapters.DISTRICT_ORDER
    level = {gu: 1000 + 60 * i for i, gu in enumerate(gus)}
    trades, jeonse = [], []
    for gu in gus:
        for t, ym in enumerate(months):
            price = level[gu] * (1 + 0.004 * t + 0.1 * np.sin(t / 9 + len(gu)))
            for _ in range(6):
                trades.append((gu, ym, price * rng.uniform(0.9, 1.1), rng.integers(0, 40)))
            if ym >= "2013-01":
                jeonse.append((gu, ym, 6, 6, price * rng.uniform(0.5, 0.7)))
    proc = work / "data/proc"
    news = work / "out/seoul_news"
    proc.mkdir(parents=True)
    news.mkdir(parents=True)
    pd.DataFrame(trades, columns=["gu", "ym", "ppm2", "age"]).to_parquet(
        proc / "trades_clean.parquet"
    )
    pd.DataFrame(jeonse, columns=["gu", "ym", "rent_total", "jeonse_n", "jeonse_ppm"]).to_csv(
        proc / "jeonse_gu_month.csv", index=False
    )
    rate = pd.DataFrame(
        {"ym": months, "base_rate": np.round(2 + np.sin(np.arange(len(months)) / 20), 2)}
    )
    rate.to_csv(proc / "base_rate_monthly.csv", index=False)
    news_months = pd.period_range("2014-01", "2026-11", freq="M").astype(str)
    up = rng.integers(0, 10, len(news_months))
    down = rng.integers(0, 10, len(news_months))
    rule = pd.DataFrame({"ym": news_months, "up": up, "down": down, "flat": 1, "n": 30})
    rule["rule_n_directional"] = rule.up + rule.down + rule.flat
    rule["tone_index"] = (rule.up - rule.down) / rule.rule_n_directional
    adapters.city_news_monthly(rule).to_csv(news / "monthly.csv", index=False)
    adapters.district_placeholder(list(news_months)).to_csv(
        news / "district_monthly.csv", index=False
    )


def test_partial_run_on_synthetic_inputs(tmp_path):
    if M_DIR is None:
        pytest.skip(NO_M_DIR)
    script = adapters.script_path(M_DIR)
    work = tmp_path / "poc"
    _synthetic_inputs(work)
    module = gu24.load_module(adapters.copy_script(script, work))
    assert module.OUT == work / "out/gu24"
    run = gu24.run_partial(module)
    assert run["n_test"] == 33 * 25 and run["test_months"][2] == 33
    files = {p.name for p in module.OUT.iterdir()}
    assert {"rq1.csv", "rq3_interaction.csv", "decision.csv", "panel.parquet", "cv.csv"} <= files
    assert not {"rq2_block_ci.csv", "permutation.csv", "backtest.png"} & files
    decision = pd.read_csv(module.OUT / "decision.csv")
    assert set(decision.strategy) == {"전세가율규칙", "항상전세", "항상매수", "정형"}
    assert sorted(decision.equity.unique()) == [0.2, 0.3, 0.5]
    panel = pd.read_parquet(module.OUT / "panel.parquet")
    assert not set(gu24.PLACEHOLDER_PANEL_COLUMNS_DROPPED) & set(panel.columns)


def test_sibling_project_walks_up_to_projects_folder(tmp_path):
    from housing_workbench.select.common import sibling_project

    here = tmp_path / "repo/projects/integrated-term-project/src/housing_workbench/select_m/x.py"
    here.parent.mkdir(parents=True)
    here.touch()
    assert sibling_project("mskim-ongoing", here) is None
    (tmp_path / "repo/projects/mskim-ongoing").mkdir()
    assert (
        sibling_project("mskim-ongoing", here)
        == (tmp_path / "repo/projects/mskim-ongoing").resolve()
    )


def test_cli_refuses_a_folder_without_the_script(tmp_path):
    from housing_workbench.select_m.__main__ import main

    with pytest.raises(SystemExit):
        main(["--m-dir", str(tmp_path)])
