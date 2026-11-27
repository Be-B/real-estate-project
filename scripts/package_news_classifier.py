"""Package exploratory Korean news-classifier results: aggregates, metrics and block CIs only."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from housing_workbench.news_sentiment import compare_runs

_CI_KEYS = (
    "model",
    "feature_group",
    "reference_group",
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
_PREVIOUS = {
    24: Path("artifacts/seoul-full-news-v1-models"),
    6: Path("artifacts/seoul-horizon-h6-models"),
    12: Path("artifacts/seoul-horizon-h12-models"),
}


def _pick(row: dict, keys: tuple[str, ...]) -> dict:
    return {key: row[key] for key in keys if key in row}


def _horizon(horizon: int, new_models: Path, new_research: Path, previous: Path) -> dict:
    research = json.loads((new_research / "research.json").read_text())
    new_metrics = pd.read_csv(new_models / "metrics.csv")
    old_metrics = pd.read_csv(previous / "metrics.csv")
    merged = old_metrics.merge(
        new_metrics, on=["model", "feature_group"], suffixes=("_lexicon", "_classifier")
    )
    news = merged.loc[merged.feature_group.isin(["B1", "B2"])]
    new_vs_old = []
    for group in ("B1", "B2"):
        result = compare_runs(
            pd.read_csv(previous / "predictions.csv"),
            pd.read_csv(new_models / "predictions.csv"),
            group_a=group,
            group_b=group,
            block_months=horizon,
            seed=42,
        )
        for row in result["models"]:
            new_vs_old.append(
                {**_pick(row, _CI_KEYS), "feature_group": group, "reference_group": f"{group} 사전"}
            )
    return {
        "horizon_months": horizon,
        "test_start": str(new_metrics.test_start.iloc[0]),
        "test_end": str(new_metrics.test_end.iloc[0]),
        "n_test": int(new_metrics.n_test.iloc[0]),
        "news_mae": news[["model", "feature_group", "mae_pp_lexicon", "mae_pp_classifier"]].to_dict(
            orient="records"
        ),
        "classifier_vs_b0": [
            _pick(row, _CI_KEYS) for row in research["news_model_gain"]["comparisons"]
        ],
        "classifier_vs_lexicon": new_vs_old,
        "classifier_vs_mean_baseline": [
            {**_pick(row, _CI_KEYS), "reference_group": "과거 평균"}
            for row in research["diagnostics"]["model_error_comparison"]["models"]
            if row["feature_group"] in ("B1", "B2")
        ],
        "rq1": _pick(research["news_hypothesis"], _RQ1_KEYS),
        "metrics_sha256": hashlib.sha256((new_models / "metrics.csv").read_bytes()).hexdigest(),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scores", type=Path, default=Path("data/processed/news-sentiment-v1"))
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/news_classifier.json")
    )
    args = parser.parse_args()
    summary = json.loads((args.scores / "summary.json").read_text())
    index_path = args.scores / "district_month_index.csv"
    if (
        hashlib.sha256(index_path.read_bytes()).hexdigest()
        != (summary["files"]["district_month_index.csv"]["sha256"])
    ):
        raise SystemExit("district_month_index.csv checksum does not match summary.json")
    index = pd.read_csv(index_path, dtype={"gu_code": str})
    # Fallback rows carry the Seoul monthly mean over all titles, identical across districts.
    fallback = index.loc[index.used_seoul_fallback]
    seoul = (
        index.groupby("month")
        .agg(seoul_articles=("seoul_count", "first"), fallback_rows=("used_seoul_fallback", "sum"))
        .join(fallback.groupby("month").news_tone.first().rename("seoul_tone"))
        .reset_index()
    )
    seoul["district_rows"] = 25 - seoul.pop("fallback_rows").astype(int)
    seoul = seoul.astype(object).where(seoul.notna(), None)
    model = summary["model"]
    payload = {
        "schema": "news_classifier.v1",
        "protocol": "docs/improvement-protocol.md",
        "status": "exploratory",
        "measurement": summary["measurement"],
        "notice": summary["notice"],
        "validated_direction_measure": False,
        "model": {k: model[k] for k in ("id", "revision", "license") if k in model},
        "articles": summary["articles"],
        "index_stats": summary["index_stats"],
        "seoul_fallback_share": float(index.used_seoul_fallback.mean()),
        "human_validation": {"sample_rows": 300, "labeled": False},
        "seoul_monthly": seoul.to_dict(orient="records"),
        "horizons": [
            _horizon(
                horizon,
                Path(f"artifacts/seoul-newsk-h{horizon}-models"),
                Path(f"artifacts/seoul-newsk-h{horizon}-research"),
                _PREVIOUS[horizon],
            )
            for horizon in (24, 6, 12)
        ],
        "original_text_public": False,
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"뉴스 분류 탐색 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
