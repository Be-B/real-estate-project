"""Study v2 experiment runner (docs/study-v2-protocol.md, pre-registered 2026-11-30).

Stages run in protocol order and each refuses to run before its predecessor:

    python -m housing_workbench.study_v2 table      # gu-month modelling table
    python -m housing_workbench.study_v2 base       # G0, F, baselines (+ power.json)
    python -m housing_workbench.study_v2 sentiment  # S, N, SN (needs power.json first)
    python -m housing_workbench.study_v2 placebo    # within-gu month shuffles, seeds 1..20
    python -m housing_workbench.study_v2 weekly-news --files-list F --dictionary D
    python -m housing_workbench.study_v2 weekly     # 4-week secondary analysis
    python -m housing_workbench.study_v2 analyze    # tests, Q3, district stability

No LLM and no external API. KB values stay in git-ignored data/processed and artifacts.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from housing_workbench import kb_data
from housing_workbench.districts import DISTRICTS

PROTOCOL = "docs/study-v2-protocol.md"
HORIZONS = (1, 3, 6)
PRIMARY_HORIZON = 1
TEST_START = "2020-01"
EXPLORATORY_FROM = "2022-01"
SAMPLE_START = "2014-01"
ALPHAS = np.logspace(-3, 3, 13)
CV_FOLDS = 5
SEED = 42
PLACEBO_SEEDS = tuple(range(1, 21))
POWER_Z = (stats.norm.ppf(0.975), stats.norm.ppf(0.80))

G0 = ["ret_1m", "ret_3m", "ret_6m", "ret_12m", "seoul_ret_1m"]
MACRO = ["rate_chg", "jeonse_ratio", "trade_chg"]
SURVEY = ["buyer_superiority", "price_outlook", "trade_activity"]
NEWS = ["news_tone", "news_count_log", "seoul_tone"]
GROUPS = {
    "G0": G0,
    "F": [*G0, *MACRO],
    "S": [*G0, *MACRO, *SURVEY],
    "N": [*G0, *MACRO, *NEWS],
    "SN": [*G0, *MACRO, *SURVEY, *NEWS],
}
BASE_GROUPS = ("G0", "F")
SENTIMENT_GROUPS = ("S", "N", "SN")
MODELS = ("ridge", "rf", "xgb")
PRIMARY = {"Q1": ("S", "F"), "Q2": ("N", "F")}
SECONDARY_PAIRS = {"Q1": ("S", "F"), "Q2": ("N", "F"), "Q2b": ("SN", "S")}
ADDED = {"S": SURVEY, "N": NEWS, "SN": NEWS}  # variables shuffled in the placebo

OUT = Path("data/processed/study-v2")
ARTIFACT = Path("artifacts/study-v2-models")
KB_MONTHLY = Path("data/processed/kb-v1/kb_monthly.csv")
KB_WEEKLY = Path("data/processed/kb-v1/kb_weekly.csv")
PANEL = Path("artifacts/seoul-full-news-v1-panel/district_month.csv")
PANEL_HISTORY = Path("artifacts/seoul-ext2011-v1-panel/district_month.csv")
NEWS_INDEX = Path("data/processed/direction-v1/district_month_index.csv")
TITLE_SCORES = Path("data/processed/direction-v1/title_scores_private.csv")


# ---------------------------------------------------------------------------- helpers


def month_index(month) -> np.ndarray:
    """'YYYY-MM' -> integer month count (year*12 + month-1)."""
    text = pd.Series(month, dtype=str)
    return (text.str[:4].astype(int) * 12 + text.str[5:7].astype(int) - 1).to_numpy()


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _json_safe(value):
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_json_safe(value), ensure_ascii=False, indent=2))


def holm(p_values) -> np.ndarray:
    """Holm step-down adjusted p-values."""
    p = np.asarray(p_values, float)
    m = len(p)
    order = np.argsort(p, kind="stable")
    adjusted = np.empty(m)
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[index]))
        adjusted[index] = running
    return adjusted


# ---------------------------------------------------------------------------- table


def _log_return(series: pd.Series, lag: int, by: pd.Series) -> pd.Series:
    return 100 * (np.log(series) - np.log(series.groupby(by).shift(lag)))


def build_table(
    kb_monthly: pd.DataFrame,
    panel: pd.DataFrame,
    news: pd.DataFrame,
    history: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Gu-month modelling table with features dated at the origin month (protocol §4–5).

    Row ``month = t`` holds: KB index/jeonse ratio/survey of month t, base rate of month t
    (12-month change), MOLIT trade counts lagged one month (log change t-1 vs t-13), news
    through month t, and targets ``target_h = 100 log(I_{t+h} / I_t)``.
    """
    district = kb_data.attach_to_districts(kb_monthly)
    seoul = kb_monthly.loc[kb_monthly.level.eq("seoul")].set_index("month").apt_sale_index
    table = district.sort_values(["gu_code", "month"]).reset_index(drop=True)
    # Target and own-price features use gu values only (never a 권역/Seoul fill).
    table["apt_sale_index"] = table.apt_sale_index.where(table.apt_sale_index_level.eq("gu"))
    table["jeonse_ratio"] = table.apt_sale_jeonse_ratio.where(
        table.apt_sale_jeonse_ratio_level.eq("gu")
    )
    index = table.apt_sale_index
    for lag in (1, 3, 6, 12):
        table[f"ret_{lag}m"] = _log_return(index, lag, table.gu_code)
    seoul_ret = 100 * (np.log(seoul) - np.log(seoul.shift(1)))
    seoul_ret.index = seoul.index
    table["seoul_ret_1m"] = table.month.map(seoul_ret)
    for h in HORIZONS:
        table[f"target_{h}"] = 100 * (
            np.log(index.groupby(table.gu_code).shift(-h)) - np.log(index)
        )

    market = panel[["gu_code", "month", "trade_cnt", "base_rate"]]
    if history is not None:
        older = history.loc[history.month < market.month.min(), market.columns]
        market = pd.concat([older, market], ignore_index=True)
    market = market.astype({"gu_code": str}).sort_values(["gu_code", "month"])
    if market.duplicated(["gu_code", "month"]).any():
        raise ValueError("거래·금리 패널의 구·월 키가 중복되었습니다.")
    calendar = market.groupby("gu_code").month.apply(lambda m: (np.diff(month_index(m)) == 1).all())
    if not calendar.all():
        raise ValueError("거래·금리 패널에 빠진 달이 있습니다.")
    trade = np.log1p(market.trade_cnt)
    lagged = trade.groupby(market.gu_code).shift(1)
    market = market.assign(
        trade_chg=lagged - lagged.groupby(market.gu_code).shift(12),
        rate_chg=market.base_rate - market.groupby("gu_code").base_rate.shift(12),
    )
    table = table.merge(
        market[["gu_code", "month", "trade_chg", "rate_chg"]],
        on=["gu_code", "month"],
        how="left",
        validate="one_to_one",
    )
    news = news.astype({"gu_code": str})[
        ["gu_code", "month", "news_tone", "news_count", "seoul_tone", "used_seoul_fallback"]
    ]
    table = table.merge(news, on=["gu_code", "month"], how="left", validate="one_to_one")
    table["news_count_log"] = np.log1p(table.news_count)
    table = table.loc[table.month >= SAMPLE_START].reset_index(drop=True)
    table["complete"] = table[GROUPS["SN"]].notna().all(axis=1)
    return table


