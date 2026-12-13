"""06x (RQ1 24-month comparison from 2011) and 12f (rule comparison from 2011-07) — 보충 11.

Both use the 2011-01..2026-10 panel built with the unchanged panel builder (as in 12d); its prices
and jeonse ratios are checked equal to the frozen panel from 2014-01.

06x: outcome = Seoul monthly mean of the 25 districts' 24-month-ahead change (stage 06's outcome),
purchase months 2011-01..2024-10. Sentiment = the direction and event-study analysis's committed
monthly indices (``poc/out/lag2007/monthly_index.csv``: ``tone_rule`` main, ``tone_ax`` second),
sign rule (> 0 optimistic, < 0 pessimistic, 0 or missing dropped), index of month t. The test is
stage 06's own function (``news_inference.news_direction_test``, imported unchanged) with the index
in the news-tone column. Pre-fixed sensitivities: (가) rule index without months having fewer than 5
directional articles; (나) purchase months 2014-01..2024-10 and agreement with stage 06's dictionary
index (recomputed from the frozen panel as stage 06 does: monthly mean of the district tones).

12f: the supplement-8 12b-extension sample (purchase months 2011-07..2024-10, ``integrated.rule_ext``)
with L = 1 signals (12c), the updating 36-month threshold (12d; at least 12 months in the window,
otherwise the month is left out of the updating rule's evaluation) and the equity view at e = 0.3
(12e). Costs C1 main, S1/S2; 24-month month-level block bootstrap; loss share by purchase year.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.integrated import rule_ext
from housing_workbench.news_inference import news_direction_test
from housing_workbench.proposal_run import config as frozen
from housing_workbench.proposal_run.rule_comparison import (
    COSTS,
    WARNING_MIN_COUNT,
    evaluate,
    net_gain,
)
from housing_workbench.select.common import zero_reading
from housing_workbench.select.rules_lagged import lag_frame
from housing_workbench.select.updating import equity_block, updating_thresholds, with_updating

INDEX_FILE = "poc/out/lag2007/monthly_index.csv"
INDICES = {"rule": "tone_rule", "ax": "tone_ax"}
MIN_DIRECTIONAL = 5
NARROW = ("2014-01", "2024-10")
MIN_WINDOW = 12
EQUITY = 0.3


def panel_check(panel: pd.DataFrame, panel_long: pd.DataFrame) -> dict:
    """The 2011 panel's price and jeonse ratio must equal the frozen panel from 2014-01."""
    out = {}
    for col in ("price_per_m2", "jeonse_ratio"):
        a = panel.astype({"gu_code": str}).set_index(["gu_code", "month"])[col]
        b = (
            panel_long.astype({"gu_code": str})
            .set_index(["gu_code", "month"])[col]
            .reindex(a.index)
        )
        same = bool((a.isna() == b.isna()).all())
        diff = float(np.nanmax(np.abs(a.to_numpy() - b.to_numpy())))
        out[col] = {
            "same_missing_pattern": same,
            "max_abs_difference": diff,
            "identical": same and diff < 1e-12,
        }
    out["identical"] = all(v["identical"] for v in out.values() if isinstance(v, dict))
    return out


# --------------------------------------------------------------------------- 06x


def load_index(m_dir: Path) -> pd.DataFrame:
    d = pd.read_csv(m_dir / INDEX_FILE)
    return d.rename(columns={"ym": "month"})


def with_tone(panel_long: pd.DataFrame, tone: pd.Series) -> pd.DataFrame:
    """Panel whose news_tone is the monthly index (same value for every district); others dropped."""
    out = panel_long.drop(columns=["news_tone"]).copy()
    out["news_tone"] = out.month.map(tone)
    return out


def rq1(panel_long: pd.DataFrame, tone: pd.Series, as_of: str, start: str | None = None) -> dict:
    p = with_tone(panel_long, tone)
    if start:
        p = p[p.month.ge(start)].reset_index(drop=True)
    r = news_direction_test(p, horizon=frozen.HORIZON, reporting_lag=frozen.REPORTING_LAG, as_of_month=as_of,
                            seed=frozen.SEED)  # fmt: skip
    r.pop("qq_points", None)
    d, pval, ci = r.get("cohens_d"), r.get("welch_p_naive"), r.get("block_ci_95")
    r["decision"] = {
        "criterion": "Welch p < 0.05 이고 |d| ≥ 0.2 (06단계와 같음)",
        "reject_h0": bool(pval is not None and pval < 0.05 and d is not None and abs(d) >= 0.2),
        "block_ci_reading": zero_reading(ci) if ci else "구간 없음",
    }
    return r


