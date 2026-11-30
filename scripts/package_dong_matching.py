"""Package legal-dong district matching results (appendix D-2, re-run under appendix K).

Appendix K replaces the LLM title labels with the pinned local classifier title score; the
district assignment is unchanged. Aggregates only.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd

from housing_workbench.clustering import cluster_districts
from housing_workbench.plan_tests import (
    CLUSTER_TRAINING_END,
    panel_as_of_month,
    rq3_interaction_test,
)

ROOT = Path(__file__).resolve().parents[1]
PANELS = {
    "lexicon": Path("artifacts/seoul-full-news-v1-panel"),
    "classifier_gu_name": Path("artifacts/seoul-newsk-v1-panel"),
    "classifier_dong": Path("artifacts/seoul-newskd-v1-panel"),
}
NOTE = "부록 K: 30건 오배정 점검은 AI 에이전트가 판정했으므로 제외했습니다. 배정 정확도는 사람 점검 전입니다."
DEVIATIONS = [
    {
        "item": "matching",
        "protocol": "기사 제목에 법정동 이름이 그대로 나오면 해당 구 기사",
        "actual": (
            "법정동 이름 앞 글자가 한글 음절이면 매칭하지 않고, 같은 위치에서는 더 긴 이름(두 구 이상 "
            "이름 포함)이 우선합니다. 단순 부분 문자열 기준이면 동 이름 매칭 기사가 {plain}건, "
            "적용 기준은 {applied}건입니다."
        ),
        "reason": (
            "'면목동' 안의 '목동'(양천구), '압구정동' 안의 '정동'(중구)처럼 다른 동 이름 안에 든 "
            "글자열을 그 동의 언급으로 세지 않기 위해 구현 시 정한 규칙입니다(사전 설정에는 없음)."
        ),
    },
    {
        "item": "panel",
        "protocol": "news_count를 새 정의로 바꾼 패널",
        "actual": (
            "news_count와 함께 같은 정의인 district_count, 방향 열(TONE_COLUMNS)을 바꾸고 "
            "seoul_count(서울 전체 기사 수)는 그대로 두었습니다."
        ),
        "reason": "district_count는 news_count와 같은 구 언급 수이고 서울 전체 기사 수는 매칭과 무관합니다.",
    },
]


def _classifier_module():
    spec = importlib.util.spec_from_file_location(
        "package_news_classifier", ROOT / "scripts/package_news_classifier.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rq3() -> dict:
    lexicon = pd.read_csv(PANELS["lexicon"] / "district_month.csv", dtype={"gu_code": str})
    clustering = cluster_districts(lexicon, training_end=CLUSTER_TRAINING_END, seed=42)
    assignments = pd.DataFrame(clustering["assignments"])
    runs = []
    for measure in ("classifier_dong", "classifier_gu_name"):
        directory = PANELS[measure]
        panel = pd.read_csv(directory / "district_month.csv", dtype={"gu_code": str})
        manifest = json.loads((directory / "manifest.json").read_text())
        runs.append(
            {
                "measure": measure,
                "role": "rerun" if measure == "classifier_dong" else "reference",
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index-dir", type=Path, default=Path("data/processed/dong-matching-v1"))
    parser.add_argument("--k-dir", type=Path, default=Path("data/processed/k-classifier-v1/k-dong"))
    parser.add_argument(
        "--dictionary", type=Path, default=Path("data/reference/seoul_dong_to_gu.csv")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/dong_matching.json")
    )
    args = parser.parse_args()
    helper = _classifier_module()
    # Assignment counts come from the D-2 run (tone-independent); index values from appendix K.
    summary = json.loads((args.index_dir / "summary.json").read_text())
    review = json.loads((args.index_dir / "fp_review.json").read_text())
    k = json.loads((args.k_dir / "summary.json").read_text())
    index_path = args.k_dir / "district_month_index.csv"
    if _sha256(index_path) != k["files"]["district_month_index.csv"]["sha256"]:
        raise SystemExit("district_month_index.csv checksum does not match summary.json")
    if k["coverage"]["articles_with_district_mention"] != summary["match"]["with_district_after"]:
        raise SystemExit("appendix K dong assignment differs from the D-2 assignment")
    if _sha256(args.dictionary) != summary["dictionary"]["sha256"]:
        raise SystemExit("dictionary checksum does not match summary.json")
    ambiguous = pd.read_csv(args.dictionary.with_name("seoul_dong_ambiguous.csv"))
    match = summary["match"]
    horizons = []
    for horizon in (24, 6, 12):
        block = helper._horizon(
            horizon,
            Path(f"artifacts/seoul-newskd-h{horizon}-models"),
            Path(f"artifacts/seoul-newskd-h{horizon}-research"),
            Path(f"artifacts/seoul-newsk-h{horizon}-models"),
        )
        block["dong_vs_b0"] = block.pop("classifier_vs_b0")
        block["dong_vs_gu_name"] = [
            {**row, "reference_group": f"{row['feature_group']} 분류 모델 지수(구 이름만)"}
            for row in block.pop("classifier_vs_lexicon")
        ]
        block["dong_vs_mean_baseline"] = block.pop("classifier_vs_mean_baseline")
        block["news_mae"] = [
            {
                "model": r["model"],
                "feature_group": r["feature_group"],
                "mae_pp_gu_name": r["mae_pp_lexicon"],
                "mae_pp_dong": r["mae_pp_classifier"],
            }
            for r in block["news_mae"]
        ]
        horizons.append(block)
    deviations = [dict(item) for item in DEVIATIONS]
    deviations[0]["actual"] = deviations[0]["actual"].format(
        plain=summary["match_plain_substring_articles"], applied=match["with_dong_match"]
    )
    payload = {
        "schema": "dong_matching.v1",
        "protocol": "docs/improvement-protocol.md#부록-d-약점-보완-분석-2026-11-28-결과-계산-전-고정",
        "item": "D-2 동 이름으로 구 매칭 확장",
        "status": "exploratory",
        "notice": (
            "시험 기간을 이미 본 뒤의 탐색적 분석입니다. 방향 점수는 고정 한국어 분류 모델의 제목 "
            "점수(로컬 추론, 사람 검증 전)이며, 차이는 같은 모델의 절대오차 차이(음수가 개선)입니다."
        ),
        "llm_excluded": "부록 K에 따라 LLM 라벨 지수 결과는 제외했습니다.",
        "tone_method": k["tone_method"],
        "matching_rule": summary["matching_rule"],
        "dictionary": {
            "source": "국토교통부 실거래 API 원본(매매·전월세) umdNm, 2014-01~2026-10",
            "path": str(args.dictionary),
            "sha256": summary["dictionary"]["sha256"],
            "names": summary["dictionary"]["names"],
            "ambiguous_excluded": summary["dictionary"]["ambiguous_excluded"],
            "ambiguous_names": [
                {"dong": r.dong, "gu_codes": r.gu_codes.split("|"), "rows": int(r.rows)}
                for r in ambiguous.itertuples()
            ],
        },
        "match": match,
        "false_positive_review": {
            "status": "excluded_appendix_k",
            "note": NOTE,
            "sample_size": review["sample_size"],
        },
        "seoul_fallback_share": {
            "before": k["index_before"]["seoul_fallback_share"],
            "after": k["index_after"]["seoul_fallback_share"],
            "district_rows_before": k["index_before"]["district_rows"],
            "district_rows_after": k["index_after"]["district_rows"],
            "rows": k["coverage"]["district_month_rows"],
        },
        "post_hoc_diagnostic": {
            key: summary["post_hoc_diagnostic"][key]
            for key in ("status", "dropped_names", "articles_matching_dropped_names")
        },
        "index_stats": k["index_stats"],
        "horizons": horizons,
        "rq3_primary_rerun": _rq3(),
        "deviations": deviations,
        "limitations": [
            "제외된 두 구 이상 이름 8개 중 6개는 다른 구 원본 행이 1~10건뿐이지만 사전 설정대로 제외했습니다.",
            "'중동'(중동 지역), '합동'(합동 단속·훈련), '정동'(인명 등)처럼 장소가 아닌 뜻으로 자주 쓰이는 "
            "이름도 사전 설정상 매칭에 포함됩니다. 사후 서술값은 post_hoc_diagnostic에 있습니다.",
            "구 기사 10건 이상 규칙은 그대로이므로 서울 값 대체 비율은 여전히 높습니다.",
        ],
        "original_text_public": False,
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"동 매칭 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
