import math

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from test_clustering import panel_for_clustering

from housing_workbench.clustering import cluster_districts
from housing_workbench.experiments import (
    gangnam_spillover,
    news_attention_shock,
    policy_features,
    run_holdout,
    run_rolling_validation,
    validate_policy_events,
)


def events() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "announced_date": "2015-03-10",
                "name_ko": "가상 대책 1",
                "direction": "ease",
                "issuer": "국토교통부",
                "source_url": "https://example.test/1",
                "note": "",
            },
            {
                "announced_date": "2017-08-02",
                "name_ko": "가상 대책 2",
                "direction": "tighten",
                "issuer": "국토교통부",
                "source_url": "https://example.test/2",
                "note": "",
            },
            {
                "announced_date": "2017-08-02",
                "name_ko": "가상 공급 대책",
                "direction": "supply",
                "issuer": "기획재정부",
                "source_url": "https://example.test/3",
                "note": "",
            },
            {
                "announced_date": "2019-12-16",
                "name_ko": "가상 대책 3",
                "direction": "tighten",
                "issuer": "기획재정부",
                "source_url": "https://example.test/4",
                "note": "같은 달은 반영하지 않음",
            },
        ]
    )


def holdout(panel, **options):
    return run_holdout(
        panel, test_start="2020-01", test_end="2020-06", include_xgboost=False, **options
    )


def test_options_off_keep_existing_groups_and_new_groups_leave_b0_untouched():
    panel = panel_for_clustering(months=120)
    off = holdout(panel)
    explicit = holdout(panel, cluster_feature=False, policy_events=None)
    pd.testing.assert_frame_equal(off[0], explicit[0])
    pd.testing.assert_frame_equal(off[1], explicit[1])
    assert "cluster_feature" not in off[2] and "policy_feature" not in off[2]

    on_metrics, on_predictions, on_context = holdout(
        panel, cluster_feature=True, policy_events=events()
    )
    assert list(on_context["features"]) == ["B0", "B0c", "B0p"]
    old = on_predictions.feature_group.isin(["baseline", "B0"])
    pd.testing.assert_frame_equal(on_predictions.loc[old].reset_index(drop=True), off[1])
    pd.testing.assert_frame_equal(
        on_metrics.loc[on_metrics.feature_group.isin(["baseline", "B0"])].reset_index(drop=True),
        off[0],
    )
    assert on_context["feature_train_digests"]["B0"] == off[2]["feature_train_digests"]["B0"]
    for group in ("B0c", "B0p"):
        rows = on_predictions.loc[on_predictions.feature_group.eq(group)]
        assert set(zip(rows.gu_code, rows.month, strict=True)) == set(
            zip(off[1].gu_code, off[1].month, strict=True)
        )


def test_cluster_types_are_fitted_through_last_training_label_month_only():
    panel = panel_for_clustering(months=120)
    _, _, context = holdout(panel, cluster_feature=True)
    cluster = context["cluster_feature"]
    assert cluster["training_end"] == context["last_training_label_available_month"] == "2019-12"
    assert cluster["b0c_included"]
    expected = cluster_districts(panel, training_end="2019-12", seed=42)
    assert cluster["selected_k"] == expected["selected_k"]
    assert cluster["assignments"] == [
        {key: row[key] for key in ("gu_code", "gu", "cluster")} for row in expected["assignments"]
    ]
    assert context["features"]["B0c"][-1] == f"cluster_{expected['selected_k']}"

    changed = panel.copy()
    future = changed.month.ge("2020-01")
    changed.loc[future, "price_per_m2"] *= 40
    changed.loc[future, "trade_cnt"] *= 30
    _, _, revised = holdout(changed, cluster_feature=True)
    assert revised["cluster_feature"]["assignments"] == cluster["assignments"]
    assert revised["feature_train_digests"]["B0c"] == context["feature_train_digests"]["B0c"]


def test_too_few_districts_omit_b0c_with_a_reason():
    _, _, context = holdout(panel_for_clustering(months=120, districts=4), cluster_feature=True)
    assert "B0c" not in context["features"]
    assert context["cluster_feature"]["status"] == "insufficient_data"
    assert not context["cluster_feature"]["b0c_included"]


