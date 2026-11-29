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


def test_default_youtube_options_preserve_existing_outputs():
    panel = historical_panel()
    implicit = run_holdout(panel, test_start="2020-01", test_end="2020-06", include_xgboost=False)
    explicit = run_holdout(
        panel,
        test_start="2020-01",
        test_end="2020-06",
        include_xgboost=False,
        origin_start=None,
        youtube_features=False,
    )
    pd.testing.assert_frame_equal(implicit[0], explicit[0])
    pd.testing.assert_frame_equal(implicit[1], explicit[1])
    assert implicit[2]["feature_train_digests"] == explicit[2]["feature_train_digests"]
    assert implicit[2]["origin_start"] is None
    assert implicit[2]["youtube_coverage"]["status"] == "not_requested"


def test_origin_filter_is_applied_after_pre_origin_lag_history_is_built():
    panel = historical_panel()
    _, _, original = run_holdout(
        panel,
        test_start="2023-01",
        test_end="2023-06",
        horizon=6,
        origin_start="2020-01",
        include_xgboost=False,
    )
    changed = panel.copy()
    changed.loc[changed.month.eq("2019-12"), "price_per_m2"] *= 2
    _, _, revised = run_holdout(
        changed,
        test_start="2023-01",
        test_end="2023-06",
        horizon=6,
        origin_start="2020-01",
        include_xgboost=False,
    )
    assert original["origin_start"] == "2020-01"
    assert original["train_months"] == revised["train_months"]
    assert original["target_distribution"] == revised["target_distribution"]
    assert original["train_digest"] != revised["train_digest"]


@pytest.mark.parametrize("value", ["2020-1", "20-01", "2020-13", "not-a-month", 202001])
def test_origin_start_requires_yyyy_mm(value):
    with pytest.raises(ValueError, match="YYYY-MM"):
        run_holdout(
            historical_panel(),
            test_start="2020-01",
            test_end="2020-06",
            include_xgboost=False,
            origin_start=value,
        )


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


def youtube_panel() -> pd.DataFrame:
    panel = historical_panel()
    panel["news_count"] = 50
    panel["news_tone"] = 0.1
    panel["yt_tone"] = panel.month.str[5:].astype(int) / 100
    panel["yt_comment_count"] = 10
    panel["yt_available"] = 1
    return panel


def test_youtube_features_require_the_measurement_columns_and_news_b1():
    with pytest.raises(ValueError, match="YouTube 보조 실험 열"):
        run_holdout(
            historical_panel(),
            test_start="2020-01",
            test_end="2020-06",
            include_xgboost=False,
            youtube_features=True,
        )
    panel = historical_panel()
    panel["yt_tone"] = 0.1
    panel["yt_comment_count"] = 10
    panel["yt_available"] = 1
    with pytest.raises(ValueError, match="뉴스 B1"):
        run_holdout(
            panel,
            test_start="2020-01",
            test_end="2020-06",
            include_xgboost=False,
            youtube_features=True,
        )


def test_y1_uses_the_same_evaluation_keys_and_future_youtube_values_do_not_change_fit():
    panel = youtube_panel()
    metrics, first, context = run_holdout(
        panel,
        test_start="2020-01",
        test_end="2020-06",
        include_xgboost=False,
        youtube_features=True,
    )
    assert set(context["features"]) == {"B0", "B1", "Y1"}
    assert context["youtube_coverage"]["status"] == "included"
    assert metrics.n_test.eq(12).all()
    expected_keys = set(
        first.loc[first.feature_group.eq("baseline"), ["gu_code", "month"]].itertuples(
            index=False, name=None
        )
    )
    for _, rows in first.groupby(["model", "feature_group"]):
        assert set(rows[["gu_code", "month"]].itertuples(index=False, name=None)) == expected_keys

    changed = panel.copy()
    changed.loc[changed.month.between("2020-01", "2020-06"), "yt_tone"] += 10
    _, second, revised = run_holdout(
        changed,
        test_start="2020-01",
        test_end="2020-06",
        include_xgboost=False,
        youtube_features=True,
    )
    assert context["feature_train_digests"] == revised["feature_train_digests"]
    pd.testing.assert_series_equal(
        first.loc[first.feature_group.ne("Y1"), "y_pred"].reset_index(drop=True),
        second.loc[second.feature_group.ne("Y1"), "y_pred"].reset_index(drop=True),
    )


def test_youtube_gate_counts_unique_available_months_instead_of_district_rows():
    panel = youtube_panel()
    training_months = sorted(panel.loc[panel.month.le("2017-11"), "month"].unique())[-23:]
    panel["yt_available"] = 0
    panel["yt_tone"] = None
    available = panel.month.isin([*training_months, *[f"2020-{month:02}" for month in range(1, 7)]])
    panel.loc[available, "yt_available"] = 1
    panel.loc[available, "yt_tone"] = 0.1
    metrics, _, context = run_holdout(
        panel,
        test_start="2020-01",
        test_end="2020-06",
        include_xgboost=False,
        youtube_features=True,
    )
    coverage = context["youtube_coverage"]
    assert coverage["training_available_months"] == 23
    assert coverage["evaluation_available_months"] == 6
    assert coverage["status"] == "insufficient"
    assert "Y1" not in context["features"]
    assert "Y1" not in set(metrics.feature_group)


def test_opinion_only_groups_are_added_only_when_requested_and_keep_existing_outputs():
    panel = youtube_panel()
    options = dict(
        test_start="2020-01", test_end="2020-06", include_xgboost=False, youtube_features=True
    )
    default_metrics, default_predictions, default_context = run_holdout(panel, **options)
    metrics, predictions, context = run_holdout(panel, **options, opinion_only=True)
    assert set(default_context["features"]) == {"B0", "B1", "Y1"}
    assert list(context["features"]) == ["B0", "B1", "Y1", "G0", "N", "Yo"]
    assert context["features"]["G0"] == []
    assert context["features"]["N"] == ["news_tone", "news_count"]
    assert context["features"]["Yo"] == ["yt_tone", "yt_comment_count", "yt_available"]
    existing = predictions.feature_group.isin(["baseline", "B0", "B1", "Y1"])
    pd.testing.assert_frame_equal(
        default_predictions, predictions.loc[existing].reset_index(drop=True)
    )
    pd.testing.assert_frame_equal(
        default_metrics,
        metrics.loc[metrics.feature_group.isin(["baseline", "B0", "B1", "Y1"])].reset_index(
            drop=True
        ),
    )
    for _, rows in predictions.groupby(["model", "feature_group"]):
        assert len(rows) == 12


def test_g0_fits_with_district_one_hot_only_and_opinion_groups_follow_coverage_rules():
    metrics, predictions, context = run_holdout(
        historical_panel(),
        test_start="2020-01",
        test_end="2020-06",
        include_xgboost=False,
        opinion_only=True,
    )
    # Without news or YouTube columns only G0 is added.
    assert set(context["features"]) == {"B0", "G0"}
    g0 = predictions.loc[predictions.feature_group.eq("G0") & predictions.model.eq("선형회귀")]
    # District one-hot alone predicts one constant per district.
    assert g0.groupby("gu_code").y_pred.nunique().eq(1).all()
    assert metrics.loc[metrics.feature_group.eq("G0"), "mae_pp"].notna().all()
