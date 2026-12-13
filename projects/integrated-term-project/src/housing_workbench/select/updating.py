"""12d (updating conventional threshold) and 12e (equity view) — 보충 10 items 1 and 2.

12d: the conventional rule buys when the jeonse ratio at t-1 is at or above threshold_t, the median
of all 25 districts' jeonse ratios over the 36 months ending at t-1. It is evaluated exactly like
12c L = 1 (same rows, costs C1 main and S1/S2, 24-month month-level block bootstrap, seed 42) and
shown next to 12b's fixed threshold at L = 1. Only the 36-month window is run. The window reaches
before 2014 through the 2011-01..2026-10 panel built with the unchanged panel builder, so every
purchase month from 2014-02 has a full 36-month window; its jeonse ratios equal the frozen panel's
from 2014-01 on (checked).

12e: for C1 and L = 1 signals, net gain (in %p of the price) divided by the equity share e
(0.3 main; 0.2, 0.5) per rule: mean equity return, loss probability, 10th percentile. Only the
mean differences from always-buy get the 12c bootstrap interval.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from housing_workbench.proposal_run.rule_comparison import (
    COSTS,
    WARNING_MIN_COUNT,
    _paired,
    evaluate,
    net_gain,
)
from housing_workbench.select.common import zero_reading
from housing_workbench.select.rules_lagged import lag_frame

WINDOW = 36
LAG = 1
TEST = ("2022-01", "2024-10")
EQUITY = (0.3, 0.2, 0.5)
NOT_MODELLED = [
    "대출 한도(LTV·DSR): 자기자본 비율은 가정값이며, 실제로 그 비율로 빌릴 수 있는지는 보지 않았습니다.",
    "보증금 반환 위험: 전세로 기다리는 쪽의 보증금 손실 가능성은 넣지 않았습니다(대기 = 순이득 0).",
    "특정 단지와 구 중위가의 차이: 순이득은 구 중위가 변동률 기준이라 한 단지의 결과는 더 넓게 퍼질 수 있습니다.",
    "비용 C1의 손익분기는 자기자본 30% 가정으로 계산돼 있어, e = 0.2·0.5는 같은 순이득을 e로 나눈 값입니다(대출 이자 차이를 e에 맞춰 다시 계산하지 않음, 보충 10의 정의).",
]


def updating_thresholds(panel_long: pd.DataFrame, months, window: int = WINDOW) -> pd.DataFrame:
    """threshold_t = median of every district's jeonse ratio over months t-window .. t-1."""
    p = panel_long.assign(period=pd.PeriodIndex(panel_long.month, freq="M"))
    rows = []
    for month in months:
        t = pd.Period(month, freq="M")
        part = p.loc[p.period.between(t - window, t - 1), "jeonse_ratio"].dropna()
        months_in = p.loc[p.period.between(t - window, t - 1), "period"].nunique()
        rows.append({"month": month, "threshold": float(part.median()) if len(part) else np.nan,
                     "values": int(len(part)), "window_months": int(months_in)})  # fmt: skip
    return pd.DataFrame(rows)


def jeonse_check(panel: pd.DataFrame, panel_long: pd.DataFrame) -> dict:
    a = panel.astype({"gu_code": str}).set_index(["gu_code", "month"]).jeonse_ratio
    b = (
        panel_long.astype({"gu_code": str})
        .set_index(["gu_code", "month"])
        .jeonse_ratio.reindex(a.index)
    )
    same_mask = bool((a.isna() == b.isna()).all())
    diff = float(np.nanmax(np.abs(a.to_numpy() - b.to_numpy()))) if a.notna().any() else 0.0
    return {"months": [a.index.get_level_values(1).min(), a.index.get_level_values(1).max()],
            "same_missing_pattern": same_mask, "max_abs_difference": diff, "identical": same_mask and diff < 1e-12}  # fmt: skip


def with_updating(lagged: pd.DataFrame, thresholds: pd.DataFrame) -> pd.DataFrame:
    """Frame whose jeonse_ratio is ratio[t-1] - threshold_t, so 12b's R2 with threshold 0 is the rule."""
    t = lagged.merge(
        thresholds[["month", "threshold"]], on="month", how="left", validate="many_to_one"
    )
    if t.threshold.isna().any():
        raise ValueError("갱신 임계가 없는 달이 있습니다.")
    return t.assign(jeonse_ratio=t.jeonse_ratio - t.threshold)


