"""Package news-only (N) and YouTube-only (Yo) models (improvement-protocol appendix E).

Appendix K: the LLM news and YouTube groups are excluded; the news location group uses the
classifier location index (seoul-newskl).

Aggregates only: MAE per model for G0/N/Yo/B0/baselines and same-model paired monthly
absolute-error differences with moving-block CIs (block = horizon, seed 42; withheld when
fewer than 5 non-overlapping blocks). Exploratory: the test period was already seen.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.diagnostics import paired_error_differences
from housing_workbench.news_sentiment import compare_runs

_KEYS = (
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
_MEASURES = (
    {
        "measure": "news_lexicon",
        "label": "뉴스 사전 지수",
        "group": "N",
        "runs": {h: f"seoul-oponly-news-lex-h{h}" for h in (6, 12, 24)},
        "references": {
            6: "seoul-horizon-h6-models",
            12: "seoul-horizon-h12-models",
            24: "seoul-full-news-v1-models",
        },
    },
    {
        "measure": "news_classifier_location",
        "label": "뉴스 분류 모델 위치 지수",
        "group": "N",
        "runs": {h: f"seoul-oponly-news-kloc-h{h}" for h in (6, 12, 24)},
        "references": {h: f"seoul-newskl-h{h}-models" for h in (6, 12, 24)},
    },
    {
        "measure": "youtube_proxy",
        "label": "YouTube 모델 대리 지수",
        "group": "Yo",
        "runs": {h: f"seoul-oponly-yt-proxy-h{h}" for h in (6, 12)},
        "references": {h: f"seoul-youtube-aux-v1-h{h}" for h in (6, 12)},
    },
)


def _trim(rows: list[dict]) -> list[dict]:
    return [{key: row[key] for key in _KEYS if key in row} for row in rows]


def _identity(new: pd.DataFrame, old: pd.DataFrame) -> dict:
    """Shared (model, group) predictions must match the earlier run exactly."""
    keys = ["model", "feature_group", "gu_code", "month"]
    groups = sorted(set(new.feature_group) & set(old.feature_group))
    new, old = new.loc[new.feature_group.isin(groups)], old.loc[old.feature_group.isin(groups)]
    paired = new.merge(old, on=keys, how="outer", suffixes=("_new", "_old"), indicator=True)
    matched = paired._merge.eq("both")
    difference = (paired.y_pred_new - paired.y_pred_old).abs()
    return {
        "compared_groups": groups,
        "rows": int(matched.sum()),
        "unmatched_rows": int((~matched).sum()),
        "identical": bool(matched.all() and np.array_equal(paired.y_pred_new, paired.y_pred_old)),
        "max_abs_difference": float(difference.max()) if matched.any() else None,
    }


def _run(spec: dict, horizon: int, root: Path) -> dict:
    run_dir = root / spec["runs"][horizon]
    if not run_dir.exists():
        return {"horizon_months": horizon, "status": "pending"}
    group = spec["group"]
    manifest = json.loads((run_dir / "manifest.json").read_text())
    context = manifest["experiment"]
    if int(context["horizon_months"]) != horizon:
        raise SystemExit(f"{run_dir}: 예측 기간이 다릅니다.")
    metrics = pd.read_csv(run_dir / "metrics.csv")
    predictions = pd.read_csv(run_dir / "predictions.csv", dtype={"gu_code": str})
    groups = [g for g in ("G0", group, "B0", "baseline") if g in set(metrics.feature_group)]
    output = {
        "horizon_months": horizon,
        "run_id": manifest["run_id"],
        "train_end": str(metrics.train_end.iloc[0]),
        "test_start": str(metrics.test_start.iloc[0]),
        "test_end": str(metrics.test_end.iloc[0]),
        "test_months": int(context["test_months"]),
        "n_test": int(metrics.n_test.iloc[0]),
        "features": {g: context["features"][g] for g in ("G0", group) if g in context["features"]},
        "mae": metrics.loc[
            metrics.feature_group.isin(groups),
            ["model", "feature_group", "mae_pp", "rmse_pp", "r2"],
        ].to_dict(orient="records"),
    }
    if group not in context["features"]:
        output["status"] = "omitted_by_coverage_rule"
        return output
    output["status"] = "computed"
    seed = int(context["seed"])
    vs_mean = paired_error_differences(predictions, block_months=horizon, seed=seed)
    output[f"{group}_minus_G0"] = _trim(
        compare_runs(
            predictions, predictions, group_a="G0", group_b=group, block_months=horizon, seed=seed
        )["models"]
    )
    output[f"{group}_minus_mean"] = _trim(
        [row for row in vs_mean["models"] if row["feature_group"] == group]
    )
    output[f"{group}_minus_B0"] = _trim(
        compare_runs(
            predictions, predictions, group_a="B0", group_b=group, block_months=horizon, seed=seed
        )["models"]
    )
    # Supplementary (not in appendix E): G0 against the mean, from the same computation.
    output["G0_minus_mean_supplementary"] = _trim(
        [row for row in vs_mean["models"] if row["feature_group"] == "G0"]
    )
    reference = root / spec["references"][horizon]
    if reference.exists():
        output["identity_check"] = {
            "reference_run": reference.name,
            "holdout": _identity(
                predictions, pd.read_csv(reference / "predictions.csv", dtype={"gu_code": str})
            ),
        }
        rolling_new, rolling_old = (
            path / "rolling_audit/predictions.csv" for path in (run_dir, reference)
        )
        if rolling_new.exists() and rolling_old.exists():
            new = pd.read_csv(rolling_new, dtype={"gu_code": str})
            old = pd.read_csv(rolling_old, dtype={"gu_code": str})
            # Fold numbers are part of the key in the rolling audit.
            new["month"] = new.fold.astype(str) + ":" + new.month
            old["month"] = old.fold.astype(str) + ":" + old.month
            output["identity_check"]["rolling_audit"] = _identity(new, old)
    output["metrics_sha256"] = hashlib.sha256((run_dir / "metrics.csv").read_bytes()).hexdigest()
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/opinion_only.json")
    )
    args = parser.parse_args()
    measures = [
        {
            "measure": spec["measure"],
            "label": spec["label"],
            "opinion_group": spec["group"],
            "horizons": [_run(spec, h, args.artifacts) for h in spec["runs"]],
        }
        for spec in _MEASURES
    ]
    payload = {
        "schema": "opinion_only.v1",
        "protocol": "docs/improvement-protocol.md 부록 E",
        "status": "exploratory",
        "notice": (
            "시험 기간을 이미 확인한 뒤의 탐색적 분석입니다. G0은 구 더미만, N은 G0에 뉴스 방향·"
            "건수를, Yo는 G0에 YouTube 댓글 방향·건수·가용 여부를 더한 변수군입니다. 차이는 같은 "
            "모델의 절대오차(또는 과거 평균의 절대오차)를 뺀 월평균이며 음수는 N·Yo 쪽 오차가 "
            "작음을 뜻합니다. 블록 길이는 예측 기간, seed 42이며 비중첩 블록이 5개 미만이면 "
            "신뢰구간을 보류합니다. 다중 비교를 보정하지 않았고 비교한 모든 모델을 공개합니다. "
            "G0_minus_mean_supplementary는 부록 E에 없는 보조 기록입니다."
        ),
        "settings": {
            "news": "시험 시작 2022-01, 공표 지연 1개월, 6·12·24개월, rolling 5회(6개월) 동시 실행",
            "youtube": "시험 시작 2023-07, 기준 월 2020-01부터, 공표 지연 1개월, 6·12개월",
            "models": "선형회귀·랜덤포레스트·XGBoost 기존 고정 설정",
        },
        "deviations": [],
        "llm_excluded": (
            "부록 K에 따라 뉴스·YouTube LLM 지수 그룹은 제외했고, 뉴스 위치 지수 그룹은 분류 모델 "
            "제목 점수로 다시 실행했습니다."
        ),
        "measures": measures,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"여론 변수만 모델 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
