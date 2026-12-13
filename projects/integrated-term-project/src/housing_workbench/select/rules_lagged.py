"""12c: the 12b buy-rule comparison with the rule signals shifted back by L months (보충 9 item 1).

12b builds the conventional rule's jeonse ratio and the warning rule's 6-month price rise from the
month-t district median, the same median the 24-month outcome starts from. 12c moves only the
signals back: R2 uses the jeonse ratio at t-L against 12b's threshold; R4 uses (a) the jeonse ratio
at t-L below its previous-36-month mean, (b) the base rate at t above t-6 (unshifted; it is not a
price), (c) the 6-month price rise ending at t-L above 10%. Outcome, costs (C1 main, S1, S2), scope,
24-month month-level block bootstrap and seed are 12b's (its functions are imported, not copied).
L = 1 is the main analysis, L = 2 the sensitivity and L = 0 must reproduce 12b.
"""

from __future__ import annotations

import json

import pandas as pd

from housing_workbench.integrated.frozen import compare_values
from housing_workbench.proposal_run.rule_comparison import (
    COSTS,
    RULES,
    WARNING_MIN_COUNT,
    by_warning_count,
    evaluate,
    warning_signals,
)
from housing_workbench.select.common import PUBLISHED, zero_reading

LAGS = (0, 1, 2)
TOL = 5e-4


def lagged_signals(panel: pd.DataFrame, lag: int) -> pd.DataFrame:
    """Per district and month t: jeonse ratio and price-based warnings taken at t - lag."""
    panel = panel.astype({"gu_code": str})
    base = panel[["gu_code", "month", "jeonse_ratio"]].merge(
        warning_signals(panel)[["gu_code", "month", "w_jeonse", "w_surge"]],
        on=["gu_code", "month"],
        how="left",
        validate="one_to_one",
    )
    base["month"] = (pd.PeriodIndex(base.month, freq="M") + lag).astype(str)
    return base.rename(columns={"jeonse_ratio": "jeonse_ratio_signal"})


def lag_frame(frame: pd.DataFrame, panel: pd.DataFrame, lag: int) -> tuple[pd.DataFrame, int]:
    """12b frame with R2/R4 signals from t - lag; rows without a t - lag jeonse ratio are dropped."""
    keep = [
        c for c in frame.columns if c not in ("jeonse_ratio", "w_jeonse", "w_surge", "warnings")
    ]
    out = frame[keep].merge(lagged_signals(panel, lag), on=["gu_code", "month"], how="left",
                            validate="one_to_one")  # fmt: skip
    usable = out.jeonse_ratio_signal.notna()
    out = out.loc[usable].rename(columns={"jeonse_ratio_signal": "jeonse_ratio"}).copy()
    for col in ("w_jeonse", "w_surge"):
        out[col] = out[col].fillna(0).astype(int)
    out["warnings"] = out.w_jeonse + out.w_rate + out.w_surge
    return out.reset_index(drop=True), int((~usable).sum())


def flatten(result: dict, **keys) -> list[dict]:
    rows = []
    for cost, block in result["costs"].items():
        for rule, r in block["rules"].items():
            if "mean_net_gain_pp" not in r:
                continue
            paired = r.get("vs_always_buy") or {}
            ci = paired.get("ci_95")
            rows.append({**keys, "cost": cost, "rule": rule, "rows": r["rows"],
                         "mean_net_gain_pp": r["mean_net_gain_pp"], "buy_share": r["buy_share"],
                         "loss_share_among_buys": r["loss_share_among_buys"],
                         "diff_vs_always_buy_pp": paired.get("mean_difference_pp"),
                         "ci_lo": ci[0] if ci else None, "ci_hi": ci[1] if ci else None,
                         "nonoverlap_blocks": paired.get("effective_nonoverlap_blocks"),
                         "status": paired.get("status"), "reading": zero_reading(ci) if paired else None})  # fmt: skip
    return rows


