import csv
import json
import zipfile

import pandas as pd
import pytest

from housing_workbench.news import aggregate_news, fit_news_topics, read_news


def write_news(path, rows, fieldnames=("뉴스 식별자", "일자", "언론사", "제목", "구", "수동 논조")):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def row(article_id="a1", date="20200101", title="강남구 집값 상승", gu="강남구", tone="0.5"):
    return {
        "뉴스 식별자": article_id,
        "일자": date,
        "언론사": "테스트일보",
        "제목": title,
        "구": gu,
        "수동 논조": tone,
    }


def test_csv_import_strict_dates_conflicting_ids_and_empty_titles(tmp_path):
    path = tmp_path / "news.csv"
    write_news(path, [row(), row("a2", "2020-02-30")])
    with pytest.raises(ValueError, match="일자"):
        read_news(path)
    write_news(path, [row(), row("a1", title="다른 기사")])
    with pytest.raises(ValueError, match="서로 다른"):
        read_news(path)
    write_news(path, [row(title="")])
    with pytest.raises(ValueError, match="안전하지"):
        read_news(path)
    write_news(path, [row(title="=주간 부동산 전망")])
    assert read_news(path).iloc[0].title == "=주간 부동산 전망"


def test_duplicate_title_date_is_removed_and_only_allowed_fields_remain(tmp_path):
    path = tmp_path / "news.csv"
    write_news(path, [row(), row("a2")])
    frame = read_news(path)
    assert len(frame) == 1
    assert set(frame) == {
        "article_id",
        "published_at",
        "month",
        "publisher",
        "title",
        "gu_mentions",
        "manual_tone",
    }
    assert frame.iloc[0].gu_mentions == ("강남구",)


@pytest.mark.parametrize("change", [{"tone": "-0.5"}, {"gu": "종로구"}, {"date": "20200102"}])
def test_same_id_conflicts_in_annotation_or_date_are_rejected(tmp_path, change):
    path = tmp_path / "news.csv"
    write_news(path, [row(), row(**change)])
    with pytest.raises(ValueError, match="같은 뉴스 식별자"):
        read_news(path)
    write_news(path, [row(), row()])
    assert len(read_news(path)) == 1


@pytest.mark.parametrize("change", [{"date": "20140201"}, {"gu": "종로구"}, {"tone": "-0.5"}])
def test_import_checks_conflicting_ids_across_files_before_creating_output(tmp_path, change):
    from test_validation import historical_panel

    from housing_workbench.cli import main

    panel_csv, bundle = tmp_path / "panel.csv", tmp_path / "panel"
    historical_panel(end="2014-02").to_csv(panel_csv, index=False)
    assert (
        main(
            [
                "import-panel",
                "--csv",
                str(panel_csv),
                "--source",
                "fixture",
                "--run-id",
                "fixture",
                "--output",
                str(bundle),
            ]
        )
        == 0
    )
    first, second, output = tmp_path / "first.csv", tmp_path / "second.csv", tmp_path / "news"
    write_news(first, [row(date="20140101")])
    write_news(second, [row(**({"date": "20140101"} | change))])
    arguments = [
        "import-news",
        "--bundle",
        str(bundle),
        "--files",
        str(first),
        str(second),
        "--coverage-start",
        "2014-01",
        "--coverage-end",
        "2014-02",
        "--run-id",
        "news",
        "--output",
        str(output),
    ]
    assert main(arguments) == 1
    assert not output.exists()
    write_news(second, [row(date="20140101")])
    assert main(arguments) == 0
    assert json.loads((output / "manifest.json").read_text())["news"]["articles"] == 1
    write_news(second, [row("different-id", date="20140101")])
    other = tmp_path / "title-dedup"
    assert main(arguments[:-1] + [str(other)]) == 0
    assert json.loads((other / "manifest.json").read_text())["news"]["articles"] == 1
    first.with_suffix(".json").write_text(
        json.dumps(
            {
                "source": "BigKinds authenticated official UI export",
                "start": "20150101",
                "end": "20150131",
            }
        )
    )
    wrong_period = tmp_path / "wrong-period"
    assert main(arguments[:-1] + [str(wrong_period)]) == 1
    assert not wrong_period.exists()


def test_cp949_and_first_relationship_xlsx_are_supported(tmp_path):
    csv_path = tmp_path / "news-cp949.csv"
    with csv_path.open("w", encoding="cp949", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=("뉴스식별자", "일자", "언론사", "제목"))
        writer.writeheader()
        writer.writerow(
            {"뉴스식별자": "a1", "일자": "20200101", "언론사": "신문", "제목": "집값 상승"}
        )
    assert read_news(csv_path).iloc[0].published_at == "2020-01-01"

    xlsx_path = tmp_path / "news.xlsx"
    workbook = '<workbook xmlns="x" xmlns:r="rel"><sheets><sheet name="뉴스" sheetId="1" r:id="rId9"/></sheets></workbook>'
    rels = '<Relationships><Relationship Id="rId9" Target="worksheets/news.xml"/></Relationships>'
    shared = (
        "<sst>"
        + "".join(
            f"<si><t>{value}</t></si>"
            for value in (
                "뉴스식별자",
                "일자",
                "언론사",
                "제목",
                "x1",
                "2020-01-02",
                "신문",
                "강남구 집값 하락",
            )
        )
        + "</sst>"
    )
    sheet = (
        '<worksheet><sheetData><row r="1">'
        + "".join(
            f'<c r="{column}1" t="s"><v>{index}</v></c>' for index, column in enumerate("ABCD")
        )
        + '</row><row r="2">'
        + "".join(
            f'<c r="{column}2" t="s"><v>{index}</v></c>'
            for index, column in enumerate("ABCD", start=4)
        )
        + "</row></sheetData></worksheet>"
    )
    with zipfile.ZipFile(xlsx_path, "w") as archive:
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", rels)
        archive.writestr("xl/sharedStrings.xml", shared)
        archive.writestr("xl/worksheets/news.xml", sheet)
    restored = read_news(xlsx_path)
    assert restored.iloc[0].published_at == "2020-01-02"
    assert restored.iloc[0].gu_mentions == ("강남구",)