def sign(series: pd.Series) -> pd.Series:
    return np.sign(series).map({1.0: "낙관", -1.0: "비관", 0.0: "0"})


def agreement(index: pd.Series, dictionary: pd.Series, months) -> dict:
    a, b = sign(index.reindex(months)), sign(dictionary.reindex(months))
    both = a.notna() & b.notna()
    directional = both & a.isin(["낙관", "비관"]) & b.isin(["낙관", "비관"])
    return {
        "months": len(months), "months_both_available": int(both.sum()),
        "share_same_class": float((a[both] == b[both]).mean()) if both.any() else None,
        "months_both_directional": int(directional.sum()),
        "share_same_direction": float((a[directional] == b[directional]).mean()) if directional.any() else None,
    }  # fmt: skip


def reproduces_stage06(check: dict) -> dict:
    """The dictionary-index run from 2014-01 must give stage 06's published numbers."""
    import json

    from housing_workbench.select.common import PUBLISHED

    ref = json.loads((PUBLISHED / "06_rq1/result.json").read_text(encoding="utf-8"))
    keys = ["positive_months", "negative_months", "difference_pp", "cohens_d", "welch_p_naive",
            "mann_whitney_p_naive", "effective_nonoverlap_blocks"]  # fmt: skip
    diffs = {k: abs(float(check[k]) - float(ref[k])) for k in keys}
    ci = [abs(a - b) for a, b in zip(check["block_ci_95"], ref["block_ci_95"], strict=True)]
    return {
        "max_abs_difference": max([*diffs.values(), *ci]),
        "passed": max([*diffs.values(), *ci]) < 1e-9,
    }


