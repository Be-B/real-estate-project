"""Legal-dong district matching on synthetic raw rows and synthetic (not real) titles."""

import hashlib
import json

import pandas as pd
import pytest

from housing_workbench import dong_matching as dm
from housing_workbench.artifacts import load_bundle
from housing_workbench.llm_tone import _title_id
from housing_workbench.news import aggregate_news
from housing_workbench.news_sentiment import load_articles


def write_raw(root, kind, gu_code, month, dongs, sgg=None):
    path = root / kind / gu_code / f"{month}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"umdNm": dong, "sggCd": sgg or gu_code} for dong in dongs]
    path.write_text(json.dumps({"rows": rows}, ensure_ascii=False))


def raw_tree(root):
    write_raw(root, "sale", "11710", "201401", ["잠실동", "잠실동", "가락동 "])
    write_raw(root, "rent", "11710", "202001", ["잠실동", "신천동"])
    write_raw(root, "sale", "11350", "201405", ["중계동", "상계동"])
    write_raw(root, "sale", "11110", "201406", ["계동"])
    write_raw(root, "sale", "11680", "201402", ["신사동"])
    write_raw(root, "rent", "11380", "201403", ["신사동"])
    write_raw(root, "sale", "11650", "201312", ["반포동"])  # before 2014-01: ignored
    return root


def test_dictionary_counts_rows_and_excludes_names_in_two_districts(tmp_path):
    counts = dm.collect_dong_rows(raw_tree(tmp_path / "raw"))
    dictionary, excluded = dm.build_dictionary(counts)
    assert "반포동" not in set(counts.dong)
    assert excluded.dong.tolist() == ["신사동"]
    assert excluded.gu_codes.tolist() == ["11380|11680"] and excluded.rows.tolist() == [2]
    jamsil = dictionary.set_index("dong").loc["잠실동"]
    assert (jamsil.gu, jamsil.sale_rows, jamsil.rent_rows) == ("송파구", 2, 1)
    assert (jamsil.first_month, jamsil.last_month) == ("2014-01", "2020-01")
    assert "가락동" in set(dictionary.dong)  # whitespace stripped
    assert list(dictionary.columns) == dm.DICTIONARY_COLUMNS


def test_dictionary_rejects_row_from_another_district(tmp_path):
    write_raw(tmp_path, "sale", "11710", "201401", ["잠실동"], sgg="11680")
    with pytest.raises(ValueError, match="시군구"):
        dm.collect_dong_rows(tmp_path)


def test_match_requires_word_start_and_prefers_longest_name(tmp_path):
    dictionary, excluded = dm.build_dictionary(dm.collect_dong_rows(raw_tree(tmp_path)))
    pattern, lookup = dm.compile_matcher(dictionary, excluded.dong.tolist())
    assert dm.match_dongs("합성 중계동 아파트", pattern, lookup) == ("중계동",)
    assert dm.match_dongs("합성 계동 한옥", pattern, lookup) == ("계동",)
    assert dm.match_dongs("[계동]·잠실동에 합성", pattern, lookup) == ("계동", "잠실동")
    assert dm.match_dongs("합성 신사동 상가", pattern, lookup) == ()  # ambiguous name
    assert dm.match_dongs("잠실 합성 단지", pattern, lookup) == ()  # abbreviation not used


def test_expand_mentions_unions_district_names_and_dongs(tmp_path):
    dictionary, excluded = dm.build_dictionary(dm.collect_dong_rows(raw_tree(tmp_path)))
    articles = pd.DataFrame(
        {
            "title": ["강남구 잠실동 합성", "중계동 합성", "합성 무관"],
            "gu_mentions": [("강남구",), (), ()],
        }
    )
    out = dm.expand_mentions(articles, dictionary, excluded.dong.tolist())
    assert out.gu_mentions.tolist() == [("강남구", "송파구"), ("노원구",), ()]
    assert out.gu_mentions_name.tolist() == [("강남구",), (), ()]
    stats = dm.match_stats(out)
    assert (stats["with_district_before"], stats["with_district_after"]) == (1, 2)
    assert stats["gained_district"] == 1 and stats["with_new_district_label"] == 2


def synthetic_titles():
    rows = [("2023-01-05", f"잠실동 합성 상승 {i}") for i in range(10)]
    rows += [("2023-01-06", f"송파구 합성 상승 {i}") for i in range(3)]
    rows += [("2023-01-07", f"서울 합성 하락 {i}") for i in range(20)]
    rows += [("2023-02-03", f"중계동 합성 보합 {i}") for i in range(4)]
    rows.append(("2023-02-04", "잠실동 합성 미라벨"))
    return rows


def write_inputs(tmp_path):
    rows = synthetic_titles()
    news = tmp_path / "news.csv"
    pd.DataFrame(
        {
            "뉴스 식별자": [f"s{i:03d}" for i in range(len(rows))],
            "일자": [date.replace("-", "") for date, _ in rows],
            "언론사": "합성일보",
            "제목": [title for _, title in rows],
        }
    ).to_csv(news, index=False)
    label = {"상승": "낙관", "하락": "비관", "보합": "중립"}
    labels = tmp_path / "labels.csv"
    pd.DataFrame(
        [
            {"title_id": _title_id(title), "label": label[title.split()[2]]}
            for _, title in rows
            if "미라벨" not in title
        ]
    ).to_csv(labels, index=False)
    dictionary = tmp_path / "ref" / "seoul_dong_to_gu.csv"
    assert (
        dm.main(
            ["dictionary", "--raw", str(raw_tree(tmp_path / "raw")), "--output", str(dictionary)]
        )
        == 0
    )
    return news, labels, dictionary


