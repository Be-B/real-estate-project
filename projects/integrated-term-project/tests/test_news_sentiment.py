import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from housing_workbench import news_sentiment as ns
from housing_workbench.artifacts import load_bundle
from housing_workbench.news import aggregate_news


class FakeScorer:
    """Config order deliberately differs from the conventional positive/neutral/negative."""

    id2label = {0: "negative", 1: "positive", 2: "neutral"}
    metadata = {"device": "cpu", "torch": "test", "transformers": "test"}

    def __call__(self, texts):
        rows = []
        for text in texts:
            if "up" in text:
                rows.append([0.1, 0.8, 0.1])
            elif "down" in text:
                rows.append([0.7, 0.1, 0.2])
            else:
                rows.append([0.2, 0.2, 0.6])
        return np.array(rows)


def synthetic_titles():
    """(date, title) pairs; titles are synthetic fixtures, not real headlines."""
    rows = []
    for i in range(12):
        rows.append(("2023-01-05", f"강남구 up 합성 {i}" + "가" * i))
    for i in range(3):
        rows.append(("2023-01-06", f"종로구 down 합성 {i}"))
    for i in range(4):
        rows.append(("2023-01-07", f"서울 보합 합성 {i}"))
    for i in range(11):
        rows.append(("2023-02-03", f"종로구 down 합성 2월 {i}"))
    rows.append(("2023-02-04", "강남구 up 합성 2월"))
    return rows


def write_news_files(tmp_path):
    rows = synthetic_titles()
    half = len(rows) // 2
    paths = []
    for number, chunk in enumerate((rows[:half], rows[half:])):
        frame = pd.DataFrame(
            {
                "뉴스 식별자": [f"a{number}-{i:03d}" for i in range(len(chunk))],
                "일자": [date.replace("-", "") for date, _ in chunk],
                "언론사": "합성일보",
                "제목": [title for _, title in chunk],
            }
        )
        path = tmp_path / f"news_{number}.csv"
        frame.to_csv(path, index=False)
        paths.append(path)
    return paths


def test_score_headlines_uses_config_label_order_and_keeps_row_order(tmp_path):
    articles = ns.load_articles(write_news_files(tmp_path))
    scored = ns.score_headlines(articles, scorer=FakeScorer(), batch_size=4)
    assert scored.article_id.tolist() == articles.article_id.tolist()
    up = articles.title.str.contains("up").to_numpy()
    down = articles.title.str.contains("down").to_numpy()
    assert np.allclose(scored.p_positive[up], 0.8) and np.allclose(scored.p_negative[up], 0.1)
    assert np.allclose(scored.polarity[up], 0.7)
    assert np.allclose(scored.polarity[down], -0.6)
    assert set(scored.model_label[up]) == {"positive"}
    assert set(scored.model_label[down]) == {"negative"}
    assert set(scored.model_label[~up & ~down]) == {"neutral"}
    assert "title" not in scored and "text" not in scored


def test_load_articles_dedupes_like_import_news(tmp_path):
    paths = write_news_files(tmp_path)
    duplicate = pd.read_csv(paths[0], dtype=str).iloc[:2]
    duplicate["뉴스 식별자"] = ["dup-1", "dup-2"]  # same date and title, new identifiers
    duplicate.to_csv(tmp_path / "news_dup.csv", index=False)
    articles = ns.load_articles([*paths, tmp_path / "news_dup.csv"])
    assert len(articles) == len(synthetic_titles())


def test_monthly_fallback_rule_matches_aggregate_news(tmp_path):
    articles = ns.load_articles(write_news_files(tmp_path))
    scored = ns.score_headlines(articles, scorer=FakeScorer())
    months = ["2023-01", "2023-02", "2023-03"]
    index = ns.aggregate_monthly(scored, months)
    # aggregate_news with manual tone equal to the model polarity is the reference rule.
    reference_input = articles.assign(manual_tone=scored.polarity.to_numpy())
    reference = pd.DataFrame(aggregate_news(reference_input, months)["rows"])
    for column in [
        "gu_code",
        "month",
        "news_count",
        "district_count",
        "seoul_count",
        "used_seoul_fallback",
        "news_missing",
        "tone_article_count",
        "scored_articles",
    ]:
        assert index[column].tolist() == reference[column].tolist(), column
    assert np.allclose(
        index.news_tone.astype(float), reference.news_tone.astype(float), equal_nan=True
    )
    assert index.tone_source.str.replace("_model", "").tolist() == (
        reference.tone_source.str.replace("_manual", "").tolist()
    )
    gangnam = index.loc[index.gu.eq("강남구") & index.month.eq("2023-01")].iloc[0]
    assert gangnam.tone_source == "district_model" and gangnam.news_count == 12
    assert gangnam.news_tone == pytest.approx(0.7)
    jongno = index.loc[index.gu.eq("종로구") & index.month.eq("2023-01")].iloc[0]
    assert jongno.used_seoul_fallback and jongno.news_count == 3
    assert jongno.news_tone == pytest.approx((12 * 0.7 + 3 * -0.6 + 4 * 0.0) / 19)
    assert index.loc[index.month.eq("2023-03")].news_missing.all()
    assert index.attrs["summary"]["seoul_fallback_share"] == pytest.approx(73 / 75)


