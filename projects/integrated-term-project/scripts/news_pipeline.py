"""Verify complete official exports, then run the fixed full-news experiment.

Run with ``uv run --extra analysis --extra text python scripts/news_pipeline.py``.
Raw texts stay under ignored data/raw; publication is a separate reviewed step.
"""

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

QUERY = "서울 AND (아파트 OR 주택) AND (집값 OR 가격 OR 매매 OR 전세)"


def verified_exports(root: Path, start: str, end: str) -> tuple[list[Path], dict]:
    """Require exact, nonoverlapping daily coverage and unchanged export bytes."""
    first, last = (datetime.strptime(value, "%Y%m%d").date() for value in (start, end))
    if first > last:
        raise ValueError("조회 시작일이 종료일보다 늦습니다.")
    entries, audits = [], []
    for sidecar in root.glob("NewsResult_*.json"):
        metadata = json.loads(sidecar.read_text())
        left, right = (
            datetime.strptime(metadata[key], "%Y%m%d").date() for key in ("start", "end")
        )
        if right < first or left > last:
            continue
        if left < first or right > last or right < left:
            raise ValueError("조회 범위와 맞지 않는 export가 있습니다.")
        name = metadata["file"]
        expected_stem = f"NewsResult_{metadata['start']}-{metadata['end']}"
        if (
            Path(name).name != name
            or Path(name).stem != expected_stem
            or Path(name).suffix not in (".csv", ".xlsx")
            or metadata["query"] != QUERY
            or not 0 < metadata["rows"] == metadata["expected"] < 20000
        ):
            raise ValueError("검증된 공식 export metadata가 아닙니다.")
        source = root / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != metadata["sha256"]:
            raise ValueError("검증 후 뉴스 파일이 변경됐습니다.")
        entries.append((left, right, source, metadata["rows"]))
        audits.append(
            {
                key: metadata[key]
                for key in (
                    "start",
                    "end",
                    "file",
                    "rows",
                    "sha256",
                    "original_xlsx_sha256",
                    "original_xlsx_bytes",
                    "downloaded_at",
                    "search_scope",
                )
                if key in metadata
            }
        )
    entries.sort()
    cursor = first
    for left, right, _, _ in entries:
        if left != cursor:
            raise ValueError(f"뉴스 조회 날짜가 누락되거나 겹칩니다: {cursor.isoformat()}")
        cursor = right + timedelta(days=1)
    if cursor != last + timedelta(days=1):
        raise ValueError(f"아직 수집하지 않은 뉴스 기간이 있습니다: {cursor.isoformat()}")
    return [item[2] for item in entries], {
        "start": start,
        "end": end,
        "verified_files": len(entries),
        "raw_rows": sum(item[3] for item in entries),
        "coverage_complete": True,
        "query": QUERY,
        "search_scope": "provider default all-field search; title-only features",
        "exports": sorted(audits, key=lambda item: item["start"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports", type=Path, default=Path("data/raw/bigkinds"))
    parser.add_argument("--base", type=Path, default=Path("artifacts/seoul-live-2014-2026-v1"))
    parser.add_argument("--prefix", default="seoul-full-news-v1")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if Path(args.prefix).name != args.prefix or not args.prefix:
        raise ValueError("단순한 실행 이름을 지정하세요.")
    files, inventory = verified_exports(args.exports, "20140101", "20261031")
    print(
        json.dumps({key: value for key, value in inventory.items() if key != "exports"}), flush=True
    )
    if args.verify_only:
        return
    panel, models, report = (
        Path("artifacts") / f"{args.prefix}-{step}" for step in ("panel", "models", "research")
    )
    # Refuse all collisions before starting. Existing snapshots are never overwritten.
    if any(path.exists() for path in (panel, models, report)):
        raise ValueError("같은 실행 이름의 산출물이 이미 있습니다. 새 --prefix를 지정하세요.")
    stages = [
        [
            "import-news",
            "--bundle",
            args.base,
            "--files",
            *files,
            "--coverage-start",
            "2014-01",
            "--coverage-end",
            "2026-10",
            "--allow-unvalidated-direction",
            "--run-id",
            panel.name,
            "--output",
            panel,
        ],
        [
            "train",
            "--bundle",
            panel,
            "--test-start",
            "2022-01",
            "--test-end",
            "2024-10",
            "--horizon",
            "24",
            "--feature-ablation",
            "--rolling-folds",
            "5",
            "--rolling-months",
            "6",
            "--news-files",
            *files,
            "--topic-tokenizer",
            "kiwi",
            "--run-id",
            models.name,
            "--output",
            models,
        ],
        ["analyze", "--bundle", models, "--run-id", report.name, "--output", report],
    ]
    for arguments in stages:
        subprocess.run(
            [sys.executable, "-m", "housing_workbench.cli", *map(str, arguments)], check=True
        )
        if arguments[0] == "import-news":
            manifest_path = panel / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["news"]["acquisition"] = inventory
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print("Full-news research saved:", report)


if __name__ == "__main__":
    main()
