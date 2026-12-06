"""Receive a logged-in browser's export bytes; never copy browser credentials."""

import argparse
import base64
import csv
import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

parser = argparse.ArgumentParser()
parser.add_argument("name")
parser.add_argument("bytes", type=int)
args = parser.parse_args()
if Path(args.name).name != args.name or not args.name.endswith((".xlsx", ".csv")):
    raise SystemExit("Expected a plain XLSX/CSV filename")
target = Path("data/raw/bigkinds") / args.name
temporary = target.with_suffix(".part")
if target.exists() or temporary.exists():
    raise SystemExit("Refusing to overwrite an existing export")
target.parent.mkdir(parents=True, exist_ok=True)
try:
    with temporary.open("xb") as output:
        for line in sys.stdin:
            if line.strip() == "END":
                break
            output.write(base64.b64decode(line.strip(), validate=True))
    if temporary.stat().st_size != args.bytes:
        raise ValueError("Export byte count mismatch")
    if target.suffix == ".xlsx":
        with ZipFile(temporary) as archive:
            if archive.testzip() is not None:
                raise ValueError("Export CRC mismatch")
    else:
        with temporary.open(encoding="utf-8-sig", newline="") as stream:
            header = next(csv.reader(stream))
            if "제목" not in header or "일자" not in header:
                raise ValueError("Projected export columns missing")
    temporary.rename(target)
    print(
        json.dumps(
            {
                "received_bytes": args.bytes,
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "file": target.name,
            }
        ),
        flush=True,
    )
except BaseException:
    temporary.unlink(missing_ok=True)
    raise