# ---------------------------------------------------------------------------- models


def _group_means(values: np.ndarray, groups: np.ndarray, k: int) -> np.ndarray:
    counts = np.bincount(groups, minlength=k).astype(float)
    counts[counts == 0] = 1
    if values.ndim == 1:
        return np.bincount(groups, weights=values, minlength=k) / counts
    return (
        np.column_stack(
            [np.bincount(groups, weights=values[:, j], minlength=k) for j in range(values.shape[1])]
        )
        / counts[:, None]
    )


class FixedEffectRidge:
    """Ridge with unpenalized gu fixed effects (within transform), standardized features.

    Equivalent to ridge on one-hot gu dummies + standardized features with the dummy
    coefficients left unpenalized: the dummies absorb the gu means of y and X.
    """

    def __init__(self, k: int = len(DISTRICTS)):
        self.k = k

    def _prepare(self, X, y, groups):
        self.mean_x = _group_means(X, groups, self.k)
        self.mean_y = _group_means(y, groups, self.k)
        xd = X - self.mean_x[groups]
        self.scale = xd.std(axis=0)
        self.scale[self.scale < 1e-12] = 1.0
        return xd / self.scale, y - self.mean_y[groups]

    def path(self, X, y, groups, alphas) -> np.ndarray:
        xs, yd = self._prepare(X, y, groups)
        u, s, vt = np.linalg.svd(xs, full_matrices=False)
        uty = u.T @ yd
        shrink = s[None, :] / (s[None, :] ** 2 + np.asarray(alphas)[:, None])
        return (shrink * uty[None, :]) @ vt  # (alphas, p)

    def fit(self, X, y, groups, alpha: float) -> FixedEffectRidge:
        self.coef = self.path(X, y, groups, [alpha])[0]
        self.alpha = alpha
        return self

    def predict_with(self, X, groups, coef) -> np.ndarray:
        base = self.mean_y[groups]
        fitted = ((X - self.mean_x[groups]) / self.scale) @ coef.T
        return base[:, None] + fitted if fitted.ndim == 2 else base + fitted

    def predict(self, X, groups) -> np.ndarray:
        return self.predict_with(X, groups, self.coef)


