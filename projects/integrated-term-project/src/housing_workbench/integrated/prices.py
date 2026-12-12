"""14: two price measures (보충 8).

(가) District median: per district and month, the median price per m2 of trades in 60-85 m2 (the
existing panel's band and its 5-trade minimum; all areas as a check).
(나) Matched pairs: key = (district code, dong, complex, exclusive area to 2 decimals). Median price
per key and month; a key traded in both t and t+k is one pair. A district's value is the median of
its pair changes, used only with 5 or more pairs. Seoul = mean over districts. Adding the lot
number to the key is a sensitivity. The two measures are compared on cells where both exist.
Reference code of the direction and event-study analysis: ``16_matched_prices.py`` (``paired_targets``), ``65_matched_event_study_2020.py``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from housing_workbench.districts import DISTRICTS
from housing_workbench.integrated.c_events import BLOCK, KS, SEED, blocks

KEYS = ["gu_code", "umd", "apt", "area_key"]
KEYS_JIBUN = ["gu_code", "umd", "apt", "jibun", "area_key"]
BAND = (60.0, 85.0)
MIN_TRADES = 5
MIN_PAIRS = 5
WINDOWS = {"2020": "2020-01", "2014": "2014-01"}
GUS = sorted(DISTRICTS)


def district_median(
    trades: pd.DataFrame, band: tuple[float, float] | None = BAND, min_trades: int = MIN_TRADES
) -> pd.DataFrame:
    """Months (PeriodIndex, full calendar) x 25 districts; NaN when fewer than ``min_trades``."""
    rows = trades if band is None else trades[trades.area.ge(band[0]) & trades.area.lt(band[1])]
    g = rows.groupby(["month", "gu_code"]).unit_price.agg(["median", "size"])
    price = g["median"].where(g["size"] >= min_trades).unstack()
    price.index = pd.PeriodIndex(price.index, freq="M")
    months = pd.period_range(trades.month.min(), trades.month.max(), freq="M")
    return price.reindex(index=months, columns=GUS)


def trade_counts(trades: pd.DataFrame, band: tuple[float, float] = BAND) -> pd.DataFrame:
    rows = trades[trades.area.ge(band[0]) & trades.area.lt(band[1])]
    counts = rows.groupby(["month", "gu_code"]).size().unstack()
    counts.index = pd.PeriodIndex(counts.index, freq="M")
    return counts


def cell_medians(trades: pd.DataFrame, keys: list[str] = KEYS) -> pd.DataFrame:
    """Median price per m2 for each key and contract month (``ym`` as Period)."""
    m = trades.groupby([*keys, "month"], as_index=False).unit_price.median()
    m["ym"] = pd.PeriodIndex(m.pop("month"), freq="M")
    return m


def district_change(price: pd.DataFrame, origins: pd.PeriodIndex, k: int) -> pd.DataFrame:
    """100 x (P[t+k] / P[t] - 1) per district (the reference's ``cumulative`` before averaging)."""
    now = price.reindex(origins).to_numpy()
    later = price.reindex(origins + k).to_numpy()
    with np.errstate(all="ignore"):
        return pd.DataFrame(100 * (later / now - 1), index=origins, columns=price.columns)


def matched_change(
    cells: pd.DataFrame,
    origins: pd.PeriodIndex,
    k: int,
    keys: list[str] = KEYS,
    min_pairs: int = MIN_PAIRS,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """District median of pair changes t -> t+k (NaN below ``min_pairs``) and the pair counts."""
    now = cells[cells.ym.isin(origins)]
    later = cells[cells.ym.isin(origins + k)].copy()
    later["ym"] = later.ym - k
    pairs = now.merge(later, on=[*keys, "ym"], suffixes=("", "_f"), validate="one_to_one")
    pairs["r"] = 100 * (pairs.unit_price_f / pairs.unit_price - 1)
    g = pairs.groupby(["ym", "gu_code"]).r.agg(["median", "size"])
    med = g["median"].where(g["size"] >= min_pairs).unstack().reindex(index=origins, columns=GUS)
    n = g["size"].unstack().reindex(index=origins, columns=GUS).fillna(0).astype(int)
    return med, n


def seoul(wide: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Mean over districts with a value, and how many districts were used, per origin month."""
    a = wide.to_numpy(dtype=float)
    with np.errstate(all="ignore"):
        return np.nanmean(a, axis=1), np.isfinite(a).sum(1)


def origins_for(start: str, last: pd.Period) -> pd.PeriodIndex:
    """Origin months from ``start`` to the last price month minus 12 (보충 8, step 16)."""
    return pd.period_range(start, last - 12, freq="M")


def measures(
    price: pd.DataFrame, cells: pd.DataFrame, origins: pd.PeriodIndex, k: int
) -> dict[str, pd.DataFrame]:
    """A = district median (all its cells); B, C = district median and matched on common cells."""
    a = district_change(price, origins, k)
    c_any, n = matched_change(cells, origins, k)
    common = a.notna() & c_any.notna()
    return {"A": a, "B": a.where(common), "C": c_any.where(common), "C_any": c_any, "pairs": n}


def compare_row(window: str, k: int, m: dict, extra: dict) -> tuple[dict, pd.DataFrame]:
    """Seoul-level comparison of B and C on common cells, plus coverage and sensitivity numbers."""
    common = m["B"].notna()
    b, nb = seoul(m["B"])
    c, _ = seoul(m["C"])
    a, _ = seoul(m["A"])
    diff = c - b
    valid = np.isfinite(diff)
    idx = blocks(len(diff), BLOCK, np.random.default_rng(SEED))
    with np.errstate(all="ignore"):
        rep = np.nanmean(diff[idx], axis=1)
    lo, hi = (np.nanquantile(rep, [0.025, 0.975]) if valid.any() else (np.nan, np.nan))  # fmt: skip
    cb, cc = m["B"].to_numpy()[common.to_numpy()], m["C"].to_numpy()[common.to_numpy()]
    row = {
        "window": window,
        "k": k,
        "origins": len(m["A"]),
        "possible_cells": int(m["A"].size),
        "district_median_cells": int(m["A"].notna().to_numpy().sum()),
        "matched_cells_5plus": int(m["C_any"].notna().to_numpy().sum()),
        "common_cells": int(common.to_numpy().sum()),
        "pairs_in_common_cells": int(m["pairs"].where(common).sum().sum()),
        "months_with_value": int(valid.sum()),
        "min_districts": int(nb[valid].min()) if valid.any() else 0,
        "max_districts": int(nb.max()),
        "seoul_A_all_cells": float(np.nanmean(a)),
        "seoul_B_common": float(np.nanmean(b)),
        "seoul_C_common": float(np.nanmean(c)),
        "diff_C_minus_B": float(np.nanmean(diff)) if valid.any() else float("nan"),
        "diff_lo_ref": float(lo),
        "diff_hi_ref": float(hi),
        "cell_sign_agreement": float(np.mean(np.sign(cb) == np.sign(cc)))
        if len(cb)
        else float("nan"),
        "cell_median_abs_diff": float(np.median(np.abs(cc - cb))) if len(cb) else float("nan"),
        **extra,
    }
    monthly = pd.DataFrame(
        {
            "window": window,
            "k": k,
            "month": m["A"].index.astype(str),
            "A": a,
            "B": b,
            "C": c,
            "districts_common": nb,
        }  # fmt: skip
    )
    return row, monthly


def sensitivity(price_all: pd.DataFrame, cells_jibun: pd.DataFrame, m: dict, origins, k) -> dict:
    """All-area district median (check) and the lot-number key (sensitivity), Seoul level."""
    a_all = district_change(price_all, origins, k)
    both = a_all.notna() & m["A"].notna()
    cj, _ = matched_change(cells_jibun, origins, k, keys=KEYS_JIBUN)
    common_j = m["A"].notna() & cj.notna()
    bj, _ = seoul(m["A"].where(common_j))
    cjs, _ = seoul(cj.where(common_j))
    aa, _ = seoul(a_all.where(both))
    a60, _ = seoul(m["A"].where(both))
    return {
        "jibun_common_cells": int(common_j.to_numpy().sum()),
        "jibun_diff_C_minus_B": float(np.nanmean(cjs - bj)) if np.isfinite(cjs - bj).any() else float("nan"),
        "all_area_cells": int(a_all.notna().to_numpy().sum()),
        "all_area_minus_60_85": float(np.nanmean(aa - a60)) if np.isfinite(aa - a60).any() else float("nan"),
    }  # fmt: skip


def panel_check(price: pd.DataFrame, counts: pd.DataFrame, panel: pd.DataFrame) -> dict:
    """The 60-85 m2 district median must equal the frozen panel's price_per_m2 (same months)."""
    ref = panel.pivot(index="month", columns="gu_code", values="price_per_m2")
    ref.index = pd.PeriodIndex(ref.index, freq="M")
    ref = ref.reindex(columns=GUS)
    mine = price.reindex(ref.index)
    cnt = panel.pivot(index="month", columns="gu_code", values="trade_cnt")
    cnt.index = pd.PeriodIndex(cnt.index, freq="M")
    mine_cnt = counts.reindex(index=cnt.index, columns=cnt.columns).fillna(0)
    same_mask = bool((mine.notna() == ref.notna()).to_numpy().all())
    diff = np.abs(mine.to_numpy() - ref.to_numpy())
    max_diff = float(np.nanmax(diff)) if np.isfinite(diff).any() else 0.0
    count_diff = float(np.nanmax(np.abs(mine_cnt.to_numpy() - cnt.to_numpy())))
    return {
        "months": [str(ref.index.min()), str(ref.index.max())],
        "same_missing_pattern": same_mask,
        "max_abs_price_difference": max_diff,
        "max_abs_trade_count_difference": count_diff,
        "identical": bool(same_mask and max_diff < 1e-9 and count_diff == 0),
    }


def run(trades: pd.DataFrame, panel: pd.DataFrame) -> tuple[dict, dict, dict]:
    """Returns (result, files, state); ``state`` holds the Seoul series and origins step 16 needs."""
    price = district_median(trades)
    price_all = district_median(trades, band=None)
    cells = cell_medians(trades)
    cells_jibun = cell_medians(trades, KEYS_JIBUN)
    last = price.index.max()
    rows, monthly, series, windows = [], [], {}, {}
    for window, start in WINDOWS.items():
        origins = windows[window] = origins_for(start, last)
        for k in KS:
            m = measures(price, cells, origins, k)
            extra = sensitivity(price_all, cells_jibun, m, origins, k)
            row, month_frame = compare_row(window, k, m, extra)
            rows.append(row)
            monthly.append(month_frame)
            for name in ("A", "B", "C"):
                series[(window, name, k)] = seoul(m[name])[0]
    table = pd.DataFrame(rows)
    k4 = table[table.k.eq(4)].set_index("window")
    result = {
        "definitions": {
            "district_median": "구·월별 면적당 가격(만원/㎡) 중위값, 전용 60 이상 85 미만, 거래 5건 미만이면 결측(기존 패널과 같음). 점검: 전 면적",
            "matched_pairs": "키 = (구 코드, 동 이름, 단지 이름, 전용면적 소수 둘째 자리). 키·월 중위 가격, t와 t+k 모두 거래된 키 = 짝, 구 값 = 짝 변동률 중위값(짝 5개 이상), 서울 = 구 평균. 면적 제한 없음",
            "A": "구 중위가, 그 가격이 있는 모든 구·월",
            "B": "구 중위가, 짝 값도 있는 구·월(공통 칸)만",
            "C": "같은 단지·면적 짝, 공통 칸만",
            "diff_C_minus_B": "공통 칸에서 서울 평균(월별 구 평균)의 C − B를 기준월에 걸쳐 평균",
            "diff_ci_ref": "참고: 월별 C − B의 12개월 순환 블록 부트스트랩 4,000회(seed 42) 95% 구간(계획에 판정 규칙이 없어 판정은 하지 않음)",
            "jibun": "민감도: 키에 지번 추가",
            "last_price_month": str(last),
        },
        "panel_check": panel_check(price, trade_counts(trades), panel),
        "k4": {w: k4.loc[w].to_dict() for w in k4.index},
        "by_k": rows,
    }
    files = {
        "comparison_by_k.csv": table,
        "seoul_monthly.csv": pd.concat(monthly, ignore_index=True),
    }
    return result, files, {"series": series, "origins": windows, "price": price}
