"""서울 월별 가격·거래 수의 STL 추세·계절 분해 (부록 C-5, 서술 목적의 탐색적 분석).

예측 피처로 쓰지 않는다. 서울 월 가격은 구별 면적당 가격의 중앙값, 거래 수는 구별 합계다.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.artifacts import validate_panel

PERIOD = 12


def seoul_monthly(panel: pd.DataFrame) -> pd.DataFrame:
    """Seoul-wide month series: median district price per m2 and total accepted trades."""
    frame = validate_panel(panel)
    monthly = frame.groupby("month").agg(
        price_median=("price_per_m2", "median"),
        price_districts=("price_per_m2", "count"),
        trade_cnt=("trade_cnt", lambda values: values.sum(min_count=1)),
    )
    months = pd.period_range(monthly.index.min(), monthly.index.max(), freq="M").astype(str)
    if len(months) != len(monthly):
        raise ValueError("서울 월 계열에 빠진 달이 있습니다. STL은 연속 월이 필요합니다.")
    if monthly[["price_median", "trade_cnt"]].isna().any().any():
        raise ValueError("서울 월 가격 또는 거래 수에 결측 달이 있습니다.")
    return monthly.reset_index()


def stl_strength(series: pd.Series, *, period: int = PERIOD) -> dict:
    """Robust STL with Hyndman's trend/seasonal strength and per-calendar-month seasonality."""
    try:
        from statsmodels.tsa.seasonal import STL
    except ImportError as error:
        raise ValueError("분해 환경이 없습니다. uv sync --extra analysis를 실행하세요.") from error
    if len(series) < 2 * period + 1:
        raise ValueError("STL에는 최소 2주기보다 긴 월 계열이 필요합니다.")
    values = pd.Series(
        series.to_numpy(dtype=float),
        index=pd.PeriodIndex(series.index, freq="M").to_timestamp(),
    )
    result = STL(values, period=period, robust=True).fit()
    trend, seasonal, resid = result.trend, result.seasonal, result.resid
    var_r = float(np.var(resid, ddof=1))

    def strength(component: pd.Series) -> float:
        return float(max(0.0, 1 - var_r / float(np.var(component + resid, ddof=1))))

    by_month = (
        pd.DataFrame({"calendar_month": values.index.month, "seasonal": seasonal.to_numpy()})
        .groupby("calendar_month")
        .seasonal.mean()
    )
    return {
        "method": f"statsmodels STL(period={period}, robust=True)",
        "months": len(values),
        "start": str(series.index[0]),
        "end": str(series.index[-1]),
        "trend_strength": strength(trend),
        "seasonal_strength": strength(seasonal),
        "seasonal_by_calendar_month": [
            {"calendar_month": int(month), "seasonal_mean": float(value)}
            for month, value in by_month.items()
        ],
        "residual_std": float(np.sqrt(var_r)),
    }


def calendar_month_test(change: pd.Series) -> dict:
    """Kruskal-Wallis test of month-on-month change grouped by calendar month (1..12)."""
    try:
        from scipy.stats import kruskal
    except ImportError as error:
        raise ValueError("검정 환경이 없습니다. uv sync --extra analysis를 실행하세요.") from error
    change = change.dropna()
    calendar = pd.PeriodIndex(change.index, freq="M").month
    groups = {month: change[calendar == month] for month in range(1, 13)}
    if any(len(group) < 2 for group in groups.values()):
        raise ValueError("Kruskal–Wallis 검정에는 각 달마다 최소 2개 관측이 필요합니다.")
    statistic, p_value = kruskal(*groups.values())
    return {
        "test": "Kruskal–Wallis (scipy.stats.kruskal), groups = calendar month 1..12",
        "h_statistic": float(statistic),
        "p_value": float(p_value),
        "n": int(len(change)),
        "by_calendar_month": [
            {
                "calendar_month": month,
                "n": int(len(group)),
                "median": float(group.median()),
                "mean": float(group.mean()),
            }
            for month, group in groups.items()
        ],
    }


def seasonality_report(panel: pd.DataFrame) -> dict:
    monthly = seoul_monthly(panel).set_index("month")
    price, trades = monthly.price_median, monthly.trade_cnt
    if (trades <= 0).any():
        raise ValueError("로그 변환을 위해 서울 월 거래 수는 양수여야 합니다.")
    log_trades = np.log(trades)
    price_stl = stl_strength(price)
    mean_price = float(price.mean())
    for row in price_stl["seasonal_by_calendar_month"]:
        row["seasonal_pct_of_mean_price"] = 100 * row["seasonal_mean"] / mean_price
    trade_stl = stl_strength(log_trades)
    for row in trade_stl["seasonal_by_calendar_month"]:
        row["seasonal_pct_approx"] = 100 * (np.exp(row["seasonal_mean"]) - 1)
    return {
        "status": "exploratory",
        "protocol": "docs/improvement-protocol.md 부록 C-5",
        "purpose": "서술 목적; 예측 피처로 쓰지 않음",
        "series": {
            "start": str(monthly.index[0]),
            "end": str(monthly.index[-1]),
            "months": len(monthly),
            "price_definition": "월별 25개 구 면적당 가격(만원/㎡)의 중앙값 (가격 결측 구 제외)",
            "price_min_districts": int(monthly.price_districts.min()),
            "trade_definition": "월별 25개 구 거래 수 합계 (패널 집계 규칙 적용 후 거래)",
        },
        "price_stl": {**price_stl, "scale": "level (만원/㎡)"},
        "trade_stl": {**trade_stl, "scale": "natural log of Seoul monthly trade count"},
        "price_change_by_calendar_month": {
            **calendar_month_test(100 * price.pct_change()),
            "measure": "서울 월 가격 전월 대비 변동률 (%)",
        },
        "trade_change_by_calendar_month": {
            **calendar_month_test(log_trades.diff()),
            "measure": "서울 월 거래 수 로그 차분 (전월 대비)",
            "note": "보조 검정 (사전 설정은 가격 변동률만 명시)",
        },
        "limitations": [
            "시험 기간(2022-01 이후)을 이미 본 뒤의 탐색적·서술 분석입니다.",
            "거래 수는 면적 60~85㎡ 등 패널 집계 규칙을 통과한 거래만 셉니다.",
            "최근 월 거래 수는 신고 기한(계약 후 30일) 때문에 덜 집계됐을 수 있습니다.",
            "월별 Kruskal–Wallis는 자기상관을 무시하므로 p값은 참고용입니다.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--panel",
        type=Path,
        default=Path("artifacts/seoul-ext2011-v1-panel/district_month.csv"),
    )
    parser.add_argument(
        "--output", type=Path, default=Path("artifacts/seoul-eda-extras-v1/seasonality.json")
    )
    args = parser.parse_args(argv)
    report = seasonality_report(pd.read_csv(args.panel, dtype={"gu_code": str}))
    report["panel"] = str(args.panel)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1, allow_nan=False) + "\n")
    print(
        f"STL 저장: {args.output} | 가격 추세 강도 {report['price_stl']['trend_strength']:.3f}, "
        f"계절 강도 {report['price_stl']['seasonal_strength']:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
