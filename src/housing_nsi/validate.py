"""Validation against KB (protocol §7, RQ2–RQ6; decisions §13-10..17).

Statistics only; every input series stays in git-ignored ``data/``. The runner writes
``data/validation-v1/results.json`` (aggregates: correlations, test statistics, forecast errors).
"""

from __future__ import annotations

import json
import logging
import math
from datetime import UTC, datetime

import numpy as np
import pandas as pd
from scipy import stats

from housing_nsi import config

SAMPLE = ("2014-01", "2026-11")
LAGS = tuple(range(0, 7))
BOOT_N = 5000
BOOT_BLOCK = 6
BOOT_SEED_CORR = 20261203  # protocol §7.1
SEED = 42  # §13-14 (forecast bootstrap), §13-16 (placebo)
NEWS_SERIES = ("nsi", "ensi", "cnsi", "nsi_u")
SURVEYS = ("buyer_superiority", "price_outlook", "trade_activity")
OUT_DIR = config.DATA / "validation-v1"

log = logging.getLogger("housing_nsi.validate")


# ---------------------------------------------------------------------------- multiple testing


def holm(p_values) -> np.ndarray:
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (len(p) - rank) * p[i])
        adjusted[i] = min(1.0, running)
    return adjusted


def bh(p_values) -> np.ndarray:
    p = np.asarray(p_values, dtype=float)
    n = len(p)
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    running = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        running = min(running, p[i] * n / (rank + 1))
        adjusted[i] = running
    return adjusted


# ---------------------------------------------------------------------------- stationarity


def adf_rule(series: pd.Series) -> dict:
    """§7/§13-11: ADF (constant, AIC lag ≤ 12); p ≥ 0.05 → first difference."""
    from statsmodels.tsa.stattools import adfuller

    clean = series.dropna()
    stat, p, *_ = adfuller(clean.to_numpy(), maxlag=12, regression="c", autolag="AIC")
    return {"adf_stat": float(stat), "p": float(p), "difference": bool(p >= 0.05),
            "n": int(len(clean))}  # fmt: skip


