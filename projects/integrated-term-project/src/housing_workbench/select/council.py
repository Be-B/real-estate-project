"""Supplement 12 (and its addendum): answers to the review council that need only data already here.

12g equity-share sensitivity, 12h rate path and separate jeonse rate, 12i symmetric regret,
06p RQ1 minimum detectable difference, 10g skill scores from stored values, 06q/12j intervals for few
blocks (Ibragimov–Müller with q consecutive segments and moving-block lengths 12/24/36), 12k random
abstention baseline and buy-vs-wait conditional difference. All post hoc and exploratory.
"""

from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
from scipy import stats

from housing_workbench.decision import compare_interest
from housing_workbench.diagnostics import monthly_block_bootstrap
from housing_workbench.plan_tests import KPI_ASSUMPTIONS
from housing_workbench.proposal_run import config as frozen
from housing_workbench.proposal_run.rule_comparison import (
    BROKERAGE_DIFF_PCT,
    HOLDING_TAX_PCT,
    WARNING_MIN_COUNT,
    _paired,
    evaluate,
    net_gain,
)
from housing_workbench.select.common import PUBLISHED, zero_reading
from housing_workbench.select.updating import equity_block

SEED = 42
DRAWS = 2000
EQUITY_12G = (0.3, 0.4, 0.5, 0.6)
JEONSE_GAPS = (1.0, 2.0)
QS = (4, 5, 6)
BLOCKS = (12, 24, 36)
MDE_Z = 1.96 + 0.84


# --------------------------------------------------------------------------- 12g


def run_12g(frames: dict, fixed: float) -> tuple[dict, dict]:
    """12e at e = 0.3..0.6 (break-even kept at the 30% equity assumption)."""
    out, rows = {}, []
    for name, (lagged, upd) in frames.items():
        buys = _buys(lagged, upd, fixed)
        base = net_gain(lagged, "C1", buys["R0_always_buy"])
        out[name] = {}
        for e in EQUITY_12G:
            block = {rule: equity_block(lagged, net_gain(lagged, "C1", buy), buy,
                                        None if rule == "R0_always_buy" else base, e)
                     for rule, buy in buys.items()}  # fmt: skip
            out[name][str(e)] = block
            for rule, r in block.items():
                ci = r["ci_95"] or [None, None]
                rows.append({"scope": name, "equity_share": e, "rule": rule,
                             **{k: v for k, v in r.items() if k != "ci_95"}, "ci_lo": ci[0], "ci_hi": ci[1]})  # fmt: skip
    result = {
        "definitions": {
            "equity": "자기자본 비율 e = 0.3, 0.4, 0.5, 0.6. 순이득(가격 대비 %p, 비용 C1, 신호 L=1)을 e로 나눈 자기자본 수익률. 손익분기는 지금처럼 30% 가정",
            "context": "2017년 8월 이후 서울의 대출 비율 상한이 낮았던 기간에는 e = 0.5~0.6이 현실에 가깝습니다. 구·월별 법정 한도 표는 만들지 않았습니다.",
        },
        "results": out,
    }  # fmt: skip
    return result, {"equity_share.csv": pd.DataFrame(rows)}


def _buys(lagged: pd.DataFrame, upd: pd.DataFrame, fixed: float) -> dict:
    return {
        "R0_always_buy": pd.Series(True, index=lagged.index),
        "R1_always_wait": pd.Series(False, index=lagged.index),
        "R2_fixed_threshold": lagged.jeonse_ratio.ge(fixed),
        "R2_updating_threshold": upd.jeonse_ratio.ge(0.0),
        "R4_warning": lagged.warnings.lt(WARNING_MIN_COUNT),
    }


# --------------------------------------------------------------------------- 12h


def break_even(price, jeonse, purchase_rate, rent_rate) -> float:
    """``plan_tests.break_even_pct`` with separate purchase and jeonse loan rates."""
    p = price * KPI_ASSUMPTIONS["area_m2"] * 10_000
    return compare_interest(purchase_price=p, deposit=jeonse * KPI_ASSUMPTIONS["area_m2"] * 10_000,
                            equity=p * KPI_ASSUMPTIONS["equity_share"], purchase_rate=purchase_rate,
                            rent_rate=max(rent_rate, 0.0), months=KPI_ASSUMPTIONS["months"]).break_even_pct  # fmt: skip


