"""Study v2 §10.2 expanded YouTube sample: monthly date-ordered search (official API only).

    python -m housing_workbench.youtube_expand collect    # resumable; stops on quota
    python -m housing_workbench.youtube_expand status     # progress without any request

For every Asia/Seoul month 2020-01..2026-10, ``search.list`` (q="부동산 전망",
order=date, type=video, maxResults=50, regionCode=KR, relevanceLanguage=ko) up to two
pages; then ``videos.list`` (50 IDs per call) for descriptions and publish dates. Every
API request is followed by a 60-second pause. Each completed page/batch is a snapshot
under the git-ignored ``data/raw/youtube-study-v3``; a rerun skips completed snapshots.
On a quota error the run saves a partial manifest and stops.

Only the official YouTube Data API v3 is used (no transcripts, no scraping, no LLM).
The key is a request parameter only; it is never printed, logged or written.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from housing_workbench.ingestion import SourceError
from housing_workbench.youtube import YouTubeError, _request_json
from housing_workbench.youtube_corpus import _FATAL_REASONS, _NEWS_PUBLISHER_MARKERS, _atomic_json

SOURCE = "housing_workbench.youtube_expand.v1"
DEFAULT_DIR = Path("data/raw/youtube-study-v3")
LOG = Path("tmp/logs/youtube_expand.log")
QUERY = "부동산 전망"
ORDER = "date"
START, END = "2020-01", "2026-10"
MAX_PAGES = 2
PER_PAGE = 50
PAUSE_SECONDS = 60.0
DELETE_BY = "2026-12-27T00:00:00+09:00"
SEARCH_UNITS, VIDEOS_UNITS = 100, 1
SEOUL = ZoneInfo("Asia/Seoul")
_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
METHOD = (
    "official YouTube Data API v3 only (search.list, videos.list); "
    "no transcripts, no scraping, no LLM"
)


class QuotaStop(Exception):
    """A fatal API reason (quota, key, access): progress is saved and the run stops."""

    def __init__(self, reason: str, status_code: int | None) -> None:
        self.reason, self.status_code = reason, status_code
        super().__init__(reason)


def months(start: str = START, end: str = END) -> list[str]:
    first = datetime.strptime(start, "%Y-%m")
    last = datetime.strptime(end, "%Y-%m")
    out, year, month = [], first.year, first.month
    while (year, month) <= (last.year, last.month):
        out.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def window(month: str) -> tuple[str, str]:
    """Asia/Seoul month boundaries as UTC RFC3339 (publishedAfter, publishedBefore)."""
    year, mon = (int(part) for part in month.split("-"))
    begin = datetime(year, mon, 1, tzinfo=SEOUL)
    end = datetime(year + (mon == 12), 1 if mon == 12 else mon + 1, 1, tzinfo=SEOUL)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return begin.astimezone(UTC).strftime(fmt), end.astimezone(UTC).strftime(fmt)


def is_news_publisher(channel_title: str) -> bool:
    """The existing collector's news-publisher rule (casefolded substring markers)."""
    title = channel_title.casefold()
    return any(marker in title for marker in _NEWS_PUBLISHER_MARKERS)


