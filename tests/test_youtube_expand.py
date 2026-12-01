import json

from test_ingestion import FakeResponse, FakeSession

from housing_workbench import youtube_expand as ye

KEY = "secret-test-key-123"


def item(video_id, channel_id, published, channel_title=None, title=None):
    return {
        "id": {"videoId": video_id},
        "snippet": {
            "publishedAt": published,
            "channelId": channel_id,
            "channelTitle": channel_title or f"ch {channel_id}",
            "title": title or f"video {video_id}",
        },
    }


def page(items, token=None):
    payload = {"items": items, "pageInfo": {"totalResults": 999}}
    if token:
        payload["nextPageToken"] = token
    return FakeResponse(payload=payload)


def quota():
    return FakeResponse(
        status_code=403, payload={"error": {"errors": [{"reason": "quotaExceeded"}]}}
    )


def details(ids):
    return FakeResponse(
        payload={
            "items": [
                {"id": vid, "snippet": {"publishedAt": "2020-01-15T00:00:00Z",
                                        "channelId": "c", "title": vid,
                                        "description": f"desc {vid}"}}
                for vid in ids
            ]
        }
    )  # fmt: skip


def run(tmp_path, responses, month_list, sleeps=None):
    session = FakeSession(responses)
    sleeps = sleeps if sleeps is not None else []
    manifest = ye.collect(
        KEY, root=tmp_path / "raw", month_list=month_list, session=session,
        sleep=sleeps.append, log_path=tmp_path / "log.txt",
    )  # fmt: skip
    return manifest, session, sleeps


def test_window_uses_seoul_month_boundaries_in_utc():
    assert ye.window("2020-01") == ("2019-12-31T15:00:00Z", "2020-01-31T15:00:00Z")
    assert ye.window("2026-12") == ("2026-11-30T15:00:00Z", "2026-12-31T15:00:00Z")
    assert len(ye.months()) == 82
    assert ye.months()[0] == "2020-01" and ye.months()[-1] == "2026-10"


def test_collect_two_pages_excludes_news_dedupes_and_paces(tmp_path):
    jan = [
        item("aaaaaaaaaaa", "c1", "2020-01-20T00:00:00Z"),
        item("bbbbbbbbbbb", "news", "2020-01-19T00:00:00Z", channel_title="YTN 뉴스"),
        item("zzzzzzzzzzz", "c9", "2019-12-31T14:00:00Z"),  # before the Seoul month
    ]
    jan2 = [item("ccccccccccc", "c2", "2020-01-02T00:00:00Z")]
    feb = [
        item("aaaaaaaaaaa", "c1", "2020-01-31T16:00:00Z"),  # duplicate ID across months
        item("ddddddddddd", "c3", "2020-02-10T00:00:00Z"),
    ]
    responses = [
        page(jan, "tok"), page(jan2), page(feb),
        details(["aaaaaaaaaaa", "ccccccccccc", "ddddddddddd"]),
    ]  # fmt: skip
    manifest, session, sleeps = run(tmp_path, responses, ["2020-01", "2020-02"])
    assert manifest["complete"] is True and "stopped" not in manifest
    assert manifest["videos"] == 3
    assert manifest["excluded_channels"] == 1 and manifest["excluded_videos"] == 1
    jan_counts = manifest["counts_per_month"]["2020-01"]
    assert jan_counts == {"complete": True, "pages": 2, "returned": 4, "in_window": 3,
                          "news_excluded": 1, "kept_unique": 2, "more_available": False}  # fmt: skip
    assert manifest["counts_per_month"]["2020-02"]["kept_unique"] == 1
    assert manifest["requests_this_run"] == {"search": 3, "videos": 1}
    assert manifest["quota_units_this_run"] == 301
    assert manifest["delete_or_refresh_by"] == "2026-12-27T00:00:00+09:00"
    assert "official" in manifest["method"] and manifest["channel_cap"] is None
    assert sleeps == [60.0] * 4  # a pause after every request
    first = session.calls[0][1]["params"]
    assert first["order"] == "date" and first["q"] == "부동산 전망" and first["maxResults"] == 50
    assert first["publishedAfter"] == "2019-12-31T15:00:00Z"
    assert first["regionCode"] == "KR" and first["relevanceLanguage"] == "ko"
    assert session.calls[1][1]["params"]["pageToken"] == "tok"
    assert session.calls[3][1]["params"]["id"] == "aaaaaaaaaaa,ccccccccccc,ddddddddddd"
    stored = ye.load_details(tmp_path / "raw")
    assert stored["ddddddddddd"]["description"] == "desc ddddddddddd"


