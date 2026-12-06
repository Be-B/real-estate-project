import math

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from test_feature_groups import holdout, panel_with_news

from housing_workbench.llm_tone import _title_id
from housing_workbench.news import fit_news_topics
from housing_workbench.signal_search import (
    benjamini_hochberg,
    compare,
    run_specs,
    subgroup_labels,
    topic_tone,
)
from housing_workbench.signal_search import (
    test_end as last_mature_origin,
)
from housing_workbench.validation import price_labels


def panel_with_jeonse(**options):
    panel = panel_with_news(**options)
    panel["jeonse_per_m2"] = panel.price_per_m2 * panel.jeonse_ratio
    return panel


def test_default_target_is_unchanged_and_short_horizons_are_allowed():
    panel = panel_with_jeonse(months=60, districts=3)
    pd.testing.assert_frame_equal(price_labels(panel, 6, 1), price_labels(panel, 6, 1, "price"))
    for horizon in (1, 3):
        frame = price_labels(panel, horizon, 1).set_index(["gu_code", "month"])
        code = frame.index[0][0]
        now = frame.loc[(code, "2015-01")]
        later = frame.loc[(code, str(pd.Period("2015-01", freq="M") + horizon))]
        assert math.isclose(now.target, 100 * (later.price_per_m2 / now.price_per_m2 - 1))
        assert now.label_available_month == str(pd.Period("2015-01", freq="M") + horizon + 1)
    with pytest.raises(ValueError, match="예측 기간"):
        price_labels(panel, 2, 1)
    with pytest.raises(ValueError, match="목표"):
        price_labels(panel, 6, 1, "rent")


def test_trade_and_jeonse_targets_use_only_the_label_month_value():
    panel = panel_with_jeonse(months=60, districts=3)
    code = panel.gu_code.iloc[0]
    panel.loc[panel.gu_code.eq(code) & panel.month.eq("2016-04"), "trade_cnt"] = 0
    trade = price_labels(panel, 3, 1, "trade").set_index(["gu_code", "month"])
    jeonse = price_labels(panel, 6, 1, "jeonse").set_index(["gu_code", "month"])
    raw = panel.set_index(["gu_code", "month"])
    expected = 100 * math.log(raw.trade_cnt[(code, "2015-04")] / raw.trade_cnt[(code, "2015-01")])
    assert math.isclose(trade.target[(code, "2015-01")], expected)
    past = 100 * math.log(raw.trade_cnt[(code, "2015-01")] / raw.trade_cnt[(code, "2014-10")])
    assert math.isclose(trade.past_return[(code, "2015-01")], past)
    # A zero count leaves both changes that touch it missing.
    assert np.isnan(trade.target[(code, "2016-01")]) and np.isnan(
        trade.past_return[(code, "2016-07")]
    )
    j = raw.jeonse_per_m2
    assert math.isclose(
        jeonse.target[(code, "2015-01")], 100 * (j[(code, "2015-07")] / j[(code, "2015-01")] - 1)
    )
    # Features are unchanged by the target choice; changing a later value moves only labels.
    for frame in (trade, jeonse):
        pd.testing.assert_series_equal(
            frame.ret_12m, price_labels(panel, 6, 1).set_index(["gu_code", "month"]).ret_12m
        )
    changed = panel.copy()
    changed.loc[changed.month.gt("2015-04"), "trade_cnt"] *= 7
    again = price_labels(changed, 3, 1, "trade").set_index(["gu_code", "month"])
    assert math.isclose(again.target[(code, "2015-01")], trade.target[(code, "2015-01")])
    assert not math.isclose(again.target[(code, "2015-02")], trade.target[(code, "2015-02")])


def test_holdout_target_option_is_off_by_default_and_trains_on_the_new_label():
    panel = panel_with_jeonse()
    off = holdout(panel)
    explicit = holdout(panel, target="price", topic_tone=None)
    pd.testing.assert_frame_equal(off[1], explicit[1])
    assert off[2] == explicit[2] and "target" not in off[2]
    metrics, predictions, context = holdout(panel, target="trade", horizon=3)
    labels = price_labels(panel, 3, 1, "trade").set_index(["gu_code", "month"]).target
    rows = predictions.loc[predictions.feature_group.eq("B0")]
    expected = labels.reindex(pd.MultiIndex.from_arrays([rows.gu_code, rows.month])).to_numpy()
    np.testing.assert_allclose(rows.y_true, expected)
    assert context["target"]["name"] == "trade"
    assert {"B0", "B1"} <= set(context["features"])
    # Every training label is available before the first test origin.
    assert context["last_training_label_available_month"] < "2020-01"


