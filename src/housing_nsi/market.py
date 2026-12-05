"""KB, MOLIT trade counts and the policy rate, read only from term_project (protocol §3, §13-10).

KB values never leave git-ignored ``data/``; this module only returns frames to the analysis.
"""

from __future__ import annotations

import pandas as pd

from housing_nsi import config
from housing_nsi.districts import DISTRICTS, ZONE_OF_GU

KB_MONTHLY = config.SOURCE / "data" / "processed" / "kb-v1" / "kb_monthly.csv"
KB_WEEKLY = config.SOURCE / "data" / "processed" / "kb-v1" / "kb_weekly.csv"
PANEL = config.SOURCE / "artifacts" / "seoul-full-news-v1-panel" / "district_month.csv"
PANEL_HISTORY = config.SOURCE / "artifacts" / "seoul-ext2011-v1-panel" / "district_month.csv"
SURVEYS = ("buyer_superiority", "price_outlook", "trade_activity")
SURVEY_NAMES = {"buyer_superiority": "매수우위", "price_outlook": "매매가격 전망",
                "trade_activity": "매매거래활발"}  # fmt: skip


def kb_monthly(path=KB_MONTHLY) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"gu_code": str, "month": str})


def seoul_monthly(kb: pd.DataFrame | None = None) -> pd.DataFrame:
    """Seoul-level KB series by month: apt price index and the three surveys."""
    kb = kb_monthly() if kb is None else kb
    seoul = kb.loc[kb.level.eq("seoul")].set_index("month").sort_index()
    return seoul[["apt_sale_index", *SURVEYS]]


def gu_monthly(kb: pd.DataFrame | None = None) -> pd.DataFrame:
    """Gu-month KB table: gu price index and jeonse ratio (gu values only), surveys by zone."""
    kb = kb_monthly() if kb is None else kb
    gu = kb.loc[kb.level.eq("gu"), ["month", "gu_code", "apt_sale_index", "apt_sale_jeonse_ratio"]]
    zone = kb.loc[kb.level.eq("권역"), ["month", "region", *SURVEYS]]
    out = gu.loc[gu.gu_code.isin(DISTRICTS)].copy()
    out["zone"] = out.gu_code.map(DISTRICTS).map(ZONE_OF_GU)
    out = out.merge(zone.rename(columns={"region": "zone"}), on=["month", "zone"], how="left")
    return out.sort_values(["gu_code", "month"]).reset_index(drop=True)


def trade_rate_panel(path=PANEL, history=PANEL_HISTORY) -> pd.DataFrame:
    """Gu-month MOLIT apartment sale counts and the policy rate (2011-01..2026-10)."""
    cols = ["gu_code", "month", "trade_cnt", "base_rate"]
    recent = pd.read_csv(path, dtype={"gu_code": str, "month": str}, usecols=cols)
    older = pd.read_csv(history, dtype={"gu_code": str, "month": str}, usecols=cols)
    older = older.loc[older.month < recent.month.min()]
    panel = pd.concat([older, recent], ignore_index=True).sort_values(["gu_code", "month"])
    if panel.duplicated(["gu_code", "month"]).any():
        raise ValueError("거래·금리 패널의 구·월 키가 중복되었습니다.")
    return panel.reset_index(drop=True)


def seoul_trade_rate(panel: pd.DataFrame | None = None) -> pd.DataFrame:
    panel = trade_rate_panel() if panel is None else panel
    grouped = panel.groupby("month")
    out = pd.DataFrame({"trade_cnt": grouped.trade_cnt.sum(), "base_rate": grouped.base_rate.first(),
                        "gu_rows": grouped.size()})  # fmt: skip
    if not (out.gu_rows == len(DISTRICTS)).all():
        raise ValueError("서울 거래량 합계에 빠진 구가 있습니다.")
    return out.drop(columns="gu_rows")


def kb_weekly_seoul(path=KB_WEEKLY) -> pd.DataFrame:
    weekly = pd.read_csv(path, dtype={"gu_code": str})
    weekly = weekly.loc[weekly.level.eq("seoul"), ["week", "buyer_superiority", "apt_sale_index"]]
    weekly["week"] = pd.to_datetime(weekly.week)
    return weekly.set_index("week").sort_index()
