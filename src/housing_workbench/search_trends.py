"""Google Trends search interest as a Seoul-wide B0t feature (appendix H item 6; exploratory).

``run_holdout`` has no hook for extra numeric groups, so B0t is fitted here with a copy
of its fixed pipeline. Every call re-fits B0 the same way and checks that it reproduces
``run_holdout``'s B0 predictions, so the B0t − B0 comparison uses identical settings.
"""

import json
import time

import numpy as np
import pandas as pd

from housing_workbench.experiments import run_holdout
from housing_workbench.validation import expanding_window_plan, holdout_masks, price_labels

TREND_TERMS = {"gt_jipgap": "집값", "gt_apt_trade": "아파트 매매", "gt_realestate": "부동산"}
_EXPLORE_URL = "https://trends.google.com/trends/api/explore"
_MULTILINE_URL = "https://trends.google.com/trends/api/widgetdata/multiline"
_USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"


def _strip_prefix(text: str) -> dict:
    # Trends JSON responses start with an anti-XSSI prefix such as ")]}'".
    return json.loads(text[text.index("{") :])


def fetch_google_trends(
    terms: list[str],
    *,
    geo: str = "KR",
    start: str = "2014-01-01",
    end: str = "2026-10-31",
    session=None,
    retries: int = 4,
    wait_seconds: float = 20.0,
) -> dict:
    """One request for all terms (relative values); returns raw payload texts and attempts."""
    import requests

    session = session or requests.Session()
    session.headers.setdefault("User-Agent", _USER_AGENT)
    attempts = []

    def get(url: str, params: dict) -> str | None:
        for attempt in range(1, retries + 1):
            try:
                response = session.get(url, params=params, timeout=30)
                status = response.status_code
            except requests.RequestException as error:
                status, response = f"error:{type(error).__name__}", None
            attempts.append(
                {"endpoint": url.rsplit("/", 1)[-1], "attempt": attempt, "status": status}
            )
            if status == 200:
                return response.text
            if attempt < retries:
                time.sleep(wait_seconds * attempt)
        return None

    request = {
        "comparisonItem": [
            {"keyword": term, "geo": geo, "time": f"{start} {end}"} for term in terms
        ],
        "category": 0,
        "property": "",
    }
    common = {"hl": "ko", "tz": "-540"}
    explore = get(_EXPLORE_URL, {**common, "req": json.dumps(request, ensure_ascii=False)})
    if explore is None:
        return {"status": "collection_blocked", "attempts": attempts}
    widgets = [w for w in _strip_prefix(explore)["widgets"] if w.get("id") == "TIMESERIES"]
    if not widgets:
        return {"status": "collection_blocked", "attempts": attempts, "reason": "no TIMESERIES"}
    time.sleep(min(wait_seconds, 5.0))
    multiline = get(
        _MULTILINE_URL,
        {
            **common,
            "req": json.dumps(widgets[0]["request"], ensure_ascii=False),
            "token": widgets[0]["token"],
        },
    )
    if multiline is None:
        return {"status": "collection_blocked", "attempts": attempts}
    return {
        "status": "collected",
        "terms": terms,
        "geo": geo,
        "time": f"{start} {end}",
        "attempts": attempts,
        "multiline": multiline,
    }


def parse_multiline(text: str, columns: list[str]) -> pd.DataFrame:
    """Monthly relative interest (0–100 over the jointly requested terms and period)."""
    rows = _strip_prefix(text)["default"]["timelineData"]
    frame = pd.DataFrame(
        [[int(row["time"]), *row["value"]] for row in rows], columns=["time", *columns]
    )
    if any(len(row["value"]) != len(columns) for row in rows):
        raise ValueError("검색어 수와 Trends 값 개수가 다릅니다.")
    frame["month"] = pd.to_datetime(frame.time, unit="s").dt.to_period("M").astype(str)
    if frame.month.duplicated().any():
        raise ValueError("Trends 월이 중복되었습니다.")
    return frame[["month", *columns]].astype({column: float for column in columns})


def add_trend_features(panel: pd.DataFrame, trends: pd.DataFrame, *, lag: int = 1) -> pd.DataFrame:
    """Attach the value published for month m − lag to every district row of month m."""
    columns = [column for column in trends if column != "month"]
    shifted = trends.assign(
        month=(pd.PeriodIndex(trends.month, freq="M") + lag).astype(str)
    ).set_index("month")
    output = panel.copy()
    for column in columns:
        output[column] = output.month.astype(str).map(shifted[column])
    return output


