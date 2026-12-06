import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_ingestion import FakeResponse, FakeSession
from test_study_v2_youtube import table  # noqa: F401  (shared synthetic Q4 table fixture)
from test_youtube_expand import details, item, page

from housing_workbench import study_v2
from housing_workbench import study_v2_robustness as rb
from housing_workbench import study_v2_youtube as yt
from housing_workbench import study_v2_youtube_expanded as yx
from housing_workbench import youtube_expand as ye

NOW = datetime(2026, 12, 1, tzinfo=UTC)
MONTHS = ["2020-01", "2020-02"]


def _corpus(tmp_path: Path, *, with_details: bool = True) -> Path:
    root = tmp_path / "raw"
    responses = [
        page([
            item("aaaaaaaaaaa", "c1", "2020-01-31T16:00:00Z", title="집값 상승"),  # Feb: dropped
            item("bbbbbbbbbbb", "news", "2020-01-20T00:00:00Z", channel_title="연합뉴스TV"),
            item("ccccccccccc", "c2", "2020-01-10T00:00:00Z", title="집값 하락"),
        ]),
        page([item("aaaaaaaaaaa", "c1", "2020-01-31T16:00:00Z")]),
    ]  # fmt: skip
    if with_details:
        responses.append(
            FakeResponse(
                payload={
                    "items": [
                        {"id": "aaaaaaaaaaa", "snippet": {"publishedAt": "2020-01-31T16:00:00Z",
                                                          "description": "전망 설명"}},
                    ]
                }
            )
        )  # fmt: skip
    ye.collect(
        "k", root=root, month_list=MONTHS, session=FakeSession(responses), sleep=lambda s: None,
        log_path=tmp_path / "log.txt",
    )  # fmt: skip
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["months"].update(start="2020-01", end="2020-02")
    (root / "manifest.json").write_text(json.dumps(manifest))
    return root


def test_load_videos_excludes_news_dedupes_and_uses_seoul_details_month(tmp_path):
    videos = yx.load_videos(_corpus(tmp_path), now=NOW)
    assert videos.video_id.tolist() == ["ccccccccccc", "aaaaaaaaaaa"]
    assert dict(zip(videos.video_id, videos.month, strict=True)) == {
        "aaaaaaaaaaa": "2020-02", "ccccccccccc": "2020-01"}  # fmt: skip
    # ccccccccccc was not returned by videos.list: kept for titles, empty description
    assert videos.description.tolist() == ["", "전망 설명"]
    assert videos.has_details.tolist() == [False, True]
    assert "channel_id" not in videos


def test_load_videos_refuses_incomplete_or_expired(tmp_path):
    root = tmp_path / "partial"
    ye.collect(
        "k", root=root, month_list=MONTHS,
        session=FakeSession([page([]), FakeResponse(status_code=403, payload={
            "error": {"errors": [{"reason": "quotaExceeded"}]}})]),
        sleep=lambda s: None, log_path=tmp_path / "log.txt",
    )  # fmt: skip
    with pytest.raises(ValueError, match="완료되지"):
        yx.load_videos(root, now=NOW)
    with pytest.raises(ValueError, match="보존 기한"):
        yx.load_videos(_corpus(tmp_path / "x"), now=datetime(2027, 1, 1, tzinfo=UTC))


def test_index_uses_section_10_rules_for_titles_and_descriptions():
    videos = pd.DataFrame(
        {
            "month": ["2020-01", "2020-01", "2020-03"],
            "polarity": [0.2, 0.6, -0.5],
            "desc_polarity": [0.1, 0.9, 0.3],
            "description": ["a", " ", "c"],
        }
    )
    index = yx.build_index(videos, ["2020-01", "2020-02", "2020-03"])
    assert index.ytx_title_tone.tolist() == pytest.approx([0.4, 0.0, -0.5])
    assert index.ytx_video_count_log.tolist() == pytest.approx(np.log1p([2, 0, 1]).tolist())
    assert index.ytx_title_missing.tolist() == [0, 1, 0]
    assert index.ytx_desc_tone.tolist() == pytest.approx([0.1, 0.0, 0.3])  # blank excluded
    assert index.ytx_desc_count.tolist() == [1, 0, 1]
    assert index.ytx_desc_missing.tolist() == [0, 1, 0]
    dist = yx.distribution(index, "ytx_video_count")
    assert dist["videos"] == 3 and dist["zero_months"] == 1 and dist["median"] == 1.0


