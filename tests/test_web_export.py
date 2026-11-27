"""The web export must carry only public aggregates and a stable schema."""

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from housing_workbench.artifacts import load_bundle

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "public_artifacts/current"
TEXT_LIKE = {
    "title",
    "body",
    "content",
    "text",
    "comment",
    "comment_id",
    "comment_ids",
    "author",
    "channel_id",
    "video_id",
    "video_ids",
}


def _exporter():
    spec = importlib.util.spec_from_file_location(
        "export_web_data", ROOT / "scripts/export_web_data.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from _keys(item)


pytestmark = pytest.mark.skipif(not BUNDLE.exists(), reason="public bundle not packaged")


@pytest.fixture
def bundle_copy(tmp_path):
    target = tmp_path / "bundle"
    shutil.copytree(BUNDLE, target)
    return target


def test_export_writes_expected_files_and_keys(tmp_path):
    exporter = _exporter()
    payload = exporter.build_payload(load_bundle(BUNDLE), bundle_dir=BUNDLE, youtube_manifest=None)
    written = exporter.write_payload(payload, tmp_path / "out")
    assert sorted(p.name for p in written) == ["bundle.json", "panel.json", "seoul_gu.geojson"]

    main = json.loads((tmp_path / "out/bundle.json").read_text())
    assert main["schema_version"] == 1
    assert {
        "run",
        "news",
        "experiment",
        "metrics",
        "predictions",
        "research",
        "sources",
        "geo_attribution",
        "optional_sections",
    } <= set(main)
    assert "youtube_collection" not in main
    packaged = [key for key, name in exporter.OPTIONAL_BLOCKS.items() if (BUNDLE / name).exists()]
    assert main["optional_sections"] == packaged
    for key in exporter.OPTIONAL_BLOCKS:
        assert (key in main) == (key in packaged)
    assert main["run"]["run_id"]
    assert "fold_contexts" not in main["experiment"]["rolling_validation"]
    assert all("credential" not in row for row in main["sources"])

    panel = json.loads((tmp_path / "out/panel.json").read_text())
    assert len(panel["districts"]) == 25
    months = len(panel["months"])
    for column, rows in panel["values"].items():
        assert len(rows) == 25, column
        assert all(len(row) == months for row in rows), column
    assert {"price_per_m2", "jeonse_ratio", "trade_cnt", "news_tone"} <= set(panel["values"])

    geo = json.loads((tmp_path / "out/seoul_gu.geojson").read_text())
    assert len(geo["features"]) == 25


def test_export_has_no_text_like_columns_or_keys():
    exporter = _exporter()
    payload = exporter.build_payload(load_bundle(BUNDLE), bundle_dir=BUNDLE, youtube_manifest=None)
    panel_columns = {name.casefold() for name in payload["panel.json"]["values"]}
    assert not panel_columns & TEXT_LIKE
    assert not any(
        word in name for name in panel_columns for word in ("title", "comment", "author")
    )
    keys = {str(key).casefold() for key in _keys(payload["bundle.json"])}
    assert not keys & TEXT_LIKE


def test_youtube_sections_are_optional_and_scrubbed(bundle_copy, tmp_path):
    exporter = _exporter()
    (bundle_copy / "youtube_aux.json").write_text(
        json.dumps(
            {
                "status": "computed",
                "monthly_index": [{"month": "2020-01", "index": 0.1, "comments": 7}],
                "comment_id": "should-not-leave",
                "samples": [{"text": "raw comment", "author": "someone"}],
            }
        )
    )
    collection = tmp_path / "manifest.json"
    collection.write_text(
        json.dumps(
            {
                "videos": 3,
                "channels": 2,
                "collected_comments": 10,
                "delete_or_refresh_by": "2999-01-01T00:00:00+00:00",
                "selected_channel_ids": ["UC-secret"],
                "start": "2020-01",
                "end": "2020-03",
                "collected_at": "2026-11-27T00:00:00+00:00",
                "complete": True,
                "all_comments_complete": False,
            }
        )
    )
    payload = exporter.build_payload(
        load_bundle(bundle_copy), bundle_dir=bundle_copy, youtube_manifest=collection
    )
    main = payload["bundle.json"]
    assert main["optional_sections"][:2] == ["youtube_collection", "youtube_aux"]
    assert main["youtube_aux"]["monthly_index"][0]["month"] == "2020-01"
    assert "comment_id" not in main["youtube_aux"]
    assert main["youtube_aux"]["samples"] == [{}]
    assert main["youtube_collection"]["collected_comments"] == 10
    assert "selected_channel_ids" not in json.dumps(main)


@pytest.mark.skipif(
    not (BUNDLE / "youtube_aux.json").exists(), reason="YouTube auxiliary block not packaged"
)
def test_packaged_youtube_aux_passes_through_without_identifiers():
    exporter = _exporter()
    payload = exporter.build_payload(load_bundle(BUNDLE), bundle_dir=BUNDLE, youtube_manifest=None)
    aux = payload["bundle.json"]["youtube_aux"]
    source = json.loads((BUNDLE / "youtube_aux.json").read_text())
    assert aux["schema"] == source["schema"] == "youtube_aux.v1"
    assert aux["corpus"]["unique_comments"] == source["corpus"]["unique_comments"]
    assert len(aux["monthly_index"]) == len(source["monthly_index"])
    assert {e["horizon_months"] for e in aux["experiments"]} == {
        e["horizon_months"] for e in source["experiments"]
    }
    for row in aux["monthly_index"]:
        assert set(row) <= {"month", "yt_tone", "yt_comment_count", "yt_available"}
    keys = {str(key).casefold() for key in _keys(aux)}
    assert not keys & TEXT_LIKE


def test_horizons_block_is_optional_and_scrubbed(bundle_copy):
    exporter = _exporter()
    (bundle_copy / "horizons.json").unlink(missing_ok=True)
    payload = exporter.build_payload(
        load_bundle(bundle_copy), bundle_dir=bundle_copy, youtube_manifest=None
    )
    assert "horizons" not in payload["bundle.json"]
    assert "horizons" not in payload["bundle.json"]["optional_sections"]

    (bundle_copy / "horizons.json").write_text(
        json.dumps(
            {
                "schema": "horizons.v1",
                "status": "exploratory",
                "horizons": [{"horizon_months": 6, "video_id": "x", "text": "raw"}],
            }
        )
    )
    payload = exporter.build_payload(
        load_bundle(bundle_copy), bundle_dir=bundle_copy, youtube_manifest=None
    )
    block = payload["bundle.json"]["horizons"]
    assert "horizons" in payload["bundle.json"]["optional_sections"]
    assert block["horizons"] == [{"horizon_months": 6}]


@pytest.mark.skipif(
    not (BUNDLE / "horizons.json").exists(), reason="horizon reanalysis not packaged"
)
def test_packaged_horizons_pass_through_without_identifiers():
    exporter = _exporter()
    payload = exporter.build_payload(load_bundle(BUNDLE), bundle_dir=BUNDLE, youtube_manifest=None)
    block = payload["bundle.json"]["horizons"]
    source = json.loads((BUNDLE / "horizons.json").read_text())
    assert block["schema"] == source["schema"] == "horizons.v1"
    assert block["status"] == "exploratory"
    assert block["notice"] == source["notice"]
    assert [h["horizon_months"] for h in block["horizons"]] == [
        h["horizon_months"] for h in source["horizons"]
    ]
    for exported, original in zip(block["horizons"], source["horizons"], strict=True):
        for key in ("vs_mean_baseline", "news_vs_b0"):
            assert len(exported[key]) == len(original[key])
            for row in exported[key]:
                ci = row.get("ci_95")
                assert ci is None or (len(ci) == 2 and ci[0] <= ci[1])
        assert "block_ci_95" in exported["rq1"]
    keys = {str(key).casefold() for key in _keys(block)}
    assert not keys & TEXT_LIKE


@pytest.mark.skipif(
    not (BUNDLE / "news_classifier.json").exists(), reason="news classifier not packaged"
)
def test_packaged_news_classifier_passes_through_without_titles():
    exporter = _exporter()
    payload = exporter.build_payload(load_bundle(BUNDLE), bundle_dir=BUNDLE, youtube_manifest=None)
    main = payload["bundle.json"]
    assert "news_classifier" in main["optional_sections"]
    block = main["news_classifier"]
    source = json.loads((BUNDLE / "news_classifier.json").read_text())
    assert block["schema"] == source["schema"] == "news_classifier.v1"
    assert block["status"] == "exploratory"
    assert block["notice"] == source["notice"]
    assert block["human_validation"]["labeled"] is False
    assert block["model"]["revision"] == source["model"]["revision"]
    assert block["articles"]["model_label_counts"] == source["articles"]["model_label_counts"]
    assert len(block["seoul_monthly"]) == len(source["seoul_monthly"])
    assert [h["horizon_months"] for h in block["horizons"]] == [
        h["horizon_months"] for h in source["horizons"]
    ]
    for horizon in block["horizons"]:
        for key in ("classifier_vs_b0", "classifier_vs_lexicon", "classifier_vs_mean_baseline"):
            assert horizon[key], key
        assert "block_ci_95" in horizon["rq1"]
    keys = {str(key).casefold() for key in _keys(block)}
    assert not keys & TEXT_LIKE
