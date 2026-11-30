"""Package improvement-protocol appendix H items 1-5 (formal tests, direction, N on the
location panel, B0v news attention, B0g Gangnam spillover).

Appendix K: LLM measures are excluded; the location measure is the classifier location index
(seoul-newskl) and the legal-dong classifier index (seoul-newskd) is added.

Aggregates only. Exploratory: the test period was already seen, no multiple-comparison
correction, every computed comparison is reported.
"""

import argparse
import importlib.util
import json
from pathlib import Path

import pandas as pd

from housing_workbench.forecast_tests import compare_forecasts, pesaran_timmermann
from housing_workbench.news_sentiment import compare_runs

_spec = importlib.util.spec_from_file_location(
    "package_opinion_only", Path(__file__).with_name("package_opinion_only.py")
)
_opinion = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_opinion)

_NEWS_RUNS = {
    "news_lexicon": {
        6: "seoul-horizon-h6-models",
        12: "seoul-horizon-h12-models",
        24: "seoul-full-news-v1-models",
    },
    "news_classifier": {h: f"seoul-newsk-h{h}-models" for h in (6, 12, 24)},
    "news_classifier_dong": {h: f"seoul-newskd-h{h}-models" for h in (6, 12, 24)},
    "news_classifier_location": {h: f"seoul-newskl-h{h}-models" for h in (6, 12, 24)},
}
_YOUTUBE_RUNS = {
    "youtube_proxy": {h: f"seoul-youtube-aux-v1-h{h}" for h in (6, 12)},
}
# seoul-feath-* ran on the LLM location panel; only tone-free groups are compared or shown.
_TONE_FREE = ["baseline", "S0", "B0", "B0v", "B0g"]
_MEAN = ("과거 평균", "baseline")
_DIFF_KEYS = (
    "model",
    "paired_rows",
    "mae_pp",
    "mean_error_difference_pp",
    "interpretation",
    "months",
    "block_months",
    "effective_nonoverlap_blocks",
    "ci_95",
    "status",
)


def _load(root: Path, run_id: str) -> tuple[pd.DataFrame, dict]:
    run = root / run_id
    predictions = pd.read_csv(run / "predictions.csv", dtype={"gu_code": str, "month": str})
    context = json.loads((run / "manifest.json").read_text())["experiment"]
    return predictions, context


def _rows(predictions: pd.DataFrame, model: str, group: str) -> pd.DataFrame:
    return predictions.loc[predictions.model.eq(model) & predictions.feature_group.eq(group)]


def _pair_tests(predictions, horizon, pairs, base) -> list[dict]:
    output = []
    for group, reference in pairs:
        if group not in set(predictions.feature_group) or reference not in set(
            predictions.feature_group
        ):
            continue
        for model in predictions.loc[predictions.feature_group.eq(group), "model"].unique():
            output.append(
                {
                    **base,
                    "model": model,
                    "group": group,
                    "reference_group": reference,
                    "nested": True,
                    **compare_forecasts(
                        _rows(predictions, model, group),
                        _rows(predictions, model, reference),
                        horizon=horizon,
                        nested=True,
                    ),
                }
            )
    return output


def _vs_mean(predictions, horizon, base) -> list[dict]:
    mean = _rows(predictions, *_MEAN)
    output = []
    for (model, group), rows in predictions.groupby(["model", "feature_group"], sort=False):
        if (model, group) == _MEAN:
            continue
        output.append(
            {
                **base,
                "model": model,
                "group": group,
                "reference": "과거 평균",
                "nested": False,
                **compare_forecasts(rows, mean, horizon=horizon, nested=False),
            }
        )
    return output


def _direction(predictions, base) -> list[dict]:
    return [
        {**base, "model": model, "group": group, **pesaran_timmermann(rows.y_pred, rows.y_true)}
        for (model, group), rows in predictions.groupby(["model", "feature_group"], sort=False)
    ]


def _count(rows: list[dict]) -> dict:
    """Rejections at 5%; DM is two-sided so it is split by the sign of the differential."""
    summary = {}
    for test in ("dm_squared", "dm_absolute", "cw_squared"):
        results = [row[test] for row in rows if test in row]
        computed = [r for r in results if r.get("status") == "computed"]
        entry = {"tests": len(results), "computed": len(computed)}
        if test.startswith("dm"):
            entry["reject_favoring_model"] = sum(
                r["reject_5pct"] and r["mean_loss_differential"] < 0 for r in computed
            )
            entry["reject_favoring_reference"] = sum(
                r["reject_5pct"] and r["mean_loss_differential"] > 0 for r in computed
            )
        else:
            entry["reject_favoring_larger_model"] = sum(r["reject_5pct"] for r in computed)
        summary[test] = entry
    return summary


