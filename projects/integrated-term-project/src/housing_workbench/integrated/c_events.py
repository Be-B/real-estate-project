"""16: the direction and event-study analysis's lag event study on the proposal re-run analysis's monthly news tone (보충 8).

Statistic, bootstrap and verdict follow the reference ``56_lag_analysis_2020.py`` (``stats``, ``cumulative``)
and ``65_matched_event_study_2020.py`` (masked months, verdict): circular 12-month blocks, 4,000
draws, seed 42. Verdict on the balanced agreement rate: lower > 0.5 follows (추종), upper < 0.5
runs counter (역행), otherwise 구분 불가; fewer than 5 months in either group is 판단 불가.
Optimistic months are tone > 0 and pessimistic months tone < 0 (as in stage 06); tertiles are the
sensitivity. Difference = mean after optimistic months - mean after pessimistic months.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

KS = range(1, 13)
BLOCK = 12
REPS = 4000
SEED = 42
MIN_EVENTS = 5
RULES = ("sign", "tertile")
METRICS = ("up_mean", "down_mean", "diff", "agree_up", "agree_down", "agree_all",
           "agree_balanced", "base_rise")  # fmt: skip


def blocks(n: int, length: int, rng: np.random.Generator, reps: int = REPS) -> np.ndarray:
    """The reference's circular month blocks (``14_gu24.blocks``): ``reps`` x ``n`` indices."""
    starts = rng.integers(n, size=(reps, int(np.ceil(n / length))))
    return ((starts[:, :, None] + np.arange(length)) % n).reshape(reps, -1)[:, :n]


def stats(change, up, down) -> dict:
    """The reference's ``stats``: event-study metrics for a (draws x months) change matrix and group masks."""

    def avg(v, m):
        c = m.sum(-1)
        return np.where(c > 0, (v * m).sum(-1) / np.maximum(c, 1), np.nan)

    rise, fall = (change > 0).astype(float), (change < 0).astype(float)
    a_up, a_down = avg(rise, up), avg(fall, down)
    both = up | down
    agree = np.where(up, rise, fall)
    return {
        "up_mean": avg(change, up),
        "down_mean": avg(change, down),
        "diff": avg(change, up) - avg(change, down),
        "agree_up": a_up,
        "agree_down": a_down,
        "agree_all": avg(agree, both),
        "agree_balanced": (a_up + a_down) / 2,
        "base_rise": avg(rise, np.ones_like(up)),
    }


def mstats(v, up, down) -> dict:
    """The reference's ``mstats``: ``stats`` with months that have no value removed from every group."""
    valid = np.isfinite(v)
    v0 = np.where(valid, v, 0.0)
    up, down = up & valid, down & valid
    est = stats(v0, up, down)
    rise = (v0 > 0).astype(float)
    c = valid.sum(-1)
    est["base_rise"] = np.where(c > 0, (rise * valid).sum(-1) / np.maximum(c, 1), np.nan)
    return est


def groups(tone: pd.Series, rule: str) -> tuple[np.ndarray, np.ndarray]:
    """Optimistic / pessimistic masks. Missing tone is in neither group."""
    if rule == "sign":
        return tone.gt(0).to_numpy(), tone.lt(0).to_numpy()
    lo, hi = tone.quantile([1 / 3, 2 / 3])
    return tone.ge(hi).to_numpy(), tone.le(lo).to_numpy()


def verdict(lo: float, hi: float, ok: bool) -> str:
    if not ok or not np.isfinite(lo):
        return "판단 불가"
    return "추종" if lo > 0.5 else "역행" if hi < 0.5 else "구분 불가"


def monthly_tone(panel: pd.DataFrame) -> pd.Series:
    """Stage-06 monthly news tone: mean of the district tones in each calendar month."""
    tone = panel.groupby("month").news_tone.mean()
    tone.index = pd.PeriodIndex(tone.index, freq="M")
    return tone


def _quantiles(rep: np.ndarray, q) -> tuple[float, float]:
    if not np.isfinite(rep).any():
        return float("nan"), float("nan")
    lo, hi = np.nanquantile(rep, q)
    return float(lo), float(hi)