def realised_rate(rates: pd.Series, month: str, months: int = 24) -> float | None:
    """Mean base rate over t .. t+23 (None when the series ends earlier)."""
    t = pd.Period(month, freq="M")
    window = [str(t + i) for i in range(months)]
    if not all(m in rates.index for m in window):
        return None
    return float(rates.reindex(window).mean())


def cost_variants(frame: pd.DataFrame, rates: pd.Series) -> tuple[pd.DataFrame, dict]:
    spread = KPI_ASSUMPTIONS["loan_spread_pp"]
    extra = HOLDING_TAX_PCT + BROKERAGE_DIFF_PCT
    out = frame.copy()
    rate = out.base_rate + spread
    out["C1_가"] = [
        break_even(p, j, r, r) + extra
        for p, j, r in zip(out.price_per_m2, out.jeonse_per_m2, rate, strict=True)
    ]
    path = out.month.map(lambda m: realised_rate(rates, m))
    dropped = int(path.isna().sum())
    out["C1_나"] = [np.nan if pd.isna(r) else break_even(p, j, r + spread, r + spread) + extra
                    for p, j, r in zip(out.price_per_m2, out.jeonse_per_m2, path, strict=True)]  # fmt: skip
    for gap in JEONSE_GAPS:
        out[f"C1_다_{gap:g}"] = [break_even(p, j, r, r - gap) + extra
                                for p, j, r in zip(out.price_per_m2, out.jeonse_per_m2, rate, strict=True)]  # fmt: skip
    check = float(np.max(np.abs(out["C1_가"] - out["C1"])))
    return out, {"rows_without_full_rate_path": dropped, "variant_가_equals_C1_max_abs": check}


def run_12h(
    lagged: pd.DataFrame, upd: pd.DataFrame, fixed: float, rates: pd.Series
) -> tuple[dict, dict]:
    lag_c, info = cost_variants(lagged, rates)
    upd_c, _ = cost_variants(upd, rates)
    variants = ["C1_가", "C1_나", *[f"C1_다_{g:g}" for g in JEONSE_GAPS]]
    results, rows, years = {}, [], []
    for v in variants:
        frame, uframe = lag_c.dropna(subset=[v]), upd_c.dropna(subset=[v])
        res, res_u = evaluate(frame, v, fixed, False), evaluate(uframe, v, 0.0, False)
        block = {}
        for rule, src in (("R2_fixed_threshold", res["rules"]["R2"]), ("R2_updating_threshold", res_u["rules"]["R2"]),
                          ("R4_warning", res["rules"]["R4"]), ("R0_always_buy", res["rules"]["R0"])):  # fmt: skip
            paired = src.get("vs_always_buy") or {}
            block[rule] = {"rows": src["rows"], "mean_net_gain_pp": src["mean_net_gain_pp"], "buy_share": src["buy_share"],
                           "loss_share_among_buys": src["loss_share_among_buys"],
                           "diff_vs_always_buy_pp": paired.get("mean_difference_pp"), "ci_95": paired.get("ci_95"),
                           "reading": zero_reading(paired.get("ci_95")) if paired else None}  # fmt: skip
            ci = block[rule]["ci_95"] or [None, None]
            rows.append({"cost": v, "rule": rule, **{k: x for k, x in block[rule].items() if k != "ci_95"},
                         "ci_lo": ci[0], "ci_hi": ci[1]})  # fmt: skip
        results[v] = block
        for year, part in frame.groupby(frame.month.str[:4]):
            years.append({"cost": v, "purchase_year": year, "rows": len(part), "loss_share": float(part.y_true.lt(part[v]).mean()),
                          "mean_cost_pp": float(part[v].mean())})  # fmt: skip
    result = {
        "definitions": {
            "C1_가": "지금과 같음: 매수월 기준금리 + 1.5%p를 24개월 고정(주담대·전세대출 같은 금리) + 보유세 0.4 + 중개 0.3",
            "C1_나": "매수월부터 24개월 동안 실제 기준금리의 평균 + 1.5%p. 결정 시점에 알 수 없는 정보이므로 '실현 비용으로 본 사후 점검'",
            "C1_다": "전세 쪽 대출 금리를 주담대 금리보다 1.0%p, 2.0%p 낮게(0 미만이면 0)",
            "sample": "12c L=1 전체 범위 표본(2014-02~2024-10), 통념 갱신은 12d와 같음",
            "interval": "규칙 − 항상 매수, 월 평균 24개월 이동 블록 부트스트랩 2000회 seed 42",
        },
        "checks": info,
        "results": results,
    }  # fmt: skip
    return result, {
        "rate_path.csv": pd.DataFrame(rows),
        "rate_path_loss_by_year.csv": pd.DataFrame(years),
    }


