import json
from types import SimpleNamespace

import pytest
from youtube_transcript_api import IpBlocked, NoTranscriptFound, TranscriptsDisabled

from housing_workbench import youtube_content as yc

VIDS = ["aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc"]


@pytest.fixture
def root(tmp_path):
    (tmp_path / "comments").mkdir()
    for i, vid in enumerate(VIDS):
        (tmp_path / "comments" / f"h{i}.json").write_text(json.dumps({"query": {"video_id": vid}}))
    (tmp_path / "manifest.json").write_text(json.dumps({"delete_or_refresh_by": "2026-12-27"}))
    return tmp_path


class Resp:
    status_code = 200

    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


class Session:
    def __init__(self):
        self.calls = []

    def get(self, url, timeout, params):
        self.calls.append(params)
        ids = params["id"].split(",")
        return Resp(
            {
                "items": [
                    {"id": v, "snippet": {"description": "d", "publishedAt": "t"}} for v in ids[:2]
                ]
            }
        )


def test_descriptions_saved_and_missing_recorded(root):
    result = yc.fetch_descriptions(root, "KEY", session=Session())
    assert result == {"requested": 3, "ok": 2, "unavailable": ["ccccccccccc"]}
    saved = json.loads((root / "descriptions" / "aaaaaaaaaaa.json").read_text())
    assert saved["delete_or_refresh_by"] == "2026-12-27"
    assert "KEY" not in json.dumps(saved)


def test_descriptions_require_key(root):
    with pytest.raises(yc.YouTubeError):
        yc.fetch_descriptions(root, " ", session=Session())


class FakeTranscript:
    def __init__(self, kind):
        self.kind = kind

    def fetch(self):
        return _Fetched([SimpleNamespace(text="안녕", start=0.0, duration=1.0)])


class _Fetched(list):
    language_code = "ko"


class FakeApi:
    def __init__(self, plan):
        self.plan = plan

    def list(self, video_id):
        action = self.plan[video_id]
        if isinstance(action, Exception):
            raise action
        return Listing(action)


class Listing:
    def __init__(self, kind):
        self.kind = kind

    def find_manually_created_transcript(self, langs):
        if self.kind == "manual":
            return FakeTranscript("manual")
        raise NoTranscriptFound("x", langs, None)

    def find_generated_transcript(self, langs):
        if self.kind == "generated":
            return FakeTranscript("generated")
        raise NoTranscriptFound("x", langs, None)


def test_transcript_kinds_and_statuses(root):
    api = FakeApi(
        {
            "aaaaaaaaaaa": "manual",
            "bbbbbbbbbbb": "generated",
            "ccccccccccc": TranscriptsDisabled("c"),
        }
    )
    result = yc.fetch_transcripts(root, api=api, sleep=lambda s: None)
    assert result["statuses"] == {
        "aaaaaaaaaaa": "ok",
        "bbbbbbbbbbb": "ok",
        "ccccccccccc": "disabled",
    }
    manual = json.loads((root / "transcripts" / "aaaaaaaaaaa.json").read_text())
    assert manual["kind"] == "manual" and manual["segments"][0]["text"] == "안녕"
    generated = json.loads((root / "transcripts" / "bbbbbbbbbbb.json").read_text())
    assert generated["kind"] == "generated"


def test_no_korean(root):
    api = FakeApi({v: "none" for v in VIDS})
    result = yc.fetch_transcripts(root, api=api, sleep=lambda s: None)
    assert set(result["statuses"].values()) == {"no_korean"}


def test_block_backs_off_then_stops(root):
    api = FakeApi({"aaaaaaaaaaa": "manual", "bbbbbbbbbbb": IpBlocked("b"), "ccccccccccc": "manual"})
    sleeps = []
    result = yc.fetch_transcripts(root, api=api, sleep=sleeps.append, backoffs=(1, 2))
    assert result["stopped_on"] == "bbbbbbbbbbb"
    assert result["statuses"] == {"aaaaaaaaaaa": "ok"}
    assert 1 in sleeps and 2 in sleeps
    assert not (root / "transcripts" / "ccccccccccc.json").exists()


def test_manifest_counts(root):
    api = FakeApi({"aaaaaaaaaaa": "manual", "bbbbbbbbbbb": "generated", "ccccccccccc": "none"})
    t = yc.fetch_transcripts(root, api=api, sleep=lambda s: None)
    d = yc.fetch_descriptions(root, "KEY", session=Session())
    m = yc.write_content_manifest(root, d, t)
    assert m["transcripts"]["by_kind"] == {"manual": 1, "generated": 1}
    assert m["transcripts"]["total_characters"] == 4
    assert m["transcripts"]["by_status"] == {"ok": 2, "no_korean": 1}
