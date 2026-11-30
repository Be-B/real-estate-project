"""Package improvement-protocol appendix I (pre-registered signal search, FDR 10%).

Aggregates only. Exploratory hypothesis generation: every comparison of the appendix is
reported, and one Benjamini–Hochberg correction covers all DM absolute-error p-values.
Run ``python -m housing_workbench.signal_search`` first, then
``--placebo-runs`` for the item 1-3 runs with an FDR survivor.

Appendix K: the location measure is the classifier location index (seoul-newskl) and the
topic tone uses classifier title scores; no LLM measure is in the family.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

from housing_workbench.artifacts import load_bundle
from housing_workbench.signal_search import (
    DISTRICT_GROUPS,
    H6_REFERENCES,
    MEASURES,
    REPORTING_LAG,
    SEED,
    TEST_START,
    benjamini_hochberg,
    compare,
    identity,
    run_specs,
    subgroup_labels,
)

FDR = 0.10
_H_MEASURES = {"location": "news_classifier_location", "lexicon": "news_lexicon"}


def _load(root: Path, run_id: str) -> tuple[pd.DataFrame, dict]:
    predictions = pd.read_csv(
        root / run_id / "predictions.csv", dtype={"gu_code": str, "month": str}
    )
    manifest = json.loads((root / run_id / "manifest.json").read_text())
    return predictions, manifest


def _new_runs(root: Path) -> tuple[list[dict], dict, dict]:
    rows, runs, topic = [], {}, None
    for spec in run_specs():
        predictions, manifest = _load(root, spec["run_id"])
        context = manifest["experiment"]
        if int(context["horizon_months"]) != spec["horizon"]:
            raise SystemExit(f"{spec['run_id']}: 예측 기간이 다릅니다.")
        runs[spec["run_id"]] = (spec, predictions, context)
        group = "B0topic" if spec.get("topic_tone") else "B1"
        if group not in context["features"]:
            raise SystemExit(f"{spec['run_id']}: {group} 변수군이 없습니다.")
        if spec.get("topic_tone"):
            topic = context["topic_tone_feature"]
        base = {
            "item": spec["item"],
            "measure": "classifier_topic_tone" if spec.get("topic_tone") else spec["measure"],
            "horizon_months": spec["horizon"],
            "target": spec["target"],
            "subgroup": "all",
            "run_id": spec["run_id"],
            "test_months": int(context["test_months"]),
        }
        for row in compare(
            predictions,
            group=group,
            reference="B0",
            horizon=spec["horizon"],
            block=spec["horizon"],
        ):
            rows.append({**base, **row})
    return rows, runs, topic


def _subgroups(root: Path) -> tuple[list[dict], dict]:
    rows, checks = [], {}
    for measure, run_id in H6_REFERENCES.items():
        predictions, manifest = _load(root, run_id)
        context = manifest["experiment"]
        if int(context["horizon_months"]) != 6 or manifest["parent_run_id"] != MEASURES[measure]:
            raise SystemExit(f"{run_id}: 6개월·{MEASURES[measure]} 실행이 아닙니다.")
        predictions = predictions.loc[predictions.feature_group.isin(["B0", "B1"])]
        labels = subgroup_labels(predictions, load_bundle(root / MEASURES[measure]).panel)
        b0 = predictions.feature_group.eq("B0")
        subsets = {
            **{name: labels.district_group.eq(name) for name in [*DISTRICT_GROUPS, "other"]},
            "regime_positive": labels.regime.eq("regime_positive"),
            "regime_negative": labels.regime.eq("regime_negative"),
        }
        checks[measure] = {
            "run_id": run_id,
            "rows_per_group": int(b0.sum()),
            "district_group_rows": {name: int((mask & b0).sum()) for name, mask in subsets.items()},
            "district_partition_complete": int(
                sum((subsets[n] & b0).sum() for n in [*DISTRICT_GROUPS, "other"])
            )
            == int(b0.sum()),
            "regime_excluded_rows": int((labels.regime.isna() & b0).sum()),
        }
        for name, mask in subsets.items():
            for row in compare(
                predictions.loc[mask], group="B1", reference="B0", horizon=6, block=6
            ):
                rows.append(
                    {
                        "item": 5,
                        "measure": measure,
                        "horizon_months": 6,
                        "target": "price",
                        "subgroup": name,
                        "run_id": run_id,
                        "test_months": int(context["test_months"]),
                        **row,
                    }
                )
        full = compare(predictions, group="B1", reference="B0", horizon=6, block=6)
        checks[measure]["full_sample"] = full
    return rows, checks


def _identity_checks(root: Path, runs: dict, subgroup_checks: dict) -> dict:
    output = {}
    spec, predictions, _ = runs["seoul-sig-ktopic-h6"]
    reference, _ = _load(root, H6_REFERENCES["location"])
    output["topic_run_vs_reference"] = {
        "reference_run": H6_REFERENCES["location"],
        **identity(predictions, reference, groups=["baseline", "B0", "B1"]),
    }
    cross = []
    for run_id, (spec, predictions, _) in runs.items():
        if spec["measure"] != "location" or spec.get("topic_tone"):
            continue
        twin = run_id.replace("-kloc", "-lex")
        cross.append(
            {
                "location_run": run_id,
                "lexicon_run": twin,
                **identity(predictions, runs[twin][1], groups=["baseline", "B0"]),
            }
        )
    output["b0_equal_across_measures"] = cross
    appendix_h = json.loads(Path("public_artifacts/current/appendix_h_core.json").read_text())
    earlier = {
        (row["measure"], row["model"]): row["dm_absolute"]["p_value"]
        for row in appendix_h["formal_tests"]["news_vs_b0"]["tests"]
        if row["horizon_months"] == 6 and row["group"] == "B1" and row["reference_group"] == "B0"
    }
    item5 = []
    for measure, check in subgroup_checks.items():
        for row in check.pop("full_sample"):
            previous = earlier.get((_H_MEASURES[measure], row["model"]))
            item5.append(
                {
                    "measure": measure,
                    "model": row["model"],
                    "full_sample_dm_p": row["dm_p"],
                    "appendix_h_dm_p": previous,
                    "equal": previous is not None and abs(previous - row["dm_p"]) < 1e-12,
                }
            )
    output["item5_full_sample_vs_appendix_h"] = item5
    output["all_identical"] = (
        output["topic_run_vs_reference"]["identical"]
        and all(row["identical"] for row in cross)
        and all(row["equal"] for row in item5)
    )
    return output


def _placebo(root: Path, survivors: list[dict]) -> dict:
    """Attach the within-district shuffle results for the runs with an FDR survivor."""
    needed = sorted({row["run_id"] for row in survivors if row["item"] in (1, 2, 3)})
    runs, by_comparison, missing = [], {}, []
    for run_id in needed:
        path = root / run_id / "placebo.json"
        if not path.exists():
            missing.append(run_id)
            continue
        data = json.loads(path.read_text())
        shuffled = {}
        for item in data["shuffled"]:
            for row in item["comparisons"]:
                shuffled.setdefault(row["model"], []).append(row["diff"])
        models = []
        for row in data["original"]:
            diffs = shuffled[row["model"]]
            passed = row["diff"] is not None and row["diff"] < 0 and row["diff"] < min(diffs)
            entry = {
                "model": row["model"],
                "original_diff": row["diff"],
                "shuffled_diffs": diffs,
                "shuffled_mean_diff": sum(diffs) / len(diffs),
                "shuffled_min_diff": min(diffs),
                "placebo_pass": bool(passed),
            }
            models.append(entry)
            by_comparison[f"{run_id}|{row['model']}"] = entry
        runs.append(
            {
                "run_id": run_id,
                "seeds": data["seeds"],
                "b0_replay_identity": data["b0_replay_identity"],
                "models": models,
            }
        )
    if missing:
        raise SystemExit(f"가짜 변수 검사 결과가 없습니다: {missing}")
    return {
        "rule": "placebo_pass = 원래 diff < 0 이고 다섯 번 섞은 diff의 최솟값보다 작음",
        "runs": runs,
        "by_comparison": by_comparison,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/signal_search.json")
    )
    args = parser.parse_args()
    rows, runs, topic = _new_runs(args.artifacts)
    subgroup_rows, subgroup_checks = _subgroups(args.artifacts)
    rows.extend(subgroup_rows)
    # Untestable comparisons stay in the family with p = 1 (conservative).
    p_values = [row["dm_p"] if row["dm_p"] is not None else 1.0 for row in rows]
    q_values = benjamini_hochberg(p_values)
    for row, q in zip(rows, q_values, strict=True):
        row["bh_q"] = float(q)
        row["survives_fdr_10pct"] = bool(q <= FDR)
        row["favors"] = (
            None
            if row["diff"] is None or row["diff"] == 0
            else row["group"]
            if row["diff"] < 0
            else row["reference_group"]
        )
    raw = [row for row in rows if row["dm_p"] is not None and row["dm_p"] < 0.05]
    survivors = [row for row in rows if row["survives_fdr_10pct"]]
    by_item = {}
    for item in sorted({row["item"] for row in rows}):
        subset = [row for row in rows if row["item"] == item]
        by_item[str(item)] = {
            "tests": len(subset),
            "raw_p_below_0_05": sum(r["dm_p"] is not None and r["dm_p"] < 0.05 for r in subset),
            "survive_fdr_10pct": sum(r["survives_fdr_10pct"] for r in subset),
        }
    placebo = _placebo(args.artifacts, survivors)
    for row in survivors:
        verdict = placebo["by_comparison"].get(f"{row['run_id']}|{row['model']}")
        row["placebo_pass"] = None if verdict is None else verdict["placebo_pass"]
    payload = {
        "schema": "signal_search.v1",
        "protocol": "docs/improvement-protocol.md 부록 I (커밋 8769b36, 실행 전 고정)",
        "status": "exploratory",
        "notice": (
            "가설 발굴용 신호 탐색입니다. 시험 기간을 이미 본 뒤의 분석이며, 부록 I의 모든 비교를 "
            "한 묶음으로 Benjamini–Hochberg FDR 10%로 보정했습니다. 보정 후 남은 결과도 확증이 "
            "아니라 새 자료로 확인할 가설입니다. 시도한 모든 비교를 공개합니다."
        ),
        "conventions": {
            "difference": (
                "diff = 같은 모델의 (뉴스 변수군 − B0) 절대오차를 월마다 구 평균한 뒤 월 평균; "
                "음수는 뉴스 변수군(B1·B0topic) 쪽 오차가 작음"
            ),
            "diebold_mariano": (
                "절대오차 손실 차이의 월 구 평균 시계열, 양측, Newey–West 시차 = 예측 기간 − 1, "
                "HLN 보정, t(T − 1) (housing_workbench.forecast_tests)"
            ),
            "block_ci": f"이동 블록 부트스트랩 95% CI, 블록 = 예측 기간, seed {SEED}, "
            "비중첩 블록 5개 미만·달력 공백이면 보류",
            "fdr": "Benjamini–Hochberg 단계 상향, 가족 = 아래 tests 전체, q ≤ 0.10이면 survives",
            "favors": "diff < 0이면 뉴스 변수군, diff > 0이면 B0",
            "common": f"시험 시작 {TEST_START}, 공표 지연 {REPORTING_LAG}개월, 시험 끝 = 성숙 라벨의 "
            "마지막 기준 월(자료 월 − 예측 기간 − 지연), 선형회귀·랜덤포레스트·XGBoost 고정 설정",
            "targets": {
                "price": "면적당 매매가 변동률(%)",
                "trade": "거래 수 로그 변화 × 100 (어느 한쪽이 0이면 결측·제외)",
                "jeonse": "면적당 전세가 변동률(%)",
            },
            "measures": {
                "location": "분류 모델 제목 점수·위치 개체명 지수 (seoul-newskl-v1-panel)",
                "lexicon": "감성 사전 지수 (seoul-full-news-v1-panel)",
                "classifier_topic_tone": "학습 기간 LDA 상위 4개 주제별 분류 모델 제목 점수 평균 (서울 월 단위)",
            },
            "subgroups": {
                "gangnam3": "강남·서초·송파",
                "mapo_yongsan_seongdong": "마포·용산·성동",
                "nowon_dobong_gangbuk": "노원·도봉·강북",
                "other": "나머지 16개 구",
                "regime_positive": "그 행 구의 기준 월 직전 12개월 변동률(ret_12m) > 0",
                "regime_negative": "그 행 구의 기준 월 ret_12m < 0",
            },
        },
        "deviations": [
            "주제 수: 부록 I은 '학습 기간 상위 4개 주제'만 정하고 LDA 주제 수를 정하지 않았습니다. "
            "결과 계산 전에 fit_news_topics의 허용 최댓값인 10개로 정하고, 학습 기간 제목의 argmax "
            "주제 비율 상위 4개를 썼습니다. 상위 주제가 부록의 예시(재건축·정비, 대출·금리, 공급·분양, "
            "전세)와 정확히 대응하지는 않으며 실제 상위 단어를 topic_tone에 공개합니다.",
            "주제 논조는 구 단위가 너무 희소해 서울 월 단위로 만들었습니다(제목마다 argmax 주제, "
            "고정 분류 모델 제목 점수 P(긍정) − P(부정)의 월 평균, 최소 건수 규칙 없음). "
            "news_tone과 같이 그 달 기사를 같은 기준 월에 붙였습니다.",
            "항목 4는 두 뉴스 측정과 교차하지 않고 위치 지수 패널에서 3개 모델 B0topic − B0만 "
            "검정했습니다(B0은 측정과 무관하며 기준 실행과 동일함을 확인).",
            "부록 K: 원래 부록 I의 위치 지수와 주제 논조는 LLM 라벨이었으나, 같은 설정에서 측정치만 "
            "분류 모델 제목 점수로 바꿔 다시 실행하고 FDR 가족을 LLM 없는 항목으로 다시 구성했습니다.",
            "가짜 변수 검사: FDR 10%를 통과한 비교가 있는 항목 1–3 실행마다 구 안에서 뉴스 두 열의 "
            "월 순서를 섞어(seed 42–46) 같은 비교를 다시 했습니다. 원래 개선이 다섯 번의 섞은 결과 "
            "모두보다 크면 placebo_pass로 표시합니다(결과 계산 전 정한 기준).",
            "시장 국면은 서울 전체가 아니라 각 예측 행 구의 기준 월 ret_12m 부호로 나눴습니다. 그 "
            "결과 일부 달에 행이 없는 부분집단은 달력 공백이 생겨 블록 CI를 보류했고, DM은 관측된 "
            "달만으로 계산했습니다. ret_12m이 결측(12개월 전 가격 없음, 모델당 45행)이거나 0인 행은 어느 국면에도 넣지 않았습니다.",
            "항목 5는 새 적합 없이 기존 6개월 예측(seoul-newskl-h6-models, seoul-horizon-h6-models)을 "
            "나눠 계산했습니다.",
            "거래량 목표는 로그 변화에 100을 곱한 값이며 거래 0건 행(패널 5행)이 걸린 라벨은 "
            "제외했습니다. '직전 변동률 지속' 기준선은 각 목표의 직전 같은 기간 변화로 바꿨습니다.",
            "rolling 검증은 하지 않았습니다(holdout이 주 분석).",
            "DM p값을 계산할 수 없는 비교는 p = 1로 가족에 남깁니다(보수적).",
        ],
        "limitations": [
            "구·월 손실을 월마다 평균한 DM은 기간이 겹치는 예측의 자기상관을 HAC로만 보정합니다.",
            "최근 달의 거래 수는 신고 기한(계약 후 30일) 때문에 덜 집계됐을 수 있으나 공표 지연 1개월 "
            "가정을 그대로 썼습니다.",
            "분류 모델 제목 점수는 기업 뉴스 호재·악재로 학습된 미검증 대리 지표입니다.",
        ],
        "llm_excluded": "부록 K에 따라 LLM 라벨 측정치는 가족에서 제외했습니다.",
        "placebo": placebo,
        "family_size": len(rows),
        "fdr_level": FDR,
        "raw_p_below_0_05": {
            "count": len(raw),
            "favoring_news": sum(r["favors"] == r["group"] for r in raw),
            "favoring_b0": sum(r["favors"] == r["reference_group"] for r in raw),
        },
        "surviving_fdr_10pct": len(survivors),
        "by_item": by_item,
        "survivors": [
            {
                key: row[key]
                for key in (
                    "item",
                    "measure",
                    "model",
                    "horizon_months",
                    "target",
                    "subgroup",
                    "group",
                    "diff",
                    "ci_95",
                    "dm_p",
                    "bh_q",
                    "favors",
                    "run_id",
                    "placebo_pass",
                )
            }
            for row in survivors
        ],
        "topic_tone": topic,
        "subgroup_audit": subgroup_checks,
        "identity_checks": _identity_checks(args.artifacts, runs, subgroup_checks),
        "tests": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(
        f"부록 I 저장: {args.output} (검정 {len(rows)}개, p<0.05 {len(raw)}개, "
        f"FDR 10% 생존 {len(survivors)}개)"
    )


if __name__ == "__main__":
    main()
