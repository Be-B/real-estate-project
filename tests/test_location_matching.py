"""Location-entity district assignment must match exact entities only and keep title matches."""

import json

import pandas as pd
from test_dong_matching import parent_bundle, write_inputs

from housing_workbench import location_matching as lm
from housing_workbench.artifacts import load_bundle

DICTIONARY = pd.DataFrame({"dong": ["잠실동", "화곡동"], "gu": ["송파구", "강서구"]})


def test_primary_names_are_full_district_and_dong_names():
    names = lm.entity_names(DICTIONARY, "primary")
    assert names["송파구"] == "송파구" and names["잠실동"] == "송파구"
    assert "송파" not in names


def test_secondary_adds_short_names_except_ambiguous():
    names = lm.entity_names(DICTIONARY, "secondary")
    assert names["송파"] == "송파구" and names["마포"] == "마포구"
    assert "강서" not in names and "중" not in names


def test_assign_uses_exact_entities_and_unions_title_mentions():
    articles = pd.DataFrame(
        {
            "article_id": ["a", "b", "c"],
            "gu_mentions": [("마포구",), (), ()],
            "title": ["x", "y", "z"],
            "month": ["2020-01"] * 3,
        }
    )
    locations = pd.Series(
        {"a": "송파구,서울", "b": "잠실동역,화곡,잠실동", "c": ""}, name="locations"
    )
    out = lm.assign(articles, locations, lm.entity_names(DICTIONARY, "primary"))
    assert out.gu_mentions.tolist() == [("마포구", "송파구"), ("송파구",), ()]
    # "잠실동역" and "화곡" are not exact names, so only "잠실동" counts for b.
    assert out.location_mentions.tolist() == [("송파구",), ("송파구",), ()]


def write_locations(directory, entities, only_earlier=0):
    directory.mkdir()
    pd.DataFrame({"article_id": list(entities), "locations": list(entities.values())}).to_csv(
        directory / "NewsResult_x.csv", index=False
    )
    checks = {"ids_unique": True, "ids_only_earlier": only_earlier, "ids_only_new": 0}
    (directory / "NewsResult_x.json").write_text(
        json.dumps({"file": "NewsResult_x.csv", "checks": checks})
    )
    return directory


def test_index_and_panel_cli_add_location_only_articles(tmp_path, capsys):
    news, labels, dictionary = write_inputs(tmp_path)
    # s013..s032 are Seoul-only "하락" titles; ten of them carry a 송파구 location entity.
    entities = {f"s{i:03d}": ("송파구,서울" if i < 23 else "서울,송파") for i in range(13, 33)}
    locations = write_locations(tmp_path / "loc", entities)
    index_dir = tmp_path / "index"
    command = ["index", "--files", str(news), "--locations", str(locations)]
    command += ["--dictionary", str(dictionary), "--labels", str(labels)]
    assert lm.main([*command, "--output", str(index_dir)]) == 0
    summary = json.loads((index_dir / "summary.json").read_text())
    assert summary["match"]["with_district_location_only"] == 10
    assert summary["index_after"]["district_rows"] == summary["index_before"]["district_rows"]
    index = pd.read_csv(index_dir / "district_month_index.csv", dtype={"gu_code": str})
    row = index.set_index(["gu_code", "month"]).loc[("11710", "2023-01")]
    assert row.news_count == 23 and abs(row.news_tone - 3 / 23) < 1e-9
    texts = "".join(path.read_text() for path in index_dir.iterdir())
    assert "합성" not in texts and "s013" not in texts

    output = tmp_path / "joined"
    panel = ["panel", "--bundle", str(parent_bundle(tmp_path, news))]
    panel += ["--index-dir", str(index_dir), "--run-id", "news-loc", "--output", str(output)]
    assert lm.main(panel) == 0
    joined = load_bundle(output)
    assert joined.manifest["label"] == lm.PANEL_LABEL
    assert joined.panel.set_index(["gu", "month"]).loc[("송파구", "2023-01")].news_count == 23

    secondary = tmp_path / "index2"
    assert lm.main([*command, "--rule", "secondary", "--output", str(secondary)]) == 0
    assert (
        json.loads((secondary / "summary.json").read_text())["match"]["with_district_location_only"]
        == 20
    )

    missing = write_locations(tmp_path / "loc_bad", entities, only_earlier=1)
    bad = ["index", "--files", str(news), "--locations", str(missing)]
    bad += ["--dictionary", str(dictionary), "--labels", str(labels)]
    assert lm.main([*bad, "--output", str(tmp_path / "index3")]) == 1
    assert "기존 기사 식별자" in capsys.readouterr().err


def test_appendix_k_reindex_builds_three_classifier_indexes(tmp_path):
    from housing_workbench import wide_news

    news, labels, dictionary = write_inputs(tmp_path)
    entities = {f"s{i:03d}": "송파구,서울" for i in range(13, 23)}
    locations = write_locations(tmp_path / "loc", entities)
    # Classifier-style scores: same sign as the synthetic label, no LLM involved.
    sign = {"낙관": 0.5, "중립": 0.0, "비관": -0.5}
    frame = pd.read_csv(labels)
    scores = tmp_path / "scores.csv"
    frame.assign(polarity=frame.label.map(sign))[["title_id", "polarity"]].to_csv(
        scores, index=False
    )
    out = tmp_path / "k"
    command = ["reindex", "--files", str(news), "--locations", str(locations)]
    command += ["--dictionary", str(dictionary), "--title-scores", str(scores)]
    assert wide_news.main([*command, "--output", str(out)]) == 0
    counts = {}
    for measure in ("k-title", "k-dong", "k-loc"):
        summary = json.loads((out / measure / "summary.json").read_text())
        assert "no LLM" in summary["tone_method"] and "tone_definition" in summary
        counts[measure] = summary["index_after"]["district_rows"]
    assert counts["k-title"] <= counts["k-dong"] <= counts["k-loc"]
    index = pd.read_csv(out / "k-loc" / "district_month_index.csv", dtype={"gu_code": str})
    row = index.set_index(["gu_code", "month"]).loc[("11710", "2023-01")]
    assert row.news_count == 23
    assert wide_news.main([*command, "--output", str(out)]) == 1
