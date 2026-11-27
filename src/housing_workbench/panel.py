"""국토부 snapshot의 구×월 집계. 최초 신고 이력이 없는 회고 분석용이다."""

import hashlib
import json
import math
from pathlib import Path

import pandas as pd

from housing_workbench.artifacts import validate_panel
from housing_workbench.districts import DISTRICTS


def read_snapshots(paths: list[Path], expected_source: str) -> tuple[list[dict], list[dict]]:
    """One snapshot per source query prevents counting repeated downloads twice."""
    records, provenance = [], []
    seen = set()
    for path in paths:
        payload = json.loads(path.read_text())
        if not isinstance(payload, dict):
            raise ValueError(f"{path.name}: snapshot은 JSON 객체여야 합니다.")
        if payload.get("source") != expected_source or payload.get("is_demo") is not False:
            raise ValueError(f"{path.name}: 실제 {expected_source} snapshot 형식이 아닙니다.")
        query = payload.get("query")
        rows = payload.get("rows")
        if not isinstance(query, dict) or not isinstance(rows, list):
            raise ValueError(f"{path.name}: query/rows 형식을 확인하세요.")
        if payload.get("row_count") != len(rows) or any(not isinstance(r, dict) for r in rows):
            raise ValueError(f"{path.name}: 원본 행 수가 일치하지 않습니다.")
        identity_query = (
            {key: query.get(key) for key in ("gu_code", "contract_month")}
            if expected_source.startswith("molit-")
            else query
        )
        identity = json.dumps(identity_query, sort_keys=True)
        if identity in seen:
            raise ValueError(
                "같은 조회 조건의 snapshot이 둘 이상입니다. 사용할 한 파일을 선택하세요."
            )
        seen.add(identity)
        collected_at = payload.get("collected_at")
        if not isinstance(collected_at, str):
            raise ValueError(f"{path.name}: 수집 시각이 없습니다.")
        provenance.append(
            {
                "file": path.name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "query": query,
                "collected_at": collected_at,
                "rows": len(rows),
            }
        )
        for row in rows:
            records.append({**row, "_query": query})
    return records, provenance


def _number(row: dict, key: str) -> float:
    try:
        raw = row[key]
        if isinstance(raw, bool):
            raise ValueError
        result = float(str(raw).replace(",", "").strip())
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError(f"국토부 필드 {key}가 누락되었거나 숫자가 아닙니다.") from error
    if not math.isfinite(result):
        raise ValueError(f"국토부 필드 {key}는 유한한 값이어야 합니다.")
    return result


def _normalize(
    rows: list[dict], kind: str, min_area: float, max_area: float
) -> tuple[pd.DataFrame, dict]:
    accepted = []
    quality = {
        "input_rows": len(rows),
        "canceled": 0,
        "direct": 0,
        "trade_type_unknown": 0,
        "monthly_rent": 0,
        "outside_area": 0,
        "bldg_age_unavailable": 0,
    }
    for row in rows:
        query = row.get("_query", {})
        if kind == "sale":
            canceled = str(row.get("cdealType", "")).strip()
            if canceled not in ("", "N", "0", "O", "Y", "1"):
                raise ValueError("해제 여부 cdealType 값이 확인한 형식과 다릅니다.")
            if canceled in ("O", "Y", "1") or str(row.get("cdealDay", "")).strip():
                quality["canceled"] += 1
                continue
            trade_type = str(row.get("dealingGbn", "")).strip()
            if trade_type == "직거래":
                quality["direct"] += 1
                continue
            if trade_type not in ("", "중개거래"):
                raise ValueError("거래 구분 dealingGbn 값이 확인한 형식과 다릅니다.")
            quality["trade_type_unknown"] += int(not trade_type)
        area = _number(row, "excluUseAr")
        if area <= 0:
            raise ValueError("전용면적은 양수여야 합니다.")
        if not min_area <= area < max_area:
            quality["outside_area"] += 1
            continue
        year, month, day = (_number(row, key) for key in ("dealYear", "dealMonth", "dealDay"))
        if any(value % 1 for value in (year, month, day)):
            raise ValueError("계약일의 년·월·일은 정수여야 합니다.")
        try:
            contract = pd.Timestamp(year=int(year), month=int(month), day=int(day))
        except ValueError as error:
            raise ValueError("국토부 계약일이 유효하지 않습니다.") from error
        gu = str(row.get("sggCd", "")).strip()
        if gu not in DISTRICTS:
            raise ValueError("서울 구 코드 sggCd를 확인하세요.")
        if query:
            if query.get("gu_code") != gu or query.get("contract_month") != contract.strftime(
                "%Y%m"
            ):
                raise ValueError("원본 거래의 구·계약월이 snapshot 조회 조건과 다릅니다.")
        if kind == "rent":
            monthly_rent = _number(row, "monthlyRent")
            if monthly_rent < 0:
                raise ValueError("월세는 0 이상이어야 합니다.")
            if monthly_rent:
                quality["monthly_rent"] += 1
                continue
        amount = _number(row, "dealAmount" if kind == "sale" else "deposit")
        if amount <= 0:
            raise ValueError("거래금액/전세보증금은 양수여야 합니다.")
        age = float("nan")
        if kind == "sale":
            raw_year = row.get("buildYear")
            build_year = _number(row, "buildYear") if raw_year not in (None, "", "0") else 0
            if build_year % 1:
                raise ValueError("건축연도는 정수여야 합니다.")
            if 1800 <= build_year <= year:
                age = year - build_year
            else:
                # Pre-completion contracts can have a later completion year.
                # Keep the price observation, but never encode a negative age.
                quality["bldg_age_unavailable"] += 1
        accepted.append(
            {
                "gu_code": gu,
                "month": contract.strftime("%Y-%m"),
                "unit_price": amount / area,
                "bldg_age": age,
            }
        )
    quality["accepted_rows"] = len(accepted)
    return pd.DataFrame(accepted, columns=["gu_code", "month", "unit_price", "bldg_age"]), quality