# --------------------------------------------------------------------------- 12i


def regret(frame: pd.DataFrame, buy: pd.Series, cost: str = "C1") -> pd.Series:
    best = (frame.y_true - frame[cost]).clip(lower=0)
    return best - net_gain(frame, cost, buy)


def regret_rows(frame: pd.DataFrame, buys: dict, label: str) -> list[dict]:
    base = regret(frame, buys["R0_always_buy"])
    rows = []
    for rule, buy in buys.items():
        r = regret(frame, buy)
        paired = None if rule == "R0_always_buy" else _paired(frame, r - base)
        ci = (paired or {}).get("ci_95") or [None, None]
        rows.append({"sample": label, "rule": rule, "rows": len(r), "buy_share": float(buy.mean()),
                     "mean_regret_pp": float(r.mean()), "share_regret_over_5pp": float(r.gt(5).mean()),
                     "share_regret_over_10pp": float(r.gt(10).mean()), "p90_regret_pp": float(r.quantile(0.9)),
                     "diff_mean_regret_vs_always_buy_pp": None if paired is None else paired["mean_difference_pp"],
                     "ci_lo": ci[0], "ci_hi": ci[1], "reading": None if paired is None else zero_reading(paired.get("ci_95"))})  # fmt: skip
    return rows


def run_12i(main: tuple, long: tuple, fixed: float) -> tuple[dict, dict]:
    """``main`` = (lagged, upd) of 12c/12d; ``long`` = (lagged, upd_subset) of 12f."""
    rows = []
    lagged, upd = main
    b = _buys(lagged, upd, fixed)
    rows += regret_rows(lagged, {k: b[k] for k in ("R0_always_buy", "R1_always_wait", "R2_updating_threshold", "R4_warning")},
                        "2014-02~2024-10")  # fmt: skip
    llag, lupd = long
    lb = {"R0_always_buy": pd.Series(True, index=llag.index), "R1_always_wait": pd.Series(False, index=llag.index),
          "R4_warning": llag.warnings.lt(WARNING_MIN_COUNT)}  # fmt: skip
    rows += regret_rows(llag, lb, "2011-07~2024-10")
    ub = {
        "R0_always_buy": pd.Series(True, index=lupd.index),
        "R2_updating_threshold": lupd.jeonse_ratio.ge(0.0),
    }
    rows += regret_rows(lupd, ub, "2012-01~2024-10(갱신 임계 평가 달)")
    result = {
        "definitions": {
            "regret": "구·월마다 최선 = max(순이득, 0), 규칙의 이득 = 매수면 순이득, 대기면 0, 후회 = 최선 − 규칙의 이득(%p, 비용 C1, 신호 L=1)",
            "why": "기다린 쪽의 놓친 상승도 후회로 세므로 '기다리면 하방이 줄었다'가 정의상 참이 되는 문제를 피합니다.",
            "interval": "항상 매수와의 평균 후회 차이, 12c와 같은 24개월 블록 부트스트랩",
            "samples": "12c L=1(2014-02~2024-10), 12f(2011-07~2024-10; 갱신 임계는 창이 12개월 이상인 달만, 그 달들의 항상 매수와 비교)",
        },
        "rows": rows,
    }  # fmt: skip
    return result, {"symmetric_regret.csv": pd.DataFrame(rows)}


# --------------------------------------------------------------------------- 06p, 06q (RQ1)


