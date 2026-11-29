"""Seoul monthly price-change and news time series: VAR, Granger, local projections.

Appendix H item 7; in-sample and exploratory.
"""

import numpy as np
import pandas as pd


def seoul_price_change(panel: pd.DataFrame) -> pd.Series:
    """Median across districts of the month-over-month % change in price_per_m2."""
    prices = panel.pivot_table(index="month", columns="gu_code", values="price_per_m2")
    prices.index = pd.PeriodIndex(prices.index, freq="M")
    prices = prices.reindex(pd.period_range(prices.index.min(), prices.index.max(), freq="M"))
    change = 100 * (prices / prices.shift(1) - 1)
    return change.median(axis=1, skipna=True).where(change.notna().any(axis=1)).rename("price_chg")


def seoul_news_mean(panel: pd.DataFrame, column: str = "news_tone") -> pd.Series:
    """Mean across districts of a district-month news column."""
    series = panel.groupby("month")[column].mean()
    series.index = pd.PeriodIndex(series.index, freq="M")
    return series


def seoul_article_count(panel: pd.DataFrame) -> pd.Series:
    """Total Seoul article count per month (the seoul_count column, constant within a month)."""
    counts = panel.groupby("month").seoul_count
    if (counts.nunique() > 1).any():
        raise ValueError("같은 달 안에서 seoul_count가 다릅니다.")
    series = counts.first().astype(float)
    series.index = pd.PeriodIndex(series.index, freq="M")
    return series


def var_granger(data: pd.DataFrame, *, maxlags: int = 6) -> dict:
    """VAR with AIC lag order (1..maxlags) and pairwise Granger F tests in both directions."""
    from statsmodels.tsa.api import VAR

    data = data.dropna()
    model = VAR(data)
    lag = int(max(1, model.select_order(maxlags=maxlags).aic))
    result = model.fit(lag)
    tests = []
    for causing in data.columns:
        for caused in data.columns:
            if causing == caused:
                continue
            test = result.test_causality(caused, [causing], kind="f")
            tests.append(
                {
                    "causing": causing,
                    "caused": caused,
                    "f_stat": float(test.test_statistic),
                    "df": [int(value) for value in test.df],
                    "p_value": float(test.pvalue),
                }
            )
    return {
        "variables": list(data.columns),
        "start": str(data.index.min()),
        "end": str(data.index.max()),
        "observations": len(data),
        "lag_order_aic": lag,
        "max_lags": maxlags,
        "stable": bool(result.is_stable()),
        "granger": tests,
    }


def local_projection(
    data: pd.DataFrame,
    *,
    shock: str,
    response: str,
    lags: int,
    horizons: int = 12,
) -> dict:
    """y_{t+h} on a 1-SD shock_t with lags 1..p of all columns as controls; Newey–West SEs (h lags)."""
    import statsmodels.api as sm

    data = data.dropna()
    scale = float(data[shock].std(ddof=1))
    frame = pd.DataFrame({"shock": data[shock] / scale})
    for column in data.columns:
        for lag in range(1, lags + 1):
            frame[f"{column}_l{lag}"] = data[column].shift(lag)
    rows = []
    for h in range(1, horizons + 1):
        sample = frame.assign(y=data[response].shift(-h)).dropna()
        fit = sm.OLS(sample.y, sm.add_constant(sample.drop(columns="y"))).fit(
            cov_type="HAC", cov_kwds={"maxlags": h}
        )
        low, high = fit.conf_int().loc["shock"]
        rows.append(
            {
                "h": h,
                "coef_pp": float(fit.params["shock"]),
                "se": float(fit.bse["shock"]),
                "ci_95": [float(low), float(high)],
                "p_value": float(fit.pvalues["shock"]),
                "observations": int(fit.nobs),
            }
        )
    peak = max(rows, key=lambda row: abs(row["coef_pp"]))
    return {
        "shock": shock,
        "response": response,
        "shock_scale_sd": scale,
        "control_lags": lags,
        "hac_maxlags": "h",
        "path": rows,
        "peak_abs": peak,
    }


def analyze_period(
    data: pd.DataFrame, *, shocks: list[str], response: str, maxlags: int = 6
) -> dict:
    var = var_granger(data, maxlags=maxlags)
    projections = [
        local_projection(data, shock=shock, response=response, lags=var["lag_order_aic"])
        for shock in shocks
    ]
    return {"var": var, "local_projections": projections}


def summarize_series(series: pd.DataFrame) -> dict:
    return {
        column: {
            "months": int(values.notna().sum()),
            "mean": float(values.mean()),
            "sd": float(values.std(ddof=1)),
        }
        for column, values in series.items()
    } | {"correlations": np.round(series.corr(), 4).to_dict()}
