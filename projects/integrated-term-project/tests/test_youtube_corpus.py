import json
from datetime import UTC, datetime, timedelta

import pytest
from test_ingestion import FakeResponse, FakeSession

from housing_workbench.ingestion import SourceError
from housing_workbench.youtube import YouTubeError
from housing_workbench.youtube_corpus import _select_channels, collect_corpus, purge_expired


def search_item(video_id, channel_id, published="2020-01-15T00:00:00Z"):
    return {
        "id": {"videoId": video_id},
        "snippet": {
            "publishedAt": published,
            "channelId": channel_id,
            "channelTitle": f"channel {channel_id}",
            "title": f"video {video_id}",
        },
    }


def comment_item(video_id, comment_id="comment-1"):
    return {
        "snippet": {
            "topLevelComment": {
                "id": comment_id,
                "snippet": {
                    "textDisplay": "public comment",
                    "publishedAt": "2020-01-20T00:00:00Z",
                    "updatedAt": "2020-01-20T00:00:00Z",
                    "videoId": video_id,
                },
            }
        }
    }


def api_error(reason, message="remote detail", *, status=403):
    return FakeResponse(
        status_code=status,
        payload={"error": {"message": message, "errors": [{"reason": reason}]}},
    )


def channel_row(channel_id, published_at, channel_title=None):
    return {
        "channel_id": channel_id,
        "channel_title": channel_title or channel_id,
        "published_at": f"{published_at}T00:00:00+00:00",
    }


def test_training_coverage_uses_only_distinct_pre_cutoff_quarters():
    rows = [
        channel_row("future", "2024-01-01"),
        channel_row("future", "2024-04-01"),
        channel_row("future", "2024-07-01"),
        channel_row("two-quarters", "2020-01-01"),
        channel_row("two-quarters", "2020-02-01"),
        channel_row("two-quarters", "2020-04-01"),
        channel_row("three-quarters", "2020-01-01"),
        channel_row("three-quarters", "2020-04-01"),
        channel_row("three-quarters", "2020-07-01"),
    ]
    assert _select_channels(
        rows,
        max_channels=2,
        protocol="training_coverage",
        cohort_cutoff="2022-05",
        exclude_news_publishers=False,
    ) == ["three-quarters", "two-quarters"]


def test_news_exclusion_keeps_creator_tv_and_first_seen_protocol_is_unchanged():
    rows = [
        channel_row("news", "2020-01-01", "YTN 뉴스"),
        channel_row("creator", "2020-01-02", "CreatorTV 부동산"),
        channel_row("future", "2024-01-01", "Future Creator"),
    ]
    assert _select_channels(
        rows,
        max_channels=2,
        protocol="training_coverage",
        cohort_cutoff="2022-05",
        exclude_news_publishers=True,
    ) == ["creator"]
    assert _select_channels(
        rows,
        max_channels=2,
        protocol="first_seen",
        cohort_cutoff="2022-05",
        exclude_news_publishers=True,
    ) == ["news", "creator"]


def test_training_protocol_is_persisted_and_used_by_collection(tmp_path):
    news_video, creator_video = "Nbcdefgh123", "Cbcdefgh123"
    news = search_item(news_video, "news")
    news["snippet"]["channelTitle"] = "YTN 뉴스"
    creator = search_item(creator_video, "creator")
    creator["snippet"]["channelTitle"] = "CreatorTV 부동산"
    session = FakeSession(
        [
            FakeResponse(payload={"items": [news, creator]}),
            FakeResponse(payload={"items": []}),
        ]
    )
    result = collect_corpus(
        "test-key",
        output=tmp_path,
        start="2020-01",
        end="2020-01",
        queries=("query",),
        max_channels=1,
        channel_selection="training_coverage",
        cohort_cutoff="2022-05",
        exclude_news_publishers=True,
        session=session,
    )
    assert result["selected_channel_ids"] == ["creator"]
    assert result["channel_selection"] == "training_coverage"
    assert result["cohort_cutoff"] == "2022-05"
    assert result["exclude_news_publishers"] is True
    config = json.loads((tmp_path / "config.json").read_text())
    assert config["channel_selection"] == "training_coverage"
    assert config["cohort_cutoff"] == "2022-05"
    assert config["exclude_news_publishers"] is True


