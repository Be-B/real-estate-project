"""Resumable, short-lived raw YouTube search and comment snapshots."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

from housing_workbench.ingestion import SourceError, _required_secret
from housing_workbench.youtube import YouTubeError, _request_json, fetch_comments

_SOURCE = "housing_workbench.youtube_corpus.v1"
_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
_FATAL_REASONS = {
    "accessNotConfigured",
    "authError",
    "dailyLimitExceeded",
    "forbidden",
    "keyInvalid",
    "keyExpired",
    "quotaExceeded",
    "rateLimitExceeded",
    "userRateLimitExceeded",
    "unauthorized",
}
_UNAVAILABLE_REASONS = {"commentsDisabled", "videoNotFound"}
_PURGEABLE_SOURCES = {_SOURCE, "youtube-commentThreads"}
_NEWS_PUBLISHER_MARKERS = (
    "연합뉴스",
    "ytn",
    "sbs",
    "kbs",
    "mbc",
    "뉴스",
    "cbs",
    "tv조선",
    "mbn",
    "jtbc",
    "채널a",
    "한국경제tv",
    "서울경제tv",
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def _parse_month(value: str) -> int:
    try:
        year, month = (int(part) for part in value.split("-"))
    except (AttributeError, TypeError, ValueError):
        raise ValueError("YouTube corpus month must use YYYY-MM.") from None
    if not 1 <= month <= 12 or f"{year:04d}-{month:02d}" != value:
        raise ValueError("YouTube corpus month must use YYYY-MM.")
    return year * 12 + month - 1


def _month_text(value: int) -> str:
    year, month = divmod(value, 12)
    return f"{year:04d}-{month + 1:02d}"


def _periods(start: str, end: str):
    first, last = _parse_month(start), _parse_month(end)
    if first > last:
        raise ValueError("YouTube corpus start must not follow end.")
    cursor = first
    stop = last + 1
    while cursor < stop:
        following = min(cursor + 3, stop)
        yield _month_text(cursor), _month_text(following)
        cursor = following


def _month_start(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m").replace(tzinfo=UTC)


def _atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _read_snapshot(path: Path, query: dict, now: datetime, statuses: set[str]) -> dict | None:
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        expiry = datetime.fromisoformat(payload["delete_or_refresh_by"])
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        raise SourceError(f"YouTube corpus: invalid managed cache {path.name}.") from None
    if (
        payload.get("source") != _SOURCE
        or payload.get("query") != query
        or not isinstance(payload.get("rows"), list)
    ):
        raise SourceError(f"YouTube corpus: cache configuration mismatch in {path.name}.")
    if expiry.tzinfo is None:
        raise SourceError(f"YouTube corpus: invalid cache expiry in {path.name}.")
    if expiry <= now or payload.get("status") not in statuses:
        return None
    return payload


def _cache_path(root: Path, kind: str, query: dict) -> Path:
    encoded = json.dumps(query, sort_keys=True, ensure_ascii=False).encode()
    digest = hashlib.sha256(encoded).hexdigest()[:20]
    return root / kind / f"{digest}.json"


def _snapshot(query: dict, rows: list[dict], status: str, now: datetime, **extra) -> dict:
    return {
        "source": _SOURCE,
        "collected_at": _iso(now),
        "delete_or_refresh_by": _iso(now + timedelta(days=30)),
        "query": query,
        "status": status,
        "rows": rows,
        **extra,
    }


def _search(client, key: str, query: dict) -> dict:
    start = _month_start(query["period_start"])
    end = _month_start(query["period_end"])
    payload = _request_json(
        client,
        _SEARCH_URL,
        {
            "key": key,
            "q": query["text"],
            "part": "snippet",
            "type": "video",
            "order": "relevance",
            "regionCode": "KR",
            "relevanceLanguage": "ko",
            "publishedAfter": start.isoformat().replace("+00:00", "Z"),
            "publishedBefore": end.isoformat().replace("+00:00", "Z"),
            "maxResults": query["max_results"],
            "fields": "nextPageToken,items(id(videoId),snippet(publishedAt,channelId,channelTitle,title))",
        },
    )
    if not isinstance(payload.get("items"), list):
        raise SourceError("YouTube corpus: invalid search response.")
    rows = []
    for item in payload["items"]:
        try:
            snippet = item["snippet"]
            published = datetime.fromisoformat(snippet["publishedAt"].replace("Z", "+00:00"))
            row = {
                "video_id": item["id"]["videoId"],
                "published_at": _iso(published),
                "channel_id": snippet["channelId"],
                "channel_title": snippet["channelTitle"],
                "title": snippet["title"],
            }
            if published.tzinfo is None or not all(
                isinstance(value, str) and value for value in row.values()
            ):
                raise ValueError
        except (AttributeError, KeyError, TypeError, ValueError):
            raise SourceError("YouTube corpus: invalid search fields.") from None
        if start <= published.astimezone(UTC) < end:
            rows.append(row)
    token = payload.get("nextPageToken")
    if token is not None and (not isinstance(token, str) or not token):
        raise SourceError("YouTube corpus: invalid search page token.")
    return {"rows": rows, "sample_complete": token is None}


def _manifest(
    *,
    start: str,
    end: str,
    now: datetime,
    videos: list[dict],
    channels: list[str],
    comments: list[dict],
    expiries: list[str],
    search_requests: int,
    comment_requests: int,
    sample_complete: bool,
    complete: bool,
    channel_selection: str,
    cohort_cutoff: str,
    exclude_news_publishers: bool,
    error_reason: str | None = None,
) -> dict:
    collected = [row for row in comments if row["status"] == "collected"]
    inventory = {
        "source": _SOURCE,
        "start": start,
        "end": end,
        "collected_at": _iso(now),
        "delete_or_refresh_by": min(expiries) if expiries else _iso(now + timedelta(days=30)),
        "videos": len(videos),
        "channels": len(channels),
        "collected_comments": sum(row["row_count"] for row in collected),
        "unavailable_videos": sum(row["status"] == "unavailable" for row in comments),
        "failed_videos": sum(row["status"] == "failed" for row in comments),
        "selected_channel_ids": channels,
        "channel_selection": channel_selection,
        "cohort_cutoff": cohort_cutoff,
        "exclude_news_publishers": exclude_news_publishers,
        "source_period": {"start": start, "end": end},
        "search_requests_this_run": search_requests,
        "comment_requests_this_run": comment_requests,
        "search_sample_complete": sample_complete,
        "complete": complete,
        "all_comments_complete": bool(videos)
        and len(comments) == len(videos)
        and all(row["status"] == "collected" and row["complete"] for row in comments),
        "policy_status": "derived_analysis_not_run",
        "disclaimer": (
            "Relevance-ordered query results are a biased snapshot, not a probability sample; "
            "deleted or unavailable comments cannot be observed."
        ),
    }
    if error_reason is not None:
        inventory["error_reason"] = error_reason
    return inventory


def _select_channels(
    search_rows: list[dict],
    *,
    max_channels: int,
    protocol: str,
    cohort_cutoff: str,
    exclude_news_publishers: bool,
) -> list[str]:
    if protocol == "first_seen":
        channels = []
        for row in search_rows:
            if row["channel_id"] not in channels:
                channels.append(row["channel_id"])
                if len(channels) == max_channels:
                    break
        return channels

    eligible = [row for row in search_rows if row["published_at"][:7] <= cohort_cutoff]
    excluded = set()
    if exclude_news_publishers:
        excluded = {
            row["channel_id"]
            for row in eligible
            if any(marker in row["channel_title"].casefold() for marker in _NEWS_PUBLISHER_MARKERS)
        }
    first_seen = {}
    quarters = {}
    for index, row in enumerate(eligible):
        channel_id = row["channel_id"]
        if channel_id in excluded:
            continue
        first_seen.setdefault(channel_id, index)
        published = datetime.fromisoformat(row["published_at"])
        quarter = (published.year, (published.month - 1) // 3 + 1)
        quarters.setdefault(channel_id, set()).add(quarter)
    ranked = sorted(quarters, key=lambda value: (-len(quarters[value]), first_seen[value]))
    return ranked[:max_channels]


def collect_corpus(
    api_key: str,
    *,
    output: Path,
    start: str = "2020-01",
    end: str = "2026-10",
    queries=("서울 아파트 집값", "부동산 전망"),
    max_channels: int = 20,
    videos_per_query: int = 5,
    comment_pages: int = 2,
    channel_selection: str = "first_seen",
    cohort_cutoff: str = "2022-05",
    exclude_news_publishers: bool = False,
    session=None,
) -> dict:
    """Collect a deterministic channel cohort with resumable caches.

    The default 2022-05 cutoff freezes a common cohort before the shared holdout.
    Training coverage uses publication quarters only, never outcomes or sentiment.
    """
    key = _required_secret(api_key, "YouTube Data API")
    if isinstance(max_channels, bool) or not isinstance(max_channels, int) or max_channels < 1:
        raise ValueError("max_channels must be a positive integer.")
    if (
        isinstance(videos_per_query, bool)
        or not isinstance(videos_per_query, int)
        or not 1 <= videos_per_query <= 50
    ):
        raise ValueError("videos_per_query must be in 1..50.")
    if (
        isinstance(comment_pages, bool)
        or not isinstance(comment_pages, int)
        or not 1 <= comment_pages <= 100
    ):
        raise ValueError("comment_pages must be in 1..100.")
    if channel_selection not in {"first_seen", "training_coverage"}:
        raise ValueError("channel_selection must be first_seen or training_coverage.")
    _parse_month(cohort_cutoff)
    if not isinstance(exclude_news_publishers, bool):
        raise ValueError("exclude_news_publishers must be boolean.")
    query_texts = tuple(queries)
    if not query_texts or not all(
        isinstance(value, str) and value.strip() for value in query_texts
    ):
        raise ValueError("queries must contain non-empty strings.")
    periods = list(_periods(start, end))
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    config = {
        "source": _SOURCE,
        "start": start,
        "end": end,
        "queries": list(query_texts),
        "max_channels": max_channels,
        "videos_per_query": videos_per_query,
        "comment_pages": comment_pages,
    }
    if channel_selection != "first_seen":
        config["channel_selection"] = channel_selection
        config["cohort_cutoff"] = cohort_cutoff
    if exclude_news_publishers:
        config["exclude_news_publishers"] = True
    config_path = output / "config.json"
    if config_path.exists():
        try:
            existing = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise SourceError("YouTube corpus: invalid existing configuration.") from None
        if existing != config:
            raise SourceError("YouTube corpus: existing output configuration does not match.")
    else:
        _atomic_json(config_path, config)

    now = _utc_now()
    client = session if session is not None else requests.Session()
    search_rows, expiries = [], []
    search_requests = 0
    sample_complete = True
    try:
        for period_start, period_end in periods:
            for text in query_texts:
                query = {
                    "text": text,
                    "period_start": period_start,
                    "period_end": period_end,
                    "max_results": videos_per_query,
                }
                path = _cache_path(output, "search", query)
                cached = _read_snapshot(path, query, now, {"collected"})
                if cached is None:
                    search_requests += 1
                    result = _search(client, key, query)
                    cached = _snapshot(
                        query,
                        result["rows"],
                        "collected",
                        now,
                        sample_complete=result["sample_complete"],
                    )
                    _atomic_json(path, cached)
                search_rows.extend(cached["rows"])
                expiries.append(cached["delete_or_refresh_by"])
                sample_complete = sample_complete and bool(cached.get("sample_complete"))
    except YouTubeError as error:
        inventory = _manifest(
            start=start,
            end=end,
            now=now,
            videos=[],
            channels=[],
            comments=[],
            expiries=expiries,
            search_requests=search_requests,
            comment_requests=0,
            sample_complete=False,
            complete=False,
            channel_selection=channel_selection,
            cohort_cutoff=cohort_cutoff,
            exclude_news_publishers=exclude_news_publishers,
            error_reason=error.reason,
        )
        inventory["error_http_status"] = error.status_code
        _atomic_json(output / "manifest.json", inventory)
        raise

    channels = _select_channels(
        search_rows,
        max_channels=max_channels,
        protocol=channel_selection,
        cohort_cutoff=cohort_cutoff,
        exclude_news_publishers=exclude_news_publishers,
    )
    selected = set(channels)
    videos, seen_videos = [], set()
    for row in search_rows:
        if row["channel_id"] in selected and row["video_id"] not in seen_videos:
            seen_videos.add(row["video_id"])
            videos.append(row)

    comments, comment_requests = [], 0
    try:
        for video in videos:
            query = {"video_id": video["video_id"], "max_pages": comment_pages}
            path = _cache_path(output, "comments", query)
            cached = _read_snapshot(path, query, now, {"collected", "unavailable"})
            if cached is None:
                try:
                    result = fetch_comments(
                        video["video_id"],
                        key,
                        max_pages=comment_pages,
                        session=client,
                    )
                    comment_requests += result["pages"]
                    cached = _snapshot(
                        query,
                        result["rows"],
                        "collected",
                        now,
                        complete=result["complete"],
                        pages=result["pages"],
                        row_count=len(result["rows"]),
                    )
                except YouTubeError as error:
                    comment_requests += 1
                    if (
                        error.reason in _FATAL_REASONS
                        or error.status_code in (401, 429)
                        or (error.status_code == 403 and error.reason not in _UNAVAILABLE_REASONS)
                    ):
                        raise
                    status = "unavailable" if error.reason in _UNAVAILABLE_REASONS else "failed"
                    cached = _snapshot(
                        query,
                        [],
                        status,
                        now,
                        complete=False,
                        pages=None,
                        row_count=None,
                        error_reason=error.reason,
                    )
                except SourceError:
                    comment_requests += 1
                    cached = _snapshot(
                        query,
                        [],
                        "failed",
                        now,
                        complete=False,
                        pages=None,
                        row_count=None,
                        error_reason="unknown",
                    )
                _atomic_json(path, cached)
            comments.append(
                {
                    "video_id": video["video_id"],
                    "status": cached["status"],
                    "row_count": cached.get("row_count"),
                    "complete": bool(cached.get("complete")),
                }
            )
            expiries.append(cached["delete_or_refresh_by"])
    except YouTubeError as error:
        inventory = _manifest(
            start=start,
            end=end,
            now=now,
            videos=videos,
            channels=channels,
            comments=comments,
            expiries=expiries,
            search_requests=search_requests,
            comment_requests=comment_requests,
            sample_complete=sample_complete,
            complete=False,
            channel_selection=channel_selection,
            cohort_cutoff=cohort_cutoff,
            exclude_news_publishers=exclude_news_publishers,
            error_reason=error.reason,
        )
        inventory["error_http_status"] = error.status_code
        _atomic_json(output / "manifest.json", inventory)
        raise

    inventory = _manifest(
        start=start,
        end=end,
        now=now,
        videos=videos,
        channels=channels,
        comments=comments,
        expiries=expiries,
        search_requests=search_requests,
        comment_requests=comment_requests,
        sample_complete=sample_complete,
        complete=not any(row["status"] == "failed" for row in comments),
        channel_selection=channel_selection,
        cohort_cutoff=cohort_cutoff,
        exclude_news_publishers=exclude_news_publishers,
    )
    _atomic_json(output / "manifest.json", inventory)
    return inventory


def purge_expired(output: Path, *, now=None, dry_run: bool = True) -> list[Path]:
    """List or delete expired collector-owned snapshots; user JSON is never selected."""
    reference = now if now is not None else _utc_now()
    if reference.tzinfo is None:
        raise ValueError("now must be timezone-aware.")
    root = Path(output)
    expired = []
    for directory in (root, root / "search", root / "comments"):
        if not directory.exists():
            continue
        for path in directory.glob("*.json"):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                expiry = datetime.fromisoformat(payload["delete_or_refresh_by"])
            except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
                continue
            if (
                payload.get("source") in _PURGEABLE_SOURCES
                and expiry.tzinfo is not None
                and expiry <= reference
            ):
                expired.append(path)
    expired.sort()
    if not dry_run:
        for path in expired:
            path.unlink()
    return expired
