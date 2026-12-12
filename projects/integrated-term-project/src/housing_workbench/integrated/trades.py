"""13: trade-level sale reader (보충 8). Same cancellation and direct-sale rules as ``panel._normalize``.

The panel builder keeps only 60-85 m2 and drops the complex keys, so this reader goes back to the
raw sale snapshots and keeps district code, dong, complex name, lot number, exclusive area, contract
month and price per m2. Trade rows are private: they are cached under git-ignored data/processed.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from housing_workbench.districts import DISTRICTS
from housing_workbench.history import _validate_snapshot
from housing_workbench.panel import _number, read_snapshots
from housing_workbench.proposal_run import config as frozen

HISTORY_DIR = frozen.ROOT / "data/raw/seoul-history-201101-202610"
RATES_PATH = frozen.ROOT / "data/raw/ecos-base-rate/201101-202610-20261127T233458318896Z.json"
CACHE = frozen.ROOT / "data/processed/integrated-v1/trades.parquet"
COLUMNS = ["gu_code", "umd", "apt", "jibun", "area", "area_key", "month", "unit_price"]


def normalize_trades(rows: list[dict]) -> tuple[pd.DataFrame, dict]:
    """Raw sale rows (with ``_query``) -> one row per accepted trade, plus counts.

    Cancelled (cdealType O/Y/1 or a cancellation day) and direct sales (직거래) are dropped with the
    same checks as ``panel._normalize``; no area filter is applied here.
    """
    accepted = []
    quality = {"input_rows": len(rows), "canceled": 0, "direct": 0, "trade_type_unknown": 0}
    for row in rows:
        query = row.get("_query", {})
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
        year, month, day = (_number(row, key) for key in ("dealYear", "dealMonth", "dealDay"))
        if any(value % 1 for value in (year, month, day)):
            raise ValueError("계약일의 년·월·일은 정수여야 합니다.")
        contract = pd.Timestamp(year=int(year), month=int(month), day=int(day))
        gu = str(row.get("sggCd", "")).strip()
        if gu not in DISTRICTS:
            raise ValueError("서울 구 코드 sggCd를 확인하세요.")
        if query and (
            query.get("gu_code") != gu or query.get("contract_month") != contract.strftime("%Y%m")
        ):
            raise ValueError("원본 거래의 구·계약월이 snapshot 조회 조건과 다릅니다.")
        amount = _number(row, "dealAmount")
        if amount <= 0:
            raise ValueError("거래금액은 양수여야 합니다.")
        accepted.append(
            {
                "gu_code": gu,
                "umd": str(row.get("umdNm", "")).strip(),
                "apt": str(row.get("aptNm", "")).strip(),
                "jibun": str(row.get("jibun", "")).strip(),
                "area": area,
                "area_key": round(area, 2),
                "month": contract.strftime("%Y-%m"),
                "unit_price": amount / area,
            }
        )
    quality["accepted_rows"] = len(accepted)
    return pd.DataFrame(accepted, columns=COLUMNS), quality


def read_trades(directory: Path = HISTORY_DIR) -> tuple[pd.DataFrame, dict]:
    """Every sale snapshot in ``directory`` (one district at a time), validated like the panel."""
    config = json.loads((directory / "dataset_config.json").read_text(encoding="utf-8"))
    months = pd.period_range(config["start"], config["end"], freq="M").strftime("%Y%m")
    frames, quality, missing = [], {}, []
    for gu in sorted(config["gu_codes"]):
        paths = []
        for month in months:
            path = directory / "sale" / gu / f"{month}.json"
            if not path.exists():
                missing.append(f"{gu}:{month}")
                continue
            _validate_snapshot(path, "sale", gu, month, config["sale_service"])
            paths.append(path)
        rows, _ = read_snapshots(paths, "molit-sale")
        frame, quality[gu] = normalize_trades(rows)
        frames.append(frame)
    if missing:
        raise ValueError(f"미수집 매매 구·월이 {len(missing)}개입니다.")
    trades = pd.concat(frames, ignore_index=True)
    return trades, {"by_district": quality, "months": [months[0], months[-1]]}


def summary(trades: pd.DataFrame, quality: dict) -> dict:
    """Aggregates only (no complex names)."""

    def total(key: str) -> int:
        return int(sum(q[key] for q in quality["by_district"].values()))

    in_band = trades.area.ge(60) & trades.area.lt(85)
    return {
        "source": "국토교통부 아파트 매매 실거래(상세) 구 × 계약월 스냅숏, data/raw/seoul-history-201101-202610",
        "months": quality["months"],
        "input_rows": total("input_rows"),
        "canceled": total("canceled"),
        "direct": total("direct"),
        "trade_type_unknown": total("trade_type_unknown"),
        "accepted_rows": total("accepted_rows"),
        "accepted_60_85m2": int(in_band.sum()),
        "districts": int(trades.gu_code.nunique()),
        "complex_area_keys": int(trades.groupby(["gu_code", "umd", "apt", "area_key"]).ngroups),
        "complex_area_jibun_keys": int(
            trades.groupby(["gu_code", "umd", "apt", "jibun", "area_key"]).ngroups
        ),
        "rows_missing_complex_name": int(trades.apt.eq("").sum()),
        "rules": "해제(cdealType O/Y/1 또는 해제일 있음)·직거래 제외는 기존 패널(panel._normalize)과 같습니다. 면적 제한 없음. 면적당 가격 = 거래금액(만원) / 전용면적(㎡).",
        "cache": str(CACHE.relative_to(frozen.ROOT)) + " (git 제외, 비공개)",
    }


def by_year(trades: pd.DataFrame) -> pd.DataFrame:
    year = trades.month.str[:4]
    in_band = trades.area.ge(60) & trades.area.lt(85)
    return (
        pd.DataFrame({"year": year, "in_band": in_band})
        .groupby("year")
        .agg(trades=("in_band", "size"), trades_60_85m2=("in_band", "sum"))
        .reset_index()
    )