def run_score(tmp_path, monkeypatch):
    monkeypatch.setattr(ns, "load_pinned_scorer", FakeScorer)
    paths = write_news_files(tmp_path)
    output = tmp_path / "scores"
    command = ["score", "--files", *map(str, paths), "--start", "2023-01", "--end", "2023-03"]
    command += ["--output", str(output)]
    assert ns.main(command) == 0
    return paths, output, command


def test_score_cli_writes_no_title_text_and_refuses_existing(tmp_path, monkeypatch, capsys):
    paths, output, command = run_score(tmp_path, monkeypatch)
    summary = json.loads((output / "summary.json").read_text())
    assert summary["measurement"] == "unvalidated_korean_finnews_sentiment_proxy"
    assert summary["model"]["revision"] == ns.MODEL_REVISION
    assert summary["model"]["label_map"] == {"0": "negative", "1": "positive", "2": "neutral"}
    assert summary["runtime"]["device"] == "cpu" and summary["runtime"]["max_length"] == 64
    assert [item["name"] for item in summary["inputs"]] == [path.name for path in paths]
    assert (
        summary["files"]["district_month_index.csv"]["sha256"]
        == hashlib.sha256((output / "district_month_index.csv").read_bytes()).hexdigest()
    )
    texts = [path.read_text() for path in output.iterdir()]
    for _, title in synthetic_titles():
        assert all(title not in text for text in texts)
    assert "합성" not in "".join(texts)
    scores = pd.read_csv(output / "headline_scores.csv")
    assert "title" not in scores and len(scores) == len(synthetic_titles())
    assert ns.main(command) == 1
    assert "이미 있습니다" in capsys.readouterr().err


def parent_bundle(tmp_path, paths):
    articles = ns.load_articles(paths)
    months = ["2023-01", "2023-02", "2023-03"]
    old = pd.DataFrame(aggregate_news(articles, months, accept_unvalidated=True)["rows"])
    old = old.loc[old.gu.isin(["강남구", "종로구"])]
    panel = old.assign(
        price_per_m2=1000.0,
        jeonse_ratio=0.6,
        base_rate=3.5,
        trade_cnt=10,
        missing_price=False,
        unrelated=np.arange(len(old)),
    )
    parent = tmp_path / "parent"
    parent.mkdir()
    panel.to_csv(parent / "district_month.csv", index=False)
    inputs = [
        {"name": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for path in paths
    ]
    manifest = {
        "run_id": "news-parent",
        "is_demo": False,
        "panel_sha256": hashlib.sha256((parent / "district_month.csv").read_bytes()).hexdigest(),
        "news": {
            "coverage_months": months,
            "articles": len(articles),
            "tone_method": "old lexicon",
            "inputs": inputs,
            "acquisition": {"verified_files": 2},
        },
    }
    (parent / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False))
    return parent, inputs


def test_import_replaces_tone_and_round_trips(tmp_path, monkeypatch):
    paths, scores, _ = run_score(tmp_path, monkeypatch)
    parent, inputs = parent_bundle(tmp_path, paths)
    output = tmp_path / "joined"
    command = ["import", "--bundle", str(parent), "--index"]
    command += [str(scores / "district_month_index.csv"), "--summary", str(scores / "summary.json")]
    command += ["--run-id", "news-model", "--output", str(output)]
    assert ns.main(command) == 0
    before = load_bundle(parent).panel
    after = load_bundle(output)
    index = pd.read_csv(scores / "district_month_index.csv", dtype={"gu_code": str})
    expected = before[["gu_code", "month"]].merge(index, on=["gu_code", "month"])
    assert list(after.panel.columns) == list(before.columns)
    assert np.allclose(after.panel.news_tone, expected.news_tone, equal_nan=True)
    assert not np.allclose(after.panel.news_tone, before.news_tone, equal_nan=True)
    unchanged = [c for c in before.columns if c not in ns.TONE_COLUMNS]
    pd.testing.assert_frame_equal(after.panel[unchanged], before[unchanged])
    assert after.panel.scored_share.dropna().eq(1.0).all()
    news = after.manifest["news"]
    assert news["inputs"] == inputs and news["acquisition"] == {"verified_files": 2}
    assert news["measurement"] == ns.MEASUREMENT and news["scored_article_share"] == 1.0
    assert after.manifest["news_lexicon_previous"]["tone_method"] == "old lexicon"
    assert after.manifest["parent_run_id"] == "news-parent"
    assert ns.main(command) == 1