def run(panel: pd.DataFrame, scopes: dict[str, tuple[pd.DataFrame, bool]], threshold: float,
        published: dict | None = None) -> tuple[dict, dict]:  # fmt: skip
    """``scopes`` = 12b's {name: (frame, has_model)}; ``published`` = 12b result.json (for L = 0)."""
    if published is None:
        published = json.loads(
            (PUBLISHED / "12b_rule_comparison/result.json").read_text(encoding="utf-8")
        )
    results, rows, dropped, warn = {}, [], [], {}
    for lag in LAGS:
        results[lag] = {}
        for name, (frame, model) in scopes.items():
            lagged, lost = lag_frame(frame, panel, lag)
            costs = {c: evaluate(lagged, c, threshold, model) for c in COSTS}
            results[lag][name] = {
                "rows": len(lagged),
                "months": int(lagged.month.nunique()),
                "costs": costs,
            }
            dropped.append({"lag": lag, "scope": name, "rows_12b": len(frame), "rows_used": len(lagged),
                            "rows_dropped_by_lag": lost,
                            "first_month": lagged.month.min(), "last_month": lagged.month.max()})  # fmt: skip
            rows += flatten(results[lag][name], lag=lag, scope=name)
            if lag == 1:
                warn[name] = by_warning_count(lagged)
    # L = 0 must give 12b's numbers.
    mine = {
        name: {"rows": r["rows"], "months": r["months"], "costs": r["costs"]}
        for name, r in results[0].items()
    }
    count, bad = compare_values(published["scopes"], mine)
    numeric = _numbers(published["scopes"], mine)
    check = {"values_compared": count, "mismatches": bad, "max_abs_difference": max(numeric, default=0.0),
             "tolerance": TOL, "passed": not bad}  # fmt: skip
    if not check["passed"]:
        raise SystemExit(
            f"12c L=0이 12b를 재현하지 못했습니다: {json.dumps(bad[:5], ensure_ascii=False)}"
        )
    table = pd.DataFrame(rows)
    changed = reading_changes(table)
    result = {
        "definitions": {
            "signals": "R2: 전세가율[t−L] ≥ 12b 임계(학습 기간 중앙값). R4: (a) 전세가율[t−L] < 그 앞 36개월 평균(6개월 이상), (b) 기준금리[t] > 기준금리[t−6], (c) 가격[t−L]/가격[t−L−6] − 1 > 10%; 2개 이상이면 대기",
            "lags": "L = 1 주 분석, L = 2 민감도, L = 0은 12b 재현 확인",
            "same_as_12b": "결과 변수, 비용(C1 주, S1·S2), 표본 범위, 월 평균 24개월 이동 블록 부트스트랩 2000회, seed 42",
            "reading": "항상 매수와의 차이 구간이 0을 포함하는지",
            "dropped_rows": "t−L의 전세가율이 없는 행(패널 첫 L개월 등)은 뺌. t−L 이전 가격이 없으면 경고 (a)·(c)는 꺼짐(12b와 같은 규칙)",
            "warning_min_count": WARNING_MIN_COUNT,
            "rules": list(RULES),
        },
        "conventional_threshold": threshold,
        "reproduction_check_L0": check,
        "rows_by_lag": dropped,
        "results": {str(lag): r for lag, r in results.items()},
        "by_warning_count_C1_L1": warn,
        "reading_changes_vs_12b": changed,
        "note": "L = 1 값이 인용하는 값이고, 12b 값(L = 0)은 '신호를 같은 달 가격으로 만든 원 계산'입니다. 투자 권유가 아닙니다.",
    }
    files = {"rules_by_lag.csv": table, "rows_by_lag.csv": pd.DataFrame(dropped)}
    files.update(
        {f"by_warning_count_C1_L1_{name}.csv": pd.DataFrame(v) for name, v in warn.items()}
    )
    return result, files


def _numbers(a, b) -> list[float]:
    """Absolute differences of every numeric leaf pair (for the reported maximum)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in a if k in b for x in _numbers(a[k], b[k])]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for u, v in zip(a, b, strict=True) for x in _numbers(u, v)]
    if isinstance(a, int | float) and isinstance(b, int | float) and not isinstance(a, bool):
        return [abs(a - b)]
    return []


def reading_changes(table: pd.DataFrame) -> list[dict]:
    """Rule, scope and cost whose interval reading differs between L = 0 (12b) and L = 1 or 2."""
    t = table[table.rule.ne("R0")]
    base = t[t.lag.eq(0)].set_index(["scope", "cost", "rule"]).reading
    out = []
    for lag in (1, 2):
        other = t[t.lag.eq(lag)].set_index(["scope", "cost", "rule"]).reading
        for key, value in other.items():
            if key in base.index and base[key] != value:
                out.append({"lag": lag, "scope": key[0], "cost": key[1], "rule": key[2],
                            "reading_12b": base[key], "reading_lagged": value})  # fmt: skip
    return out