def _rule_row(res: dict, rule: str, frame: pd.DataFrame, buy: pd.Series) -> dict:
    r = res["rules"][rule]
    paired = r.get("vs_always_buy") or {}
    ci = paired.get("ci_95")
    test = frame.month.between(*TEST)
    return {"rows": r["rows"], "mean_net_gain_pp": r["mean_net_gain_pp"], "buy_share": r["buy_share"],
            "buy_share_2022_2024": float(buy[test].mean()) if test.any() else None,
            "loss_share_among_buys": r["loss_share_among_buys"],
            "diff_vs_always_buy_pp": paired.get("mean_difference_pp"), "ci_95": ci,
            "nonoverlap_blocks": paired.get("effective_nonoverlap_blocks"), "status": paired.get("status"),
            "reading": zero_reading(ci) if paired else None}  # fmt: skip


def run_12d(
    scopes: dict, panel: pd.DataFrame, panel_long: pd.DataFrame, fixed: float
) -> tuple[dict, dict, dict]:
    months = sorted({m for frame, _ in scopes.values() for m in frame.month})
    thresholds = updating_thresholds(panel_long, months)
    results, rows, frames = {}, [], {}
    for name, (frame, model) in scopes.items():
        lagged, lost = lag_frame(frame, panel, LAG)
        upd = with_updating(lagged, thresholds)
        frames[name] = (lagged, upd)
        results[name] = {"rows": len(lagged), "rows_dropped_by_lag": lost, "costs": {}}
        for cost in COSTS:
            fixed_res = evaluate(lagged, cost, fixed, model)
            upd_res = evaluate(upd, cost, 0.0, model)
            block = {
                "R0_always_buy": _rule_row(
                    fixed_res, "R0", lagged, pd.Series(True, index=lagged.index)
                ),
                "R2_fixed_threshold": _rule_row(
                    fixed_res, "R2", lagged, lagged.jeonse_ratio.ge(fixed)
                ),
                "R2_updating_threshold": _rule_row(upd_res, "R2", upd, upd.jeonse_ratio.ge(0.0)),
            }
            results[name]["costs"][cost] = block
            for rule, r in block.items():
                ci = r["ci_95"]
                rows.append({"scope": name, "cost": cost, "rule": rule, **{k: v for k, v in r.items() if k != "ci_95"},
                             "ci_lo": ci[0] if ci else None, "ci_hi": ci[1] if ci else None})  # fmt: skip
    test = thresholds[thresholds.month.between(*TEST)].threshold
    result = {
        "definitions": {
            "updating_rule": f"전세가율[t−1] ≥ threshold_t, threshold_t = t−{WINDOW}~t−1의 25개 구 전세가율 중앙값",
            "fixed_rule": f"전세가율[t−1] ≥ {fixed} (12b의 학습 기간 중앙값, 12c L=1과 같음)",
            "sample_costs_bootstrap": "12c L=1과 같은 행, 비용 C1(주)·S1·S2, 월 평균 24개월 이동 블록 부트스트랩 2000회, seed 42",
            "window_data": "36개월 창은 2011-01부터의 패널(동결된 build_history_panel로 같은 원자료에서 만든 것)로 채워 2014년 매수월도 창이 꽉 찹니다. 2014-01 이후 전세가율은 동결 패널과 같습니다(jeonse_ratio_check).",
            "window_choice": "창 36개월은 보충 10에 미리 정한 값이고 다른 창은 돌리지 않았습니다.",
        },
        "fixed_threshold": fixed,
        "updating_threshold_summary": {"first": thresholds.threshold.iloc[0], "last": thresholds.threshold.iloc[-1],
                                       "min": float(thresholds.threshold.min()), "max": float(thresholds.threshold.max()),
                                       "mean_2022_2024": float(test.mean()) if len(test) else None,
                                       "min_window_months": int(thresholds.window_months.min())},  # fmt: skip
        "jeonse_ratio_check": jeonse_check(panel, panel_long),
        "results": results,
        "reading": "고정 임계와 갱신 임계를 나란히 적고, 항상 매수와의 차이 구간이 0을 포함하는지로 읽습니다.",
    }  # fmt: skip
    return result, {"rules_updating.csv": pd.DataFrame(rows), "thresholds.csv": thresholds}, frames


