import pytest
from test_ingestion import FakeResponse, FakeSession

from housing_workbench.ingestion import SourceError
from housing_workbench.youtube import YouTubeError, fetch_comments

VIDEO = "Abcdefgh123"


def item(comment_id="comment-1"):
    return {
        "snippet": {
            "topLevelComment": {
                "id": comment_id,
                "snippet": {
                    "textDisplay": "집값과 금리에 관한 의견",
                    "publishedAt": "2021-01-05T12:00:00Z",
                    "updatedAt": "2021-01-06T12:00:00Z",
                    "videoId": VIDEO,
                    "authorDisplayName": "not collected",
                    "authorChannelId": {"value": "private"},
                    "likeCount": 999,
                },
            }
        }
    }


def test_author_identity_and_accumulated_likes_are_never_kept():
    session = FakeSession([FakeResponse(payload={"items": [item()]})])
    result = fetch_comments(VIDEO, "test-secret", session=session)
    assert result["complete"] is True
    assert set(result["rows"][0]) == {
        "comment_id",
        "video_id",
        "text",
        "published_at",
        "updated_at",
    }
    assert "author" not in session.calls[0][1]["params"]["fields"]
    assert "likeCount" not in str(result)


def test_bounded_pagination_is_marked_incomplete_not_a_full_corpus():
    session = FakeSession([FakeResponse(payload={"items": [item()], "nextPageToken": "next"})])
    result = fetch_comments(VIDEO, "test-secret", max_pages=1, session=session)
    assert result["complete"] is False and result["pages"] == 1


def test_all_pages_use_tokens_and_duplicate_comments_not_double_counted():
    session = FakeSession(
        [
            FakeResponse(payload={"items": [item()], "nextPageToken": "next"}),
            FakeResponse(payload={"items": [item(), item("comment-2")]}),
        ]
    )
    result = fetch_comments(VIDEO, "test-secret", session=session)
    assert len(result["rows"]) == 2 and result["complete"]
    assert session.calls[1][1]["params"]["pageToken"] == "next"


def test_errors_do_not_turn_into_zero_comments_or_expose_key():
    session = FakeSession([RuntimeError("failed URL?key=private-test-key")])
    with pytest.raises(SourceError) as error:
        fetch_comments(VIDEO, "private-test-key", session=session)
    assert "private-test-key" not in str(error.value)


def test_known_api_reason_is_typed_without_exposing_remote_message():
    session = FakeSession(
        [
            FakeResponse(
                status_code=403,
                payload={
                    "error": {
                        "message": "secret-key appeared in remote message",
                        "errors": [{"reason": "commentsDisabled"}],
                    }
                },
            )
        ]
    )
    with pytest.raises(YouTubeError) as error:
        fetch_comments(VIDEO, "secret-key", session=session)
    assert error.value.reason == "commentsDisabled"
    assert "secret-key" not in str(error.value)


def test_unknown_api_reason_is_reduced_to_generic_error():
    session = FakeSession(
        [FakeResponse(status_code=403, payload={"error": {"errors": [{"reason": "leak-me"}]}})]
    )
    with pytest.raises(YouTubeError) as error:
        fetch_comments(VIDEO, "secret-key", session=session)
    assert error.value.reason == "unknown"
    assert "leak-me" not in str(error.value)


def test_malformed_api_reason_is_also_generic():
    session = FakeSession(
        [FakeResponse(status_code=403, payload={"error": {"errors": [{"reason": []}]}})]
    )
    with pytest.raises(YouTubeError) as error:
        fetch_comments(VIDEO, "secret-key", session=session)
    assert error.value.reason == "unknown"