def _estimators(include_xgboost: bool) -> dict:
    # Same fixed settings as experiments.run_holdout.
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import LinearRegression

    estimators = {
        "선형회귀": lambda: LinearRegression(),
        "랜덤포레스트": lambda: RandomForestRegressor(
            n_estimators=100, max_depth=5, min_samples_leaf=5, random_state=42, n_jobs=1
        ),
    }
    if include_xgboost:
        from xgboost import XGBRegressor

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
    return estimators


def _fit_group(train, test, numeric: list[str], include_xgboost: bool) -> dict:
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    features = [*numeric, "gu_code"]
    output = {}
    for name, factory in _estimators(include_xgboost).items():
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
                ("gu", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["gu_code"]),
            ]
        )
        model = make_pipeline(transform, factory())
        model.fit(train[features], train.target)
        output[name] = model.predict(test[features])
    return output


def run_holdout_with_trends(
    panel: pd.DataFrame,
    *,
    test_start: str,
    test_end: str,
    horizon: int,
    as_of_month: str,
    reporting_lag: int = 1,
    include_xgboost: bool = True,
    trend_columns: list[str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """run_holdout(feature_ablation=True) outputs plus a B0t group (B0 + trend columns)."""
    trend_columns = trend_columns or list(TREND_TERMS)
    metrics, predictions, context = run_holdout(
        panel,
        test_start=test_start,
        test_end=test_end,
        horizon=horizon,
        reporting_lag=reporting_lag,
        include_xgboost=include_xgboost,
        as_of_month=as_of_month,
        feature_ablation=True,
    )
    frame = price_labels(panel, horizon, reporting_lag)
    as_of = str(pd.Period(as_of_month, freq="M"))
    train_mask, test_mask = holdout_masks(frame, test_start, test_end, as_of_month=as_of)
    train, test = frame.loc[train_mask].copy(), frame.loc[test_mask].copy()
    base = context["features"]["B0"]
    replicated = _fit_group(train, test, base, include_xgboost)
    for name, values in replicated.items():
        official = predictions.loc[
            predictions.model.eq(name) & predictions.feature_group.eq("B0"), "y_pred"
        ].to_numpy()
        if len(official) != len(values) or not np.allclose(official, values, atol=1e-9):
            raise ValueError(f"{name} B0 재현이 run_holdout 결과와 다릅니다.")
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

    group = [*base, *trend_columns]
    extra_metrics, extra_predictions = [], []
    for name, values in _fit_group(train, test, group, include_xgboost).items():
        reference = metrics.loc[metrics.model.eq(name) & metrics.feature_group.eq("B0")].iloc[0]
        extra_metrics.append(
            {
                **reference.to_dict(),
                "feature_group": "B0t",
                "mae_pp": float(mean_absolute_error(test.target, values)),
                "rmse_pp": float(mean_squared_error(test.target, values) ** 0.5),
                "r2": float(r2_score(test.target, values)),
            }
        )
        rows = test[["gu_code", "gu", "month", "label_month"]].copy()
        rows["model"], rows["feature_group"], rows["horizon_months"] = name, "B0t", horizon
        rows["y_true"], rows["y_pred"] = test.target.to_numpy(), values
        extra_predictions.append(rows)
    context = {
        **context,
        "features": {**context["features"], "B0t": group},
        "b0_replication_check": "passed",
        "trend_feature_train_coverage": float(train[trend_columns].notna().all(axis=1).mean()),
    }
    return (
        pd.concat([metrics, pd.DataFrame(extra_metrics)], ignore_index=True),
        pd.concat([predictions, *extra_predictions], ignore_index=True),
        context,
    )


def run_rolling_with_trends(
    panel: pd.DataFrame,
    *,
    reserved_test_start: str,
    as_of_month: str,
    horizon: int,
    reporting_lag: int = 1,
    requested_folds: int = 5,
    validation_months: int = 6,
    include_xgboost: bool = True,
) -> tuple[pd.DataFrame, dict]:
    """Expanding-window folds as in run_rolling_validation; returns pooled predictions."""
    plan = expanding_window_plan(
        panel,
        reserved_test_start=reserved_test_start,
        as_of_month=as_of_month,
        horizon=horizon,
        reporting_lag=reporting_lag,
        requested_folds=requested_folds,
        validation_months=validation_months,
    )
    pooled = []
    for window in plan["folds"]:
        _, predictions, _ = run_holdout_with_trends(
            panel,
            test_start=window["start"],
            test_end=window["end"],
            horizon=horizon,
            as_of_month=plan["label_cutoff"],
            reporting_lag=reporting_lag,
            include_xgboost=include_xgboost,
        )
        predictions["fold"] = window["fold"]
        pooled.append(predictions)
    return pd.concat(pooled, ignore_index=True), plan
