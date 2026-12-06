"""Train-period-only district clustering for descriptive RQ3 exploration."""

from __future__ import annotations

import hashlib
import itertools
import warnings
from typing import Any

import pandas as pd

from housing_workbench.artifacts import validate_panel

FEATURES = ["mean_price_per_m2", "mean_jeonse_ratio", "mean_trade_cnt", "return_volatility"]
FEATURE_DEFINITIONS = {
    "mean_price_per_m2": "학습 기간의 관측 월별 중위 면적당 가격 평균(만원/㎡)",
    "mean_jeonse_ratio": "학습 기간의 월별 전세가율 평균(0..1)",
    "mean_trade_cnt": "학습 기간의 월별 매매 거래 건수 평균(건)",
    "return_volatility": "달력상 연속한 관측 월의 면적당 가격 변동률 표준편차(%)",
}


def _district_features(panel: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    eligible, excluded = [], []
    for (code, gu), rows in panel.groupby(["gu_code", "gu"], sort=True):
        rows = rows.sort_values("month").copy()
        valid_prices = rows.loc[rows.price_per_m2.notna(), ["month", "price_per_m2"]].copy()
        if len(valid_prices) < 24:
            excluded.append(
                {
                    "gu_code": code,
                    "gu": gu,
                    "reason": "관측 가격 월이 24개 미만",
                    "valid_price_months": len(valid_prices),
                }
            )
            continue
        periods = pd.PeriodIndex(valid_prices.month, freq="M")
        previous = valid_prices.price_per_m2.shift()
        adjacent = pd.Series(
            [
                right.ordinal - left.ordinal == 1
                for left, right in zip(periods[:-1], periods[1:], strict=True)
            ],
            index=valid_prices.index[1:],
        )
        returns = (100 * (valid_prices.price_per_m2 / previous - 1)).loc[
            adjacent.reindex(valid_prices.index, fill_value=False)
        ]
        feature = {
            "gu_code": code,
            "gu": gu,
            "valid_price_months": len(valid_prices),
            "adjacent_returns": len(returns),
            "mean_price_per_m2": rows.price_per_m2.mean(),
            "mean_jeonse_ratio": rows.jeonse_ratio.mean(),
            "mean_trade_cnt": rows.trade_cnt.mean(),
            "return_volatility": returns.std(ddof=1),
        }
        missing = [name for name in FEATURES if pd.isna(feature[name])]
        if missing:
            excluded.append(
                {
                    "gu_code": code,
                    "gu": gu,
                    "reason": "군집 피처 결측: " + ", ".join(missing),
                    "valid_price_months": len(valid_prices),
                }
            )
        else:
            eligible.append(feature)
    return pd.DataFrame(eligible), excluded


def _canonical_labels(labels, centers) -> tuple[list[int], dict[int, int]]:
    """Number clusters by increasing standardized mean price."""
    order = sorted(range(len(centers)), key=lambda cluster: (centers[cluster][0], cluster))
    mapping = {old: new + 1 for new, old in enumerate(order)}
    return [mapping[int(label)] for label in labels], mapping


def _json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def cluster_districts(panel: pd.DataFrame, *, training_end: str, seed: int = 42) -> dict:
    """Cluster district profiles fitted only through ``training_end``."""
    try:
        from sklearn.cluster import KMeans
        from sklearn.decomposition import PCA
        from sklearn.metrics import adjusted_rand_score, silhouette_score
        from sklearn.preprocessing import StandardScaler
    except ImportError as error:
        raise ValueError("군집 분석에는 analysis 환경이 필요합니다.") from error
    try:
        cutoff = str(pd.Period(training_end, freq="M"))
    except (TypeError, ValueError) as error:
        raise ValueError("학습 종료 월은 YYYY-MM 형식이어야 합니다.") from error
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed는 정수여야 합니다.")
    frame = validate_panel(panel)
    frame = frame.loc[frame.month.le(cutoff)].copy()
    if frame.empty:
        raise ValueError("학습 종료 월 이전 패널이 없습니다.")
    features, excluded = _district_features(frame)
    base = {
        "training_start": str(frame.month.min()),
        "training_end_requested": cutoff,
        "training_end_actual": str(frame.month.max()),
        "feature_definitions": FEATURE_DEFINITIONS,
        "minimum_valid_price_months": 24,
        "excluded_districts": excluded,
        "eligible_districts": len(features),
        "seed": seed,
        "stability_repeats": 10,
        "stability_measure": "10개 seed 결과의 45개 쌍에 대한 평균 adjusted Rand index",
        "model_use": "기술적 구 유형이며 예측 모델 피처로 연결하지 않음",
    }
    if len(features) < 8:
        return {**base, "status": "insufficient_data", "reason": "피처가 완결된 구가 8개 미만"}
    constant = [name for name in FEATURES if features[name].nunique() <= 1]
    if len(constant) == len(FEATURES):
        return {
            **base,
            "status": "constant_features",
            "reason": "모든 구의 군집 피처가 동일함",
            "constant_features": constant,
        }

    matrix = features[FEATURES].astype(float)
    scaled = StandardScaler().fit_transform(matrix)
    candidates, fitted = [], {}
    for k in range(3, 7):
        runs = []
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for offset in range(10):
                runs.append(KMeans(n_clusters=k, random_state=seed + offset, n_init=10).fit(scaled))
        if any(len(set(run.labels_)) != k for run in runs):
            candidates.append(
                {"k": k, "valid": False, "reason": "요청한 수의 구 유형이 형성되지 않음"}
            )
            continue
        ari = [
            adjusted_rand_score(left.labels_, right.labels_)
            for left, right in itertools.combinations(runs, 2)
        ]
        silhouette = float(silhouette_score(scaled, runs[0].labels_))
        candidates.append(
            {
                "k": k,
                "valid": True,
                "silhouette": silhouette,
                "mean_pairwise_ari": float(sum(ari) / len(ari)),
                "stable": float(sum(ari) / len(ari)) >= 0.7,
            }
        )
        fitted[k] = runs[0]
    valid = [candidate for candidate in candidates if candidate.get("valid")]
    if not valid:
        return {
            **base,
            "status": "constant_features",
            "reason": "유효한 K-means 분할을 만들 수 없음",
            "constant_features": constant,
            "candidates": candidates,
        }
    stable = [candidate for candidate in valid if candidate["stable"]]
    selected = max(
        stable or valid, key=lambda candidate: (candidate["silhouette"], -candidate["k"])
    )
    model = fitted[selected["k"]]
    labels, mapping = _canonical_labels(model.labels_, model.cluster_centers_)
    pca = PCA(n_components=2, random_state=seed).fit(scaled)
    coordinates = pca.transform(scaled)
    output = features.copy()
    output["cluster"] = labels
    output["cluster_name"] = [f"유형{label}" for label in labels]
    output["pc1"], output["pc2"] = coordinates[:, 0], coordinates[:, 1]
    assignments = output[["gu_code", "gu", "cluster", "cluster_name", "pc1", "pc2"]].sort_values(
        "gu_code"
    )
    profiles = output.groupby(["cluster", "cluster_name"], as_index=False)[FEATURES].mean()
    counts = output.groupby("cluster").size()
    profiles["district_count"] = profiles.cluster.map(counts)
    digest = hashlib.sha256(
        features[["gu_code", *FEATURES]].sort_values("gu_code").to_csv(index=False).encode()
    ).hexdigest()
    result = {
        **base,
        "status": "stable" if stable else "exploratory",
        "reason": "ARI 0.7 이상 후보 중 silhouette 최대"
        if stable
        else "ARI 0.7 이상 후보가 없어 silhouette 최대 분할을 탐색 결과로 선택",
        "constant_features": constant,
        "selected_k": selected["k"],
        "selected_mean_pairwise_ari": selected["mean_pairwise_ari"],
        "selected_silhouette": selected["silhouette"],
        "candidates": candidates,
        "pca_explained_variance_ratio": pca.explained_variance_ratio_.tolist(),
        "assignments": assignments.to_dict(orient="records"),
        "profiles": profiles.to_dict(orient="records"),
        "feature_rows": features[
            ["gu_code", "gu", "valid_price_months", "adjacent_returns", *FEATURES]
        ]
        .sort_values("gu_code")
        .to_dict(orient="records"),
        "feature_digest_sha256": digest,
        "cluster_numbering": "표준화 면적당 가격 중심이 낮은 순서로 유형1부터 번호 부여",
        "cluster_label_mapping": mapping,
    }
    return _json_value(result)
