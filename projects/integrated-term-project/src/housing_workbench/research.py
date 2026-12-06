"""Offline report assembly; the web only reads its verified JSON output."""

from __future__ import annotations

import pandas as pd

from housing_workbench.artifacts import Bundle


def build_research_report(bundle: Bundle) -> dict:
    from housing_workbench.clustering import cluster_districts
    from housing_workbench.diagnostics import build_diagnostics
    from housing_workbench.news_inference import news_direction_test, paired_news_gain

    if bundle.manifest["is_demo"] or bundle.metrics.empty:
        raise ValueError("실제 패널과 저장된 모델 결과가 필요합니다.")
    experiment = bundle.manifest["experiment"]
    training_end = str(bundle.metrics.train_end.max())
    diagnostics = build_diagnostics(
        bundle.panel,
        bundle.predictions,
        test_start=experiment["evaluation_coverage"]["requested_start"],
        horizon=experiment["horizon_months"],
        reporting_lag=experiment["reporting_lag_months_assumed"],
        as_of_month=experiment["as_of_month"],
        feature_groups=experiment.get("features"),
        topic_fit=experiment.get("topic_fit"),
    )
    clustering = cluster_districts(bundle.panel, training_end=training_end)
    news_hypothesis = news_direction_test(
        bundle.panel,
        horizon=experiment["horizon_months"],
        reporting_lag=experiment["reporting_lag_months_assumed"],
        as_of_month=experiment["as_of_month"],
    )
    segments = []
    samples = bundle.predictions.copy()
    if clustering.get("assignments"):
        samples = samples.merge(
            pd.DataFrame(clustering["assignments"])[["gu_code", "cluster_name"]],
            on="gu_code",
            how="left",
            validate="many_to_one",
        )
    samples["origin_year"] = samples.month.str[:4]
    samples["realized_regime"] = samples.y_true.lt(0).map({True: "실현 하락", False: "실현 비하락"})
    for dimension in ("cluster_name", "origin_year", "realized_regime"):
        if dimension not in samples:
            continue
        for (model, group, segment), rows in samples.groupby(["model", "feature_group", dimension]):
            error = rows.y_pred - rows.y_true
            segments.append(
                {
                    "dimension": dimension,
                    "segment": segment,
                    "model": model,
                    "feature_group": group,
                    "rows": len(rows),
                    "months": rows.month.nunique(),
                    "mae_pp": float(error.abs().mean()),
                    "rmse_pp": float(error.pow(2).mean() ** 0.5),
                }
            )
    return {
        "schema_version": 1,
        "parent_run_id": bundle.manifest["run_id"],
        "panel_sha256": bundle.manifest["panel_sha256"],
        "training_end": training_end,
        "diagnostics": diagnostics,
        "clustering": clustering,
        "segment_errors": segments,
        "news_hypothesis": news_hypothesis,
        "news_model_gain": paired_news_gain(
            bundle.predictions, horizon=experiment["horizon_months"]
        ),
        "news_topics": experiment.get("topic_fit", {}),
        "news_status": "가격 방향 지수의 탐색 관계를 계산했습니다. 논조 측정 검증 전이며 인과 효과가 아닙니다."
        if news_hypothesis["status"] == "computed_exploratory_proxy"
        else "뉴스 방향별 월 표본이 부족해 핵심 검정을 보류했습니다. 임계값을 바꿔 표본을 맞추지 않습니다."
        if news_hypothesis["status"] == "insufficient_polarity_groups"
        else "뉴스 확인 범위가 부족해 핵심 검정을 보류했습니다. 방향 사전 점수는 미검증입니다.",
        "limitations": [
            "관측 거래 구성에 영향을 받는 구·월 중위가격의 회고 연구입니다.",
            "뉴스 방향 사전은 가격 방향의 미검증 대리 지표입니다. 감성 분류 정확도나 인과 효과를 검증하지 않았습니다.",
            "유튜브 파생 지표의 추가 승인 여부가 확인되지 않아 댓글 보조 분석은 제외했습니다.",
            "군집은 학습 기간으로 적합한 기술 통계이며 현재 예측 피처에는 사용하지 않았습니다.",
        ],
    }
