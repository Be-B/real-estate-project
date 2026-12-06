"""Resumable history collection and memory-bounded panel assembly tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from housing_workbench.history import build_history_panel, collect_history
from housing_workbench.ingestion import SourceError


def raw_record(kind: str, month: str) -> dict[str, str]:
    row = {
        "sggCd": "11680",
        "dealYear": month[:4],
        "dealMonth": str(int(month[4:])),
        "dealDay": "5",
        "excluUseAr": "80",
        "buildYear": "2000",
    }
    if kind == "sale":
        row.update(dealAmount="80,000", dealingGbn="중개거래", cdealType="", cdealDay="")
    else:
        row.update(deposit="40,000", monthlyRent="0")
    return row


def rate_snapshot(path: Path) -> None:
    payload = {
        "source": "ecos-base-rate",
        "query": {"start": "202001", "end": "202002"},
        "collected_at": "2026-11-26T00:00:00+00:00",
        "is_demo": False,
        "row_count": 2,
        "rows": [
            {"month": "2020-01", "base_rate": 1.25, "unit": "연%"},
            {"month": "2020-02", "base_rate": 1.25, "unit": "연%"},
        ],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_collect_history_resumes_valid_cache_and_reports_progress(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", "private-key")
    calls: list[tuple[str, str, str, str]] = []

    def fake_fetch(kind, gu_code, month, service_key, *, sale_service):
        assert service_key == "private-key"
        calls.append((kind, gu_code, month, sale_service))
        return [raw_record(kind, month)]

    monkeypatch.setattr("housing_workbench.history.fetch_molit", fake_fetch)
    monkeypatch.setattr("housing_workbench.history.time.sleep", lambda _seconds: None)
    progress = []
    first = collect_history(
        tmp_path,
        gu_codes=["11680"],
        start="202001",
        end="202002",
        workers=2,
        progress=lambda *values: progress.append(values),
    )
    assert first["fetched"] == 4 and first["cached"] == first["errors"] == 0
    assert len(calls) == 4
    assert progress[-1] == (4, 4, 0, 0)

    calls.clear()
    second = collect_history(tmp_path, gu_codes=["11680"], start="202001", end="202002", workers=1)
    assert second["cached"] == 4 and second["fetched"] == second["errors"] == 0
    assert calls == []
    cached = json.loads((tmp_path / "sale/11680/202001.json").read_text())
    assert cached["query"]["sale_service"] == "detailed"
    assert "private-key" not in json.dumps(cached)


def test_collect_history_refuses_incompatible_resume_and_malformed_cache(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", "key")
    monkeypatch.setattr("housing_workbench.history.time.sleep", lambda _seconds: None)
    monkeypatch.setattr(
        "housing_workbench.history.fetch_molit",
        lambda kind, gu_code, month, service_key, *, sale_service: [],
    )
    collect_history(tmp_path, gu_codes=["11680"], start="202001", end="202001", workers=1)
    with pytest.raises(ValueError, match="수집 범위"):
        collect_history(tmp_path, gu_codes=["11680"], start="202001", end="202002")

    cache = tmp_path / "rent/11680/202001.json"
    payload = json.loads(cache.read_text())
    payload["query"]["contract_month"] = "199901"
    cache.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="snapshot"):
        collect_history(tmp_path, gu_codes=["11680"], start="202001", end="202001")


def test_failed_job_is_not_cached_or_leaked(tmp_path, monkeypatch) -> None:
    secret = "secret-key"
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", secret)
    monkeypatch.setattr("housing_workbench.history.time.sleep", lambda _seconds: None)

    def fake_fetch(kind, gu_code, month, service_key, *, sale_service):
        if kind == "sale":
            raise SourceError("국토부 실거래가 API: 인증 또는 요청 오류 응답입니다.")
        return []

    monkeypatch.setattr("housing_workbench.history.fetch_molit", fake_fetch)
    summary = collect_history(tmp_path, gu_codes=["11680"], start="202001", end="202001", workers=1)
    assert summary["errors"] == 1 and summary["fetched"] == 1
    assert summary["failed_jobs"] == [
        {
            "job": "sale:11680:202001",
            "error": "국토부 실거래가 API: 인증 또는 요청 오류 응답입니다.",
        }
    ]
    assert not (tmp_path / "sale/11680/202001.json").exists()
    assert secret not in (tmp_path / "summary.json").read_text()


def test_build_history_panel_processes_district_snapshots_and_tracks_inputs(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", "key")
    monkeypatch.setattr("housing_workbench.history.time.sleep", lambda _seconds: None)

    def fake_fetch(kind, gu_code, month, service_key, *, sale_service):
        return [raw_record(kind, month) for _ in range(5)]

    monkeypatch.setattr("housing_workbench.history.fetch_molit", fake_fetch)
    collect_history(tmp_path, gu_codes=["11680"], start="202001", end="202002", workers=1)
    rates = tmp_path / "rates.json"
    rate_snapshot(rates)

    panel, quality, provenance = build_history_panel(tmp_path, rates, start="202001", end="202002")

    assert len(panel) == 2
    assert panel["gu_code"].tolist() == ["11680", "11680"]
    assert panel["price_per_m2"].tolist() == [1000, 1000]
    assert panel["jeonse_ratio"].tolist() == [0.5, 0.5]
    assert quality["11680"]["sale"]["accepted_rows"] == 10
    assert len(provenance["sale"]) == len(provenance["rent"]) == 2
    assert len(provenance["rates"]) == 1
    (tmp_path / "rent/11680/202002.json").unlink()
    with pytest.raises(ValueError, match="미수집"):
        build_history_panel(tmp_path, rates, start="202001", end="202002")
    _, _, partial = build_history_panel(
        tmp_path, rates, start="202001", end="202002", allow_incomplete=True
    )
    assert partial["completeness"]["complete"] is False
    assert partial["completeness"]["missing_jobs"] == ["rent:11680:202002"]
