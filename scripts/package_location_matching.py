"""Package BigKinds location-entity district assignment results (appendix F): aggregates only."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd

from housing_workbench.clustering import cluster_districts
from housing_workbench.news_inference import paired_news_gain
from housing_workbench.plan_tests import (
    CLUSTER_TRAINING_END,
    panel_as_of_month,
    rq3_interaction_test,
)

ROOT = Path(__file__).resolve().parents[1]
PANELS = {
    "lexicon": Path("artifacts/seoul-full-news-v1-panel"),
    "llm_gu_name": Path("artifacts/seoul-newsl-v1-panel"),
    "llm_location": Path("artifacts/seoul-newsloc-v1-panel"),
}
NO_NEWS_GROUPS = ["baseline", "S0", "B0"]
REDOWNLOAD_PERIODS = ["2017Q4", "2018Q3", "2019Q4"]
DEVIATIONS = [
    {
        "item": "data",
        "protocol": "파일마다 UI 건수와 행 수·기사 식별자 집합이 기존 파일과 같은지 확인",
        "actual": (
            "54개 기간 중 3개({periods})의 재다운로드에 기존에 없던 기사 2~3건이 새로 있었습니다 "
            "(새 기사 합계 {new}건, 기존 기사 누락 0건). 투영에는 기존 기사 집합만 남기고 새 기사는 "
            "버렸습니다."
        ),
        "reason": (
            "빅카인즈가 수집 이후 기사를 추가 색인한 것으로 보이며, 기존 제목·LLM 라벨과 같은 기사 "
            "집합을 유지하기 위해서입니다."
        ),
    },
    {
        "item": "panel",
        "protocol": "주 규칙 지수로 B1·B2를 다시 평가",
        "actual": (
            "news_count와 같은 정의인 district_count, 방향 열(TONE_COLUMNS)을 바꾸고 "
            "seoul_count(서울 전체 기사 수)는 그대로 두었습니다(부록 D-2 패널과 같은 방식)."
        ),
        "reason": "district_count는 news_count와 같은 구 기사 수이고 서울 전체 기사 수는 배정과 무관합니다.",
    },
    {
        "item": "matching",
        "protocol": "기존 제목 기반 매칭(구 이름 ∪ 법정동)과 합집합",
        "actual": (
            "제목 매칭에는 부록 D-2 구현 규칙(법정동 이름 앞 글자가 한글 음절이면 제외, 같은 위치는 "
            "긴 이름 우선)을 그대로 썼습니다. 위치 개체명은 쉼표로 나눈 각 항목이 이름과 정확히 같을 "
            "때만 셉니다."
        ),
        "reason": "부록 D-2와 같은 제목 배정을 유지하기 위해서입니다.",
    },
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _classifier_module():
    spec = importlib.util.spec_from_file_location(
        "package_news_classifier", ROOT / "scripts/package_news_classifier.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _identity(new_models: Path, reference: Path) -> dict:
    """News-free groups must reproduce the title-only LLM run exactly."""
    keys = ["model", "feature_group", "gu_code", "month"]
    frames = []
    for directory in (new_models, reference):
        frame = pd.read_csv(directory / "predictions.csv", dtype={"gu_code": str, "month": str})
        frames.append(frame.loc[frame.feature_group.isin(NO_NEWS_GROUPS)].sort_values(keys))
    new, old = (f.reset_index(drop=True) for f in frames)
    same = len(new) == len(old) and new[keys].equals(old[keys])
    max_abs = float((new.y_pred - old.y_pred).abs().max()) if same else None
    return {
        "run": new_models.name,
        "reference_run": reference.name,
        "feature_groups": NO_NEWS_GROUPS,
        "rows": int(len(new)),
        "identical_keys": bool(same),
        "max_abs_prediction_difference": max_abs,
        "equal": bool(same and max_abs == 0.0 and (new.y_true == old.y_true).all()),
    }


def _rq3() -> dict:
    lexicon = pd.read_csv(PANELS["lexicon"] / "district_month.csv", dtype={"gu_code": str})
    clustering = cluster_districts(lexicon, training_end=CLUSTER_TRAINING_END, seed=42)
    assignments = pd.DataFrame(clustering["assignments"])
    runs = []
    for measure in ("llm_location", "llm_gu_name"):
        directory = PANELS[measure]
        panel = pd.read_csv(directory / "district_month.csv", dtype={"gu_code": str})
        manifest = json.loads((directory / "manifest.json").read_text())
        runs.append(
            {
                "measure": measure,
                "role": "rerun" if measure == "llm_location" else "reference",
                "panel_run_id": manifest["run_id"],
                "panel_sha256": _sha256(directory / "district_month.csv"),
                **rq3_interaction_test(
                    panel, assignments, horizon=24, as_of_month=panel_as_of_month(manifest)
                ),
            }
        )
    return {
        "model": "target ~ news_tone × C(type) + price_per_m2 + jeonse_ratio + base_rate + trade_cnt + ret_12m",
        "clustering": {
            "training_end": clustering["training_end_actual"],
            "seed": clustering["seed"],
            "selected_k": clustering["selected_k"],
            "feature_digest_sha256": clustering["feature_digest_sha256"],
            "source_panel": "seoul-full-news-v1-panel (부록 C-1과 같은 유형)",
        },
        "runs": runs,
    }


def _index_block(summary: dict) -> dict:
    if (
        _sha256(Path(summary["_dir"]) / "district_month_index.csv")
        != (summary["files"]["district_month_index.csv"]["sha256"])
    ):
        raise SystemExit("district_month_index.csv checksum does not match summary.json")
    return {
        "rule": summary["rule"],
        "matching_rule": summary["matching_rule"],
        "match": summary["match"],
        "seoul_fallback_share": summary["index_after"]["seoul_fallback_share"],
        "district_rows": summary["index_after"]["district_rows"],
        "index_stats": summary["index_stats"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index-root", type=Path, default=Path("data/processed/location-v1"))
    parser.add_argument("--locations", type=Path, default=Path("data/raw/bigkinds-loc"))
    parser.add_argument(
        "--title-only-summary",
        type=Path,
        default=Path("data/processed/dong-matching-v1/summary.json"),
    )
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/location_matching.json")
    )
    args = parser.parse_args()
    helper = _classifier_module()
    summaries = {}
    for rule in ("primary", "secondary"):
        directory = args.index_root / rule
        summaries[rule] = {
            **json.loads((directory / "summary.json").read_text()),
            "_dir": str(directory),
        }
    review = json.loads((args.index_root / "primary" / "fp_review.json").read_text())
    title_only = json.loads(args.title_only_summary.read_text())
    sidecars = [json.loads(p.read_text()) for p in sorted(args.locations.glob("NewsResult_*.json"))]
    changed = [s for s in sidecars if s["checks"]["ids_only_new"]]
    if any(s["checks"]["ids_only_earlier"] for s in sidecars):
        raise SystemExit("a re-downloaded period is missing earlier articles")

    horizons = []
    for horizon in (24, 6, 12):
        models = Path(f"artifacts/seoul-newsloc-h{horizon}-models")
        reference = Path(f"artifacts/seoul-newsl-h{horizon}-models")
        block = helper._horizon(
            horizon, models, Path(f"artifacts/seoul-newsloc-h{horizon}-research"), reference
        )
        block["location_vs_b0"] = block.pop("classifier_vs_b0")
        block["location_vs_llm_title"] = [
            {**row, "reference_group": f"{row['feature_group']} LLM 지수(제목 구 이름만)"}
            for row in block.pop("classifier_vs_lexicon")
        ]
        block["location_vs_mean_baseline"] = block.pop("classifier_vs_mean_baseline")
        block["news_mae"] = [
            {
                "model": r["model"],
                "feature_group": r["feature_group"],
                "mae_pp_llm_title": r["mae_pp_lexicon"],
                "mae_pp_llm_location": r["mae_pp_classifier"],
            }
            for r in block["news_mae"]
        ]
        block["identity_check"] = _identity(models, reference)
        horizons.append(block)

    secondary_models = Path("artifacts/seoul-newsloc2-h6-models")
    secondary_gain = paired_news_gain(
        pd.read_csv(secondary_models / "predictions.csv", dtype={"gu_code": str, "month": str}),
        horizon=6,
        seed=42,
    )
    secondary_vs_b0 = [helper._pick(row, helper._CI_KEYS) for row in secondary_gain["comparisons"]]
    identity = [h["identity_check"] for h in horizons]
    identity.append(_identity(secondary_models, Path("artifacts/seoul-newsl-h6-models")))
    if not all(item["equal"] for item in identity):
        raise SystemExit("news-free predictions differ from the title-only LLM runs")

    deviations = [dict(item) for item in DEVIATIONS]
    deviations[0]["actual"] = deviations[0]["actual"].format(
        periods=", ".join(REDOWNLOAD_PERIODS),
        new=sum(s["checks"]["ids_only_new"] for s in changed),
    )
    deviations[0]["redownload_checks"] = [
        {
            "period": f"{s['start']}-{s['end']}",
            "expected_rows": s["checks"]["expected_rows"],
            "rows": s["checks"]["rows"],
            "ids_only_new": s["checks"]["ids_only_new"],
            "ids_only_earlier": s["checks"]["ids_only_earlier"],
            "kept_rows": s["checks"]["kept_rows"],
        }
        for s in changed
    ]
    primary = summaries["primary"]
    payload = {
        "schema": "location_matching.v1",
        "protocol": "docs/improvement-protocol.md#부록-f-빅카인즈-위치-개체명으로-구-배정-2026-11-29-결과-계산-전-고정",
        "item": "F 빅카인즈 위치 개체명으로 구 배정",
        "status": "exploratory",
        "notice": (
            "시험 기간을 이미 본 뒤의 탐색적 분석입니다. 방향 점수는 사람 검증 전의 LLM 라벨이며, "
            "차이는 같은 모델의 절대오차 차이(음수가 개선)이고 다중 비교 보정은 하지 않았습니다."
        ),
        "source": {
            "location_files": len(sidecars),
            "projection": "article_id and 위치 (location entities) only, private; originals deleted",
            "articles_with_location_field": primary["match"]["with_location_field"],
            "articles": primary["match"]["articles"],
        },
        "seoul_fallback_share": {
            "llm_title_gu_name": title_only["index_before"]["seoul_fallback_share"],
            "llm_title_gu_or_dong": primary["index_before"]["seoul_fallback_share"],
            "primary": primary["index_after"]["seoul_fallback_share"],
            "secondary": summaries["secondary"]["index_after"]["seoul_fallback_share"],
            "rows": primary["coverage"]["district_month_rows"],
        },
        "primary": _index_block(primary),
        "secondary": _index_block(summaries["secondary"]),
        "false_positive_review": {k: v for k, v in review.items() if k != "reviewed_at"},
        "horizons": horizons,
        "secondary_h6_vs_b0": {
            "run": secondary_models.name,
            "horizon_months": 6,
            "comparisons": secondary_vs_b0,
        },
        "identity_checks": identity,
        "rq3_primary_rerun": _rq3(),
        "deviations": deviations,
        "limitations": [
            "위치 개체명은 빅카인즈가 본문에서 자동 추출한 값이며, 기사 주제가 그 구가 아니어도 "
            "기자회견 장소·비교 지역처럼 본문에 나온 장소면 배정됩니다.",
            "주 규칙의 정식 이름 '중구'·'강서구'는 다른 시도에도 있고, '중동'은 중동 지역 뜻으로도 "
            "쓰입니다. 이 이름만으로 새로 배정된 기사 수는 false_positive_review.post_hoc_descriptive에 "
            "사후 서술값으로 있습니다.",
            "보조 규칙의 약칭(예: '강남', '강북')은 자치구가 아닌 넓은 권역을 뜻하는 경우가 많습니다.",
            "구 배정 기사가 크게 늘어 서울 값 대체가 거의 사라졌지만, 배정의 정확도는 30건 단일 "
            "검토자 점검뿐입니다.",
        ],
        "original_text_public": False,
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"위치 개체명 매칭 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