def rq1_monthly(panel: pd.DataFrame, as_of: str) -> pd.DataFrame:
    """Stage 06's monthly series (``news_direction_test``'s first lines, copied to reach its draws)."""
    from housing_workbench.validation import price_labels

    frame = price_labels(panel, frozen.HORIZON, frozen.REPORTING_LAG)
    last = min(
        pd.Period(as_of, freq="M") - frozen.HORIZON - frozen.REPORTING_LAG,
        pd.Period(frame.month.max(), freq="M"),
    )
    grid = pd.period_range(frame.month.min(), last, freq="M").astype(str)
    frame = frame.loc[frame.month.le(str(last))]
    return (
        frame.groupby("month")
        .agg(target=("target", "mean"), tone=("news_tone", "mean"))
        .reindex(grid)
    )


def rq1_draws(monthly: pd.DataFrame, block: int = frozen.HORIZON, seed: int = SEED) -> np.ndarray:
    """Stage 06's moving-block draws (same loop as ``news_direction_test``) for a block length."""
    rng = np.random.default_rng(seed)
    target, tone = monthly.target.to_numpy(float), monthly.tone.to_numpy(float)
    draws = []
    for _ in range(DRAWS):
        starts = rng.integers(0, len(monthly) - block + 1, size=math.ceil(len(monthly) / block))
        sel = np.concatenate([np.arange(s, s + block) for s in starts])[: len(monthly)]
        yt, xt = target[sel], tone[sel]
        high = yt[np.isfinite(yt) & np.isfinite(xt) & (xt > 0)]
        low = yt[np.isfinite(yt) & np.isfinite(xt) & (xt < 0)]
        if min(len(high), len(low)) >= 3:
            draws.append(float(high.mean() - low.mean()))
    return np.asarray(draws)


def rq1_difference(monthly: pd.DataFrame) -> float:
    ok = monthly.target.notna() & monthly.tone.notna()
    return float(
        monthly.target[ok & monthly.tone.gt(0)].mean()
        - monthly.target[ok & monthly.tone.lt(0)].mean()
    )


def ibragimov_mueller(estimates: list[float]) -> dict:
    """t(q−1) interval from q segment estimates; ``None`` when a segment has no estimate."""
    q = len(estimates)
    if any(e is None or not np.isfinite(e) for e in estimates):
        return {
            "q": q,
            "segment_estimates": estimates,
            "ci_95": None,
            "status": "구간마다 추정치가 없어 계산 불가",
        }
    m, s = float(np.mean(estimates)), float(np.std(estimates, ddof=1))
    half = stats.t.ppf(0.975, q - 1) * s / math.sqrt(q)
    return {
        "q": q,
        "segment_estimates": estimates,
        "mean": m,
        "ci_95": [m - half, m + half],
        "status": "computed",
    }


def segments(months: list[str], q: int) -> list[list[str]]:
    return [list(part) for part in np.array_split(np.asarray(months), q)]


def rq1_intervals(monthly: pd.DataFrame, published_ci) -> dict:
    out = {
        "estimate": rq1_difference(monthly),
        "published_block24_ci": published_ci,
        "im": {},
        "block": {},
    }
    months = list(monthly.index)
    for q in QS:
        ests = []
        for seg in segments(months, q):
            part = monthly.loc[seg]
            ok = part.target.notna() & part.tone.notna()
            hi, lo = part.target[ok & part.tone.gt(0)], part.target[ok & part.tone.lt(0)]
            ests.append(float(hi.mean() - lo.mean()) if len(hi) and len(lo) else None)
        out["im"][str(q)] = ibragimov_mueller(ests)
    for block in BLOCKS:
        d = rq1_draws(monthly, block)
        out["block"][str(block)] = {"ci_95": [float(x) for x in np.quantile(d, [0.025, 0.975])] if len(d) >= 1600 else None,
                                    "draws_used": int(len(d))}  # fmt: skip
    return out


