"""Used again only for the §17.10 check sample (100 videos, 120 s pace). Was DISCONTINUED (§17.9, 2026-12-07): the IP was blocked after 26 videos; transcripts are not used
in any analysis and the fetched files were deleted. Kept only as the record of what was tried.

Study v2 §17.8: Korean transcripts of forecast-candidate videos via the UNOFFICIAL
``youtube-transcript-api`` (user decision 2026-12-07; this is outside the YouTube API Services
and against YouTube's Terms of Service — recorded as a limitation).

    uv run --with youtube-transcript-api python -m housing_workbench.youtube_transcripts search
    uv run --with youtube-transcript-api python -m housing_workbench.youtube_transcripts final

Safety rules (protocol §17.8): one video every ``DELAY`` seconds, no retries, no proxies, no
cookies or login; the first block (RequestBlocked / IpBlocked / HTTP 429) stops the run. Files are
git-ignored under ``data/raw/youtube-predictions-v1/transcripts`` and deleted by 2027-01-06.
Transcript text is never committed or published; only counts and aggregates are.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from housing_workbench import youtube_forecasts as yf

DELAY = 20.0
MAX_CONSECUTIVE_ERRORS = 5
LOG = Path("tmp/logs/youtube_transcripts.log")
LANGUAGES = ("ko",)
STOP_NAMES = {"RequestBlocked", "IpBlocked", "PoTokenRequired"}
NONE_NAMES = {"NoTranscriptFound", "TranscriptsDisabled", "VideoUnavailable", "VideoUnplayable", "AgeRestricted",
              "InvalidVideoId"}  # fmt: skip


def out_dir(root: Path) -> Path:
    return Path(root) / "transcripts"


def _log(message: str, log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    line = f"{datetime.now(UTC).isoformat(timespec='seconds')} {message}"
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    print(line, flush=True)


def default_fetcher():
    from youtube_transcript_api import YouTubeTranscriptApi

    api = YouTubeTranscriptApi()

    def fetch(video_id: str) -> dict:
        t = api.fetch(video_id, languages=list(LANGUAGES))
        return {"language": t.language_code, "is_generated": bool(t.is_generated),
                "segments": [{"start": round(s.start, 2), "text": s.text} for s in t.snippets]}  # fmt: skip

    return fetch


def _blocked(error: Exception) -> bool:
    name = type(error).__name__
    return (
        name in STOP_NAMES or "429" in str(error)[:500] or "Too Many Requests" in str(error)[:500]
    )


def fetch_all(ids: list[str], root: Path, *, fetcher=None, sleep=time.sleep, delay: float = DELAY,
              log_path: Path = LOG) -> dict:  # fmt: skip
    fetcher = fetcher or default_fetcher()
    folder = out_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    counts = {"ok": 0, "none": 0, "error": 0, "skipped": 0}
    errors_in_row = 0
    _log(f"start ids={len(ids)} delay={delay}s", log_path)
    for n, vid in enumerate(ids, 1):
        path = folder / f"{vid}.json"
        if path.exists():
            counts["skipped"] += 1
            continue
        record = {"source": yf.SOURCE + "+transcripts-unofficial", "video_id": vid,
                  "collected_at": datetime.now(UTC).isoformat(), "delete_or_refresh_by": yf.DELETE_BY}  # fmt: skip
        try:
            record.update(status="ok", **fetcher(vid))
            record["chars"] = sum(len(s["text"]) for s in record["segments"])
            counts["ok"] += 1
            errors_in_row = 0
        except Exception as error:  # noqa: BLE001 - classify every library error
            name = type(error).__name__
            if _blocked(error):
                _log(f"BLOCKED at {n}/{len(ids)} ({name}); stopping without retry", log_path)
                return {**counts, "stopped": name, "at": n}
            if name in NONE_NAMES:
                record.update(status="none", reason=name)
                counts["none"] += 1
                errors_in_row = 0
            else:
                record.update(status="error", reason=name)
                counts["error"] += 1
                errors_in_row += 1
        yf._atomic_json(path, record)
        if n % 25 == 0:
            _log(f"progress {n}/{len(ids)} {counts}", log_path)
        if errors_in_row >= MAX_CONSECUTIVE_ERRORS:
            _log(f"{errors_in_row} errors in a row; stopping", log_path)
            return {**counts, "stopped": "consecutive_errors", "at": n}
        sleep(delay)
    _log(f"done {counts}", log_path)
    return {**counts, "stopped": None}


def search_candidate_ids(root: Path) -> list[str]:
    rows, _ = yf.search_videos(root)
    details = yf.load_details(root)
    out = []
    for r in sorted(rows, key=lambda r: r["published_at"]):
        d = details.get(r["video_id"], r)
        if yf.is_candidate(d["title"]):
            out.append(r["video_id"])
    return out


def load_transcripts(root: Path) -> dict[str, dict]:
    out = {}
    for path in sorted(out_dir(root).glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        out[record["video_id"]] = record
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.youtube_transcripts")
    parser.add_argument("which", choices=["search", "final", "watch"])
    parser.add_argument("--dir", type=Path, default=yf.DEFAULT_DIR)
    parser.add_argument("--delay", type=float, default=DELAY)
    args = parser.parse_args(argv)
    if args.which == "watch":  # §17.10: the 100-video check sample, in sample order
        from housing_workbench import youtube_forecast_labels as yl

        ids = json.loads((yl.OUT / "watch_sample_private.json").read_text(encoding="utf-8"))[
            "video_ids"
        ]
    elif args.which == "search":
        ids = search_candidate_ids(args.dir)
    else:
        ids = yf.upload_ids(args.dir, candidates_only=True)
    print(json.dumps(fetch_all(ids, args.dir, delay=args.delay), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