def test_low_district_count_falls_back_to_seoul_and_unqueried_month_is_absent(tmp_path):
    path = tmp_path / "news.csv"
    rows = [row(f"a{i}", title=f"주택 시장 기사 {i}", gu="", tone=str(i / 10)) for i in range(4)]
    rows.append(row("district", title="강남구 집값 상승", tone="1"))
    write_news(path, rows)
    result = aggregate_news(read_news(path), ["2020-01", "2020-02"], min_articles=3)
    output = pd.DataFrame(result["rows"])
    january = output.loc[output.month.eq("2020-01") & output.gu.eq("강남구")].iloc[0]
    february = output.loc[output.month.eq("2020-02") & output.gu.eq("강남구")].iloc[0]
    assert january.used_seoul_fallback and january.news_count == 1 and january.seoul_count == 5
    assert january.tone_article_count == 5
    assert february.news_count == 0 and february.news_missing and february.tone_source == "missing"
    assert "2020-03" not in set(output.month)
    json.dumps(result, ensure_ascii=False, allow_nan=False)


def test_news_volume_keeps_district_units_across_tone_fallback_threshold(tmp_path):
    path = tmp_path / "news.csv"
    write_news(
        path,
        [row(f"g{i}", title=f"강남구 집값 상승 {i}") for i in range(10)]
        + [row(f"j{i}", title=f"종로구 집값 하락 {i}", gu="종로구") for i in range(9)]
        + [row(f"c{i}", title=f"서울 주택 기사 {i}", gu="") for i in range(100)],
    )
    output = pd.DataFrame(aggregate_news(read_news(path), ["2020-01"])["rows"]).set_index("gu")
    assert output.loc["강남구", "news_count"] == 10
    assert not output.loc["강남구", "used_seoul_fallback"]
    assert output.loc["종로구", "news_count"] == 9
    assert output.loc["종로구", "used_seoul_fallback"]
    assert output.loc["종로구", "tone_article_count"] == 119
    assert output.loc["중구", "news_count"] == 0


def test_unvalidated_direction_lexicon_is_opt_in(tmp_path):
    path = tmp_path / "news.csv"
    write_news(path, [row(tone="")])
    frame = read_news(path)
    default = pd.DataFrame(aggregate_news(frame, ["2020-01"], min_articles=1)["rows"])
    enabled = pd.DataFrame(
        aggregate_news(frame, ["2020-01"], min_articles=1, accept_unvalidated=True)["rows"]
    )
    assert default.news_tone.isna().all() and default.news_missing.all()
    assert enabled.loc[enabled.gu.eq("강남구"), "news_tone"].iloc[0] == 1
    assert "unvalidated_direction" in enabled.loc[enabled.gu.eq("강남구"), "tone_source"].iloc[0]


def topic_frame(extra_future=""):
    rows = []
    themes = ["금리 인상 거래 감소", "재건축 규제 완화", "전세 가격 상승"]
    for index in range(18):
        rows.append(
            {
                "article_id": f"a{index}",
                "month": f"2020-{index % 6 + 1:02}",
                "title": themes[index % 3] + f" 시장 전망 {index % 2}",
            }
        )
    rows.append(
        {"article_id": "future", "month": "2021-01", "title": extra_future or "미래 공급 변화"}
    )
    return pd.DataFrame(rows)


def test_future_titles_cannot_change_train_only_topic_terms():
    pytest.importorskip("sklearn")
    first = fit_news_topics(topic_frame("미래 완전히 새로운 단어"), "2020-12", n_topics=2)
    second = fit_news_topics(topic_frame("급등 폭락 외계어"), "2020-12", n_topics=2)
    assert first["status"] == second["status"] == "ok"
    assert first["topics"] == second["topics"]
    assert first["tfidf_terms"] == second["tfidf_terms"]
    assert all("title" not in item for item in first["monthly_topic_shares"])
    json.dumps(first, ensure_ascii=False, allow_nan=False)


def test_seeded_training_cap_and_optional_morphology_are_recorded():
    pytest.importorskip("sklearn")
    sampled = fit_news_topics(topic_frame(), "2020-12", n_topics=2, max_training_articles=10)
    assert sampled["training_articles"] == 10
    assert sampled["eligible_training_articles"] == 18
    assert (
        sampled["topics"]
        == fit_news_topics(
            topic_frame("바뀐 미래"), "2020-12", n_topics=2, max_training_articles=10
        )["topics"]
    )
    pytest.importorskip("kiwipiepy")
    result = fit_news_topics(topic_frame(), "2020-12", n_topics=2, tokenizer="kiwi")
    assert result["status"] == "ok" and result["text_processor"].startswith("Kiwi ")
