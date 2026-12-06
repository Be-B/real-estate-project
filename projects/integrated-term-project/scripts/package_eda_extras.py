"""Package exploratory STL seasonality and XGBoost B1 SHAP results (aggregates only)."""

import argparse
import hashlib
import json
from pathlib import Path

_SHAP_KEYS = (
    "source_run_id",
    "model",
    "feature_group",
    "numeric_features",
    "topics_included",
    "horizon_months",
    "reporting_lag_months",
    "train_end",
    "test_start",
    "test_end",
    "refit_check",
    "explainer",
    "expected_value_pp",
    "units",
    "aggregation",
    "holdout",
    "train",
    "limitations",
)
_SEASONALITY_KEYS = (
    "purpose",
    "series",
    "price_stl",
    "trade_stl",
    "price_change_by_calendar_month",
    "trade_change_by_calendar_month",
    "limitations",
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--seasonality", type=Path, default=Path("artifacts/seoul-eda-extras-v1/seasonality.json")
    )
    parser.add_argument(
        "--shap", type=Path, default=Path("artifacts/seoul-eda-extras-v1/shap.json")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/eda_extras.json")
    )
    args = parser.parse_args()
    seasonality = json.loads(args.seasonality.read_text())
    shap = json.loads(args.shap.read_text())
    panel = Path(seasonality["panel"])
    payload = {
        "schema": "eda_extras.v1",
        "protocol": "docs/improvement-protocol.md 부록 C-5·C-6",
        "status": "exploratory",
        "notice": (
            "2022-01 이후 시험 기간을 이미 확인한 뒤의 탐색적·서술 분석입니다. "
            "STL·계절 검정은 예측 피처로 쓰지 않고, SHAP은 인과 효과가 아닌 모델 내부 기여입니다."
        ),
        "seasonality": {
            "panel_run_id": panel.parent.name,
            "panel_sha256": hashlib.sha256(panel.read_bytes()).hexdigest(),
            **{key: seasonality[key] for key in _SEASONALITY_KEYS},
        },
        "shap": {key: shap[key] for key in _SHAP_KEYS},
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    print(f"탐색적 추가 EDA 저장: {args.output}")


if __name__ == "__main__":
    main()
