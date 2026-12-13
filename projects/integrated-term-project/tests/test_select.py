"""Plan supplement 9 (select package): synthetic checks, and a check that selected.csv equals its sources."""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from housing_workbench.districts import DISTRICTS
from housing_workbench.select import b_own, clusters, rules_lagged, selected
from housing_workbench.select.common import ROOT, sibling_project

GUS = sorted(DISTRICTS)


def _panel(months=("2014-01", "2016-12")) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    rows = []
    for g, gu in enumerate(GUS[:3]):
        for i, m in enumerate(pd.period_range(*months, freq="M").astype(str)):
            rows.append({"gu_code": gu, "month": m, "price_per_m2": 100 * 1.01**i * (1 + 0.01 * g),
                         "jeonse_ratio": 0.6 + 0.1 * np.sin(i / 3 + g) + rng.normal(0, 0.01),
                         "base_rate": 1.5 + 0.25 * (i // 7 % 2)})  # fmt: skip
    return pd.DataFrame(rows)


def _frame(panel: pd.DataFrame) -> pd.DataFrame:
    from housing_workbench.proposal_run.rule_comparison import warning_signals

    f = panel[["gu_code", "month", "jeonse_ratio"]].merge(
        warning_signals(panel), on=["gu_code", "month"]
    )
    return f.assign(y_true=1.0)


def test_lag_zero_keeps_12b_signals_and_lag_one_shifts_price_signals_only():
    panel = _panel()
    frame = _frame(panel)
    same, lost = rules_lagged.lag_frame(frame, panel, 0)
    assert lost == 0
    pd.testing.assert_frame_equal(
        same.sort_values(["gu_code", "month"])[["jeonse_ratio", "w_jeonse", "w_rate", "w_surge", "warnings"]].reset_index(drop=True),
        frame.sort_values(["gu_code", "month"])[["jeonse_ratio", "w_jeonse", "w_rate", "w_surge", "warnings"]].reset_index(drop=True),
        check_dtype=False,
    )  # fmt: skip
    one, lost = rules_lagged.lag_frame(frame, panel, 1)
    assert lost == 3 and one.month.min() == "2014-02"  # first month of each district has no t - 1
    a = frame.set_index(["gu_code", "month"])
    b = one.set_index(["gu_code", "month"])
    key, prev = (GUS[1], "2015-06"), (GUS[1], "2015-05")
    assert b.loc[key, "jeonse_ratio"] == a.loc[prev, "jeonse_ratio"]
    assert (
        b.loc[key, "w_jeonse"] == a.loc[prev, "w_jeonse"]
        and b.loc[key, "w_surge"] == a.loc[prev, "w_surge"]
    )
    assert b.loc[key, "w_rate"] == a.loc[key, "w_rate"]  # the base rate is not shifted
    assert b.loc[key, "warnings"] == b.loc[key, ["w_jeonse", "w_rate", "w_surge"]].sum()


def test_reading_changes_lists_only_changed_cells():
    t = pd.DataFrame([
        {"lag": 0, "scope": "s", "cost": "C1", "rule": "R4", "reading": "0 포함"},
        {"lag": 1, "scope": "s", "cost": "C1", "rule": "R4", "reading": "0을 벗어남"},
        {"lag": 2, "scope": "s", "cost": "C1", "rule": "R4", "reading": "0 포함"},
        {"lag": 1, "scope": "s", "cost": "C1", "rule": "R0", "reading": None},
    ])  # fmt: skip
    changed = rules_lagged.reading_changes(t)
    assert changed == [{"lag": 1, "scope": "s", "cost": "C1", "rule": "R4",
                        "reading_12b": "0 포함", "reading_lagged": "0을 벗어남"}]  # fmt: skip


def test_own_cost_matches_notebook_formula():
    # 84 m2 at 700 만원/m2 = 58,800 -> 1.1; at 1000 -> 84,000 -> 2.2; at 1200 -> 100,800 -> 3.3
    got = b_own.own_cost([700, 1000, 1200], [2.0, 2.0, 2.0], [0.6, 0.6, 0.6])
    interest = 2 * (2.0 + 1.5) * 0.4
    assert np.allclose(got, [interest + 1.1 + 0.7, interest + 2.2 + 0.7, interest + 3.3 + 0.7])


def _b_folder(tmp_path: Path, start=201401, months=72) -> Path:
    rng = np.random.default_rng(1)
    rows = []
    for g, gu in enumerate(
        ["강남구", "서초구", "송파구", "강동구", "마포구", "노원구", "도봉구", "중구"]
    ):
        price = 100.0 * (1 + 0.5 * (g < 4))
        for i, m in enumerate(
            pd.period_range(str(start)[:4] + "-" + str(start)[4:], periods=months, freq="M")
        ):
            price *= 1 + rng.normal(0.004, 0.01)
            rate = 1.5 if i < 30 else 1.75
            rows.append({"구": gu, "계약년월": int(m.strftime("%Y%m")), "중위면적당가격": price, "거래건수": 50 + g,
                         "ret_24m": rng.normal(10, 5), "기준금리": rate, "금리변동_12m": None if i < 12 else (0.25 if 30 <= i < 42 else 0.0),
                         "중위면적당전세가": price * 0.6, "전세가율": 0.6 + rng.normal(0, 0.02)})  # fmt: skip
    (tmp_path / "data").mkdir(parents=True)
    (tmp_path / "outputs/loss_pattern").mkdir(parents=True)
    pd.DataFrame(rows).to_csv(tmp_path / b_own.DATA, index=False, encoding="utf-8-sig")
    pd.DataFrame({"구간": ["x"], "규칙": ["통념: 전세가율≥0.69"]}).to_csv(
        tmp_path / b_own.RULES_CSV, index=False
    )
    return tmp_path


def test_b_own_frame_lags_price_signals_and_reports_missing_2011_table(tmp_path):
    folder = _b_folder(tmp_path)
    assert b_own.threshold_from_outputs(folder) == 0.69
    d = b_own.load(folder)
    f0, i0 = b_own.frame(d, 0)
    f1, i1 = b_own.frame(d, 1)
    assert i0["first_month"] == "2014-07" and i1["first_month"] == "2014-08"
    row1 = f1[(f1.gu_code == "마포구") & (f1.month == "2015-03")].iloc[0]
    prev = d[(d["구"] == "마포구") & (d.month == "2015-02")].iloc[0]
    assert row1.jeonse_ratio == prev["전세가율"]  # signal from t - 1
    assert {"C1", "B_own", "warnings"} <= set(f1.columns)
    t = b_own.find_2011_table(folder)
    assert t["starting_2011"] == [] and t["status"].startswith("없음")
    old = _b_folder(tmp_path / "old", start=201101, months=30)
    assert b_own.find_2011_table(old)["starting_2011"][0]["first"] == 201101


def test_readme_values_follow_notebook_definitions(tmp_path):
    d = b_own.load(_b_folder(tmp_path))
    values = b_own.readme_values(d)
    h2, h3 = values["H2"], values["H3"]
    assert (
        h2["row_level_as_readme"]["cohens_d_notebook_sign"]
        == -h2["row_level_as_readme"]["cohens_d"]
    )
    assert (
        h2["month_level"]["months_by_regime"]["인상기"] == 12
    )  # months 30..41 of the synthetic rate path
    assert "목표 변수" in h3["clustering"]["target_information"]
    assert h3["month_level"]["block_months"] == 24 and h2["month_level"]["block_months"] == 12
    lo, hi = h3["row_level_as_readme"]["ci_95_normal"]
    assert math.isclose((lo + hi) / 2, h3["row_level_as_readme"]["difference"])


def test_hungarian_matching_ignores_label_numbers():
    a = {"1": 1, "2": 1, "3": 2, "4": 3, "5": 3}
    relabeled = {k: {1: 3, 2: 1, 3: 2}[v] for k, v in a.items()}
    m = clusters.matched_difference(a, relabeled)
    assert m["districts_differing_after_matching"] == 0 and m["adjusted_rand_index"] == 1.0
    assert len(m["raw_label_differing"]) == 5
    moved = {**relabeled, "2": 1}
    m = clusters.matched_difference(a, moved)
    assert m["districts_differing_after_matching"] == 1 and m["differing_after_matching"] == ["2"]


def test_lookup_reads_json_paths_and_single_csv_rows(tmp_path):
    (tmp_path / "x.json").write_text(
        json.dumps({"a": {"b": [{"c": 1.5}, {"c": 2.5}]}}), encoding="utf-8"
    )
    pd.DataFrame({"k": [1, 2], "w": ["full", "full"], "v": [0.1, 0.2]}).to_csv(
        tmp_path / "y.csv", index=False
    )
    selected._cache.clear()
    roots = {"repo": tmp_path}
    assert selected.lookup(roots, "repo", "x.json", "json:a/b/1/c") == 2.5
    assert selected.lookup(roots, "repo", "y.csv", "csv:k=2;w=full|v") == 0.2
    with pytest.raises(KeyError):
        selected.lookup(roots, "repo", "y.csv", "csv:w=full|v")


def _independent_read(root: Path, source: str, key: str):
    """Re-read a value without the package's lookup (plain json / pandas)."""
    path = root / source
    kind, spec = key.split(":", 1)
    if kind == "json":
        value = json.loads(path.read_text(encoding="utf-8"))
        for token in spec.split("/"):
            if value is None:
                return None
            value = value[int(token)] if isinstance(value, list) else value[token]
        return value
    where, column = spec.rsplit("|", 1)
    data = pd.read_csv(path, encoding="utf-8-sig")
    for cond in where.split(";"):
        col, val = cond.split("=", 1)
        data = data[data[col].astype(str) == val]
    assert len(data) == 1
    return data[column].iloc[0]


def _same(a, b) -> bool:
    missing = lambda v: v is None or (isinstance(v, float) and math.isnan(v))  # noqa: E731
    if missing(a) or missing(b):
        return missing(a) and missing(b)
    if isinstance(b, int | float | np.number) and not isinstance(b, bool):
        return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12)
    return str(a) == str(b)


# Team repo: projects/apt-price-direction and projects/mskim-ongoing next to this project (else skipped).
B_DIR = sibling_project("apt-price-direction")
M_DIR = sibling_project("mskim-ongoing")
OUT = ROOT / "artifacts/select-v1"


def _roots():
    return {"repo": ROOT, "b": B_DIR, "m": M_DIR, "select": OUT}


@pytest.mark.skipif(not (ROOT / "artifacts/proposal-run-v1").exists() or B_DIR is None or M_DIR is None,
                    reason="source result files or sibling projects/ folders are not in this checkout")  # fmt: skip
def test_every_selected_value_equals_its_source():
    result, table, text = selected.build(_roots())
    assert len(table) > 100 and text.startswith("# 질문별 선정 결과")
    assert set(table.analysis) <= {"기획안 재현 분석", "매수 손해 패턴 분석", "방향·사건연구 분석"}
    roots = _roots()
    for r in table.itertuples():
        for col, key in (("estimate", r.key_estimate), ("lo", r.key_lo), ("hi", r.key_hi), ("n", r.key_n),
                         ("value_text", r.key_text)):  # fmt: skip
            if isinstance(key, str) and key:
                assert _same(getattr(r, col), _independent_read(roots[r.root], r.source, key)), (
                    r.quantity,
                    col,
                )
    written = OUT / "selected/selected.csv"
    if written.exists():  # the committed run's file, read back from disk
        disk = pd.read_csv(written)
        for r in disk.itertuples():
            for col in ("estimate", "lo", "hi", "n", "value_text"):
                key = getattr(r, f"key_{'text' if col == 'value_text' else col}")
                if isinstance(key, str) and key:
                    assert _same(
                        getattr(r, col), _independent_read(roots[r.root], r.source, key)
                    ), (r.quantity, col)
