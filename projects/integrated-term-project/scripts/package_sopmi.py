"""Package the SO-PMI auto-lexicon results (improvement-protocol appendix G): aggregates and word lists only."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
UNCHANGED_GROUPS = ("baseline", "S0", "B0")
DEVIATIONS = [
    {
        "item": "seed tokenization",
        "protocol": "Kiwi 형태소 분석으로 명사·동사·형용사 어간을 뽑고 고정 씨앗 단어로 SO 계산",
        "actual": "Kiwi가 '신고가'를 '신고'+'가'로 나누므로 이 씨앗만 Kiwi 사용자 명사로 등록했습니다.",
        "reason": "등록하지 않으면 고정 씨앗 '신고가'가 토큰으로 나오지 않아 SO 계산에서 빠집니다.",
    },
]
IMPLEMENTATION_CHOICES = [
    "PMI(w,s) = log2(((c(w,s)+1)/N) / ((c(w)/N)(c(s)/N))), c = 학습 기간 제목(기사 행) 수. "
    "'+1 평활'은 공출현 수에만 더했습니다.",
    "명사는 NN* 태그(LDA 토큰화와 같음), 동사·형용사는 VV*·VA*(불규칙 활용 태그 포함)이며 "
    "사전 설정에 없는 불용어·글자 수 제외는 적용하지 않았습니다.",
    "제목 점수의 단어 수는 제목 안 사전 단어의 출현 횟수입니다.",
    "제목 단위 일치도는 같은 제목을 한 번만 세고, 기간은 처음 나온 달로 정했습니다.",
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


def _identity(new_dir: Path, old_dir: Path) -> dict:
    """Groups without the news tone must reproduce the classifier-index run exactly."""
    keys = ["model", "feature_group", "gu_code", "month"]
    frames = []
    for directory in (new_dir, old_dir):
        frame = pd.read_csv(directory / "predictions.csv", dtype={"gu_code": str})
        frames.append(frame.loc[frame.feature_group.isin(UNCHANGED_GROUPS)])
    paired = frames[0].merge(
        frames[1], on=keys, how="outer", suffixes=("_new", "_old"), indicator=True
    )
    matched = paired._merge.eq("both")
    return {
        "reference_run": old_dir.name,
        "compared_groups": sorted(set(frames[0].feature_group)),
        "rows": int(matched.sum()),
        "unmatched_rows": int((~matched).sum()),
        "identical": bool(matched.all() and np.array_equal(paired.y_pred_new, paired.y_pred_old)),
        "max_abs_difference": float((paired.y_pred_new - paired.y_pred_old).abs().max()),
    }


def _words(lexicon: pd.DataFrame, side: str) -> list[dict]:
    rows = lexicon.loc[lexicon.side.eq(side) & ~lexicon.seed]
    rows = rows.sort_values("so", ascending=side == "negative")
    return [{"word": r.word, "so": float(r.so), "df": int(r.df)} for r in rows.itertuples()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scores", type=Path, default=Path("data/processed/sopmi-v1"))
    parser.add_argument(
        "--reference-scores", type=Path, default=Path("data/processed/news-sentiment-v1")
    )
    parser.add_argument("--output", type=Path, default=Path("public_artifacts/current/sopmi.json"))
    args = parser.parse_args()
    helper = _classifier_module()
    summary = json.loads((args.scores / "summary.json").read_text())
    index_path = args.scores / "district_month_index.csv"
    for name, path in (
        ("district_month_index.csv", index_path),
        ("lexicon.csv", args.scores / "lexicon.csv"),
    ):
        if _sha256(path) != summary["files"][name]["sha256"]:
            raise SystemExit(f"{name} checksum does not match summary.json")
    lexicon = pd.read_csv(
        args.scores / "lexicon.csv", keep_default_na=False, na_values={"side": [""]}
    )
    index = pd.read_csv(index_path, dtype={"gu_code": str})
    reference_index = pd.read_csv(
        args.reference_scores / "district_month_index.csv", dtype={"gu_code": str}
    )
    fallback = index.loc[index.used_seoul_fallback]
    seoul = (
        index.groupby("month")
        .agg(seoul_articles=("seoul_count", "first"), fallback_rows=("used_seoul_fallback", "sum"))
        .join(fallback.groupby("month").news_tone.first().rename("seoul_tone"))
        .reset_index()
    )
    seoul["district_rows"] = 25 - seoul.pop("fallback_rows").astype(int)
    seoul = seoul.astype(object).where(seoul.notna(), None)
    horizons = []
    for horizon in (24, 6, 12):
        models = Path(f"artifacts/seoul-newss-h{horizon}-models")
        reference = Path(f"artifacts/seoul-newsk-h{horizon}-models")
        block = helper._horizon(
            horizon, models, Path(f"artifacts/seoul-newss-h{horizon}-research"), reference
        )
        block["sopmi_vs_b0"] = block.pop("classifier_vs_b0")
        block["sopmi_vs_classifier"] = [
            {**row, "reference_group": f"{row['feature_group']} 분류 모델 지수"}
            for row in block.pop("classifier_vs_lexicon")
        ]
        block["sopmi_vs_mean_baseline"] = block.pop("classifier_vs_mean_baseline")
        block["news_mae"] = [
            {
                "model": r["model"],
                "feature_group": r["feature_group"],
                "mae_pp_classifier": r["mae_pp_lexicon"],
                "mae_pp_sopmi": r["mae_pp_classifier"],
            }
            for r in block["news_mae"]
        ]
        reference_research = json.loads(
            Path(f"artifacts/seoul-newsk-h{horizon}-research/research.json").read_text()
        )
        block["rq1_classifier_reference"] = helper._pick(
            reference_research["news_hypothesis"], helper._RQ1_KEYS
        )
        block["identity_check"] = _identity(models, reference)
        horizons.append(block)
    if not all(h["identity_check"]["identical"] for h in horizons):
        raise SystemExit("baseline/S0/B0 예측이 분류 모델 지수 실행과 다릅니다.")
    seeds = lexicon.loc[lexicon.seed].sort_values("so", ascending=False)
    payload = {
        "schema": "sopmi.v1",
        "protocol": "docs/improvement-protocol.md#부록-g-llm-없이-자동-구축한-감성-사전-2026-11-29-결과-계산-전-고정",
        "status": "exploratory",
        "measurement": summary["measurement"],
        "notice": (
            "외부 모델 없이 2014~2021년 뉴스 제목의 공출현(SO-PMI)으로 자동 구축한 주택가격 방향 "
            "사전 점수입니다. 사람 라벨로 검증하지 않았습니다."
        ),
        "llm_excluded": "부록 K에 따라 LLM 라벨과의 비교·일치 지표는 제외했습니다.",
        "limitations": [
            "사람 라벨 검증 전입니다.",
            *(line for line in summary["limitations"] if "LLM" not in line),
            "공출현 횟수에만 +1 평활(사전 설정의 '+1 평활'을 구현한 선택)을 하면, 드문 부정 씨앗(예: 내림세·폭락)과 "
            "한 번도 같이 나오지 않은 드물거나 중간 빈도의 단어가 그 씨앗과 양의 PMI를 얻어 후보의 96%가 음의 SO로 "
            "밀리고, 이 부풀림을 피한 '아파트'·'정부' 같은 흔한 일반어가 긍정 사전 위쪽에 남습니다. 그 결과 대부분의 제목 점수가 양수이며 이는 사전 설정 그대로의 결과입니다.",
            "서울 월 지수가 모든 달 양수(최소값 > 0)라 RQ1의 고정 규칙(양수 > 0, 음수 < 0)으로는 음수 달이 "
            "없어 RQ1을 계산할 수 없습니다(status insufficient_polarity_groups). 사후 기준(중앙값 분할 등)으로 "
            "바꾸지 않았습니다.",
        ],
        "validated_direction_measure": False,
        "tone_method": summary["tone_method"],
        "seeds": summary["seeds"],
        "tokenizer": summary["tokenizer"],
        "lexicon": {
            **summary["lexicon"],
            "seed_so": [
                {"word": r.word, "so": float(r.so), "df": int(r.df), "side": r.side}
                for r in seeds.itertuples()
            ],
            "positive": _words(lexicon, "positive"),
            "negative": _words(lexicon, "negative"),
            "word_order": "positive: SO descending; negative: SO ascending (most negative first)",
        },
        "articles": summary["articles"],
        "index_stats": summary["index_stats"],
        "seoul_fallback_share": {
            "sopmi": float(index.used_seoul_fallback.mean()),
            "classifier_reference": float(reference_index.used_seoul_fallback.mean()),
        },
        "human_validation": {"sample_rows": 300, "labeled": False},
        "seoul_monthly": seoul.to_dict(orient="records"),
        "horizons": horizons,
        "deviations": DEVIATIONS,
        "implementation_choices": IMPLEMENTATION_CHOICES,
        "original_text_public": False,
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"SO-PMI 사전 결과 저장: {args.output}")


if __name__ == "__main__":
    main()
