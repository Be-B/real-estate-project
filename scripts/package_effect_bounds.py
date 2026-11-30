"""Effect bounds for news/YouTube features (improvement-protocol appendix D.1; K: no LLM).

No new experiments: reads the 6-month paired comparisons already packaged and reports the
95% block-CI lower bound of (feature model error − reference error) as the largest
improvement compatible with the data. Descriptive, uncorrected; not an equivalence test.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

ROOT = Path("public_artifacts/current")


def _rows(measure: str, comparisons: list[dict], reference: str, mae: dict) -> list[dict]:
    out = []
    for row in comparisons:
        ci = row.get("ci_95")
        if not ci:
            raise SystemExit(f"{measure} {row['model']}: 6개월 CI가 없습니다.")
        group = row.get("feature_group", "Y1")
        ref_mae = mae[row["model"]]
        out.append(
            {
                "measure": measure,
                "model": row["model"],
                "feature_group": group,
                "reference": reference,
                "point_pp": row["mean_error_difference_pp"],
                "ci_95": ci,
                "max_improvement_pp": -ci[0],
                "max_worsening_pp": ci[1],
                "reference_mae_pp": ref_mae,
                "max_improvement_share_of_reference_mae": -ci[0] / ref_mae,
                "blocks": row["effective_nonoverlap_blocks"],
            }
        )
    return out


def _by_horizon(blocks: list[dict], horizon: int) -> dict:
    return next(b for b in blocks if b["horizon_months"] == horizon)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "effect_bounds.json")
    args = parser.parse_args()
    horizons = json.loads((ROOT / "horizons.json").read_text())
    h6 = _by_horizon(horizons["horizons"], 6)
    b0_mae = {m["model"]: m["mae_pp"] for m in h6["metrics"] if m["feature_group"] == "B0"}
    rows = _rows("사전 지수", h6["news_vs_b0"], "같은 모델 B0", b0_mae)
    classifier = json.loads((ROOT / "news_classifier.json").read_text())
    rows += _rows(
        "분류 모델 지수",
        _by_horizon(classifier["horizons"], 6)["classifier_vs_b0"],
        "같은 모델 B0",
        b0_mae,
    )
    # Appendix K: only measures built without an LLM.
    for name, key, label in (
        ("dong_matching.json", "dong_vs_b0", "분류 모델 지수(구 이름+법정동)"),
        ("location_matching.json", "location_vs_b0", "분류 모델 지수(위치 개체명)"),
        ("sopmi.json", "sopmi_vs_b0", "SO-PMI 자동 사전 지수"),
    ):
        block = json.loads((ROOT / name).read_text())
        rows += _rows(label, _by_horizon(block["horizons"], 6)[key], "같은 모델 B0", b0_mae)

    proxy_run = Path("artifacts/seoul-youtube-aux-v1-h6")
    proxy = json.loads((proxy_run / "manifest.json").read_text())["experiment"]
    b1_mae = (
        pd.read_csv(proxy_run / "metrics.csv")
        .query("feature_group == 'B1'")
        .set_index("model")
        .mae_pp.to_dict()
    )
    rows += _rows(
        "YouTube 모델 대리 지수", proxy["youtube_comparison"]["models"], "같은 모델 B1", b1_mae
    )

    frame = pd.DataFrame(rows)
    news = frame.loc[frame.reference.eq("같은 모델 B0")]
    youtube = frame.loc[frame.reference.eq("같은 모델 B1")]

    def summary(part: pd.DataFrame) -> dict:
        best = part.loc[part.max_improvement_pp.idxmax()]
        return {
            "comparisons": len(part),
            "ci_excluding_zero_below": int((part.ci_95.map(lambda c: c[1] < 0)).sum()),
            "ci_excluding_zero_above": int((part.ci_95.map(lambda c: c[0] > 0)).sum()),
            "largest_compatible_improvement_pp": float(best.max_improvement_pp),
            "largest_compatible_improvement_share": float(
                best.max_improvement_share_of_reference_mae
            ),
            "at": {k: best[k] for k in ("measure", "model", "feature_group")},
            "median_compatible_improvement_pp": float(part.max_improvement_pp.median()),
        }

    payload = {
        "schema": "effect_bounds.v1",
        "protocol": "docs/improvement-protocol.md#부록-d-약점-보완-분석-2026-11-28-결과-계산-전-고정",
        "status": "exploratory",
        "horizon_months": 6,
        "notice": (
            "95% 블록 CI 하한을 자료와 양립하는 최대 개선 폭으로 읽은 서술입니다. 동등성 검정이 아니며 "
            "다중 비교를 보정하지 않았습니다. 음수 차이가 개선입니다."
        ),
        "llm_excluded": "부록 K에 따라 LLM 라벨 지수(뉴스·YouTube)는 제외했습니다.",
        "news": summary(news),
        "youtube": summary(youtube),
        "rows": frame.to_dict(orient="records"),
    }
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({k: payload[k] for k in ("news", "youtube")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
