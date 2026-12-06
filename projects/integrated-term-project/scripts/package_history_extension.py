"""Package the 2011+ history-extension results (improvement-protocol appendix A).

Aggregates, metrics and block CIs only. The 2014 CSV-vs-API cross-check is recomputed
here from the raw files so the published agreement numbers are reproducible.
"""

import argparse
import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

import pandas as pd

from housing_workbench.diagnostics import paired_error_differences
from housing_workbench.history import build_history_panel
from housing_workbench.news_sentiment import compare_runs

ROOT = Path(__file__).resolve().parents[1]
SEED = 42
BLOCK = 6
_CI_KEYS = (
    "model",
    "feature_group",
    "reference_group",
    "paired_rows",
    "mean_error_difference_pp",
    "interpretation",
    "months",
    "block_months",
    "effective_nonoverlap_blocks",
    "ci_95",
    "status",
)
_COLUMNS = (
    "trade_cnt",
    "price_per_m2",
    "jeonse_cnt",
    "jeonse_per_m2",
    "jeonse_ratio",
    "base_rate",
    "bldg_age",
)


def _pick(row: dict, **extra) -> dict:
    return {**{k: row[k] for k in _CI_KEYS if k in row}, **extra}


def _vs_mean(predictions: pd.DataFrame) -> list[dict]:
    result = paired_error_differences(predictions, block_months=BLOCK, seed=SEED)
    return [_pick(row, reference_group="과거 평균") for row in result["models"]]


def _same_model(before: pd.DataFrame, after: pd.DataFrame, label: str) -> list[dict]:
    rows = []
    for group in ("baseline", "S0", "B0"):
        result = compare_runs(
            before, after, group_a=group, group_b=group, block_months=BLOCK, seed=SEED
        )
        for row in result["models"]:
            rows.append(_pick(row, feature_group=group, reference_group=f"{group} {label}"))
    return rows


