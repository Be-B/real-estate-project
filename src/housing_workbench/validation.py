"""월 단위 라벨과 학습/시험 분리. 패널 행 수를 개월 수로 취급하지 않는다."""

import numpy as np
import pandas as pd

from housing_workbench.artifacts import validate_panel

TARGETS = ("price", "trade", "jeonse")


def price_labels(
    panel: pd.DataFrame, horizon: int = 24, reporting_lag: int = 1, target: str = "price"
) -> pd.DataFrame:
    """Labels at origin month m from values at m + horizon; features use months <= m.

    ``target`` "price" (default) is the % change of price_per_m2. The exploratory
    alternatives (protocol appendix I) are "trade", 100 x log change of trade_cnt (missing
    when either count is not positive), and "jeonse", the % change of jeonse_per_m2.
    ``past_return`` is the same quantity over the preceding ``horizon`` months.
    """
    if horizon not in (1, 3, 6, 12, 24):
        raise ValueError("예측 기간은 1, 3, 6, 12, 24개월이어야 합니다.")
    if target not in TARGETS:
        raise ValueError("목표는 price, trade, jeonse 중 하나여야 합니다.")
    if isinstance(reporting_lag, bool) or not isinstance(reporting_lag, int) or reporting_lag < 0:
        raise ValueError("공표 지연은 0 이상의 정수 개월이어야 합니다.")
    frame = validate_panel(panel)
    periods = pd.PeriodIndex(frame.month, freq="M")
    prices = frame.set_index(["gu_code", "month"]).price_per_m2

    def lookup(offset: int) -> pd.Series:
        index = pd.MultiIndex.from_arrays([frame.gu_code, (periods + offset).astype(str)])
        return pd.Series(prices.reindex(index).to_numpy(), index=frame.index)

    if target == "price":
        frame["target"] = 100 * (lookup(horizon) / frame.price_per_m2 - 1)
        frame["past_return"] = 100 * (frame.price_per_m2 / lookup(-horizon) - 1)
    else:
        column = "trade_cnt" if target == "trade" else "jeonse_per_m2"
        if column not in frame:
            raise ValueError(f"{target} 목표에는 {column} 열이 필요합니다.")
        values = frame.set_index(["gu_code", "month"])[column].astype(float)
        current = frame[column].astype(float)

        def shifted(offset: int) -> pd.Series:
            index = pd.MultiIndex.from_arrays([frame.gu_code, (periods + offset).astype(str)])
            return pd.Series(values.reindex(index).to_numpy(), index=frame.index)

        def change(later: pd.Series, earlier: pd.Series) -> pd.Series:
            if target == "jeonse":
                return 100 * (later / earlier - 1)
            positive = later.gt(0) & earlier.gt(0)
            return (100 * np.log(later.where(positive) / earlier.where(positive))).astype(float)

        frame["target"] = change(shifted(horizon), current)
        frame["past_return"] = change(current, shifted(-horizon))
    for lag in (6, 12):
        frame[f"ret_{lag}m"] = 100 * (frame.price_per_m2 / lookup(-lag) - 1)
    rates = frame.set_index(["gu_code", "month"]).base_rate
    rate_index = pd.MultiIndex.from_arrays([frame.gu_code, (periods - 12).astype(str)])
    frame["rate_chg"] = frame.base_rate - rates.reindex(rate_index).to_numpy()
    frame["label_month"] = (periods + horizon).astype(str)
    frame["label_available_month"] = (periods + horizon + reporting_lag).astype(str)
    return frame


def holdout_masks(
    frame: pd.DataFrame, test_start: str, test_end: str, *, as_of_month: str | None = None
) -> tuple[pd.Series, pd.Series]:
    try:
        start, end = str(pd.Period(test_start, freq="M")), str(pd.Period(test_end, freq="M"))
    except (ValueError, TypeError) as error:
        raise ValueError("시험 시작·종료 월이 유효하지 않습니다.") from error
    if start > end:
        raise ValueError("시험 종료 월은 시작 월보다 빠를 수 없습니다.")
    as_of = str(pd.Period(as_of_month or frame.month.max(), freq="M"))
    known_target = frame.target.notna()
    mature = frame.label_available_month.le(as_of)
    train = (frame.month < start) & (frame.label_available_month < start) & known_target & mature
    test = frame.month.between(start, end) & known_target & frame.past_return.notna() & mature
    if frame.loc[train, "month"].nunique() < 24:
        raise ValueError(
            "purge와 공표 지연 후 학습 월이 24개 미만입니다. 더 긴 원본 기간이 필요합니다."
        )
    if frame.loc[test, "month"].nunique() < 2:
        raise ValueError("과거 수익률과 성숙 라벨을 갖춘 시험 월이 2개 미만입니다.")
    return train, test


def expanding_window_plan(
    panel: pd.DataFrame,
    *,
    reserved_test_start: str,
    as_of_month: str,
    horizon: int = 24,
    reporting_lag: int = 1,
    requested_folds: int = 5,
    validation_months: int = 6,
) -> dict:
    """Plan disjoint origin windows whose labels mature before the reserved test."""
    for name, value, lower, upper in (
        ("검증 횟수", requested_folds, 2, 20),
        ("검증 구간 개월 수", validation_months, 2, 24),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or not lower <= value <= upper:
            raise ValueError(f"{name}는 {lower}~{upper}의 정수여야 합니다.")
    try:
        reserved = pd.Period(reserved_test_start, freq="M")
        as_of = pd.Period(as_of_month, freq="M")
    except (ValueError, TypeError) as error:
        raise ValueError("시험 시작·자료 기준 월이 유효하지 않습니다.") from error
    frame = price_labels(panel, horizon, reporting_lag)
    cutoff = min(reserved - 1, as_of)
    latest = min(pd.Period(frame.month.max(), freq="M"), cutoff - horizon - reporting_lag)
    folds, skipped = [], []
    for position in range(requested_folds):
        end = latest - (requested_folds - position - 1) * validation_months
        start = end - validation_months + 1
        window = {"fold": position + 1, "start": str(start), "end": str(end)}
        try:
            train, test = holdout_masks(frame, str(start), str(end), as_of_month=str(cutoff))
        except ValueError as error:
            skipped.append({**window, "reason": str(error)})
            continue
        folds.append(
            {
                **window,
                "n_train": int(train.sum()),
                "n_test": int(test.sum()),
                "train_months": int(frame.loc[train, "month"].nunique()),
                "test_months": int(frame.loc[test, "month"].nunique()),
            }
        )
    if len(folds) < 2:
        raise ValueError(
            "purge·라벨 성숙도·최소 학습 기간을 만족하는 반복 검증 구간이 2개 미만입니다."
        )
    return {
        "reserved_test_start": str(reserved),
        "label_cutoff": str(cutoff),
        "horizon_months": horizon,
        "reporting_lag_months_assumed": reporting_lag,
        "requested_folds": requested_folds,
        "eligible_folds": len(folds),
        "validation_months": validation_months,
        "folds": folds,
        "skipped_folds": skipped,
    }
