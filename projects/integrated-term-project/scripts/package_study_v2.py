"""Package study v2 (docs/study-v2-protocol.md) into a public aggregate.

uv run --all-extras python scripts/package_study_v2.py

Only derived statistics go out (errors, differences, p-values, correlations, dates). KB
index values, article titles and identifiers are never part of the output.
"""

import json
from pathlib import Path

SOURCE = Path("data/processed/study-v2/results.json")
KB_VALIDATION = Path("data/processed/kb-v1/validation.json")
OUTPUT = Path("public_artifacts/current/study_v2.json")


def _round(value):
    if isinstance(value, float):
        # keep small p-values readable instead of rounding them to 0
        return float(f"{value:.3g}") if 0 < abs(value) < 1e-4 else round(value, 6)
    if isinstance(value, dict):
        return {k: _round(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_round(v) for v in value]
    return value


def _test(block):
    return None if block is None else {k: block.get(k) for k in ("statistic", "p_value", "status")}


def _direction(block):
    return {k: block.get(k) for k in ("hit_rate", "always_up_hit_rate", "pt_p_value")}


def _comparison(row):
    out = {
        "model": row["model"],
        "horizon": row["horizon"],
        "b": row["b"],
        "a": row["a"],
        "months": row["months"],
        "mae_a_pp": row["mae_a"],
        "mae_b_pp": row["mae_b"],
        "diff_b_minus_a_pp": row["diff_b_minus_a"],
        "ci_95": row["ci_95"],
        "bootstrap_status": row["bootstrap_status"],
        "dm_absolute": _test(row["dm_absolute"]),
        "clark_west": _test(row["clark_west"]),
        "subperiods": row["subperiods"],
        "direction_a": _direction(row["direction_a"]),
        "direction_b": _direction(row["direction_b"]),
    }
    if "placebo" in row:
        out["placebo"] = {
            k: row["placebo"][k] for k in ("shuffles", "at_least_as_good", "empirical_p")
        }
    for key in ("question", "check", "holm_p", "reject_5pct_holm", "bh_q", "significant_fdr_10pct"):
        if key in row:
            out[key] = row[key]
    return out


def _classifier() -> dict:
    """Aggregate holdout metrics of the direction classifier (no titles)."""
    summary = json.loads(Path("data/processed/direction-v1/summary.json").read_text())
    holdout = summary["holdout_metrics"]
    return {
        "method": "TF-IDF(char_wb 2-4gram) + multinomial logistic regression",
        "train_period": "2014-01~2019-12",
        "chosen_C": summary["chosen_C"],
        "holdout_period": "2020-01~",
        "holdout_n": holdout["n"],
        "accuracy": holdout["accuracy"],
        "macro_f1": holdout["macro_f1"],
        "cohen_kappa": holdout["cohen_kappa"],
        "majority_share": summary["baseline"]["holdout_majority_share"],
        "per_class_recall": {k: v["recall"] for k, v in holdout["per_class"].items()},
        "note": "정답은 부록 B 주석 라벨이며, 사람 판단 기준의 타당도는 아닙니다.",
    }


def _replication() -> dict | None:
    """§9 Seoul replication (C2, strong placebo, wide-α recomputes); see the sibling script."""
    from package_study_v2_replication import replication

    return replication()


def _youtube() -> dict | None:
    """§10 YouTube supplementary analysis (Q4); see the sibling script."""
    from package_study_v2_youtube import youtube

    return youtube()


def _youtube_expanded() -> dict | None:
    """§10.2 expanded YouTube sample; see the sibling script."""
    from package_study_v2_youtube_expanded import youtube_expanded

    return youtube_expanded()


def _classic() -> dict | None:
    """§11 classic time-series baselines and DBSCAN; see the sibling script."""
    from package_study_v2_classic import classic

    return classic()


def _more() -> dict | None:
    """§12 RQ5–RQ8 and the human label kit; see the sibling script."""
    from package_study_v2_more import more

    return more()


EXTENSIONS = Path("data/processed/study-v2/dl_extensions.json")


def _holdout(block):
    keys = ("n", "accuracy", "macro_f1", "cohen_kappa", "confusion_matrix", "per_class")
    return None if block is None else {k: block[k] for k in keys}


def _extensions() -> dict | None:
    """§9.4 extensions (DL classifier, wide C, Q2 reruns, weekly timing); aggregates only."""
    if not EXTENSIONS.exists():
        return None
    data = json.loads(EXTENSIONS.read_text())
    summary, wide_c, q2, weekly = (data[k] for k in ("classifier", "wide_c", "q2", "weekly_timing"))
    training = summary["training"]
    bh = {row["test"]: row for row in data["bh_fdr_10pct"]}

    def tagged(name, row):
        item = _comparison(row)
        label = f"{name} {row['b']} − {row['a']} h={row['horizon']}"
        if label in bh:
            item["bh_q"] = bh[label]["bh_q"]
            item["significant_fdr_10pct"] = bh[label]["significant_fdr_10pct"]
        return item

    def weekly_row(variant, row):
        item = {
            "question": row["question"],
            "b": row["b"],
            "a": row["a"],
            "weeks": row["weeks"],
            "mae_a_pp": row["mae_a"],
            "mae_b_pp": row["mae_b"],
            "diff_b_minus_a_pp": row["diff_b_minus_a"],
            "ci_95": row["ci_95"],
            "dm_absolute": _test(row["dm_absolute"]),
            "clark_west": _test(row["clark_west"]),
        }
        label = f"weekly {variant.removesuffix('_wide')} {row['question']}"
        if variant.endswith("_wide") and label in bh:
            item["bh_q"] = bh[label]["bh_q"]
            item["significant_fdr_10pct"] = bh[label]["significant_fdr_10pct"]
        return item

    wide = None
    if wide_c is not None:
        wide = {
            "c_grid": wide_c["hyperparameters"]["c_grid"],
            "cv_mean_macro_f1": {str(r["C"]): r["mean_macro_f1"] for r in wide_c["cv"]},
            "chosen_C": wide_c["chosen_C"],
            "holdout": _holdout(wide_c["holdout_metrics"]),
            "index_rerun": "wide-C 지수로 Q2를 다시 계산"
            if "tfidf_wide_c" in q2["indexes"]
            else "C가 4로 같아 지수가 direction-v1과 같으므로 Q2를 다시 계산하지 않음",
        }
    return {
        "label": data["label"],
        "protocol": "docs/study-v2-protocol.md#94-학습-개선-보조-탐색적",
        "notice": (
            "§9.4(재현 결과 계산 전 고정)의 보조·탐색적 분석입니다. 딥러닝 분류기는 §3과 같은 "
            "학습 제목(2014–2019)과 같은 주석 라벨로 학습했고, 2020+ 보류 표본은 TF-IDF와 "
            "같습니다. 모델 비교는 모두 넓힌 α 격자 logspace(-3,6,19)이며, TF-IDF(direction-v1) "
            "지수를 같은 격자로 다시 계산한 값을 비교 기준으로 함께 싣습니다. 외부 API·LLM 호출은 "
            "없었고 공개 모델 가중치만 내려받았습니다."
        ),
        "classifier": {
            "dl": {
                "base_model": training["base_model"],
                "hyperparameters": training["hyperparameters"],
                "counts": {
                    k: training["counts"][k] for k in ("fit", "validation", "labeled_holdout")
                },
                "training_curve": [
                    {
                        k: row[k]
                        for k in (
                            "step",
                            "epoch",
                            "valid_macro_f1",
                            "valid_accuracy",
                            "train_loss_since_last_eval",
                        )
                    }
                    for row in training["history"]
                ],
                "best_step": training["best_step"],
                "train_minutes": round(training["train_seconds"] / 60, 1),
                "score_minutes": round(summary["score_runtime_seconds"] / 60, 1),
                "holdout": _holdout(summary["holdout_metrics"]),
            },
            "tfidf": _holdout(summary["tfidf_holdout_metrics"]),
            "tfidf_wide_c": wide,
            "holdout_majority_share": summary["baseline"]["holdout_majority_share"],
            "title_polarity_corr_dl_tfidf": summary["title_polarity_corr_with_tfidf"],
            "seoul_monthly_tone_corr_dl_tfidf": summary["seoul_monthly_tone_corr_with_tfidf"],
            "dl_index_seoul_fallback_share": summary["index_stats"]["seoul_fallback_share"],
            "note": "정답은 부록 B 주석 라벨이며, 사람 판단 기준의 타당도는 아닙니다.",
        },
        "q2": {
            "alphas_grid": "logspace(-3, 6, 19)",
            "complete_rows": q2["complete_rows"],
            "reference_index": q2["reference_index"],
            "narrow_grid_reproduces_primary_q2": q2["q2_narrow_grid_reproduced_diff"],
            "indexes": {
                name: {
                    "comparisons": [tagged(name, row) for row in block["comparisons"]],
                    "alphas": block["alphas"],
                }
                for name, block in q2["indexes"].items()
            },
        },
        "weekly_timing": {
            "reference_day": weekly["reference_day"],
            "rule": weekly["rule"],
            "r1_analog": weekly["r1_analog"],
            "articles_on_reference_day_share": weekly["articles_on_reference_day_share"],
            "seoul_fallback_share": weekly["seoul_fallback_share"],
            "variants": {
                key: [weekly_row(key, row) for row in block["comparisons"]]
                for key, block in weekly["variants"].items()
            },
        },
        "bh_fdr_10pct": data["bh_fdr_10pct"],
        "bh_family_note": data["bh_family_note"],
        "deviations": [
            "넓힌 α 격자는 study_v2의 choose_alpha를 실행 중에만 바꿔 끼우는 방식으로 "
            "적용했습니다(주 결과 코드는 그대로). 좁은 격자로 Q2(N − F, h=1)를 다시 계산해 "
            "주 결과와 같음을 확인했습니다.",
            "딥러닝 분류기 최적화: AdamW(weight decay 0.01, bias·LayerNorm 제외), 기울기 "
            "노름 1.0 자르기, 드롭아웃 기본값 0.1은 계획서에 없어 일반적인 기본값으로 정했습니다. "
            "MPS 연산은 비트 단위로 결정적이지 않습니다.",
            "검증 표본(2019 제목 10%)은 numpy default_rng(42)로 뽑았고, 학습은 §3 학습 "
            "제목에서 검증 표본을 뺀 나머지로 했습니다.",
            "§9.4 결과에는 §9.2 강한 가짜 변수 검사와 20회 섞기를 적용하지 않았습니다(계획서가 "
            "§9.2 적용 대상으로 정하지 않음).",
            "주간 시점 검사는 같은 7일 창을 하루 앞당겨 조사기준일 당일 기사를 다음 주로 "
            "넘겼습니다. 주간 뉴스 점수는 주 분석과 같은 direction-v1(TF-IDF) 점수입니다.",
        ],
    }


def main() -> None:
    data = json.loads(SOURCE.read_text())
    coverage = json.loads(KB_VALIDATION.read_text())
    bh = {row["test"]: row for row in data["bh_fdr_10pct"]}
    secondary = []
    for row in data["secondary"]:
        item = _comparison(row)
        label = f"{row['question']} {row['model']} h={row['horizon']}"
        item["bh_q"] = bh[label]["bh_q"]
        item["significant_fdr_10pct"] = bh[label]["significant_fdr_10pct"]
        secondary.append(item)
    weekly = data.get("weekly")
    if weekly:
        rows = []
        for row in weekly["comparisons"]:
            label = f"weekly {row['question']}"
            rows.append(
                {
                    "question": row["question"],
                    "b": row["b"],
                    "a": row["a"],
                    "weeks": row["weeks"],
                    "mae_a_pp": row["mae_a"],
                    "mae_b_pp": row["mae_b"],
                    "diff_b_minus_a_pp": row["diff_b_minus_a"],
                    "ci_95": row["ci_95"],
                    "dm_absolute": _test(row["dm_absolute"]),
                    "clark_west": _test(row["clark_west"]),
                    "hit_rate_a": row["hit_rate_a"],
                    "hit_rate_b": row["hit_rate_b"],
                    "bh_q": bh[label]["bh_q"],
                    "significant_fdr_10pct": bh[label]["significant_fdr_10pct"],
                }
            )
        weekly = {
            "horizon_weeks": weekly["horizon_weeks"],
            "test_weeks": weekly["test_weeks"],
            "groups": weekly["groups"],
            "comparisons": rows,
        }
    q3 = {
        variable: {
            "level": block["level"],
            "change": block["change"],
            "cross_correlation_levels": block["cross_correlation_levels"],
            "lag_sign": block["lag_sign"],
            "months": block["months"],
            "bh_q_level": bh[f"Q3 level {variable}"]["bh_q"],
            "bh_q_change": bh[f"Q3 change {variable}"]["bh_q"],
        }
        for variable, block in data["q3"].items()
    }
    districts = {
        name: {
            **{k: v for k, v in block.items() if k != "districts"},
            "districts": [
                {k: d[k] for k in ("gu_code", "gu", "diff", "ci_95", "fdr_q",
                                   "diff_first_half", "diff_second_half")}
                for d in block["districts"]
            ],
        }
        for name, block in data["districts"].items()
    }  # fmt: skip
    power = {
        k: data["power"][k]
        for k in (
            "created_at",
            "comparison",
            "months",
            "standard_error_pp",
            "alpha_two_sided",
            "power",
            "mde_mae_difference_pp",
            "f_mae_pp",
            "mde_relative_to_f_mae",
        )
    }
    robustness = None
    if "robustness" in data:
        block = data["robustness"]
        news = block["news"]
        robustness = {
            "label": block["label"],
            "protocol": "docs/study-v2-protocol.md#8-강건성-추가-2026-11-30-주-결과를-본-뒤-추가--탐색적",
            "notice": (
                "주 결과(Q1·Q2 h=1 유의)를 본 뒤 추가한 정보 시점 점검입니다. 주 결과 판정은 "
                "바꾸지 않고 해석만 제한합니다. 릿지(구 고정효과), h=1·3, BH-FDR 10%는 R 검사 "
                "12개 안에서만 적용했습니다."
            ),
            "groups": block["groups"],
            "r1_definition": block["r1_definition"],
            "r2_kept_article_share": news["r2_kept_share"],
            "r3_pattern": news["r3_pattern"],
            "r3_dropped_article_share": news["r3_dropped_share"],
            "news_rebuild_reproduces_direction_v1": news["reproduces_direction_v1"],
            "comparisons": [_comparison(row) for row in block["comparisons"]],
        }
    payload = {
        "schema": "study_v2.v1",
        "protocol": "docs/study-v2-protocol.md",
        "status": "pre-registered (2026-11-30); 2022-01 이후 구간과 모든 보조 분석은 탐색적",
        "notice": (
            "KB 아파트 매매가격지수의 h개월 뒤 로그 변화율(%)을 2020-01부터 매월 다시 학습해 "
            "예측했습니다. 차이는 같은 모델의 B − A 절대오차(%p, 음수가 B의 개선)입니다. "
            "KB 원 지수 값과 기사 제목은 싣지 않습니다. 이번 실행에서 외부 API는 호출하지 않았고, "
            "뉴스 분류기의 학습 라벨은 부록 B에서 이미 받아 둔 주석입니다(측정치는 TF-IDF+로지스틱 회귀)."
        ),
        "classifier": _classifier(),
        "data_coverage": {
            "monthly": coverage["monthly"],
            "weekly": coverage["weekly"],
            "district_attachment": coverage["district_attachment"]["rule"],
        },
        "design": {
            "groups": {
                "G0": "구 KB 수익률(1·3·6·12개월) + 서울 1개월 수익률",
                "F": "G0 + 기준금리 12개월 변화 + 구 매매전세비 + 거래 건수 12개월 로그 변화(1개월 지연)",
                "S": "F + 매수우위·매매가격 전망·매매거래활발(KB 권역 값)",
                "N": "F + 구 뉴스 점수 + log(1+구 기사 수) + 서울 뉴스 점수",
                "SN": "F + 설문 + 뉴스",
            },
            "horizons": [1, 3, 6],
            "primary_model": "ridge with unpenalized gu fixed effects (within transform), "
            "standardized features, alpha from logspace(-3,3,13) by 5-fold time-ordered CV "
            "(pooled MAE, h-month gap) inside each training window",
            "secondary_models": "RandomForest(100, depth 5, leaf 5), XGBoost(100, depth 3, "
            "lr 0.05) with gu one-hot (v1 settings)",
            "baselines": ["zero change", "gu historical mean", "AR = G0 ridge"],
            "evaluation": "expanding window, refit every origin month from 2020-01; only rows "
            "whose target is realized by the origin enter training",
            "timing": "origin t: KB/survey month t, news through t, base rate t, MOLIT trades "
            "through t-1",
            "tests": "moving-block bootstrap 95% CI (block = h, seed 42), DM-HLN (absolute "
            "loss, two-sided), Clark–West, Pesaran–Timmermann; Holm over Q1·Q2; BH-FDR 10% "
            "over all secondary tests; placebo = within-gu month shuffle, seeds 1–20, "
            "p = (1 + #shuffles at least as good)/21",
        },
        "power": power,
        "primary": {name: _comparison(row) for name, row in data["primary"].items()},
        "f_vs_g0": {h: _comparison(row) for h, row in data["f_vs_g0"].items()},
        "levels": data["levels"],
        "secondary": secondary,
        "q3": q3,
        "weekly": weekly,
        "districts": districts,
        "alphas_chosen": data["alphas_chosen"],
        "robustness": robustness,
        "replication": _replication(),
        "deviations": [
            "기준금리 변화와 거래 건수 변화의 기간을 계획서가 정하지 않아 v1과 같은 12개월 "
            "변화로 정했습니다(거래 건수는 log(1+건수), 1개월 지연). 2014년 행의 12개월 변화를 "
            "만들려고 같은 국토부·ECOS v1 패널의 2011–2013년 행을 썼습니다(겹치는 달 값 동일).",
            "구 기사 수는 log(1+건수)로 넣었습니다.",
            "구 고정효과 릿지는 구 더미를 벌점 없이 넣은 것과 같은 within 변환으로 구현했습니다.",
            "월간 뉴스 지수(direction-v1)는 서울 대체 기준을 기사 10건 미만으로 만들었습니다"
            "(계획서는 5건). 해당 행은 3,850개 중 1개입니다. 주간 지수는 5건 기준입니다.",
            "주간 분석은 릿지만 돌렸고, 설문 변수는 주간 시트에 있는 매수우위(권역)만 씁니다. "
            "월 단위 거시 변수는 전월 값을 붙였고, 모델은 매월 첫 시험 주에 다시 학습합니다. "
            "주간 뉴스 지수는 direction-v1 제목 점수로 같은 구 배정 규칙을 써서 이 단계에서 "
            "만들었습니다.",
            "가짜 변수 검사는 모델링에 쓰는 행(2014-01~2026-10) 안에서만 구별로 섞었고, "
            "추가 변수 묶음을 같은 순서로 함께 섞었습니다. Q2b에도 같은 검사를 했습니다. "
            "20번 섞기로 얻을 수 있는 가장 작은 p는 1/21 ≈ 0.048입니다.",
            "Q3 상관의 p값은 자기상관을 반영한 유효 표본(Pyper–Peterman, 12시차)으로 "
            "계산했습니다(계획서에 검정 방식이 없음).",
            "구별 안정성의 앞·뒤 절반은 h=1 시험 기간의 가운데(2023-05)에서 나눴고, 섞기 "
            "대조는 20개 seed 모두에 적용했습니다.",
        ],
        "limitations": [
            "방향 검정(PT)은 같은 달의 25개 구를 독립으로 취급하므로 p값이 과소평가됩니다. "
            "적중률은 서술 통계로만 보십시오.",
            "주 분석의 릿지 α는 격자 상한(1000)에 자주 걸렸습니다. 주 판정은 사전 격자로 유지하고, "
            "§9.4에서 넓힌 격자 logspace(-3,6,19)로 다시 계산한 결과를 replication·extensions에 함께 "
            "실었습니다(§8 뉴스 h=3은 넓힌 격자에서 −0.046, 신뢰구간 상단 +0.0005로 불안정).",
            "뉴스 분류기(TF-IDF·딥러닝)의 정답은 부록 B 주석 라벨이므로 성능은 주석자와의 일치도이며 "
            "사람 판단 기준 정확도가 아닙니다. 2014–2019 제목 점수는 학습 표본 안의 점수(딥러닝 macro-F1 "
            "0.907 vs 보류 0.794)이고 2020년 이후는 표본 밖 점수라, 학습 행과 시험 행의 측정 품질이 다릅니다. "
            "klue/roberta-base의 사전학습 말뭉치가 2020년 텍스트와 겹치는지는 확인하지 않았습니다.",
            "딥러닝 지수의 3개월 뉴스 이득(N+ − F+)은 거의 2022년 이후에서 나옵니다(2020–21 +0.0005). "
            "1개월 N − F 이득은 두 기간에 고르게 나타나지만, 조사일 이후 가격 변화를 통제한 N+ − F+ "
            "1개월 이득은 0과 구별되지 않습니다.",
            "C2(2016–2019 재현)는 현재 시점의 KB·국토부 자료로 계산한 의사 실시간 검정이며, 방향 적중률은 "
            "두 모델 모두 '항상 상승'과 같은 0.9025라 방향 예측력의 개선은 없습니다. 연도별로는 2017년 "
            "이득이 가장 작습니다.",
            "유튜브 표본은 2026년 관련도 순 검색과 2022-05 기준 채널 선정으로 만들었고 제목·설명란은 "
            "2026-11 시점 텍스트입니다. 원점 시점의 정보와 완전히 같지 않으며, 2022년 이후 영상은 월 "
            "중앙값 1개라 검정력이 매우 낮습니다.",
            "§9.5는 보조 비교를 한 BH 가족으로 묶도록 했으나 넓힌 α 재계산(4개, 단측)과 딥러닝·주간 "
            "(5개, 양측)을 나눠 계산했습니다. 9개를 한 가족으로 합쳐도 모든 q가 0.10 미만입니다.",
            "설문 변수는 구 단위가 없어 권역(강북14·강남11) 값을 구에 붙였습니다.",
            "KB 시계열 안내문에 주요 통계개편 시점('22.11월, '26.4월, 연동표본체계 개편)이 적혀 있습니다. "
            "자료에서 뚜렷한 수준 단절은 보이지 않았지만 개편 전후 비교에는 주의가 필요합니다.",
            "2022-01 이후 구간은 v1에서 이미 본 기간이라 탐색적입니다(subperiods 참고).",
        ],
    }
    payload["extensions"] = _extensions()
    payload["youtube"] = _youtube()
    payload["youtube_expanded"] = _youtube_expanded()
    payload["classic"] = _classic()
    payload["more"] = _more()
    OUTPUT.write_text(json.dumps(_round(payload), ensure_ascii=False, indent=2) + "\n")
    print(f"wrote {OUTPUT}")


if __name__ == "__main__":
    main()
