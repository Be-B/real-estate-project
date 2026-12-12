"""고정 설정 모델 적합(v1 run_holdout과 같은 추정기·전처리, 변수군만 계획대로)."""

from __future__ import annotations

import pandas as pd

from housing_workbench.clustering import cluster_districts
from housing_workbench.experiments import POLICY_COLUMNS, RATE_REGIME_COLUMNS
from housing_workbench.proposal_run import config
from housing_workbench.validation import holdout_masks, price_labels


def estimators() -> dict:
    """Same three estimators and settings as experiments.run_holdout (v1)."""
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import LinearRegression
    from xgboost import XGBRegressor

    return {
        "선형회귀": lambda: LinearRegression(),
        "랜덤포레스트": lambda: RandomForestRegressor(
            n_estimators=100, max_depth=5, min_samples_leaf=5, random_state=config.SEED, n_jobs=1
        ),
        "XGBoost": lambda: XGBRegressor(
            n_estimators=100,
            max_depth=3,
            learning_rate=0.05,
            subsample=1,
            colsample_bytree=1,
            random_state=config.SEED,
            n_jobs=1,
            objective="reg:squarederror",
        ),
    }


def make_model(numeric: list[str], estimator):
    """Train-median imputation with missing indicators and scaling, as in v1.

    Unlike v1 there is no 25-district one-hot: the plan's 기준 set uses gu_type instead.
    The input frame carries gu_code so shap_analysis.tree_shap can be reused; it is dropped.
    """
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    transform = ColumnTransformer(
        [
            (
                "num",
                make_pipeline(
                    SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True),
                    StandardScaler(),
                ),
                numeric,
            )
        ],
        remainder="drop",
    )
    return make_pipeline(transform, estimator)


def holdout_train_end(panel: pd.DataFrame, as_of_month: str) -> str:
    frame = price_labels(panel, config.HORIZON, config.REPORTING_LAG)
    train, _ = holdout_masks(frame, config.TEST_START, config.TEST_END, as_of_month=as_of_month)
    return str(frame.loc[train, "month"].max())


def get_clusters(ctx: dict) -> dict:
    """District types fitted on the holdout training months only (cached for stages 03–11)."""
    if "clusters" not in ctx:
        end = holdout_train_end(ctx["panel"], ctx["as_of_month"])
        ctx["clusters"] = cluster_districts(ctx["panel"], training_end=end, seed=config.SEED)
    return ctx["clusters"]


def add_gu_type(rows: pd.DataFrame, clusters: dict) -> list[str]:
    """One-hot gu_type_k columns in place; unassigned districts are all zero."""
    if not clusters.get("assignments"):
        return []
    assigned = {str(row["gu_code"]): int(row["cluster"]) for row in clusters["assignments"]}
    columns = [f"gu_type_{k}" for k in range(1, int(clusters["selected_k"]) + 1)]
    types = rows.gu_code.astype(str).map(assigned)
    for k, column in enumerate(columns, start=1):
        rows[column] = types.eq(k).astype(float)
    return columns


def base_columns(gu_type_columns: list[str]) -> list[str]:
    return [
        *config.PRICE_COLUMNS,
        *config.RATE_COLUMNS,
        *POLICY_COLUMNS,
        *gu_type_columns,
        *RATE_REGIME_COLUMNS,
        "cf_flag",
    ]


