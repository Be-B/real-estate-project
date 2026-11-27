"""고정 설정의 첫 회고 holdout 비교. 자동 튜닝·실시간 미래 예측을 수행하지 않는다."""

import hashlib
import re

import pandas as pd

from housing_workbench.validation import expanding_window_plan, holdout_masks, price_labels


def run_holdout(
    panel: pd.DataFrame,
    *,
    test_start: str,
    test_end: str,
    horizon: int = 24,
    reporting_lag: int = 1,
    include_xgboost: bool = True,
    as_of_month: str | None = None,
    feature_ablation: bool = False,
    news_articles: pd.DataFrame | None = None,
    topic_tokenizer: str = "regex",
    origin_start: str | None = None,
    youtube_features: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    # Optional analysis packages are loaded only by the offline command.
    try:
        from sklearn.compose import ColumnTransformer
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.impute import SimpleImputer
        from sklearn.linear_model import LinearRegression
        from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import OneHotEncoder, StandardScaler
    except ImportError as error:
        raise ValueError(
            "모델링 환경이 없습니다. uv sync --extra analysis를 실행하세요."
        ) from error

    frame = price_labels(panel, horizon, reporting_lag)
    normalized_origin_start = None
    if origin_start is not None:
        if (
            not isinstance(origin_start, str)
            or re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", origin_start) is None
        ):
            raise ValueError("학습 기준 시작 월은 YYYY-MM 형식이어야 합니다.")
        normalized_origin_start = str(pd.Period(origin_start, freq="M"))
        # Label and lag features are intentionally calculated from the full panel
        # before origins are restricted, so early origins retain prior history.
        frame = frame.loc[frame.month.ge(normalized_origin_start)].copy()
    as_of = str(pd.Period(as_of_month or frame.month.max(), freq="M"))
    train_mask, test_mask = holdout_masks(frame, test_start, test_end, as_of_month=as_of)
    train, test = frame.loc[train_mask].copy(), frame.loc[test_mask].copy()
    for required in ("price_per_m2", "jeonse_ratio", "base_rate", "trade_cnt"):
        if not train[required].notna().any():
            raise ValueError(f"학습 구간의 {required} 자료가 전부 결측입니다.")
    base = [
        "price_per_m2",
        "jeonse_ratio",
        "base_rate",
        "trade_cnt",
        "ret_6m",
        "ret_12m",
        "rate_chg",
    ]
    if "bldg_age" in frame:
        base.append("bldg_age")
    groups = {"B0": base}
    if feature_ablation:
        groups = {"S0": ["price_per_m2", "jeonse_ratio", "base_rate"], **groups}
    news_coverage = {
        name: float(rows[["news_tone", "news_count"]].notna().all(axis=1).mean())
        for name, rows in (("train", train), ("evaluation", test))
    }
    if min(news_coverage.values()) >= 0.8:
        groups["B1"] = [*base, "news_tone", "news_count"]
    youtube_measurement = (
        "unvalidated_crosslingual_sentiment_proxy: multilingual general sentiment model "
        "applied cross-lingually to Korean comments; not validated housing optimism"
    )
    youtube_coverage = {
        "status": "not_requested",
        "reason": "youtube_features=False",
        "training_available_months": 0,
        "training_total_months": int(train.month.nunique()),
        "evaluation_available_months": 0,
        "evaluation_total_months": int(test.month.nunique()),
        "minimum_training_available_months": 24,
        "minimum_evaluation_available_months": 6,
        "measurement": youtube_measurement,
    }
    if youtube_features:
        required_youtube = ["yt_tone", "yt_comment_count", "yt_available"]
        missing_youtube = [column for column in required_youtube if column not in frame]
        if missing_youtube:
            raise ValueError("YouTube 보조 실험 열이 없습니다: " + ", ".join(missing_youtube))
        if "B1" not in groups:
            raise ValueError("YouTube 보조 실험에는 80% 행 커버리지를 충족한 뉴스 B1이 필요합니다.")
        training_available_months = int(train.loc[train.yt_available.eq(1), "month"].nunique())
        evaluation_available_months = int(test.loc[test.yt_available.eq(1), "month"].nunique())
        enough_training = training_available_months >= 24
        enough_evaluation = evaluation_available_months >= 6
        included = enough_training and enough_evaluation
        youtube_coverage.update(
            {
                "status": "included" if included else "insufficient",
                "reason": (
                    "Y1 included; sparse months are handled by the train-only imputer"
                    if included
                    else "Y1 omitted: available YouTube months are below the 24 training / 6 evaluation minimum"
                ),
                "training_available_months": training_available_months,
                "evaluation_available_months": evaluation_available_months,
            }
        )
        if included:
            groups["Y1"] = [*groups["B1"], *required_youtube]
    topic_fit = {}
    if "B1" in groups and news_articles is not None:
        from housing_workbench.news import fit_news_topics

        topic_fit = fit_news_topics(
            news_articles, str(train.month.max()), tokenizer=topic_tokenizer
        )
        if topic_fit.get("status") == "ok":
            monthly = pd.DataFrame(topic_fit["monthly_topic_shares"]).set_index("month")
            # Last share is a reference because the shares sum to one.
            topic_columns = list(monthly.columns[:-1])
            for column in topic_columns:
                train[column] = train.month.map(monthly[column])
                test[column] = test.month.map(monthly[column])
            if all(rows[topic_columns].notna().all(axis=1).mean() >= 0.8 for rows in (train, test)):
                groups["B2"] = [*groups["B1"], *topic_columns]
    estimators = {
        "선형회귀": lambda: LinearRegression(),
        "랜덤포레스트": lambda: RandomForestRegressor(
            n_estimators=100, max_depth=5, min_samples_leaf=5, random_state=42, n_jobs=1
        ),
    }
    if include_xgboost:
        try:
            from xgboost import XGBRegressor
        except (ImportError, OSError) as error:
            raise ValueError(
                "XGBoost 환경을 확인하세요. uv sync --extra analysis가 필요합니다."
            ) from error
        estimators["XGBoost"] = lambda: XGBRegressor(
            n_estimators=100,
            max_depth=3,
            learning_rate=0.05,
            subsample=1,
            colsample_bytree=1,
            random_state=42,
            n_jobs=1,
            objective="reg:squarederror",
        )

    metrics, predictions = [], []

    def record(name: str, group: str, predicted) -> None:
        y_true = test.target
        metrics.append(
            {
                "model": name,
                "feature_group": group,
                "horizon_months": horizon,
                "mae_pp": float(mean_absolute_error(y_true, predicted)),
                "rmse_pp": float(mean_squared_error(y_true, predicted) ** 0.5),
                "r2": float(r2_score(y_true, predicted)) if y_true.nunique() > 1 else None,
                "n_train": len(train),
                "n_test": len(test),
                "train_end": train.month.max(),
                "test_start": test.month.min(),
                "test_end": test.month.max(),
            }
        )
        prediction = test[["gu_code", "gu", "month", "label_month"]].copy()
        prediction["model"], prediction["feature_group"] = name, group
        prediction["horizon_months"] = horizon
        prediction["y_true"], prediction["y_pred"] = y_true.to_numpy(), predicted
        predictions.append(prediction)

    record("과거 평균", "baseline", [float(train.target.mean())] * len(test))
    record("직전 변동률 지속", "baseline", test.past_return.to_numpy())
    for group, numeric in groups.items():
        features = [*numeric, "gu_code"]
        for name, factory in estimators.items():
            transform = ColumnTransformer(
                [
                    (
                        "num",
                        make_pipeline(
                            SimpleImputer(
                                strategy="median", add_indicator=True, keep_empty_features=True
                            ),
                            StandardScaler(),
                        ),
                        numeric,
                    ),
                    (
                        "gu",
                        OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                        ["gu_code"],
                    ),
                ]
            )
            model = make_pipeline(transform, factory())
            model.fit(train[features], train.target)
            record(name, group, model.predict(test[features]))

    context = {
        "horizon_months": horizon,
        "as_of_month": as_of,
        "origin_start": normalized_origin_start,
        "reporting_lag_months_assumed": reporting_lag,
        "train_months": train.month.nunique(),
        "test_months": test.month.nunique(),
        "evaluation_coverage": {
            "requested_start": test_start,
            "requested_end": test_end,
            "requested_window_rows": int(frame.month.between(test_start, test_end).sum()),
            "missing_target_rows": int(
                (frame.month.between(test_start, test_end) & frame.target.isna()).sum()
            ),
            "missing_persistence_rows_after_target": int(
                (
                    frame.month.between(test_start, test_end)
                    & frame.target.notna()
                    & frame.past_return.isna()
                ).sum()
            ),
            "evaluated_rows": len(test),
            "requested_month_count": len(pd.period_range(test_start, test_end, freq="M")),
            "eligible_test_months": sorted(test.month.unique().tolist()),
            "non_evaluated_months": sorted(
                set(pd.period_range(test_start, test_end, freq="M").astype(str)) - set(test.month)
            ),
            "immature_label_rows_with_known_price": int(
                (
                    frame.month.between(test_start, test_end)
                    & frame.target.notna()
                    & frame.label_available_month.gt(as_of)
                ).sum()
            ),
            "note": "모든 모델의 공정한 비교를 위해 성숙 정답과 직전 변동률이 모두 있는 공통 표본만 사용",
        },
        "last_training_label_available_month": train.label_available_month.max(),
        "target_distribution": {
            name: {
                "rows": len(rows),
                "mean_return_pct": float(rows.target.mean()),
                "median_return_pct": float(rows.target.median()),
                "negative_share": float(rows.target.lt(0).mean()),
            }
            for name, rows in (("train", train), ("evaluation", test))
        },
        "seed": 42,
        "features": groups,
        "topic_fit": topic_fit,
        "requested_text_processor": topic_tokenizer,
        "feature_train_digests": {
            group: hashlib.sha256(
                train[[*features, "gu_code", "target"]].to_csv(index=False).encode()
            ).hexdigest()
            for group, features in groups.items()
        },
        "news_coverage": {
            **news_coverage,
            "minimum_required_share": 0.8,
            "b1_included": "B1" in groups,
            "article_scoring_share_by_row": {
                name: {
                    "nonmissing_rows": int(rows.scored_share.notna().sum()),
                    "median": float(rows.scored_share.median())
                    if rows.scored_share.notna().any()
                    else None,
                    "minimum": float(rows.scored_share.min())
                    if rows.scored_share.notna().any()
                    else None,
                    "p10": float(rows.scored_share.quantile(0.1))
                    if rows.scored_share.notna().any()
                    else None,
                }
                for name, rows in (("train", train), ("evaluation", test))
                if "scored_share" in rows
            },
            "note": "80% 기준은 학습·평가 구·월 행에서 뉴스량과 방향 지수가 비결측인 비율입니다. 기사 점수 확인 비율이나 측정 정확도 기준이 아닙니다. 방향 지수는 점수가 매겨진 일부 제목만의 미검증 대리 지표이며, scored_share 분포를 별도로 기록합니다.",
        },
        "youtube_measurement": youtube_measurement,
        "youtube_coverage": youtube_coverage,
        "train_digest": hashlib.sha256(
            train[[*base, "gu_code", "target"]].to_csv(index=False).encode()
        ).hexdigest(),
        "evaluation_keys_sha256": hashlib.sha256(
            test[["gu_code", "month"]].to_csv(index=False).encode()
        ).hexdigest(),
        "information_mode": "current-snapshot retrospective; reporting lag is an assumption",
        "limitations": [
            "고정 설정 단일 holdout; rolling CV·튜닝·블록 CI는 후속 단계",
            "과거 신고 이력 미복원; 진정한 당시 정보 기반 검증이 아님",
            "정책·군집 예측 피처와 검증된 감성 라벨·미래 예측 구간은 포함하지 않음",
        ],
    }
    return pd.DataFrame(metrics), pd.concat(predictions, ignore_index=True), context


def run_rolling_validation(
    panel: pd.DataFrame,
    *,
    reserved_test_start: str,
    as_of_month: str,
    horizon: int = 24,
    reporting_lag: int = 1,
    requested_folds: int = 5,
    validation_months: int = 6,
    include_xgboost: bool = True,
    feature_ablation: bool = False,
    news_articles: pd.DataFrame | None = None,
    topic_tokenizer: str = "regex",
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Refit fixed models in expanding windows; never tune on the final holdout."""
    plan = expanding_window_plan(
        panel,
        reserved_test_start=reserved_test_start,
        as_of_month=as_of_month,
        horizon=horizon,
        reporting_lag=reporting_lag,
        requested_folds=requested_folds,
        validation_months=validation_months,
    )
    all_metrics, all_predictions, contexts = [], [], []
    for window in plan["folds"]:
        metrics, predictions, context = run_holdout(
            panel,
            test_start=window["start"],
            test_end=window["end"],
            horizon=horizon,
            reporting_lag=reporting_lag,
            include_xgboost=include_xgboost,
            as_of_month=plan["label_cutoff"],
            feature_ablation=feature_ablation,
            # Later titles cannot contribute to this validation window. Avoid
            # tokenizing and transforming the unused future corpus in every fold.
            news_articles=news_articles.loc[news_articles.month.le(window["end"])]
            if news_articles is not None
            else None,
            topic_tokenizer=topic_tokenizer,
        )
        metrics["fold"], predictions["fold"] = window["fold"], window["fold"]
        all_metrics.append(metrics)
        all_predictions.append(predictions)
        contexts.append({"fold": window["fold"], **context})
    metrics = pd.concat(all_metrics, ignore_index=True)
    predictions = pd.concat(all_predictions, ignore_index=True)
    # A feature group must be present in every fold to receive a pooled comparison.
    # A partially available news group remains visible only in the fold audit.
    summary = []
    mean_mae = metrics.loc[metrics.model.eq("과거 평균")].set_index("fold").mae_pp
    for (model, group), rows in predictions.groupby(["model", "feature_group"], sort=False):
        if rows.fold.nunique() != len(contexts):
            continue
        errors = rows.y_pred - rows.y_true
        fold_rows = metrics.loc[metrics.model.eq(model) & metrics.feature_group.eq(group)]
        summary.append(
            {
                "model": model,
                "feature_group": group,
                "horizon_months": horizon,
                "mae_pp": float(errors.abs().mean()),
                "rmse_pp": float(errors.pow(2).mean() ** 0.5),
                "n_test": len(rows),
                "folds": int(rows.fold.nunique()),
                "fold_wins_against_mean": int(
                    fold_rows.set_index("fold").mae_pp.lt(mean_mae).sum()
                ),
            }
        )
    context = {
        **plan,
        "method": "expanding-window; fixed settings; no hyperparameter selection",
        "execution_device": "cpu",
        "summary": summary,
        "fold_metrics": [
            {key: None if pd.isna(value) else value for key, value in row.items()}
            for row in metrics.to_dict(orient="records")
        ],
        "fold_contexts": contexts,
        "panel_sha256": hashlib.sha256(panel.to_csv(index=False).encode()).hexdigest(),
        "limitations": [
            "이미 확인한 최종 holdout을 사용하지 않는 탐색 진단이며, 미열람 시험에 의한 확인이 아닙니다.",
            "검증 기준월은 겹치지 않지만 목표 기간은 겹칠 수 있어 fold는 독립 표본이 아닙니다.",
            "현재 snapshot에 의한 회고 분석이며 과거 정정 이력을 복원하지 않았습니다.",
            "합산 MAE는 평가 행에 가중한 평균이며 신뢰구간·유의차·최종 모델 선정을 뜻하지 않습니다.",
        ],
    }
    return metrics, predictions, context
