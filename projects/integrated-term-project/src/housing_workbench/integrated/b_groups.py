"""15: the buy-loss pattern analysis's group comparisons H1 and H2 with month-level aggregation (보충 7·8).

H1: 24-month change after district-months whose jeonse ratio is at or above the full-period median
(high) versus below (low). H2: 12-month change by rate regime, from the 12-month base-rate change:
above +0.01 rising (인상기), below -0.01 falling (인하기), otherwise flat (동결기); main contrast
rising - flat as in that analysis's notebook. Buy months from 2011-07. Districts of the same month are averaged
into one value per group, then Welch's test and a moving-block bootstrap (block = horizon, 2,000
draws, seed 42), as in the re-run of the buy-loss pattern analysis (``_analysis.py``). Group rules are
that analysis's, unchanged.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

START = "2011-07"
DRAWS = 2000
SEED = 42
H1_HORIZON, H2_HORIZON = 24, 12
RISING, FLAT, FALLING = "인상기", "동결기", "인하기"
KEEP = "행 단위 검정의 유의성은 의존을 보정하면 유지된다"
DROP = "행 단위 검정의 유의성은 의존을 보정하면 유지되지 않는다"


def forward_change(panel: pd.DataFrame, horizon: int) -> pd.Series:
    """100 x (P[t+h] / P[t] - 1) for each district-month row (calendar months)."""
    price = panel.set_index(["gu_code", "month"]).price_per_m2
    later = (pd.PeriodIndex(panel.month, freq="M") + horizon).astype(str)
    future = price.reindex(pd.MultiIndex.from_arrays([panel.gu_code, later])).to_numpy()
    return pd.Series(100 * (future / panel.price_per_m2.to_numpy() - 1), index=panel.index)


def regime(rate_change: pd.Series) -> pd.Series:
    out = pd.Series(FLAT, index=rate_change.index, dtype=object)
    out[rate_change.gt(0.01)] = RISING
    out[rate_change.lt(-0.01)] = FALLING
    return out.where(rate_change.notna())


def h1_frame(panel: pd.DataFrame, start: str = START) -> tuple[pd.DataFrame, float]:
    """Rows with a 24-month change and a jeonse ratio; group by the full-period row median."""
    frame = panel.assign(ret=forward_change(panel, H1_HORIZON))
    frame = frame.loc[frame.month.ge(start)].dropna(subset=["ret", "jeonse_ratio"])
    median = float(frame.jeonse_ratio.median())
    return frame.assign(grp=np.where(frame.jeonse_ratio >= median, "high", "low")), median


def h2_frame(panel: pd.DataFrame, start: str = START) -> pd.DataFrame:
    frame = panel.assign(ret=forward_change(panel, H2_HORIZON), regime=regime(panel.rate_chg))
    return frame.loc[frame.month.ge(start)].dropna(subset=["ret", "regime"])


def moving_block_indices(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    """One draw of the re-run analysis's moving-block resample: ceil(n / block) blocks, truncated to n."""
    sel = rng.choice(np.arange(n - block + 1), size=math.ceil(n / block), replace=True)
    return np.concatenate([np.arange(s, s + block) for s in sel])[:n]


def paired_month_bootstrap(
    high: np.ndarray, low: np.ndarray, block: int
) -> tuple[list[float], int]:
    """H1: both group means of a month move together; NaN months dropped inside each draw.

    A draw in which either group has no month is skipped and counted (as in H2), so one empty draw
    cannot turn the whole interval into NaN.
    """
    rng = np.random.default_rng(SEED)
    out, skipped = [], 0
    for _ in range(DRAWS):
        idx = moving_block_indices(len(high), block, rng)
        h, lo = high[idx], low[idx]
        h, lo = h[~np.isnan(h)], lo[~np.isnan(lo)]
        if len(h) and len(lo):
            out.append(float(h.mean() - lo.mean()))
        else:
            skipped += 1
    return out, skipped


def labelled_month_bootstrap(values, labels, block: int, a: str, b: str) -> tuple[list[float], int]:
    """H2: months carry one regime; draws without either regime are skipped (counted)."""
    rng = np.random.default_rng(SEED)
    out, skipped = [], 0
    for _ in range(DRAWS):
        idx = moving_block_indices(len(values), block, rng)
        v, lab = values[idx], labels[idx]
        x, y = v[lab == a], v[lab == b]
        if len(x) and len(y):
            out.append(float(x.mean() - y.mean()))
        else:
            skipped += 1
    return out, skipped


def summarize(a: np.ndarray, b: np.ndarray, boot: list[float], block: int, total: int) -> dict:
    t, p = stats.ttest_ind(a, b, equal_var=False)
    lo, hi = (float(x) for x in np.quantile(boot, [0.025, 0.975]))
    return {
        "months_group_a": len(a),
        "months_group_b": len(b),
        "months_total": total,
        "nonoverlap_blocks_total": total // block,
        "block_months": block,
        "mean_a": float(a.mean()),
        "mean_b": float(b.mean()),
        "difference_a_minus_b": float(a.mean() - b.mean()),
        "welch_t": float(t),
        "welch_p": float(p),
        "bootstrap_ci_95": [lo, hi],
        "bootstrap_draws_used": len(boot),
        "ci_contains_zero": bool(lo <= 0 <= hi),
        "reading": DROP if lo <= 0 <= hi else KEEP,
    }


