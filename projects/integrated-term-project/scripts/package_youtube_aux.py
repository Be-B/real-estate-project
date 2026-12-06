"""Package the public-safe YouTube auxiliary results: monthly aggregates and metrics only.

No comment text, comment IDs, video IDs or author fields are read into the output.
"""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

_SUMMARY_KEYS = (
    "measurement",
    "validated_housing_optimism",
    "notice",
    "month_rule",
    "tone_definition",
)


def _experiment(run_dir: Path) -> dict:
    manifest = json.loads((run_dir / "manifest.json").read_text())
    context = manifest["experiment"]
    metrics = pd.read_csv(run_dir / "metrics.csv")
    return {
        "run_id": manifest["run_id"],
        "horizon_months": context["horizon_months"],
        "origin_start": context["origin_start"],
        "reporting_lag_months_assumed": context["reporting_lag_months_assumed"],
        "train_months": int(context["train_months"]),
        "test_months": int(context["test_months"]),
        "youtube_coverage": context["youtube_coverage"],
        "metrics": metrics[
            [
                "model",
                "feature_group",
                "mae_pp",
                "rmse_pp",
                "r2",
                "n_train",
                "n_test",
                "train_end",
                "test_start",
                "test_end",
            ]
        ].to_dict(orient="records"),
        "comparison": context["youtube_comparison"],
        "metrics_sha256": hashlib.sha256((run_dir / "metrics.csv").read_bytes()).hexdigest(),
    }


def build(sentiment_dir: Path, runs: list[Path]) -> dict:
    summary = json.loads((sentiment_dir / "summary.json").read_text())
    index = pd.read_csv(sentiment_dir / "monthly_index.csv")
    expected = summary["files"]["monthly_index.csv"]["sha256"]
    if hashlib.sha256((sentiment_dir / "monthly_index.csv").read_bytes()).hexdigest() != expected:
        raise SystemExit("monthly_index.csv checksum does not match summary.json")
    allowed = {"month", "yt_tone", "yt_comment_count", "yt_available"}
    if set(index.columns) - allowed:
        raise SystemExit("monthly index has unexpected columns")
    index = index.astype(object).where(index.notna(), None)
    corpus = summary["corpus"]
    return {
        "schema": "youtube_aux.v1",
        "protocol": "docs/youtube-aux-protocol.md",
        **{key: summary[key] for key in _SUMMARY_KEYS},
        "model": {
            k: summary["model"][k]
            for k in ("id", "revision", "license", "korean_in_training_languages")
        },
        "corpus": {
            "source_period": corpus["source_period"],
            "files_by_status": corpus["files_by_status"],
            "unique_comments": corpus["unique_comments"],
            "collected_at": corpus["collected_at"],
        },
        "coverage": {k: v for k, v in summary["coverage"].items() if k != "available_months"},
        "human_validation": {"sample_rows": summary["labeling_sample_rows"], "labeled": False},
        "monthly_index": index.to_dict(orient="records"),
        "experiments": [_experiment(run) for run in runs],
        "original_text_public": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--sentiment", type=Path, default=Path("data/processed/youtube-sentiment-v1")
    )
    parser.add_argument(
        "--runs",
        type=Path,
        nargs="+",
        default=[
            Path("artifacts/seoul-youtube-aux-v1-h6"),
            Path("artifacts/seoul-youtube-aux-v1-h12"),
        ],
    )
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/youtube_aux.json")
    )
    args = parser.parse_args()
    payload = build(args.sentiment, args.runs)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(
        f"YouTube 보조 결과 저장: {args.output} (월 {len(payload['monthly_index'])}개, 실험 {len(payload['experiments'])}개)"
    )


if __name__ == "__main__":
    main()
