"""Package YouTube comment LLM-label results (improvement-protocol appendix C.7): aggregates only."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

_CI_KEYS = (
    "model",
    "mean_error_difference_pp",
    "interpretation",
    "months",
    "block_months",
    "effective_nonoverlap_blocks",
    "ci_95",
    "status",
)


def _run(horizon: int) -> dict:
    run = Path(f"artifacts/seoul-youtube-llm-v1-h{horizon}")
    previous = Path(f"artifacts/seoul-youtube-aux-v1-h{horizon}")
    experiment = json.loads((run / "manifest.json").read_text())["experiment"]
    metrics = pd.read_csv(run / "metrics.csv")
    old = pd.read_csv(previous / "metrics.csv")
    y1 = metrics.loc[metrics.feature_group.isin(["B1", "Y1"])].merge(
        old.loc[old.feature_group.eq("Y1"), ["model", "mae_pp"]].rename(
            columns={"mae_pp": "mae_pp_y1_model_proxy"}
        ),
        on="model",
        how="left",
    )
    return {
        "horizon_months": horizon,
        "test_start": str(metrics.test_start.iloc[0]),
        "test_end": str(metrics.test_end.iloc[0]),
        "n_test": int(metrics.n_test.iloc[0]),
        "mae": y1[["model", "feature_group", "mae_pp", "mae_pp_y1_model_proxy"]].to_dict(
            orient="records"
        ),
        "y1_vs_b1": [
            {k: row[k] for k in _CI_KEYS if k in row}
            for row in experiment["youtube_comparison"]["models"]
        ],
        "metrics_sha256": hashlib.sha256((run / "metrics.csv").read_bytes()).hexdigest(),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scores", type=Path, default=Path("data/processed/llm-youtube-v1"))
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/youtube_llm.json")
    )
    args = parser.parse_args()
    summary = json.loads((args.scores / "summary.json").read_text())
    index_path = args.scores / "monthly_index.csv"
    if (
        hashlib.sha256(index_path.read_bytes()).hexdigest()
        != summary["files"]["monthly_index.csv"]["sha256"]
    ):
        raise SystemExit("monthly_index.csv checksum does not match summary.json")
    index = pd.read_csv(index_path, dtype={"month": str})
    index = index.astype(object).where(index.notna(), None)
    agreement = summary["llm_agreement"]
    payload = {
        "schema": "youtube_llm.v1",
        "protocol": "docs/improvement-protocol.md#부록-c-기획안-미이행-항목-2026-11-28-결과-계산-전-고정",
        "status": "exploratory",
        "measurement": summary["measurement"],
        "notice": summary["notice"],
        "validated_housing_optimism": False,
        "model": summary["model"],
        "comments": summary["comments"],
        "usage_tokens_batch": summary["collection"]["usage_tokens_batch"],
        "coverage": {
            k: summary["coverage"][k]
            for k in ("start", "end", "usable_comments", "min_comments", "months_available")
        },
        "llm_agreement": {k: agreement[k] for k in agreement},
        "human_validation": {"sample_rows": 300, "labeled": False},
        "monthly_index": index.to_dict(orient="records"),
        "horizons": [_run(6), _run(12)],
        "original_text_public": False,
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"YouTube LLM 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
