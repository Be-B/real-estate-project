"""Bounded public top-level comments. Author fields are excluded at request time."""

import re
from datetime import UTC, datetime

import requests

from housing_workbench.ingestion import SourceError, _required_secret

_KNOWN_REASONS = {
    "accessNotConfigured",
    "authError",
    "commentsDisabled",
    "dailyLimitExceeded",
    "forbidden",
    "keyInvalid",
    "keyExpired",
    "quotaExceeded",
    "rateLimitExceeded",
    "userRateLimitExceeded",
    "unauthorized",
    "videoNotFound",
}


class YouTubeError(SourceError):
    """Sanitized YouTube API failure with an allowlisted machine reason."""

    def __init__(self, reason: str = "unknown", *, status_code: int | None = None) -> None:
        self.reason = reason if isinstance(reason, str) and reason in _KNOWN_REASONS else "unknown"
        self.status_code = (
            status_code if type(status_code) is int and 100 <= status_code <= 599 else None
        )
        super().__init__(f"YouTube Data API: 요청 오류({self.reason})입니다.")


def _request_json(client, url: str, params: dict) -> dict:
    try:
        response = client.get(url, timeout=30, params=params)
    except Exception:
        raise YouTubeError() from None
    status = getattr(response, "status_code", None)
    try:
        payload = response.json()
    except Exception:
        raise YouTubeError(status_code=status) from None
    if not isinstance(payload, dict):
        raise YouTubeError(status_code=status)
    if status != 200 or "error" in payload:
        try:
            reason = payload["error"]["errors"][0]["reason"]
        except (KeyError, IndexError, TypeError):
            reason = "unknown"
        raise YouTubeError(reason, status_code=status)
    return payload


def fetch_comments(video_id: str, api_key: str, *, max_pages: int = 2, session=None) -> dict:
    if not isinstance(video_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise SourceError("YouTube: 11자리 동영상 ID가 필요합니다.")
    if isinstance(max_pages, bool) or not isinstance(max_pages, int) or not 1 <= max_pages <= 100:
        raise SourceError("YouTube: max_pages는 1..100이어야 합니다.")
    key = _required_secret(api_key, "YouTube Data API")
    client = session if session is not None else requests.Session()
    rows, seen_comments, seen_tokens = [], set(), set()
    next_token = None
    for page in range(max_pages):
        pages = page + 1
        params = {
            "key": key,
            "videoId": video_id,
            "part": "snippet",
            "maxResults": 100,
            "order": "time",
            "textFormat": "plainText",
            "fields": "nextPageToken,items(snippet(topLevelComment(id,snippet(textDisplay,publishedAt,updatedAt,videoId))))",
        }
        if next_token:
            params["pageToken"] = next_token
        payload = _request_json(
            client,
            "https://www.googleapis.com/youtube/v3/commentThreads",
            params,
        )
        if not isinstance(payload.get("items"), list):
            raise SourceError("YouTube: 댓글 목록 응답 형식이 유효하지 않습니다.")
        for item in payload["items"]:
            try:
                comment = item["snippet"]["topLevelComment"]
                snippet = comment["snippet"]
                comment_id = comment["id"]
                text = snippet["textDisplay"]
                published_at = snippet["publishedAt"]
                updated_at = snippet.get("updatedAt", published_at)
                row_video = snippet.get("videoId", video_id)
                dates = [
                    datetime.fromisoformat(date.replace("Z", "+00:00"))
                    for date in (published_at, updated_at)
                ]
                if not all(date.tzinfo is not None for date in dates):
                    raise ValueError
                if (
                    not isinstance(comment_id, str)
                    or not comment_id
                    or not isinstance(text, str)
                    or row_video != video_id
                ):
                    raise ValueError
            except (KeyError, TypeError, AttributeError, ValueError):
                raise SourceError("YouTube: 댓글 필드·게시 시각이 유효하지 않습니다.") from None
            if comment_id not in seen_comments:
                seen_comments.add(comment_id)
                rows.append(
                    {
                        "comment_id": comment_id,
                        "video_id": video_id,
                        "published_at": dates[0].astimezone(UTC).isoformat(),
                        "updated_at": dates[1].astimezone(UTC).isoformat(),
                        "text": text,
                    }
                )
        next_token = payload.get("nextPageToken")
        if next_token is not None and (not isinstance(next_token, str) or not next_token):
            raise SourceError("YouTube: 다음 페이지 토큰이 유효하지 않습니다.")
        if next_token is None:
            break
        if next_token in seen_tokens:
            raise SourceError("YouTube: 같은 다음 페이지 토큰이 반복되었습니다.")
        seen_tokens.add(next_token)
    return {
        "rows": rows,
        "pages": pages,
        "complete": next_token is None,
        "scope": "top-level comments only; replies excluded",
        "notice": "일부 페이지면 전체 댓글 수·월별 여론의 대표 표본으로 해석하지 않습니다.",
    }