def test_rolling_folds_refit_cluster_types_before_each_validation_window():
    panel = panel_for_clustering(months=120)
    _, predictions, context = run_rolling_validation(
        panel,
        reserved_test_start="2022-01",
        as_of_month="2023-12",
        include_xgboost=False,
        cluster_feature=True,
        policy_events=events(),
    )
    for fold in context["fold_contexts"]:
        start = next(f["start"] for f in context["folds"] if f["fold"] == fold["fold"])
        assert fold["cluster_feature"]["training_end"] < start
        assert {"B0c", "B0p"} <= set(fold["features"])
    groups = {row["feature_group"] for row in context["summary"]}
    assert {"B0", "B0c", "B0p"} <= groups
    assert predictions.feature_group.eq("B0c").any()


def test_policy_gap_starts_the_month_after_announcement_and_tracks_latest_direction():
    months = pd.Series(
        ["2015-03", "2015-04", "2017-08", "2017-09", "2019-12", "2020-01", "2020-05"],
        index=range(10, 17),
    )
    table = policy_features(months, events())
    assert list(table.index) == list(months.index)
    assert math.isnan(table.loc[10, "policy_gap"])  # announced in the same month
    assert table.loc[10, ["policy_dir_tighten", "policy_dir_ease", "policy_dir_supply"]].eq(0).all()
    assert table.loc[11, "policy_gap"] == 1 and table.loc[11, "policy_dir_ease"] == 1
    assert table.loc[12, "policy_gap"] == 29 and table.loc[12, "policy_dir_ease"] == 1
    # Two announcements on the same day form one most-recent event with both directions.
    row = table.loc[13]
    assert row.policy_gap == 1
    assert (row.policy_dir_tighten, row.policy_dir_ease, row.policy_dir_supply) == (1, 0, 1)
    assert table.loc[14, "policy_gap"] == 28 and table.loc[14, "policy_dir_supply"] == 1
    assert table.loc[15, "policy_gap"] == 1
    assert (table.loc[15, "policy_dir_tighten"], table.loc[15, "policy_dir_supply"]) == (1, 0)
    assert table.loc[16, "policy_gap"] == 5


def test_b0p_rows_before_first_event_are_imputed_and_reported():
    late = events().assign(announced_date=["2016-03-10", "2017-08-02", "2017-08-02", "2019-12-16"])
    metrics, _, context = holdout(panel_for_clustering(months=120), policy_events=late)
    policy = context["policy_feature"]
    assert policy["events"] == 4
    assert policy["direction_counts"] == {"tighten": 2, "ease": 1, "supply": 1}
    assert policy["train_rows_before_first_event"] > 0
    assert policy["evaluation_rows_before_first_event"] == 0
    assert metrics.loc[metrics.feature_group.eq("B0p"), "mae_pp"].notna().all()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda frame: frame.drop(columns="source_url"), "열이 부족"),
        (lambda frame: frame.assign(direction="neutral"), "tighten, ease, supply"),
        (lambda frame: frame.assign(announced_date="2017/08/02"), "YYYY-MM-DD"),
        (lambda frame: frame.assign(source_url=""), "source_url"),
        (lambda frame: frame.assign(source_url="example.test"), "http"),
        (lambda frame: frame.iloc[0:0], "없습니다"),
    ],
)
def test_policy_event_file_is_validated(change, message):
    with pytest.raises(ValueError, match=message):
        validate_policy_events(change(events()))


def test_train_cli_records_cluster_and_policy_groups(tmp_path):
    from housing_workbench.artifacts import load_bundle
    from housing_workbench.cli import main

    pytest.importorskip("xgboost")
    csv, policy = tmp_path / "panel.csv", tmp_path / "policy.csv"
    panel_for_clustering(months=120).to_csv(csv, index=False)
    events().to_csv(policy, index=False)
    parent, output = tmp_path / "parent", tmp_path / "trained"
    assert (
        main(
            [
                "import-panel",
                "--csv",
                str(csv),
                "--source",
                "독립 합성 테스트 fixture",
                "--run-id",
                "test-only-parent",
                "--output",
                str(parent),
            ]
        )
        == 0
    )
    arguments = ["train", "--bundle", str(parent), "--test-start", "2020-01"]
    arguments += ["--test-end", "2020-06", "--run-id", "test-only-models", "--output", str(output)]
    assert main([*arguments, "--cluster-feature", "--policy-events", str(policy)]) == 0
    manifest = load_bundle(output).manifest
    experiment = manifest["experiment"]
    assert {"B0c", "B0p"} <= set(experiment["features"])
    assert experiment["policy_feature"]["source_file"] == "policy.csv"
    assert len(experiment["policy_feature"]["source_sha256"]) == 64
    assert "토픽 피처" in manifest["not_implemented"]


