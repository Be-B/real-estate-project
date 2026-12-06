"""고정 설정의 첫 회고 holdout 비교. 자동 튜닝·실시간 미래 예측을 수행하지 않는다."""

import hashlib
import re

import numpy as np
import pandas as pd

from housing_workbench.validation import expanding_window_plan, holdout_masks, price_labels

POLICY_DIRECTIONS = ("tighten", "ease", "supply")
POLICY_COLUMNS = ["policy_gap", *(f"policy_dir_{name}" for name in POLICY_DIRECTIONS)]
_POLICY_EVENT_COLUMNS = ["announced_date", "name_ko", "direction", "issuer", "source_url", "note"]
GANGNAM_CODES = ("11680", "11650", "11710")  # 강남구·서초구·송파구
GANGNAM_COLUMNS = ["gangnam3_ret_6m", "gangnam3_ret_12m"]
# Study v2 §16 B3 (proposal §4.2 ⑦): base-rate regime at the origin month × jeonse ratio.
RATE_REGIME_COLUMNS = ["rr_hike", "rr_cut", "rr_hike_x_jeonse", "rr_cut_x_jeonse"]
RATE_REGIME_LOOKBACK = 6


def validate_policy_events(events: pd.DataFrame) -> pd.DataFrame:
    """Check an officially sourced housing-policy event list and parse announcement dates."""
    missing = [column for column in _POLICY_EVENT_COLUMNS if column not in events]
    if missing:
        raise ValueError("정책 이벤트 파일 열이 부족합니다: " + ", ".join(missing))
    frame = events[_POLICY_EVENT_COLUMNS].copy()
    if frame.empty:
        raise ValueError("정책 이벤트가 없습니다.")
    dates = pd.to_datetime(frame.announced_date, format="%Y-%m-%d", errors="coerce")
    if dates.isna().any():
        raise ValueError("정책 발표일은 YYYY-MM-DD 형식이어야 합니다.")
    if not frame.direction.isin(POLICY_DIRECTIONS).all():
        raise ValueError("정책 방향은 tighten, ease, supply 중 하나여야 합니다.")
    for column in ("name_ko", "issuer", "source_url"):
        if frame[column].isna().any() or frame[column].astype(str).str.strip().eq("").any():
            raise ValueError(f"정책 이벤트의 {column}이 비어 있습니다.")
    if not frame.source_url.astype(str).str.match(r"https?://").all():
        raise ValueError("정책 이벤트 출처는 http(s) URL이어야 합니다.")
    frame["announced_date"] = dates
    frame["announced_month"] = dates.dt.to_period("M")
    return frame.sort_values("announced_date", kind="stable").reset_index(drop=True)


def policy_features(months: pd.Series, events: pd.DataFrame) -> pd.DataFrame:
    """Months since the latest event announced in an earlier month, and its direction."""
    events = validate_policy_events(events)
    rows = {}
    for month in pd.unique(months):
        period = pd.Period(month, freq="M")
        prior = events.loc[events.announced_month.lt(period)]
        if prior.empty:
            rows[month] = [float("nan"), *(0.0 for _ in POLICY_DIRECTIONS)]
            continue
        # Same-date announcements are treated together as the most recent event.
        latest = prior.loc[prior.announced_date.eq(prior.announced_date.max())]
        gap = float(period.ordinal - latest.announced_month.iloc[0].ordinal)
        rows[month] = [gap, *(float(latest.direction.eq(name).any()) for name in POLICY_DIRECTIONS)]
    table = pd.DataFrame.from_dict(rows, orient="index", columns=POLICY_COLUMNS)
    return table.reindex(months.to_numpy()).set_axis(months.index)


