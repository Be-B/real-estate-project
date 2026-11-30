"""Private video descriptions (official API) and Korean transcripts (unofficial tool).

Transcripts come from youtube-transcript-api, which YouTube's terms do not permit
(team decision 2026-11-30). Files stay under the git-ignored raw directory.
"""

import argparse
import json
import re
import time
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path

import requests

from housing_workbench.sources import load_credentials
from housing_workbench.youtube import YouTubeError, _request_json

DEFAULT_DIR = Path("data/raw/youtube-study-v2")
_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_BLOCKED = ("RequestBlocked", "IpBlocked")


def video_ids(directory: Path) -> list[str]:
    """The study videos are those with a comments file (search/ holds extra rows)."""
    ids: set[str] = set()
    for path in sorted((directory / "comments").glob("*.json")):
        vid = json.loads(path.read_text(encoding="utf-8")).get("query", {}).get("video_id")
        if isinstance(vid, str) and _ID.fullmatch(vid):
            ids.add(vid)
    return sorted(ids)


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _deadline(directory: Path) -> str:
    return json.loads((directory / "manifest.json").read_text(encoding="utf-8"))[
        "delete_or_refresh_by"
    ]


def fetch_descriptions(directory: Path, api_key: str, *, session=None) -> dict:
    """Fetch descriptions in batches of 50; the key is only a request parameter."""
    if not api_key or not api_key.strip():
        raise YouTubeError("keyInvalid")
    client = session if session is not None else requests.Session()
    ids = video_ids(directory)
    deadline = _deadline(directory)
    fetched_at = datetime.now(UTC).isoformat()
    ok, unavailable = [], []
    for i in range(0, len(ids), 50):
        batch = ids[i : i + 50]
        payload = _request_json(
            client,
            "https://www.googleapis.com/youtube/v3/videos",
            {
                "key": api_key.strip(),
                "part": "snippet",
                "id": ",".join(batch),
                "maxResults": 50,
                "fields": "items(id,snippet(description,publishedAt))",
            },
        )
        found = set()
        for item in payload.get("items", []):
            vid = item["id"]
            found.add(vid)
            snippet = item.get("snippet", {})
            _write(
                directory / "descriptions" / f"{vid}.json",
                {
                    "video_id": vid,
                    "description": snippet.get("description", ""),
                    "published_at": snippet.get("publishedAt"),
                    "fetched_at": fetched_at,
                    "delete_or_refresh_by": deadline,
                },
            )
            ok.append(vid)
        unavailable += [v for v in batch if v not in found]
    return {"requested": len(ids), "ok": len(ok), "unavailable": sorted(unavailable)}


def _fetch_one(api, video_id: str, deadline: str) -> tuple[str, dict | None]:
    """Return (status, payload). Raises on rate-limit/IP block so the caller can stop."""
    from youtube_transcript_api import (
        NoTranscriptFound,
        TranscriptsDisabled,
        VideoUnavailable,
    )

    try:
        listing = api.list(video_id)
        try:
            transcript, kind = listing.find_manually_created_transcript(["ko"]), "manual"
        except NoTranscriptFound:
            transcript, kind = listing.find_generated_transcript(["ko"]), "generated"
        fetched = transcript.fetch()
    except NoTranscriptFound:
        return "no_korean", None
    except TranscriptsDisabled:
        return "disabled", None
    except VideoUnavailable:
        return "unavailable", None
    return "ok", {
        "video_id": video_id,
        "kind": kind,
        "language": fetched.language_code,
        "segments": [{"start": s.start, "duration": s.duration, "text": s.text} for s in fetched],
        "fetched_at": datetime.now(UTC).isoformat(),
        "delete_or_refresh_by": deadline,
    }


