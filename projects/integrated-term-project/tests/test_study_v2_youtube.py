import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from housing_workbench import study_v2
from housing_workbench import study_v2_replication as rep
from housing_workbench import study_v2_robustness as rb
from housing_workbench import study_v2_youtube as yt

NOW = datetime(2026, 11, 30, tzinfo=UTC)
KEEP = "2026-12-27T00:00:00+00:00"


def _corpus(tmp_path: Path, *, videos: int = 3, keep: str = KEEP) -> Path:
    root = tmp_path / "corpus"
    (root / "search").mkdir(parents=True)
    manifest = {"complete": True, "delete_or_refresh_by": keep, "videos": videos,
                "selected_channel_ids": ["chA", "chB"]}  # fmt: skip
    (root / "manifest.json").write_text(json.dumps(manifest))
    rows = [
        # 2020-01-31 20:00 UTC is 2020-02-01 in Seoul
        {"video_id": "v1", "published_at": "2020-01-31T20:00:00+00:00", "channel_id": "chA",
         "channel_title": "A", "title": "집값 상승 전망"},
        {"video_id": "v2", "published_at": "2020-01-10T00:00:00+00:00", "channel_id": "chB",
         "channel_title": "B", "title": "집값 하락"},
        {"video_id": "v3", "published_at": "2020-03-05T00:00:00+00:00", "channel_id": "chZ",
         "channel_title": "Z", "title": "다른 채널"},
    ]  # fmt: skip
    second = [{**rows[0]}, {"video_id": "v4", "published_at": "2020-03-02T00:00:00+00:00",
              "channel_id": "chA", "channel_title": "A", "title": "전망"}]  # fmt: skip
    for name, part in (("a.json", rows), ("b.json", second)):
        payload = {"source": yt.SOURCE, "delete_or_refresh_by": keep, "rows": part}
        (root / "search" / name).write_text(json.dumps(payload))
    return root


def test_load_videos_follows_collector_rule_and_seoul_months(tmp_path):
    videos = yt.load_videos(_corpus(tmp_path), now=NOW)
    assert sorted(videos.video_id) == ["v1", "v2", "v4"]  # chZ dropped, v1 deduplicated
    months = dict(zip(videos.video_id, videos.month, strict=True))
    assert months == {"v1": "2020-02", "v2": "2020-01", "v4": "2020-03"}
    assert "channel_id" not in videos


def test_load_videos_refuses_expired_or_mismatched_corpus(tmp_path):
    with pytest.raises(ValueError, match="보존 기한"):
        yt.load_videos(_corpus(tmp_path / "a", keep="2026-11-01T00:00:00+00:00"), now=NOW)
    with pytest.raises(ValueError, match="manifest"):
        yt.load_videos(_corpus(tmp_path / "b", videos=4), now=NOW)


def test_classifier_checksum_is_enforced(tmp_path):
    model = tmp_path / "model.joblib"
    model.write_bytes(b"not the model")
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps({"sha256": {"outputs": {"model_private.joblib": "0" * 64}}}))
    with pytest.raises(ValueError, match="sha256"):
        yt.load_classifier(model, summary)


def test_title_index_is_unweighted_mean_with_zero_and_flag_when_missing():
    months = ["2020-01", "2020-02", "2020-03"]
    videos = pd.DataFrame(
        {"month": ["2020-01", "2020-01", "2020-03", "2019-12"], "polarity": [0.2, 0.6, -0.5, 9.0]}
    )
    index = yt.title_index(videos, months)
    assert index.yt_title_tone.tolist() == pytest.approx([0.4, 0.0, -0.5])
    assert index.yt_video_count.tolist() == [2, 0, 1]
    assert index.yt_video_count_log.tolist() == pytest.approx(np.log1p([2, 0, 1]).tolist())
    assert index.yt_title_missing.tolist() == [0, 1, 0]