def test_groups_and_comparisons_follow_section_10_2():
    assert yx.GROUPS["Yx+"] == [*rb.GROUPS["F+"], *yx.YX_TITLE]
    assert yx.GROUPS["Yxd+"] == [*rb.GROUPS["F+"], *yx.YX_DESC]
    assert {n: (s["b"], s["a"], s["horizon"]) for n, s in yx.COMPARISONS.items()} == {
        "Y4a_x": ("Yx+", "F+", 3), "Y4c_x": ("Yx+", "F+", 1),
        "Y4a_xd": ("Yxd+", "F+", 3), "Y4c_xd": ("Yxd+", "F+", 1),
    }  # fmt: skip
    assert yt.added(yx.COMPARISONS["Y4c_xd"], yx.GROUPS) == yx.YX_DESC


@pytest.fixture(scope="module")
def xtable(table):  # noqa: F811
    rng = np.random.default_rng(1)
    months = yt.months_between("2020-01", "2023-09")
    count = rng.integers(0, 6, size=len(months))
    index = pd.DataFrame(
        {
            "month": months,
            "ytx_title_tone": np.where(count > 0, rng.normal(size=len(months)), 0.0),
            "ytx_video_count_log": np.log1p(count),
            "ytx_title_missing": (count == 0).astype(int),
            "ytx_desc_tone": np.where(count > 0, rng.normal(size=len(months)), 0.0),
            "ytx_desc_count_log": np.log1p(count),
            "ytx_desc_missing": (count == 0).astype(int),
        }
    )
    return study_v2.prepare(yx.build_table(table, index))


def test_rows_equal_q4_and_all_models_share_them(table, xtable):  # noqa: F811
    assert xtable.complete.equals(table.complete)
    preds = {g: yt.real_predictions(xtable, g, 3, yx.GROUPS) for g in ("F+", "Yx+", "Yxd+")}
    keys = [p[["gu_code", "month"]].reset_index(drop=True) for p in preds.values()]
    assert all(k.equals(keys[0]) for k in keys)
    assert preds["Yx+"].month.min() == "2022-01"


def test_analyze_and_public_package_aggregates_only(xtable, tmp_path, monkeypatch):
    parts = [yt.real_predictions(xtable, g, h, yx.GROUPS) for g, h in yx.fits()]
    predictions = pd.concat(parts, ignore_index=True)
    diffs, ar = yt.run_placebo(xtable, yx.COMPARISONS["Y4c_x"], (1, 2), 1, groups=yx.GROUPS)
    assert {p["column"] for p in ar} == set(yx.YX_TITLE)
    placebo = pd.DataFrame({"comparison": "Y4c_x", "seed": [1, 2], "diff": diffs})
    results = yt.analyze(predictions, placebo, {"Y4c_x": ar}, yx.COMPARISONS, yx.GROUPS)
    assert results["bh_family"] == list(yx.COMPARISONS)
    assert results["comparisons"]["Y4c_x"]["strong_placebo"]["draws"] == 2

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import package_study_v2_youtube as q4
    import package_study_v2_youtube_expanded as package

    cover = {k: 1 for k in q4.COVERAGE_KEYS}
    dist = {"videos": 9, "median": 1.0}
    index = {
        "collection": {"query": "부동산 전망", "excluded_channels": 2},
        "videos": 9, "per_month_counts": {"2020-01": 9}, "count_distribution": dist,
        "count_distribution_from_origins": dist,
        "title_coverage": cover, "title_coverage_from_origins": cover,
        "description_lengths": {k: 1 for k in q4.LENGTH_KEYS},
        "description_coverage": cover, "description_coverage_from_origins": cover,
        "corr_title_description_video": 0.2,
    }  # fmt: skip
    payload = {"index": index, "sample": {"rows": 1}, "groups": yx.GROUPS,
               "deviations": ["d"], **results}  # fmt: skip
    source = tmp_path / "youtube_x_results.json"
    source.write_text(json.dumps(study_v2._json_safe(payload)))
    monkeypatch.setattr(package, "SOURCE", source)
    block = package.youtube_expanded()
    assert [r["name"] for r in block["comparisons"]] == list(yx.COMPARISONS)
    assert block["comparisons"][1]["label"].startswith("Y4c_x")
    assert block["bh_family"] == list(yx.COMPARISONS)
    text = json.dumps(block, ensure_ascii=False)
    for forbidden in ('"c":', "sigma2", "placebo_diffs", "y_true", "video_id", "channel_id",
                      '"title":', '"description":', "phi"):  # fmt: skip
        assert forbidden not in text
    monkeypatch.setattr(package, "SOURCE", tmp_path / "missing.json")
    assert package.youtube_expanded() is None


def test_details_helper_shape():
    response = details(["aaaaaaaaaaa"])
    assert response.payload["items"][0]["snippet"]["description"] == "desc aaaaaaaaaaa"
