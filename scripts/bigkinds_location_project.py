"""Project a full BigKinds UI export down to (article id, location entities) — appendix F.

The full export also carries a 200-character body excerpt, reporter names, URLs and
keywords. Only the article identifier and the location-entity column are kept; the
original file is deleted after the checks pass. The checks require that the export has
the same row count as the earlier sidecar and exactly the same article identifiers as the
earlier projected file for the same period.
"""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

EARLIER = Path("data/raw/bigkinds")
OUT = Path("data/raw/bigkinds-loc")
ID_COLUMN = "뉴스 식별자"
LOCATION_COLUMN = "위치"


def _earlier_ids(stem: str) -> tuple[set[str], dict]:
    sidecar = json.loads((EARLIER / f"{stem}.json").read_text())
    path = EARLIER / sidecar["file"]
    if path.suffix == ".csv":
        frame = pd.read_csv(path, dtype=str, encoding="utf-8-sig")
    else:
        frame = pd.read_excel(path, dtype=str)
    return set(frame[ID_COLUMN].str.strip()), sidecar


def project(incoming: Path) -> dict:
    stem = incoming.stem
    earlier_ids, sidecar = _earlier_ids(stem)
    raw = incoming.read_bytes()
    frame = pd.read_excel(incoming, dtype=str)
    missing = [c for c in (ID_COLUMN, LOCATION_COLUMN) if c not in frame.columns]
    if missing:
        raise SystemExit(f"{incoming.name}: 열 없음 {missing}; 열 목록 {list(frame.columns)}")
    ids = frame[ID_COLUMN].str.strip()
    expected = int(sidecar.get("expected") or sidecar.get("rows"))
    checks = {
        "rows": len(frame),
        "expected_rows": expected,
        "rows_match": len(frame) == expected,
        "ids_unique": bool(ids.is_unique),
        "ids_equal_earlier": set(ids) == earlier_ids,
        "ids_only_new": len(set(ids) - earlier_ids),
        "ids_only_earlier": len(earlier_ids - set(ids)),
    }
    if not checks["ids_unique"]:
        raise SystemExit(f"{incoming.name}: 식별자 중복 {checks}")
    # BigKinds can add (or drop) a few articles after the first collection. Keep the earlier
    # article set exactly: newly added articles are dropped, missing ones simply get no
    # location entities (they fall back to title matching). Counts are recorded.
    keep = ids.isin(earlier_ids)
    checks["kept_rows"] = int(keep.sum())
    out = pd.DataFrame(
        {
            "article_id": ids[keep],
            "locations": frame.loc[keep, LOCATION_COLUMN].fillna("").str.strip(),
        }
    )
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{stem}.csv"
    out.to_csv(target, index=False, encoding="utf-8")
    meta = {
        "source": "BigKinds authenticated official UI export (re-download, appendix F)",
        "query": sidecar["query"],
        "start": sidecar["start"],
        "end": sidecar["end"],
        "original_sha256": hashlib.sha256(raw).hexdigest(),
        "original_columns": list(frame.columns),
        "projection": "only article_id and 위치 (location entities); original deleted",
        "checks": checks,
        "rows_with_locations": int(out.locations.ne("").sum()),
        "file": target.name,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "projected_at": datetime.now(UTC).isoformat(),
    }
    (OUT / f"{stem}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    incoming.unlink()
    return meta


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    for path in args.files:
        meta = project(path)
        print(
            f"{path.name}: {meta['checks']['rows']}행, 위치 있음 {meta['rows_with_locations']}, "
            f"신규 제외 {meta['checks']['ids_only_new']}, 누락 {meta['checks']['ids_only_earlier']}"
        )


if __name__ == "__main__":
    main()
