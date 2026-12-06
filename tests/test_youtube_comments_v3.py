import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _module():
    spec = importlib.util.spec_from_file_location(
        "youtube_comments_v3", ROOT / "scripts" / "youtube_comments_v3.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Response:
    def __init__(self, status, payload):
        self.status_code, self._payload = status, payload

    def json(self):
        return self._payload


def _error(status, reason):
    return Response(status, {"error": {"errors": [{"reason": reason}]}})


def _comment(cid, text, parent=None):
    snippet = {"textDisplay": text, "likeCount": 2, "publishedAt": "2024-01-01T00:00:00Z",
               "updatedAt": "2024-01-02T00:00:00Z"}  # fmt: skip
    if parent:
        snippet["parentId"] = parent
    return {"id": cid, "snippet": snippet}


class Clock:
    def __init__(self, start):
        self.now = start

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += timedelta(seconds=seconds)


class FakeSession:
    """vidA: 2 thread pages, thread t1 has 7 replies (2 included); vidB: comments disabled.
    The first page-2 request hits quotaExceeded once; one transient 503 on comments.list."""

    def __init__(self):
        self.calls, self.quota_hit, self.failed_503 = [], False, False

    def get(self, url, timeout, params):
        assert params["key"] == "k"
        self.calls.append((url.rsplit("/", 1)[1], dict(params)))
        if url.endswith("/videos"):
            ids = params["id"].split(",")
            return Response(200, {"items": [{"id": i, "statistics": {"commentCount": "9"}}
                                            for i in ids]})  # fmt: skip
        if url.endswith("/commentThreads"):
            assert "author" not in params["fields"].lower()
            if params["videoId"] == "vidB":
                return _error(403, "commentsDisabled")
            if "pageToken" not in params:
                replies = {
                    "comments": [_comment("t1.r1", "r1", "t1"), _comment("t1.r2", "r2", "t1")]
                }
                item = {"id": "t1", "snippet": {"totalReplyCount": 7,
                        "topLevelComment": _comment("t1", "top one")}, "replies": replies}  # fmt: skip
                return Response(200, {"items": [item], "nextPageToken": "P2"})
            if not self.quota_hit:
                self.quota_hit = True
                return _error(403, "quotaExceeded")
            item = {"id": "t2", "snippet": {"totalReplyCount": 0,
                    "topLevelComment": _comment("t2", "top two")}}  # fmt: skip
            return Response(200, {"items": [item]})
        assert params["parentId"] == "t1"
        if not self.failed_503:
            self.failed_503 = True
            return Response(503, {"error": {"errors": [{"reason": "backendError"}]}})
        if "pageToken" not in params:
            items = [_comment(f"t1.r{i}", f"r{i}", "t1") for i in range(1, 5)]
            return Response(200, {"items": items, "nextPageToken": "R2"})
        items = [_comment(f"t1.r{i}", f"r{i}", "t1") for i in range(5, 8)]
        return Response(200, {"items": items})


def test_collect_threads_replies_quota_and_disabled(tmp_path):
    mod = _module()
    clock = Clock(datetime(2026, 12, 3, 9, 0, tzinfo=UTC))  # 18:00 KST
    session = FakeSession()
    result = mod.collect("k", out=tmp_path, session=session, sleep=clock.sleep, now=clock,
                         ids=["vidA", "vidB"],
                         stop_by=datetime(2026, 12, 24, tzinfo=UTC))  # fmt: skip
    assert result == {"state": "finished"}
    # quota sleep ended at the next Pacific midnight + 5 min = 2026-12-04 08:05 UTC
    assert clock.now >= datetime(2026, 12, 4, 8, 5, tzinfo=UTC)
    ledger = mod.read_ledger(tmp_path)
    assert ledger["vidB"]["status"] == "commentsDisabled"
    assert ledger["vidA"]["status"] == "ok" and ledger["vidA"]["comments"] == 9
    rows = [json.loads(x) for x in (tmp_path / "videos" / "vidA.jsonl").read_text().splitlines()]
    assert set(rows[0]) == set(mod.COLUMNS)
    assert sorted(r["comment_id"] for r in rows if r["parent_id"] == "t1") == [
        f"t1.r{i}" for i in range(1, 8)
    ]
    assert {r["comment_id"] for r in rows if r["parent_id"] is None} == {"t1", "t2"}
    progress = json.loads((tmp_path / "progress.json").read_text())
    assert progress["state"] == "finished" and progress["videos_done"] == 2
    assert progress["comments_saved"] == 9
    assert (tmp_path / "comments.parquet").exists()
    # resumable: a rerun makes no comment requests
    before = len(session.calls)
    mod.collect("k", out=tmp_path, session=session, sleep=clock.sleep, now=clock,
                ids=["vidA", "vidB"])  # fmt: skip
    assert len(session.calls) == before


def test_next_reset_is_1705_kst_in_winter():
    mod = _module()
    at = datetime(2026, 12, 3, 8, 30, tzinfo=UTC)  # 17:30 KST, after today's reset
    assert mod.next_reset(at) == datetime(2026, 12, 4, 8, 5, tzinfo=UTC)
    at = datetime(2026, 12, 3, 8, 1, tzinfo=UTC)  # 17:01 KST
    assert mod.next_reset(at) == datetime(2026, 12, 3, 8, 5, tzinfo=UTC)


def test_other_403_stops(tmp_path):
    mod = _module()

    class Blocked:
        def get(self, url, timeout, params):
            if url.endswith("/videos"):
                return Response(200, {"items": []})
            return _error(403, "forbidden")

    clock = Clock(datetime(2026, 12, 3, 9, 0, tzinfo=UTC))
    result = mod.collect("k", out=tmp_path, session=Blocked(), sleep=clock.sleep, now=clock,
                         ids=["vidX"])  # fmt: skip
    assert result["state"] == "stopped" and "forbidden" in result["reason"]