def test_quota_stop_saves_progress_and_resume_skips_completed(tmp_path):
    jan = [item("aaaaaaaaaaa", "c1", "2020-01-20T00:00:00Z")]
    manifest, _, _ = run(tmp_path, [page(jan), quota()], ["2020-01", "2020-02"])
    assert manifest["stopped"] == {"reason": "quotaExceeded", "http_status": 403}
    assert manifest["months_complete"] == 1 and manifest["complete"] is False
    assert manifest["requests_this_run"] == {"search": 2, "videos": 0}
    feb = [item("ddddddddddd", "c3", "2020-02-10T00:00:00Z")]
    manifest, session, _ = run(
        tmp_path, [page(feb), details(["aaaaaaaaaaa", "ddddddddddd"])], ["2020-01", "2020-02"]
    )
    assert manifest["complete"] is True and manifest["videos"] == 2
    assert session.calls[0][1]["params"]["publishedAfter"] == ye.window("2020-02")[0]
    # nothing left: a third run makes no request at all
    manifest, session, sleeps = run(tmp_path, [], ["2020-01", "2020-02"])
    assert session.calls == [] and sleeps == [] and manifest["complete"] is True


def test_single_transport_failure_is_retried(tmp_path):
    jan = [item("aaaaaaaaaaa", "c1", "2020-01-20T00:00:00Z")]
    manifest, _, _ = run(
        tmp_path, [RuntimeError("x"), page(jan), details(["aaaaaaaaaaa"])], ["2020-01"]
    )
    assert manifest["complete"] is True and manifest["requests_this_run"]["search"] == 2


def test_page_two_stops_at_two_pages_and_marks_more_available(tmp_path):
    jan = [item("aaaaaaaaaaa", "c1", "2020-01-20T00:00:00Z")]
    jan2 = [item("bbbbbbbbbbb", "c1", "2020-01-10T00:00:00Z")]
    manifest, session, _ = run(
        tmp_path, [page(jan, "t1"), page(jan2, "t2"), details(["aaaaaaaaaaa", "bbbbbbbbbbb"])],
        ["2020-01"],
    )  # fmt: skip
    assert manifest["counts_per_month"]["2020-01"]["more_available"] is True
    assert manifest["pages"]["fetched"] == 2 and len(session.calls) == 3


def test_key_never_reaches_log_snapshots_or_manifest(tmp_path):
    jan = [item("aaaaaaaaaaa", "c1", "2020-01-20T00:00:00Z")]
    run(tmp_path, [page(jan), details(["aaaaaaaaaaa"])], ["2020-01"])
    texts = [p.read_text() for p in tmp_path.rglob("*") if p.is_file()]
    assert texts and not any(KEY in text for text in texts)
    log = (tmp_path / "log.txt").read_text()
    assert "month=2020-01 page=1 status=200 results=1" in log
    assert "googleapis" not in log


def test_network_failure_retries_once_then_stops_cleanly_without_key(tmp_path, capsys):
    boom = RuntimeError(f"boom {KEY}")
    manifest, _, sleeps = run(tmp_path, [boom, boom], ["2020-01"])
    assert manifest["stopped"]["reason"] == "unknown"
    assert manifest["requests_this_run"]["search"] == 2 and sleeps == [60.0, 60.0]
    assert "retry=1" in (tmp_path / "log.txt").read_text()
    assert KEY not in capsys.readouterr().out
    assert KEY not in json.dumps(manifest)