def test_comment_index_keeps_youtube_sentiment_rules():
    months = ["2020-01", "2020-02", "2020-03"]
    comments = pd.DataFrame(
        {
            "published_at": [
                "2020-01-05T00:00:00+00:00",
                "2020-01-31T16:00:00+00:00",  # 2020-02-01 in Seoul
                "2020-01-06T00:00:00+00:00",  # edited in a later month: excluded
                "2020-05-01T00:00:00+00:00",  # outside the index months
            ],
            "updated_at": [
                "2020-01-05T00:00:00+00:00",
                "2020-01-31T16:00:00+00:00",
                "2020-02-10T00:00:00+00:00",
                "2020-05-01T00:00:00+00:00",
            ],
            "polarity": [0.3, -0.2, 0.9, 0.5],
        }
    )
    index, summary = yt.comment_index(comments, months)
    assert index.yt_comment_tone.tolist() == pytest.approx([0.3, -0.2, 0.0])
    assert index.yt_comment_count.tolist() == [1, 1, 0]  # one comment is enough (§10)
    assert index.yt_comment_missing.tolist() == [0, 0, 1]
    assert summary["excluded_edited_after_month"] == 1
    assert summary["outside_requested_months"] == 1


def test_descriptions_load_per_video_and_index_like_titles(tmp_path):
    root = tmp_path / "corpus"
    (root / "descriptions").mkdir(parents=True)
    texts = {"v1": "집값 상승 " * 500, "v2": "   ", "v3": "하락"}
    for video_id, text in texts.items():
        payload = {"video_id": video_id, "description": text, "delete_or_refresh_by": KEEP}
        (root / "descriptions" / f"{video_id}.json").write_text(json.dumps(payload))
    frame = yt.load_descriptions(root, ["v1", "v2", "v3"], now=NOW)
    assert frame.description.tolist() == list(texts.values())  # whole text, no truncation
    videos = frame.assign(month=["2020-01", "2020-01", "2020-02"], polarity=[0.5, 0.9, -0.3])
    index = yt.description_index(videos, ["2020-01", "2020-02", "2020-03"])
    assert index.yt_desc_tone.tolist() == pytest.approx([0.5, -0.3, 0.0])  # blank v2 = no text
    assert index.yt_desc_count.tolist() == [1, 1, 0]
    assert index.yt_desc_count_log.tolist() == pytest.approx(np.log1p([1, 1, 0]).tolist())
    assert index.yt_desc_missing.tolist() == [0, 0, 1]
    stats = yt.length_stats(frame.description)
    assert stats["empty"] == 1 and stats["chars_max"] == len(texts["v1"])
    with pytest.raises(ValueError, match="보존 기한"):
        yt.load_descriptions(root, ["v1"], now=datetime(2027, 1, 1, tzinfo=UTC))
    bad = root / "descriptions" / "v4.json"
    bad.write_text(json.dumps({"video_id": "vX", "description": "", "delete_or_refresh_by": KEEP}))
    with pytest.raises(ValueError, match="영상 ID"):
        yt.load_descriptions(root, ["v4"], now=NOW)


@pytest.fixture(scope="module")
def table():
    from test_study_v2 import synthetic_inputs

    kb, panel, news = synthetic_inputs(end="2023-09")
    base = study_v2.build_table(
        kb, panel.loc[panel.month >= "2014-01"], news, panel.loc[panel.month < "2014-01"]
    )
    rng = np.random.default_rng(0)
    post = base[["gu_code", "month"]].assign(post_survey_ret=rng.normal(size=len(base)))
    months = yt.months_between("2020-01", "2023-09")
    count = rng.integers(0, 4, size=len(months))
    index = pd.DataFrame(
        {
            "month": months,
            "yt_title_tone": np.where(count > 0, rng.normal(size=len(months)), 0.0),
            "yt_video_count_log": np.log1p(count),
            "yt_title_missing": (count == 0).astype(int),
            "yt_comment_tone": rng.normal(size=len(months)),
            "yt_comment_count_log": np.log1p(rng.integers(1, 50, size=len(months))),
            "yt_comment_missing": 0,
            "yt_desc_tone": np.where(count > 0, rng.normal(size=len(months)), 0.0),
            "yt_desc_count_log": np.log1p(count),
            "yt_desc_missing": (count == 0).astype(int),
        }
    )
    return study_v2.prepare(yt.build_table(base, post, index))