def run_06p(
    monthly06: pd.DataFrame, monthly_ax: pd.DataFrame, published06: dict, published_ax: dict
) -> tuple[dict, dict]:
    rows = {}
    for name, monthly, pub in (
        ("06_dictionary_2014", monthly06, published06),
        ("06x_ax_2011", monthly_ax, published_ax),
    ):
        d = rq1_draws(monthly)
        ci = [float(x) for x in np.quantile(d, [0.025, 0.975])]
        reproduced = (
            pub.get("block_ci_95") is not None
            and max(abs(a - b) for a, b in zip(ci, pub["block_ci_95"], strict=True)) < 1e-9
        )
        se = float(np.std(d, ddof=1))
        target = monthly.target.dropna()
        rows[name] = {"observed_difference_pp": rq1_difference(monthly), "bootstrap_se_pp": se,
                      "mde_pp": MDE_Z * se, "mean_24m_change_pp": float(target.mean()),
                      "mde_over_mean_change": MDE_Z * se / float(target.mean()),
                      "block_ci_95_reproduced": ci, "matches_published_interval": bool(reproduced), "draws": int(len(d))}  # fmt: skip
    result = {
        "definitions": {
            "se": "06단계와 같은 24개월 이동 블록 부트스트랩(2000회, seed 42) 추정치의 표준편차. 같은 반복으로 얻은 2.5·97.5% 분위가 발표된 구간과 같은지 확인",
            "mde": "탐지 가능한 최소 차이 ≈ (1.96 + 0.84) × SE (양측 5%, 검정력 80%)",
            "mean_change": "서울 월 평균 24개월 뒤 변동률의 기간 평균",
        },
        "results": rows,
    }  # fmt: skip
    return result, {
        "rq1_mde.csv": pd.DataFrame(
            [
                {"run": k, **{a: b for a, b in v.items() if a != "block_ci_95_reproduced"}}
                for k, v in rows.items()
            ]
        )
    }


# --------------------------------------------------------------------------- 12j, 12k (rules)