def test_import_refuses_different_article_set(tmp_path, monkeypatch, capsys):
    paths, scores, _ = run_score(tmp_path, monkeypatch)
    parent, _ = parent_bundle(tmp_path, paths)
    panel = pd.read_csv(parent / "district_month.csv", dtype={"gu_code": str})
    panel.loc[0, "news_count"] += 1
    panel.to_csv(parent / "district_month.csv", index=False)
    manifest = json.loads((parent / "manifest.json").read_text())
    manifest["panel_sha256"] = hashlib.sha256(
        (parent / "district_month.csv").read_bytes()
    ).hexdigest()
    (parent / "manifest.json").write_text(json.dumps(manifest))
    command = ["import", "--bundle", str(parent), "--index"]
    command += [str(scores / "district_month_index.csv"), "--summary", str(scores / "summary.json")]
    command += ["--run-id", "x", "--output", str(tmp_path / "bad")]
    assert ns.main(command) == 1
    assert "기사 수" in capsys.readouterr().err


def labeling_inputs():
    rows = []
    for year in ("2020", "2021", "2022"):
        for label, count in (("positive", 200), ("negative", 150), ("neutral", 5)):
            for i in range(count):
                rows.append(
                    {
                        "article_id": f"{year}-{label}-{i:03d}",
                        "month": f"{year}-0{1 + i % 9}",
                        "title": f"합성 제목 {year} {label} {i}",
                        "model_label": label,
                        "polarity": {"positive": 0.5, "negative": -0.5, "neutral": 0.0}[label],
                    }
                )
    news = pd.DataFrame(rows)
    news.loc[0, "title"] = "=SUM(1)"
    youtube = pd.DataFrame(
        {
            "comment_id": [f"c{i:03d}" for i in range(40)],
            "month": "2024-01",
            "text": [f"합성 댓글 {i}" for i in range(40)],
            "model_label": ["positive", "negative", "neutral", "neutral"] * 10,
            "polarity": 0.1,
            "human_label": "",
        }
    )
    return news, youtube


def test_blind_sheets_are_blind_deterministic_and_stratified(tmp_path):
    news, youtube = labeling_inputs()
    first = ns.blind_labeling_sheets(news, youtube, tmp_path / "one", n=60)
    ns.blind_labeling_sheets(news, youtube, tmp_path / "two", n=60)
    for domain in ("news", "youtube"):
        for name in ("sheet_annotator_A.csv", "sheet_annotator_B.csv", "key.csv"):
            one = (tmp_path / "one" / domain / name).read_bytes()
            assert one == (tmp_path / "two" / domain / name).read_bytes()
            assert one.startswith(b"\xef\xbb\xbf")
        folder = tmp_path / "one" / domain
        assert (folder / "README_라벨링.md").exists()
        a = pd.read_csv(folder / "sheet_annotator_A.csv", encoding="utf-8-sig", dtype=str)
        b = pd.read_csv(folder / "sheet_annotator_B.csv", encoding="utf-8-sig", dtype=str)
        key = pd.read_csv(folder / "key.csv", encoding="utf-8-sig", dtype={"source_id": str})
        assert list(a.columns) == ["item_id", "text", "label"] == list(b.columns)
        assert a.label.isna().all() and b.label.isna().all()
        assert set(a.item_id) == set(b.item_id) == set(key.item_id)
        assert a.item_id.tolist() != b.item_id.tolist()
        assert {"model_label", "polarity", "source_id", "month"} <= set(key.columns)
    news_key = pd.read_csv(tmp_path / "one/news/key.csv", encoding="utf-8-sig")
    strata = news_key.assign(year=news_key.month.str[:4]).groupby(["year", "model_label"]).size()
    assert len(news_key) == 60 and strata.loc[(slice(None), "neutral")].eq(5).all()
    assert strata.loc[(slice(None), ["positive", "negative"])].between(7, 8).all()
    assert first["news"]["items"] == 60 and first["youtube"]["items"] == 40
    sheet = (tmp_path / "one/news/sheet_annotator_A.csv").read_text(encoding="utf-8-sig")
    assert "2020-positive-" not in sheet  # source identifiers never reach annotators
    assert "=SUM(1)" not in sheet.replace("'=SUM(1)", "")
    with pytest.raises(ValueError, match="이미 있습니다"):
        ns.blind_labeling_sheets(news, youtube, tmp_path / "one", n=60)