def panel_with_news(months=120, districts=25):
    panel = panel_for_clustering(months=months, districts=districts)
    t = (
        pd.PeriodIndex(panel.month, freq="M").year * 12
        + pd.PeriodIndex(panel.month, freq="M").month
    )
    panel["news_count"] = (20 + (t % 7) * 3 + panel.gu_code.astype(int) % 5).astype(float)
    panel["news_tone"] = ((t % 5) - 2) / 4
    return panel


def test_b0v_b0g_off_by_default_and_on_leave_existing_groups_untouched():
    panel = panel_with_news()
    off = holdout(panel)
    explicit = holdout(panel, news_attention_feature=False, gangnam_spillover_feature=False)
    pd.testing.assert_frame_equal(off[0], explicit[0])
    pd.testing.assert_frame_equal(off[1], explicit[1])
    assert off[2] == explicit[2]
    assert "news_attention_feature" not in off[2] and "gangnam_spillover_feature" not in off[2]

    on_metrics, on_predictions, on_context = holdout(
        panel, news_attention_feature=True, gangnam_spillover_feature=True
    )
    assert list(on_context["features"]) == ["B0", "B1", "B0v", "B0g"]
    old = on_predictions.feature_group.isin(["baseline", "B0", "B1"])
    pd.testing.assert_frame_equal(on_predictions.loc[old].reset_index(drop=True), off[1])
    pd.testing.assert_frame_equal(
        on_metrics.loc[on_metrics.feature_group.isin(["baseline", "B0", "B1"])].reset_index(
            drop=True
        ),
        off[0],
    )
    for group in ("B0", "B1"):
        assert on_context["feature_train_digests"][group] == off[2]["feature_train_digests"][group]


def test_news_attention_uses_only_the_previous_twelve_months():
    panel = panel_with_news(months=40, districts=2)
    shock = news_attention_shock(panel)
    one = panel.gu_code.eq(panel.gu_code.iloc[0])
    counts = panel.loc[one, "news_count"].to_numpy()
    values = shock[one].to_numpy()
    assert np.isnan(values[:12]).all()
    for t in (12, 20, 39):
        assert values[t] == pytest.approx(math.log(counts[t] / counts[t - 12 : t].mean()))
    changed = panel.copy()
    changed.loc[changed.month.ge("2015-09"), "news_count"] *= 10
    revised = news_attention_shock(changed)
    early = panel.month.lt("2015-09")
    pd.testing.assert_series_equal(revised[early], shock[early])


def test_gangnam_spillover_is_the_origin_month_mean_of_three_districts():
    from housing_workbench.validation import price_labels

    panel = panel_with_news(months=60)
    frame = price_labels(panel, 6, 1)
    spill = gangnam_spillover(frame)
    month = "2017-03"
    rows = frame.loc[frame.month.eq(month) & frame.gu_code.isin(["11680", "11650", "11710"])]
    target = spill.loc[frame.month.eq(month)]
    assert (target.gangnam3_ret_6m == rows.ret_6m.mean()).all()
    assert (target.gangnam3_ret_12m == rows.ret_12m.mean()).all()
    changed = panel.copy()
    changed.loc[changed.month.gt(month), "price_per_m2"] *= 3
    revised = gangnam_spillover(price_labels(changed, 6, 1))
    early = frame.month.le(month)
    pd.testing.assert_frame_equal(revised[early], spill[early])
    with pytest.raises(ValueError, match="강남구·서초구·송파구"):
        gangnam_spillover(frame.loc[~frame.gu_code.isin(["11680", "11650", "11710"])])


def test_train_cli_records_news_attention_and_gangnam_groups(tmp_path):
    from housing_workbench.artifacts import load_bundle
    from housing_workbench.cli import main

    pytest.importorskip("xgboost")
    csv, parent, output = tmp_path / "panel.csv", tmp_path / "parent", tmp_path / "trained"
    panel_with_news().to_csv(csv, index=False)
    importing = ["import-panel", "--csv", str(csv), "--source", "독립 합성 테스트 fixture"]
    assert main([*importing, "--run-id", "test-only-parent", "--output", str(parent)]) == 0
    arguments = ["train", "--bundle", str(parent), "--test-start", "2020-01"]
    arguments += ["--test-end", "2020-06", "--run-id", "test-only-models", "--output", str(output)]
    assert main([*arguments, "--news-attention-feature", "--gangnam-spillover-feature"]) == 0
    experiment = load_bundle(output).manifest["experiment"]
    assert {"B0v", "B0g"} <= set(experiment["features"])
    assert experiment["gangnam_spillover_feature"]["districts"] == ["11680", "11650", "11710"]
    assert "news_attention_feature" in experiment