def choose_alpha(
    X, y, groups, months, horizon: int, alphas=ALPHAS, folds: int = CV_FOLDS
) -> tuple[float, list[float]]:
    """Time-ordered CV inside the training window; pooled MAE; h-month gap before each fold.

    Validation months are the last ``folds`` contiguous blocks of the training months; each
    fold trains only on rows whose target month (s + h) is not after the first validation
    month, so validation targets never overlap training targets.
    """
    unique = np.unique(months)
    size = max(1, len(unique) // (folds + 1))
    errors = np.zeros(len(alphas))
    count = 0
    for fold in range(folds):
        start = len(unique) - (folds - fold) * size
        if start <= 0:
            continue
        valid_months = unique[start : start + size]
        train = months <= valid_months[0] - horizon
        valid = np.isin(months, valid_months)
        if train.sum() < 50 or not valid.any():
            continue
        model = FixedEffectRidge()
        coefs = model.path(X[train], y[train], groups[train], alphas)
        predicted = model.predict_with(X[valid], groups[valid], coefs)  # (n, alphas)
        errors += np.abs(predicted - y[valid][:, None]).sum(axis=0)
        count += int(valid.sum())
    if count == 0:
        return float(alphas[len(alphas) // 2]), []
    mae = errors / count
    return float(alphas[int(np.argmin(mae))]), mae.tolist()


def _tree(model: str):
    if model == "rf":
        from sklearn.ensemble import RandomForestRegressor

        return RandomForestRegressor(
            n_estimators=100, max_depth=5, min_samples_leaf=5, random_state=42, n_jobs=1
        )
    from xgboost import XGBRegressor

    return XGBRegressor(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.05,
        subsample=1,
        colsample_bytree=1,
        random_state=42,
        n_jobs=1,
        objective="reg:squarederror",
    )


def _one_hot(groups: np.ndarray, k: int) -> np.ndarray:
    out = np.zeros((len(groups), k))
    out[np.arange(len(groups)), groups] = 1.0
    return out


def origins_for(table: pd.DataFrame, horizon: int, start: str = TEST_START) -> list[int]:
    usable = table.loc[table.complete & table[f"target_{horizon}"].notna()]
    first = int(month_index([start])[0])
    return sorted(int(t) for t in np.unique(usable.t) if t >= first)


def _origin_fit(table, features, horizon, model, origin):
    target = f"target_{horizon}"
    usable = table.complete & table[target].notna()
    train = table.loc[usable & (table.t <= origin - horizon)]
    test = table.loc[usable & (table.t == origin)]
    if test.empty:
        return None
    X, y, g = train[features].to_numpy(float), train[target].to_numpy(float), train.g.to_numpy()
    Xt, gt = test[features].to_numpy(float), test.g.to_numpy()
    alpha = None
    if model == "ridge":
        alpha, _ = choose_alpha(X, y, g, train.t.to_numpy(), horizon)
        predicted = FixedEffectRidge().fit(X, y, g, alpha).predict(Xt, gt)
    elif model == "zero":
        predicted = np.zeros(len(test))
    elif model == "gu_mean":
        predicted = _group_means(y, g, len(DISTRICTS))[gt]
    else:
        k = len(DISTRICTS)
        estimator = _tree(model).fit(np.hstack([X, _one_hot(g, k)]), y)
        predicted = estimator.predict(np.hstack([Xt, _one_hot(gt, k)]))
    out = test[["gu_code", "gu", "month"]].copy()
    out["y_true"] = test[target].to_numpy()
    out["y_pred"] = predicted
    out["alpha"] = alpha
    out["n_train"] = len(train)
    out["train_last_month"] = train.month.max()
    return out


def prepare(table: pd.DataFrame) -> pd.DataFrame:
    table = table.copy()
    table["t"] = month_index(table.month)
    codes = sorted(DISTRICTS)
    table["g"] = table.gu_code.map({code: i for i, code in enumerate(codes)}).astype(int)
    return table


def expanding_predictions(
    table: pd.DataFrame,
    group: str,
    horizon: int,
    model: str,
    *,
    features: list[str] | None = None,
    jobs: int = 1,
) -> pd.DataFrame:
    """Expanding-window forecasts from 2020-01 origins, refit at every origin month."""
    table = prepare(table) if "t" not in table else table
    features = GROUPS[group] if features is None else features
    origins = origins_for(table, horizon)
    if jobs > 1 and model in ("rf", "xgb"):
        from joblib import Parallel, delayed

        parts = Parallel(n_jobs=jobs)(
            delayed(_origin_fit)(table, features, horizon, model, origin) for origin in origins
        )
    else:
        parts = [_origin_fit(table, features, horizon, model, origin) for origin in origins]
    out = pd.concat([p for p in parts if p is not None], ignore_index=True)
    out["model"], out["feature_group"], out["horizon"] = model, group, horizon
    return out


def shuffle_within_gu(table: pd.DataFrame, columns: list[str], seed: int) -> pd.DataFrame:
    """Permute the month order of ``columns`` jointly inside each gu (placebo, §5).

    Only modelling rows (``complete``) are permuted, so no missing value moves into them.
    """
    rng = np.random.default_rng(seed)
    out = table.copy()
    rows_used = out.loc[out.complete] if "complete" in out else out
    for _, index in rows_used.groupby("gu_code").groups.items():
        rows = np.asarray(index)
        order = rng.permutation(len(rows))
        out.loc[rows, columns] = out.loc[rows[order], columns].to_numpy()
    return out


# ---------------------------------------------------------------------------- tests


def _pair(predictions: pd.DataFrame, model: str, group: str, horizon: int) -> pd.DataFrame:
    side = predictions.loc[
        predictions.model.eq(model)
        & predictions.feature_group.eq(group)
        & predictions.horizon.eq(horizon)
    ]
    if side.empty:
        raise ValueError(f"예측이 없습니다: {model} {group} h={horizon}")
    return side


def power_analysis(predictions: pd.DataFrame, horizon: int = PRIMARY_HORIZON) -> dict:
    """MDE of a monthly MAE difference from the F − G0 loss-differential variance (§5)."""
    from housing_workbench.forecast_tests import newey_west_variance

    f = _pair(predictions, "ridge", "F", horizon)
    g0 = _pair(predictions, "ridge", "G0", horizon)
    paired = f.merge(g0, on=["gu_code", "month"], suffixes=("_f", "_g"), validate="one_to_one")
    paired["d"] = (paired.y_pred_f - paired.y_true_f).abs() - (
        paired.y_pred_g - paired.y_true_g
    ).abs()
    monthly = paired.groupby("month").d.mean().sort_index()
    n = len(monthly)
    variance = newey_west_variance(monthly.to_numpy(), horizon - 1)
    se = math.sqrt(variance / n)
    mde = float(sum(POWER_Z) * se)
    mae_f = float((paired.y_pred_f - paired.y_true_f).abs().mean())
    return {
        "created_at": _now(),
        "protocol": f"{PROTOCOL} §5 사전 검정력",
        "comparison": "ridge F − G0, h=1, monthly mean |error| differential",
        "months": n,
        "mean_differential_f_minus_g0_pp": float(monthly.mean()),
        "hac_lags": horizon - 1,
        "long_run_variance": variance,
        "standard_error_pp": se,
        "alpha_two_sided": 0.05,
        "power": 0.80,
        "z_sum": float(sum(POWER_Z)),
        "mde_mae_difference_pp": mde,
        "f_mae_pp": mae_f,
        "mde_relative_to_f_mae": mde / mae_f if mae_f else None,
        "note": "MDE = (z_0.975 + z_0.80) × sqrt(LRV / T), computed before any S/N/SN fit.",
    }


def _direction(frame: pd.DataFrame) -> dict:
    from housing_workbench.forecast_tests import pesaran_timmermann

    return pesaran_timmermann(frame.y_pred.to_numpy(), frame.y_true.to_numpy())


def compare(predictions, model, group_b, group_a, horizon, *, nested=True) -> dict:
    """Same-model paired comparison B vs A at one horizon (negative diff favors B)."""
    from housing_workbench.forecast_tests import compare_forecasts
    from housing_workbench.news_sentiment import compare_runs

    a = _pair(predictions, model, group_a, horizon)
    b = _pair(predictions, model, group_b, horizon)
    boot = compare_runs(a, b, group_a=group_a, group_b=group_b, block_months=horizon, seed=SEED)[
        "models"
    ][0]
    tests = compare_forecasts(b, a, horizon=horizon, nested=nested)
    paired = a.merge(b, on=["gu_code", "month"], suffixes=("_a", "_b"), validate="one_to_one")
    paired["d"] = (paired.y_pred_b - paired.y_true_b).abs() - (
        paired.y_pred_a - paired.y_true_a
    ).abs()
    sub = {
        "clean_2020_2021": float(paired.loc[paired.month < EXPLORATORY_FROM].d.mean()),
        "exploratory_2022_on": float(paired.loc[paired.month >= EXPLORATORY_FROM].d.mean()),
    }
    return {
        "model": model,
        "horizon": horizon,
        "b": group_b,
        "a": group_a,
        "paired_rows": boot["paired_rows"],
        "months": boot["months"],
        "mae_a": boot["mae_pp"]["a"],
        "mae_b": boot["mae_pp"]["b"],
        "diff_b_minus_a": boot["mean_error_difference_pp"],
        "ci_95": boot["ci_95"],
        "bootstrap_status": boot["status"],
        "block_months": horizon,
        "dm_absolute": tests["dm_absolute"],
        "dm_squared": tests["dm_squared"],
        "clark_west": tests.get("cw_squared"),
        "p_value": tests["dm_absolute"]["p_value"],
        "subperiods": sub,
        "direction_a": _direction(a),
        "direction_b": _direction(b),
    }


def placebo_p(real_diff: float, placebo_diffs) -> dict:
    diffs = np.asarray(placebo_diffs, float)
    at_least_as_good = int(np.sum(diffs <= real_diff))
    return {
        "real_diff": real_diff,
        "placebo_diffs": diffs.tolist(),
        "shuffles": len(diffs),
        "at_least_as_good": at_least_as_good,
        "empirical_p": (1 + at_least_as_good) / (len(diffs) + 1),
    }


def baseline_rows(predictions: pd.DataFrame, horizon: int) -> list[dict]:
    """MAE and direction of every model/group at one horizon on identical keys."""
    rows = []
    for (model, group), part in predictions.loc[predictions.horizon.eq(horizon)].groupby(
        ["model", "feature_group"]
    ):
        direction = _direction(part)
        rows.append(
            {
                "model": model,
                "feature_group": group,
                "rows": len(part),
                "mae_pp": float((part.y_pred - part.y_true).abs().mean()),
                "rmse_pp": float(((part.y_pred - part.y_true) ** 2).mean() ** 0.5),
                "hit_rate": direction["hit_rate"],
                "pt_p_value": direction["pt_p_value"],
                "always_up_hit_rate": direction["always_up_hit_rate"],
            }
        )
    return rows


def _effective_n(x: np.ndarray, y: np.ndarray, max_lag: int = 12) -> float:
    """Bartlett/Pyper–Peterman effective sample size for a correlation of two series."""
    n = len(x)

    def acf(z, k):
        z = z - z.mean()
        return float(z[k:] @ z[:-k] / (z @ z)) if k else 1.0

    total = sum((1 - k / n) * acf(x, k) * acf(y, k) for k in range(1, min(max_lag, n - 2) + 1))
    return float(min(n, max(3.0, n / (1 + 2 * total))))


def correlation(x: pd.Series, y: pd.Series) -> dict:
    frame = pd.concat([x, y], axis=1).dropna()
    a, b = frame.iloc[:, 0].to_numpy(float), frame.iloc[:, 1].to_numpy(float)
    r = float(np.corrcoef(a, b)[0, 1])
    n_eff = _effective_n(a, b)
    t = r * math.sqrt(max(n_eff - 2, 1) / max(1e-12, 1 - r**2))
    p = float(2 * stats.t.sf(abs(t), df=max(n_eff - 2, 1)))
    return {"n": len(a), "r": r, "n_effective": n_eff, "p_value_adjusted": p}


def q3_correlations(kb_monthly: pd.DataFrame, news: pd.DataFrame) -> dict:
    """Seoul monthly news index vs survey sentiment; levels, changes, lags −6..+6 (§6)."""
    seoul = kb_monthly.loc[kb_monthly.level.eq("seoul")].set_index("month")
    tone = news.drop_duplicates("month").set_index("month").seoul_tone.sort_index()
    out = {}
    for variable in SURVEY:
        survey = seoul[variable].reindex(tone.index)
        lags = {}
        for k in range(-6, 7):
            # k > 0: news leads survey by k months (corr(news_t, survey_{t+k}))
            lags[str(k)] = correlation(tone, survey.shift(-k))["r"]
        out[variable] = {
            "level": correlation(tone, survey),
            "change": correlation(tone.diff(), survey.diff()),
            "cross_correlation_levels": lags,
            "lag_sign": "k>0: 뉴스가 설문보다 k개월 앞섬",
            "months": f"{tone.index.min()}~{tone.index.max()}",
        }
    return out


def district_stability(predictions, model, group_b, group_a, horizon, *, placebo=None) -> dict:
    """Appendix-L style per-district analysis (halves stability + shuffle contrast)."""
    from housing_workbench.district_effects import (
        block_ci,
        district_dm_p,
        permutation_spearman,
    )
    from housing_workbench.signal_search import benjamini_hochberg

    def gains(frame_b):
        a = _pair(predictions, model, group_a, horizon)
        paired = a.merge(
            frame_b, on=["gu_code", "gu", "month"], suffixes=("_a", "_b"), validate="one_to_one"
        )
        paired["gain"] = (paired.y_pred_b - paired.y_true_b).abs() - (
            paired.y_pred_a - paired.y_true_a
        ).abs()
        return paired

    real = gains(_pair(predictions, model, group_b, horizon))
    months = sorted(real.month.unique())
    split = months[len(months) // 2 - 1]

    def halves(paired):
        first = paired.loc[paired.month <= split].groupby("gu_code").gain.mean()
        second = paired.loc[paired.month > split].groupby("gu_code").gain.mean()
        return first, second

    first, second = halves(real)
    rho, p = permutation_spearman(first, second.reindex(first.index), alternative="greater")
    rows = []
    for (code, gu), part in real.groupby(["gu_code", "gu"]):
        values = part.sort_values("month").gain.to_numpy()
        complete = len(values) == len(months)
        rows.append(
            {
                "gu_code": code,
                "gu": gu,
                "diff": float(values.mean()),
                "ci_95": block_ci(values, block=horizon) if complete else None,
                "dm_p": district_dm_p(values, horizon) if complete else None,
                "diff_first_half": float(first[code]),
                "diff_second_half": float(second[code]),
            }
        )
    frame = pd.DataFrame(rows)
    ok = frame.dm_p.notna()
    frame["fdr_q"] = np.nan
    frame.loc[ok, "fdr_q"] = benjamini_hochberg(frame.dm_p[ok].astype(float).to_numpy())
    placebo_rhos = []
    if placebo is not None:
        for _, part in placebo.groupby("seed"):
            pf, ps = halves(gains(part.drop(columns="seed")))
            placebo_rhos.append(float(stats.spearmanr(pf, ps.reindex(pf.index)).statistic))
    return {
        "model": model,
        "horizon": horizon,
        "b": group_b,
        "a": group_a,
        "first_half": f"{months[0]}~{split}",
        "second_half": f"{months[months.index(split) + 1]}~{months[-1]}",
        "stability_spearman": rho,
        "stability_perm_p_one_sided": p,
        "placebo_stability_spearman": placebo_rhos,
        "placebo_share_at_least_real": (
            float(np.mean(np.asarray(placebo_rhos) >= rho)) if placebo_rhos else None
        ),
        "districts_improving": int((frame["diff"] < 0).sum()),
        "districts_fdr_10pct": int((frame.fdr_q < 0.10).sum()),
        "districts_ci_excludes_zero_improving": int(
            sum(ci is not None and ci[1] < 0 for ci in frame.ci_95)
        ),
        "districts_ci_excludes_zero_worsening": int(
            sum(ci is not None and ci[0] > 0 for ci in frame.ci_95)
        ),
        "districts": frame.replace({np.nan: None}).to_dict("records"),
    }


# ---------------------------------------------------------------------------- weekly

WEEKLY_HORIZON = 4
WEEKLY_G0 = ["ret_1w", "ret_4w", "ret_13w", "ret_26w", "ret_52w", "seoul_ret_1w"]
WEEKLY_MACRO = ["rate_chg_prev", "jeonse_ratio_prev", "trade_chg_prev"]
WEEKLY_SURVEY = ["buyer_superiority_w"]
WEEKLY_NEWS = ["news_tone_w", "news_count_log_w", "seoul_tone_w"]
WEEKLY_GROUPS = {
    "G0": WEEKLY_G0,
    "F": [*WEEKLY_G0, *WEEKLY_MACRO],
    "S": [*WEEKLY_G0, *WEEKLY_MACRO, *WEEKLY_SURVEY],
    "N": [*WEEKLY_G0, *WEEKLY_MACRO, *WEEKLY_NEWS],
    "SN": [*WEEKLY_G0, *WEEKLY_MACRO, *WEEKLY_SURVEY, *WEEKLY_NEWS],
}
WEEKLY_MIN_ARTICLES = 5


def weekly_news_index(articles: pd.DataFrame, weeks: list[str]) -> pd.DataFrame:
    """Gu-week tone (fallback to the Seoul week mean below 5 articles), gu count, Seoul tone.

    ``articles`` needs published_at (YYYY-MM-DD), gu_mentions (tuple) and polarity. An
    article belongs to the first KB week date on or after its publication date, i.e. the
    week ending on that KB survey date.
    """
    week_dates = pd.to_datetime(pd.Series(sorted(weeks)))
    published = pd.to_datetime(articles.published_at)
    position = np.searchsorted(week_dates.to_numpy(), published.to_numpy(), side="left")
    keep = position < len(week_dates)
    work = articles.loc[keep, ["gu_mentions", "polarity"]].copy()
    work["week"] = week_dates.dt.strftime("%Y-%m-%d").to_numpy()[position[keep]]
    work = work.loc[work.polarity.notna()]
    city = work.groupby("week").polarity.agg(["size", "mean"])
    exploded = work.explode("gu_mentions").dropna(subset=["gu_mentions"])
    district = exploded.groupby(["week", "gu_mentions"]).polarity.agg(["size", "mean"])
    rows = []
    for week in city.index:
        for code, gu in DISTRICTS.items():
            count = int(district["size"].get((week, gu), 0))
            own = count >= WEEKLY_MIN_ARTICLES
            rows.append(
                {
                    "gu_code": code,
                    "week": week,
                    "news_tone_w": float(district["mean"][(week, gu)])
                    if own
                    else float(city["mean"][week]),
                    "news_count_w": count,
                    "used_seoul_fallback_w": not own,
                    "seoul_tone_w": float(city["mean"][week]),
                    "seoul_count_w": int(city["size"][week]),
                }
            )
    return pd.DataFrame(rows)


def build_weekly_table(
    kb_weekly: pd.DataFrame, monthly_table: pd.DataFrame, news_weekly: pd.DataFrame
) -> pd.DataFrame:
    """Gu-week table; monthly macro values come from the previous calendar month (§5 timing)."""
    gu = kb_weekly.loc[kb_weekly.level.eq("gu"), ["week", "gu_code", "apt_sale_index"]]
    weeks = sorted(kb_weekly.week.unique())
    position = {week: i for i, week in enumerate(weeks)}
    table = gu.dropna().astype({"gu_code": str}).sort_values(["gu_code", "week"])
    table["pos"] = table.week.map(position)
    if table.groupby("gu_code").pos.apply(lambda p: (np.diff(p) != 1).any()).any():
        raise ValueError("주간 매매지수에 빠진 주가 있습니다.")
    index = table.apt_sale_index
    for lag in (1, 4, 13, 26, 52):
        table[f"ret_{lag}w"] = _log_return(index, lag, table.gu_code)
    seoul = kb_weekly.loc[kb_weekly.level.eq("seoul")].set_index("week").apt_sale_index
    table["seoul_ret_1w"] = table.week.map(100 * (np.log(seoul) - np.log(seoul.shift(1))))
    table["target_4"] = 100 * (
        np.log(index.groupby(table.gu_code).shift(-WEEKLY_HORIZON)) - np.log(index)
    )
    zones = kb_weekly.loc[kb_weekly.level.eq("권역")].set_index(["week", "region"])
    zone_of = table.gu_code.map(DISTRICTS).map(kb_data.ZONE_OF_GU)
    table["buyer_superiority_w"] = zones.buyer_superiority.reindex(
        pd.MultiIndex.from_arrays([table.week, zone_of])
    ).to_numpy()
    previous = (pd.PeriodIndex(table.week.str[:7], freq="M") - 1).astype(str)
    table["prev_month"] = previous
    macro = monthly_table[["gu_code", "month", "rate_chg", "jeonse_ratio", "trade_chg"]].rename(
        columns={
            "month": "prev_month",
            "rate_chg": "rate_chg_prev",
            "jeonse_ratio": "jeonse_ratio_prev",
            "trade_chg": "trade_chg_prev",
        }
    )
    table = table.merge(macro, on=["gu_code", "prev_month"], how="left")
    table = table.merge(news_weekly.astype({"gu_code": str}), on=["gu_code", "week"], how="left")
    table["news_count_log_w"] = np.log1p(table.news_count_w)
    table["complete"] = table[WEEKLY_GROUPS["SN"]].notna().all(axis=1)
    return table.reset_index(drop=True)


def weekly_predictions(table: pd.DataFrame, group: str, test_start: str = "2020-01-01"):
    """Ridge only; refit at the first test week of each month, train on pos <= origin − 4."""
    codes = sorted(DISTRICTS)
    table = table.assign(g=table.gu_code.map({c: i for i, c in enumerate(codes)}).astype(int))
    features = WEEKLY_GROUPS[group]
    usable = table.loc[table.complete & table.target_4.notna()]
    test_weeks = sorted(w for w in usable.week.unique() if w >= test_start)
    by_month: dict[str, list[str]] = {}
    for week in test_weeks:
        by_month.setdefault(week[:7], []).append(week)
    parts = []
    for weeks in by_month.values():
        origin = int(usable.loc[usable.week.eq(weeks[0]), "pos"].iloc[0])
        train = usable.loc[usable.pos <= origin - WEEKLY_HORIZON]
        X, y, g = (
            train[features].to_numpy(float),
            train.target_4.to_numpy(float),
            train.g.to_numpy(),
        )
        alpha, _ = choose_alpha(X, y, g, train.pos.to_numpy(), WEEKLY_HORIZON)
        model = FixedEffectRidge().fit(X, y, g, alpha)
        test = usable.loc[usable.week.isin(weeks)]
        out = test[["gu_code", "week"]].copy()
        out["y_true"] = test.target_4.to_numpy()
        out["y_pred"] = model.predict(test[features].to_numpy(float), test.g.to_numpy())
        out["alpha"] = alpha
        parts.append(out)
    out = pd.concat(parts, ignore_index=True)
    out["feature_group"] = group
    return out


def weekly_compare(predictions: pd.DataFrame, group_b: str, group_a: str) -> dict:
    from housing_workbench.district_effects import block_ci
    from housing_workbench.forecast_tests import clark_west, diebold_mariano

    a = predictions.loc[predictions.feature_group.eq(group_a)]
    b = predictions.loc[predictions.feature_group.eq(group_b)]
    paired = a.merge(b, on=["gu_code", "week"], suffixes=("_a", "_b"), validate="one_to_one")
    ea, eb = paired.y_pred_a - paired.y_true_a, paired.y_pred_b - paired.y_true_b
    paired["d"] = eb.abs() - ea.abs()
    paired["cw"] = ea**2 - (eb**2 - (paired.y_pred_a - paired.y_pred_b) ** 2)
    weekly = paired.groupby("week")[["d", "cw"]].mean().sort_index()
    dm = diebold_mariano(weekly.d.to_numpy(), WEEKLY_HORIZON)
    return {
        "b": group_b,
        "a": group_a,
        "weeks": len(weekly),
        "mae_a": float(ea.abs().mean()),
        "mae_b": float(eb.abs().mean()),
        "diff_b_minus_a": float(weekly.d.mean()),
        "ci_95": block_ci(weekly.d.to_numpy(), block=WEEKLY_HORIZON, seed=SEED),
        "dm_absolute": dm,
        "clark_west": clark_west(weekly.cw.to_numpy(), WEEKLY_HORIZON),
        "p_value": dm["p_value"],
        "hit_rate_a": float(((paired.y_pred_a > 0) == (paired.y_true_a > 0)).mean()),
        "hit_rate_b": float(((paired.y_pred_b > 0) == (paired.y_true_b > 0)).mean()),
    }


# ---------------------------------------------------------------------------- stages


def _read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"gu_code": str, "month": str})


def _stage_table(args) -> None:
    table = build_table(_read(KB_MONTHLY), _read(PANEL), _read(NEWS_INDEX), _read(PANEL_HISTORY))
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "model_table.csv", index=False)
    complete = table.loc[table.complete]
    _write_json(
        OUT / "table_summary.json",
        {
            "created_at": _now(),
            "rows": len(table),
            "complete_rows": len(complete),
            "first_complete_month": complete.month.min(),
            "last_complete_month": complete.month.max(),
            "targets_realized_until": {
                str(h): table.loc[table[f"target_{h}"].notna()].month.max() for h in HORIZONS
            },
            "groups": GROUPS,
            "news_fallback_rows": int(table.used_seoul_fallback.fillna(False).sum()),
            "news_index_sha256": _sha(NEWS_INDEX),
        },
    )
    print(f"table rows={len(table)} complete={len(complete)}")


def _sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_table() -> pd.DataFrame:
    return prepare(_read(OUT / "model_table.csv"))


def _run_groups(table, groups, jobs) -> pd.DataFrame:
    parts = []
    for horizon in HORIZONS:
        for group in groups:
            for model in MODELS:
                parts.append(expanding_predictions(table, group, horizon, model, jobs=jobs))
                print(f"  {model} {group} h={horizon} done", flush=True)
    return pd.concat(parts, ignore_index=True)


def _stage_base(args) -> None:
    if (OUT / "power.json").exists():
        raise ValueError("power.json이 이미 있습니다. 기준 단계는 한 번만 실행합니다.")
    table = _load_table()
    started = _now()
    parts = [_run_groups(table, BASE_GROUPS, args.jobs)]
    for horizon in HORIZONS:
        for model in ("zero", "gu_mean"):
            parts.append(expanding_predictions(table, "baseline", horizon, model, features=G0))
    predictions = pd.concat(parts, ignore_index=True)
    predictions.to_csv(OUT / "predictions_base.csv", index=False)
    power = power_analysis(predictions)
    power["base_stage_started_at"] = started
    _write_json(OUT / "power.json", power)
    print(json.dumps(_json_safe(power), ensure_ascii=False, indent=2))


def _stage_sentiment(args) -> None:
    if not (OUT / "power.json").exists():
        raise ValueError("사전 검정력(power.json)을 먼저 기록해야 합니다.")
    if (OUT / "sentiment_stage.json").exists():
        raise ValueError("S/N/SN 단계는 한 번만 실행합니다(사전등록 결과 보존).")
    table = _load_table()
    started = _now()
    predictions = _run_groups(table, SENTIMENT_GROUPS, args.jobs)
    predictions.to_csv(OUT / "predictions_sentiment.csv", index=False)
    _write_json(OUT / "sentiment_stage.json", {"started_at": started, "finished_at": _now()})


def _stage_placebo(args) -> None:
    if not (OUT / "predictions_sentiment.csv").exists():
        raise ValueError("S/N/SN 예측을 먼저 만들어야 합니다.")
    table = _load_table()
    parts = []
    for seed in PLACEBO_SEEDS:
        for group in SENTIMENT_GROUPS:
            shuffled = shuffle_within_gu(table, ADDED[group], seed)
            part = expanding_predictions(shuffled, group, PRIMARY_HORIZON, "ridge")
            part["seed"] = seed
            parts.append(part)
        print(f"  placebo seed {seed} done", flush=True)
    pd.concat(parts, ignore_index=True).to_csv(OUT / "placebo_predictions.csv", index=False)


def scored_scope(files_list: Path, dictionary_path: Path) -> pd.DataFrame:
    """Articles in the news months with the appendix-F primary district rule and
    direction-v1 title scores (the same steps as ``direction_classifier``)."""
    from housing_workbench.dong_matching import _months, _read_dictionary, expand_mentions
    from housing_workbench.llm_tone import _title_id
    from housing_workbench.location_matching import assign, entity_names
    from housing_workbench.news_sentiment import load_articles
    from housing_workbench.wide_news import read_wide_locations

    files = [Path(p) for p in files_list.read_text().split()]
    dictionary, ambiguous = _read_dictionary(dictionary_path)
    articles = expand_mentions(load_articles(files), dictionary, ambiguous)
    assigned = assign(articles, read_wide_locations(files), entity_names(dictionary, "primary"))
    scope = assigned.loc[assigned.month.isin(_months())].copy()
    scores = pd.read_csv(TITLE_SCORES).set_index("title_id").polarity
    scope["polarity"] = scope.title.map(_title_id).map(scores)
    return scope


def _stage_weekly_news(args) -> None:
    scope = scored_scope(args.files_list, args.dictionary)
    weeks = sorted(_read(KB_WEEKLY).week.unique())
    last = scope.published_at.max()
    weeks = [w for w in weeks if w <= last]  # the week must be fully covered by news
    index = weekly_news_index(scope[["published_at", "gu_mentions", "polarity"]], weeks)
    OUT.mkdir(parents=True, exist_ok=True)
    index.to_csv(OUT / "weekly_news_index.csv", index=False)
    _write_json(
        OUT / "weekly_news_summary.json",
        {
            "created_at": _now(),
            "articles_in_scope": len(scope),
            "unscored": int(scope.polarity.isna().sum()),
            "weeks": int(index.week.nunique()),
            "first_week": index.week.min(),
            "last_week": index.week.max(),
            "min_articles": WEEKLY_MIN_ARTICLES,
            "seoul_fallback_share": float(index.used_seoul_fallback_w.mean()),
        },
    )
    print(f"weekly news rows={len(index)} weeks={index.week.nunique()}")


def _stage_weekly(args) -> None:
    table = build_weekly_table(
        pd.read_csv(KB_WEEKLY, dtype={"gu_code": str}),
        _read(OUT / "model_table.csv"),
        pd.read_csv(OUT / "weekly_news_index.csv", dtype={"gu_code": str}),
    )
    table.to_csv(OUT / "weekly_table.csv", index=False)
    parts = [weekly_predictions(table, group) for group in WEEKLY_GROUPS]
    pd.concat(parts, ignore_index=True).to_csv(OUT / "weekly_predictions.csv", index=False)
    print("weekly done")


def _stage_analyze(args) -> None:
    base = _read(OUT / "predictions_base.csv")
    sentiment = _read(OUT / "predictions_sentiment.csv")
    predictions = pd.concat([base, sentiment], ignore_index=True)
    placebo = _read(OUT / "placebo_predictions.csv")
    power = json.loads((OUT / "power.json").read_text())
    sentiment_stage = json.loads((OUT / "sentiment_stage.json").read_text())
    if not power["created_at"] < sentiment_stage["started_at"]:
        raise ValueError("검정력 기록이 S/N 실행보다 늦습니다.")

    primary = {}
    for name, (b, a) in PRIMARY.items():
        result = compare(predictions, "ridge", b, a, PRIMARY_HORIZON)
        diffs = []
        for _, part in placebo.loc[placebo.feature_group.eq(b)].groupby("seed"):
            ref = _pair(predictions, "ridge", a, PRIMARY_HORIZON)
            paired = ref.merge(part, on=["gu_code", "month"], suffixes=("_a", "_b"))
            diffs.append(
                float(
                    (
                        (paired.y_pred_b - paired.y_true_b).abs()
                        - (paired.y_pred_a - paired.y_true_a).abs()
                    )
                    .groupby(paired.month)
                    .mean()
                    .mean()
                )
            )
        result["placebo"] = placebo_p(result["diff_b_minus_a"], diffs)
        primary[name] = result
    adjusted = holm([primary[q]["p_value"] for q in PRIMARY])
    for q, value in zip(PRIMARY, adjusted, strict=True):
        primary[q]["holm_p"] = float(value)
        primary[q]["reject_5pct_holm"] = bool(value < 0.05)

    secondary = []
    for model in MODELS:
        for horizon in HORIZONS:
            for name, (b, a) in SECONDARY_PAIRS.items():
                if model == "ridge" and horizon == PRIMARY_HORIZON and name in PRIMARY:
                    continue
                result = compare(predictions, model, b, a, horizon)
                result["question"] = name
                secondary.append(result)
    # Q2b placebo at h=1 ridge (news shuffled inside SN)
    q2b = next(
        r
        for r in secondary
        if r["model"] == "ridge" and r["horizon"] == PRIMARY_HORIZON and r["question"] == "Q2b"
    )
    diffs = []
    for _, part in placebo.loc[placebo.feature_group.eq("SN")].groupby("seed"):
        ref = _pair(predictions, "ridge", "S", PRIMARY_HORIZON)
        paired = ref.merge(part, on=["gu_code", "month"], suffixes=("_a", "_b"))
        d = (paired.y_pred_b - paired.y_true_b).abs() - (paired.y_pred_a - paired.y_true_a).abs()
        diffs.append(float(d.groupby(paired.month).mean().mean()))
    q2b["placebo"] = placebo_p(q2b["diff_b_minus_a"], diffs)

    kb_monthly = _read(KB_MONTHLY)
    news = _read(NEWS_INDEX)
    q3 = q3_correlations(kb_monthly, news)

    weekly = None
    if (OUT / "weekly_predictions.csv").exists():
        weekly_pred = pd.read_csv(OUT / "weekly_predictions.csv", dtype={"gu_code": str})
        weekly = {
            "horizon_weeks": WEEKLY_HORIZON,
            "groups": WEEKLY_GROUPS,
            "comparisons": [
                {"question": q, **weekly_compare(weekly_pred, b, a)}
                for q, (b, a) in SECONDARY_PAIRS.items()
            ],
            "f_vs_g0": weekly_compare(weekly_pred, "F", "G0"),
            "test_weeks": f"{weekly_pred.week.min()}~{weekly_pred.week.max()}",
        }

    family = [(f"{r['question']} {r['model']} h={r['horizon']}", r["p_value"]) for r in secondary]
    for variable, block in q3.items():
        family.append((f"Q3 level {variable}", block["level"]["p_value_adjusted"]))
        family.append((f"Q3 change {variable}", block["change"]["p_value_adjusted"]))
    if weekly:
        for row in weekly["comparisons"]:
            family.append((f"weekly {row['question']}", row["p_value"]))
    from housing_workbench.signal_search import benjamini_hochberg

    labels = [label for label, p in family if p is not None]
    q_values = benjamini_hochberg([p for _, p in family if p is not None])
    bh = [
        {"test": label, "p_value": p, "bh_q": float(q), "significant_fdr_10pct": bool(q < 0.10)}
        for label, p, q in zip(
            labels, [p for _, p in family if p is not None], q_values, strict=True
        )
    ]

    districts = {}
    for name, (b, a) in PRIMARY.items():
        shuffled = placebo.loc[placebo.feature_group.eq(b)]
        districts[name] = district_stability(
            predictions, "ridge", b, a, PRIMARY_HORIZON, placebo=shuffled
        )

    results = {
        "created_at": _now(),
        "protocol": PROTOCOL,
        "power": power,
        "sentiment_stage": sentiment_stage,
        "levels": {str(h): baseline_rows(predictions, h) for h in HORIZONS},
        "f_vs_g0": {str(h): compare(predictions, "ridge", "F", "G0", h) for h in HORIZONS},
        "primary": primary,
        "secondary": secondary,
        "bh_fdr_10pct": bh,
        "q3": q3,
        "weekly": weekly,
        "districts": districts,
        "alphas_chosen": {
            str(h): predictions.loc[predictions.model.eq("ridge") & predictions.horizon.eq(h)]
            .groupby("feature_group")
            .alpha.describe()[["min", "50%", "max"]]
            .to_dict("index")
            for h in HORIZONS
        },
    }
    _write_json(OUT / "results.json", results)
    ARTIFACT.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(ARTIFACT / "predictions.csv", index=False)
    _write_json(
        ARTIFACT / "manifest.json",
        {
            "run_id": ARTIFACT.name,
            "protocol": PROTOCOL,
            "created_at": _now(),
            "private": True,
            "contains_kb_values": True,
            "inputs": {
                "kb_monthly": str(KB_MONTHLY),
                "panel": str(PANEL),
                "panel_history": str(PANEL_HISTORY),
                "news_index": str(NEWS_INDEX),
                "news_index_sha256": _sha(NEWS_INDEX),
            },
        },
    )
    print(json.dumps(_json_safe({q: {k: primary[q][k] for k in (
        "mae_a", "mae_b", "diff_b_minus_a", "ci_95", "p_value", "holm_p")} for q in primary}),
        ensure_ascii=False, indent=2))  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("table")
    for name in ("base", "sentiment"):
        p = sub.add_parser(name)
        p.add_argument("--jobs", type=int, default=6)
    sub.add_parser("placebo")
    p = sub.add_parser("weekly-news")
    p.add_argument("--files-list", type=Path, required=True)
    p.add_argument("--dictionary", type=Path, required=True)
    sub.add_parser("weekly")
    sub.add_parser("analyze")
    args = parser.parse_args(argv)
    stages = {
        "table": _stage_table,
        "base": _stage_base,
        "sentiment": _stage_sentiment,
        "placebo": _stage_placebo,
        "weekly-news": _stage_weekly_news,
        "weekly": _stage_weekly,
        "analyze": _stage_analyze,
    }
    try:
        stages[args.command](args)
    except (ValueError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