def run_06x(
    panel: pd.DataFrame, panel_long: pd.DataFrame, m_dir: Path, as_of: str
) -> tuple[dict, dict]:
    idx = load_index(m_dir).set_index("month")
    from housing_workbench.integrated.c_events import monthly_tone

    dictionary = monthly_tone(panel)
    dictionary.index = dictionary.index.astype(str)
    results, rows = {}, []

    def record(name, r, **extra):
        results[name] = {**r, **extra}
        ci = r.get("block_ci_95") or [None, None]
        rows.append({"analysis": name, "status": r.get("status"), "available_months": r.get("available_months"),
                     "eligible_months": r.get("eligible_calendar_months"),
                     "optimistic_months": r.get("positive_months"), "pessimistic_months": r.get("negative_months"),
                     "optimistic_mean_pct": r.get("positive_mean_pct"), "pessimistic_mean_pct": r.get("negative_mean_pct"),
                     "difference_pp": r.get("difference_pp"), "ci_lo": ci[0], "ci_hi": ci[1],
                     "welch_p": r.get("welch_p_naive"), "cohens_d": r.get("cohens_d"),
                     "mann_whitney_p": r.get("mann_whitney_p_naive"),
                     "nonoverlap_blocks": r.get("effective_nonoverlap_blocks"),
                     "reject_h0": r.get("decision", {}).get("reject_h0")})  # fmt: skip

    for name, col in INDICES.items():
        record(
            f"{name}_2011",
            rq1(panel_long, idx[col], as_of),
            index=col,
            months=["2011-01", "2024-10"],
        )
    kept = idx["tone_rule"].where(idx["rule_n_directional"].ge(MIN_DIRECTIONAL))
    record("rule_2011_min5_directional", rq1(panel_long, kept, as_of), index="tone_rule",
           dropped_index_months=int((idx["rule_n_directional"] < MIN_DIRECTIONAL).sum()))  # fmt: skip
    months = pd.period_range(*NARROW, freq="M").astype(str)
    for name, col in INDICES.items():
        record(f"{name}_2014", rq1(panel_long, idx[col], as_of, start=NARROW[0]), index=col,
               agreement_with_stage06_dictionary_index=agreement(idx[col], dictionary, months))  # fmt: skip
    check = rq1(panel_long, dictionary, as_of, start=NARROW[0])
    record("stage06_dictionary_2014_check", check, index="06단계 사전 지수(동결 패널에서 다시 만든 월 평균)",
           reproduces_stage06=reproduces_stage06(check))  # fmt: skip
    result = {
        "definitions": {
            "outcome": "매수월 t의 서울 월 평균 24개월 뒤 ㎡당 중위가 변동률(06단계와 같음), 2011-01 패널",
            "sentiment": f"방향·사건연구 분석이 남긴 월별 지수({INDEX_FILE}): tone_rule(주), tone_ax(둘째). 부호 규칙(> 0 낙관, < 0 비관, 0·결측 제외), 매수월 t의 값",
            "test": "06단계의 함수(news_inference.news_direction_test)를 그대로 호출: 월 평균 차이, Welch, Cohen's d, Mann–Whitney, 24개월 블록 부트스트랩(가장 긴 연속 구간 기준 블록 5개 이상일 때), 겹치지 않는 24개월 구간 수",
            "sensitivity_ga": f"규칙 지수에서 방향 기사 수(rule_n_directional) {MIN_DIRECTIONAL}건 미만인 달을 결측으로 뺌",
            "sensitivity_na": "매수월 2014-01~2024-10으로 좁힘. 06단계 사전 지수와의 분류 일치율을 함께 적음",
            "dictionary_index": "06단계 사전 지수의 월 부호는 06단계가 저장하지 않아, 동결 패널(01단계)의 구별 논조를 06단계와 같이 월 평균해 다시 만듦. stage06_dictionary_2014_check는 그 지수로 같은 함수를 2014-01부터 돌린 값(06단계 결과와 같아야 함)",
            "reading": "구간이 0을 포함하면 '기간을 넓혀도 판단 불가'. 0을 벗어나면 방향과 함께 적되 다른 분석의 지수이고 사후 분석임을 붙임. 06단계 결과를 대체하지 않음",
        },
        "panel_check": panel_check(panel, panel_long),
        "results": results,
    }  # fmt: skip
    return result, {"rq1_from_2011.csv": pd.DataFrame(rows)}


# --------------------------------------------------------------------------- 12f


def _row(name: str, res: dict, rule: str) -> dict:
    r = res["rules"][rule]
    paired = r.get("vs_always_buy") or {}
    ci = paired.get("ci_95")
    return {"rule": name, "rows": r["rows"], "months": r["months"], "mean_net_gain_pp": r["mean_net_gain_pp"],
            "buy_share": r["buy_share"], "loss_share_among_buys": r["loss_share_among_buys"],
            "diff_vs_always_buy_pp": paired.get("mean_difference_pp"), "ci_95": ci,
            "nonoverlap_blocks": paired.get("effective_nonoverlap_blocks"), "status": paired.get("status"),
            "reading": zero_reading(ci) if paired else None}  # fmt: skip


def frames_12f(panel_long: pd.DataFrame) -> dict:
    """12f's frames: L=1 sample, the updating-rule rows (window of at least 12 months) and more."""
    frame, fixed = rule_ext.build_frame(panel_long)
    lagged, lost = lag_frame(frame, panel_long, 1)
    thresholds = updating_thresholds(panel_long, sorted(lagged.month.unique()))
    ok = thresholds[thresholds.window_months.ge(MIN_WINDOW)]
    sub = lagged[lagged.month.isin(ok.month)].reset_index(drop=True)
    return {"lagged": lagged, "lost": lost, "fixed": fixed, "ok": ok, "upd": with_updating(sub, ok),
            "excluded": lagged[~lagged.month.isin(ok.month)]}  # fmt: skip


