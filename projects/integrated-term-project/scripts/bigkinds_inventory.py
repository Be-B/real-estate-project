"""Verify and adopt files downloaded through the authenticated BigKinds UI."""

import argparse
import calendar
import csv
import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "data/raw/bigkinds"
QUERY = "서울 AND (아파트 OR 주택) AND (집값 OR 가격 OR 매매 OR 전세)"


def periods():
    return [
        (f"{year}{month:02}01", f"{year}{end:02}{calendar.monthrange(year, end)[1]:02}")
        for year in range(2014, 2027)
        for month in (1, 4, 7, 10)
        if (end := min(month + 2, 10) if year == 2026 else month + 2) >= month
    ]


def adopt(
    start: str,
    end: str,
    expected: int,
    source_sha: str | None = None,
    source_bytes: int | None = None,
):
    name = f"NewsResult_{start}-{end}.xlsx"
    target = ROOT / name
    source = target if target.exists() else Path.home() / "Downloads" / name
    projected = ROOT / name.replace(".xlsx", ".csv")
    if not source.exists() and projected.exists():
        source = target = projected
        name = projected.name
    if not source.exists():
        print(json.dumps({"status": "waiting", "file": name}))
        return
    if not 0 < expected < 20000:
        raise ValueError("20,000건 이상의 결과는 더 짧은 기간으로 분할해야 합니다.")
    if source.suffix == ".xlsx":
        with ZipFile(source) as archive:
            with archive.open("xl/worksheets/sheet1.xml") as sheet:
                count = 0
                for _event, element in ET.iterparse(sheet, events=("end",)):
                    if element.tag.endswith("}row"):
                        count += 1
                        element.clear()
        count -= 1
    else:
        with source.open(encoding="utf-8-sig", newline="") as stream:
            count = sum(1 for _ in csv.reader(stream)) - 1
    if count != expected:
        raise ValueError(f"UI 결과 {expected}건과 다운로드 {count}행이 다릅니다.")
    ROOT.mkdir(parents=True, exist_ok=True)
    if source != target:
        shutil.copyfile(source, target)
    metadata = {
        "source": "BigKinds authenticated official UI export",
        "query": QUERY,
        "search_scope": "provider default all-field search; all providers; no analysis-exclusion filter",
        "start": start,
        "end": end,
        "expected": expected,
        "rows": count,
        "downloaded_at": datetime.fromtimestamp(source.stat().st_mtime, UTC).isoformat(),
        "verified_at": datetime.now(UTC).isoformat(),
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "file": name,
        "original_xlsx_sha256": source_sha,
        "original_xlsx_bytes": source_bytes,
        "projection": "only ID, date, publisher, title, exclusion flag"
        if source.suffix == ".csv"
        else None,
    }
    target.with_suffix(".json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2))
    print(json.dumps({"status": "verified", "file": name, "rows": count}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--adopt", nargs=3, metavar=("START", "END", "EXPECTED"))
    parser.add_argument("--source-sha")
    parser.add_argument("--source-bytes", type=int)
    args = parser.parse_args()
    if args.adopt:
        adopt(args.adopt[0], args.adopt[1], int(args.adopt[2]), args.source_sha, args.source_bytes)
    else:
        print(json.dumps([{"start": start, "end": end} for start, end in periods()]))