class Client:
    """Paced official-API client: a fixed pause after every request, sanitized log lines."""

    def __init__(self, api_key: str, *, session=None, sleep=time.sleep, log_path: Path = LOG,
                 pause: float = PAUSE_SECONDS) -> None:  # fmt: skip
        if not isinstance(api_key, str) or not api_key.strip():
            raise SourceError("YouTube Data API: 키가 필요합니다.")
        self._key = api_key.strip()
        self._session = session if session is not None else requests.Session()
        self._sleep, self._pause, self._log_path = sleep, pause, Path(log_path)
        self.requests = {"search": 0, "videos": 0}

    @property
    def units(self) -> int:
        return self.requests["search"] * SEARCH_UNITS + self.requests["videos"] * VIDEOS_UNITS

    def log(self, message: str) -> None:
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        line = f"{datetime.now(UTC).isoformat(timespec='seconds')} {message}"
        with self._log_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
        print(line, flush=True)

    def call(self, kind: str, url: str, params: dict, label: str, *, retry: bool = True) -> dict:
        self.requests[kind] += 1
        try:
            payload = _request_json(self._session, url, {"key": self._key, **params})
        except YouTubeError as error:
            self.log(f"{kind} {label} status={error.status_code} reason={error.reason} results=0")
            self._sleep(self._pause)
            if error.reason in _FATAL_REASONS or error.status_code in (401, 429):
                raise QuotaStop(error.reason, error.status_code) from None
            if retry and error.status_code is None:  # transport failure: one paced retry
                return self.call(kind, url, params, f"{label} retry=1", retry=False)
            raise
        items = payload.get("items")
        self.log(
            f"{kind} {label} status=200 results={len(items) if isinstance(items, list) else 0}"
        )
        self._sleep(self._pause)
        return payload


def _search_page(client: Client, month: str, token: str | None, page: int) -> dict:
    after, before = window(month)
    params = {
        "q": QUERY,
        "part": "snippet",
        "type": "video",
        "order": ORDER,
        "regionCode": "KR",
        "relevanceLanguage": "ko",
        "publishedAfter": after,
        "publishedBefore": before,
        "maxResults": PER_PAGE,
        "fields": "nextPageToken,pageInfo(totalResults),"
        "items(id(videoId),snippet(publishedAt,channelId,channelTitle,title))",
    }
    if token:
        params["pageToken"] = token
    payload = client.call("search", _SEARCH_URL, params, f"month={month} page={page}")
    if not isinstance(payload.get("items"), list):
        raise SourceError("YouTube search: 응답 형식이 유효하지 않습니다.")
    lo = datetime.fromisoformat(after.replace("Z", "+00:00"))
    hi = datetime.fromisoformat(before.replace("Z", "+00:00"))
    rows, outside = [], 0
    for item in payload["items"]:
        try:
            snippet = item["snippet"]
            published = datetime.fromisoformat(snippet["publishedAt"].replace("Z", "+00:00"))
            row = {
                "video_id": item["id"]["videoId"],
                "published_at": published.astimezone(UTC).isoformat(),
                "channel_id": snippet["channelId"],
                "channel_title": snippet["channelTitle"],
                "title": snippet["title"],
            }
            if published.tzinfo is None or not all(isinstance(v, str) for v in row.values()):
                raise ValueError
        except (AttributeError, KeyError, TypeError, ValueError):
            raise SourceError("YouTube search: 항목 필드가 유효하지 않습니다.") from None
        if lo <= published < hi:
            rows.append(row)
        else:
            outside += 1
    next_token = payload.get("nextPageToken")
    if next_token is not None and (not isinstance(next_token, str) or not next_token):
        raise SourceError("YouTube search: 다음 페이지 토큰이 유효하지 않습니다.")
    total = payload.get("pageInfo", {}).get("totalResults")
    return {
        "source": SOURCE,
        "query": {"q": QUERY, "order": ORDER, "month": month, "page": page},
        "window": {"publishedAfter": after, "publishedBefore": before},
        "collected_at": datetime.now(UTC).isoformat(),
        "delete_or_refresh_by": DELETE_BY,
        "returned": len(payload["items"]),
        "outside_window": outside,
        "total_results_estimate": total if isinstance(total, int) else None,
        "next_page_token": next_token,
        "rows": rows,
    }


def _page_path(root: Path, month: str, page: int) -> Path:
    return root / "search" / f"{month}_p{page}.json"


def _load(path: Path) -> dict | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("source") != SOURCE:
        raise SourceError(f"YouTube expand: 수집기 형식이 아닌 파일입니다: {path.name}")
    return payload


def month_pages(root: Path, month: str) -> tuple[list[dict], bool]:
    """Saved pages of a month and whether the month is complete (≤ MAX_PAGES)."""
    pages = []
    for page in range(1, MAX_PAGES + 1):
        payload = _load(_page_path(root, month, page))
        if payload is None:
            return pages, False
        pages.append(payload)
        if payload["next_page_token"] is None:
            return pages, True
    return pages, True