def test_groups_follow_section_10():
    assert yt.GROUPS["F+"] == rb.GROUPS["F+"] and yt.GROUPS["S+"] == rb.GROUPS["S+"]
    assert yt.GROUPS["Y+"] == [*rb.GROUPS["F+"], *yt.YT_TITLE]
    assert yt.GROUPS["SY+"] == [*rb.GROUPS["S+"], *yt.YT_TITLE]
    assert {n: (s["b"], s["a"], s["horizon"]) for n, s in yt.COMPARISONS.items()} == {
        "Y4a": ("Y+", "F+", 3), "Y4b": ("SY+", "S+", 3), "Y4c": ("Y+", "F+", 1),
        "Y4a_c": ("Yc+", "F+", 3), "Y4b_c": ("SYc+", "S+", 3), "Y4c_c": ("Yc+", "F+", 1),
        "Y4a_d": ("Yd+", "F+", 3), "Y4c_d": ("Yd+", "F+", 1),
    }  # fmt: skip
    assert yt.GROUPS["Yd+"] == [*rb.GROUPS["F+"], *yt.YT_DESC]
    assert yt.added(yt.COMPARISONS["Y4c_d"]) == yt.YT_DESC
    assert set(yt.NOT_RUN) == {"Y4a_t", "Y4c_t"}  # transcripts: collection blocked
    assert yt.added(yt.COMPARISONS["Y4b"]) == yt.YT_TITLE
    assert yt.added(yt.COMPARISONS["Y4a_c"]) == yt.YT_COMMENT
    assert len(yt.ALPHAS) == 19 and yt.ALPHAS[-1] == pytest.approx(1e6)
    assert yt.PLACEBO_SEEDS == tuple(range(1, 201))


def test_table_rows_start_2020_and_index_is_seoul_wide(table):
    used = table.loc[table.complete]
    assert used.month.min() == "2020-01"
    assert (used.groupby("month").yt_title_tone.nunique() == 1).all()
    assert used[[c for f in yt.GROUPS.values() for c in f]].notna().all().all()


def test_all_groups_share_rows_and_train_only_from_2020(table):
    preds = {g: yt.real_predictions(table, g, 3) for g in ("F+", "Y+", "SY+")}
    keys = [p[["gu_code", "month"]].reset_index(drop=True) for p in preds.values()]
    assert all(k.equals(keys[0]) for k in keys)
    assert preds["Y+"].month.min() == "2022-01"
    assert set(preds["Y+"].alpha) <= set(yt.ALPHAS)
    altered = table.copy()
    early = altered.month < "2020-01"
    altered.loc[early, "target_3"] += 100  # pre-2020 rows must never enter training
    altered.loc[early, "ret_1m"] += 100
    again = yt.real_predictions(altered, "Y+", 3)
    assert np.allclose(again.y_pred, preds["Y+"].y_pred)


def test_seoul_layout_and_placebo_draws(table):
    spec = yt.COMPARISONS["Y4c"]
    X, y, g, t, usable = rep._arrays(table, yt.GROUPS["Y+"], 1)
    layout = yt.seoul_layout(table, yt.YT_TITLE, usable)
    assert [item["column"] for item in layout] == yt.YT_TITLE
    assert all(item["series"] == "서울" for item in layout)
    slots = {c: yt.GROUPS["Y+"].index(c) for c in yt.YT_TITLE}
    rng = np.random.default_rng(4)
    for item in layout:
        X[item["rows"], slots[item["column"]]] = rep.simulate_ar1(item["params"], rng)[
            item["offset"]
        ]
    frame = pd.DataFrame({"t": t[usable], "v": X[usable, slots["yt_title_tone"]]})
    assert (frame.groupby("t").v.nunique() == 1).all()
    diffs, ar = yt.run_placebo(table, spec, (1, 2), jobs=1)
    again, _ = yt.run_placebo(table, spec, (1, 2), jobs=1)
    assert diffs == again and diffs[0] != diffs[1]
    assert {p["column"] for p in ar} == set(yt.YT_TITLE)


