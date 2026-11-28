import numpy as np
import pytest

pytest.importorskip("xgboost")
pytest.importorskip("shap")

from test_validation import historical_panel

from housing_workbench.experiments import run_holdout
from housing_workbench.shap_analysis import shap_report


def news_panel():
    panel = historical_panel()
    rng = np.random.default_rng(7)
    panel["price_per_m2"] = panel.price_per_m2 * (1 + rng.normal(0, 0.02, len(panel)))
    panel["trade_cnt"] = rng.integers(5, 30, len(panel))
    panel["news_tone"] = np.round(np.sin(np.arange(len(panel)) / 5) * 0.5, 3)
    panel["news_count"] = rng.integers(10, 60, len(panel))
    return panel


def holdout_settings():
    return {"test_start": "2020-01", "test_end": "2020-12", "horizon": 12, "reporting_lag": 1}


def test_refit_matches_run_holdout_and_shap_covers_every_feature():
    panel = news_panel()
    _, predictions, context = run_holdout(panel, **holdout_settings())
    numeric = context["features"]["B1"]
    report = shap_report(
        panel,
        predictions,
        numeric=numeric,
        as_of_month=context["as_of_month"],
        **holdout_settings(),
    )
    assert report["refit_check"]["max_abs_difference"] <= 1e-6
    assert {row["feature"] for row in report["holdout"]["ranking"]} == {*numeric, "gu_code"}
    assert [row["origin_year"] for row in report["holdout"]["news_by_origin_year"]] == [2020]
    abs_values = [row["mean_abs_shap_pp"] for row in report["holdout"]["ranking"]]
    assert abs_values == sorted(abs_values, reverse=True)
    assert report["holdout"]["rows"] == context["evaluation_coverage"]["evaluated_rows"]


def test_mismatched_stored_predictions_stop_the_analysis():
    panel = news_panel()
    _, predictions, context = run_holdout(panel, **holdout_settings())
    tampered = predictions.copy()
    rows = tampered.model.eq("XGBoost") & tampered.feature_group.eq("B1")
    tampered.loc[rows, "y_pred"] += 0.01
    with pytest.raises(ValueError, match="재학습 예측"):
        shap_report(
            panel,
            tampered,
            numeric=context["features"]["B1"],
            as_of_month=context["as_of_month"],
            **holdout_settings(),
        )