def test_llm_index_uses_dong_matches_for_district_tone(tmp_path):
    news, labels, dictionary_path = write_inputs(tmp_path)
    dictionary, ambiguous = dm._read_dictionary(dictionary_path)
    assert ambiguous == ["신사동"]
    articles = load_articles([news])
    lookup = dict(pd.read_csv(labels).values)
    months = ["2023-01", "2023-02"]
    before, before_stats = dm.llm_index(articles, lookup, months)
    after, after_stats = dm.llm_index(
        dm.expand_mentions(articles, dictionary, ambiguous), lookup, months
    )
    key = ["gu", "month"]
    songpa_before = before.set_index(key).loc[("송파구", "2023-01")]
    songpa_after = after.set_index(key).loc[("송파구", "2023-01")]
    assert songpa_before.used_seoul_fallback and songpa_before.news_count == 3
    assert not songpa_after.used_seoul_fallback and songpa_after.news_count == 13
    assert songpa_after.news_tone == pytest.approx(1.0)
    # The unlabeled title still counts in news_count but not in the tone.
    feb = after.set_index(key).loc[("송파구", "2023-02")]
    assert feb.news_count == 1 and feb.used_seoul_fallback
    assert after.set_index(key).loc[("노원구", "2023-02")].news_count == 4
    assert after_stats["seoul_fallback_share"] < before_stats["seoul_fallback_share"]


def parent_bundle(tmp_path, news):
    articles = load_articles([news])
    months = ["2023-01", "2023-02"]
    old = pd.DataFrame(aggregate_news(articles, months, accept_unvalidated=True)["rows"])
    old = old.loc[old.gu.isin(["송파구", "노원구"])]
    panel = old.assign(
        price_per_m2=1000.0, jeonse_ratio=0.6, base_rate=3.5, trade_cnt=10, missing_price=False
    )
    parent = tmp_path / "parent"
    parent.mkdir()
    panel.to_csv(parent / "district_month.csv", index=False)
    inputs = [{"name": news.name, "sha256": hashlib.sha256(news.read_bytes()).hexdigest()}]
    manifest = {
        "run_id": "news-parent",
        "is_demo": False,
        "panel_sha256": hashlib.sha256((parent / "district_month.csv").read_bytes()).hexdigest(),
        "news": {"coverage_months": months, "tone_method": "old", "inputs": inputs},
    }
    (parent / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False))
    return parent


def test_index_and_panel_cli_replace_news_columns_without_text(tmp_path, capsys):
    news, labels, dictionary = write_inputs(tmp_path)
    index_dir = tmp_path / "index"
    command = ["index", "--files", str(news), "--dictionary", str(dictionary)]
    command += ["--labels", str(labels), "--output", str(index_dir)]
    assert dm.main(command) == 0
    summary = json.loads((index_dir / "summary.json").read_text())
    assert summary["match"]["gained_district"] == 15
    assert summary["index_after"]["district_rows"] == summary["index_before"]["district_rows"] + 1
    texts = "".join(path.read_text() for path in index_dir.iterdir())
    assert "합성" not in texts and "s000" not in texts
    assert dm.main(command) == 1

    parent = parent_bundle(tmp_path, news)
    output = tmp_path / "joined"
    panel_command = ["panel", "--bundle", str(parent), "--index-dir", str(index_dir)]
    panel_command += ["--run-id", "news-dong", "--output", str(output)]
    assert dm.main(panel_command) == 0
    before, after = load_bundle(parent), load_bundle(output)
    assert list(after.panel.columns) == list(before.panel.columns)
    unchanged = [c for c in before.panel.columns if c not in dm.PANEL_NEWS_COLUMNS]
    pd.testing.assert_frame_equal(after.panel[unchanged], before.panel[unchanged])
    assert after.panel.news_count.ge(before.panel.news_count).all()
    assert after.panel.district_count.equals(after.panel.news_count)
    row = after.panel.set_index(["gu", "month"]).loc[("송파구", "2023-01")]
    assert row.news_count == 13 and not row.used_seoul_fallback
    news_manifest = after.manifest["news"]
    assert news_manifest["inputs"] == before.manifest["news"]["inputs"]
    assert (
        news_manifest["district_matching"]["dictionary"]["names"] == summary["dictionary"]["names"]
    )
    assert after.manifest["news_previous"]["tone_method"] == "old"
    assert after.manifest["parent_run_id"] == "news-parent"
    assert dm.main(panel_command) == 1
    assert "이미 있습니다" in capsys.readouterr().err


def test_panel_refuses_smaller_district_counts(tmp_path, capsys):
    news, labels, dictionary = write_inputs(tmp_path)
    index_dir = tmp_path / "index"
    command = ["index", "--files", str(news), "--dictionary", str(dictionary)]
    assert dm.main([*command, "--labels", str(labels), "--output", str(index_dir)]) == 0
    parent = parent_bundle(tmp_path, news)
    panel = pd.read_csv(parent / "district_month.csv", dtype={"gu_code": str})
    panel.loc[0, "news_count"] += 100
    panel.to_csv(parent / "district_month.csv", index=False)
    manifest = json.loads((parent / "manifest.json").read_text())
    manifest["panel_sha256"] = hashlib.sha256(
        (parent / "district_month.csv").read_bytes()
    ).hexdigest()
    (parent / "manifest.json").write_text(json.dumps(manifest))
    bad = ["panel", "--bundle", str(parent), "--index-dir", str(index_dir)]
    assert dm.main([*bad, "--run-id", "x", "--output", str(tmp_path / "bad")]) == 1
    assert "기사 수" in capsys.readouterr().err
