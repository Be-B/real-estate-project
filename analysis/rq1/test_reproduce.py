"""analysis/rq1/reproduce.py recomputes the RQ1 main result from the committed panel; it must match the
values in results/selected.csv (read from stage 06's result file) to within rounding of the panel CSV."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("rq1_reproduce", REPO / "analysis/rq1/reproduce.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_rq1_matches_selected_table():
    module = _load()
    got = module.rq1(module.monthly_series(pd.read_csv(module.PANEL, dtype={"gu_code": str})))
    table = pd.read_csv(REPO / "results/selected.csv")
    rows = table[table.source.eq("results/source/integrated-term-project/proposal-run-v1/06_rq1/result.json")]

    def row(key):
        hit = rows[rows.key_estimate.eq(key)]
        assert len(hit) == 1, key
        return hit.iloc[0]

    close = lambda a, b: math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-8)  # noqa: E731
    assert close(got["positive_mean_pct"], row("json:positive_mean_pct").estimate)
    assert got["positive_months"] == row("json:positive_mean_pct").n
    assert close(got["negative_mean_pct"], row("json:negative_mean_pct").estimate)
    assert got["negative_months"] == row("json:negative_mean_pct").n
    diff = row("json:difference_pp")
    assert close(got["difference_pp"], diff.estimate)
    assert close(got["block_ci_95"][0], diff.lo) and close(got["block_ci_95"][1], diff.hi)
    assert close(got["welch_p_naive"], row("json:welch_p_naive").estimate)
    assert close(got["cohens_d"], row("json:cohens_d").estimate)
    assert got["effective_nonoverlap_blocks"] == row("json:effective_nonoverlap_blocks").estimate
