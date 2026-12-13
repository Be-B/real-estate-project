"""Recompute the RQ1 main result from the committed district x month panel.

    uv run --no-project --python 3.12 --with pandas python analysis/rq1/reproduce.py

Reads ``results/data/panel_gu_month.csv`` (aggregate panel of the proposal-replication analysis) and
follows stage 06 (``projects/integrated-term-project/src/housing_workbench/news_inference.py``,
``news_direction_test``): Seoul monthly mean of the 24-month-ahead price change and of the news tone,
origins 2014-01 to 2024-10 (data as of 2026-11, horizon 24, reporting lag 1), optimistic months
(tone > 0) versus pessimistic months (tone < 0), Welch test, Cohen's d, and the 24-month moving-block
bootstrap with seed 42. Only pandas and numpy are used; the t distribution is computed here.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
PANEL = REPO / "results/data/panel_gu_month.csv"
HORIZON, LAG, AS_OF, SEED = 24, 1, "2026-11", 42


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the regularised incomplete beta function (Numerical Recipes)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(1.0 + aa / c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(1.0 + aa / c) > 1e-300 else 1e-300
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-15:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1 - x) / b


def t_two_sided_p(t: float, df: float) -> float:
    return _betainc(df / 2, 0.5, df / (df + t * t))


def monthly_series(panel: pd.DataFrame) -> pd.DataFrame:
    panel = panel.copy()
    panel["month"] = panel["month"].astype(str)
    prices = panel.set_index(["gu_code", "month"])["price_per_m2"]
    later = (pd.PeriodIndex(panel["month"], freq="M") + HORIZON).astype(str)
    future = prices.reindex(pd.MultiIndex.from_arrays([panel["gu_code"], later])).to_numpy()
    panel["target"] = 100 * (future / panel["price_per_m2"] - 1)
    last = min(pd.Period(AS_OF, freq="M") - HORIZON - LAG, pd.Period(panel["month"].max(), freq="M"))
    grid = pd.period_range(panel["month"].min(), last, freq="M").astype(str)
    frame = panel.loc[panel["month"].le(str(last))]
    monthly = frame.groupby("month").agg(target=("target", "mean"), tone=("news_tone", "mean"))
    return monthly.reindex(grid)


def rq1(monthly: pd.DataFrame) -> dict:
    valid = monthly["target"].notna() & monthly["tone"].notna()
    pos = monthly.loc[valid & monthly["tone"].gt(0), "target"].to_numpy(float)
    neg = monthly.loc[valid & monthly["tone"].lt(0), "target"].to_numpy(float)
    diff = float(pos.mean() - neg.mean())
    v1, v2 = pos.var(ddof=1), neg.var(ddof=1)
    se2 = v1 / len(pos) + v2 / len(neg)
    df = se2**2 / ((v1 / len(pos)) ** 2 / (len(pos) - 1) + (v2 / len(neg)) ** 2 / (len(neg) - 1))
    welch_p = t_two_sided_p(diff / math.sqrt(se2), df)
    pooled = math.sqrt(((len(pos) - 1) * v1 + (len(neg) - 1) * v2) / (len(pos) + len(neg) - 2))
    longest = run = 0
    for observed in valid:
        run = run + 1 if observed else 0
        longest = max(longest, run)
    blocks = longest // HORIZON
    rng = np.random.default_rng(SEED)
    target, tone = monthly["target"].to_numpy(float), monthly["tone"].to_numpy(float)
    draws = []
    for _ in range(2000):
        starts = rng.integers(0, len(monthly) - HORIZON + 1, size=math.ceil(len(monthly) / HORIZON))
        idx = np.concatenate([np.arange(s, s + HORIZON) for s in starts])[: len(monthly)]
        yt, xt = target[idx], tone[idx]
        high = yt[np.isfinite(yt) & np.isfinite(xt) & (xt > 0)]
        low = yt[np.isfinite(yt) & np.isfinite(xt) & (xt < 0)]
        if min(len(high), len(low)) >= 3:
            draws.append(float(high.mean() - low.mean()))
    lo, hi = (float(v) for v in np.quantile(draws, [0.025, 0.975]))
    return {
        "available_months": int(valid.sum()),
        "positive_months": len(pos),
        "negative_months": len(neg),
        "positive_mean_pct": float(pos.mean()),
        "negative_mean_pct": float(neg.mean()),
        "difference_pp": diff,
        "welch_p_naive": welch_p,
        "cohens_d": diff / pooled,
        "effective_nonoverlap_blocks": blocks,
        "block_ci_95": [lo, hi],
    }


def main() -> int:
    result = rq1(monthly_series(pd.read_csv(PANEL, dtype={"gu_code": str})))
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
