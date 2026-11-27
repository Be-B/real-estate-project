"""Package only reviewed district aggregates and holdout outputs; never source rows/keys."""

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from housing_workbench.artifacts import load_bundle
from housing_workbench.metadata import public_metadata
from housing_workbench.sources import load_credentials


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("public_artifacts/current"))
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("출력 폴더가 이미 있습니다. 검토한 새 경로를 지정하세요.")
    load_credentials()
    bundle = load_bundle(args.source)
    if bundle.manifest["is_demo"] or bundle.manifest.get("data_complete") is not True:
        raise SystemExit("완결된 실제 집계만 공개 패키지로 만들 수 있습니다.")
    fields = {
        "run_id",
        "is_demo",
        "label",
        "created_at",
        "data_as_of",
        "data_complete",
        "source_names",
        "information_mode",
        "runtime",
        "analysis_runtime",
        "experiment",
        "row_count",
        "price_unit",
        "ratio_unit",
        "rate_unit",
        "not_implemented",
        "news",
    }
    manifest = public_metadata(
        {key: value for key, value in bundle.manifest.items() if key in fields}
    )
    digest = bundle.manifest.get("experiment", {}).get("evaluation_keys_sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise SystemExit("검증된 평가 표본 digest가 없습니다.")
    # These are evaluation row identifiers, not authentication keys; loader verified it.
    manifest["experiment"]["evaluation_keys_sha256"] = digest
    if rolling := manifest["experiment"].get("rolling_validation"):
        rolling["audit_included"] = False
        rolling.pop("audit_files_sha256", None)
    manifest["notice"] = (
        "계약월 중위가격의 연구용 회고 집계. 공식 주택가격 통계나 검증된 미래 전망이 아닙니다."
    )
    args.output.mkdir(parents=True)
    files = ["district_month.csv", "metrics.csv", "predictions.csv"]
    if bundle.research:
        files.append("research.json")
    for name in files:
        shutil.copyfile(args.source / name, args.output / name)
    manifest["files_sha256"] = {
        name: hashlib.sha256((args.output / name).read_bytes()).hexdigest() for name in files
    }
    manifest["panel_sha256"] = manifest["files_sha256"]["district_month.csv"]
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )
    load_bundle(args.output)
    print("검토한 집계·실험 산출물만 패키지에 포함:", args.output)
    print("원본 거래·기사·댓글·인증키는 포함하지 않았습니다.")


if __name__ == "__main__":
    main()
