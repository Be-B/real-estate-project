"""08 선형 기준, 09 트리·앙상블, 10 RQ2(뉴스 추가 전후, 반복 검증, 유튜브 보조)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.diagnostics import _number
from housing_workbench.news_inference import paired_news_gain
from housing_workbench.proposal_run import config
from housing_workbench.proposal_run.modeling import get_clusters, run_split
from housing_workbench.proposal_run.preparation import build_feature_frame
from housing_workbench.shap_analysis import _news_by_year, _ranking, tree_shap
from housing_workbench.validation import expanding_window_plan
from housing_workbench.youtube_sentiment import y1_vs_b1_differences


def holdout(ctx: dict) -> dict:
    """The single 2022-01–2024-10 holdout fit, shared by stages 08–12."""
    if "holdout" not in ctx:
        ctx["holdout"] = run_split(
            ctx["features"],
            ctx["panel"],
            test_start=config.TEST_START,
            test_end=config.TEST_END,
            as_of_month=ctx["as_of_month"],
            horizon=config.HORIZON,
            clusters=get_clusters(ctx),
            topic_fit=ctx["topic_fit"],
        )
    return ctx["holdout"]


def _metric_rows(metrics: pd.DataFrame, models: tuple[str, ...]) -> list[dict]:
    rows = metrics.loc[metrics.model.isin(models)]
    return [
        {key: (None if isinstance(v, float) and math.isnan(v) else v) for key, v in row.items()}
        for row in rows.to_dict(orient="records")
    ]


def linear_diagnostics(train: pd.DataFrame, numeric: list[str]) -> dict:
    """OLS on standardized training features: coefficients, VIF and residual checks."""
    import statsmodels.api as sm
    from scipy import stats
    from statsmodels.stats.diagnostic import het_breuschpagan
    from statsmodels.stats.outliers_influence import variance_inflation_factor
    from statsmodels.stats.stattools import durbin_watson

    x = train[numeric].astype(float)
    x = x.fillna(x.median())
    means, scales = x.mean(), x.std(ddof=0)
    usable = [c for c in numeric if scales[c] > 0 and math.isfinite(scales[c])]
    z = (x[usable] - means[usable]) / scales[usable]
    kept = []
    for column in usable:  # drop exact linear dependencies (e.g. the last gu_type) in order
        if np.linalg.matrix_rank(z[[*kept, column]].to_numpy()) > len(kept):
            kept.append(column)
    design = sm.add_constant(z[kept], has_constant="add")
    model = sm.OLS(train.target.to_numpy(float), design).fit()
    coefficients = [
        {
            "feature": name,
            "coefficient_pp_per_sd": float(model.params[name]),
            "training_sd": float(scales[name]),
            "coefficient_pp_per_unit": float(model.params[name] / scales[name]),
            "p_value_naive": float(model.pvalues[name]),
        }
        for name in kept
    ]
    vif = [
        {"feature": name, "vif": _number(variance_inflation_factor(design.to_numpy(), i))}
        for i, name in enumerate(kept, start=1)
    ]
    residual = pd.Series(model.resid, index=train.index)
    shapiro = stats.shapiro(residual.to_numpy()[:5000])
    bp = het_breuschpagan(residual, design)
    monthly = train[["month"]].assign(residual=residual).groupby("month").residual.mean()
    return {
        "fit_scope": "holdout 학습 행만",
        "rows": len(train),
        "features": kept,
        "dropped_dependent": [c for c in numeric if c not in kept],
        "coefficients": coefficients,
        "vif": vif,
        "high_vif_features": [v["feature"] for v in vif if (v["vif"] or 0) >= 10],
        "r_squared": float(model.rsquared),
        "residuals": {
            "shapiro_p": float(shapiro.pvalue),
            "breusch_pagan_p": float(bp[1]),
            "durbin_watson_district_time_order": float(durbin_watson(residual)),
            "monthly_mean_residual_acf": {
                str(lag): _number(monthly.autocorr(lag)) for lag in (1, 3, 6, 12)
            },
        },
        "note": "계수·p값은 설명적 연관성입니다(구·월 패널 의존성 미보정, 인과 아님).",
    }


def stage_linear(ctx: dict, out: Path) -> dict:
    fit = holdout(ctx)
    metrics = fit["metrics"]
    numeric = fit["groups"]["B1"] if "B1" in fit["groups"] else fit["groups"]["B0"]
    diagnostics = linear_diagnostics(fit["train"], numeric)
    focus = {"jeonse_ratio": 0.1, "base_rate": 1.0, "news_tone": 0.1}
    readable = []
    for row in diagnostics["coefficients"]:
        if row["feature"] in focus:
            step = focus[row["feature"]]
            readable.append(
                {
                    "feature": row["feature"],
                    "step": step,
                    "effect_pp": row["coefficient_pp_per_unit"] * step,
                }
            )
    return {
        "split": fit["context"],
        "baselines_and_linear": _metric_rows(
            metrics, ("과거 평균", "직전 변동률 지속", "선형회귀")
        ),
        "linear_regression": diagnostics,
        "readable_effects": readable,
        "readable_note": "전세가율 0.1(10%p)·기준금리 1%p·논조 0.1 변화의 24개월 변동률 효과(다른 변수 고정, 학습 표본)",
    }


def _permutation(model, test: pd.DataFrame, numeric: list[str]) -> list[dict]:
    from sklearn.inspection import permutation_importance

    columns = [*numeric, "gu_code"]
    result = permutation_importance(
        model,
        test[columns],
        test.target,
        scoring="neg_mean_absolute_error",
        n_repeats=10,
        random_state=config.SEED,
        n_jobs=1,
    )
    rows = [
        {"feature": f, "mae_increase_pp": float(m), "repeat_std_pp": float(s)}
        for f, m, s in zip(columns, result.importances_mean, result.importances_std, strict=True)
        if f != "gu_code"
    ]
    rows.sort(key=lambda r: r["mae_increase_pp"], reverse=True)
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
    return rows


def stage_trees(ctx: dict, out: Path) -> dict:
    fit = holdout(ctx)
    metrics = fit["metrics"]
    groups = fit["groups"]
    comparison = []
    for group in groups:
        rows = metrics.loc[metrics.feature_group.eq(group)].set_index("model").mae_pp
        comparison.append(
            {
                "feature_group": group,
                "linear_mae": float(rows["선형회귀"]),
                "random_forest_mae": float(rows["랜덤포레스트"]),
                "xgboost_mae": float(rows["XGBoost"]),
                "ensemble_beats_linear": bool(
                    min(rows["랜덤포레스트"], rows["XGBoost"]) < rows["선형회귀"]
                ),
            }
        )
    group = "B1" if "B1" in groups else "B0"
    importance = {}
    for name in ("랜덤포레스트", "XGBoost"):
        rows = _permutation(fit["fitted"][(name, group)], fit["test"], groups[group])
        importance[name] = {
            "rows": rows,
            "news_ranks": {
                r["feature"]: r["rank"] for r in rows if r["feature"] in config.NEWS_COLUMNS
            },
            "features": len(rows),
        }
    shap_result = {"status": "needs_B1"}
    if group == "B1":
        model = fit["fitted"][("XGBoost", "B1")]
        test_values, base = tree_shap(model, fit["test"], groups["B1"])
        train_values, _ = tree_shap(model, fit["train"], groups["B1"])
        shap_result = {
            "status": "computed",
            "model": "XGBoost",
            "feature_group": "B1",
            "expected_value_pp": base,
            "holdout_ranking": _ranking(test_values)[:10],
            "holdout_news_by_origin_year": _news_by_year(test_values, fit["test"]),
            "train_news_by_origin_year": _news_by_year(train_values, fit["train"]),
            "aggregation": "결측 표시 열은 원 변수에 합산",
        }
    return {
        "models": _metric_rows(metrics, ("랜덤포레스트", "XGBoost")),
        "tree_vs_linear": comparison,
        "permutation_importance": {
            "scope": "holdout 시험 행, 고정 모델, 10회 반복, seed 42",
            "feature_group": group,
            **importance,
        },
        "shap": shap_result,
    }


def _pooled_summary(metrics: pd.DataFrame, predictions: pd.DataFrame, folds: int) -> list[dict]:
    mean_mae = metrics.loc[metrics.model.eq("과거 평균")].set_index("fold").mae_pp
    rows = []
    for (model, group), part in predictions.groupby(["model", "feature_group"], sort=False):
        if part.fold.nunique() != folds:
            continue
        errors = part.y_pred - part.y_true
        fold_mae = metrics.loc[metrics.model.eq(model) & metrics.feature_group.eq(group)]
        rows.append(
            {
                "model": model,
                "feature_group": group,
                "mae_pp": float(errors.abs().mean()),
                "rmse_pp": float(errors.pow(2).mean() ** 0.5),
                "n_test": len(part),
                "folds": int(part.fold.nunique()),
                "fold_wins_against_mean": int(fold_mae.set_index("fold").mae_pp.lt(mean_mae).sum()),
            }
        )
    return rows


def rolling(ctx: dict) -> dict:
    if "rolling" in ctx:
        return ctx["rolling"]
    plan = expanding_window_plan(
        ctx["panel"],
        reserved_test_start=config.TEST_START,
        as_of_month=ctx["as_of_month"],
        horizon=config.HORIZON,
        reporting_lag=config.REPORTING_LAG,
        requested_folds=config.ROLLING_FOLDS,
        validation_months=config.ROLLING_MONTHS,
    )
    metrics, predictions, contexts = [], [], []
    for window in plan["folds"]:
        fit = run_split(
            ctx["features"],
            ctx["panel"],
            test_start=window["start"],
            test_end=window["end"],
            as_of_month=plan["label_cutoff"],
            horizon=config.HORIZON,
            articles=ctx["articles"],
        )
        fit["metrics"]["fold"] = window["fold"]
        fit["predictions"]["fold"] = window["fold"]
        metrics.append(fit["metrics"])
        predictions.append(fit["predictions"])
        contexts.append({"fold": window["fold"], **window, **fit["context"]})
    ctx["rolling"] = {
        "plan": plan,
        "metrics": pd.concat(metrics, ignore_index=True),
        "predictions": pd.concat(predictions, ignore_index=True),
        "contexts": contexts,
    }
    return ctx["rolling"]


def _youtube(ctx: dict, horizon: int) -> dict:
    as_of = pd.Period(ctx["as_of_month"], freq="M")
    test_end = str(as_of - horizon - config.REPORTING_LAG)
    frame = build_feature_frame(ctx["panel"], ctx["events"], horizon)
    fit = run_split(
        frame,
        ctx["panel"],
        test_start=config.YOUTUBE_TEST_START,
        test_end=test_end,
        as_of_month=ctx["as_of_month"],
        horizon=horizon,
        origin_start=config.YOUTUBE_ORIGIN_START,
        youtube=True,
    )
    predictions = fit["predictions"]
    return {
        "horizon_months": horizon,
        "split": fit["context"],
        "metrics": _metric_rows(fit["metrics"], tuple(fit["metrics"].model.unique())),
        "y1_vs_b1": y1_vs_b1_differences(predictions, block_months=horizon, seed=config.SEED)
        if predictions.feature_group.eq("Y1").any()
        else {"status": "Y1 not included"},
        "b1_vs_b0": paired_news_gain(predictions, horizon=horizon, seed=config.SEED),
    }


def _ci_upper_below_zero(comparison: dict) -> bool:
    ci = comparison.get("ci_95")
    return bool(ci and ci[1] < 0)


def stage_rq2(ctx: dict, out: Path) -> dict:
    fit = holdout(ctx)
    gain = paired_news_gain(fit["predictions"], horizon=config.HORIZON, seed=config.SEED)
    roll = rolling(ctx)
    folds = len(roll["plan"]["folds"])
    roll_gain = paired_news_gain(roll["predictions"], horizon=config.HORIZON, seed=config.SEED)
    summary = _pooled_summary(roll["metrics"], roll["predictions"], folds)
    metrics = fit["metrics"]

    def mae(model: str, group: str) -> float | None:
        rows = metrics.loc[metrics.model.eq(model) & metrics.feature_group.eq(group), "mae_pp"]
        return float(rows.iloc[0]) if len(rows) else None

    news_effect = []
    for model in ("선형회귀", "랜덤포레스트", "XGBoost"):
        for group in ("B1", "B2"):
            if mae(model, group) is None:
                continue
            news_effect.append(
                {
                    "model": model,
                    "feature_group": group,
                    "mae_minus_B0_pp": mae(model, group) - mae(model, "B0"),
                }
            )
    youtube = [_youtube(ctx, h) for h in config.YOUTUBE_HORIZONS]
    any_ci = any(_ci_upper_below_zero(c) for c in gain["comparisons"] + roll_gain["comparisons"])
    ensemble = all(
        min(mae("랜덤포레스트", g), mae("XGBoost", g)) < mae("선형회귀", g) for g in fit["groups"]
    )
    return {
        "holdout": {
            "split": fit["context"],
            "metrics": _metric_rows(metrics, tuple(metrics.model.unique())),
            "news_minus_base": news_effect,
            "paired_block_bootstrap": gain,
        },
        "rolling": {
            "label_cutoff": roll["plan"]["label_cutoff"],
            "requested_folds": roll["plan"]["requested_folds"],
            "eligible_folds": folds,
            "skipped_folds": roll["plan"]["skipped_folds"],
            "folds": [
                {k: c[k] for k in ("fold", "start", "end", "n_train", "n_test", "train_end")}
                for c in roll["contexts"]
            ],
            "summary": summary,
            "paired_block_bootstrap": roll_gain,
        },
        "youtube_aux": youtube,
        "success_criteria": {
            "ensemble_below_linear_all_groups": bool(ensemble),
            "news_ci_upper_below_zero_any": bool(any_ci),
            "rq2_verdict": "H1 지지(CI 상한 < 0)"
            if any_ci
            else "H1 지지 근거 없음(CI 상한 < 0인 비교 없음 또는 CI 계산 불가)",
        },
        "note": "블록 길이 24개월. 비중첩 블록이 5개 미만이면 CI를 계산하지 않습니다(v1과 같은 규칙).",
    }