def _summaries(rows: list[dict]) -> dict:
    output = {"all": _count(rows)}
    for horizon in sorted({row["horizon_months"] for row in rows}):
        output[f"h{horizon}"] = _count([row for row in rows if row["horizon_months"] == horizon])
    return output


def _trim(rows: list[dict]) -> list[dict]:
    return [{key: row[key] for key in _DIFF_KEYS if key in row} for row in rows]


def _feature_additions(root: Path, horizon: int) -> dict:
    run_id, reference = f"seoul-feath-h{horizon}", f"seoul-newskl-h{horizon}-models"
    if not (root / run_id).exists():
        return {"horizon_months": horizon, "status": "pending"}
    predictions, context = _load(root, run_id)
    predictions = predictions.loc[predictions.feature_group.isin(_TONE_FREE)]
    metrics = pd.read_csv(root / run_id / "metrics.csv")
    seed = int(context["seed"])
    output = {
        "horizon_months": horizon,
        "run_id": run_id,
        "status": "computed",
        "test_months": int(context["test_months"]),
        "n_test": int(metrics.n_test.iloc[0]),
        "features": {g: context["features"][g] for g in ("B0v", "B0g")},
        "feature_definitions": {
            "B0v": context["news_attention_feature"],
            "B0g": context["gangnam_spillover_feature"],
        },
        "mae": metrics.loc[
            metrics.feature_group.isin(["baseline", "B0", "B0v", "B0g"]),
            ["model", "feature_group", "mae_pp", "rmse_pp"],
        ].to_dict(orient="records"),
    }
    for group in ("B0v", "B0g"):
        output[f"{group}_minus_B0"] = _trim(
            compare_runs(
                predictions,
                predictions,
                group_a="B0",
                group_b=group,
                block_months=horizon,
                seed=seed,
            )["models"]
        )
    reference_predictions, _ = _load(root, reference)
    output["identity_check"] = {
        "reference_run": reference,
        "holdout": _opinion._identity(predictions, reference_predictions),
    }
    new = pd.read_csv(root / run_id / "rolling_audit/predictions.csv", dtype={"gu_code": str})
    old = pd.read_csv(root / reference / "rolling_audit/predictions.csv", dtype={"gu_code": str})
    new = new.loc[new.feature_group.isin(_TONE_FREE)]
    new["month"] = new.fold.astype(str) + ":" + new.month
    old["month"] = old.fold.astype(str) + ":" + old.month
    output["identity_check"]["rolling_audit"] = _opinion._identity(new, old)
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/appendix_h_core.json")
    )
    args = parser.parse_args()
    news_vs_b0, y1_vs_b1, vs_mean, direction = [], [], [], []
    for family, runs, pairs in (
        ("news", _NEWS_RUNS, [("B1", "B0"), ("B2", "B0")]),
        ("youtube", _YOUTUBE_RUNS, [("Y1", "B1")]),
    ):
        for measure, by_horizon in runs.items():
            for horizon, run_id in by_horizon.items():
                predictions, context = _load(args.artifacts, run_id)
                if int(context["horizon_months"]) != horizon:
                    raise SystemExit(f"{run_id}: 예측 기간이 다릅니다.")
                base = {"measure": measure, "horizon_months": horizon, "run_id": run_id}
                target = news_vs_b0 if family == "news" else y1_vs_b1
                target.extend(_pair_tests(predictions, horizon, pairs, base))
                vs_mean.extend(_vs_mean(predictions, horizon, base))
                direction.extend(_direction(predictions, base))
    opinion_spec = {
        "runs": {h: f"seoul-oponly-news-kloc-h{h}" for h in (6, 12, 24)},
        "group": "N",
        "references": {h: f"seoul-newskl-h{h}-models" for h in (6, 12, 24)},
    }
    payload = {
        "schema": "appendix_h_core.v1",
        "protocol": "docs/improvement-protocol.md 부록 H 1–5 (커밋 d3fcc2f, 실행 전 고정)",
        "status": "exploratory",
        "notice": (
            "시험 기간을 이미 확인한 뒤의 탐색적 분석입니다. 다중 비교를 보정하지 않았고 계산한 "
            "모든 비교를 공개합니다. 손실 차이는 모델 손실에서 기준 손실을 뺀 값을 월마다 구 "
            "평균한 시계열이며, 음수는 모델 쪽 오차가 작음을 뜻합니다."
        ),
        "conventions": {
            "loss_differential": "d_t = 구 평균(L(모델) − L(기준)), 월 t는 예측 기준 월",
            "diebold_mariano": (
                "양측 검정; Newey–West(Bartlett) 장기분산, 시차 = 예측 기간 − 1, 분모 T; "
                "HLN 보정 sqrt((T + 1 − 2h + h(h − 1)/T)/T), t(T − 1) 분포; 제곱·절대 오차"
            ),
            "clark_west": (
                "단측(큰 모델 MSPE가 작다); 월 구 평균 f_t = e_작은² − (e_큰² − (ŷ_작은 − ŷ_큰)²); "
                "Newey–West 시차 = 예측 기간 − 1; 표준정규 기각역; 중첩 쌍(B1⊃B0, B2⊃B0, Y1⊃B1)만"
            ),
            "direction": (
                "상승 = 값 > 0; 적중률과 Pesaran–Timmermann(1992) 단측 검정을 구·월 행 전체로 계산; "
                "'항상 상승' 적중률 = 실제 상승 비율; 예측 방향이 하나뿐이면 PT 미정의"
            ),
            "block_ci": "블록 = 예측 기간, seed 42, 비중첩 블록 5개 미만이면 보류 (부록 E와 같음)",
            "b0v": "news_attention = log(news_count / 직전 12개월 news_count 평균), 기준 월 제외",
            "b0g": "강남·서초·송파의 기준 월 ret_6m·ret_12m 평균 (B0 시차 변수와 같은 관측 시점)",
        },
        "deviations": [
            "Clark–West는 제곱오차(MSPE)에만 정의되어 있어 절대오차는 DM으로만 보고합니다. "
            "부록 H의 '제곱오차와 절대오차를 모두 보고'는 DM에 적용했습니다.",
            "Pesaran–Timmermann 검정은 관측 독립을 가정하지만 구·월 행은 기간 중첩과 구 간 상관으로 "
            "독립이 아닙니다. 부록 H가 단위를 정하지 않아 구·월 행 전체를 썼으며 p값은 낙관적입니다.",
            "24개월 예측은 T = 34개월에 HAC 시차 23이라 장기분산 추정이 불안정하고 HLN 보정이 "
            "매우 큽니다. 계산은 고정 설정대로 했으며 해석에 주의가 필요합니다.",
            "B0v·B0g 실행(seoul-feath-*)은 부록 H 당시 위치 개체명 패널에서 돌렸습니다. 이 패널의 "
            "news_count는 분류 모델 위치 패널과 같고 B0v·B0g는 방향 점수를 쓰지 않으므로 다시 "
            "학습하지 않았으며, 방향 점수가 들어간 B1 행은 공개하지 않습니다. 같은 변수군 예측은 "
            "seoul-newskl과 비교합니다.",
        ],
        "llm_excluded": (
            "부록 K에 따라 LLM 라벨 뉴스 지수와 YouTube LLM 지수는 제외하고 분류 모델 지수(구 이름·"
            "법정동·위치 개체명)로 다시 계산했습니다."
        ),
        "formal_tests": {
            "news_vs_b0": {"summary": _summaries(news_vs_b0), "tests": news_vs_b0},
            "y1_vs_b1": {"summary": _summaries(y1_vs_b1), "tests": y1_vs_b1},
            "vs_mean": {"summary": _summaries(vs_mean), "tests": vs_mean},
        },
        "direction": direction,
        "opinion_only_location": {
            "panel": "seoul-newskl-v1-panel",
            "settings": "train --opinion-only --feature-ablation, 시험 시작 2022-01, rolling 5회(6개월)",
            "horizons": [_opinion._run(opinion_spec, h, args.artifacts) for h in (6, 12, 24)],
        },
        "feature_additions": {
            "panel": "seoul-newsloc-v1-panel (news_count는 seoul-newskl-v1-panel과 같음)",
            "settings": (
                "train --news-attention-feature --gangnam-spillover-feature --feature-ablation, "
                "시험 시작 2022-01, rolling 5회(6개월)"
            ),
            "horizons": [_feature_additions(args.artifacts, h) for h in (6, 12, 24)],
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"부록 H 1–5 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