def test_period_bounds_fields_and_local_right_boundary_filter(tmp_path):
    video = "Abcdefgh123"
    excluded = "Zbcdefgh123"
    session = FakeSession(
        [
            FakeResponse(
                payload={
                    "items": [
                        search_item(video, "channel-a"),
                        search_item(excluded, "channel-z", "2020-02-01T00:00:00Z"),
                    ]
                }
            ),
            FakeResponse(payload={"items": [comment_item(video)]}),
        ]
    )
    result = collect_corpus(
        "test-key",
        output=tmp_path,
        start="2020-01",
        end="2020-01",
        queries=("query",),
        session=session,
    )
    params = session.calls[0][1]["params"]
    assert params["publishedAfter"] == "2020-01-01T00:00:00Z"
    assert params["publishedBefore"] == "2020-02-01T00:00:00Z"
    assert params["part"] == "snippet" and params["type"] == "video"
    assert params["order"] == "relevance" and params["regionCode"] == "KR"
    assert params["relevanceLanguage"] == "ko"
    assert params["fields"] == (
        "nextPageToken,items(id(videoId),snippet(publishedAt,channelId,channelTitle,title))"
    )
    assert result["videos"] == 1 and result["collected_comments"] == 1
    assert result["complete"] is True and result["all_comments_complete"] is True


def test_channel_cohort_is_first_unique_and_stable_across_queries(tmp_path):
    first, other, later_first = "Abcdefgh123", "Bbcdefgh123", "Cbcdefgh123"
    session = FakeSession(
        [
            FakeResponse(payload={"items": [search_item(first, "channel-a")]}),
            FakeResponse(
                payload={
                    "items": [
                        search_item(other, "channel-b"),
                        search_item(later_first, "channel-a"),
                    ]
                }
            ),
            FakeResponse(payload={"items": []}),
            FakeResponse(payload={"items": []}),
        ]
    )
    result = collect_corpus(
        "test-key",
        output=tmp_path,
        start="2020-01",
        end="2020-01",
        queries=("first", "second"),
        max_channels=1,
        session=session,
    )
    assert result["selected_channel_ids"] == ["channel-a"]
    assert result["videos"] == 2 and result["channels"] == 1
    comment_video_ids = [call[1]["params"].get("videoId") for call in session.calls[2:]]
    assert comment_video_ids == [first, later_first]


def test_fresh_cache_resumes_without_api_calls_and_rejects_config_change(tmp_path):
    video = "Abcdefgh123"
    first = FakeSession(
        [
            FakeResponse(payload={"items": [search_item(video, "channel-a")]}),
            FakeResponse(payload={"items": []}),
        ]
    )
    collect_corpus(
        "test-key",
        output=tmp_path,
        start="2020-01",
        end="2020-01",
        queries=("query",),
        session=first,
    )
    empty = FakeSession([])
    result = collect_corpus(
        "test-key",
        output=tmp_path,
        start="2020-01",
        end="2020-01",
        queries=("query",),
        session=empty,
    )
    assert result["search_requests_this_run"] == 0
    assert result["comment_requests_this_run"] == 0 and empty.calls == []
    config = json.loads((tmp_path / "config.json").read_text())
    assert "channel_selection" not in config
    assert "cohort_cutoff" not in config
    assert "exclude_news_publishers" not in config
    with pytest.raises(SourceError, match="configuration does not match"):
        collect_corpus(
            "test-key",
            output=tmp_path,
            start="2020-01",
            end="2020-01",
            queries=("changed",),
            session=empty,
        )


def test_expired_search_and_comment_caches_are_atomically_refreshed(tmp_path):
    video = "Abcdefgh123"
    initial = FakeSession(
        [
            FakeResponse(payload={"items": [search_item(video, "channel-a")]}),
            FakeResponse(payload={"items": []}),
        ]
    )
    collect_corpus(
        "test-key",
        output=tmp_path,
        start="2020-01",
        end="2020-01",
        queries=("query",),
        session=initial,
    )
    for directory in (tmp_path / "search", tmp_path / "comments"):
        path = next(directory.glob("*.json"))
        payload = json.loads(path.read_text())
        payload["delete_or_refresh_by"] = "2000-01-01T00:00:00+00:00"
        path.write_text(json.dumps(payload))
    refreshed = FakeSession(
        [
            FakeResponse(payload={"items": [search_item(video, "channel-a")]}),
            FakeResponse(payload={"items": []}),
        ]
    )
    result = collect_corpus(
        "test-key",
        output=tmp_path,
        start="2020-01",
        end="2020-01",
        queries=("query",),
        session=refreshed,
    )
    assert result["search_requests_this_run"] == 1
    assert result["comment_requests_this_run"] == 1
    assert len(refreshed.calls) == 2


