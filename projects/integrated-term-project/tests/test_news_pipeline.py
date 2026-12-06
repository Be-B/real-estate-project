"""Independent coverage fixtures for the full-news research gate."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "news_pipeline", Path(__file__).parents[1] / "scripts/news_pipeline.py"
)
pipeline = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pipeline)


def export(root, start, end):
    file = root / f"NewsResult_{start}-{end}.csv"
    file.write_text("one verified export row\n")
    metadata = {
        "start": start,
        "end": end,
        "file": file.name,
        "query": pipeline.QUERY,
        "rows": 1,
        "expected": 1,
        "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
    }
    file.with_suffix(".json").write_text(json.dumps(metadata))
    return file


def test_coverage_uses_sidecars_and_rejects_gaps_overlap_or_changed_bytes(tmp_path):
    first = export(tmp_path, "20200101", "20200115")
    with pytest.raises(ValueError, match="아직 수집"):
        pipeline.verified_exports(tmp_path, "20200101", "20200131")
    second = export(tmp_path, "20200116", "20200131")
    # A second representation without a sidecar must not duplicate an input.
    first.with_suffix(".xlsx").write_bytes(b"unreferenced representation")
    files, report = pipeline.verified_exports(tmp_path, "20200101", "20200131")
    assert files == [first, second]
    assert report["coverage_complete"] is True
    assert report["raw_rows"] == 2
    second.write_text("modified")
    with pytest.raises(ValueError, match="변경"):
        pipeline.verified_exports(tmp_path, "20200101", "20200131")


def test_overlapping_exports_cannot_be_claimed_complete(tmp_path):
    export(tmp_path, "20200101", "20200120")
    export(tmp_path, "20200116", "20200131")
    with pytest.raises(ValueError, match="겹칩니다"):
        pipeline.verified_exports(tmp_path, "20200101", "20200131")