def row_level(a: pd.Series, b: pd.Series) -> dict:
    """The original row-level numbers (Welch, normal CI, Cohen's d with the two SDs)."""
    t, p = stats.ttest_ind(a, b, equal_var=False)
    diff = float(a.mean() - b.mean())
    se = math.sqrt(a.var() / len(a) + b.var() / len(b))
    return {"n_a": len(a), "n_b": len(b), "difference": diff, "ci_95_normal": [diff - 1.96 * se, diff + 1.96 * se],
            "welch_p": float(p), "cohens_d": diff / math.sqrt((a.std() ** 2 + b.std() ** 2) / 2)}  # fmt: skip


def h1(panel: pd.DataFrame, start: str = START) -> tuple[dict, pd.DataFrame]:
    frame, median = h1_frame(panel, start)
    mm = frame.groupby(["month", "grp"]).ret.mean().unstack().reindex(columns=["high", "low"])
    calendar = pd.period_range(mm.index.min(), mm.index.max(), freq="M")
    boot, skipped = paired_month_bootstrap(mm.high.to_numpy(), mm.low.to_numpy(), H1_HORIZON)
    result = summarize(
        mm.high.dropna().to_numpy(), mm.low.dropna().to_numpy(), boot, H1_HORIZON, len(mm)
    )
    result.update(
        groups="high = 전세가율 ≥ 전체 기간 행 중위값, low = 그 미만",
        median_jeonse_ratio=median,
        buy_months=[str(mm.index.min()), str(mm.index.max())],
        calendar_gaps=len(calendar) - len(mm),
        bootstrap_draws_skipped=skipped,
        row_level=row_level(frame.ret[frame.grp.eq("high")], frame.ret[frame.grp.eq("low")]),
    )
    monthly = mm.reset_index().rename(columns={"high": "mean_high", "low": "mean_low"})
    return result, monthly


def h2(panel: pd.DataFrame, start: str = START) -> tuple[dict, pd.DataFrame]:
    frame = h2_frame(panel, start)
    s = frame.groupby("month").agg(
        m=("ret", "mean"), reg=("regime", "first"), nreg=("regime", "nunique")
    )
    if not s.nreg.eq(1).all():
        raise ValueError("같은 달에 금리 국면이 둘 이상입니다.")
    values, labels = s.m.to_numpy(), s.reg.astype(str).to_numpy()
    boot, skipped = labelled_month_bootstrap(values, labels, H2_HORIZON, RISING, FLAT)
    result = summarize(
        values[labels == RISING], values[labels == FLAT], boot, H2_HORIZON, len(values)
    )
    calendar = pd.period_range(s.index.min(), s.index.max(), freq="M")
    result.update(
        groups="a = 인상기(12개월 기준금리 변화 > +0.01), b = 동결기(−0.01 ~ +0.01). 인하기(< −0.01)는 평균만 보고",
        buy_months=[str(s.index.min()), str(s.index.max())],
        calendar_gaps=len(calendar) - len(s),
        bootstrap_draws_skipped=skipped,
        months_by_regime={r: int((labels == r).sum()) for r in (RISING, FLAT, FALLING)},
        mean_by_regime={
            r: float(values[labels == r].mean()) if (labels == r).any() else None
            for r in (RISING, FLAT, FALLING)
        },  # fmt: skip
        regime_runs=int((pd.Series(labels) != pd.Series(labels).shift()).sum()),
        row_level=row_level(frame.ret[frame.regime.eq(RISING)], frame.ret[frame.regime.eq(FLAT)]),
    )
    monthly = (
        s.drop(columns="nreg").rename(columns={"m": "mean_change", "reg": "regime"}).reset_index()
    )
    return result, monthly


def run(panel: pd.DataFrame, price_check: dict) -> tuple[dict, dict]:
    r1, m1 = h1(panel)
    r2, m2 = h2(panel)
    result = {
        "definitions": {
            "panel": "기획안 재현 분석의 원자료(2011-01~2026-10)로 기존 함수 build_history_panel을 그대로 불러 만든 구×월 패널(전용 60~85㎡ 중위가, 거래 5건 이상, 전세가율 = 전세 중위가 / 매매 중위가, 기준금리 12개월 변화)",
            "buy_months": f"{START} 이후, 뒤 가격이 있는 달까지. H2는 직전 12개월 금리 변화가 필요해 실제로 2012-01부터 시작(보충 8과 다른 점, 보충 8 정정)",
            "aggregation": "같은 달의 구를 집단별 월 평균 하나로 합침(H1은 한 달에 높음·낮음 두 값, H2는 한 달에 한 국면)",
            "bootstrap": "이동 블록 부트스트랩, 블록 = 예측 기간(H1 24, H2 12개월), 2,000회, seed 42 (B 재실행 코드와 같은 방식)",
            "reading": "구간이 0을 포함하면 '유지되지 않는다', 아니면 '유지된다'(보충 7의 규칙)",
        },
        "price_check_vs_step14": price_check,
        "H1": r1,
        "H2": r2,
    }
    return result, {"h1_monthly.csv": m1, "h2_monthly.csv": m2}