def rule_intervals(frame: pd.DataFrame, diff: pd.Series, published_ci) -> dict:
    """IM (q consecutive month segments, segment mean of row differences) and MBB block lengths."""
    out = {
        "estimate": float(diff.mean()),
        "published_block24_ci": published_ci,
        "im": {},
        "block": {},
    }
    months = sorted(frame.month.unique())
    for q in QS:
        ests = [float(diff[frame.month.isin(seg)].mean()) for seg in segments(months, q)]
        out["im"][str(q)] = ibragimov_mueller(ests)
    monthly = diff.groupby(frame.month).mean()
    for block in BLOCKS:
        b = monthly_block_bootstrap(monthly, block_months=block, seed=SEED)
        if b["ci_95"] is None and b["status"] == "insufficient_blocks":
            b = _plain_mbb(monthly, block)
        out["block"][str(block)] = {"ci_95": b["ci_95"], "nonoverlap_blocks": len(monthly) // block}
    return out


def _plain_mbb(monthly: pd.Series, block: int) -> dict:
    """Same moving-block loop without the 5-block gate (sensitivity only)."""
    values = monthly.to_numpy(float)
    rng = np.random.default_rng(SEED)
    starts = np.arange(len(values) - block + 1)
    need = math.ceil(len(values) / block)
    draws = [np.concatenate([values[s:s + block] for s in rng.choice(starts, size=need, replace=True)])[: len(values)].mean()
             for _ in range(DRAWS)]  # fmt: skip
    return {
        "ci_95": [float(x) for x in np.quantile(draws, [0.025, 0.975])],
        "status": "computed_without_gate",
    }


def conditional_difference(frame: pd.DataFrame, buy: pd.Series) -> dict:
    """Mean net gain (C1, if bought) in buy months minus wait months; IM and moving-block intervals."""
    gain = frame.y_true - frame.C1
    est = float(gain[buy].mean() - gain[~buy].mean())
    months = sorted(frame.month.unique())
    out = {"estimate": est, "im": {}, "block": {}}
    for q in QS:
        ests = []
        for seg in segments(months, q):
            m = frame.month.isin(seg)
            ests.append(
                float(gain[m & buy].mean() - gain[m & ~buy].mean())
                if (m & buy).any() and (m & ~buy).any()
                else None
            )
        out["im"][str(q)] = ibragimov_mueller(ests)
    by_month = {m: i for i, m in enumerate(months)}
    idx = frame.month.map(by_month).to_numpy()
    g, b = gain.to_numpy(), buy.to_numpy()
    for block in BLOCKS:
        rng = np.random.default_rng(SEED)
        starts = np.arange(len(months) - block + 1)
        need = math.ceil(len(months) / block)
        draws = []
        for _ in range(DRAWS):
            sel = np.concatenate(
                [np.arange(s, s + block) for s in rng.choice(starts, size=need, replace=True)]
            )[: len(months)]
            counts = np.bincount(sel, minlength=len(months))
            w = counts[idx]
            wb, ww = w * b, w * ~b
            if wb.sum() and ww.sum():
                draws.append(float((g * wb).sum() / wb.sum() - (g * ww).sum() / ww.sum()))
        out["block"][str(block)] = {
            "ci_95": [float(x) for x in np.quantile(draws, [0.025, 0.975])] if draws else None
        }
    return out


def random_abstention(frame: pd.DataFrame, buy: pd.Series) -> dict:
    gain_all = frame.y_true - frame.C1
    p = float(buy.mean())
    actual = net_gain(frame, "C1", buy)
    return {"buy_share": p, "expected_mean_net_gain_pp": p * float(gain_all.mean()),
            "actual_mean_net_gain_pp": float(actual.mean()),
            "expected_loss_share_all": p * float(gain_all.lt(0).mean()),
            "actual_loss_share_all": float(actual.lt(0).mean())}  # fmt: skip


def comparisons(samples: dict, fixed: float) -> list[tuple]:
    """(sample, rule, frame, buy) for the rule comparisons (C1, L=1)."""
    out = []
    for label, (lagged, upd) in samples.items():
        out += [(label, "R2_fixed_threshold", lagged, lagged.jeonse_ratio.ge(fixed)),
                (label, "R2_updating_threshold", upd, upd.jeonse_ratio.ge(0.0)),
                (label, "R4_warning", lagged, lagged.warnings.lt(WARNING_MIN_COUNT)),
                (label, "R1_always_wait", lagged, pd.Series(False, index=lagged.index))]  # fmt: skip
    return out


def run_06q_12j(rq1: dict, samples: dict, fixed: float, published_rules: dict) -> tuple[dict, dict]:
    """``rq1[name] = (monthly, published_ci)``; ``samples[label] = (lagged, upd)``; ``published_rules[(label, rule)]`` = interval."""
    results, rows = {}, []
    for name, (monthly, ci) in rq1.items():
        results[name] = rq1_intervals(monthly, ci)
    for label, rule, frame, buy in comparisons(samples, fixed):
        diff = net_gain(frame, "C1", buy) - net_gain(
            frame, "C1", pd.Series(True, index=frame.index)
        )
        results[f"{label}|{rule}"] = rule_intervals(frame, diff, published_rules.get((label, rule)))
    for name, r in results.items():
        old = r["published_block24_ci"]
        im5 = r["im"]["5"]["ci_95"]
        rows.append({"comparison": name, "estimate": r["estimate"],
                     "old_lo": old[0] if old else None, "old_hi": old[1] if old else None,
                     **{f"im_q{q}_{s}": (r["im"][str(q)]["ci_95"] or [None, None])[i] for q in QS for i, s in enumerate(("lo", "hi"))},
                     **{f"mbb{b}_{s}": (r["block"][str(b)]["ci_95"] or [None, None])[i] for b in BLOCKS for i, s in enumerate(("lo", "hi"))},
                     "old_excludes_0": None if not old else zero_reading(old) == "0을 벗어남",
                     "im_q5_excludes_0": None if not im5 else zero_reading(im5) == "0을 벗어남"})  # fmt: skip
    result = {
        "definitions": {
            "ibragimov_mueller": "시간 순서로 연속한 q개 구간(q = 4, 5, 6)으로 나눠 구간마다 추정치를 내고, 그 q개의 평균 ± t(q−1, 0.975) × 표준편차/√q",
            "segment_estimates": "RQ1: 구간 안의 낙관 달 평균 − 비관 달 평균(둘 중 하나가 없으면 계산 불가). 규칙: 구간 안 구·월의 (규칙 − 항상 매수) 순이득 차이 평균",
            "block_sensitivity": "이동 블록 부트스트랩 블록 12·24·36개월(2000회, seed 42). RQ1은 06단계와 같은 반복, 규칙은 12b와 같은 함수(겹치지 않는 블록 5개 미만이면 같은 반복을 게이트 없이)",
            "old_interval": "기존 보고 구간(06단계·06x의 24개월 블록, 12c/12d/12f의 24개월 블록)",
            "reading": "기존 구간이 0을 벗어난 비교가 IM(q=5)에서도 벗어나는지. 판정이 바뀌면 바뀐 쪽을 본문에 씀",
            "cost_signals": "규칙 비교는 비용 C1, 신호 L=1",
        },
        "results": results,
    }  # fmt: skip
    return result, {"few_block_intervals.csv": pd.DataFrame(rows)}


def run_12k(samples: dict, fixed: float) -> tuple[dict, dict]:
    results, rows = {}, []
    for label, rule, frame, buy in comparisons(samples, fixed):
        if rule == "R1_always_wait":
            continue
        ra = random_abstention(frame, buy)
        cd = conditional_difference(frame, buy)
        results[f"{label}|{rule}"] = {**ra, "conditional_difference": cd,
                                      "note": "경고 규칙의 신호는 2011~2024년 하락기를 본 뒤 정했습니다(표본 안 설계)." if rule == "R4_warning" else None}  # fmt: skip
        rows.append({"sample": label, "rule": rule, **ra, "cond_diff_pp": cd["estimate"],
                     **{f"cond_im_q{q}_{s}": (cd["im"][str(q)]["ci_95"] or [None, None])[i] for q in QS for i, s in enumerate(("lo", "hi"))},
                     **{f"cond_mbb{b}_{s}": (cd["block"][str(b)]["ci_95"] or [None, None])[i] for b in BLOCKS for i, s in enumerate(("lo", "hi"))}})  # fmt: skip
    result = {
        "definitions": {
            "random_abstention": "같은 매수 비율 p로 무작위로 기다리는 규칙의 기대 평균 = p × 항상 매수 평균 순이득, 기대 손해 비율(전체 구·월) = p × 항상 매수 손해 비율",
            "conditional_difference": "규칙이 매수한 구·월과 기다린 구·월의 평균 순이득(샀다면, 비용 C1) 차이. 구간은 IM(q = 4, 5, 6)과 월 단위 이동 블록(12·24·36개월)",
            "warning_rule": "경고 규칙의 신호는 2011~2024년 하락기를 본 뒤 정했습니다(표본 안 설계).",
        },
        "results": results,
    }  # fmt: skip
    return result, {"random_abstention.csv": pd.DataFrame(rows)}


# --------------------------------------------------------------------------- 10g


def run_10g() -> tuple[dict, dict]:
    s10 = json.loads((PUBLISHED / "10_rq2/result.json").read_text(encoding="utf-8"))
    s10e = json.loads((PUBLISHED / "10e_expanding/result.json").read_text(encoding="utf-8"))
    fixed = {(m["model"], m["feature_group"]): m["mae_pp"] for m in s10["holdout"]["metrics"]}
    hist = fixed[("과거 평균", "baseline")]
    rows = [{"design": "fixed_split", "model": m, "feature_group": g, "mae_pp": v, "historical_mean_mae_pp": hist,
             "skill": 1 - v / hist} for (m, g), v in fixed.items()]  # fmt: skip
    exp = {
        (r["model"], r["feature_group"]): r["expanding_mae_pp"]
        for r in s10e["mae_fixed_vs_expanding"]
    }
    hist_e = exp[("과거 평균", "baseline")]
    rows += [{"design": "expanding_10e", "model": m, "feature_group": g, "mae_pp": v, "historical_mean_mae_pp": hist_e,
              "skill": 1 - v / hist_e} for (m, g), v in exp.items()]  # fmt: skip
    result = {
        "definitions": {"skill": "1 − MAE(모형) / MAE(과거 평균), 같은 설계 안에서. 0보다 작으면 과거 평균보다 나쁨",
                        "sources": "10_rq2/result.json(holdout.metrics), 10e_expanding/result.json(mae_fixed_vs_expanding). 저장된 값만 씀"},
        "rows": rows,
    }  # fmt: skip
    return result, {"skill_scores.csv": pd.DataFrame(rows)}