def event_rows(
    series: dict[tuple[str, int], np.ndarray],
    up: np.ndarray,
    down: np.ndarray,
    bonferroni: tuple[str, ...] = ("A", "B"),
) -> tuple[list[dict], list[dict]]:
    """One row per (price, k); plus same-block contrasts of the difference (C - B, C - A, B - A).

    ``series[(price, k)]`` is the Seoul change after each origin month (NaN where no district is
    usable). The same block indices (seed 42) are used for every price and k.
    """
    rows, reps = [], {}
    alpha = 0.025 / len(KS)
    for (price, k), v in series.items():
        valid = np.isfinite(v)
        n_up, n_down = int((up & valid).sum()), int((down & valid).sum())
        est = mstats(v, up, down)
        idx = blocks(len(v), BLOCK, np.random.default_rng(SEED))
        rep = mstats(v[idx], up[idx], down[idx])
        reps[(price, k)] = rep["diff"]
        ok = n_up >= MIN_EVENTS and n_down >= MIN_EVENTS
        diff_ci = _quantiles(rep["diff"], [0.025, 0.975])
        bal_ci = _quantiles(rep["agree_balanced"], [0.025, 0.975])
        row = {
            "price": price,
            "k": k,
            "months": int(valid.sum()),
            "up_n": n_up,
            "down_n": n_down,
            **{m: float(est[m]) for m in METRICS},
            "diff_lo": diff_ci[0],
            "diff_hi": diff_ci[1],
            "balanced_lo": bal_ci[0],
            "balanced_hi": bal_ci[1],
            "share_valid": float(np.isfinite(rep["agree_balanced"]).mean()),
            "verdict": verdict(*bal_ci, ok),
        }
        if price in bonferroni:
            b_ci = _quantiles(rep["agree_balanced"], [alpha, 1 - alpha])
            row.update(balanced_bonf_lo=b_ci[0], balanced_bonf_hi=b_ci[1],
                       verdict_bonf=verdict(*b_ci, ok))  # fmt: skip
        rows.append(row)
    contrasts = []
    est_diff = {(r["price"], r["k"]): r["diff"] for r in rows}
    for a, b in (("C", "B"), ("C", "A"), ("B", "A")):
        for k in KS:
            if (a, k) not in reps or (b, k) not in reps:
                continue
            lo, hi = _quantiles(reps[(a, k)] - reps[(b, k)], [0.025, 0.975])
            contrasts.append({"contrast": f"{a}-{b}", "k": k,
                              "estimate": est_diff[(a, k)] - est_diff[(b, k)], "lo": lo, "hi": hi})  # fmt: skip
    return rows, contrasts


def run(
    series: dict, origins_by_window: dict[str, pd.PeriodIndex], tone: pd.Series
) -> tuple[dict, dict]:
    """``series[(window, price, k)]`` from step 14; ``tone`` = stage-06 monthly news tone."""
    rows, contrasts, signal = [], [], []
    for window, origins in origins_by_window.items():
        t = tone.reindex(origins)
        for rule in RULES:
            up, down = groups(t, rule)
            s = {(p, k): series[(window, p, k)] for p in ("A", "B", "C") for k in KS}
            found, con = event_rows(s, up, down)
            rows += [{"window": window, "rule": rule, **r} for r in found]
            contrasts += [{"window": window, "rule": rule, **r} for r in con]
            lo, hi = t.quantile([1 / 3, 2 / 3])
            signal.append({"window": window, "rule": rule, "origins": [str(origins[0]), str(origins[-1]), len(origins)],
                           "tone_missing_months": int(t.isna().sum()), "optimistic_months": int(up.sum()),
                           "pessimistic_months": int(down.sum()),
                           "tertile_cuts": [float(lo), float(hi)] if rule == "tertile" else None})  # fmt: skip
    table = pd.DataFrame(rows)
    main = table[table.rule.eq("sign")]
    verdicts = {
        f"{w}|{p}": dict(zip(part.k, part.verdict, strict=True))
        for (w, p), part in main.groupby(["window", "price"])
    }
    result = {
        "definitions": {
            "signal": "기획안 재현 분석의 월별 뉴스 논조(06단계와 같이 구 논조의 월 평균). 주 = 낙관(> 0)·비관(< 0), 민감도 = 삼분위(창 안 1/3·2/3 분위)",
            "prices": "A = 구 중위가(모든 칸), B = 구 중위가(공통 칸), C = 같은 단지·면적 짝(공통 칸). 14단계와 같음",
            "difference": "낙관 달 뒤 평균 − 비관 달 뒤 평균(diff)",
            "interval": "12개월 순환 블록 부트스트랩 4,000회, seed 42, 2.5·97.5% 분위",
            "verdict": "방향·사건연구 분석의 규칙: 균형 일치율 구간 하한 > 0.5 추종, 상한 < 0.5 역행, 그 밖 구분 불가. 한쪽 사건 5개월 미만이면 판단 불가",
            "bonferroni": "구 중위가(A·B)의 12개 시차: 2.5%/12, 1 − 2.5%/12 분위(같은 블록 추출)",
        },
        "signal": signal,
        "verdicts_sign": verdicts,
        "rows": rows,
        "contrasts": contrasts,
    }
    return result, {"event_study.csv": table, "price_contrasts.csv": pd.DataFrame(contrasts)}