def collect_search(client: Client, root: Path, month_list: list[str]) -> None:
    for month in month_list:
        pages, done = month_pages(root, month)
        retried = False
        while not done:
            page = len(pages) + 1
            token = pages[-1]["next_page_token"] if pages else None
            try:
                snapshot = _search_page(client, month, token, page)
            except QuotaStop:
                raise
            except YouTubeError as error:
                if page == 1 or error.status_code != 400 or retried:
                    raise
                # a stale page token after a resume: refetch page 1, then retry page 2
                client.log(f"search month={month} page={page} stale token; refetching page 1")
                pages, retried = [], True
                continue
            _atomic_json(_page_path(root, month, page), snapshot)
            pages.append(snapshot)
            done = snapshot["next_page_token"] is None or page == MAX_PAGES


def select_videos(root: Path, month_list: list[str]) -> dict:
    """News-publisher exclusion (no channel cap) and cross-month ID dedupe, month order."""
    videos, seen, excluded_channels, per_month = [], set(), set(), {}
    for month in month_list:
        pages, done = month_pages(root, month)
        raw = [row for page in pages for row in page["rows"]]
        kept = [row for row in raw if not is_news_publisher(row["channel_title"])]
        excluded_channels |= {r["channel_id"] for r in raw if is_news_publisher(r["channel_title"])}
        fresh = []
        for row in kept:
            if row["video_id"] not in seen:
                seen.add(row["video_id"])
                fresh.append(row)
        videos += [{**row, "search_month": month} for row in fresh]
        per_month[month] = {
            "complete": done,
            "pages": len(pages),
            "returned": sum(page["returned"] for page in pages),
            "in_window": len(raw),
            "news_excluded": len(raw) - len(kept),
            "kept_unique": len(fresh),
            "more_available": bool(pages) and pages[-1]["next_page_token"] is not None,
        }
    return {
        "videos": videos,
        "per_month": per_month,
        "excluded_channels": len(excluded_channels),
        "excluded_videos": sum(m["news_excluded"] for m in per_month.values()),
    }


def _batch_path(root: Path, index: int) -> Path:
    return root / "videos" / f"batch_{index:04d}.json"


