import pandas as pd
import pytest
from test_validation import historical_panel

from housing_workbench.validation import expanding_window_plan, holdout_masks, price_labels


def test_24_month_labels_limit_five_requested_windows_to_three_eligible_windows():
    panel = historical_panel()
    plan = expanding_window_plan(panel, reserved_test_start="2022-01", as_of_month="2023-12")
    assert plan["label_cutoff"] == "2021-12"
    assert plan["requested_folds"] == 5 and plan["eligible_folds"] == 3
    assert [(f["start"], f["end"]) for f in plan["folds"]] == [
        ("2018-06", "2018-11"),
        ("2018-12", "2019-05"),
        ("2019-06", "2019-11"),
    ]
    assert [f["train_months"] for f in plan["folds"]] == [28, 34, 40]
    assert len(plan["skipped_folds"]) == 2
    assert all("학습 월" in f["reason"] for f in plan["skipped_folds"])
    frame = price_labels(panel)
    evaluated = set()
    for fold in plan["folds"]:
        train, test = holdout_masks(
            frame, fold["start"], fold["end"], as_of_month=plan["label_cutoff"]
        )
        assert frame.loc[train].label_available_month.max() < fold["start"]
        assert frame.loc[test].label_available_month.max() < "2022-01"
        keys = set(map(tuple, frame.loc[test, ["gu_code", "month"]].to_numpy()))
        assert not keys & evaluated
        evaluated.update(keys)


@pytest.mark.parametrize(
    "arguments", [{"requested_folds": 1}, {"requested_folds": True}, {"validation_months": 0}]
)
def test_invalid_or_too_short_rolling_configuration_is_rejected(arguments):
    with pytest.raises(ValueError):
        expanding_window_plan(
            historical_panel(), reserved_test_start="2022-01", as_of_month="2023-12", **arguments
        )
    with pytest.raises(ValueError, match="2개 미만"):
        expanding_window_plan(
            historical_panel(), reserved_test_start="2019-01", as_of_month="2023-12"
        )


def test_snapshot_cutoff_is_stricter_than_reserved_test_when_snapshot_is_earlier():
    plan = expanding_window_plan(
        historical_panel(), reserved_test_start="2023-01", as_of_month="2021-12"
    )
    assert plan["label_cutoff"] == "2021-12"
    assert plan["folds"][-1]["end"] == "2019-11"


def test_rolling_predictions_refit_without_using_final_holdout_prices():
    pytest.importorskip("sklearn")
    from housing_workbench.artifacts import _validate_results
    from housing_workbench.experiments import run_rolling_validation

    original = historical_panel()
    metrics, predictions, context = run_rolling_validation(
        original, reserved_test_start="2022-01", as_of_month="2023-12", include_xgboost=False
    )
    changed = original.copy()
    changed.loc[changed.month.ge("2022-01"), ["price_per_m2", "base_rate", "news_count"]] *= 3
    second_metrics, second, revised = run_rolling_validation(
        changed, reserved_test_start="2022-01", as_of_month="2023-12", include_xgboost=False
    )
    pd.testing.assert_frame_equal(metrics, second_metrics)
    pd.testing.assert_frame_equal(predictions, second)
    assert revised["summary"] == context["summary"]
    assert metrics.groupby("model").n_test.sum().eq(36).all()
    for fold in context["fold_contexts"]:
        _validate_results(
            original,
            predictions.loc[predictions.fold.eq(fold["fold"])],
            metrics.loc[metrics.fold.eq(fold["fold"])],
            {"experiment": fold},
        )
    mean_rows = predictions.loc[predictions.model.eq("과거 평균")]
    baseline = next(s for s in context["summary"] if s["model"] == "과거 평균")
    assert baseline["mae_pp"] == pytest.approx((mean_rows.y_pred - mean_rows.y_true).abs().mean())
    assert baseline["fold_wins_against_mean"] == 0
