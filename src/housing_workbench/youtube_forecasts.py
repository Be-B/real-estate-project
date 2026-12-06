"""Study v2 §17: collect YouTube videos that may forecast house prices (official API only).

    python -m housing_workbench.youtube_forecasts collect   # resumable; stops on quota
    python -m housing_workbench.youtube_forecasts status    # progress, no request

Stages (protocol §17.1):
1. ``search.list`` for 4 queries x 22 half-years (2015H1..2025H2), one page of 50, relevance order.
2. ``videos.list`` details (title, description, tags) for the non-news, de-duplicated results.
3. Channels with >= 3 title candidates (§17.2) in >= 2 half-years, top 40: ``channels.list``
   uploads playlist -> ``playlistItems.list`` (<= 40 pages) -> ``videos.list`` details for
   uploads published 2015-01-01..2025-12-31.

No transcripts, captions, comments, scraping or downloads. The key is a request parameter only;
it is never printed, logged or written. Raw files are git-ignored and must be deleted by
2027-01-06 (30 days after collection).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from housing_workbench.ingestion import SourceError
from housing_workbench.youtube import YouTubeError, _request_json
from housing_workbench.youtube_corpus import _FATAL_REASONS, _atomic_json
from housing_workbench.youtube_expand import is_news_publisher

SOURCE = "housing_workbench.youtube_forecasts.v1"
DEFAULT_DIR = Path("data/raw/youtube-predictions-v1")
LOG = Path("tmp/logs/youtube_forecasts.log")
QUERIES = ("집값 전망", "부동산 전망", "서울 아파트 전망", "집값 예측")
FIRST_YEAR, LAST_YEAR = 2015, 2025
PER_PAGE = 50
MAX_UPLOAD_PAGES = 40
MAX_CHANNELS = 40
MIN_CANDIDATES, MIN_HALVES = 3, 2
PAUSE_SECONDS = 3.0
DELETE_BY = "2027-01-06T00:00:00+09:00"
UNITS = {"search": 100, "videos": 1, "channels": 1, "playlistItems": 1}
SEOUL = ZoneInfo("Asia/Seoul")
WINDOW_START = datetime(FIRST_YEAR, 1, 1, tzinfo=SEOUL)
WINDOW_END = datetime(LAST_YEAR + 1, 1, 1, tzinfo=SEOUL)
CANDIDATE_RE = re.compile(
    "전망|예측|예상|폭락|폭등|급락|급등|하락|상승|반등|바닥|고점|꼭지|오른|오를|떨어|내린|내릴"
    "|버블|거품|붕괴|대세|침체|회복"
)
METHOD = (
    "official YouTube Data API v3 only (search.list, videos.list, channels.list, "
    "playlistItems.list); no transcripts, captions, comments, scraping or LLM"
)
_URL = "https://www.googleapis.com/youtube/v3/"


class QuotaStop(Exception):
    def __init__(self, reason: str, status_code: int | None) -> None:
        self.reason, self.status_code = reason, status_code
        super().__init__(reason)


def halves() -> list[tuple[str, datetime, datetime]]:
    out = []
    for year in range(FIRST_YEAR, LAST_YEAR + 1):
        out.append(
            (f"{year}H1", datetime(year, 1, 1, tzinfo=SEOUL), datetime(year, 7, 1, tzinfo=SEOUL))
        )
        out.append(
            (
                f"{year}H2",
                datetime(year, 7, 1, tzinfo=SEOUL),
                datetime(year + 1, 1, 1, tzinfo=SEOUL),
            )
        )
    return out


def half_of(published: datetime) -> str:
    local = published.astimezone(SEOUL)
    return f"{local.year}H{1 if local.month <= 6 else 2}"


def is_candidate(title: str) -> bool:
    return bool(CANDIDATE_RE.search(title or ""))


def _utc(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class Client:
    def __init__(self, api_key: str, *, session=None, sleep=time.sleep, log_path: Path = LOG,
                 pause: float = PAUSE_SECONDS) -> None:  # fmt: skip
        if not isinstance(api_key, str) or not api_key.strip():
            raise SourceError("YouTube Data API: 키가 필요합니다.")
        self._key = api_key.strip()
        self._session = session if session is not None else requests.Session()
        self._sleep, self._pause, self._log_path = sleep, pause, Path(log_path)
        self.requests = Counter()

    @property
    def units(self) -> int:
        return sum(UNITS[kind] * count for kind, count in self.requests.items())

    def log(self, message: str) -> None:
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        line = f"{datetime.now(UTC).isoformat(timespec='seconds')} {message}"
        with self._log_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
        print(line, flush=True)

    def call(self, kind: str, params: dict, label: str, *, retry: bool = True) -> dict:
        self.requests[kind] += 1
        try:
            payload = _request_json(self._session, _URL + kind, {"key": self._key, **params})
        except YouTubeError as error:
            self.log(f"{kind} {label} status={error.status_code} reason={error.reason}")
            self._sleep(self._pause)
            if error.reason in _FATAL_REASONS or error.status_code in (401, 429):
                raise QuotaStop(error.reason, error.status_code) from None
            if retry and error.status_code is None:
                return self.call(kind, params, f"{label} retry=1", retry=False)
            raise
        items = payload.get("items")
        self.log(
            f"{kind} {label} status=200 results={len(items) if isinstance(items, list) else 0}"
        )
        self._sleep(self._pause)
        return payload


def _load(path: Path) -> dict | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("source") != SOURCE:
        raise SourceError(f"YouTube forecasts: 수집기 형식이 아닌 파일입니다: {path.name}")
    return payload


def _save(path: Path, body: dict) -> dict:
    payload = {
        "source": SOURCE,
        "collected_at": datetime.now(UTC).isoformat(),
        "delete_or_refresh_by": DELETE_BY,
        **body,
    }
    _atomic_json(path, payload)
    return payload


# -- stage 1: search -------------------------------------------------------------------------


def _search_path(root: Path, qi: int, half: str) -> Path:
    return root / "search" / f"q{qi}_{half}.json"


def collect_search(client: Client, root: Path) -> None:
    for qi, query in enumerate(QUERIES):
        for half, begin, end in halves():
            path = _search_path(root, qi, half)
            if _load(path) is not None:
                continue
            payload = client.call(
                "search",
                {
                    "q": query,
                    "part": "snippet",
                    "type": "video",
                    "order": "relevance",
                    "regionCode": "KR",
                    "relevanceLanguage": "ko",
                    "publishedAfter": _utc(begin),
                    "publishedBefore": _utc(end),
                    "maxResults": PER_PAGE,
                    "fields": "pageInfo(totalResults),"
                    "items(id(videoId),snippet(publishedAt,channelId,channelTitle,title))",
                },
                f"q={qi} half={half}",
            )
            rows = []
            for item in payload.get("items", []):
                snippet = item.get("snippet", {})
                vid = item.get("id", {}).get("videoId")
                if not vid or "publishedAt" not in snippet:
                    continue
                published = _parse(snippet["publishedAt"])
                if begin <= published < end:
                    rows.append(
                        {
                            "video_id": vid,
                            "published_at": published.astimezone(UTC).isoformat(),
                            "channel_id": snippet.get("channelId", ""),
                            "channel_title": snippet.get("channelTitle", ""),
                            "title": snippet.get("title", ""),
                        }
                    )
            _save(path, {"query": query, "query_index": qi, "half": half,
                         "returned": len(payload.get("items", [])), "rows": rows})  # fmt: skip


def search_videos(root: Path) -> tuple[list[dict], dict]:
    seen, out, stats = set(), [], Counter()
    for qi in range(len(QUERIES)):
        for half, _, _ in halves():
            page = _load(_search_path(root, qi, half))
            if page is None:
                stats["missing_pages"] += 1
                continue
            for row in page["rows"]:
                stats["returned_in_window"] += 1
                if is_news_publisher(row["channel_title"]):
                    stats["news_excluded"] += 1
                    continue
                if row["video_id"] in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(row["video_id"])
                out.append(row)
    return out, dict(stats)


# -- stage 2/3: details ----------------------------------------------------------------------


def collect_details(client: Client, root: Path, ids: list[str], prefix: str) -> None:
    for start in range(0, len(ids), PER_PAGE):
        batch = ids[start : start + PER_PAGE]
        path = root / "videos" / f"{prefix}_{start // PER_PAGE:04d}.json"
        saved = _load(path)
        if saved is not None and saved["ids"] == batch:
            continue
        payload = client.call(
            "videos",
            {
                "part": "snippet",
                "id": ",".join(batch),
                "maxResults": PER_PAGE,
                "fields": "items(id,snippet(publishedAt,channelId,channelTitle,title,description,tags))",
            },
            f"{prefix} batch={start // PER_PAGE} ids={len(batch)}",
        )
        items = []
        for item in payload.get("items", []):
            snippet = item.get("snippet", {})
            if item.get("id") in batch:
                items.append(
                    {
                        "video_id": item["id"],
                        "published_at": snippet.get("publishedAt"),
                        "channel_id": snippet.get("channelId", ""),
                        "channel_title": snippet.get("channelTitle", ""),
                        "title": snippet.get("title", ""),
                        "description": snippet.get("description", ""),
                        "tags": snippet.get("tags", []),
                    }
                )
        _save(path, {"ids": batch, "items": items})


def load_details(root: Path) -> dict[str, dict]:
    out = {}
    for path in sorted((Path(root) / "videos").glob("*.json")):
        for item in _load(path)["items"]:
            out[item["video_id"]] = item
    return out


def select_channels(search_rows: list[dict], details: dict[str, dict]) -> list[dict]:
    """§17.1 stage 3 rule: >= 3 candidate titles in >= 2 half-years; top 40."""
    per = {}
    for row in search_rows:
        item = details.get(row["video_id"], row)
        title = item.get("title", row["title"])
        entry = per.setdefault(row["channel_id"], {"channel_id": row["channel_id"],
                                                   "videos": 0, "candidates": 0, "halves": set()})  # fmt: skip
        entry["videos"] += 1
        if is_candidate(title):
            entry["candidates"] += 1
            entry["halves"].add(half_of(_parse(row["published_at"])))
    eligible = [
        e
        for e in per.values()
        if e["candidates"] >= MIN_CANDIDATES and len(e["halves"]) >= MIN_HALVES
    ]
    eligible.sort(key=lambda e: (-e["candidates"], -e["videos"], e["channel_id"]))
    return [{**e, "halves": sorted(e["halves"])} for e in eligible[:MAX_CHANNELS]]


def collect_uploads(client: Client, root: Path, channel_ids: list[str]) -> None:
    path = root / "channels.json"
    saved = _load(path)
    if saved is None or saved["ids"] != channel_ids:
        playlists = {}
        for start in range(0, len(channel_ids), PER_PAGE):
            batch = channel_ids[start : start + PER_PAGE]
            payload = client.call(
                "channels",
                {
                    "part": "contentDetails",
                    "id": ",".join(batch),
                    "maxResults": PER_PAGE,
                    "fields": "items(id,contentDetails(relatedPlaylists(uploads)))",
                },  # fmt: skip
                f"channels ids={len(batch)}",
            )
            for item in payload.get("items", []):
                uploads = item.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
                if uploads:
                    playlists[item["id"]] = uploads
        saved = _save(path, {"ids": channel_ids, "uploads": playlists})
    for cid in channel_ids:
        playlist = saved["uploads"].get(cid)
        if not playlist:
            continue
        token, page = None, 1
        while page <= MAX_UPLOAD_PAGES:
            ppath = root / "uploads" / f"{cid}_p{page:02d}.json"
            existing = _load(ppath)
            if existing is None:
                params = {
                    "part": "contentDetails",
                    "playlistId": playlist,
                    "maxResults": PER_PAGE,
                    "fields": "nextPageToken,items(contentDetails(videoId,videoPublishedAt))",
                }
                if token:
                    params["pageToken"] = token
                payload = client.call("playlistItems", params, f"uploads ch={cid[-4:]} page={page}")
                rows = [
                    {
                        "video_id": i["contentDetails"]["videoId"],
                        "published_at": i["contentDetails"].get("videoPublishedAt"),
                    }  # fmt: skip
                    for i in payload.get("items", [])
                    if i.get("contentDetails", {}).get("videoId")
                ]
                existing = _save(ppath, {"channel_id": cid, "page": page, "rows": rows,
                                         "next_page_token": payload.get("nextPageToken")})  # fmt: skip
            dates = [_parse(r["published_at"]) for r in existing["rows"] if r.get("published_at")]
            token = existing["next_page_token"]
            if not token or (dates and min(dates) < WINDOW_START):
                break
            page += 1


def upload_ids(root: Path) -> list[str]:
    ids = []
    for path in sorted((Path(root) / "uploads").glob("*.json")):
        for row in _load(path)["rows"]:
            if row.get("published_at") and WINDOW_START <= _parse(row["published_at"]) < WINDOW_END:
                ids.append(row["video_id"])
    return list(dict.fromkeys(ids))


# -- orchestration ---------------------------------------------------------------------------


def write_manifest(root: Path, client: Client | None = None, stop: QuotaStop | None = None) -> dict:
    root = Path(root)
    rows, stats = search_videos(root)
    details = load_details(root)
    channels = _load(root / "channels.json")
    uploads = upload_ids(root) if channels else []
    corpus = {r["video_id"] for r in rows} | set(uploads)
    have = [details[v] for v in corpus if v in details]
    in_window = [d for d in have if d.get("published_at")
                 and WINDOW_START <= _parse(d["published_at"]) < WINDOW_END]  # fmt: skip
    manifest = {
        "source": SOURCE,
        "method": METHOD,
        "queries": list(QUERIES),
        "halves": f"{FIRST_YEAR}H1..{LAST_YEAR}H2",
        "search": {
            "pages_expected": len(QUERIES) * len(halves()),
            **stats,
            "videos_unique": len(rows),
        },  # fmt: skip
        "channels_selected": len(channels["ids"]) if channels else 0,
        "upload_videos_in_window": len(uploads),
        "corpus_videos": len(corpus),
        "details_found": len(have),
        "details_in_window": len(in_window),
        "title_candidates": sum(is_candidate(d["title"]) for d in in_window),
        "complete": bool(channels)
        and len(have) == len(corpus)
        and stats.get("missing_pages", 0) == 0,
        "delete_or_refresh_by": DELETE_BY,
        "written_at": datetime.now(UTC).isoformat(),
    }
    if client is not None:
        manifest["requests_this_run"] = dict(client.requests)
        manifest["quota_units_this_run"] = client.units
    if stop is not None:
        manifest["stopped"] = {"reason": stop.reason, "http_status": stop.status_code}
    _atomic_json(root / "manifest.json", manifest)
    return manifest


def collect(api_key: str, *, root: Path = DEFAULT_DIR, session=None, sleep=time.sleep,
            log_path: Path = LOG) -> dict:  # fmt: skip
    root = Path(root)
    client = Client(api_key, session=session, sleep=sleep, log_path=log_path)
    client.log(f"run start root={root}")
    try:
        collect_search(client, root)
        rows, _ = search_videos(root)
        collect_details(client, root, [r["video_id"] for r in rows], "search")
        chosen = select_channels(rows, load_details(root))
        _atomic_json(root / "channels_selected.json",
                     {"source": SOURCE, "rule": "§17.1", "channels": chosen})  # fmt: skip
        collect_uploads(client, root, [c["channel_id"] for c in chosen])
        known = load_details(root)
        collect_details(client, root, [v for v in upload_ids(root) if v not in known], "uploads")
    except QuotaStop as stop:
        manifest = write_manifest(root, client, stop)
        client.log(f"run stopped reason={stop.reason} units={client.units}")
        return manifest
    manifest = write_manifest(root, client)
    client.log(f"run end units={client.units} corpus={manifest['corpus_videos']} "
               f"candidates={manifest['title_candidates']} complete={manifest['complete']}")  # fmt: skip
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.youtube_forecasts")
    parser.add_argument("command", choices=["collect", "status"])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    args = parser.parse_args(argv)
    if args.command == "status":
        manifest = write_manifest(args.dir)
    else:
        from housing_workbench.sources import load_credentials

        load_credentials()
        manifest = collect(os.environ.get("YOUTUBE_API_KEY", ""), root=args.dir)
    keys = ("search", "channels_selected", "corpus_videos", "details_in_window",
            "title_candidates", "complete", "stopped")  # fmt: skip
    print(json.dumps({k: manifest.get(k) for k in keys}, ensure_ascii=False))
    return 0 if manifest["complete"] else 2


if __name__ == "__main__":
    sys.exit(main())
