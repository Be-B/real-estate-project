"""Package exploratory 6/12-month reanalysis results (aggregate metrics and block CIs only)."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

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
_RQ1_KEYS = (
    "horizon_months",
    "positive_months",
    "negative_months",
    "positive_mean_pct",
    "negative_mean_pct",
    "difference_pp",
    "cohens_d",
    "welch_p_naive",
    "block_months",
    "effective_nonoverlap_blocks",
    "block_ci_95",
    "status",
)


def _pick(row: dict, keys: tuple[str, ...]) -> dict:
    return {key: row[key] for key in keys if key in row}


def _horizon(run_dir: Path) -> dict:
    manifest = json.loads((run_dir / "manifest.json").read_text())
    research = json.loads((run_dir / "research.json").read_text())
    metrics = pd.read_csv(run_dir / "metrics.csv")
    context = manifest["experiment"]
    comparison = research["diagnostics"]["model_error_comparison"]
    return {
        "run_id": manifest["run_id"],
        "horizon_months": int(context["horizon_months"]),
        "train_end": str(metrics.train_end.iloc[0]),
        "test_start": str(metrics.test_start.iloc[0]),
        "test_end": str(metrics.test_end.iloc[0]),
        "test_months": int(context["test_months"]),
        "metrics": metrics[
            ["model", "feature_group", "mae_pp", "rmse_pp", "r2", "n_train", "n_test"]
        ].to_dict(orient="records"),
        "vs_mean_baseline": [
            {**_pick(row, _CI_KEYS), "reference_group": "과거 평균"} for row in comparison["models"]
        ],
        "news_vs_b0": [_pick(row, _CI_KEYS) for row in research["news_model_gain"]["comparisons"]],
        "rq1": _pick(research["news_hypothesis"], _RQ1_KEYS),
        "metrics_sha256": hashlib.sha256((run_dir / "metrics.csv").read_bytes()).hexdigest(),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--runs",
        type=Path,
        nargs="+",
        default=[
            Path("artifacts/seoul-horizon-h6-research"),
            Path("artifacts/seoul-horizon-h12-research"),
        ],
    )
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/horizons.json")
    )
    args = parser.parse_args()
    payload = {
        "schema": "horizons.v1",
        "protocol": "docs/improvement-protocol.md",
        "status": "exploratory",
        "notice": (
            "2022-01 이후 시험 기간을 이미 확인한 뒤 예측 기간만 바꾼 탐색적 재분석입니다. "
            "다중 비교를 보정하지 않았고 비교한 모든 쌍을 공개합니다. 음수는 비교 대상보다 오차가 작음을 뜻합니다."
        ),
        "horizons": [_horizon(run) for run in args.runs],
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"탐색적 예측 기간 결과 저장: {args.output} ({len(payload['horizons'])}개 기간)")


if __name__ == "__main__":
    main()
