"""12b: buy-rule comparison on one panel and one cost basis (plan supplement 5, post hoc, exploratory).

Rules R0 always buy, R1 always wait, R2 conventional jeonse-ratio, R3 stage-12 XGBoost+news model
(holdout only), R4 teammate B's three-warning-signal rule (defined post hoc by B). Aggregates only.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.diagnostics import monthly_block_bootstrap
from housing_workbench.plan_tests import (
    KPI_ASSUMPTIONS,
    PRIMARY_MODEL,
    break_even_pct,
    conventional_threshold,
    nonoverlap_blocks,
)
from housing_workbench.proposal_run import config
from housing_workbench.validation import price_labels

HOLDING_TAX_PCT = 0.4  # teammate B's assumption
BROKERAGE_DIFF_PCT = 0.3  # teammate B's assumption
ACQUISITION_BRACKETS = ((60_000, 1.1), (90_000, 2.2))  # price of 84 m2 in 만원; above: 3.3
ACQUISITION_TOP_PCT = 3.3
WARNING_MIN_PERIODS = 6  # B's notebook: rolling(36, min_periods=6)
WARNING_MIN_COUNT = 2
COSTS = ("C1", "S1", "S2")
RULES = ("R0", "R1", "R2", "R3", "R4")
EXPECTED = {
    "mae_pp": 44.489,
    "rows": 748,
    "model_buys": 748,
    "conventional_buys": 9,
    "actual_buy": 0.623,
}


def acquisition_tax_pct(price_per_m2) -> np.ndarray:
    price84 = np.asarray(price_per_m2, float) * KPI_ASSUMPTIONS["area_m2"]
    return np.where(
        price84 <= ACQUISITION_BRACKETS[0][0],
        ACQUISITION_BRACKETS[0][1],
        np.where(
            price84 <= ACQUISITION_BRACKETS[1][0], ACQUISITION_BRACKETS[1][1], ACQUISITION_TOP_PCT
        ),
    )


def add_costs(frame: pd.DataFrame) -> pd.DataFrame:
    """Adds S2 (stage-12 break-even), C1 (S2 + holding tax + brokerage) and S1 (C1 + acquisition tax)."""
    out = frame.copy()
    out["S2"] = [
        break_even_pct(p, j, r)
        for p, j, r in zip(out.price_per_m2, out.jeonse_per_m2, out.base_rate, strict=True)
    ]
    out["C1"] = out["S2"] + HOLDING_TAX_PCT + BROKERAGE_DIFF_PCT
    out["S1"] = out["C1"] + acquisition_tax_pct(out.price_per_m2)
    return out


def warning_signals(panel: pd.DataFrame) -> pd.DataFrame:
    """Teammate B's three warning signals per district-month, using only months <= t.

    (a) jeonse ratio < mean of the previous 36 months (month t excluded, >= 6 observed),
    (b) base rate > base rate 6 months earlier, (c) price change over the previous 6 months > 10%.
    Shifts are calendar-based; a missing earlier month makes the signal False.
    """
    months = pd.period_range(panel.month.min(), panel.month.max(), freq="M").astype(str)
    wide = {
        c: panel.pivot(index="month", columns="gu_code", values=c).reindex(months)
        for c in ("jeonse_ratio", "price_per_m2")
    }
    rate = panel.groupby("month").base_rate.first().reindex(months)
    mean36 = wide["jeonse_ratio"].shift(1).rolling(36, min_periods=WARNING_MIN_PERIODS).mean()
    a = wide["jeonse_ratio"].lt(mean36)
    surge = 100 * (wide["price_per_m2"] / wide["price_per_m2"].shift(6) - 1)
    c = surge.gt(10)
    b = pd.DataFrame(
        {gu: rate.gt(rate.shift(6)) for gu in wide["jeonse_ratio"].columns}, index=months
    )
    out = pd.DataFrame(
        {
            "w_jeonse": a.stack(future_stack=True),
            "w_rate": b.stack(future_stack=True),
            "w_surge": c.stack(future_stack=True),
        }
    ).astype(int)
    out["warnings"] = out.sum(axis=1)
    out.index.names = ["month", "gu_code"]
    return out.reset_index()


def rule_signals(frame: pd.DataFrame, cost: str, threshold: float, model: bool) -> dict:
    """Buy signals per rule for one cost basis. R3 only when ``y_pred`` is available."""
    buys = {
        "R0": pd.Series(True, index=frame.index),
        "R1": pd.Series(False, index=frame.index),
        "R2": frame.jeonse_ratio.ge(threshold),
        "R4": frame.warnings.lt(WARNING_MIN_COUNT),
    }
    if model:
        buys["R3"] = frame.y_pred.ge(frame[cost])
    return buys


def net_gain(frame: pd.DataFrame, cost: str, buy: pd.Series) -> pd.Series:
    return (frame.y_true - frame[cost]).where(buy, 0.0)


def _paired(frame: pd.DataFrame, difference: pd.Series) -> dict:
    monthly = difference.groupby(frame.month).mean()
    blocks = nonoverlap_blocks(monthly.index, 24)
    out = {"mean_difference_pp": float(difference.mean()), "effective_nonoverlap_blocks": blocks,
           "ci_95": None, "status": "insufficient_blocks"}  # fmt: skip
    if blocks >= 5:
        boot = monthly_block_bootstrap(monthly, block_months=24, seed=config.SEED)
        out.update(ci_95=boot["ci_95"], status=boot["status"])
    return out


def evaluate(frame: pd.DataFrame, cost: str, threshold: float, model: bool) -> dict:
    buys = rule_signals(frame, cost, threshold, model)
    base = net_gain(frame, cost, buys["R0"])
    rules = {}
    for name in RULES:
        if name not in buys:
            rules[name] = {"status": "not_available_outside_holdout"}
            continue
        buy = buys[name]
        gain = net_gain(frame, cost, buy)
        bought = frame.loc[buy]
        rules[name] = {
            "rows": len(frame),
            "months": int(frame.month.nunique()),
            "mean_net_gain_pp": float(gain.mean()),
            "buy_share": float(buy.mean()),
            "loss_share_among_buys": float((bought.y_true < bought[cost]).mean()) if len(bought) else None,
            "vs_always_buy": None if name == "R0" else _paired(frame, gain - base),
        }  # fmt: skip
    return {"actual_buy_share": float(frame.y_true.ge(frame[cost]).mean()), "rules": rules}


def by_purchase_year(frame: pd.DataFrame) -> list[dict]:
    rows = []
    for year, part in frame.groupby(frame.month.str[:4]):
        rows.append(
            {
                "purchase_year": year,
                "rows": len(part),
                "mean_realized_change_pp": float(part.y_true.mean()),
                "mean_cost_pp": float(part.C1.mean()),
                "share_buy_beat_cost": float(part.y_true.ge(part.C1).mean()),
                "share_two_or_more_warnings": float(part.warnings.ge(WARNING_MIN_COUNT).mean()),
            }
        )
    return rows


def by_warning_count(frame: pd.DataFrame) -> list[dict]:
    return [
        {
            "warnings": int(k),
            "rows": len(part),
            "loss_share_C1": float(part.y_true.lt(part.C1).mean()),
            "mean_net_gain_if_bought_pp": float((part.y_true - part.C1).mean()),
        }
        for k, part in frame.groupby("warnings")
    ]


def build_frames(
    panel: pd.DataFrame, holdout_fit: dict
) -> tuple[pd.DataFrame, pd.DataFrame, float]:
    """(all-scope rows, holdout rows with y_pred, training-period conventional threshold)."""
    labels = price_labels(panel, config.HORIZON, config.REPORTING_LAG)
    train_end = holdout_fit["context"]["train_end"]
    threshold = conventional_threshold(labels, train_end)["threshold"]
    keys = ["gu_code", "month"]
    cols = ["price_per_m2", "jeonse_per_m2", "jeonse_ratio", "base_rate"]
    base = labels[[*keys, "target"]].rename(columns={"target": "y_true"}).astype({"gu_code": str})
    base = base.merge(
        panel.astype({"gu_code": str})[[*keys, *cols]], on=keys, how="left", validate="one_to_one"
    )
    base = base.merge(
        warning_signals(panel.astype({"gu_code": str})), on=keys, how="left", validate="one_to_one"
    )
    usable = base[["y_true", *cols]].notna().all(axis=1) & base.jeonse_per_m2.gt(0)
    usable &= base.month.between("2014-01", config.TEST_END)
    allf = add_costs(base.loc[usable]).reset_index(drop=True)
    preds = holdout_fit["predictions"]
    preds = preds.loc[preds.model.eq(PRIMARY_MODEL[0]) & preds.feature_group.eq(PRIMARY_MODEL[1])]
    hold = preds.astype({"gu_code": str})[[*keys, "y_pred"]].merge(
        allf, on=keys, how="inner", validate="one_to_one"
    )
    return allf, hold, threshold


def main(argv: list[str] | None = None) -> int:
    import argparse
    import tempfile

    from housing_workbench.proposal_run.data import stage_data
    from housing_workbench.proposal_run.prediction import holdout
    from housing_workbench.proposal_run.preparation import stage_features, stage_text

    parser = argparse.ArgumentParser(
        prog="python -m housing_workbench.proposal_run.rule_comparison"
    )
    parser.add_argument(
        "--out", type=Path, default=Path("artifacts/proposal-run-v1/12b_rule_comparison")
    )
    args = parser.parse_args(argv)
    if (args.out / "result.json").exists():
        raise SystemExit(f"이미 결과가 있습니다: {args.out}")
    ctx: dict = {"results": {}}
    with tempfile.TemporaryDirectory() as tmp:
        stage_data(ctx, Path(tmp))
        stage_features(ctx, Path(tmp))
        stage_text(ctx, Path(tmp))
    fit = holdout(ctx)
    allf, hold, threshold = build_frames(ctx["panel"], fit)

    metrics = fit["metrics"]
    mae = float(
        metrics.loc[
            metrics.model.eq(PRIMARY_MODEL[0]) & metrics.feature_group.eq(PRIMARY_MODEL[1]),
            "mae_pp",
        ].iloc[0]
    )
    s2 = hold.S2
    repro = {
        "holdout_xgboost_b1_mae_pp": mae,
        "rows": len(hold),
        "model_buys_s2": int(hold.y_pred.ge(s2).sum()),
        "conventional_buys": int(hold.jeonse_ratio.ge(threshold).sum()),
        "actual_buy_share_s2": float(hold.y_true.ge(s2).mean()),
        "expected": EXPECTED,
    }
    repro["passed"] = bool(
        abs(mae - EXPECTED["mae_pp"]) < 5e-4
        and repro["rows"] == EXPECTED["rows"]
        and repro["model_buys_s2"] == EXPECTED["model_buys"]
        and repro["conventional_buys"] == EXPECTED["conventional_buys"]
        and abs(repro["actual_buy_share_s2"] - EXPECTED["actual_buy"]) < 5e-4
    )
    if not repro["passed"]:
        raise SystemExit(f"재현 검사 실패: {json.dumps(repro, ensure_ascii=False)}")

    scopes = {
        "holdout_2022-01_2024-10": (hold, True),
        "all_2014-01_2024-10": (allf, False),
    }
    result = {
        "stage": {"slug": "12b_rule_comparison", "title": "매수 규칙 비교 (보충 5, 사후·탐색적)"},
        "costs": {
            "unit": "매수가 대비 %, 2년",
            "C1": "12단계 손익분기(plan_tests.break_even_pct) + 보유세 0.4 + 중개 수수료 차이 0.3 (뒤 두 값은 팀원B의 가정). 취득세는 양쪽이 내므로 제외",
            "S1": "C1 + 매수 쪽 취득세. 구간은 팀원B 노트북의 가정: 84㎡ 가격 6억 이하 1.1, 9억 이하 2.2, 초과 3.3",
            "S2": "12단계 손익분기만(이자 차이)",
            "kpi_assumptions": KPI_ASSUMPTIONS,
            "holding_tax_pct": HOLDING_TAX_PCT,
            "brokerage_diff_pct": BROKERAGE_DIFF_PCT,
            "acquisition_brackets_won_man_84m2": [list(b) for b in ACQUISITION_BRACKETS]
            + [[None, ACQUISITION_TOP_PCT]],
        },
        "rules": {
            "R0": "항상 매수",
            "R1": "항상 대기(순이득 0)",
            "R2": "전세가율 ≥ 학습 기간 전 구 전세가율 중앙값이면 매수(12단계와 같음)",
            "R3": "XGBoost + 뉴스(B1) 예측 ≥ 해당 비용 기준이면 매수. 시험 구간에서만 계산",
            "R4": "팀원B의 경고 신호 세 개 중 2개 이상이면 대기: (a) 전세가율 < 직전 36개월 평균(당월 제외, 관측 6개월 이상 필요: 팀원B 노트북의 min_periods=6, 계획서에 없는 세부), (b) 기준금리 > 6개월 전, (c) 직전 6개월 가격 변동률 > 10%. 값이 없으면 신호 꺼짐",
            "net_gain": "매수면 실현 변동률 − 비용, 대기면 0",
            "loss_share_among_buys": "매수 권고 중 실현 변동률 < 비용인 비율",
            "paired_difference": "규칙 − 항상 매수의 구·월 평균 순이득 차이. 같은 달 구를 묶은 24개월 이동 블록 부트스트랩 2000회 seed 42, 겹치지 않는 블록 5개 미만이면 insufficient_blocks",
        },
        "conventional_threshold": {
            "train_end": fit["context"]["train_end"],
            "median_jeonse_ratio": threshold,
        },
        "reproduction_checks": repro,
        "scopes": {},
        "by_purchase_year_C1": by_purchase_year(allf),
        "by_warning_count_C1": {
            name: by_warning_count(frame) for name, (frame, _) in scopes.items()
        },
        "notes": [
            "R4는 팀원B가 2020~2022년 결과를 본 뒤 사후에 정의한 규칙이어서, 여기서 R4의 성적은 표본 내 성적입니다.",
            "2011~2013년 자료는 이 실행 환경에 없어 팀원B가 본 2011~2012년 손해 구간은 다시 확인하지 못했습니다. 이 분석은 2014-01~2024-10 매수 시점만 다룹니다.",
            "R2의 임계값은 2014-01~2019-11 학습 기간에서 정했으므로, 전체 범위에서는 학습 기간 행에 대해 표본 내입니다.",
            "탐색적 분석이며 확증이 아닙니다. 투자 권유가 아닙니다.",
        ],
    }
    for name, (frame, model) in scopes.items():
        result["scopes"][name] = {
            "rows": len(frame),
            "months": int(frame.month.nunique()),
            "costs": {c: evaluate(frame, c, threshold, model) for c in COSTS},
        }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1, default=str, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(repro, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