def news_attention_shock(frame: pd.DataFrame) -> pd.Series:
    """log(news_count / mean news_count of the 12 previous months) per district.

    The current month is excluded from the trailing mean. Missing unless all 12 earlier
    months are present and both counts are positive.
    """
    counts = pd.to_numeric(frame.news_count, errors="coerce").astype(float)
    codes = frame.gu_code.astype(str)
    periods = pd.PeriodIndex(frame.month, freq="M")
    table = pd.Series(
        counts.to_numpy(), index=pd.MultiIndex.from_arrays([codes, periods.astype(str)])
    )
    prior = np.column_stack(
        [
            table.reindex(
                pd.MultiIndex.from_arrays([codes, (periods - lag).astype(str)])
            ).to_numpy()
            for lag in range(1, 13)
        ]
    )
    trailing = prior.mean(axis=1)
    current = counts.to_numpy()
    valid = (current > 0) & (trailing > 0)
    shock = np.full(len(frame), np.nan)
    shock[valid] = np.log(current[valid] / trailing[valid])
    return pd.Series(shock, index=frame.index)


def rate_regime_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Regime dummies from the sign of base_rate(t) - base_rate(t-6) and their jeonse products.

    Uses only the origin month t and t-6 base rate (known at t) and the origin-month
    jeonse ratio already in B0. Rows without a t-6 rate are missing (imputed downstream).
    """
    rates = frame.groupby("month").base_rate.first()
    rates.index = pd.PeriodIndex(rates.index, freq="M")
    month = pd.PeriodIndex(frame.month, freq="M")
    now = month.map(lambda m: rates.get(m, float("nan")))
    past = month.map(lambda m: rates.get(m - RATE_REGIME_LOOKBACK, float("nan")))
    delta = pd.Series(list(now), index=frame.index, dtype=float) - pd.Series(
        list(past), index=frame.index, dtype=float
    )
    hike = delta.gt(1e-12).astype(float).where(delta.notna())
    cut = delta.lt(-1e-12).astype(float).where(delta.notna())
    out = pd.DataFrame({"rr_hike": hike, "rr_cut": cut}, index=frame.index)
    out["rr_hike_x_jeonse"] = out.rr_hike * frame.jeonse_ratio
    out["rr_cut_x_jeonse"] = out.rr_cut * frame.jeonse_ratio
    return out[RATE_REGIME_COLUMNS]


def gangnam_spillover(frame: pd.DataFrame) -> pd.DataFrame:
    """Same-month mean of the 강남·서초·송파 ret_6m and ret_12m (available districts only)."""
    rows = frame.loc[frame.gu_code.astype(str).isin(GANGNAM_CODES)]
    if rows.empty:
        raise ValueError("강남 파급(B0g)에는 강남구·서초구·송파구 행이 필요합니다.")
    means = rows.groupby("month")[["ret_6m", "ret_12m"]].mean()
    return pd.DataFrame(
        {
            column: frame.month.map(means[source])
            for column, source in zip(GANGNAM_COLUMNS, ("ret_6m", "ret_12m"), strict=True)
        },
        index=frame.index,
    )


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
    cluster_feature: bool = False,
    policy_events: pd.DataFrame | None = None,
    opinion_only: bool = False,
    news_attention_feature: bool = False,
    gangnam_spillover_feature: bool = False,
    target: str = "price",
    topic_tone: pd.DataFrame | None = None,
    rate_regime_interaction: bool = False,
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

    frame = price_labels(panel, horizon, reporting_lag, target)
    # Optional derived columns use the full panel (like the lag features) and only months at
    # or before each row's origin month, under the same origin-month information convention.
    if news_attention_feature:
        if "news_count" not in frame:
            raise ValueError("뉴스 관심도 충격(B0v)에는 news_count 열이 필요합니다.")
        frame["news_attention"] = news_attention_shock(frame)
    if gangnam_spillover_feature:
        frame[GANGNAM_COLUMNS] = gangnam_spillover(frame)
    if rate_regime_interaction:
        frame[RATE_REGIME_COLUMNS] = rate_regime_features(frame)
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
    extra_context = {}
    if cluster_feature:
        from housing_workbench.clustering import cluster_districts

        # District types use only panel months through the last month in which a
        # training label became available; that month precedes the first test origin.
        cluster_end = str(train.label_available_month.max())
        cluster_fit = cluster_districts(panel, training_end=cluster_end, seed=42)
        cluster_context = {
            "training_end": cluster_end,
            "status": cluster_fit["status"],
            "reason": cluster_fit["reason"],
            "b0c_included": False,
        }
        if cluster_fit.get("assignments"):
            assigned = {
                str(row["gu_code"]): int(row["cluster"]) for row in cluster_fit["assignments"]
            }
            cluster_columns = [f"cluster_{k}" for k in range(1, cluster_fit["selected_k"] + 1)]
            for rows in (train, test):
                types = rows.gu_code.astype(str).map(assigned)
                for k, column in enumerate(cluster_columns, start=1):
                    rows[column] = types.eq(k).astype(float)
            groups["B0c"] = [*base, *cluster_columns]
            cluster_context.update(
                {
                    "b0c_included": True,
                    "selected_k": cluster_fit["selected_k"],
                    "selected_silhouette": cluster_fit["selected_silhouette"],
                    "selected_mean_pairwise_ari": cluster_fit["selected_mean_pairwise_ari"],
                    "assignments": [
                        {key: row[key] for key in ("gu_code", "gu", "cluster")}
                        for row in cluster_fit["assignments"]
                    ],
                    "excluded_districts": cluster_fit["excluded_districts"],
                    "encoding": "one-hot cluster_k columns; unassigned districts are all zero",
                }
            )
        extra_context["cluster_feature"] = cluster_context
    if policy_events is not None:
        events = validate_policy_events(policy_events)
        for rows in (train, test):
            rows[POLICY_COLUMNS] = policy_features(rows.month, events)
        groups["B0p"] = [*base, *POLICY_COLUMNS]
        extra_context["policy_feature"] = {
            "events": len(events),
            "first_announced_date": events.announced_date.min().strftime("%Y-%m-%d"),
            "last_announced_date": events.announced_date.max().strftime("%Y-%m-%d"),
            "direction_counts": {
                name: int(events.direction.eq(name).sum()) for name in POLICY_DIRECTIONS
            },
            "definition": (
                "policy_gap = row month minus announcement month of the latest event announced "
                "in an earlier month (1 in the first effective month); direction one-hot of that "
                "event, same-date events combined; before the first event gap is missing and "
                "imputed by the training-median imputer with a missing indicator"
            ),
            "train_rows_before_first_event": int(train.policy_gap.isna().sum()),
            "evaluation_rows_before_first_event": int(test.policy_gap.isna().sum()),
        }
    if news_attention_feature:
        groups["B0v"] = [*base, "news_attention"]
        extra_context["news_attention_feature"] = {
            "definition": (
                "news_attention = log(news_count / mean news_count of the 12 previous months) "
                "per district; the origin month is excluded from the trailing mean; missing "
                "unless all 12 earlier months exist and both counts are positive; missing rows "
                "are imputed by the training-median imputer with a missing indicator"
            ),
            "train_missing_rows": int(train.news_attention.isna().sum()),
            "evaluation_missing_rows": int(test.news_attention.isna().sum()),
        }
    if gangnam_spillover_feature:
        groups["B0g"] = [*base, *GANGNAM_COLUMNS]
        extra_context["gangnam_spillover_feature"] = {
            "districts": list(GANGNAM_CODES),
            "definition": (
                "gangnam3_ret_6m/12m = mean over 강남구·서초구·송파구 (available rows) of the "
                "origin-month ret_6m/ret_12m, i.e. prices observed by the origin month under "
                "the same convention as the B0 lag features"
            ),
            "train_missing_rows": int(train[GANGNAM_COLUMNS].isna().any(axis=1).sum()),
            "evaluation_missing_rows": int(test[GANGNAM_COLUMNS].isna().any(axis=1).sum()),
        }
    if rate_regime_interaction:
        groups["B0r"] = [*base, *RATE_REGIME_COLUMNS]
        extra_context["rate_regime_feature"] = {
            "definition": (
                "rr_hike/rr_cut = sign of base_rate(t) - base_rate(t-6) at the origin month "
                "(> 0 hike, < 0 cut, 0 hold = reference); rr_*_x_jeonse = dummy x origin-month "
                "jeonse_ratio; rows without a t-6 rate are imputed by the training-median imputer"
            ),
            "protocol": "docs/study-v2-protocol.md §16.6 B3",
            "train_missing_rows": int(train[RATE_REGIME_COLUMNS].isna().any(axis=1).sum()),
            "evaluation_missing_rows": int(test[RATE_REGIME_COLUMNS].isna().any(axis=1).sum()),
        }
    if topic_tone is not None:
        # Seoul-level monthly topic tones (protocol appendix I item 4), keyed by the news
        # month and joined at the origin month like news_tone; the topic model must have been
        # fitted on titles up to the last training origin month only.
        topic_end = topic_tone.attrs.get("training_end")
        if topic_end is None or str(topic_end) > str(train.month.max()):
            raise ValueError("주제 논조의 토픽 학습 종료 월이 학습 구간 마지막 월보다 늦습니다.")
        topic_columns = list(topic_tone.columns)
        for rows in (train, test):
            for column in topic_columns:
                rows[column] = rows.month.map(topic_tone[column])
        groups["B0topic"] = [*base, *topic_columns]
        extra_context["topic_tone_feature"] = {
            "training_end": str(topic_end),
            "columns": topic_columns,
            "train_missing_rows": int(train[topic_columns].isna().any(axis=1).sum()),
            "evaluation_missing_rows": int(test[topic_columns].isna().any(axis=1).sum()),
        }
    if target != "price":
        extra_context["target"] = {
            "name": target,
            "definition": "100 x log change of trade_cnt"
            if target == "trade"
            else "% change of jeonse_per_m2",
            "persistence_baseline": "same change over the preceding horizon months",
        }
    if opinion_only:
        # Opinion-only groups: district one-hot alone (G0) plus news (N) or YouTube (Yo)
        # columns, under the same coverage rules as B1 and Y1.
        groups["G0"] = []
        if "B1" in groups:
            groups["N"] = ["news_tone", "news_count"]
        if "Y1" in groups:
            groups["Yo"] = ["yt_tone", "yt_comment_count", "yt_available"]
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
            numeric_steps = [
                (
                    "num",
                    make_pipeline(
                        SimpleImputer(
                            strategy="median", add_indicator=True, keep_empty_features=True
                        ),
                        StandardScaler(),
                    ),
                    numeric,
                )
            ]
            transform = ColumnTransformer(
                [
                    # G0 has no numeric columns; only the district one-hot remains.
                    *(numeric_steps if numeric else []),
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
        **extra_context,
        "limitations": [
            "고정 설정 단일 holdout; rolling CV·튜닝·블록 CI는 후속 단계",
            "과거 신고 이력 미복원; 진정한 당시 정보 기반 검증이 아님",
            "정책·군집 예측 피처와 검증된 감성 라벨·미래 예측 구간은 포함하지 않음"
            if not {"cluster_feature", "policy_feature"} & set(extra_context)
            else "검증된 감성 라벨·미래 예측 구간은 포함하지 않음; 정책·군집 피처는 탐색적 B0p·B0c 비교로만 포함",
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
    cluster_feature: bool = False,
    policy_events: pd.DataFrame | None = None,
    opinion_only: bool = False,
    news_attention_feature: bool = False,
    gangnam_spillover_feature: bool = False,
    rate_regime_interaction: bool = False,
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
            cluster_feature=cluster_feature,
            policy_events=policy_events,
            opinion_only=opinion_only,
            news_attention_feature=news_attention_feature,
            gangnam_spillover_feature=gangnam_spillover_feature,
            rate_regime_interaction=rate_regime_interaction,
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
