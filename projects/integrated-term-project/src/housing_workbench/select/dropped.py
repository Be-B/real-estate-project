"""02b: district-months without a 24-month target, and rows left out of the 12b/12c samples (보충 10 item 4).

Universe: every district and origin month 2014-01..2024-10 of the frozen panel (the months whose
24-month-ahead price could exist). A target is missing when the price at t or at t+24 is missing.
12b additionally needs a jeonse price and ratio and a base rate; 12c (L = 1) also needs the jeonse
ratio at t-1. Counts by origin year and by rate regime (the project's ``proposal_s5.rate_regimes``:
sign of base rate(t) − base rate(t−6); hike, hold, cut). Nothing is imputed.
"""

from __future__ import annotations

import pandas as pd

from housing_workbench.proposal_run import config as frozen
from housing_workbench.proposal_s5 import REGIME_LOOKBACK, rate_regimes
from housing_workbench.validation import price_labels

START, END = "2014-01", frozen.TEST_END


def reasons(
    panel: pd.DataFrame, sample_12b: pd.DataFrame, sample_12c: pd.DataFrame, rates: pd.Series
) -> pd.DataFrame:
    labels = price_labels(panel.astype({"gu_code": str}), frozen.HORIZON, frozen.REPORTING_LAG)
    u = labels.loc[
        labels.month.between(START, END), ["gu_code", "month", "price_per_m2", "target"]
    ].copy()
    later = labels.set_index(["gu_code", "month"]).price_per_m2
    keys = pd.MultiIndex.from_arrays(
        [u.gu_code, (pd.PeriodIndex(u.month, freq="M") + frozen.HORIZON).astype(str)]
    )
    u["price_later_missing"] = later.reindex(keys).isna().to_numpy()
    u["price_now_missing"] = u.price_per_m2.isna()
    u["no_target"] = u.target.isna()
    key = lambda f: set(zip(f.gu_code.astype(str), f.month, strict=True))  # noqa: E731
    in12b, in12c = key(sample_12b), key(sample_12c)
    pairs = list(zip(u.gu_code, u.month, strict=True))
    u["in_12b"] = [p in in12b for p in pairs]
    u["in_12c_L1"] = [p in in12c for p in pairs]
    u["dropped_12b_other"] = ~u.no_target & ~u.in_12b  # target exists but jeonse/rate missing
    u["dropped_12c_lag"] = u.in_12b & ~u.in_12c_L1
    u["year"] = u.month.str[:4]
    u["rate_regime"] = u.month.map(rate_regimes(rates, sorted(u.month.unique())))
    return u


def count(u: pd.DataFrame, by: str) -> pd.DataFrame:
    return (
        u.groupby(by)
        .agg(
            district_months=("month", "size"),
            no_target=("no_target", "sum"),
            price_now_missing=("price_now_missing", "sum"),
            price_later_missing=("price_later_missing", "sum"),
            in_12b=("in_12b", "sum"),
            dropped_12b_other=("dropped_12b_other", "sum"),
            in_12c_L1=("in_12c_L1", "sum"),
            dropped_12c_lag=("dropped_12c_lag", "sum"),
        )  # fmt: skip
        .reset_index()
    )


def run(
    panel: pd.DataFrame, sample_12b: pd.DataFrame, sample_12c: pd.DataFrame, rates: pd.Series
) -> tuple[dict, dict]:
    u = reasons(panel, sample_12b, sample_12c, rates)
    by_year, by_regime = count(u, "year"), count(u, "rate_regime")
    totals = count(u.assign(all="all"), "all").drop(columns="all").iloc[0].to_dict()
    result = {
        "definitions": {
            "universe": f"동결 패널의 25개 구 × 원점 {START}~{END}",
            "no_target": "원점 가격 또는 24개월 뒤 가격이 없어(거래 5건 미만 등) 목표가 없는 구·월",
            "dropped_12b_other": "목표는 있으나 전세가·전세가율·기준금리가 없어 12b 전체 표본에서 빠진 구·월",
            "dropped_12c_lag": "12b 표본에 있으나 t−1 전세가율이 없어 12c L=1에서 빠진 구·월",
            "rate_regime": f"proposal_s5.rate_regimes: 기준금리(t) − 기준금리(t−{REGIME_LOOKBACK}) 부호(인상기·동결기·인하기). 2014년 초의 t−6은 2011년부터의 금리 자료로 채움",
            "imputation": "채우지 않음",
        },
        "totals": {k: int(v) for k, v in totals.items()},
        "by_year": by_year.to_dict("records"),
        "by_rate_regime": by_regime.to_dict("records"),
    }  # fmt: skip
    return result, {"dropped_by_year.csv": by_year, "dropped_by_rate_regime.csv": by_regime}
