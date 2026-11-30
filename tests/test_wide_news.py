import numpy as np
import pandas as pd
import pytest

from housing_workbench.dong_matching import llm_index
from housing_workbench.llm_tone import _title_id
from housing_workbench.wide_news import (
    estimate_cost,
    label_polarity,
    new_titles,
    read_body_scores,
    read_wide_locations,
    score_titles,
    title_scores_polarity,
    tone_index,
    within_district_shuffle,
)

MONTHS = ["2020-01", "2020-02"]


def _articles():
    rows = []
    for k in range(30):
        month = MONTHS[k % 2]
        gu = ("송파구",) if k < 24 else ()
        rows.append(
            {
                "article_id": f"a{k}",
                "month": month,
                "gu_mentions": gu,
                "title": f"제목 {k} {'상승' if k % 3 else '하락'}",
            }
        )
    return pd.DataFrame(rows)


def test_tone_index_with_label_polarity_matches_llm_index():
    articles = _articles()
    lookup = {_title_id(t): ("낙관" if "상승" in t else "비관") for t in articles.title[:-2]}
    expected, expected_stats = llm_index(articles, lookup, MONTHS)
    index, stats = tone_index(articles.assign(polarity=label_polarity(articles, lookup)), MONTHS)
    pd.testing.assert_frame_equal(index, expected)
    assert stats["unscored"] == expected_stats["unlabeled"] == 2
    assert stats["seoul_fallback_share"] == expected_stats["seoul_fallback_share"]


def test_new_titles_and_cost_estimate():
    articles = _articles()
    lookup = {_title_id(articles.title[0]): "중립"}
    assert len(new_titles(articles, lookup)) == 29
    estimate = estimate_cost(1000, {"input": 4000, "output": 500}, 100, {"input": 1, "output": 5})
    assert estimate["estimated_tokens"] == {"input": 40000, "output": 5000}
    assert estimate["estimated_usd"] == pytest.approx(0.07)


def test_within_district_shuffle_keeps_district_values_and_other_columns():
    panel = pd.DataFrame(
        {
            "gu_code": ["1"] * 5 + ["2"] * 5,
            "month": [f"2020-0{m}" for m in range(1, 6)] * 2,
            "news_tone": np.arange(10, dtype=float),
            "news_count": np.arange(10, 20, dtype=float),
            "price": np.arange(10, dtype=float),
        }
    )
    shuffled = within_district_shuffle(panel, 42)
    for gu in ("1", "2"):
        a, b = panel.loc[panel.gu_code.eq(gu)], shuffled.loc[shuffled.gu_code.eq(gu)]
        assert sorted(a.news_tone) == sorted(b.news_tone)
        # tone and count move together (same permutation)
        assert (b.news_count - b.news_tone).eq(10).all()
    assert not shuffled.news_tone.equals(panel.news_tone)
    pd.testing.assert_series_equal(shuffled.price, panel.price)
    pd.testing.assert_frame_equal(within_district_shuffle(panel, 42), shuffled)


def test_readers(tmp_path):
    pd.DataFrame(
        {"뉴스 식별자": ["a", "b"], "제목": ["t", "u"], "위치": ["송파구,잠실동", ""]}
    ).to_csv(tmp_path / "x.csv", index=False, encoding="utf-8-sig")
    locations = read_wide_locations([tmp_path / "x.csv"])
    assert locations.to_dict() == {"a": "송파구,잠실동", "b": ""}
    body = tmp_path / "body"
    body.mkdir()
    pd.DataFrame({"article_id": ["a", "b"], "polarity": [0.5, None]}).to_csv(
        body / "x.csv", index=False
    )
    assert read_body_scores(body).to_dict() == {"a": 0.5}


def test_read_news_drops_fully_blank_provider_rows(tmp_path):
    from housing_workbench.news import read_news

    path = tmp_path / "NewsResult_x.csv"
    pd.DataFrame(
        {
            "뉴스 식별자": ["a1", "", "a2"],
            "일자": ["20200101", "", "20200102"],
            "언론사": ["p", "", "p"],
            "제목": ["서울 아파트", "", "강남구 집값"],
            "분석제외 여부": ["", "", ""],
        }
    ).to_csv(path, index=False, encoding="utf-8-sig")
    frame = read_news(path)
    assert frame.article_id.tolist() == ["a1", "a2"]
    assert frame.attrs["quality"]["blank_rows_dropped"] == 1


class _FakeScorer:
    id2label = {0: "positive", 1: "neutral", 2: "negative"}

    def __call__(self, texts):
        return np.array([[0.7, 0.2, 0.1] if "상승" in t else [0.1, 0.2, 0.7] for t in texts])


def test_score_titles_scores_unique_titles_and_maps_back():
    articles = _articles()
    articles = pd.concat([articles, articles.iloc[:2].assign(article_id=["d0", "d1"])])
    scores = score_titles(articles, _FakeScorer(), batch_size=4)
    assert len(scores) == articles.title.nunique()
    polarity = title_scores_polarity(articles, scores.set_index("title_id").polarity)
    expected = np.where(articles.title.str.contains("상승"), 0.6, -0.6)
    assert np.allclose(polarity.to_numpy(), expected)