def test_analyze_one_sided_dm_bh_family_and_placebo(table):
    parts = [yt.real_predictions(table, g, h) for g, h in yt.fits()]
    predictions = pd.concat(parts, ignore_index=True)
    placebo = pd.DataFrame({"comparison": "Y4a", "seed": [1, 2], "diff": [9.0, -9.0]})
    result = yt.analyze(predictions, placebo, {})
    rows = result["comparisons"]
    assert result["bh_family"] == list(yt.COMPARISONS)
    for row in rows.values():
        assert row["dm_one_sided_p"] == pytest.approx(rep.one_sided_dm_p(row["dm_absolute"]))
        assert row["block_months"] == row["horizon"]
        assert 0 <= row["bh_q"] <= 1
    assert rows["Y4a"]["strong_placebo"]["draws"] == 2
    assert rows["Y4a"]["strong_placebo"]["empirical_p"] == pytest.approx(2 / 3)
    assert "strong_placebo" not in rows["Y4b"]


def test_public_package_has_aggregates_only(table, tmp_path, monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import package_study_v2_youtube as package

    parts = [yt.real_predictions(table, g, h) for g, h in yt.fits()]
    predictions = pd.concat(parts, ignore_index=True)
    placebo = pd.DataFrame({"comparison": "Y4a", "seed": [1, 2], "diff": [0.1, 0.2]})
    ar = {"Y4a": [{"column": "yt_title_tone", "series": "서울", "c": 9.9, "phi": 0.5}]}
    results = yt.analyze(predictions, placebo, ar)
    cover = {k: 1 for k in package.COVERAGE_KEYS}
    index = {
        "videos": 3, "comments_loaded": {"unique_comments": 5},
        "comment_month_rules": {"usable_comments": 4, "outside_requested_months": 1,
                                "excluded_edited_after_month": 0},
        "title_coverage": cover, "title_coverage_from_origins": cover,
        "comment_coverage": cover, "comment_coverage_from_origins": cover,
        "corr_title_comment_tone_both_present": 0.1,
        "description_lengths": {k: 1 for k in package.LENGTH_KEYS},
        "description_coverage": cover, "description_coverage_from_origins": cover,
        "corr_title_description_video": 0.2,
        "transcripts": {"videos": 294, "ok": 29, "used": False, "reason": "r",
                        "by_status": {"ok": 29}},
    }  # fmt: skip
    payload = {"index": index, "sample": {"rows": 1}, "groups": yt.GROUPS,
               "deviations": ["d"], "not_run": yt.NOT_RUN, **results}  # fmt: skip
    source = tmp_path / "youtube_results.json"
    source.write_text(json.dumps(study_v2._json_safe(payload)))
    monkeypatch.setattr(package, "SOURCE", source)
    block = package.youtube()
    assert [r["name"] for r in block["comparisons"]] == list(yt.COMPARISONS)
    assert block["comparisons"][0]["strong_placebo"]["draws"] == 2
    assert block["bh_family"] == list(yt.COMPARISONS) and len(block["bh_family"]) == 8
    assert set(block["not_run"]) == {"Y4a_t", "Y4c_t"}
    assert block["measurement"]["transcripts"]["used"] is False
    text = json.dumps(block, ensure_ascii=False)
    for forbidden in ('"c":', "sigma2", "placebo_diffs", "y_true", "video_id", "comment_id",
                      '"title":', '"text":', '"description":', "phi"):  # fmt: skip
        assert forbidden not in text
