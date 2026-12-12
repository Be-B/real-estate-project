"""12b extension (보충 8): the stage-12b buy-rule comparison with buy months from 2011-07.

Reuses the frozen 12b functions by import (costs, the buy-loss pattern analysis's warning signals, evaluation, tables) on a
2011-01..2026-10 panel built with the unchanged v1 panel builder. The conventional threshold (R2) is
12b's: the median jeonse ratio over 2014-01..2019-11. R3 (the model) has no predictions outside the
stage-10 holdout and is not available here. The existing 12b result is not touched.
"""

from __future__ import annotations

import pandas as pd

from housing_workbench.plan_tests import conventional_threshold
from housing_workbench.proposal_run import config as frozen
from housing_workbench.proposal_run.rule_comparison import (
    COSTS,
    add_costs,
    by_purchase_year,
    by_warning_count,
    evaluate,
    warning_signals,
)
from housing_workbench.validation import price_labels

START, END = "2011-07", frozen.TEST_END
THRESHOLD_MONTHS = ("2014-01", "2019-11")


def build_frame(panel: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Rows 2011-07..2024-10 with realized 24-month change, costs and warnings (as 12b)."""
    panel = panel.astype({"gu_code": str})
    labels = price_labels(panel, frozen.HORIZON, frozen.REPORTING_LAG)
    in_window = labels[labels.month.ge(THRESHOLD_MONTHS[0])]
    threshold = conventional_threshold(in_window, THRESHOLD_MONTHS[1])["threshold"]
    keys = ["gu_code", "month"]
    cols = ["price_per_m2", "jeonse_per_m2", "jeonse_ratio", "base_rate"]
    base = labels[[*keys, "target"]].rename(columns={"target": "y_true"})
    base = base.merge(panel[[*keys, *cols]], on=keys, how="left", validate="one_to_one")
    base = base.merge(warning_signals(panel), on=keys, how="left", validate="one_to_one")
    usable = base[["y_true", *cols]].notna().all(axis=1) & base.jeonse_per_m2.gt(0)
    usable &= base.month.between(START, END)
    return add_costs(base.loc[usable]).reset_index(drop=True), float(threshold)


def loss_by_year(frame: pd.DataFrame) -> pd.DataFrame:
    """Share of district-months where buying lost against renting (realized < cost), C1 and S1."""
    year = frame.month.str[:4]
    return (
        pd.DataFrame(
            {
                "purchase_year": year,
                "loss_C1": frame.y_true.lt(frame.C1),
                "loss_S1": frame.y_true.lt(frame.S1),
            }
        )  # fmt: skip
        .groupby("purchase_year")
        .agg(
            rows=("loss_C1", "size"),
            loss_share_C1=("loss_C1", "mean"),
            loss_share_S1=("loss_S1", "mean"),
        )
        .reset_index()
    )


def run(panel: pd.DataFrame, published_threshold: float | None) -> tuple[dict, dict]:
    frame, threshold = build_frame(panel)
    scopes = {
        f"all_{START}_{END}": frame,
        f"added_{START}_2013-12": frame[frame.month.lt("2014-01")],
    }
    result = {
        "definitions": {
            "scope": f"매수월 {START}~{END}(24개월 뒤 가격이 있는 달까지). 12b와 같은 비용(C1 주, S1·S2 민감도)과 규칙(R0·R1·R2·R4)",
            "R2_threshold": f"12b와 같은 학습 기간({THRESHOLD_MONTHS[0]}~{THRESHOLD_MONTHS[1]}) 전 구 전세가율 중앙값",
            "R3": "모델 예측은 10단계 시험 구간에만 있어 이 범위에서는 계산하지 않음",
            "panel": "기획안 재현 분석의 원자료(2011-01~2026-10)로 build_history_panel을 그대로 불러 만든 패널",
        },
        "conventional_threshold": {
            "median_jeonse_ratio": threshold,
            "published_12b": published_threshold,
            "same_as_12b": None
            if published_threshold is None
            else abs(threshold - published_threshold) < 1e-12,
        },  # fmt: skip
        "scopes": {
            name: {
                "rows": len(part),
                "months": int(part.month.nunique()),
                "costs": {c: evaluate(part, c, threshold, False) for c in COSTS},
            }
            for name, part in scopes.items()
        },  # fmt: skip
        "loss_by_year": loss_by_year(frame).to_dict("records"),
        "by_purchase_year_C1": by_purchase_year(frame),
        "by_warning_count_C1": by_warning_count(frame),
        "notes": [
            "R4는 매수 손해 패턴 분석이 결과를 본 뒤 정의한 규칙이므로 표본 내 성적입니다.",
            "2011-07~2013-12 범위만 따로 본 행은 블록이 적어 구간이 없을 수 있습니다(겹치지 않는 블록 5개 미만이면 계산 불가).",
            "탐색적 분석이며 확증이 아닙니다. 투자 권유가 아닙니다.",
        ],
    }
    return result, {"loss_by_year.csv": loss_by_year(frame)}