def equity_block(
    frame: pd.DataFrame, gain: pd.Series, buy: pd.Series, base: pd.Series | None, e: float
) -> dict:
    """Equity-view metrics of one rule (``base`` = always-buy gains on the same rows, or None)."""
    bought = gain[buy]
    paired = None if base is None else _paired(frame, (gain - base) / e)
    return {
        "rows": len(gain), "buy_share": float(buy.mean()),
        "mean_net_gain_pp": float(gain.mean()),
        "mean_equity_return_pct": float(gain.mean() / e),
        "mean_equity_return_among_buys_pct": float(bought.mean() / e) if len(bought) else None,
        "loss_probability_among_buys": float((bought < 0).mean()) if len(bought) else None,
        "loss_probability_all": float((gain < 0).mean()),
        "p10_net_gain_pp_all": float(gain.quantile(0.1)),
        "p10_equity_return_pct_all": float(gain.quantile(0.1) / e),
        "p10_net_gain_pp_among_buys": float(bought.quantile(0.1)) if len(bought) else None,
        "p10_equity_return_pct_among_buys": float(bought.quantile(0.1) / e) if len(bought) else None,
        "diff_vs_always_buy_equity_pct": None if paired is None else paired["mean_difference_pp"],
        "ci_95": None if paired is None else paired["ci_95"],
        "status": None if paired is None else paired["status"],
    }  # fmt: skip


def run_12e(frames: dict, fixed: float) -> tuple[dict, dict]:
    """``frames[scope] = (lagged, updating)`` from 12d. Cost C1 only."""
    out, rows = {}, []
    for name, (lagged, upd) in frames.items():
        buys = {
            "R0_always_buy": pd.Series(True, index=lagged.index),
            "R1_always_wait": pd.Series(False, index=lagged.index),
            "R2_fixed_threshold": lagged.jeonse_ratio.ge(fixed),
            "R2_updating_threshold": upd.jeonse_ratio.ge(0.0),
            "R4_warning": lagged.warnings.lt(WARNING_MIN_COUNT),
        }
        gains = {rule: net_gain(lagged, "C1", buy) for rule, buy in buys.items()}
        base = gains["R0_always_buy"]
        out[name] = {}
        for e in EQUITY:
            block = {}
            for rule, gain in gains.items():
                buy = buys[rule]
                block[rule] = equity_block(
                    lagged, gain, buy, None if rule == "R0_always_buy" else base, e
                )
                ci = block[rule]["ci_95"]
                rows.append({"scope": name, "equity_share": e, "rule": rule,
                             **{k: v for k, v in block[rule].items() if k != "ci_95"},
                             "ci_lo": ci[0] if ci else None, "ci_hi": ci[1] if ci else None})  # fmt: skip
            out[name][str(e)] = block
    result = {
        "definitions": {
            "cost_signals": "비용 C1, 신호 L = 1(12c와 같은 행), 통념 고정·갱신은 12d와 같음",
            "equity_return": "자기자본 수익률(%) = 순이득(가격 대비 %p) ÷ e, e = 0.3(주)·0.2·0.5",
            "loss_probability": "순이득 < 0인 비율: 매수한 구·월 중, 그리고 전체 구·월 중(대기는 0이라 손해 아님)",
            "p10": "순이득의 하위 10% 값(전체 구·월, 대기 = 0)과 매수한 구·월만의 값; 가격 대비 %p와 자기자본 대비 %",
            "interval": "항상 매수와의 평균 차이에만 12c와 같은 24개월 블록 부트스트랩(자기자본 대비 %로 나눈 차이)",
        },
        "not_modelled": NOT_MODELLED,
        "results": out,
    }  # fmt: skip
    return result, {"equity_view.csv": pd.DataFrame(rows)}