def fetch_transcripts(
    directory: Path, *, api=None, pause: float = 2.0, backoffs=(30, 120, 300), sleep=time.sleep
) -> dict:
    if api is None:
        from youtube_transcript_api import YouTubeTranscriptApi

        api = YouTubeTranscriptApi()
    deadline = _deadline(directory)
    statuses: dict[str, str] = {}
    stopped_on: str | None = None
    for video_id in video_ids(directory):
        target = directory / "transcripts" / f"{video_id}.json"
        if target.exists():
            statuses[video_id] = "ok"
            continue
        for attempt in range(len(backoffs) + 1):
            try:
                status, payload = _fetch_one(api, video_id, deadline)
                break
            except Exception as exc:
                name = type(exc).__name__
                if name in _BLOCKED:
                    if attempt < len(backoffs):
                        sleep(backoffs[attempt])
                        continue
                    stopped_on, status, payload = video_id, "blocked", None
                    break
                status, payload = "error", None
                statuses_error = name
                break
        if status == "blocked":
            break
        if payload is not None:
            _write(target, payload)
        statuses[video_id] = status
        if status == "error":
            statuses[video_id] = f"error:{statuses_error}"
        sleep(pause)
    return {"statuses": statuses, "stopped_on": stopped_on}


def write_content_manifest(directory: Path, description_result: dict, transcript_result: dict):
    tdir = directory / "transcripts"
    kinds = {"manual": 0, "generated": 0}
    chars = 0
    for path in sorted(tdir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        kinds[data["kind"]] += 1
        chars += sum(len(s["text"]) for s in data["segments"])
    statuses = dict(transcript_result["statuses"])
    for vid in video_ids(directory):
        statuses.setdefault(vid, "not_attempted")
    by_status: dict[str, int] = {}
    for status in statuses.values():
        key = "error" if status.startswith("error") else status
        by_status[key] = by_status.get(key, 0) + 1
    manifest = {
        "source": "housing_workbench.youtube_content.v1",
        "collected_at": datetime.now(UTC).isoformat(),
        "delete_or_refresh_by": _deadline(directory),
        "videos": description_result["requested"],
        "descriptions": {
            "ok": description_result["ok"],
            "unavailable": description_result["unavailable"],
        },
        "transcripts": {
            "ok": sum(kinds.values()),
            "by_kind": kinds,
            "by_status": by_status,
            "per_video_status": statuses,
            "stopped_on": transcript_result["stopped_on"],
            "total_characters": chars,
        },
        "tool_versions": {
            "youtube-transcript-api": metadata.version("youtube-transcript-api"),
            "requests": metadata.version("requests"),
        },
        "method_notes": [
            "descriptions: YouTube Data API videos.list (official)",
            "transcripts: youtube-transcript-api (unofficial; not permitted by YouTube ToS; "
            "team decision 2026-11-30); manual Korean preferred, else generated Korean; "
            "no translation",
            "private under git-ignored data/raw; delete by delete_or_refresh_by",
        ],
    }
    _write(directory / "content_manifest.json", manifest)
    return manifest


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="youtube_content")
    parser.add_argument("command", choices=["descriptions", "transcripts", "manifest"])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--pause", type=float, default=2.0, help="seconds between videos")
    parser.add_argument(
        "--stop-on-block", action="store_true", help="stop at the first block, no backoff retries"
    )
    args = parser.parse_args(argv)
    if args.command == "descriptions":
        import os

        load_credentials()
        result = fetch_descriptions(args.dir, os.environ.get("YOUTUBE_API_KEY", ""))
        _write(args.dir / "descriptions_result.json", result)
        print(f"descriptions ok={result['ok']} unavailable={len(result['unavailable'])}")
    elif args.command == "transcripts":
        result = fetch_transcripts(
            args.dir, pause=args.pause, backoffs=() if args.stop_on_block else (30, 120, 300)
        )
        _write(args.dir / "transcripts_result.json", result)
        print(f"transcripts statuses={len(result['statuses'])} stopped_on={result['stopped_on']}")
    else:
        write_content_manifest(
            args.dir,
            json.loads((args.dir / "descriptions_result.json").read_text(encoding="utf-8")),
            json.loads((args.dir / "transcripts_result.json").read_text(encoding="utf-8")),
        )
        print("content_manifest.json written")


if __name__ == "__main__":
    main()
