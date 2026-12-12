"""11 RQ3·세그먼트 오차, 12 KPI 사후 검증과 제안."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.metrics import adjusted_rand_score

from housing_workbench.clustering import cluster_districts
from housing_workbench.decision import compare_scenarios
from housing_workbench.diagnostics import _json_safe
from housing_workbench.plan_tests import (
    CLUSTER_TRAINING_END,
    KPI_ASSUMPTIONS,
    PRIMARY_MODEL,
    break_even_pct,
    conventional_threshold,
    kpi_evaluation,
    rq3_interaction_test,
)
from housing_workbench.proposal_run import config
from housing_workbench.proposal_run.modeling import get_clusters
from housing_workbench.proposal_run.prediction import holdout, rolling
from housing_workbench.proposal_s5 import (
    KPI_GRID,
    NO_DISCRIMINATION,
    _kpi_scope,
    build_samples,
    rate_regimes,
    ratio_table,
)
from housing_workbench.validation import price_labels

SEGMENT_DIMENSIONS = ("cluster_name", "rate_regime", "realized_regime")
EXAMPLE_PRICE_WON = 800_000_000


def stage_rq3_segments(ctx: dict, out: Path) -> dict:
    panel = ctx["panel"]
    clusters = get_clusters(ctx)
    rq3 = rq3_interaction_test(
        panel,
        pd.DataFrame(clusters["assignments"]),
        horizon=config.HORIZON,
        as_of_month=ctx["as_of_month"],
    )
    rq3.pop("coefficients", None)
    predictions = holdout(ctx)["predictions"]
    rates = panel.groupby("month").base_rate.first()
    regimes = rate_regimes(rates, sorted(predictions.month.unique()))
    samples = build_samples(predictions, clusters["assignments"], regimes)
    ratios = ratio_table(samples, dimensions=SEGMENT_DIMENSIONS)
    flagged = [r for r in ratios if r["verdict"].startswith("1.5배")]
    decline = [
        {k: r[k] for k in ("model", "feature_group", "rows", "mae_pp", "overall_mae_pp", "ratio")}
        for r in ratios
        if r["dimension"] == "realized_regime" and r["segment"] == "실현 하락"
    ]
    counts = pd.Series(regimes).value_counts()
    v1_types = cluster_districts(panel, training_end=CLUSTER_TRAINING_END, seed=config.SEED)
    mine = {str(a["gu_code"]): int(a["cluster"]) for a in clusters["assignments"]}
    theirs = {str(a["gu_code"]): int(a["cluster"]) for a in v1_types.get("assignments", [])}
    return _json_safe(
        {
            "rq3": {
                "model": "24개월 변동률 ~ 뉴스 논조 × 구 유형 + 가격·전세가율·기준금리·거래 수·직전 12개월 변동률 (Driscoll–Kraay)",
                "district_types_training_end": clusters["training_end_actual"],
                **rq3,
                "verdict": "유형별로 다름(p < 0.05)"
                if rq3["joint_wald"]["reject_null"]
                else "유형별 차이 근거 없음(p ≥ 0.05)",
                "limitation": "구·월 다수가 서울 논조로 대체돼 구별 변동이 작습니다. 같은 서울 지수에 대한 유형별 반응 차이로만 식별됩니다.",
            },
            "rq3_v1_cluster_check": {
                "v1_rq3_training_end": CLUSTER_TRAINING_END,
                "this_run_training_end": clusters["training_end_actual"],
                "v1_rq3_k": v1_types.get("selected_k"),
                "assignments_identical": mine == theirs,
                "adjusted_rand_index": float(
                    adjusted_rand_score(
                        [mine[k] for k in sorted(mine)], [theirs.get(k, 0) for k in sorted(mine)]
                    )
                ),
                "districts_differing": sorted(k for k in mine if mine.get(k) != theirs.get(k)),
            },
            "segments": {
                "dimensions": {
                    "cluster_name": "구 유형(07)",
                    "rate_regime": "원점 월 기준금리 6개월 변화 부호(인상기·동결기·인하기)",
                    "realized_regime": "실현 24개월 변동률 < 0이면 실현 하락",
                },
                "rate_regime_month_counts": {str(k): int(v) for k, v in counts.items()},
                "rule": "세그먼트 MAE ÷ 같은 모델·변수군 전체 MAE > 1.5면 범위로만 제시(원점 3개월 미만은 판정 보류)",
                "rows": ratios,
                "flagged": [
                    {k: r[k] for k in ("dimension", "segment", "model", "feature_group", "ratio")}
                    for r in flagged
                ],
                "decline_errors": decline,
            },
        }
    )


def _thresholds(ctx: dict) -> tuple[dict, dict]:
    frame = price_labels(ctx["panel"], config.HORIZON, config.REPORTING_LAG)
    fit = holdout(ctx)
    hold = conventional_threshold(frame, fit["context"]["train_end"])
    folds = {
        int(c["fold"]): {**conventional_threshold(frame, c["train_end"]), "fold": int(c["fold"])}
        for c in rolling(ctx)["contexts"]
    }
    return hold, folds


def _expected_vs_actual(predictions: pd.DataFrame, panel: pd.DataFrame) -> dict:
    rows = predictions.loc[
        predictions.model.eq(PRIMARY_MODEL[0]) & predictions.feature_group.eq(PRIMARY_MODEL[1])
    ].merge(
        panel[["gu_code", "gu", "month", "price_per_m2", "jeonse_per_m2", "base_rate"]],
        on=["gu_code", "gu", "month"],
        how="left",
    )
    rows = rows.dropna(subset=["price_per_m2", "jeonse_per_m2", "base_rate"])
    rows["break_even"] = [
        break_even_pct(p, j, r)
        for p, j, r in zip(rows.price_per_m2, rows.jeonse_per_m2, rows.base_rate, strict=True)
    ]
    rows["buy"] = rows.y_pred.ge(rows.break_even)
    rows["actual_buy"] = rows.y_true.ge(rows.break_even)
    by_year = []
    for year, part in rows.groupby(rows.month.str[:4]):
        by_year.append(
            {
                "origin_year": year,
                "rows": len(part),
                "mean_predicted_pct": float(part.y_pred.mean()),
                "mean_actual_pct": float(part.y_true.mean()),
                "mean_break_even_pct": float(part.break_even.mean()),
                "buy_signal_share": float(part.buy.mean()),
                "false_buy": int((part.buy & ~part.actual_buy).sum()),
                "missed_buy": int((~part.buy & part.actual_buy).sum()),
            }
        )
    district = rows.groupby("gu").buy.mean()
    advantage = (rows.y_true - rows.break_even).where(rows.buy, 0.0)
    return {
        "model": f"{PRIMARY_MODEL[0]} {PRIMARY_MODEL[1]}",
        "by_origin_year": by_year,
        "false_buy_total": int((rows.buy & ~rows.actual_buy).sum()),
        "missed_buy_total": int((~rows.buy & rows.actual_buy).sum()),
        "mean_realized_advantage_pp": float(advantage.mean()),
        "example_8eok_won": float(advantage.mean() / 100 * EXAMPLE_PRICE_WON),
        "district_buy_share": {
            "min": float(district.min()),
            "max": float(district.max()),
            "districts_never_buy": int(district.eq(0).sum()),
            "districts_always_buy": int(district.eq(1).sum()),
        },
    }


def _today(panel: pd.DataFrame) -> dict:
    """Break-even 24-month change for a Seoul-median 84㎡ home in the last panel month."""
    last = panel.loc[panel.month.eq(panel.month.max())]
    price, jeonse = float(last.price_per_m2.median()), float(last.jeonse_per_m2.median())
    rate = float(last.base_rate.iloc[0])
    area = KPI_ASSUMPTIONS["area_m2"]
    purchase = price * area * 10_000
    scenario = compare_scenarios(
        purchase_price=purchase,
        deposit=jeonse * area * 10_000,
        equity=purchase * KPI_ASSUMPTIONS["equity_share"],
        purchase_rate=rate + KPI_ASSUMPTIONS["loan_spread_pp"],
        rent_rate=rate + KPI_ASSUMPTIONS["loan_spread_pp"],
        months=KPI_ASSUMPTIONS["months"],
    )
    return {
        "month": str(last.month.iloc[0]),
        "seoul_median_price_per_m2": price,
        "seoul_median_jeonse_per_m2": jeonse,
        "base_rate": rate,
        "break_even_pct": float(break_even_pct(price, jeonse, rate)),
        "extra_buy_cost_won": float(scenario.extra_buy_cost),
        "note": "25개 구 중위값의 중위값, 84㎡, 자기자본 30%, 대출 금리 = 기준금리 + 1.5%p, 단리 24개월. 세금·거래비용 제외",
    }


def _grid(hold: pd.DataFrame, pooled: pd.DataFrame, panel: pd.DataFrame, thresholds: dict) -> dict:
    cells = []
    for equity in KPI_GRID["equity_share"]:
        for spread in KPI_GRID["loan_spread_pp"]:
            for margin in KPI_GRID["margin_pp"]:
                cell = {"equity_share": equity, "loan_spread_pp": spread, "margin_pp": margin}
                for name, preds, th in (
                    ("holdout", hold, {None: thresholds[0]}),
                    ("pooled", pooled, thresholds),
                ):
                    scope = _kpi_scope(preds, panel, th, equity, spread, margin)
                    primary = next(
                        m
                        for m in scope["models"]
                        if (m["model"], m["feature_group"]) == PRIMARY_MODEL
                    )
                    share = primary["buy_signals"] / primary["n"]
                    gap = (
                        abs(primary["precision"] - scope["actual_buy_share"])
                        if primary["precision"] is not None
                        else None
                    )
                    cell[name] = {
                        "actual_buy_share": scope["actual_buy_share"],
                        "primary_buy_share": share,
                        "primary_precision": primary["precision"],
                        "primary_mean_advantage_pp": primary["mean_realized_advantage_pp"],
                        "conventional_precision": scope["conventional"]["precision"],
                        "conventional_mean_advantage_pp": scope["conventional"][
                            "mean_realized_advantage_pp"
                        ],
                        "no_discrimination": bool(
                            share >= NO_DISCRIMINATION["buy_share_at_least"]
                            or (gap is not None and gap < NO_DISCRIMINATION["precision_gap_below"])
                        ),
                    }
                cells.append(cell)
    return {
        "grid": KPI_GRID,
        "rule": NO_DISCRIMINATION,
        "cells": cells,
        "no_discrimination_everywhere": {
            s: all(c[s]["no_discrimination"] for c in cells) for s in ("holdout", "pooled")
        },
    }


def stage_decision(ctx: dict, out: Path) -> dict:
    panel = ctx["panel"]
    hold_preds = holdout(ctx)["predictions"]
    roll_preds = rolling(ctx)["predictions"]
    hold_th, fold_th = _thresholds(ctx)
    pooled = pd.concat([hold_preds.assign(fold=0), roll_preds], ignore_index=True)
    pooled_th = {0: hold_th["threshold"], **{f: v["threshold"] for f, v in fold_th.items()}}
    scopes = {
        "holdout": kpi_evaluation(hold_preds, panel, {None: hold_th["threshold"]}),
        "rolling": kpi_evaluation(
            roll_preds, panel, {f: v["threshold"] for f, v in fold_th.items()}
        ),
        "pooled": kpi_evaluation(pooled, panel, pooled_th),
    }
    grid = _grid(hold_preds, pooled, panel, pooled_th)
    expected = _expected_vs_actual(hold_preds, panel)
    results = ctx.get("results", {})
    rq1 = results.get("06_rq1", {})
    flagged = results.get("11_rq3_segments", {}).get("segments", {}).get("flagged", [])
    comparison = scopes["pooled"].get("primary_comparison") or {}
    ci = comparison.get("ci_95")
    model_better = bool(ci and ci[0] > 0)
    rq1_negative = (
        bool(rq1.get("decision", {}).get("reject_h0")) and (rq1.get("difference_pp") or 0) < 0
    )
    proposals = [
        {
            "id": 1,
            "proposal": "예측 2년 변동률이 매수·전세 비용 차이 + 안전 여유보다 높을 때만 매수 검토",
            "adopted": model_better,
            "evidence": {
                "pooled_mean_advantage_difference_pp": comparison.get(
                    "mean_advantage_difference_pp"
                ),
                "ci_95": ci,
                "status": comparison.get("status"),
                "no_discrimination_everywhere": grid["no_discrimination_everywhere"],
            },
            "why": "모델이 통념보다 낫다는 CI 근거가 있음"
            if model_better
            else "모델이 통념보다 낫다는 근거가 없음(CI 미계산 또는 0 포함). 모델 신호는 판별력이 없어 비용 계산(손익분기)만 참고로 남김",
        },
        {
            "id": 2,
            "proposal": "뉴스 논조 상위 25% 달에는 매수 결정을 한 달 이상 미루고 다시 점검",
            "adopted": rq1_negative,
            "why": "RQ1에서 낙관 시점 매수가 유의하게 불리"
            if rq1_negative
            else "RQ1에서 낙관·비관 시점의 차이가 유의하지 않아 조건 미충족",
        },
        {
            "id": 3,
            "proposal": "오차가 큰 국면(1.5배 규칙 해당 세그먼트)에서는 예측값 대신 범위로 보고 대출 비율을 낮춤",
            "adopted": bool(flagged),
            "segments": flagged,
            "why": "1.5배를 넘는 세그먼트가 있음" if flagged else "1.5배를 넘는 세그먼트가 없음",
        },
    ]
    return _json_safe(
        {
            "assumptions": KPI_ASSUMPTIONS,
            "rules": {
                "truth": "실제 24개월 변동률 ≥ 손익분기 변동률이면 매수 유리",
                "model": "예측 24개월 변동률 ≥ 손익분기(+ 안전 여유)면 매수",
                "conventional": "전세가율 ≥ 그 예측의 학습 기간(패널 시작~학습 종료 월, 전 구) 전세가율 중앙값이면 매수",
                "realized_advantage": "매수 신호면 실제 변동률 − 손익분기(%p), 전세 신호면 0",
                "primary_model": f"{PRIMARY_MODEL[0]} {PRIMARY_MODEL[1]}(+뉴스)",
            },
            "conventional_thresholds": {"holdout": hold_th, "rolling": list(fold_th.values())},
            "scopes": scopes,
            "sensitivity": grid,
            "expected_vs_actual": expected,
            "today_break_even": _today(panel),
            "proposals": proposals,
            "limitations": [
                "실거래가는 거래된 아파트만 보여 주고, 구 중위값은 단지별 차이를 반영하지 못합니다.",
                "2년 뒤 정답이 필요해 최근 2년은 학습·평가에 쓸 수 없고, 상승·하락기가 한두 번뿐입니다.",
                "공급 물량, 대출 규제 수치, 통근·학군은 넣지 않았습니다. 유튜브는 2020년 이후 월 집계만 있습니다.",
                "비용 차이는 자기자본·금리 가정에 따라 달라집니다(민감도 표).",
                "현재 스냅숏 기반 회고 분석이며, 시험 기간을 이미 본 뒤의 재현 실행입니다.",
                "뉴스 논조는 미검증 사전 지표이고 LLM·사람 라벨은 쓰지 않았습니다.",
                "투자 권유가 아니며 확률과 범위로만 참고해야 합니다.",
            ],
        }
    )