def write_agreement(tmp_path, a_labels, b_labels, model_labels, domain="news"):
    ids = [f"N{i:03d}" for i in range(1, len(a_labels) + 1)]
    for name, labels in (("a", a_labels), ("b", b_labels)):
        pd.DataFrame({"item_id": ids, "text": "x", "label": labels}).to_csv(
            tmp_path / f"{name}.csv", index=False, encoding="utf-8-sig"
        )
    pd.DataFrame(
        {
            "item_id": ids,
            "domain": domain,
            "source_id": ids,
            "month": "2023-01",
            "model_label": model_labels,
            "polarity": 0.0,
        }
    ).to_csv(tmp_path / "key.csv", index=False, encoding="utf-8-sig")
    return tmp_path / "a.csv", tmp_path / "b.csv", tmp_path / "key.csv"


def test_labeling_agreement_matches_hand_computation(tmp_path):
    a = ["상승", "상승", "하락", "중립", "중립", "상승"]
    b = ["상승", "하락", "하락", "중립", "상승", "상승"]
    model = ["positive", "positive", "neutral", "neutral", "positive", "negative"]
    result = ns.labeling_agreement(*write_agreement(tmp_path, a, b, model))
    # p_o = 4/6, p_e = (3*3 + 1*2 + 2*1)/36 = 13/36 -> kappa = (24-13)/(36-13) = 11/23.
    assert result["annotator_agreement"]["cohen_kappa"] == pytest.approx(11 / 23)
    assert result["adjudicated_items"] == 4 and result["disagreements_excluded"] == 2
    metrics = result["model_vs_adjudicated"]
    assert metrics["accuracy"] == pytest.approx(0.5)
    assert metrics["macro_f1"] == pytest.approx(4 / 9)
    confusion = metrics["confusion_matrix"]
    assert confusion["상승"] == {"상승": 1, "하락": 1, "중립": 0}
    assert confusion["하락"] == {"상승": 0, "하락": 0, "중립": 1}
    assert confusion["중립"] == {"상승": 0, "하락": 0, "중립": 1}
    assert result["model_label_mapping"]["positive"] == "상승"
    assert "가정" in result["mapping_note"]


def test_labeling_agreement_rejects_unknown_label(tmp_path):
    paths = write_agreement(tmp_path, ["상승", "긍정"], ["상승", "중립"], ["positive"] * 2)
    with pytest.raises(ValueError, match="허용하지 않는 라벨"):
        ns.labeling_agreement(*paths)


def predictions(group, offset, months=6):
    rows = []
    for t, month in enumerate(pd.period_range("2023-01", periods=months, freq="M")):
        for code in ("11110", "11680"):
            truth = float(t)
            rows.append(
                {
                    "gu_code": code,
                    "month": str(month),
                    "model": "ridge",
                    "feature_group": group,
                    "horizon_months": 6,
                    "y_true": truth,
                    "y_pred": truth + offset,
                }
            )
    return pd.DataFrame(rows)


def test_compare_runs_sign_and_metrics():
    result = ns.compare_runs(
        predictions("B1", 2.0),
        predictions("B1", 0.5),
        group_a="B1",
        group_b="B1",
        block_months=1,
        seed=1,
    )
    model = result["models"][0]
    assert model["mean_error_difference_pp"] == pytest.approx(-1.5)
    assert model["interpretation"] == "negative_favors_b"
    assert model["mae_pp"] == pytest.approx({"a": 2.0, "b": 0.5})
    assert model["rmse_pp"] == pytest.approx({"a": 2.0, "b": 0.5})
    assert model["paired_rows"] == 12


def test_compare_runs_refuses_key_mismatch():
    shifted = predictions("B1", 0.5)
    shifted.loc[0, "y_true"] += 1
    with pytest.raises(ValueError, match="같은 구·월·정답"):
        ns.compare_runs(
            predictions("B1", 2.0), shifted, group_a="B1", group_b="B1", block_months=1, seed=1
        )
    with pytest.raises(ValueError, match="같은 구·월·정답"):
        ns.compare_runs(
            predictions("B1", 2.0),
            predictions("B1", 0.5, months=5),
            group_a="B1",
            group_b="B1",
            block_months=1,
            seed=1,
        )