def stationary(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    out, decisions = {}, {}
    for col in frame.columns:
        rule = adf_rule(frame[col])
        decisions[col] = rule
        out[col] = frame[col].diff() if rule["difference"] else frame[col]
    return pd.DataFrame(out), decisions


# ---------------------------------------------------------------------------- bootstrap


def block_indices(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    """Moving-block bootstrap (non-circular) indices of length n."""
    block = max(1, min(block, n))
    starts = rng.integers(0, n - block + 1, size=math.ceil(n / block))
    return np.concatenate([np.arange(s, s + block) for s in starts])[:n]


def _corr_columns(target: np.ndarray, cols: np.ndarray) -> np.ndarray:
    t = (target - target.mean()) / target.std()
    c = (cols - cols.mean(axis=0)) / cols.std(axis=0)
    return (t[:, None] * c).mean(axis=0)


def lagged(survey: pd.Series, news: dict[str, pd.Series], lags=LAGS) -> pd.DataFrame:
    cols = {"S": survey}
    for name, series in news.items():
        for i in lags:
            cols[(name, i)] = series.shift(i)
    return pd.DataFrame(cols).dropna()


def lead_correlations(survey: pd.Series, news: dict[str, pd.Series], lags=LAGS, n: int = BOOT_N,
                      block: int = BOOT_BLOCK, seed: int = BOOT_SEED_CORR) -> dict:  # fmt: skip
    """corr(S_t, X_{t−i}) for each news series and lag, with moving-block bootstrap draws."""
    frame = lagged(survey, news, lags)
    target = frame.S.to_numpy()
    columns = [c for c in frame.columns if c != "S"]
    matrix = frame[columns].to_numpy()
    point = _corr_columns(target, matrix)
    rng = np.random.default_rng(seed)
    draws = np.empty((n, len(columns)))
    for b in range(n):
        idx = block_indices(len(frame), block, rng)
        draws[b] = _corr_columns(target[idx], matrix[idx])
    return {"columns": columns, "point": point, "draws": draws, "n_obs": len(frame),
            "first": str(frame.index.min()), "last": str(frame.index.max())}  # fmt: skip


def ci(draws: np.ndarray) -> list[float]:
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return [float(lo), float(hi)]


# ---------------------------------------------------------------------------- Granger


def granger(caused: pd.Series, causing: pd.Series, p: int) -> dict:
    from statsmodels.tsa.api import VAR

    data = pd.concat([caused.rename("y"), causing.rename("x")], axis=1).dropna()
    result = VAR(data).fit(p, trend="c")
    test = result.test_causality("y", ["x"], kind="f")
    return {"F": float(test.test_statistic), "p": float(test.pvalue), "lag": int(p),
            "df": [int(d) for d in test.df], "n_obs": int(result.nobs)}  # fmt: skip


def aic_lag(a: pd.Series, b: pd.Series, maxlags: int = 6) -> int:
    from statsmodels.tsa.api import VAR

    data = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    return max(1, int(VAR(data).select_order(maxlags).aic))


# ---------------------------------------------------------------------------- AR(1) placebo


def ar1_params(series: pd.Series) -> tuple[float, float, float]:
    x = series.dropna().to_numpy(dtype=float)
    mean = x.mean()
    z = x - mean
    phi = float(np.dot(z[1:], z[:-1]) / np.dot(z[:-1], z[:-1]))
    sigma = float(np.std(z[1:] - phi * z[:-1], ddof=1))
    return mean, phi, sigma


def simulate_ar1(params, n: int, rng: np.random.Generator, burn: int = 100) -> np.ndarray:
    mean, phi, sigma = params
    z = np.zeros(n + burn)
    shocks = rng.normal(0, sigma, n + burn)
    for t in range(1, n + burn):
        z[t] = phi * z[t - 1] + shocks[t]
    return mean + z[burn:]


def placebo_p(real: float, placebo) -> float:
    placebo = np.asarray(placebo, dtype=float)
    return float((np.sum(placebo >= real) + 1) / (len(placebo) + 1))


# ---------------------------------------------------------------------------- local projections


def var_shock(frame: pd.DataFrame, maxlags: int = 6) -> tuple[pd.Series, int]:
    """Cholesky-orthogonalised structural shock of the last variable (unit s.d.)."""
    from statsmodels.tsa.api import VAR

    data = frame.dropna()
    p = max(1, int(VAR(data).select_order(maxlags).aic))
    result = VAR(data).fit(p, trend="c")
    resid = result.resid
    chol = np.linalg.cholesky(np.asarray(result.sigma_u))
    structural = resid.to_numpy() @ np.linalg.inv(chol).T
    return pd.Series(structural[:, -1], index=resid.index, name="shock"), p


def local_projection(y: pd.Series, shock: pd.Series, controls: pd.DataFrame, lags: int,
                     horizons=range(13)) -> list[dict]:  # fmt: skip
    """y_{t+k} − y_{t−1} = α + β shock_t + Σ_l δ' [controls, Δy]_{t−l} + ε, Newey–West (k+1)."""
    import statsmodels.api as sm

    dy = y.diff()
    # When Δy is already a control (e.g. Δlog price in the VAR), its lags are not added twice.
    common = dy.index.intersection(controls.index)
    duplicate = any(
        np.allclose(controls.loc[common, c], dy.loc[common], equal_nan=True) for c in controls
    )
    regressors = [shock.rename("shock")]
    for lag in range(1, lags + 1):
        regressors.append(controls.shift(lag).add_suffix(f"_l{lag}"))
        if not duplicate:
            regressors.append(dy.shift(lag).rename(f"dy_l{lag}"))
    base = pd.concat(regressors, axis=1)
    sd = float(dy.loc[shock.index].std())
    rows = []
    for k in horizons:
        dep = (y.shift(-k) - y.shift(1)).rename("dep")
        data = pd.concat([dep, base], axis=1).dropna()
        fit = sm.OLS(data.dep, sm.add_constant(data.drop(columns="dep"))).fit(
            cov_type="HAC", cov_kwds={"maxlags": k + 1}
        )
        beta, se = float(fit.params["shock"]), float(fit.bse["shock"])
        rows.append({"k": k, "beta": beta, "se": se, "p": float(fit.pvalues["shock"]),
                     "ci68": [beta - 0.9945 * se, beta + 0.9945 * se],
                     "ci95": [beta - 1.96 * se, beta + 1.96 * se],
                     "pct_of_sd_dy": beta / sd * 100 if sd else None, "n_obs": int(fit.nobs)})  # fmt: skip
    return rows


def driscoll_kraay(X: np.ndarray, resid: np.ndarray, time_ids: np.ndarray, lags: int) -> np.ndarray:
    """Driscoll–Kraay covariance (Bartlett kernel) for pooled OLS on within-transformed data."""
    scores = X * resid[:, None]
    times = np.unique(time_ids)
    H = np.vstack([scores[time_ids == t].sum(axis=0) for t in times])
    S = H.T @ H
    for j in range(1, lags + 1):
        w = 1 - j / (lags + 1)
        G = H[j:].T @ H[:-j]
        S += w * (G + G.T)
    bread = np.linalg.inv(X.T @ X)
    return bread @ S @ bread


def panel_lp(panel: pd.DataFrame, shock: pd.Series, controls: pd.DataFrame, lags: int,
             horizons=range(13)) -> list[dict]:  # fmt: skip
    """Gu panel LP (exploratory): gu fixed effects (within), Driscoll–Kraay s.e. (lag k+1).

    ``panel`` columns: month, gu_code, y (100·log gu price)."""
    panel = panel.sort_values(["gu_code", "month"]).copy()
    g = panel.groupby("gu_code").y
    panel["dy"] = g.diff()
    common = [shock.rename("shock")]
    for lag in range(1, lags + 1):
        common.append(controls.shift(lag).add_suffix(f"_l{lag}"))
    common = pd.concat(common, axis=1)
    rows = []
    for k in horizons:
        frame = panel.assign(dep=g.shift(-k) - g.shift(1))
        for lag in range(1, lags + 1):
            frame[f"dy_l{lag}"] = frame.groupby("gu_code").dy.shift(lag)
        frame = frame.merge(common, left_on="month", right_index=True, how="inner")
        cols = ["shock", *[c for c in common.columns if c != "shock"],
                *[f"dy_l{lag}" for lag in range(1, lags + 1)]]  # fmt: skip
        frame = frame.dropna(subset=["dep", *cols])
        demeaned = frame[["dep", *cols]] - frame.groupby("gu_code")[["dep", *cols]].transform(
            "mean"
        )
        X, yv = demeaned[cols].to_numpy(), demeaned.dep.to_numpy()
        beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
        resid = yv - X @ beta
        cov = driscoll_kraay(X, resid, frame.month.to_numpy(), k + 1)
        b, se = float(beta[0]), float(np.sqrt(cov[0, 0]))
        rows.append({"k": k, "beta": b, "se": se, "p": float(2 * stats.norm.sf(abs(b / se))),
                     "ci95": [b - 1.96 * se, b + 1.96 * se], "n_obs": int(len(frame))})  # fmt: skip
    return rows


# ---------------------------------------------------------------------------- forecasting (§7.4)

F_FEATURES = ["ret_1m", "ret_3m", "ret_6m", "ret_12m", "seoul_ret_1m", "rate_chg",
              "jeonse_ratio", "trade_chg"]  # fmt: skip
NEWS_FEATURES = ["nsi", "ensi", "cnsi", "d_nsi", "d_ensi", "d_cnsi", "gu_nsi", "gu_count_log"]
NEWS_U_FEATURES = ["nsi_u", "d_nsi_u", "gu_all_count_log"]
GROUPS = {
    "F": F_FEATURES,
    "S": [*F_FEATURES, *SURVEYS],
    "FN": [*F_FEATURES, *NEWS_FEATURES],
    "SN": [*F_FEATURES, *SURVEYS, *NEWS_FEATURES],
    "FNU": [*F_FEATURES, *NEWS_U_FEATURES],
}
KB_FEATURES = {"ret_1m", "ret_3m", "ret_6m", "ret_12m", "seoul_ret_1m", "jeonse_ratio", *SURVEYS}
PENALTIES = np.logspace(-4, 0, 25)
L1_RATIOS = (0.2, 0.5, 0.8)
PLS_K = (1, 2, 3, 4, 5)
MODELS = ("lasso", "en", "dipls")
TEST_START = "2020-01"
HORIZONS = (1, 3)


def _log_ret(series: pd.Series, lag: int, by: pd.Series) -> pd.Series:
    return 100 * (np.log(series) - np.log(series.groupby(by).shift(lag)))


def forecast_table(kb_gu: pd.DataFrame, seoul_price: pd.Series, panel: pd.DataFrame,
                   monthly: pd.DataFrame, gu_news: pd.DataFrame) -> pd.DataFrame:  # fmt: skip
    """Gu-month table: features dated at month t (§7.4, §13-14) and targets for h = 0, 1, 3."""
    t = kb_gu.sort_values(["gu_code", "month"]).reset_index(drop=True).copy()
    idx = t.apt_sale_index
    for lag in (1, 3, 6, 12):
        t[f"ret_{lag}m"] = _log_ret(idx, lag, t.gu_code)
    seoul_ret = 100 * np.log(seoul_price).diff()
    t["seoul_ret_1m"] = t.month.map(seoul_ret)
    t["jeonse_ratio"] = t.apt_sale_jeonse_ratio
    for h in (1, 3):
        t[f"target_{h}"] = 100 * (np.log(idx.groupby(t.gu_code).shift(-h)) - np.log(idx))
    market = panel.sort_values(["gu_code", "month"]).copy()
    trade = np.log1p(market.trade_cnt)
    lagged_trade = trade.groupby(market.gu_code).shift(1)
    market["trade_chg"] = lagged_trade - lagged_trade.groupby(market.gu_code).shift(12)
    market["rate_chg"] = market.base_rate - market.groupby("gu_code").base_rate.shift(12)
    t = t.merge(market[["gu_code", "month", "trade_chg", "rate_chg"]], on=["gu_code", "month"],
                how="left", validate="one_to_one")  # fmt: skip
    news = monthly[["nsi", "ensi", "cnsi", "nsi_u"]].copy()
    for col in ("nsi", "ensi", "cnsi", "nsi_u"):
        news[f"d_{col}"] = news[col].diff()
    t = t.merge(news, left_on="month", right_index=True, how="left")
    gu = gu_news[["gu_code", "month", "gu_nsi", "gu_n", "gu_all_n"]].copy()
    gu["gu_count_log"] = np.log1p(gu.gu_n)
    gu["gu_all_count_log"] = np.log1p(gu.gu_all_n)
    t = t.merge(gu.drop(columns=["gu_n", "gu_all_n"]), on=["gu_code", "month"], how="left",
                validate="one_to_one")  # fmt: skip
    # Nowcast (h = 0, §7.4 실시간): KB price/survey features of t−1, news of t; target = ret_1m(t).
    t["target_0"] = t.ret_1m
    for col in KB_FEATURES | {"rate_chg", "trade_chg"}:
        t[f"{col}__lag"] = t.groupby("gu_code")[col].shift(1)
    return t.loc[(t.month >= SAMPLE[0]) & (t.month <= SAMPLE[1])].reset_index(drop=True)


def group_features(group: str, horizon: int) -> list[str]:
    cols = GROUPS[group]
    if horizon == 0:
        lagged_cols = KB_FEATURES | {"rate_chg", "trade_chg"}
        return [f"{c}__lag" if c in lagged_cols else c for c in cols]
    return list(cols)


def _prep(Xtr, ytr, gtr, Xte, gte):
    groups = np.unique(gtr)
    xm = {g: Xtr[gtr == g].mean(axis=0) for g in groups}
    ym = {g: ytr[gtr == g].mean() for g in groups}
    xc = Xtr - np.vstack([xm[g] for g in gtr])
    yc = ytr - np.array([ym[g] for g in gtr])
    sd = xc.std(axis=0)
    sd[sd == 0] = 1.0
    xte = (Xte - np.vstack([xm[g] for g in gte])) / sd
    return xc / sd, yc, xte, np.array([ym[g] for g in gte])


def _candidates(model: str):
    if model == "lasso":
        return [("enet", 1.0)]
    if model == "en":
        return [("enet", r) for r in L1_RATIOS]
    return [("pls", k) for k in PLS_K]


def _fit_predict_all(model: str, Xs, yc, Xv) -> dict:
    """Predictions on Xv for every hyperparameter of ``model`` (paths for penalised models)."""
    from sklearn.cross_decomposition import PLSRegression
    from sklearn.linear_model import enet_path

    out = {}
    alphas = PENALTIES[::-1]
    for kind, value in _candidates(model):
        if kind == "enet":
            used, coefs, _ = enet_path(Xs, yc, l1_ratio=value, alphas=alphas, max_iter=5000)
            preds = Xv @ coefs
            for j, a in enumerate(used):
                out[(value, float(a))] = preds[:, j]
        else:
            k = min(value, Xs.shape[1])
            pls = PLSRegression(n_components=k, scale=False).fit(Xs, yc)
            out[(k, None)] = pls.predict(Xv).ravel()
    return out


def fit_predict(model: str, Xtr, ytr, gtr, mtr, Xte, gte, horizon: int):
    """Hyperparameters by time-ordered 5-fold CV over training months (gap h−1), then refit."""
    from sklearn.model_selection import TimeSeriesSplit

    months = np.unique(mtr)
    splitter = TimeSeriesSplit(n_splits=5, gap=max(horizon - 1, 0))
    errors: dict = {}
    for fit_m, val_m in splitter.split(months):
        fit_mask, val_mask = np.isin(mtr, months[fit_m]), np.isin(mtr, months[val_m])
        Xs, yc, Xv, offset = _prep(Xtr[fit_mask], ytr[fit_mask], gtr[fit_mask], Xtr[val_mask],
                                   gtr[val_mask])  # fmt: skip
        for key, pred in _fit_predict_all(model, Xs, yc, Xv).items():
            errors.setdefault(key, []).append(np.mean((pred + offset - ytr[val_mask]) ** 2))
    best = min(errors, key=lambda key: np.mean(errors[key]))
    Xs, yc, Xt, offset = _prep(Xtr, ytr, gtr, Xte, gte)
    if model == "dipls":
        from sklearn.cross_decomposition import PLSRegression

        pred = PLSRegression(n_components=best[0], scale=False).fit(Xs, yc).predict(Xt).ravel()
    else:
        from sklearn.linear_model import ElasticNet

        fit = ElasticNet(alpha=best[1], l1_ratio=best[0], fit_intercept=False, max_iter=5000)
        pred = fit.fit(Xs, yc).predict(Xt)
    return pred + offset, best


def month_add(month: str, k: int) -> str:
    return (pd.Period(month, "M") + k).strftime("%Y-%m")


def origins_for(table: pd.DataFrame, horizon: int) -> list[str]:
    target = f"target_{horizon}"
    months = sorted(
        table.loc[table[target].notna() & (table.month >= TEST_START), "month"].unique()
    )
    return months


def expanding_forecasts(table: pd.DataFrame, group: str, horizon: int, model: str,
                        complete_cols: list[str]) -> pd.DataFrame:  # fmt: skip
    """Expanding-window origin-by-origin forecasts for one (group, h, model)."""
    target = f"target_{horizon}"
    cols = group_features(group, horizon)
    usable = table.dropna(subset=[*complete_cols]).reset_index(drop=True)
    gap = max(horizon, 1)
    rows = []
    for origin in origins_for(usable, horizon):
        train = usable.loc[(usable.month <= month_add(origin, -gap)) & usable[target].notna()]
        test = usable.loc[usable.month.eq(origin) & usable[target].notna()]
        if test.empty:
            continue
        pred, best = fit_predict(model, train[cols].to_numpy(float), train[target].to_numpy(float),
                                 train.gu_code.to_numpy(), train.month.to_numpy(),
                                 test[cols].to_numpy(float), test.gu_code.to_numpy(), horizon)  # fmt: skip
        rows.append(pd.DataFrame({"origin": origin, "gu_code": test.gu_code.to_numpy(),
                                  "actual": test[target].to_numpy(), "pred": pred,
                                  "group": group, "horizon": horizon, "model": model,
                                  "hyper": str(best)}))  # fmt: skip
    return pd.concat(rows, ignore_index=True)


def complete_columns(horizon: int) -> list[str]:
    cols = set()
    for group in GROUPS:
        cols |= set(group_features(group, horizon))
    return sorted(cols)


def monthly_losses(pred: pd.DataFrame) -> pd.DataFrame:
    err = pred.pred - pred.actual
    frame = pred.assign(se=err**2, ae=err.abs())
    return frame.groupby("origin")[["se", "ae"]].mean()


def dm_hln(d: np.ndarray, horizon: int) -> dict:
    """One-sided DM with HLN correction; H1: mean(d) > 0 (d = loss_base − loss_news)."""
    d = np.asarray(d, dtype=float)
    T = len(d)
    h = max(horizon, 1)
    dbar = d.mean()
    z = d - dbar
    var = np.dot(z, z) / T
    for j in range(1, h):
        var += 2 * (1 - j / h) * np.dot(z[j:], z[:-j]) / T
    stat = dbar / math.sqrt(var / T) if var > 0 else float("nan")
    stat *= math.sqrt((T + 1 - 2 * h + h * (h - 1) / T) / T)
    return {"stat": float(stat), "p_one_sided": float(stats.t.sf(stat, T - 1)), "T": T,
            "mean_loss_diff": float(dbar)}  # fmt: skip


def improvement(base: pd.DataFrame, news: pd.DataFrame, horizon: int, n: int = BOOT_N,
                seed: int = SEED) -> dict:  # fmt: skip
    """BOK improvement (1 − RMSE_news/RMSE_base)×100 with block-bootstrap CI and DM-HLN."""
    joined = base.merge(news, left_index=True, right_index=True, suffixes=("_b", "_n"))
    rmse_b, rmse_n = np.sqrt(joined.se_b.mean()), np.sqrt(joined.se_n.mean())
    mae_b, mae_n = joined.ae_b.mean(), joined.ae_n.mean()
    rng = np.random.default_rng(seed)
    draws = np.empty(n)
    se_b, se_n = joined.se_b.to_numpy(), joined.se_n.to_numpy()
    for b in range(n):
        idx = block_indices(len(joined), 2 * max(horizon, 0) + 1, rng)
        draws[b] = (1 - np.sqrt(se_n[idx].mean()) / np.sqrt(se_b[idx].mean())) * 100
    return {
        "origins": int(len(joined)), "first": str(joined.index.min()), "last": str(joined.index.max()),
        "rmse_base": float(rmse_b), "rmse_news": float(rmse_n),
        "mae_base": float(mae_b), "mae_news": float(mae_n),
        "improvement_pct": float((1 - rmse_n / rmse_b) * 100),
        "improvement_ci95": ci(draws),
        "dm_squared": dm_hln(joined.se_b - joined.se_n, horizon),
        "dm_absolute": dm_hln(joined.ae_b - joined.ae_n, horizon),
    }  # fmt: skip


def placebo_table(table: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Replace every news feature by an AR(1) with the same mean/φ/σ (§13-16)."""
    rng = np.random.default_rng(seed)
    out = table.copy()
    months = sorted(out.month.unique())
    seoul = {}
    for col in ("nsi", "ensi", "cnsi"):
        series = out.drop_duplicates("month").set_index("month")[col].reindex(months)
        sim = pd.Series(simulate_ar1(ar1_params(series), len(months), rng), index=months)
        seoul[col] = sim
        seoul[f"d_{col}"] = sim.diff()
    for col, sim in seoul.items():
        out[col] = out.month.map(sim)
    for col in ("gu_nsi", "gu_count_log"):
        parts = []
        for _, part in out.groupby("gu_code"):
            series = part.set_index("month")[col]
            sim = simulate_ar1(ar1_params(series), len(series), rng)
            parts.append(pd.Series(sim, index=part.index))
        out[col] = pd.concat(parts)
    return out


# ---------------------------------------------------------------------------- serialisation


def to_jsonable(value):
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [to_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return [to_jsonable(v) for v in value.tolist()]
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def write(name: str, payload: dict) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"created_at": datetime.now(UTC).isoformat(), **payload}
    (OUT_DIR / name).write_text(json.dumps(to_jsonable(payload), ensure_ascii=False, indent=1))
