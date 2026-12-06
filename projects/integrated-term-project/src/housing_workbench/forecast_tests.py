"""Formal forecast comparison tests on saved holdout predictions (protocol appendix H 1-2).

Diebold–Mariano with the Harvey–Leybourne–Newbold small-sample correction and a
Newey–West (Bartlett) long-run variance, Clark–West adjusted MSPE for nested pairs, and
the Pesaran–Timmermann direction test. Loss differentials are monthly means over
districts; a negative differential favors the model over the reference.
"""

import math

import numpy as np
import pandas as pd
from scipy import stats

_KEYS = ["gu_code", "month"]


def newey_west_variance(values, lags: int) -> float:
    """Bartlett-kernel long-run variance of a series around its mean (divisor T)."""
    x = np.asarray(values, float)
    if isinstance(lags, bool) or not isinstance(lags, int) or lags < 0:
        raise ValueError("HAC 시차는 0 이상의 정수여야 합니다.")
    x = x - x.mean()
    n = len(x)
    variance = float(x @ x) / n
    for lag in range(1, min(lags, n - 1) + 1):
        weight = 1 - lag / (lags + 1)
        variance += 2 * weight * float(x[lag:] @ x[:-lag]) / n
    return variance


def diebold_mariano(differential, horizon: int) -> dict:
    """Two-sided DM test of E[d] = 0 with HLN correction; t(T-1) reference distribution."""
    d = np.asarray(differential, float)
    n = len(d)
    lags = horizon - 1
    result = {
        "months": n,
        "mean_loss_differential": float(d.mean()) if n else None,
        "hac_lags": lags,
        "statistic": None,
        "p_value": None,
        "reject_5pct": None,
    }
    correction = (n + 1 - 2 * horizon + horizon * (horizon - 1) / n) / n if n else 0.0
    variance = newey_west_variance(d, lags) / n if n > 1 else 0.0
    if n < 3 or correction <= 0:
        result["status"] = "insufficient_months"
        return result
    if not variance > 1e-18:
        result["status"] = "degenerate_variance"
        return result
    statistic = math.sqrt(correction) * float(d.mean()) / math.sqrt(variance)
    p_value = float(2 * stats.t.sf(abs(statistic), df=n - 1))
    result.update(
        {
            "statistic": statistic,
            "hln_factor": math.sqrt(correction),
            "p_value": p_value,
            "reject_5pct": p_value < 0.05,
            "status": "computed",
        }
    )
    return result


def clark_west(adjusted, horizon: int) -> dict:
    """One-sided CW test that the larger nested model has lower MSPE; N(0,1) reference.

    ``adjusted`` is the monthly mean of e_small^2 - (e_large^2 - (f_small - f_large)^2);
    a positive mean favors the larger model.
    """
    f = np.asarray(adjusted, float)
    n = len(f)
    result = {
        "months": n,
        "mean_adjusted_differential": float(f.mean()) if n else None,
        "hac_lags": horizon - 1,
        "statistic": None,
        "p_value": None,
        "reject_5pct": None,
    }
    variance = newey_west_variance(f, horizon - 1) / n if n > 1 else 0.0
    if n < 3:
        result["status"] = "insufficient_months"
        return result
    if not variance > 1e-18:
        result["status"] = "degenerate_variance"
        return result
    statistic = float(f.mean()) / math.sqrt(variance)
    p_value = float(stats.norm.sf(statistic))
    result.update(
        {
            "statistic": statistic,
            "p_value": p_value,
            "reject_5pct": p_value < 0.05,
            "status": "computed",
        }
    )
    return result


def _paired(model: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    model = model.astype({"gu_code": str, "month": str})
    reference = reference.astype({"gu_code": str, "month": str})
    if model.duplicated(_KEYS).any() or reference.duplicated(_KEYS).any():
        raise ValueError("구·월 키가 중복되었습니다.")
    paired = model.merge(reference, on=_KEYS, how="inner", suffixes=("_m", "_r"))
    if (
        len(paired) != len(model)
        or len(paired) != len(reference)
        or not np.allclose(paired.y_true_m, paired.y_true_r)
    ):
        raise ValueError("두 예측이 같은 구·월·정답 표본을 사용하지 않습니다.")
    return paired


def compare_forecasts(
    model: pd.DataFrame, reference: pd.DataFrame, *, horizon: int, nested: bool
) -> dict:
    """DM (squared and absolute loss) and, for nested pairs, CW on monthly district means.

    ``nested`` means the model's feature set contains the reference's (reference ⊂ model).
    """
    paired = _paired(model, reference)
    error_m = paired.y_pred_m - paired.y_true_m
    error_r = paired.y_pred_r - paired.y_true_r
    month = paired.month
    months = pd.PeriodIndex(sorted(month.unique()), freq="M")
    calendar = pd.period_range(months.min(), months.max(), freq="M")
    output = {
        "paired_rows": len(paired),
        "months": len(months),
        "missing_calendar_months": int(len(calendar) - len(months)),
        "mse": {"model": float((error_m**2).mean()), "reference": float((error_r**2).mean())},
        "mae": {
            "model": float(error_m.abs().mean()),
            "reference": float(error_r.abs().mean()),
        },
    }
    for loss, frame in (
        ("squared", error_m**2 - error_r**2),
        ("absolute", error_m.abs() - error_r.abs()),
    ):
        monthly = frame.groupby(month, sort=True).mean()
        output[f"dm_{loss}"] = diebold_mariano(monthly.to_numpy(), horizon)
    if nested:
        adjusted = error_r**2 - (error_m**2 - (paired.y_pred_r - paired.y_pred_m) ** 2)
        monthly = adjusted.groupby(month, sort=True).mean()
        output["cw_squared"] = clark_west(monthly.to_numpy(), horizon)
    return output


def pesaran_timmermann(predicted, actual) -> dict:
    """Hit rate of sign(predicted) vs sign(actual) (> 0 is up) and the one-sided PT test."""
    x = np.asarray(predicted, float) > 0
    y = np.asarray(actual, float) > 0
    n = len(x)
    if n == 0:
        raise ValueError("방향 비교 표본이 없습니다.")
    hit = float((x == y).mean())
    py, px = float(y.mean()), float(x.mean())
    expected = py * px + (1 - py) * (1 - px)
    var_hit = expected * (1 - expected) / n
    var_expected = (
        (2 * py - 1) ** 2 * px * (1 - px) / n
        + (2 * px - 1) ** 2 * py * (1 - py) / n
        + 4 * py * px * (1 - py) * (1 - px) / n**2
    )
    result = {
        "n": n,
        "hit_rate": hit,
        "always_up_hit_rate": py,
        "predicted_up_share": px,
        "expected_hit_rate_independent": expected,
        "pt_statistic": None,
        "pt_p_value": None,
    }
    denominator = var_hit - var_expected
    if not denominator > 1e-18:
        result["status"] = "undefined_constant_direction"
        return result
    statistic = (hit - expected) / math.sqrt(denominator)
    result.update(
        {
            "pt_statistic": float(statistic),
            "pt_p_value": float(stats.norm.sf(statistic)),
            "status": "computed",
        }
    )
    return result
