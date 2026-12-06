"""Resumable Seoul history collection and district-at-a-time panel assembly."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from housing_workbench.districts import DISTRICTS
from housing_workbench.ingestion import SourceError, fetch_molit
from housing_workbench.panel import build_panel, read_snapshots
from housing_workbench.sources import load_credentials

_MONTH = re.compile(r"\d{6}")
_SOURCES = {"sale": "molit-sale", "rent": "molit-rent"}
_THROTTLE_SECONDS = 0.05
Progress = Callable[[int, int, int, int], None]


def _month_range(start: str, end: str) -> list[str]:
    for name, value in (("start", start), ("end", end)):
        if not isinstance(value, str) or not _MONTH.fullmatch(value):
            raise ValueError(f"{name}는 YYYYMM 형식이어야 합니다.")
        if not 1 <= int(value[4:]) <= 12:
            raise ValueError(f"{name}의 월이 유효하지 않습니다.")
    if start > end:
        raise ValueError("start는 end보다 늦을 수 없습니다.")
    return [period.strftime("%Y%m") for period in pd.period_range(start, end, freq="M")]


def _validate_gu_codes(gu_codes: list[str]) -> list[str]:
    if (
        not isinstance(gu_codes, list)
        or not gu_codes
        or len(set(gu_codes)) != len(gu_codes)
        or not set(gu_codes) <= set(DISTRICTS)
    ):
        raise ValueError("중복 없는 서울 구 코드 목록이 필요합니다.")
    return sorted(gu_codes)


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def _read_json_object(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"{path.name}: JSON 파일을 읽을 수 없습니다.") from error
    if not isinstance(payload, dict):
        raise ValueError(f"{path.name}: JSON 객체여야 합니다.")
    return payload


def _expected_query(kind: str, gu_code: str, month: str, sale_service: str) -> dict[str, str]:
    query = {"gu_code": gu_code, "contract_month": month}
    if kind == "sale":
        query["sale_service"] = sale_service
    return query


def _validate_snapshot(
    path: Path, kind: str, gu_code: str, month: str, sale_service: str
) -> dict[str, Any]:
    payload = _read_json_object(path)
    rows = payload.get("rows")
    if (
        payload.get("source") != _SOURCES[kind]
        or payload.get("is_demo") is not False
        or payload.get("query") != _expected_query(kind, gu_code, month, sale_service)
        or not isinstance(payload.get("collected_at"), str)
        or not isinstance(rows, list)
        or any(not isinstance(row, dict) for row in rows)
        or payload.get("row_count") != len(rows)
    ):
        raise ValueError(f"{path.name}: 조회 조건과 일치하는 실제 snapshot이 아닙니다.")
    return payload


def _safe_failure(error: BaseException) -> str:
    if isinstance(error, SourceError):
        return str(error)
    return "예상하지 못한 수집 오류입니다."


def collect_history(
    directory: Path,
    *,
    gu_codes: list[str],
    start: str,
    end: str,
    sale_service: str = "detailed",
    workers: int = 3,
    progress: Progress | None = None,
) -> dict[str, Any]:
    """Collect sale/rent snapshots by district and month, safely resuming cached jobs.

    The progress callback receives ``completed, total, cached, errors``. It is
    called every 25 completed jobs and once after the final job.
    """

    target = Path(directory)
    codes = _validate_gu_codes(gu_codes)
    months = _month_range(start, end)
    if sale_service not in {"basic", "detailed"}:
        raise ValueError("sale_service는 basic 또는 detailed여야 합니다.")
    if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= 4:
        raise ValueError("workers는 1..4 범위의 정수여야 합니다.")
    if progress is not None and not callable(progress):
        raise ValueError("progress는 호출 가능한 함수여야 합니다.")

    config = {
        "gu_codes": codes,
        "start": start,
        "end": end,
        "sale_service": sale_service,
    }
    config_path = target / "dataset_config.json"
    if config_path.exists():
        if _read_json_object(config_path) != config:
            raise ValueError("기존 dataset_config.json과 수집 범위가 다릅니다.")
    else:
        _atomic_json(config_path, config)

    load_credentials()
    service_key = os.environ.get("DATA_GO_KR_SERVICE_KEY", "")
    jobs = [(kind, gu_code, month) for gu_code in codes for month in months for kind in _SOURCES]

    def run_job(kind: str, gu_code: str, month: str) -> dict[str, Any]:
        path = target / kind / gu_code / f"{month}.json"
        job_id = f"{kind}:{gu_code}:{month}"
        if path.exists():
            _validate_snapshot(path, kind, gu_code, month, sale_service)
            return {"status": "cached", "job": job_id, "rows": 0}
        time.sleep(_THROTTLE_SECONDS)
        try:
            rows = fetch_molit(
                kind,
                gu_code,
                month,
                service_key,
                sale_service=sale_service,
            )
            payload = {
                "source": _SOURCES[kind],
                "query": _expected_query(kind, gu_code, month, sale_service),
                "collected_at": datetime.now(UTC).isoformat(),
                "is_demo": False,
                "row_count": len(rows),
                "rows": rows,
            }
            _atomic_json(path, payload)
            return {"status": "fetched", "job": job_id, "rows": len(rows)}
        except BaseException as error:
            return {"status": "error", "job": job_id, "error": _safe_failure(error), "rows": 0}

    completed = cached = errors = fetched = row_count = 0
    failed_jobs: list[dict[str, str]] = []
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(run_job, *job) for job in jobs]
        for future in as_completed(futures):
            result = future.result()
            completed += 1
            status = result["status"]
            cached += int(status == "cached")
            fetched += int(status == "fetched")
            errors += int(status == "error")
            row_count += int(result["rows"])
            if status == "error":
                failed_jobs.append({"job": result["job"], "error": result["error"]})
            if progress is not None and (completed % 25 == 0 or completed == len(jobs)):
                progress(completed, len(jobs), cached, errors)

    summary: dict[str, Any] = {
        "completed": completed,
        "total": len(jobs),
        "cached": cached,
        "fetched": fetched,
        "errors": errors,
        "fetched_row_count": row_count,
        "failed_jobs": sorted(failed_jobs, key=lambda item: item["job"]),
        "finished_at": datetime.now(UTC).isoformat(),
    }
    _atomic_json(target / "summary.json", summary)
    return summary


def _coverage(provenance: list[dict[str, Any]]) -> set[tuple[str, str]]:
    result = set()
    for item in provenance:
        query = item.get("query", {})
        month = query.get("contract_month")
        gu_code = query.get("gu_code")
        if (
            not isinstance(month, str)
            or not _MONTH.fullmatch(month)
            or not isinstance(gu_code, str)
        ):
            raise ValueError("실거래 snapshot 조회 조건을 확인하세요.")
        result.add((gu_code, f"{month[:4]}-{month[4:]}"))
    return result


def build_history_panel(
    directory: Path,
    rates_path: Path,
    *,
    start: str,
    end: str,
    min_area: float = 60,
    max_area: float = 85,
    min_trades: int = 5,
    allow_incomplete: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any], dict[str, Any]]:
    """Build each district independently so raw transactions are not all resident in memory."""

    target = Path(directory)
    config = _read_json_object(target / "dataset_config.json")
    codes = _validate_gu_codes(config.get("gu_codes"))
    months = _month_range(start, end)
    if start < config.get("start", "") or end > config.get("end", ""):
        raise ValueError("패널 범위는 수집 dataset_config 범위 안이어야 합니다.")
    sale_service = config.get("sale_service")
    if sale_service not in {"basic", "detailed"}:
        raise ValueError("dataset_config의 sale_service를 확인하세요.")
    missing_jobs = [
        f"{kind}:{gu}:{month}"
        for gu in codes
        for month in months
        for kind in _SOURCES
        if not (target / kind / gu / f"{month}.json").exists()
    ]
    if missing_jobs and not allow_incomplete:
        raise ValueError(
            f"미수집 구·월 조회가 {len(missing_jobs)}개입니다. 수집을 재개하거나 --allow-incomplete로 탐색 전용 패널을 만드세요."
        )

    rate_rows, rate_provenance = read_snapshots([Path(rates_path)], "ecos-base-rate")
    rates = pd.DataFrame(rate_rows, columns=["month", "base_rate", "unit"])
    panels: list[pd.DataFrame] = []
    quality: dict[str, Any] = {}
    provenance: dict[str, Any] = {
        "dataset_config": config,
        "sale": [],
        "rent": [],
        "rates": rate_provenance,
        "completeness": {
            "complete": not missing_jobs,
            "missing_job_count": len(missing_jobs),
            "missing_jobs": missing_jobs,
            "expected_jobs": len(codes) * len(months) * 2,
            "summary_sha256": hashlib.sha256((target / "summary.json").read_bytes()).hexdigest()
            if (target / "summary.json").exists()
            else None,
        },
    }

    for gu_code in codes:
        paths = {
            kind: [target / kind / gu_code / f"{month}.json" for month in months]
            for kind in _SOURCES
        }
        paths = {kind: [path for path in values if path.exists()] for kind, values in paths.items()}
        for kind, source in _SOURCES.items():
            for path in paths[kind]:
                month = path.stem
                _validate_snapshot(path, kind, gu_code, month, sale_service)
            records, source_provenance = read_snapshots(paths[kind], source)
            if kind == "sale":
                sales, sale_provenance = records, source_provenance
            else:
                rents, rent_provenance = records, source_provenance

        panel, district_quality = build_panel(
            sales,
            rents,
            rates,
            gu_codes=[gu_code],
            start=f"{start[:4]}-{start[4:]}",
            end=f"{end[:4]}-{end[4:]}",
            min_area=min_area,
            max_area=max_area,
            min_trades=min_trades,
            sale_coverage=_coverage(sale_provenance),
            rent_coverage=_coverage(rent_provenance),
        )
        panels.append(panel)
        quality[gu_code] = district_quality
        provenance["sale"].extend(sale_provenance)
        provenance["rent"].extend(rent_provenance)

    return (
        pd.concat(panels, ignore_index=True),
        quality,
        provenance,
    )