def collect_details(client: Client, root: Path, ids: list[str]) -> None:
    for index in range(0, len(ids), PER_PAGE):
        batch = ids[index : index + PER_PAGE]
        path = _batch_path(root, index // PER_PAGE)
        saved = _load(path)
        if saved is not None and saved["ids"] == batch:
            continue
        payload = client.call(
            "videos",
            _VIDEOS_URL,
            {
                "part": "snippet",
                "id": ",".join(batch),
                "maxResults": PER_PAGE,
                "fields": "items(id,snippet(publishedAt,channelId,title,description))",
            },
            f"batch={index // PER_PAGE} ids={len(batch)}",
        )
        items = []
        for item in payload.get("items", []):
            snippet = item.get("snippet", {})
            if item.get("id") in batch:
                items.append(
                    {
                        "video_id": item["id"],
                        "published_at": snippet.get("publishedAt"),
                        "channel_id": snippet.get("channelId"),
                        "title": snippet.get("title", ""),
                        "description": snippet.get("description", ""),
                    }
                )
        _atomic_json(
            path,
            {
                "source": SOURCE,
                "ids": batch,
                "collected_at": datetime.now(UTC).isoformat(),
                "delete_or_refresh_by": DELETE_BY,
                "items": items,
            },
        )


def load_details(root: Path) -> dict[str, dict]:
    out = {}
    for path in sorted((Path(root) / "videos").glob("batch_*.json")):
        for item in _load(path)["items"]:
            out[item["video_id"]] = item
    return out


def write_manifest(root: Path, month_list: list[str], client: Client | None,
                   stop: QuotaStop | None = None) -> dict:  # fmt: skip
    selected = select_videos(root, month_list)
    ids = [row["video_id"] for row in selected["videos"]]
    search_done = all(m["complete"] for m in selected["per_month"].values())
    details = load_details(root) if search_done else {}
    found = [vid for vid in ids if vid in details]
    batches = -(-len(ids) // PER_PAGE)
    details_done = search_done and all(
        (s := _load(_batch_path(root, i))) is not None and s["ids"] == ids[i * PER_PAGE : (i + 1) * PER_PAGE]
        for i in range(batches)
    )  # fmt: skip
    manifest = {
        "source": SOURCE,
        "query": QUERY,
        "order": ORDER,
        "type": "video",
        "region_code": "KR",
        "relevance_language": "ko",
        "months": {
            "start": month_list[0],
            "end": month_list[-1],
            "count": len(month_list),
            "boundaries": "Asia/Seoul month, sent as UTC RFC3339",
        },
        "pages": {
            "max_per_month": MAX_PAGES,
            "per_page": PER_PAGE,
            "fetched": sum(m["pages"] for m in selected["per_month"].values()),
        },
        "months_complete": sum(m["complete"] for m in selected["per_month"].values()),
        "counts_per_month": selected["per_month"],
        "videos": len(ids),
        "excluded_channels": selected["excluded_channels"],
        "excluded_videos": selected["excluded_videos"],
        "channel_cap": None,
        "details": {"batches": batches, "found": len(found), "missing": len(ids) - len(found)},
        "search_complete": search_done,
        "complete": bool(details_done),
        "collected_at": datetime.now(UTC).isoformat(),
        "delete_or_refresh_by": DELETE_BY,
        "method": METHOD,
        "pause_seconds_between_requests": PAUSE_SECONDS,
    }
    if client is not None:
        manifest["requests_this_run"] = dict(client.requests)
        manifest["quota_units_this_run"] = client.units
    if stop is not None:
        manifest["stopped"] = {"reason": stop.reason, "http_status": stop.status_code}
    _atomic_json(Path(root) / "manifest.json", manifest)
    return manifest


def collect(api_key: str, *, root: Path = DEFAULT_DIR, month_list: list[str] | None = None,
            session=None, sleep=time.sleep, log_path: Path = LOG) -> dict:  # fmt: skip
    """Resumable collection; returns the manifest (``stopped`` set on a quota stop)."""
    root = Path(root)
    month_list = month_list or months()
    client = Client(api_key, session=session, sleep=sleep, log_path=log_path)
    client.log(f"run start months={month_list[0]}..{month_list[-1]} root={root}")
    try:
        collect_search(client, root, month_list)
        ids = [row["video_id"] for row in select_videos(root, month_list)["videos"]]
        collect_details(client, root, ids)
    except (QuotaStop, SourceError) as error:
        stop = (
            error
            if isinstance(error, QuotaStop)
            else QuotaStop(getattr(error, "reason", "invalid_response"),
                           getattr(error, "status_code", None))
        )  # fmt: skip
        manifest = write_manifest(root, month_list, client, stop)
        client.log(
            f"run stopped reason={stop.reason} requests={client.requests} units={client.units} "
            f"months_complete={manifest['months_complete']}/{len(month_list)}"
        )
        return manifest
    manifest = write_manifest(root, month_list, client)
    client.log(
        f"run end requests={client.requests} units={client.units} "
        f"videos={manifest['videos']} complete={manifest['complete']}"
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.youtube_expand")
    parser.add_argument("command", choices=["collect", "status"])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    args = parser.parse_args(argv)
    if args.command == "status":
        manifest = write_manifest(args.dir, months(), None)
    else:
        from housing_workbench.sources import load_credentials

        load_credentials()
        manifest = collect(os.environ.get("YOUTUBE_API_KEY", ""), root=args.dir)
    summary = {k: manifest[k] for k in ("months_complete", "videos", "search_complete", "complete")}
    summary["stopped"] = manifest.get("stopped")
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if manifest["complete"] else 2


if __name__ == "__main__":
    sys.exit(main())