def run_split(
    frame: pd.DataFrame,
    panel: pd.DataFrame,
    *,
    test_start: str,
    test_end: str,
    as_of_month: str,
    horizon: int,
    origin_start: str | None = None,
    clusters: dict | None = None,
    topic_fit: dict | None = None,
    articles: pd.DataFrame | None = None,
    youtube: bool = False,
    youtube_columns: list[str] | None = None,
    youtube_flag: str = "yt_available",
) -> dict:
    """Fit baselines and the three models on every feature group for one time split.

    ``frame`` is a feature table from features.build_feature_frame for this horizon.
    District types and topics are fitted on this split's training origins only unless a
    fit for exactly that training end is passed in.
    """
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

    if origin_start is not None:
        frame = frame.loc[frame.month.ge(origin_start)].copy()
    train_mask, test_mask = holdout_masks(frame, test_start, test_end, as_of_month=as_of_month)
    train, test = frame.loc[train_mask].copy(), frame.loc[test_mask].copy()
    train_end = str(train.month.max())
    if clusters is None or clusters.get("training_end_requested") != train_end:
        clusters = cluster_districts(panel, training_end=train_end, seed=config.SEED)
    gu_types = add_gu_type(train, clusters)
    add_gu_type(test, clusters)
    groups = {"B0": base_columns(gu_types)}
    coverage = {
        name: float(rows[config.NEWS_COLUMNS].notna().all(axis=1).mean())
        for name, rows in (("train", train), ("test", test))
    }
    if min(coverage.values()) >= config.NEWS_COVERAGE_MIN:
        groups["B1"] = [*groups["B0"], *config.NEWS_COLUMNS]
    topic_context = {"status": "not_requested"}
    if "B1" in groups and (topic_fit is not None or articles is not None):
        if topic_fit is None or topic_fit.get("training_end") != train_end:
            from housing_workbench.news import fit_news_topics

            topic_fit = fit_news_topics(
                articles.loc[articles.month.le(test_end)],
                train_end,
                seed=config.SEED,
                tokenizer="kiwi",
            )
        topic_context = {"status": topic_fit.get("status"), "training_end": train_end}
        if topic_fit.get("status") == "ok":
            monthly = pd.DataFrame(topic_fit["monthly_topic_shares"]).set_index("month")
            topic_columns = list(monthly.columns[:-1])  # last share is the reference
            for rows in (train, test):
                for column in topic_columns:
                    rows[column] = rows.month.map(monthly[column])
            if all(rows[topic_columns].notna().all(axis=1).mean() >= 0.8 for rows in (train, test)):
                groups["B2"] = [*groups["B1"], *topic_columns]
            topic_context["columns"] = topic_columns
    youtube_context = {"status": "not_requested"}
    if youtube and "B1" in groups:
        months = {
            name: int(rows.loc[rows[youtube_flag].eq(1), "month"].nunique())
            for name, rows in (("train", train), ("test", test))
        }
        included = months["train"] >= 24 and months["test"] >= 6
        youtube_context = {
            "status": "included" if included else "insufficient",
            "available_months": months,
            "rule": "학습 24개월 이상, 시험 6개월 이상 관측 시 Y1 계산",
        }
        if included:
            groups["Y1"] = [*groups["B1"], *(youtube_columns or config.YOUTUBE_COLUMNS)]

    metrics, predictions, fitted = [], [], {}

    def record(model: str, group: str, predicted) -> None:
        y = test.target
        metrics.append(
            {
                "model": model,
                "feature_group": group,
                "horizon_months": horizon,
                "mae_pp": float(mean_absolute_error(y, predicted)),
                "rmse_pp": float(mean_squared_error(y, predicted) ** 0.5),
                "r2": float(r2_score(y, predicted)) if y.nunique() > 1 else None,
                "n_train": len(train),
                "n_test": len(test),
                "train_end": train_end,
                "test_start": str(test.month.min()),
                "test_end": str(test.month.max()),
            }
        )
        rows = test[["gu_code", "gu", "month", "label_month"]].copy()
        rows["model"], rows["feature_group"], rows["horizon_months"] = model, group, horizon
        rows["y_true"], rows["y_pred"] = y.to_numpy(), list(predicted)
        predictions.append(rows)

    record("과거 평균", "baseline", [float(train.target.mean())] * len(test))
    record("직전 변동률 지속", "baseline", test.past_return.to_numpy())
    for group, numeric in groups.items():
        for name, factory in estimators().items():
            model = make_model(numeric, factory())
            model.fit(train[[*numeric, "gu_code"]], train.target)
            fitted[(name, group)] = model
            record(name, group, model.predict(test[[*numeric, "gu_code"]]))
    return {
        "metrics": pd.DataFrame(metrics),
        "predictions": pd.concat(predictions, ignore_index=True),
        "fitted": fitted,
        "train": train,
        "test": test,
        "groups": groups,
        "context": {
            "horizon_months": horizon,
            "origin_start": origin_start,
            "as_of_month": as_of_month,
            "train_end": train_end,
            "train_months": int(train.month.nunique()),
            "test_months": int(test.month.nunique()),
            "n_train": len(train),
            "n_test": len(test),
            "news_coverage": coverage,
            "district_types": {
                "training_end": train_end,
                "k": clusters.get("selected_k"),
                "status": clusters.get("status"),
            },
            "topics": topic_context,
            "youtube": youtube_context,
            "features": groups,
        },
    }
