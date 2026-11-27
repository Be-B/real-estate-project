import pandas as pd
import pytest

pytest.importorskip("sklearn")

from test_validation import historical_panel

from housing_workbench.experiments import run_holdout


def test_fixed_baselines_and_models_share_exactly_the_same_evaluation_keys():
    metrics, predictions, context = run_holdout(
        historical_panel(), test_start="2020-01", test_end="2020-06", include_xgboost=False
    )
    assert set(metrics.model) == {"과거 평균", "직전 변동률 지속", "선형회귀", "랜덤포레스트"}
    assert metrics.n_test.eq(12).all()
    for _, rows in predictions.groupby(["model", "feature_group"]):
        assert set(rows.month) == {f"2020-{m:02}" for m in range(1, 7)}
        assert set(rows.gu_code) == {"11110", "11680"}
    assert set(context["features"]) == {"B0"}  # no invented news feature group
    assert context["last_training_label_available_month"] < "2020-01"


def test_future_price_change_cannot_change_training_fit_or_holdout_predictions():
    original = historical_panel()
    first_metrics, first, context = run_holdout(
        original, test_start="2020-01", test_end="2020-06", include_xgboost=False
    )
    changed = original.copy()
    changed.loc[changed.month.ge("2022-01"), "price_per_m2"] *= 2
    _, second, revised = run_holdout(
        changed, test_start="2020-01", test_end="2020-06", include_xgboost=False
    )
    assert revised["train_digest"] == context["train_digest"]
    pd.testing.assert_series_equal(first.y_pred, second.y_pred)
    assert not first.y_true.equals(second.y_true)
    assert first_metrics.mae_pp.notna().all()


def test_xgboost_runs_in_analysis_environment():
    pytest.importorskip("xgboost")
    metrics, _, _ = run_holdout(historical_panel(), test_start="2020-01", test_end="2020-02")
    assert "XGBoost" in set(metrics.model)


def test_topic_features_fit_inside_training_period_and_ignore_later_headlines():
    panel = historical_panel()
    panel["news_count"] = 50
    panel["news_tone"] = panel.month.str[5:].astype(int) / 20 - 0.3
    themes = ["금리 인상 거래 감소", "재건축 규제 완화", "전세 가격 상승"]
    articles = pd.DataFrame(
        [
            {"article_id": f"{month}-{i}", "month": month, "title": theme}
            for month in sorted(panel.month.unique())
            for i, theme in enumerate(themes)
        ]
    )
    metrics, first, context = run_holdout(
        panel,
        test_start="2020-01",
        test_end="2020-06",
        include_xgboost=False,
        news_articles=articles,
    )
    assert set(context["features"]) == {"B0", "B1", "B2"}
    assert context["topic_fit"]["training_end_actual"] == "2017-11"
    assert metrics.n_test.eq(12).all()
    changed = articles.copy()
    changed.loc[changed.month.gt("2020-06"), "title"] = "나중 새로운 미래 제목"
    _, second, revised = run_holdout(
        panel,
        test_start="2020-01",
        test_end="2020-06",
        include_xgboost=False,
        news_articles=changed,
    )
    pd.testing.assert_series_equal(first.y_pred, second.y_pred)
    assert context["feature_train_digests"] == revised["feature_train_digests"]
    from housing_workbench.diagnostics import build_diagnostics

    diagnostic = build_diagnostics(
        panel,
        first,
        test_start="2020-01",
        as_of_month=context["as_of_month"],
        feature_groups=context["features"],
        topic_fit=context["topic_fit"],
    )
    assert {
        row["feature_group"] for row in diagnostic["permutation_importance"]["refit_checks"]
    } == {"B0", "B1", "B2"}
