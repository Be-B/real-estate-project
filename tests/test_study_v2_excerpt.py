import json

import numpy as np
import pandas as pd

from housing_workbench import study_v2_excerpt as x


def test_combined_text_and_earliest_texts_pick_earliest_article():
    articles = pd.DataFrame(
        {
            "title_id": ["a", "a", "b"],
            "title": ["집값 상승", "집값 상승", "전세 하락"],
            "month": ["2015-02", "2014-03", "2016-01"],
            "published_at": ["2015-02-01", "2014-03-05", "2016-01-02"],
            "article_id": ["x2", "x1", "x3"],
            "excerpt": ["둘째", "첫째", ""],
        }
    )
    articles["text"] = x.combined_text(articles.title, articles.excerpt)
    assert articles.text.tolist() == ["집값 상승 둘째", "집값 상승 첫째", "전세 하락"]
    texts = x.earliest_texts(articles)
    assert texts.set_index("title_id").loc["a", "article_id"] == "x1"
    assert texts.set_index("title_id").loc["a", "month"] == "2014-03"
    train, holdout = x.split_texts(texts, {"a": "낙관", "b": "비관"}, "2015-12", "2016-01")
    assert train.title_id.tolist() == ["a"] and holdout.title_id.tolist() == ["b"]


def test_title_mean_scores_average_articles_with_same_title():
    articles = pd.DataFrame({"title_id": ["a", "a", "b"]})
    scores = x.title_mean_scores(articles, np.array([0.2, 0.6, -0.5]))
    assert dict(zip(scores.title_id, scores.polarity, strict=True)) == {"a": 0.4, "b": -0.5}


def test_analysis_files_exclude_2026_11(tmp_path):
    for stem in ("NewsResult_20261001-20261031", "NewsResult_20261101-20261130"):
        (tmp_path / f"{stem}.csv").write_text("")
    assert [p.stem for p in x.analysis_files(tmp_path)] == ["NewsResult_20261001-20261031"]


def test_read_excerpts_uses_sidecar_paths(tmp_path):
    (tmp_path / "excerpt").mkdir()
    pd.DataFrame(
        {"article_id": ["a"], "date": ["20200101"], "publisher": ["P"], "title": ["t"],
         "excerpt": ["본문"]}
    ).to_parquet(tmp_path / "excerpt" / "f.parquet")  # fmt: skip
    (tmp_path / "f.json").write_text(json.dumps({"excerpt": {"file": "excerpt/f.parquet"}}))
    assert x.read_excerpts([tmp_path / "f.csv"]).to_dict() == {"a": "본문"}


def test_workspace_points_direction_v1_at_measure(tmp_path):
    for item in x.WORKSPACE_LINKS:
        (tmp_path / item).mkdir(parents=True)
    measure = tmp_path / "data/processed/direction-x13-tfidf"
    measure.mkdir(parents=True)
    workspace = x.make_workspace("T", measure.relative_to(tmp_path), root=tmp_path)
    assert (workspace / "data/processed/direction-v1").resolve() == measure.resolve()
    assert (workspace / "data/processed/study-v2").is_dir()
    assert (workspace / "data/processed/kb-v1").is_symlink()


def test_kit_guide_mentions_excerpt_and_c2_features():
    guide = "\n".join(x.kit_guide())
    assert "본문 발췌" in guide and "제목만 보고" not in guide
    features = x.c2_news_features()
    assert set(features["SN+"]) - set(features["S+"]) == {
        "news_tone",
        "news_count_log",
        "seoul_tone",
    }
    assert set(features["N+"]) - set(features["F+"]) == {
        "news_tone",
        "news_count_log",
        "seoul_tone",
    }


def test_ai_workbook_path_is_a_marked_copy_and_label_score_needs_labeler():
    import pytest

    path = x.ai_workbook_path("ai:claude-opus-5-5")
    assert path.name == "뉴스제목+발췌-라벨링_AI라벨-opus.xlsx"
    assert path != x.WORKBOOK and path.parent == x.KIT
    with pytest.raises(SystemExit):
        x.main(["label-score", "--sheet", "x.xlsx"])
