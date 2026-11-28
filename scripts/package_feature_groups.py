"""Package exploratory B0c (cluster) and B0p (policy) results: aggregates and block CIs only."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from housing_workbench.news_sentiment import compare_runs

_COMPARISON_KEYS = (
    "model",
    "paired_rows",
    "mae_pp",
    "mean_error_difference_pp",
    "interpretation",
    "months",
    "block_months",
    "effective_nonoverlap_blocks",
    "repetitions",
    "ci_95",
    "status",
    "note",
)
_FEATURE_CONTEXT = {"B0c": "cluster_feature", "B0p": "policy_feature"}


def _comparison(predictions: pd.DataFrame, group: str, horizon: int) -> dict:
    result = compare_runs(
        predictions, predictions, group_a="B0", group_b=group, block_months=horizon, seed=42
    )
    result["models"] = [
        {key: row[key] for key in _COMPARISON_KEYS if key in row} for row in result["models"]
    ]
    return result


def _cluster_summary(context: dict) -> dict:
    cluster = context["cluster_feature"]
    return {
        key: cluster[key]
        for key in (
            "training_end",
            "status",
            "b0c_included",
            "selected_k",
            "selected_silhouette",
            "selected_mean_pairwise_ari",
            "assignments",
            "excluded_districts",
        )
        if key in cluster
    }


def _run(run_dir: Path, group: str) -> dict:
    manifest = json.loads((run_dir / "manifest.json").read_text())
    context = manifest["experiment"]
    horizon = int(context["horizon_months"])
    metrics = pd.read_csv(run_dir / "metrics.csv")
    predictions = pd.read_csv(run_dir / "predictions.csv", dtype={"gu_code": str})
    rolling = context.get("rolling_validation")
    output = {
        "run_id": manifest["run_id"],
        "feature_group": group,
        "horizon_months": horizon,
        "train_end": str(metrics.train_end.iloc[0]),
        "test_start": str(metrics.test_start.iloc[0]),
        "test_end": str(metrics.test_end.iloc[0]),
        "test_months": int(context["test_months"]),
        "features": context["features"][group] if group in context["features"] else None,
        "metrics": metrics[
            ["model", "feature_group", "mae_pp", "rmse_pp", "r2", "n_train", "n_test"]
        ].to_dict(orient="records"),
        "holdout_vs_b0": _comparison(predictions, group, horizon)
        if group in context["features"]
        else None,
        "metrics_sha256": hashlib.sha256((run_dir / "metrics.csv").read_bytes()).hexdigest(),
    }
    if rolling is not None:
        pooled = pd.read_csv(run_dir / "rolling_audit/predictions.csv", dtype={"gu_code": str})
        summary_groups = {row["feature_group"] for row in rolling["summary"]}
        output["rolling"] = {
            "eligible_folds": rolling["eligible_folds"],
            "folds": [{key: f[key] for key in ("fold", "start", "end")} for f in rolling["folds"]],
            "summary": rolling["summary"],
            "pooled_vs_b0": _comparison(pooled, group, horizon)
            if group in summary_groups
            else None,
        }
    if group == "B0c":
        output["cluster_assignments"] = {
            "holdout": _cluster_summary(context),
            "folds": [
                {"fold": fold["fold"], **_cluster_summary(fold)}
                for fold in (rolling or {}).get("fold_contexts", [])
            ],
        }
    else:
        output["policy_events"] = {
            key: value
            for key, value in context["policy_feature"].items()
            if key not in ("train_rows_before_first_event", "evaluation_rows_before_first_event")
        }
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cluster-runs",
        type=Path,
        nargs="*",
        default=[Path(f"artifacts/seoul-featc-h{h}-models") for h in (6, 12, 24)],
    )
    parser.add_argument(
        "--policy-runs",
        type=Path,
        nargs="*",
        default=[Path(f"artifacts/seoul-featp-h{h}-models") for h in (6, 12, 24)],
    )
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/feature_groups.json")
    )
    args = parser.parse_args()
    runs = [_run(path, "B0c") for path in args.cluster_runs if path.exists()]
    runs += [_run(path, "B0p") for path in args.policy_runs if path.exists()]
    horizons = []
    for horizon in sorted({run["horizon_months"] for run in runs}):
        entry = {"horizon_months": horizon}
        for group in _FEATURE_CONTEXT:
            match = [run for run in runs if run["horizon_months"] == horizon]
            match = [run for run in match if run["feature_group"] == group]
            entry[group] = match[0] if match else {"status": "pending"}
        horizons.append(entry)
    payload = {
        "schema": "feature_groups.v1",
        "protocol": "docs/improvement-protocol.md 부록 C 3·4",
        "status": "exploratory",
        "notice": (
            "2022-01 이후 시험 기간을 이미 확인한 뒤의 탐색적 분석입니다. 같은 모델에서 B0c·B0p의 "
            "절대오차에서 B0의 절대오차를 뺀 월평균 차이이며 음수는 추가 피처 쪽 오차가 작음을 뜻합니다. "
            "블록 길이는 예측 기간, seed 42이며 비중첩 블록이 5개 미만이면 신뢰구간을 보류합니다. "
            "다중 비교를 보정하지 않았고 비교한 모든 모델을 공개합니다."
        ),
        "horizons": horizons,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"탐색적 피처 그룹 결과 저장: {args.output} ({len(runs)}개 실행)")


if __name__ == "__main__":
    main()