def test_topic_tone_group_requires_a_training_only_topic_fit():
    panel = panel_with_jeonse()
    months = sorted(panel.month.unique())
    tones = pd.DataFrame(
        {"topic_tone_1": np.linspace(-1, 1, len(months))}, index=pd.Index(months, name="month")
    )
    tones.attrs["training_end"] = "2017-11"  # last training origin at horizon 24
    off = holdout(panel)
    _, predictions, context = holdout(panel, topic_tone=tones)
    assert context["features"]["B0topic"][-1] == "topic_tone_1"
    shared = predictions.feature_group.isin(["baseline", "B0", "B1"])
    pd.testing.assert_frame_equal(predictions.loc[shared].reset_index(drop=True), off[1])
    tones.attrs["training_end"] = "2017-12"
    with pytest.raises(ValueError, match="토픽 학습 종료"):
        holdout(panel, topic_tone=tones)


def topic_articles(future_title="미래 완전히 새로운 단어"):
    themes = ["금리 인상 거래 감소", "재건축 규제 완화", "전세 가격 상승"]
    rows = [
        {
            "article_id": f"a{i}",
            "month": f"2020-{i % 6 + 1:02}",
            "title": themes[i % 3] + f" 시장 전망 {i}",
        }
        for i in range(30)
    ]
    rows += [
        {"article_id": f"f{i}", "month": "2021-01", "title": future_title + str(i)}
        for i in range(5)
    ]
    return pd.DataFrame(rows)


def test_topic_tone_is_the_monthly_mean_label_within_argmax_topics():
    articles = topic_articles()
    labels = pd.DataFrame(
        {
            "title_id": articles.title.map(_title_id),
            "polarity": np.where(articles.title.str.contains("상승"), 1.0, -1.0),
        }
    ).iloc[:-1]  # one future title is unlabeled
    table, info = topic_tone(articles, labels, "2020-12", n_topics=3, top=2, tokenizer="regex")
    assert list(table.columns) == ["topic_tone_1", "topic_tone_2"]
    assert table.attrs["training_end"] == "2020-12"
    assert table.index.tolist() == sorted(articles.month.unique())
    assert table.stack().dropna().between(-1, 1).all()
    fit = fit_news_topics(articles, "2020-12", n_topics=3, return_article_topics=True)
    first = info["topics"][0]["lda_topic"]
    mask = np.array(fit["article_topics"]) == first
    polarity = articles.title.str.contains("상승").map({True: 1.0, False: -1.0})
    polarity.iloc[-1] = np.nan
    expected = polarity[mask].groupby(articles.month[mask]).mean()
    pd.testing.assert_series_equal(
        table.topic_tone_1.dropna(), expected.dropna(), check_names=False
    )
    shares = [topic["training_title_share"] for topic in info["topics"]]
    assert shares == sorted(shares, reverse=True)
    # Future titles cannot change the fitted topics or their ranking.
    other, other_info = topic_tone(
        topic_articles("급등 폭락 외계어"), labels, "2020-12", n_topics=3, top=2, tokenizer="regex"
    )
    assert [t["terms"] for t in info["topics"]] == [t["terms"] for t in other_info["topics"]]
    pd.testing.assert_frame_equal(table.loc[:"2020-12"], other.loc[:"2020-12"])


def test_benjamini_hochberg_matches_hand_computation():
    q = benjamini_hochberg([0.01, 0.04, 0.03, 0.5])
    np.testing.assert_allclose(q, [0.04, 0.16 / 3, 0.16 / 3, 0.5])
    np.testing.assert_allclose(benjamini_hochberg([0.2, 0.9]), [0.4, 0.9])
    assert len(benjamini_hochberg([])) == 0


def test_subgroups_and_comparisons_split_saved_predictions():
    panel = panel_with_news(districts=25)
    _, predictions, _ = holdout(panel, horizon=6)
    labels = subgroup_labels(predictions, panel)
    assert set(labels.district_group) == {
        "gangnam3",
        "mapo_yongsan_seongdong",
        "nowon_dobong_gangbuk",
        "other",
    }
    assert labels.loc[predictions.gu_code.eq("11680"), "district_group"].eq("gangnam3").all()
    positive = labels.regime.eq("regime_positive")
    assert labels.loc[positive, "ret_12m"].gt(0).all()
    whole = compare(predictions, group="B1", reference="B0", horizon=6, block=6)
    part = compare(
        predictions.loc[labels.district_group.eq("gangnam3")],
        group="B1",
        reference="B0",
        horizon=6,
        block=6,
    )
    assert {row["model"] for row in whole} == {"선형회귀", "랜덤포레스트"}
    assert all(row["paired_rows"] == 6 * 3 for row in part)
    for row in whole:
        assert row["diff"] == pytest.approx(row["mae_model"] - row["mae_reference"])


def test_specs_cover_items_one_to_four_and_end_at_the_last_mature_origin():
    specs = run_specs()
    assert len({spec["run_id"] for spec in specs}) == len(specs) == 11
    assert all(spec["run_id"].startswith("seoul-sig-") for spec in specs)
    assert last_mature_origin("2026-11", 6) == "2026-04"
    assert last_mature_origin("2026-11", 1) == "2026-09"
