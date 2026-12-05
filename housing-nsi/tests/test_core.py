import json

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from housing_nsi import corpus, cost, goldset, index, sampling
from housing_nsi.preprocess import clean_text, model_text, normalize_title

# ------------------------------------------------------------------ preprocess


def test_clean_text_removes_bylines_contacts_and_boilerplate():
    text = "[서울=뉴시스]홍길동 기자 = 서울 아파트값이 올랐다. hong@news.com (사진=뉴시스) ▶ www.x.com 무단전재 및 재배포 금지"
    assert clean_text(text) == "서울 아파트값이 올랐다."


def test_clean_text_mid_text_bylines_and_square_captions():
    text = "재생 대상지. [제공=서대문구] 250억원 투입 [헤럴드경제=김철수 기자] 강남 4구(서울)"
    assert clean_text(text) == "재생 대상지. 250억원 투입 강남 4구(서울)"


def test_clean_text_keeps_ordinary_words_and_handles_empty():
    assert clean_text("제보를 받은 경찰이 조사") == "제보를 받은 경찰이 조사"
    assert clean_text(None) == ""
    assert model_text(" 제목 ", "") == "제목"
    assert normalize_title("집값, 오른다!") == normalize_title("집값 오른다")


# ------------------------------------------------------------------ index


def test_raw_index_uses_neutral_in_denominator():
    np.testing.assert_allclose(index.raw_index([3, 0], [1, 0], [4, 0]), [0.25, np.nan])


def test_standardize_on_base_period_only():
    raw = pd.Series([1.0, 2.0, 3.0, 100.0], index=["2019-10", "2019-11", "2019-12", "2020-01"])
    z = index.standardize(raw, base=("2019-10", "2019-12"))
    assert z.loc["2019-11"] == pytest.approx(100.0)
    assert z.loc["2019-12"] == pytest.approx(110.0)
    assert z.loc["2020-01"] == pytest.approx(100 + 98 * 10)


def test_monthly_index_time_subsets():
    rows = [
        ("2019-01", True, "현재", "긍정"), ("2019-01", True, "미래", "부정"),
        ("2019-01", True, "현재+미래", "중립"), ("2019-01", False, "현재", "긍정"),
        ("2019-02", True, "미래", "긍정"), ("2019-02", True, "현재", "부정"),
        ("2019-02", True, "현재", "긍정"),
    ]  # fmt: skip
    frame = pd.DataFrame(rows, columns=["month", "relevant", "time", "sentiment"])
    out = index.monthly_index(frame, base=("2019-01", "2019-02"))
    assert out.loc["2019-01", "nsi_raw"] == pytest.approx(0.0)  # 1 pos, 1 neg, 1 neu
    assert out.loc["2019-01", "ensi_raw"] == pytest.approx(-0.5)  # 미래 neg + 현재+미래 neu
    assert out.loc["2019-01", "cnsi_raw"] == pytest.approx(0.5)
    assert out.loc["2019-01", "nsi_n"] == 3  # the irrelevant article is not counted


# ------------------------------------------------------------------ sampling


def test_cue_stratum_priority():
    assert sampling.cue_stratum("강남 래미안 견본주택 오픈") == "ad"
    assert sampling.cue_stratum("부산 해운대 아파트값 하락") == "non_seoul"
    assert sampling.cue_stratum("서울·부산 아파트값 하락") == "other"
    assert sampling.cue_stratum("내년 서울 집값 상승 전망") == "future"
    assert sampling.cue_stratum("분양가 상한제 확대") == "other"


def _synthetic(n_days: int = 60, per_day: int = 30) -> pd.DataFrame:
    titles = ["서울 아파트값 상승", "부산 집값 하락", "견본주택 오픈 이벤트", "하반기 집값 전망"]
    rows = []
    for period_start in ("2016-01-01", "2023-01-01"):
        for d, day in enumerate(pd.date_range(period_start, periods=n_days, freq="3D")):
            for i in range(per_day + (d % 5) * 10):
                rows.append(
                    (f"{day:%Y%m%d}.{i:04d}", day, f"{titles[i % 4]} {day:%Y%m%d} {i}", "본문")
                )
    frame = pd.DataFrame(rows, columns=["article_id", "date", "title", "excerpt"])
    frame["title_key"] = frame.title.map(normalize_title)
    frame["text"] = frame.title + " " + frame.excerpt
    return frame


def test_gold_sample_is_balanced_deterministic_and_excludes_titles():
    articles = _synthetic()
    excluded = set(articles.title_key.iloc[:5])
    a = sampling.gold_sample(articles, n_train=40, n_oot=80, exclude_keys=excluded)
    b = sampling.gold_sample(articles, n_train=40, n_oot=80, exclude_keys=excluded)
    pd.testing.assert_frame_equal(a, b)
    assert len(a) == 120 and a.title_key.is_unique and a.id.iloc[0] == "G001"
    assert not a.title_key.isin(excluded).any()
    assert a.groupby("period").size().to_dict() == {"oot": 80, "train": 40}
    assert a.loc[a.period.eq("oot")].stratum.value_counts().eq(20).all()