def run_12f(panel_long: pd.DataFrame) -> tuple[dict, dict]:
    f = frames_12f(panel_long)
    lagged, lost, fixed, ok, upd, excluded = (
        f[k] for k in ("lagged", "lost", "fixed", "ok", "upd", "excluded")
    )
    results, rows = {}, []
    for cost in COSTS:
        res = evaluate(lagged, cost, fixed, False)
        res_u = evaluate(upd, cost, 0.0, False)
        block = {
            "R0_always_buy": _row("R0_always_buy", res, "R0"),
            "R1_always_wait": _row("R1_always_wait", res, "R1"),
            "R2_fixed_threshold": _row("R2_fixed_threshold", res, "R2"),
            "R4_warning": _row("R4_warning", res, "R4"),
            "R0_always_buy_on_updating_rows": _row("R0_always_buy_on_updating_rows", res_u, "R0"),
            "R2_updating_threshold": _row("R2_updating_threshold", res_u, "R2"),
        }
        results[cost] = block
        for r in block.values():
            ci = r["ci_95"]
            rows.append({"cost": cost, **{k: v for k, v in r.items() if k != "ci_95"},
                         "ci_lo": ci[0] if ci else None, "ci_hi": ci[1] if ci else None})  # fmt: skip
    buys = {
        "R0_always_buy": pd.Series(True, index=lagged.index),
        "R1_always_wait": pd.Series(False, index=lagged.index),
        "R2_fixed_threshold": lagged.jeonse_ratio.ge(fixed),
        "R4_warning": lagged.warnings.lt(WARNING_MIN_COUNT),
    }
    base = net_gain(lagged, "C1", buys["R0_always_buy"])
    equity = {rule: equity_block(lagged, net_gain(lagged, "C1", buy), buy, None if rule == "R0_always_buy" else base, EQUITY)
              for rule, buy in buys.items()}  # fmt: skip
    u_buy = upd.jeonse_ratio.ge(0.0)
    equity["R2_updating_threshold"] = equity_block(upd, net_gain(upd, "C1", u_buy), u_buy,
                                                   net_gain(upd, "C1", pd.Series(True, index=upd.index)), EQUITY)  # fmt: skip
    by_year = rule_ext.loss_by_year(lagged)
    result = {
        "definitions": {
            "sample": "보충 8의 12b 확장 표본(매수월 2011-07~2024-10, integrated.rule_ext.build_frame), 신호 L = 1(12c와 같은 방식, 2011년 패널로 계산)",
            "fixed_threshold": f"12b와 같은 임계 {fixed}(2014-01~2019-11 전세가율 중앙값)",
            "updating_threshold": f"t−36~t−1의 25개 구 전세가율 중앙값(12d). 창에 {MIN_WINDOW}개월 미만만 있는 달은 갱신 규칙 평가에서 뺌",
            "costs": "C1(주), S1, S2 (12b와 같음)",
            "interval": "규칙 − 항상 매수의 월 평균 차이, 24개월 이동 블록 부트스트랩 2000회 seed 42",
            "equity": f"비용 C1, 자기자본 {EQUITY}: 12e와 같은 지표. 갱신 규칙은 그 규칙을 평가한 달들 안에서 항상 매수와 비교",
            "loss_by_year": "매수 연도별 손해 비율(실현 변동률 < 비용), C1과 S1, 12f 표본",
        },
        "rows_dropped_by_lag": lost,
        "rows": len(lagged),
        "months": [lagged.month.min(), lagged.month.max(), int(lagged.month.nunique())],
        "updating_threshold": {
            "months_left_out": sorted(excluded.month.unique().tolist()),
            "months_left_out_count": int(excluded.month.nunique()),
            "rows_left_out": int(len(excluded)),
            "first_month_evaluated": ok.month.min(),
        },
        "results": results,
        "equity_C1_e0.3": equity,
        "loss_by_year": by_year.to_dict("records"),
        "not_modelled": "12e와 같음(대출 한도, 보증금 반환 위험, 단지와 구 중위가의 차이)",
    }  # fmt: skip
    eq_rows = [{"rule": k, **{a: b for a, b in v.items() if a != "ci_95"},
                "ci_lo": (v["ci_95"] or [None, None])[0], "ci_hi": (v["ci_95"] or [None, None])[1]} for k, v in equity.items()]  # fmt: skip
    return result, {"rules_from_2011.csv": pd.DataFrame(rows), "equity_from_2011.csv": pd.DataFrame(eq_rows),
                    "loss_by_year.csv": by_year}  # fmt: skip
