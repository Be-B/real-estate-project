"""Package appendix J (broadened query + local title classifier J1, body-excerpt tone J2).

uv run --all-extras python scripts/package_appendix_j.py
"""

import argparse
import importlib.util
import json
from pathlib import Path

import pandas as pd

from housing_workbench.forecast_tests import compare_forecasts
from housing_workbench.signal_search import compare, identity

ROOT = Path(__file__).resolve().parents[1]
ART = Path("artifacts")
WIDE = Path("data/raw/bigkinds-wide")
INDEX = Path("data/processed/wide-news-v1")
LLM_ABANDONED = Path("data/processed/llm-tone-wide-v1")
MEASURES = {"J1": "widet", "J2": "wideb"}
REFERENCE = "seoul-newskl-h{h}-models"
NO_NEWS_GROUPS = ["baseline", "S0", "B0"]


def _helper():
    spec = importlib.util.spec_from_file_location(
        "package_news_classifier", ROOT / "scripts" / "package_news_classifier.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pred(path: Path) -> pd.DataFrame:
    return pd.read_csv(path / "predictions.csv", dtype={"gu_code": str, "month": str})


def _round(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {k: _round(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_round(v) for v in value]
    return value


def _horizon(helper, measure: str, horizon: int) -> dict:
    run = MEASURES[measure]
    models = ART / f"seoul-{run}-h{horizon}-models"
    reference = ART / REFERENCE.format(h=horizon)
    block = helper._horizon(horizon, models, ART / f"seoul-{run}-h{horizon}-research", reference)
    new, old = _pred(models), _pred(reference)
    vs_b0 = {(r["model"], r["feature_group"]): r for r in block.pop("classifier_vs_b0")}
    block["vs_b0"] = []
    for group in ("B1", "B2"):
        if group not in set(new.feature_group):
            continue
        for row in compare(new, group=group, reference="B0", horizon=horizon, block=horizon):
            ci = vs_b0.get((row["model"], group), {})
            block["vs_b0"].append(
                {
                    "model": row["model"],
                    "feature_group": group,
                    "reference_group": "B0",
                    "mean_error_difference_pp": row["diff"],
                    "ci_95": row["ci_95"],
                    "status": row["ci_status"],
                    "mae_b0": row["mae_reference"],
                    "mae_news": row["mae_model"],
                    "research_ci_95": ci.get("ci_95"),
                    "dm_hln_p_absolute": row["dm_p"],
                    "dm_hln_p_squared": row["dm_squared_p"],
                }
            )
    vs_ref = block.pop("classifier_vs_lexicon")
    for row in vs_ref:
        g, m = row["feature_group"], row["model"]
        tests = compare_forecasts(
            new.loc[new.model.eq(m) & new.feature_group.eq(g)],
            old.loc[old.model.eq(m) & old.feature_group.eq(g)],
            horizon=horizon,
            nested=False,
        )
        row["reference_group"] = f"{g} 기존 검색어 분류기 위치 지수(seoul-newskl)"
        row["dm_hln_p_absolute"] = tests["dm_absolute"]["p_value"]
    block["vs_existing_location_index"] = vs_ref
    block["vs_mean_baseline"] = block.pop("classifier_vs_mean_baseline")
    block["news_mae"] = [
        {
            "model": r["model"],
            "feature_group": r["feature_group"],
            "mae_pp_existing_location": r["mae_pp_lexicon"],
            "mae_pp_new": r["mae_pp_classifier"],
        }
        for r in block["news_mae"]
    ]
    block["identity_check"] = {
        "run": models.name,
        "reference_run": reference.name,
        **identity(new, old, groups=NO_NEWS_GROUPS),
    }
    return block


def _download() -> dict:
    sidecars = [json.loads(p.read_text()) for p in sorted(WIDE.glob("NewsResult_*.json"))]
    months = sorted({s["start"][:6] for s in sidecars})
    overlap = json.loads((INDEX / "overlap.json").read_text())
    return {
        "query": sidecars[0]["query"],
        "files": len(sidecars),
        "months": len(months),
        "split_months": sorted(
            {m for m in months if sum(s["start"][:6] == m for s in sidecars) > 1}
        ),
        "ui_count_total": sum(s["expected"] for s in sidecars),
        "rows_total": sum(s["rows"] for s in sidecars),
        "all_rows_match_ui": all(s["checks"]["rows_match"] for s in sidecars),
        "rows_with_body": sum(s["checks"]["rows_with_body"] for s in sidecars),
        "rows_with_locations": sum(s["checks"]["rows_with_locations"] for s in sidecars),
        "body_excerpt_chars": sidecars[0]["body_scores"]["excerpt_chars"],
        "body_scorer_max_tokens": sidecars[0]["body_scores"]["max_tokens"],
        "overlap_with_original_query": overlap,
        "projection": sidecars[0]["projection"],
    }


def _title_scoring() -> dict:
    meta = json.loads((INDEX / "title_scores_private.json").read_text())
    estimate = json.loads((LLM_ABANDONED / "estimate.json").read_text())
    return {
        "method": "pinned local classifier of appendix 2 on every title (no LLM)",
        "titles": meta["titles"],
        "scored": meta["scored"],
        "max_tokens": meta["max_tokens"],
        "abandoned_llm_batch": {
            "note": (
                "J1 원안의 Sonnet 배치(새 제목 361,544건)는 제출 후 팀이 LLM 미사용을 결정하기 전에 "
                "처리가 끝나 비용이 발생했으나, 결과는 내려받지도 분석에 쓰지도 않았습니다."
            ),
            "titles": estimate["titles"],
            "estimated_usd": estimate["estimated_usd"],
            "results_retrieved": False,
        },
    }


def _index(measure: str) -> dict:
    s = json.loads((INDEX / measure / "summary.json").read_text())
    return {
        "measurement": s["measurement"],
        "tone_method": s["tone_method"],
        "match": s["match"],
        "scored_articles": s["index_after"]["scored"],
        "unscored_articles": s["index_after"]["unscored"],
        "seoul_fallback_share_title_only": s["index_before"]["seoul_fallback_share"],
        "seoul_fallback_share": s["index_after"]["seoul_fallback_share"],
        "index_stats": s["index_stats"],
        "index_sha256": s["files"]["district_month_index.csv"]["sha256"],
    }


def _placebo(measure: str) -> dict:
    data = json.loads((INDEX / f"placebo_{MEASURES[measure]}_h6.json").read_text())
    shuffled = {}
    for item in data["shuffled"]:
        for row in item["comparisons"]:
            shuffled.setdefault(row["model"], []).append(
                {
                    "seed": item["seed"],
                    "diff": row["diff"],
                    "ci_95": row["ci_95"],
                    "dm_p": row["dm_p"],
                }
            )
    return {
        "placebo": data["placebo"],
        "horizon_months": 6,
        "feature_group": "B1",
        "replay_identity": data["replay_identity"],
        "models": [
            {
                "model": row["model"],
                "original_diff": row["diff"],
                "original_ci_95": row["ci_95"],
                "shuffled": shuffled[row["model"]],
                "shuffled_seed42_diff": next(
                    s["diff"] for s in shuffled[row["model"]] if s["seed"] == 42
                ),
                "shuffled_mean_diff": sum(s["diff"] for s in shuffled[row["model"]])
                / len(shuffled[row["model"]]),
            }
            for row in data["original"]
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--deviations", type=Path, default=INDEX / "deviations.json")
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/appendix_j.json")
    )
    args = parser.parse_args()
    helper = _helper()
    results = {m: [_horizon(helper, m, h) for h in (6, 12, 24)] for m in MEASURES}
    identity_checks = [h["identity_check"] for m in results for h in results[m]]
    identity_checks += [
        {"run": f"placebo replay {m}", **_placebo(m)["replay_identity"]} for m in MEASURES
    ]
    payload = {
        "schema": "appendix_j.v1",
        "protocol": "docs/improvement-protocol.md#부록-j-검색어-확장과-본문-발췌-2026-11-29-결과-계산-전-고정",
        "status": "exploratory",
        "notice": (
            "시험 기간을 이미 본 뒤의 탐색적 분석이며 다중 비교 보정을 하지 않았습니다. 차이는 같은 "
            "모델의 월평균 절대오차 차이(%p, 음수가 개선)입니다. 방향 점수는 사람 검증 전 측정입니다."
        ),
        "conventions": {
            "test_start": "2022-01",
            "reporting_lag_months": 1,
            "block_bootstrap_seed": 42,
            "block_months": "= horizon",
            "dm": "Diebold–Mariano with Harvey–Leybourne–Newbold correction on monthly means",
            "reference_runs": "seoul-newskl-h{6,12,24}-models (original query, classifier title tone, appendix F primary location rule; appendix K)",
        },
        "download": _download(),
        "j1_title_scoring": _title_scoring(),
        "index": {"J1": _index("title"), "J2": _index("body")},
        "body_vs_title_classifier_correlation": json.loads(
            (INDEX / "correlation.json").read_text()
        ),
        "results": {
            m: {
                "runs": f"seoul-{MEASURES[m]}-h{{6,12,24}}-models",
                "horizons": results[m],
                "placebo_h6_b1": _placebo(m),
            }
            for m in MEASURES
        },
        "identity_checks": identity_checks,
        "deviations": json.loads(args.deviations.read_text()),
        "limitations": [
            "넓힌 검색어는 기사 수를 늘리지만 주택가격과 관련 없는 기사(대출·규제 일반 기사 등)도 더합니다.",
            "본문 발췌 점수는 기업 뉴스 호재·악재로 학습된 모델의 미검증 대리 지표이며, 가중치 공개가 "
            "시험 기간 이후입니다.",
            "제목 분류기도 기업 뉴스로 학습된 모델이라 집값 방향을 직접 재지 않으며 사람 검증 전입니다.",
            "B2의 토픽 피처는 넓힌 검색어 기사 제목으로 다시 학습되어 기존 위치 지수 대비 B2 차이에는 "
            "토픽 말뭉치 변화도 섞여 있습니다.",
        ],
        "original_text_public": False,
    }
    if not all(c.get("identical") for c in identity_checks):
        raise SystemExit("news-free predictions differ from the reference runs")
    args.output.write_text(
        json.dumps(_round(payload), ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"부록 J 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