def _crosscheck(csv_dir: Path, api_dir: Path, rates: Path) -> dict:
    spec = importlib.util.spec_from_file_location(
        "import_molit_csv", ROOT / "scripts/import_molit_csv.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "csv2014"
        out.mkdir()
        inputs = [csv_dir / "apt_trade_seoul_2014.csv", csv_dir / "apt_rent_seoul_2014.csv"]
        module.convert(inputs, out, sale_service="detailed")
        (out / "dataset_config.json").write_text(
            json.dumps(
                {
                    "gu_codes": sorted(p.name for p in (out / "sale").iterdir()),
                    "start": "201401",
                    "end": "201412",
                    "sale_service": "detailed",
                }
            )
        )
        csv_panel, _, _ = build_history_panel(out, rates, start="201401", end="201412")
    api_panel, _, _ = build_history_panel(api_dir, rates, start="201401", end="201412")
    merged = api_panel.merge(csv_panel, on=["gu_code", "month"], suffixes=("_api", "_csv"))
    columns = {}
    for column in _COLUMNS:
        a, c = merged[f"{column}_api"].astype(float), merged[f"{column}_csv"].astype(float)
        columns[column] = {
            "missing_mismatch": int((a.isna() != c.isna()).sum()),
            "exact_cells": int((a == c).sum()),
            "max_abs_diff": float((a - c).abs().max()),
            "mean_abs_diff": float((a - c).abs().mean()),
        }
    return {"period": "2014-01~2014-12", "district_months": len(merged), "columns": columns}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv-dir", type=Path, default=Path("data/raw/molit-excel"))
    parser.add_argument(
        "--history", type=Path, default=Path("data/raw/seoul-history-201101-202610")
    )
    parser.add_argument(
        "--api-history", type=Path, default=Path("data/raw/seoul-history-201401-202610")
    )
    parser.add_argument(
        "--rates",
        type=Path,
        default=Path("data/raw/ecos-base-rate/201101-202610-20261127T233458318896Z.json"),
    )
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/history_extension.json")
    )
    args = parser.parse_args()
    art = Path("artifacts")
    panel_manifest = json.loads((art / "seoul-ext2011-v1-panel/manifest.json").read_text())
    ext_h6 = art / "seoul-ext2011-h6-models"
    rolling = json.loads((ext_h6 / "manifest.json").read_text())["experiment"]["rolling_validation"]
    ext_roll = pd.read_csv(ext_h6 / "rolling_audit/predictions.csv", dtype={"gu_code": str})
    base_roll = pd.read_csv(
        art / "seoul-base2014-h6r12-models/rolling_audit/predictions.csv", dtype={"gu_code": str}
    )
    common = ext_roll.loc[ext_roll.fold.isin(base_roll.fold.unique())]
    fold_mae = pd.read_csv(ext_h6 / "rolling_audit/metrics.csv")
    orig_h6 = pd.read_csv(art / "seoul-horizon-h6-models/predictions.csv", dtype={"gu_code": str})
    ext_h6_pred = pd.read_csv(ext_h6 / "predictions.csv", dtype={"gu_code": str})
    research = {
        h: json.loads((art / f"seoul-ext2011-{h}-research/research.json").read_text())
        for h in ("h6", "h12")
    }
    imports = json.loads((args.history / "csv_import.json").read_text())

    payload = {
        "schema": "history_extension.v1",
        "protocol": "docs/improvement-protocol.md#부록-a-이력-확장-실행-설정-2026-11-28-결과-계산-전-고정",
        "status": "exploratory",
        "notice": (
            "국토부 API 점검으로 같은 국토부 자료를 실거래가 공개시스템 CSV로 받아 2011-01부터 패널을 늘렸습니다. "
            "빅카인즈 2011~2013 기사가 없어 뉴스 없는 변수군(기준선·S0·B0)만 평가한 사전 설정 편차입니다. "
            "음수는 비교 대상보다 오차가 작음을 뜻합니다."
        ),
        "data": {
            "source": "rt.molit.go.kr 조건별 자료제공 CSV (서울 아파트 매매 2006~2014, 전월세 2011~2014)",
            "files": [
                {
                    k: f[k]
                    for k in (
                        "file",
                        "kind",
                        "sha256",
                        "rows",
                        "dropped_nonpositive_area",
                        "contract_period",
                    )
                }
                for f in imports["files"]
            ],
            "crosscheck_2014": _crosscheck(args.csv_dir, args.api_history, args.rates),
            "rent_available_from": "2011-01",
        },
        "panel": {
            "run_id": panel_manifest["run_id"],
            "start": "2011-01",
            "end": "2026-10",
            "rows": panel_manifest["row_count"],
            "panel_sha256": panel_manifest["panel_sha256"],
            "price_missing_rows": int(
                pd.read_csv(art / "seoul-ext2011-v1-panel/district_month.csv")
                .price_per_m2.isna()
                .sum()
            ),
        },
        "primary": {
            "design": "expanding-window 12회, 6개월 예측, 공표 지연 1개월, 기준 월 2015-06~2021-05",
            "folds": [
                {k: f[k] for k in ("fold", "start", "end", "train_months", "n_test")}
                for f in rolling["folds"]
            ],
            "pooled_mae": fold_mae.groupby(["model", "feature_group"])
            .mae_pp.mean()
            .round(4)
            .reset_index()
            .to_dict(orient="records"),
            "vs_mean_baseline": _vs_mean(ext_roll),
        },
        "training_history_effect": {
            "design": "2014년 시작 패널은 최소 학습 24개월 때문에 12회 중 9회(4~12회)만 가능; 같은 9회에서 비교",
            "folds": sorted(int(f) for f in base_roll.fold.unique()),
            "extended_vs_mean": _vs_mean(common),
            "base2014_vs_mean": _vs_mean(base_roll),
            "extended_minus_base2014": _same_model(base_roll, common, "2014 시작"),
        },
        "holdout": {
            "note": "2022-01 이후 시험 기간은 이미 확인한 기간이므로 탐색적입니다.",
            "h6_vs_mean": [
                _pick(r, reference_group="과거 평균")
                for r in research["h6"]["diagnostics"]["model_error_comparison"]["models"]
            ],
            "h6_extended_minus_base2014": _same_model(orig_h6, ext_h6_pred, "2014 시작"),
            "h12_vs_mean": [
                _pick(r, reference_group="과거 평균")
                for r in research["h12"]["diagnostics"]["model_error_comparison"]["models"]
            ],
        },
        "news_groups_evaluated": False,
        "metrics_sha256": hashlib.sha256((ext_h6 / "metrics.csv").read_bytes()).hexdigest(),
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"이력 확장 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
