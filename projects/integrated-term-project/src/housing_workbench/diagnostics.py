"""Offline, leakage-aware diagnostics for a stored retrospective experiment."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Mapping

import numpy as np
import pandas as pd

from housing_workbench.validation import holdout_masks, price_labels


def _number(value):
    if value is None or pd.isna(value):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _records(frame: pd.DataFrame) -> list[dict]:
    return [
        {
            str(key): (
                None if pd.isna(value) else value.item() if isinstance(value, np.generic) else value
            )
            for key, value in row.items()
        }
        for row in frame.to_dict(orient="records")
    ]


def _json_safe(value):
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def monthly_block_bootstrap(
    monthly_differences: pd.Series,
    *,
    block_months: int,
    seed: int,
    repetitions: int = 2000,
) -> dict:
    """Moving-block CI on monthly paired-loss differences; negative favors the model."""
    if isinstance(block_months, bool) or not isinstance(block_months, int) or block_months < 1:
        raise ValueError("블록 길이는 1 이상의 정수 개월이어야 합니다.")
    monthly = pd.to_numeric(monthly_differences, errors="coerce").copy()
    monthly.index = pd.PeriodIndex(monthly.index, freq="M")
    if monthly.index.has_duplicates:
        raise ValueError("월별 오차 차이에 중복 월이 있습니다.")
    monthly = monthly.sort_index()
    values = monthly.dropna().to_numpy(float)
    if len(values) == 0:
        raise ValueError("월별 오차 차이가 없습니다.")
    calendar = pd.period_range(monthly.index.min(), monthly.index.max(), freq="M")
    missing_months = int(monthly.reindex(calendar).isna().sum())
    effective = len(values) // block_months
    point = float(values.mean())
    interpretation = (
        "tie"
        if math.isclose(point, 0, abs_tol=1e-12)
        else "negative_favors_model"
        if point < 0
        else "positive_favors_mean_baseline"
    )
    result = {
        "mean_error_difference_pp": point,
        "interpretation": interpretation,
        "months": len(values),
        "block_months": block_months,
        "effective_nonoverlap_blocks": effective,
        "repetitions": repetitions,
        "ci_95": None,
        "missing_calendar_months": missing_months,
        "status": "insufficient_blocks" if effective < 5 else "computed",
    }
    if missing_months:
        result["status"] = "calendar_gaps"
        result["note"] = "빠진 달을 이어 붙이면 월 블록 길이가 달라지므로 신뢰구간을 보류했습니다."
        return result
    if effective < 5:
        result["note"] = "유효 비중첩 블록이 5개 미만이라 신뢰구간을 계산하지 않았습니다."
        return result
    rng = np.random.default_rng(seed)
    starts = np.arange(len(values) - block_months + 1)
    draws = []
    needed = math.ceil(len(values) / block_months)
    for _ in range(repetitions):
        selected = rng.choice(starts, size=needed, replace=True)
        sample = np.concatenate([values[start : start + block_months] for start in selected])[
            : len(values)
        ]
        draws.append(sample.mean())
    result["ci_95"] = [float(value) for value in np.quantile(draws, [0.025, 0.975])]
    result["note"] = "월 안의 모든 구를 함께 유지한 이동 블록 재표집입니다."
    return result


def paired_error_differences(predictions: pd.DataFrame, *, block_months: int, seed: int) -> dict:
    required = {"gu_code", "month", "model", "feature_group", "y_true", "y_pred"}
    if not required <= set(predictions):
        raise ValueError("모델 비교 예측 열이 부족합니다.")
    baseline = predictions.loc[
        predictions.model.eq("과거 평균") & predictions.feature_group.eq("baseline")
    ].copy()
    if baseline.duplicated(["gu_code", "month"]).any() or baseline.empty:
        raise ValueError("과거 평균 기준선의 구·월 키가 유효하지 않습니다.")
    baseline["baseline_error"] = (baseline.y_pred - baseline.y_true).abs()
    output = []
    for (model, group), rows in predictions.groupby(["model", "feature_group"], sort=False):
        if model == "과거 평균" and group == "baseline":
            continue
        paired = rows.merge(
            baseline[["gu_code", "month", "y_true", "baseline_error"]],
            on=["gu_code", "month"],
            how="inner",
            validate="one_to_one",
            suffixes=("", "_baseline"),
        )
        if len(paired) != len(rows) or not np.allclose(paired.y_true, paired.y_true_baseline):
            raise ValueError("모델과 기준선이 같은 구·월·정답 표본을 사용하지 않습니다.")
        paired["difference"] = (paired.y_pred - paired.y_true).abs() - paired.baseline_error
        monthly = paired.groupby("month", sort=True).difference.mean()
        result = monthly_block_bootstrap(
            monthly, block_months=block_months, seed=seed, repetitions=2000
        )
        output.append(
            {
                "model": model,
                "feature_group": group,
                "paired_rows": len(paired),
                **result,
            }
        )
    return {
        "loss": "absolute error percentage points",
        "difference": "model absolute error minus mean-baseline absolute error",
        "month_cluster_rule": "average all districts within month before resampling",
        "models": output,
    }


def _target_eda(frame: pd.DataFrame, as_of: str) -> dict:
    observed = frame.loc[frame.target.notna() & frame.label_available_month.le(as_of)].copy()
    values = observed.target.to_numpy(float)
    counts, edges = np.histogram(values, bins=min(20, max(5, round(math.sqrt(len(values))))))
    years = (
        observed.assign(year=observed.month.str[:4])
        .groupby("year")
        .target.agg(
            rows="size",
            mean="mean",
            median="median",
            std="std",
            q25=lambda x: x.quantile(0.25),
            q75=lambda x: x.quantile(0.75),
        )
        .reset_index()
    )
    features = [
        name
        for name in (
            "price_per_m2",
            "jeonse_ratio",
            "base_rate",
            "trade_cnt",
            "ret_6m",
            "ret_12m",
            "rate_chg",
            "bldg_age",
        )
        if name in observed
        and observed[name].notna().sum() >= 3
        and observed[name].nunique(dropna=True) > 1
        and observed.target.nunique(dropna=True) > 1
    ]
    correlations = []
    for feature in features:
        sample = observed[[feature, "target"]].dropna()
        value = sample[feature].corr(sample.target, method="spearman")
        correlations.append({"feature": feature, "rho": _number(value), "rows": len(sample)})
    result = {
        "scope": "targets known by snapshot as-of month",
        "rows": len(observed),
        "histogram": {"counts": counts.tolist(), "edges": edges.tolist()},
        "quantiles": {
            str(q): float(observed.target.quantile(q)) for q in (0, 0.1, 0.25, 0.5, 0.75, 0.9, 1)
        },
        "year_summaries": _records(years),
        "spearman_correlations": correlations,
        "note": "상관은 시계열·구 의존성을 보정한 인과 효과가 아닙니다.",
    }
    return result


def _quality(panel: pd.DataFrame) -> dict:
    monthly_rate = panel.groupby("month").base_rate.mean().dropna()
    q1, q2 = monthly_rate.quantile([1 / 3, 2 / 3])
    regimes = pd.Series("중금리", index=monthly_rate.index)
    regimes.loc[monthly_rate.le(q1)] = "저금리"
    regimes.loc[monthly_rate.ge(q2)] = "고금리"
    rows = panel.assign(rate_regime=panel.month.map(regimes)).dropna(subset=["rate_regime"])
    summary = (
        rows.groupby("rate_regime", observed=True)
        .agg(rows=("month", "size"), missing_prices=("missing_price", "sum"))
        .reset_index()
    )
    summary["missing_share"] = summary.missing_prices / summary.rows
    return {
        "rate_cutpoints_pct": [float(q1), float(q2)],
        "by_rate_regime": _records(summary),
        "note": "금리 국면별 결측 비율의 기술 통계이며 결측 메커니즘이나 MNAR을 입증하지 않습니다.",
    }


def _linear_diagnostics(train: pd.DataFrame, seed: int) -> dict:
    try:
        import statsmodels.api as sm
        from scipy import stats
        from statsmodels.stats.diagnostic import het_breuschpagan
        from statsmodels.stats.outliers_influence import variance_inflation_factor
        from statsmodels.stats.stattools import durbin_watson
    except ImportError as error:
        raise ValueError(
            "통계 진단 환경이 없습니다. uv sync --extra analysis가 필요합니다."
        ) from error
    candidates = [
        "price_per_m2",
        "jeonse_ratio",
        "base_rate",
        "trade_cnt",
        "ret_6m",
        "ret_12m",
        "rate_chg",
    ]
    if "bldg_age" in train:
        candidates.append("bldg_age")
    if train[["news_tone", "news_count"]].notna().all(axis=1).mean() >= 0.8:
        candidates.extend(["news_tone", "news_count"])
    usable = [
        name
        for name in candidates
        if train[name].notna().sum() >= 3 and train[name].nunique(dropna=True) > 1
    ]
    if not usable:
        raise ValueError("선형회귀에 사용할 변동 피처가 없습니다.")
    x = train[usable].apply(pd.to_numeric).copy()
    medians = x.median()
    x = x.fillna(medians)
    means, scales = x.mean(), x.std(ddof=0)
    usable = [name for name in usable if scales[name] > 0 and math.isfinite(scales[name])]
    x = (x[usable] - means[usable]) / scales[usable]
    # Drop exact linear dependencies deterministically, preserving proposal feature order.
    kept = []
    for feature in usable:
        candidate = x[[*kept, feature]].to_numpy()
        if np.linalg.matrix_rank(candidate) > len(kept):
            kept.append(feature)
    x = x[kept]
    design = sm.add_constant(x, has_constant="add")
    model = sm.OLS(train.target.to_numpy(float), design).fit()
    coefficients = [
        {
            "feature": name,
            "coefficient_pp_per_sd": float(model.params[name]),
            "standard_error": float(model.bse[name]),
            "p_value_naive": float(model.pvalues[name]),
        }
        for name in kept
    ]
    vif = []
    for index, name in enumerate(kept, start=1):
        value = variance_inflation_factor(design.to_numpy(), index)
        vif.append({"feature": name, "vif": _number(value)})
    residual = pd.Series(model.resid, index=train.index)
    rng = np.random.default_rng(seed)
    sample = residual.to_numpy()
    if len(sample) > 5000:
        sample = sample[rng.choice(len(sample), 5000, replace=False)]
    shapiro = stats.shapiro(sample)
    theoretical, ordered = stats.probplot(residual, dist="norm", fit=False)
    indices = np.unique(np.linspace(0, len(ordered) - 1, min(41, len(ordered))).astype(int))
    qq = [{"theoretical": float(theoretical[i]), "residual": float(ordered[i])} for i in indices]
    bp = het_breuschpagan(residual, design)
    monthly = train[["month"]].assign(residual=residual).groupby("month").residual.mean()
    acf = [
        {"lag_months": lag, "correlation": _number(monthly.autocorr(lag))}
        for lag in range(1, min(12, len(monthly) - 1) + 1)
    ]
    digest = hashlib.sha256(
        train[["gu_code", "month", "target", *kept]].to_csv(index=False).encode()
    ).hexdigest()
    return {
        "fit_scope": "training rows only",
        "rows": len(train),
        "features": kept,
        "coefficient_unit": "target percentage points per 1 training SD",
        "coefficients": coefficients,
        "vif": vif,
        "r_squared": float(model.rsquared),
        "adjusted_r_squared": float(model.rsquared_adj),
        "residual_diagnostics": {
            "qq_points": qq,
            "shapiro": {
                "rows": len(sample),
                "statistic": float(shapiro.statistic),
                "p_value_naive": float(shapiro.pvalue),
            },
            "breusch_pagan": {"lm_statistic": float(bp[0]), "p_value_naive": float(bp[1])},
            "durbin_watson_row_order": float(durbin_watson(residual)),
            "monthly_mean_residual_acf": acf,
        },
        "train_digest": digest,
        "note": "계수와 p값은 설명적 연관성입니다. 구·월 패널 의존성을 보정한 인과 추정이 아니며 p값은 참고용입니다.",
    }


def _permutation_importance(
    train: pd.DataFrame,
    test: pd.DataFrame,
    predictions: pd.DataFrame,
    seed: int,
    *,
    feature_group: str = "B0",
    numeric_features: list[str] | None = None,
) -> dict:
    try:
        from sklearn.compose import ColumnTransformer
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.impute import SimpleImputer
        from sklearn.inspection import permutation_importance
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import OneHotEncoder, StandardScaler
    except ImportError as error:
        raise ValueError(
            "모델 진단 환경이 없습니다. uv sync --extra analysis가 필요합니다."
        ) from error
    numeric = [
        name
        for name in (
            "price_per_m2",
            "jeonse_ratio",
            "base_rate",
            "trade_cnt",
            "ret_6m",
            "ret_12m",
            "rate_chg",
            "bldg_age",
        )
        if name in train
    ]
    if numeric_features is not None:
        numeric = numeric_features
    features = [*numeric, "gu_code"]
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
    factories = {
        "랜덤포레스트": lambda: RandomForestRegressor(
            n_estimators=100, max_depth=5, min_samples_leaf=5, random_state=42, n_jobs=1
        ),
    }
    if predictions.model.eq("XGBoost").any():
        try:
            from xgboost import XGBRegressor
        except (ImportError, OSError) as error:
            raise ValueError("XGBoost 진단 환경을 확인하세요.") from error
        factories["XGBoost"] = lambda: XGBRegressor(
            n_estimators=100,
            max_depth=3,
            learning_rate=0.05,
            subsample=1,
            colsample_bytree=1,
            random_state=42,
            n_jobs=1,
            objective="reg:squarederror",
        )
    results, refit_checks = [], []
    for model_name, factory in factories.items():
        if not predictions.model.eq(model_name).any():
            continue
        model = make_pipeline(transform, factory())
        model.fit(train[features], train.target)
        refit = model.predict(test[features])
        stored = (
            predictions.loc[
                predictions.model.eq(model_name) & predictions.feature_group.eq(feature_group)
            ]
            .set_index(["gu_code", "month"])
            .y_pred.reindex(pd.MultiIndex.from_frame(test[["gu_code", "month"]]))
            .to_numpy()
        )
        if (
            len(stored) != len(refit)
            or not np.isfinite(stored).all()
            or not np.allclose(stored, refit, rtol=1e-7, atol=1e-7)
        ):
            raise ValueError(
                f"{model_name} 재적합 예측이 저장된 {feature_group} 시험 예측과 일치하지 않습니다."
            )
        refit_checks.append(
            {
                "model": model_name,
                "feature_group": feature_group,
                "max_abs_difference": float(np.max(np.abs(stored - refit))),
            }
        )
        importance = permutation_importance(
            model,
            test[features],
            test.target,
            scoring="neg_mean_absolute_error",
            n_repeats=10,
            random_state=seed,
            n_jobs=1,
        )
        for feature, mean, std in zip(
            features, importance.importances_mean, importance.importances_std, strict=True
        ):
            results.append(
                {
                    "model": model_name,
                    "feature_group": feature_group,
                    "feature": feature,
                    "mae_increase_pp": float(mean),
                    "repeat_std_pp": float(std),
                }
            )
    return {
        "scope": "post-hoc on the already inspected final holdout; fixed model settings; no selection",
        "repeats": 10,
        "refit_checks": refit_checks,
        "rows": results,
        "note": "양수는 해당 피처를 섞었을 때 MAE가 증가했음을 뜻합니다. 상관 피처가 있으면 중요도가 분산될 수 있습니다.",
    }


def _rate_contrast(frame: pd.DataFrame, as_of: str, horizon: int = 24) -> dict:
    from scipy import stats

    observed = frame.loc[frame.target.notna() & frame.label_available_month.le(as_of)]
    monthly = (
        observed.groupby("month")
        .agg(target=("target", "mean"), rate=("base_rate", "mean"))
        .dropna()
    )
    low_cut, high_cut = monthly.rate.quantile([1 / 3, 2 / 3])
    if low_cut >= high_cut:
        return {"status": "insufficient_rate_variation"}
    low, high = (
        monthly.loc[monthly.rate.le(low_cut), "target"],
        monthly.loc[monthly.rate.ge(high_cut), "target"],
    )
    if min(len(low), len(high)) < 3:
        return {"status": "insufficient_months"}
    welch = stats.ttest_ind(high, low, equal_var=False)
    levene = stats.levene(high, low)
    mwu = stats.mannwhitneyu(high, low, alternative="two-sided")
    pooled = math.sqrt(
        ((len(high) - 1) * high.var(ddof=1) + (len(low) - 1) * low.var(ddof=1))
        / (len(high) + len(low) - 2)
    )
    correction = 1 - 3 / (4 * (len(high) + len(low)) - 9)
    effect = correction * (high.mean() - low.mean()) / pooled if pooled > 0 else None
    se = math.sqrt(high.var(ddof=1) / len(high) + low.var(ddof=1) / len(low))
    df = (high.var(ddof=1) / len(high) + low.var(ddof=1) / len(low)) ** 2 / (
        (high.var(ddof=1) / len(high)) ** 2 / (len(high) - 1)
        + (low.var(ddof=1) / len(low)) ** 2 / (len(low) - 1)
    )
    critical = stats.t.ppf(0.975, df)
    difference = high.mean() - low.mean()
    return {
        "status": "computed_exploratory",
        "unit": f"monthly Seoul-average {horizon}-month return percentage points",
        "low_rate": {
            "maximum_pct": float(low_cut),
            "months": len(low),
            "mean": float(low.mean()),
            "shapiro_p_naive": float(stats.shapiro(low).pvalue),
        },
        "high_rate": {
            "minimum_pct": float(high_cut),
            "months": len(high),
            "mean": float(high.mean()),
            "shapiro_p_naive": float(stats.shapiro(high).pvalue),
        },
        "high_minus_low": float(difference),
        "welch": {
            "statistic": float(welch.statistic),
            "p_value_naive": float(welch.pvalue),
            "ci_95_naive": [float(difference - critical * se), float(difference + critical * se)],
        },
        "levene_p_naive": float(levene.pvalue),
        "mann_whitney": {"statistic": float(mwu.statistic), "p_value_naive": float(mwu.pvalue)},
        "hedges_g": _number(effect),
        "note": "RQ1 뉴스 검정의 대체물이 아닙니다. 월별 시계열 의존성을 보정하지 않은 구조적 탐색이므로 p값과 CI는 참고용입니다.",
    }


def build_diagnostics(
    panel: pd.DataFrame,
    predictions: pd.DataFrame,
    *,
    test_start: str,
    horizon: int = 24,
    reporting_lag: int = 1,
    as_of_month: str,
    seed: int = 42,
    feature_groups: dict | None = None,
    topic_fit: dict | None = None,
) -> dict:
    """Build JSON-safe diagnostics without tuning or refitting on future labels."""
    frame = price_labels(panel, horizon, reporting_lag)
    if topic_fit and topic_fit.get("status") == "ok":
        monthly = pd.DataFrame(topic_fit["monthly_topic_shares"]).set_index("month")
        for column in monthly:
            frame[column] = frame.month.map(monthly[column])
    if predictions.empty:
        raise ValueError("저장된 시험 예측이 필요합니다.")
    test_end = str(predictions.month.max())
    train_mask, test_mask = holdout_masks(frame, test_start, test_end, as_of_month=as_of_month)
    train, test = frame.loc[train_mask].copy(), frame.loc[test_mask].copy()
    keys = predictions[["gu_code", "month"]].drop_duplicates()
    test = test.merge(keys, on=["gu_code", "month"], how="inner", validate="one_to_one")
    if len(test) != len(keys):
        raise ValueError("시험 예측 키가 패널의 성숙 라벨과 일치하지 않습니다.")
    baseline = predictions.loc[predictions.model.eq("과거 평균")]
    expected = baseline.sort_values(["gu_code", "month"]).y_true.to_numpy()
    actual = test.sort_values(["gu_code", "month"]).target.to_numpy()
    if len(expected) != len(actual) or not np.allclose(expected, actual):
        raise ValueError("저장된 시험 정답이 패널과 일치하지 않습니다.")
    news_available = (
        min(rows[["news_tone", "news_count"]].notna().all(axis=1).mean() for rows in (train, test))
        >= 0.8
    )
    importance = None
    for group, features in (feature_groups or {"B0": None}).items():
        rows = predictions.loc[predictions.feature_group.eq(group)]
        if rows.empty:
            continue
        current = _permutation_importance(
            train, test, rows, seed, feature_group=group, numeric_features=features
        )
        if importance is None:
            importance = current
        else:
            importance["rows"].extend(current["rows"])
            importance["refit_checks"].extend(current["refit_checks"])
    result = {
        "schema_version": 1,
        "horizon_months": horizon,
        "as_of_month": str(pd.Period(as_of_month, freq="M")),
        "seed": seed,
        "target_eda": _target_eda(frame, str(pd.Period(as_of_month, freq="M"))),
        "quality": _quality(frame),
        "rq1_news": {
            "status": "ready_for_prespecified_test" if news_available else "needs_news",
            "note": "실제 뉴스 논조가 없으면 RQ1 효과크기·검정·CI를 만들지 않습니다.",
        },
        "structural_rate_contrast": _rate_contrast(
            frame, str(pd.Period(as_of_month, freq="M")), horizon
        ),
        "linear_regression": _linear_diagnostics(train, seed),
        "permutation_importance": importance
        or {"status": "no_matching_models", "rows": [], "refit_checks": []},
        "model_error_comparison": paired_error_differences(
            predictions, block_months=horizon, seed=seed
        ),
        "limitations": [
            "현재 snapshot의 회고 분석이며 당시 신고·정정 이력을 복원하지 않았습니다.",
            "최종 holdout을 이미 확인한 뒤의 사후 진단이며 모델 선택이나 성능 확증에 사용하지 않습니다.",
            "구·월 패널과 중첩 목표의 의존성 때문에 행 단위 p값을 독립 표본 추론으로 해석하지 않습니다.",
        ],
    }
    return _json_safe(result)