@pytest.mark.parametrize(
    ("reason", "field"),
    [("commentsDisabled", "unavailable_videos"), ("unknownThing", "failed_videos")],
)
def test_unavailable_and_failed_are_not_recorded_as_zero_comments(tmp_path, reason, field):
    video = "Abcdefgh123"
    secret = "private-secret-key"
    session = FakeSession(
        [
            FakeResponse(payload={"items": [search_item(video, "channel-a")]}),
            api_error(
                reason,
                f"do not expose {secret}",
                status=403 if reason == "commentsDisabled" else 500,
            ),
        ]
    )
    result = collect_corpus(
        secret,
        output=tmp_path,
        start="2020-01",
        end="2020-01",
        queries=("query",),
        session=session,
    )
    assert result[field] == 1 and result["collected_comments"] == 0
    raw = next((tmp_path / "comments").glob("*.json")).read_text()
    assert '"row_count": null' in raw
    assert secret not in raw
    assert result["all_comments_complete"] is False
    if field == "failed_videos":
        assert result["complete"] is False


def test_quota_error_persists_safe_incomplete_manifest_then_raises(tmp_path):
    secret = "private-secret-key"
    session = FakeSession([api_error("quotaExceeded", f"do not expose {secret}")])
    with pytest.raises(YouTubeError) as error:
        collect_corpus(
            secret,
            output=tmp_path,
            start="2020-01",
            end="2020-01",
            queries=("query",),
            session=session,
        )
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert error.value.reason == "quotaExceeded"
    assert manifest["complete"] is False and manifest["error_reason"] == "quotaExceeded"
    assert secret not in json.dumps(manifest)


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        (403, "rateLimitExceeded"),
        (403, "userRateLimitExceeded"),
        (400, "keyExpired"),
        (401, "unrecognized"),
        (403, "unrecognized"),
        (429, "unrecognized"),
        (429, None),
    ],
)
def test_global_limits_and_auth_stop_before_requesting_another_video(tmp_path, status, reason):
    first, second = "Abcdefgh123", "Zbcdefgh123"
    failure = (
        api_error(reason, "PRIVATE-KEY must never be printed", status=status)
        if reason is not None
        else FakeResponse(status_code=status, payload=ValueError("PRIVATE-KEY non-JSON"))
    )
    session = FakeSession(
        [
            FakeResponse(
                payload={
                    "items": [search_item(first, "channel-a"), search_item(second, "channel-a")]
                }
            ),
            failure,
            FakeResponse(payload={"items": []}),
        ]
    )
    with pytest.raises(YouTubeError) as caught:
        collect_corpus(
            "PRIVATE-KEY",
            output=tmp_path,
            start="2020-01",
            end="2020-01",
            queries=("query",),
            session=session,
        )
    assert len(session.calls) == 2
    assert caught.value.status_code == status
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert manifest["complete"] is False
    assert manifest["error_http_status"] == status
    assert "PRIVATE-KEY" not in json.dumps(manifest) + str(caught.value)


def test_purge_only_managed_expired_snapshots(tmp_path):
    search = tmp_path / "search"
    search.mkdir()
    now = datetime(2026, 1, 1, tzinfo=UTC)
    expired = search / "expired.json"
    fresh = search / "fresh.json"
    user = search / "user.json"
    manifest = tmp_path / "manifest.json"
    legacy = tmp_path / "Abcdefgh123-legacy.json"
    config = tmp_path / "config.json"
    root_foreign = tmp_path / "foreign.json"
    expired.write_text(
        json.dumps(
            {
                "source": "housing_workbench.youtube_corpus.v1",
                "delete_or_refresh_by": (now - timedelta(seconds=1)).isoformat(),
            }
        )
    )
    fresh.write_text(
        json.dumps(
            {
                "source": "housing_workbench.youtube_corpus.v1",
                "delete_or_refresh_by": (now + timedelta(days=1)).isoformat(),
            }
        )
    )
    user.write_text(
        json.dumps(
            {
                "source": "someone_else",
                "delete_or_refresh_by": (now - timedelta(days=1)).isoformat(),
            }
        )
    )
    manifest.write_text(
        json.dumps(
            {
                "source": "housing_workbench.youtube_corpus.v1",
                "selected_channel_ids": ["channel-a"],
                "delete_or_refresh_by": (now - timedelta(days=1)).isoformat(),
            }
        )
    )
    legacy.write_text(
        json.dumps(
            {
                "source": "youtube-commentThreads",
                "delete_or_refresh_by": (now - timedelta(days=1)).isoformat(),
                "rows": [],
            }
        )
    )
    config.write_text(json.dumps({"source": "housing_workbench.youtube_corpus.v1"}))
    root_foreign.write_text(
        json.dumps(
            {
                "source": "someone_else",
                "delete_or_refresh_by": (now - timedelta(days=1)).isoformat(),
            }
        )
    )
    expected = sorted([expired, legacy, manifest])
    assert purge_expired(tmp_path, now=now) == expected
    assert all(path.exists() for path in expected)
    assert purge_expired(tmp_path, now=now, dry_run=False) == expected
    assert all(not path.exists() for path in expected)
    assert fresh.exists() and user.exists() and config.exists() and root_foreign.exists()
