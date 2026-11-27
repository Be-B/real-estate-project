"""Convert rt.molit.go.kr "조건별 자료제공" CSV exports into history snapshots.

The MOLIT open API was under maintenance, so the same ministry data was exported from
the public real-transaction system. Each output file mirrors the API snapshot layout
(`{kind}/{gu}/{YYYYMM}.json`) with API field names, so `build-history` can reuse the
existing aggregation rules. `export_origin` records that rows came from the CSV export.
"""

import argparse
import csv
import hashlib
import io
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

from housing_workbench.districts import DISTRICTS

_NAME_TO_CODE = {name: code for code, name in DISTRICTS.items()}
_SOURCES = {"trade": "molit-sale", "rent": "molit-rent"}
_KIND_DIR = {"trade": "sale", "rent": "rent"}
_KIND_LABEL = {"trade": "아파트(매매)", "rent": "아파트(전월세)"}


def _blank(value: str) -> str:
    value = (value or "").strip()
    return "" if value == "-" else value


def read_export(path: Path, kind: str) -> tuple[list[dict], dict]:
    raw = path.read_bytes()
    lines = raw.decode("cp949").splitlines()
    condition = next(line for line in lines if "계약일자 :" in line)
    if _KIND_LABEL[kind] not in next(line for line in lines if "실거래구분" in line):
        raise ValueError(f"{path.name}: 실거래 구분이 {kind}이 아닙니다.")
    if "서울특별시" not in next(line for line in lines if line.startswith('"시도')):
        raise ValueError(f"{path.name}: 서울특별시 조회가 아닙니다.")
    header = next(i for i, line in enumerate(lines) if line.startswith('"NO"'))
    rows = list(csv.DictReader(io.StringIO("\n".join(lines[header:]))))
    period = re.search(r"(\d{4}-\d{2}-\d{2}) ~ (\d{4}-\d{2}-\d{2})", condition).groups()
    meta = {
        "file": path.name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "contract_period": list(period),
        "rows": len(rows),
    }
    return rows, meta


def to_api_row(row: dict, kind: str) -> dict:
    parts = row["시군구"].split()
    if len(parts) < 2 or parts[0] != "서울특별시" or parts[1] not in _NAME_TO_CODE:
        raise ValueError(f"서울 자치구를 확인할 수 없는 행: {row['시군구']}")
    ym = row["계약년월"]
    common = {
        "sggCd": _NAME_TO_CODE[parts[1]],
        "umdNm": " ".join(parts[2:]),
        "aptNm": row["단지명"],
        "jibun": row["번지"],
        "excluUseAr": row["전용면적(㎡)"],
        "dealYear": ym[:4],
        "dealMonth": str(int(ym[4:])),
        "dealDay": row["계약일"],
        "floor": row["층"],
        "buildYear": _blank(row["건축년도"]),
    }
    if kind == "trade":
        return {
            **common,
            "dealAmount": row["거래금액(만원)"],
            "cdealType": "",
            "cdealDay": _blank(row["해제사유발생일"]),
            "dealingGbn": _blank(row["거래유형"]),
        }
    return {
        **common,
        "deposit": row["보증금(만원)"],
        "monthlyRent": row["월세금(만원)"],
    }


def convert(inputs: list[Path], output: Path, *, sale_service: str) -> dict:
    collected_at = datetime.now(UTC).isoformat()
    buckets: dict[tuple[str, str, str], list[dict]] = {}
    files = []
    for path in sorted(inputs):
        kind = "trade" if "_trade_" in path.name else "rent"
        rows, meta = read_export(path, kind)
        dropped = 0
        for row in rows:
            api = to_api_row(row, kind)
            # A few export rows carry area 0; they fall outside every area cohort anyway.
            if float(api["excluUseAr"].replace(",", "") or 0) <= 0:
                dropped += 1
                continue
            month = f"{api['dealYear']}{int(api['dealMonth']):02d}"
            buckets.setdefault((kind, api["sggCd"], month), []).append(api)
        files.append({**meta, "kind": kind, "dropped_nonpositive_area": dropped})
    months = sorted({month for _, _, month in buckets})
    written = 0
    for kind in {f["kind"] for f in files}:
        kind_months = sorted({m for k, _, m in buckets if k == kind})
        for gu in DISTRICTS:
            for month in kind_months:
                rows = buckets.get((kind, gu, month), [])
                query = {"gu_code": gu, "contract_month": month}
                if kind == "trade":
                    query["sale_service"] = sale_service
                target = output / _KIND_DIR[kind] / gu / f"{month}.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    raise FileExistsError(f"{target}가 이미 있습니다.")
                payload = {
                    "source": _SOURCES[kind],
                    "query": query,
                    "collected_at": collected_at,
                    "is_demo": False,
                    "export_origin": "rt.molit.go.kr 조건별 자료제공 CSV (API 점검 중 대체 경로)",
                    "row_count": len(rows),
                    "rows": rows,
                }
                target.write_text(json.dumps(payload, ensure_ascii=False))
                written += 1
    return {"files": files, "snapshots_written": written, "months": [months[0], months[-1]]}


def link_api(api_dir: Path, output: Path) -> int:
    """Hard-link existing API snapshots so the combined history shares one layout."""
    linked = 0
    for source in api_dir.glob("*/*/*.json"):
        target = output / source.relative_to(api_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise FileExistsError(f"{target}가 이미 있습니다.")
        os.link(source, target)
        linked += 1
    return linked


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--start", required=True, help="dataset_config start YYYYMM")
    parser.add_argument("--end", required=True, help="dataset_config end YYYYMM")
    parser.add_argument("--link-api", type=Path, help="2014+ API history folder to hard-link")
    parser.add_argument("--sale-service", default="detailed")
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("출력 폴더가 이미 있습니다. 새 경로를 지정하세요.")
    args.output.mkdir(parents=True)
    report = convert(args.inputs, args.output, sale_service=args.sale_service)
    if args.link_api:
        report["api_snapshots_linked"] = link_api(args.link_api, args.output)
        report["api_source"] = str(args.link_api)
    config = {
        "gu_codes": list(DISTRICTS),
        "start": args.start,
        "end": args.end,
        "sale_service": args.sale_service,
    }
    (args.output / "dataset_config.json").write_text(json.dumps(config, indent=2))
    (args.output / "csv_import.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps({k: v for k, v in report.items() if k != "files"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
