"""24개월 주 실행의 XGBoost B1 재학습과 TreeSHAP (부록 C-6, 탐색적 분석).

`experiments.run_holdout`은 적합한 모델을 반환하지 않으므로 같은 라벨·분할 함수
(`validation.price_labels`, `validation.holdout_masks`)로 학습 표본을 만들고, 같은 전처리와
고정 XGBoost 설정을 `diagnostics._permutation_importance`와 같은 방식으로 재구성한다.
SHAP을 계산하기 전에 재학습 holdout 예측이 저장된 예측과 일치하는지 반드시 확인한다.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.artifacts import load_bundle
from housing_workbench.validation import holdout_masks, price_labels

NEWS_FEATURES = ("news_tone", "news_count")
MATCH_TOLERANCE = 1e-6


def refit_xgboost(
    panel: pd.DataFrame,
    *,
    numeric: list[str],
    test_start: str,
    test_end: str,
    horizon: int,
    reporting_lag: int,
    as_of_month: str,
):
    """Return (fitted pipeline, train rows, holdout rows) for the fixed XGBoost settings."""
    try:
        from sklearn.compose import ColumnTransformer
        from sklearn.impute import SimpleImputer
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import OneHotEncoder, StandardScaler
        from xgboost import XGBRegressor
    except (ImportError, OSError) as error:
        raise ValueError(
            "모델링 환경이 없습니다. uv sync --extra analysis를 실행하세요."
        ) from error
    frame = price_labels(panel, horizon, reporting_lag)
    train_mask, test_mask = holdout_masks(frame, test_start, test_end, as_of_month=as_of_month)
    train, test = frame.loc[train_mask].copy(), frame.loc[test_mask].copy()
    transform = ColumnTransformer(
        [
            (
                "num",
                make_pipeline(
                    SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True),
                    StandardScaler(),
                ),
                numeric,
            ),
            ("gu", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["gu_code"]),
        ]
    )
    estimator = XGBRegressor(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.05,
        subsample=1,
        colsample_bytree=1,
        random_state=42,
        n_jobs=1,
        objective="reg:squarederror",
    )
    model = make_pipeline(transform, estimator)
    features = [*numeric, "gu_code"]
    model.fit(train[features], train.target)
    return model, train, test


def match_stored(
    model, test: pd.DataFrame, numeric: list[str], stored: pd.DataFrame, feature_group: str
) -> dict:
    """Compare refit holdout predictions with stored XGBoost predictions on the same keys."""
    refit = model.predict(test[[*numeric, "gu_code"]])
    rows = stored.loc[stored.model.eq("XGBoost") & stored.feature_group.eq(feature_group)]
    expected = (
        rows.set_index(["gu_code", "month"])
        .y_pred.reindex(pd.MultiIndex.from_frame(test[["gu_code", "month"]]))
        .to_numpy(dtype=float)
    )
    if len(rows) != len(test) or not np.isfinite(expected).all():
        raise ValueError("저장된 예측과 재학습 holdout의 구·월 키가 다릅니다.")
    difference = float(np.max(np.abs(expected - refit)))
    if difference > MATCH_TOLERANCE:
        raise ValueError(
            f"재학습 예측이 저장된 XGBoost {feature_group} 예측과 다릅니다 (최대 차이 {difference})."
        )
    return {
        "model": "XGBoost",
        "feature_group": feature_group,
        "rows": len(test),
        "max_abs_difference": difference,
        "tolerance": MATCH_TOLERANCE,
    }


def _source_feature(column: str) -> str:
    if column.startswith("gu__"):
        return "gu_code"
    name = column.removeprefix("num__")
    return name.removeprefix("missingindicator_")


def tree_shap(model, rows: pd.DataFrame, numeric: list[str]) -> tuple[pd.DataFrame, float]:
    """TreeSHAP per source feature (imputer indicators and district one-hots summed)."""
    try:
        import shap
    except ImportError as error:
        raise ValueError("SHAP 환경이 없습니다. uv sync --extra analysis를 실행하세요.") from error
    transform, estimator = model[:-1], model[-1]
    matrix = transform.transform(rows[[*numeric, "gu_code"]])
    columns = transform.get_feature_names_out()
    explainer = shap.TreeExplainer(estimator)
    values = np.asarray(explainer.shap_values(matrix))
    base = float(np.ravel(explainer.expected_value)[0])
    prediction = estimator.predict(matrix)
    gap = float(np.max(np.abs(values.sum(axis=1) + base - prediction)))
    if gap > 1e-3:
        raise ValueError(f"SHAP 합이 예측과 맞지 않습니다 (최대 차이 {gap}).")
    by_column = pd.DataFrame(values, columns=columns, index=rows.index)
    return by_column.T.groupby(_source_feature, sort=False).sum().T, base


def _ranking(values: pd.DataFrame) -> list[dict]:
    mean_abs = values.abs().mean().sort_values(ascending=False)
    return [
        {
            "rank": rank,
            "feature": feature,
            "mean_abs_shap_pp": float(value),
            "mean_shap_pp": float(values[feature].mean()),
        }
        for rank, (feature, value) in enumerate(mean_abs.items(), start=1)
    ]


def _news_by_year(values: pd.DataFrame, rows: pd.DataFrame) -> list[dict]:
    year = rows.month.str[:4]
    result = []
    for origin_year, index in values.groupby(year).groups.items():
        entry = {"origin_year": int(origin_year), "rows": len(index)}
        for feature in NEWS_FEATURES:
            entry[f"{feature}_mean_shap_pp"] = float(values.loc[index, feature].mean())
            entry[f"{feature}_mean_value"] = float(rows.loc[index, feature].mean())
        entry["news_total_mean_shap_pp"] = float(
            values.loc[index, list(NEWS_FEATURES)].sum(axis=1).mean()
        )
        result.append(entry)
    return result


def shap_report(
    panel: pd.DataFrame,
    stored_predictions: pd.DataFrame,
    *,
    numeric: list[str],
    test_start: str,
    test_end: str,
    horizon: int,
    reporting_lag: int,
    as_of_month: str,
    feature_group: str = "B1",
) -> dict:
    missing = [name for name in NEWS_FEATURES if name not in numeric]
    if missing:
        raise ValueError("뉴스 SHAP에는 news_tone·news_count가 있는 변수군이 필요합니다.")
    model, train, test = refit_xgboost(
        panel,
        numeric=numeric,
        test_start=test_start,
        test_end=test_end,
        horizon=horizon,
        reporting_lag=reporting_lag,
        as_of_month=as_of_month,
    )
    check = match_stored(model, test, numeric, stored_predictions, feature_group)
    holdout_values, base = tree_shap(model, test, numeric)
    train_values, _ = tree_shap(model, train, numeric)
    return {
        "status": "exploratory",
        "protocol": "docs/improvement-protocol.md 부록 C-6",
        "model": "XGBoost",
        "feature_group": feature_group,
        "numeric_features": numeric,
        "topics_included": False,
        "horizon_months": horizon,
        "reporting_lag_months": reporting_lag,
        "as_of_month": as_of_month,
        "train_end": str(train.month.max()),
        "test_start": str(test.month.min()),
        "test_end": str(test.month.max()),
        "refit_check": check,
        "explainer": "shap.TreeExplainer, feature_perturbation=tree_path_dependent (배경 자료 없음)",
        "expected_value_pp": base,
        "units": "SHAP 값은 24개월 변동률 예측(%p)에 대한 기여입니다.",
        "aggregation": "결측 표시 열은 원 변수에, 구 원-핫 열은 gu_code로 합산했습니다.",
        "holdout": {
            "rows": len(test),
            "ranking": _ranking(holdout_values),
            "news_by_origin_year": _news_by_year(holdout_values, test),
        },
        "train": {
            "rows": len(train),
            "ranking": _ranking(train_values),
            "news_by_origin_year": _news_by_year(train_values, train),
        },
        "limitations": [
            "시험 기간을 이미 본 뒤의 사후 설명이며 인과 효과가 아닙니다.",
            "SHAP은 상관된 변수 사이에 기여를 나눠 가지므로 순위는 모델 내부 의존도를 뜻합니다.",
            "B1에는 토픽 변수가 없습니다(토픽은 B2).",
            "뉴스 방향 지수는 사전 기반 미검증 대리 지표입니다.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=Path("artifacts/seoul-full-news-v1-panel"))
    parser.add_argument("--models", type=Path, default=Path("artifacts/seoul-full-news-v1-models"))
    parser.add_argument("--feature-group", default="B1")
    parser.add_argument(
        "--output", type=Path, default=Path("artifacts/seoul-eda-extras-v1/shap.json")
    )
    args = parser.parse_args(argv)
    bundle = load_bundle(args.bundle)
    manifest = json.loads((args.models / "manifest.json").read_text())
    context = manifest["experiment"]
    coverage = context["evaluation_coverage"]
    stored = pd.read_csv(args.models / "predictions.csv", dtype={"gu_code": str})
    report = shap_report(
        bundle.panel,
        stored,
        numeric=list(context["features"][args.feature_group]),
        test_start=coverage["requested_start"],
        test_end=coverage["requested_end"],
        horizon=int(context["horizon_months"]),
        reporting_lag=int(context["reporting_lag_months_assumed"]),
        as_of_month=context["as_of_month"],
        feature_group=args.feature_group,
    )
    report["source_run_id"] = manifest["run_id"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1, allow_nan=False) + "\n")
    top = ", ".join(row["feature"] for row in report["holdout"]["ranking"][:3])
    print(
        f"SHAP 저장: {args.output} | 재학습 최대 차이 "
        f"{report['refit_check']['max_abs_difference']:.2e} | 상위 {top}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