def test_llm_training_sample_quota_split_and_variants():
    articles = _synthetic()
    sample = sampling.llm_training_sample(
        articles, events=set(), major_quota=100, ordinary_quota=20, per_day=40
    )
    assert sample.date.max() <= pd.Timestamp("2019-12-31")
    majors = sample.loc[sample.source.eq("major_day")]
    assert len(majors) == 100 and majors.groupby("date").size().max() <= 40
    # the highest-volume days are chosen first
    volumes = sampling.unique_titles(articles).groupby("date").size()
    assert volumes.loc[majors.date.unique()].min() >= volumes.loc[
        sample.loc[sample.source.eq("ordinary_day")].date.unique()].max()  # fmt: skip
    # whole days go to one split
    assert sample.groupby("date").split.nunique().max() == 1
    assert set(sample.variant) == set("ABCD")
    assert sample.article_id.is_unique


def test_review_sample_is_ten_percent_per_cell():
    labelled = pd.DataFrame({"article_id": range(400), "variant": list("ABCD") * 100,
                             "relevance": ["포함"] * 320 + ["제외"] * 80})  # fmt: skip
    review = sampling.review_sample(labelled)
    assert len(review) == 40
    assert review.relevance.value_counts().to_dict() == {"포함": 32, "제외": 8}


# ------------------------------------------------------------------ cost


def test_batch_prices_are_half_of_standard():
    assert cost.BATCH == {"input": 1.0, "output": 5.0, "cache_write_5m": 1.25,
                          "cache_write_1h": 2.0, "cache_read": 0.05}  # fmt: skip


def test_job_cost_arithmetic():
    job = cost.Job("x", requests=1000, prefix_tokens=1000, item_tokens=500, output_tokens=100,
                   cache_hit_rate=0.5, cache_writes=2)  # fmt: skip
    out = cost.job_cost(job)
    # 500 misses × 1000 × $1/M = 0.5; 500 hits × 1000 × $0.05/M = 0.025; writes 2×1000×$2/M
    assert out["prefix_uncached"] == 0.5
    assert out["prefix_cache_read"] == pytest.approx(0.03, abs=0.006)
    assert out["items"] == 0.5 and out["output"] == 0.5
    assert out["total_usd"] == pytest.approx(0.5 + 0.025 + 0.004 + 0.5 + 0.5, abs=0.01)


# ------------------------------------------------------------------ goldset + corpus


def test_workbook_has_blind_columns_and_dropdowns(tmp_path):
    sample = pd.DataFrame({
        "id": ["G001", "G002"], "article_id": ["a", "b"],
        "date": pd.to_datetime(["2020-01-02", "2015-03-04"]),
        "title_clean": ["제목1", "제목2"], "excerpt_clean": ["발췌1", "발췌2"],
        "period": ["oot", "train"], "stratum": ["ad", "other"], "stratum_population": [10, 20],
    })  # fmt: skip
    summary = goldset.write_kit(sample, tmp_path / "kit", tmp_path / "kit" / "w.xlsx", {})
    book = load_workbook(tmp_path / "kit" / "w.xlsx")
    sheet = book["라벨링"]
    assert [c.value for c in sheet[1]] == goldset.COLUMNS
    header = " ".join(str(c.value) for row in sheet.iter_rows() for c in row)
    assert "stratum" not in header and "ad" not in header.split()
    formulas = sorted(v.formula1 for v in sheet.data_validations.dataValidation)
    assert formulas == sorted('"' + ",".join(o) + '"'
                              for o in (goldset.RELEVANCE, goldset.TIME, goldset.SENTIMENT))  # fmt: skip
    assert summary["labels_filled"] is False and summary["items"] == 2
    with pytest.raises(FileExistsError):
        goldset.write_kit(sample, tmp_path / "kit", tmp_path / "kit" / "w.xlsx", {})


def test_download_status_requires_every_month(tmp_path, monkeypatch):
    monkeypatch.setattr(corpus, "expected_months", lambda: ["2014-01", "2014-02"])
    (tmp_path / "excerpt").mkdir()
    (tmp_path / "excerpt" / "a.parquet").write_bytes(b"x")
    meta = {"checks": {"rows_match": True}, "excerpt": {"file": "excerpt/a.parquet"}}
    (tmp_path / "NewsResult_20140101-20140131.json").write_text(json.dumps(meta))
    status = corpus.download_status(tmp_path)
    assert not status.complete and status.missing == ["2014-02"]
    (tmp_path / "NewsResult_20140201-20140228.json").write_text(json.dumps(meta))
    assert corpus.download_status(tmp_path).complete
    (tmp_path / "_incoming").mkdir()
    (tmp_path / "_incoming" / "partial.xlsx").write_bytes(b"x")
    assert not corpus.download_status(tmp_path).complete