def build_panel(
    sale_rows: list[dict],
    rent_rows: list[dict],
    rates: pd.DataFrame,
    *,
    gu_codes: list[str],
    start: str,
    end: str,
    min_area: float = 60,
    max_area: float = 85,
    min_trades: int = 5,
    sale_coverage: set[tuple[str, str]] | None = None,
    rent_coverage: set[tuple[str, str]] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Aggregate a fixed area cohort; never interpolate prices or unavailable rates.

    Rates use YYYY-MM/base_rate from the ECOS reader. Missing collection coverage
    stays unknown, while a successfully queried empty month is a zero count.
    """
    if not gu_codes or len(set(gu_codes)) != len(gu_codes) or not set(gu_codes) <= DISTRICTS.keys():
        raise ValueError("중복 없는 서울 구 코드 목록이 필요합니다.")
    if not (math.isfinite(min_area) and math.isfinite(max_area) and 0 < min_area < max_area):
        raise ValueError("전용면적 범위를 확인하세요.")
    if isinstance(min_trades, bool) or not isinstance(min_trades, int) or min_trades < 1:
        raise ValueError("최소 거래 수는 양의 정수여야 합니다.")
    try:
        months = pd.period_range(start, end, freq="M").astype(str).tolist()
    except (ValueError, TypeError) as error:
        raise ValueError("집계 시작·종료 월을 확인하세요.") from error
    if not months:
        raise ValueError("종료 월은 시작 월보다 빠를 수 없습니다.")
    sales, sale_quality = _normalize(sale_rows, "sale", min_area, max_area)
    rents, rent_quality = _normalize(rent_rows, "rent", min_area, max_area)
    grid = pd.MultiIndex.from_product([gu_codes, months], names=["gu_code", "month"])
    panel = grid.to_frame(index=False)

    for frame, count_col, price_col in [
        (sales, "trade_cnt", "price_per_m2"),
        (rents, "jeonse_cnt", "jeonse_per_m2"),
    ]:
        grouped = frame.groupby(["gu_code", "month"])
        summary = grouped.agg(
            **{count_col: ("unit_price", "size"), price_col: ("unit_price", "median")}
        ).reset_index()
        panel = panel.merge(summary, on=["gu_code", "month"], how="left", validate="one_to_one")
        coverage = sale_coverage if frame is sales else rent_coverage
        if coverage is not None:
            collected = pd.Series(
                [
                    (gu, month) in coverage
                    for gu, month in zip(panel.gu_code, panel.month, strict=True)
                ],
                index=panel.index,
            )
            panel.loc[collected & panel[count_col].isna(), count_col] = 0
            panel.loc[~collected, [count_col, price_col]] = float("nan")
            panel["sale_collected" if frame is sales else "rent_collected"] = collected
        panel.loc[panel[count_col].fillna(0) < min_trades, price_col] = float("nan")

    ages = sales.groupby(["gu_code", "month"]).bldg_age.mean().rename("bldg_age")
    panel = panel.join(ages, on=["gu_code", "month"])
    panel["gu"] = panel.gu_code.map(DISTRICTS)
    panel["jeonse_ratio"] = panel.jeonse_per_m2 / panel.price_per_m2
    panel["missing_price"] = panel.price_per_m2.isna()
    if not {"month", "base_rate"} <= set(rates.columns) or rates.month.duplicated().any():
        raise ValueError("금리 자료에 유일한 month와 base_rate가 필요합니다.")
    panel = panel.merge(
        rates[["month", "base_rate"]], on="month", how="left", validate="many_to_one"
    )
    panel = panel.sort_values(["gu_code", "month"]).reset_index(drop=True)
    price = panel.groupby("gu_code").price_per_m2
    for horizon in (6, 12):
        panel[f"ret_{horizon}m"] = 100 * (panel.price_per_m2 / price.shift(horizon) - 1)
    panel["rate_chg"] = panel.base_rate - panel.groupby("gu_code").base_rate.shift(12)
    # Forward labels stay in explicitly named target columns, never used as features here.
    for horizon in (6, 12, 24):
        panel[f"target_ret_{horizon}m"] = 100 * (price.shift(-horizon) / panel.price_per_m2 - 1)
    panel["news_tone"] = float("nan")
    panel["news_count"] = float("nan")
    quality = {
        "sale": sale_quality,
        "rent": rent_quality,
        "min_trades": min_trades,
        "area_m2": {"min_inclusive": min_area, "max_exclusive": max_area},
        "price_missing_months": int(panel.missing_price.sum()),
        "information_mode": "current-snapshot retrospective; not point-in-time",
        "note": "동일 면적대의 독립 거래 중위수 비율. 정정·신고 과거 이력은 복원하지 않음.",
    }
    return validate_panel(panel), quality
