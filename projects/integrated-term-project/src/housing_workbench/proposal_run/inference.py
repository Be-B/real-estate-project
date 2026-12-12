"""06 RQ1 가설검정, 07 구 유형 군집."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from housing_workbench.clustering import FEATURES
from housing_workbench.news_inference import news_direction_test
from housing_workbench.proposal_run import config, figures
from housing_workbench.proposal_run.modeling import add_gu_type, get_clusters
from housing_workbench.proposal_s5 import elbow


def stage_rq1(ctx: dict, out: Path) -> dict:
    result = news_direction_test(
        ctx["panel"],
        horizon=config.HORIZON,
        reporting_lag=config.REPORTING_LAG,
        as_of_month=ctx["as_of_month"],
        seed=config.SEED,
    )
    result.pop("qq_points", None)
    d = result.get("cohens_d")
    p = result.get("welch_p_naive")
    ci = result.get("block_ci_95")
    reject = p is not None and p < 0.05 and d is not None and abs(d) >= 0.2
    result["decision"] = {
        "criterion": "Welch p < 0.05 이고 |d| ≥ 0.2",
        "reject_h0": bool(reject),
        "block_ci_excludes_zero": bool(ci and (ci[0] > 0 or ci[1] < 0)),
        "assumption_route": "Levene p < 0.05면 등분산 가정 위배 → Welch가 맞는 선택. Shapiro p < 0.05면 Mann–Whitney 결과를 함께 읽음",
        "levene_violated": bool((result.get("levene_p_naive") or 1) < 0.05),
        "normality_violated": bool(
            min(
                result.get("shapiro_positive_p_naive") or 1,
                result.get("shapiro_negative_p_naive") or 1,
            )
            < 0.05
        ),
    }
    return result


def _profiles(clusters: dict) -> list[dict]:
    """Name each type by its mean indicators relative to Seoul and pick a representative district."""
    rows = pd.DataFrame(clusters["feature_rows"]).astype({"gu_code": str})
    assigned = pd.DataFrame(clusters["assignments"]).astype({"gu_code": str})
    rows = rows.merge(assigned[["gu_code", "cluster", "cluster_name"]], on="gu_code")
    z = (rows[FEATURES] - rows[FEATURES].mean()) / rows[FEATURES].std(ddof=0)
    words = {
        "mean_price_per_m2": ("가격 높음", "가격 낮음"),
        "mean_jeonse_ratio": ("전세가율 높음", "전세가율 낮음"),
        "mean_trade_cnt": ("거래 많음", "거래 적음"),
        "return_volatility": ("변동 큼", "변동 작음"),
    }
    output = []
    for (cluster, name), part in rows.groupby(["cluster", "cluster_name"]):
        center = z.loc[part.index].mean()
        distance = ((z.loc[part.index] - center) ** 2).sum(axis=1)
        traits = [
            words[f][0] if center[f] > 0.5 else words[f][1]
            for f in FEATURES
            if abs(center[f]) > 0.5
        ]
        output.append(
            {
                "cluster": int(cluster),
                "cluster_name": name,
                "label": " · ".join(traits) if traits else "서울 평균에 가까움",
                "districts": int(len(part)),
                "members": part.sort_values("gu_code").gu.tolist(),
                "representative": str(part.loc[distance.idxmin(), "gu"]),
                **{f: float(part[f].mean()) for f in FEATURES},
            }
        )
    return output


def stage_clusters(ctx: dict, out: Path) -> dict:
    clusters = get_clusters(ctx)
    figures.setup()
    elbow_result = elbow(clusters, seed=config.SEED)
    files = [
        figures.pca_map(pd.DataFrame(clusters["assignments"]), out),
        figures.elbow(elbow_result["sse_by_k"], out),
    ]
    features = ctx["features"]
    columns = add_gu_type(features, clusters)
    ctx["gu_type_columns"] = columns
    candidates = clusters.get("candidates", [])
    profiles = _profiles(clusters)
    return {
        "features": clusters["feature_definitions"],
        "training_end": clusters["training_end_actual"],
        "eligible_districts": clusters["eligible_districts"],
        "excluded_districts": clusters["excluded_districts"],
        "candidates": candidates,
        "selected_k": clusters["selected_k"],
        "selected_silhouette": clusters["selected_silhouette"],
        "selected_mean_pairwise_ari": clusters["selected_mean_pairwise_ari"],
        "stability_rule": "초기값 10개 seed, 45쌍 평균 ARI ≥ 0.7인 K 중 실루엣 최대",
        "status": clusters["status"],
        "elbow": {
            k: elbow_result[k]
            for k in ("sse_by_k", "second_difference_k3_6", "elbow_k", "elbow_agrees")
        },
        "pca_explained_variance_ratio": clusters["pca_explained_variance_ratio"],
        "profiles": profiles,
        "feature_added": {
            "columns": columns,
            "rule": "군집 번호를 원-핫으로 예측 변수에 추가(기획안 §4.3 '군집 번호를 피처로 추가')",
            "rows_by_type": {c: int(features[c].sum()) for c in columns},
        },
        "distinct_labels": bool(len({p["label"] for p in profiles}) == clusters["selected_k"]),
        "all_valid_k_stable": bool(
            all(c.get("mean_pairwise_ari", 0) >= 0.7 for c in candidates if c.get("valid"))
        ),
        "figures": files,
        "seed": config.SEED,
    }
