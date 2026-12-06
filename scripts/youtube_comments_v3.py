"""Study v2 §10.2 expanded sample: ALL public comments (threads + replies), official API only.

    python scripts/youtube_comments_v3.py estimate     # videos.list statistics -> call estimate
    python scripts/youtube_comments_v3.py collect      # resumable; sleeps through quota resets
    python scripts/youtube_comments_v3.py status       # print progress.json (no request)
    python scripts/youtube_comments_v3.py consolidate  # per-video JSONL -> comments.parquet

For each of the 7,549 videos of ``data/raw/youtube-study-v3`` (youtube_expand selection),
``commentThreads.list`` (part=snippet,replies, maxResults=100, textFormat=plainText, all
pages); then ``comments.list`` (parentId, maxResults=100, all pages) for threads whose
totalReplyCount exceeds the replies included. Every request costs 1 quota unit and is
followed by a 1-second pause. Videos are visited in a seed-42 shuffled order so that a
partial run still covers all months evenly.

Kept (git-ignored ``data/raw/youtube-study-v3/comments``): video_id, comment_id, parent_id,
published_at, updated_at, like_count, text. Author names, channel ids and profile images are
excluded at request time (``fields``) and never written. One JSONL file per finished video
plus an append-only ledger make the run resumable.

Errors: commentsDisabled / videoNotFound -> recorded, skipped; quotaExceeded -> sleep until
00:05 Pacific (17:05 KST in winter) and resume; 5xx / transport -> exponential backoff; any
other 401/403/429 -> stop and report. The key is a request parameter only; never logged.
No scraping, no proxies, no unofficial tools, no LLM.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import signal
import sys
import tempfile
import time
from collections import deque
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

SOURCE = "scripts.youtube_comments_v3.v1"
VIDEO_ROOT = Path("data/raw/youtube-study-v3")
OUT = VIDEO_ROOT / "comments"
DELETE_BY = "2026-12-27T00:00:00+09:00"
STOP_BY = "2026-12-24T00:00:00+09:00"
PAUSE_SECONDS = 1.0
SEED = 42
KST = ZoneInfo("Asia/Seoul")
PACIFIC = ZoneInfo("America/Los_Angeles")
RESET_GRACE = timedelta(minutes=5)
REQUOTA_WAIT = timedelta(minutes=30)
MAX_REQUOTA = 6
MAX_RETRIES = 8
BACKOFF_BASE = 30.0
MAX_CONSECUTIVE_ERRORS = 25
URLS = {
    "videos": "https://www.googleapis.com/youtube/v3/videos",
    "commentThreads": "https://www.googleapis.com/youtube/v3/commentThreads",
    "comments": "https://www.googleapis.com/youtube/v3/comments",
}
_COMMENT = "id,snippet(parentId,textDisplay,likeCount,publishedAt,updatedAt)"
THREAD_FIELDS = (
    "nextPageToken,items(id,snippet(totalReplyCount,topLevelComment("
    "id,snippet(textDisplay,likeCount,publishedAt,updatedAt))),replies(comments(" + _COMMENT + ")))"
)
REPLY_FIELDS = "nextPageToken,items(" + _COMMENT + ")"
COLUMNS = [
    "video_id",
    "comment_id",
    "parent_id",
    "published_at",
    "updated_at",
    "like_count",
    "text",
]
QUOTA_REASONS = {"quotaExceeded", "dailyLimitExceeded"}
SKIP_REASONS = {"commentsDisabled", "videoNotFound"}
TRANSIENT_REASONS = {"backendError", "internalError", "transport", "non_json"}


class ApiError(Exception):
    """Sanitized API failure: HTTP status and the first error reason, never the URL."""

    def __init__(self, status: int | None, reason: str) -> None:
        self.status, self.reason = status, reason
        super().__init__(f"status={status} reason={reason}")


class Stop(Exception):
    """Stop the run and report (blocking error, deadline, signal)."""


def _get(session, url: str, params: dict) -> dict:
    try:
        response = session.get(url, timeout=60, params=params)
    except Exception:
        raise ApiError(None, "transport") from None
    status = getattr(response, "status_code", None)
    try:
        payload = response.json()
    except Exception:
        raise ApiError(status, "non_json") from None
    if status != 200 or not isinstance(payload, dict) or "error" in payload:
        try:
            reason = payload["error"]["errors"][0]["reason"]
        except (KeyError, IndexError, TypeError):
            reason = "unknown"
        if not isinstance(reason, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", reason):
            reason = "unknown"
        raise ApiError(status, reason)
    return payload


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def atomic_json(path: Path, payload: dict) -> None:
    atomic_write(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def next_reset(now: datetime) -> datetime:
    """The next Pacific midnight + 5 minutes strictly after ``now`` (aware datetime)."""
    local = now.astimezone(PACIFIC)
    day = local.date()
    for offset in (0, 1, 2):
        d = day + timedelta(days=offset)
        candidate = datetime(d.year, d.month, d.day, tzinfo=PACIFIC) + RESET_GRACE
        if candidate > now:
            return candidate
    raise AssertionError("unreachable")


def pacific_day(now: datetime) -> str:
    return now.astimezone(PACIFIC).date().isoformat()


def kst(moment: datetime | None) -> str | None:
    return None if moment is None else moment.astimezone(KST).isoformat(timespec="seconds")


def video_ids(root: Path = VIDEO_ROOT) -> list[str]:
    """The §10.2 expanded sample in manifest (month) order, from the saved detail batches."""
    ids = []
    for path in sorted((root / "videos").glob("batch_*.json")):
        ids += json.loads(path.read_text(encoding="utf-8"))["ids"]
    if len(ids) != len(set(ids)):
        raise Stop("duplicate video ids in detail batches")
    return ids


def visit_order(ids: list[str], seed: int = SEED) -> list[str]:
    order = list(ids)
    random.Random(seed).shuffle(order)
    return order


class Client:
    """Official-API client: 1 s pause after every request, quota sleeps, 5xx backoff."""

    def __init__(self, api_key: str, out: Path, *, session=None, sleep=time.sleep,
                 now=lambda: datetime.now(UTC), pause: float = PAUSE_SECONDS,
                 stop_by: datetime | None = None, on_state=None) -> None:  # fmt: skip
        if not isinstance(api_key, str) or not api_key.strip():
            raise Stop("YOUTUBE_API_KEY missing")
        self._key = api_key.strip()
        self._session = session if session is not None else requests.Session()
        self._sleep, self._now, self._pause = sleep, now, pause
        self.stop_by = stop_by
        self.on_state = on_state or (lambda **_: None)
        self.calls = 0
        self.units_today, self.day = 0, pacific_day(now())
        self.recent: deque[float] = deque()
        self._quota_woke, self._ok_since_wake, self._requota = False, True, 0
        state = out / "progress.json"
        if state.exists():
            saved = json.loads(state.read_text(encoding="utf-8"))
            if saved.get("pacific_day") == self.day:
                self.units_today = int(saved.get("units_today", 0))

    def log(self, message: str) -> None:
        print(f"{self._now().isoformat(timespec='seconds')} {message}", flush=True)

    def _count(self) -> None:
        now = self._now()
        if pacific_day(now) != self.day:
            self.day, self.units_today = pacific_day(now), 0
        self.calls += 1
        self.units_today += 1
        stamp = now.timestamp()
        self.recent.append(stamp)
        while self.recent and self.recent[0] < stamp - 3600:
            self.recent.popleft()

    def nap_until(self, target: datetime, state: str) -> None:
        if self.stop_by is not None and target >= self.stop_by:
            raise Stop(f"next resume {kst(target)} is past the stop-by deadline")
        self.log(f"{state}: sleeping until {kst(target)} KST")
        self.on_state(state=state, next_resume=target)
        while (remaining := (target - self._now()).total_seconds()) > 0:
            self._sleep(min(60.0, remaining))  # wall-clock check survives system sleep
        self.on_state(state="running", next_resume=None)

    def call(self, endpoint: str, params: dict, label: str) -> dict:
        attempt = 0
        while True:
            if self.stop_by is not None and self._now() >= self.stop_by:
                raise Stop("stop-by deadline reached")
            self._count()
            try:
                payload = _get(self._session, URLS[endpoint], {"key": self._key, **params})
            except ApiError as error:
                self.log(f"{endpoint} {label} status={error.status} reason={error.reason}")
                self._sleep(self._pause)
                if error.reason in QUOTA_REASONS:
                    if self._quota_woke and not self._ok_since_wake and self._requota < MAX_REQUOTA:
                        self._requota += 1
                        target = self._now() + REQUOTA_WAIT
                    else:
                        self._requota = 0
                        target = next_reset(self._now())
                    self._quota_woke, self._ok_since_wake = True, False
                    self.nap_until(target, "quota_sleep")
                    continue
                transient = error.status is None or error.status >= 500
                if transient or error.reason in TRANSIENT_REASONS and error.status != 403:
                    attempt += 1
                    if attempt > MAX_RETRIES:
                        raise Stop(f"{endpoint} {label}: {attempt - 1} retries failed "
                                   f"(status={error.status} reason={error.reason})") from None  # fmt: skip
                    wait = min(BACKOFF_BASE * 2 ** (attempt - 1), 1800.0)
                    self.nap_until(self._now() + timedelta(seconds=wait), "backoff")
                    continue
                raise
            self._ok_since_wake = True
            self._sleep(self._pause)
            return payload


def _row(video_id: str, comment: dict, parent_id: str | None) -> dict:
    snippet = comment["snippet"]
    comment_id = comment["id"]
    if not isinstance(comment_id, str) or not comment_id:
        raise ValueError("comment id")
    like = snippet.get("likeCount", 0)
    return {
        "video_id": video_id,
        "comment_id": comment_id,
        "parent_id": parent_id,
        "published_at": snippet.get("publishedAt"),
        "updated_at": snippet.get("updatedAt", snippet.get("publishedAt")),
        "like_count": int(like) if isinstance(like, int | str) and str(like).isdigit() else None,
        "text": snippet.get("textDisplay", ""),
    }


def _replies(client: Client, video_id: str, thread_id: str, rows: dict) -> int:
    """All replies of one thread via comments.list; returns calls made (404 -> thread gone)."""
    token, calls, restarted = None, 0, False
    while True:
        params = {"part": "snippet", "parentId": thread_id, "maxResults": 100,
                  "textFormat": "plainText", "fields": REPLY_FIELDS}  # fmt: skip
        if token:
            params["pageToken"] = token
        calls += 1
        try:
            payload = client.call("comments", params, f"video={video_id} parent={thread_id}")
        except ApiError as error:
            if error.status == 404:
                return calls
            if error.status == 400 and token and not restarted:
                token, restarted = None, True
                continue
            raise
        for item in payload.get("items") or []:
            parent = item.get("snippet", {}).get("parentId") or thread_id
            row = _row(video_id, item, parent)
            rows[row["comment_id"]] = row
        token = payload.get("nextPageToken")
        if not token:
            return calls


def collect_video(client: Client, video_id: str) -> tuple[list[dict], dict]:
    """All threads and replies of one video -> (rows, ledger info)."""
    rows: dict[str, dict] = {}
    pending: list[str] = []
    token, page, calls, restarted, threads = None, 0, 0, False, 0
    while True:
        params = {"part": "snippet,replies", "videoId": video_id, "maxResults": 100,
                  "textFormat": "plainText", "fields": THREAD_FIELDS}  # fmt: skip
        if token:
            params["pageToken"] = token
        calls += 1
        try:
            payload = client.call("commentThreads", params, f"video={video_id} page={page}")
        except ApiError as error:
            if error.reason in SKIP_REASONS or (error.status == 404 and page == 0):
                return [], {"status": error.reason, "http_status": error.status, "calls": calls}
            if error.status == 400 and token and not restarted:  # stale page token after a sleep
                client.log(f"commentThreads video={video_id} stale token; restarting video")
                rows.clear()
                pending.clear()
                token, page, restarted, threads = None, 0, True, 0
                continue
            if error.status in (401, 403, 429):
                raise Stop(f"commentThreads video={video_id}: status={error.status} "
                           f"reason={error.reason}") from None  # fmt: skip
            return [], {"status": f"error:{error.reason}", "http_status": error.status,
                        "calls": calls}  # fmt: skip
        for item in payload.get("items") or []:
            thread_id = item["id"]
            snippet = item.get("snippet", {})
            top = _row(video_id, snippet["topLevelComment"], None)
            rows[top["comment_id"]] = top
            threads += 1
            included = (item.get("replies") or {}).get("comments") or []
            for reply in included:
                parent = reply.get("snippet", {}).get("parentId") or thread_id
                row = _row(video_id, reply, parent)
                rows[row["comment_id"]] = row
            if int(snippet.get("totalReplyCount") or 0) > len(included):
                pending.append(thread_id)
        token = payload.get("nextPageToken")
        page += 1
        if not token:
            break
    failed = 0
    for thread_id in pending:
        try:
            calls += _replies(client, video_id, thread_id, rows)
        except ApiError as error:
            if error.status in (401, 403, 429):
                raise Stop(f"comments parent={thread_id}: status={error.status} "
                           f"reason={error.reason}") from None  # fmt: skip
            failed += 1  # e.g. an unexpected 400 on one thread: keep the video, count it
            calls += 1
    out = list(rows.values())
    info = {
        "status": "ok",
        "calls": calls,
        "threads": threads,
        "reply_threads_fetched": len(pending) - failed,
        "reply_threads_failed": failed,
        "comments": len(out),
        "top_level": sum(r["parent_id"] is None for r in out),
    }
    return out, info


def read_ledger(out: Path) -> dict[str, dict]:
    path = out / "ledger.jsonl"
    done = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue  # a torn last line from a kill; that video is redone
                done[entry["video_id"]] = entry
    return done


def append_ledger(out: Path, entry: dict) -> None:
    with (out / "ledger.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def save_video(out: Path, video_id: str, rows: list[dict]) -> None:
    rows = sorted(rows, key=lambda r: (r["parent_id"] or r["comment_id"], r["parent_id"] is not None,
                                       r["published_at"] or "", r["comment_id"]))  # fmt: skip
    text = "".join(json.dumps({k: r[k] for k in COLUMNS}, ensure_ascii=False) + "\n" for r in rows)
    atomic_write(out / "videos" / f"{video_id}.jsonl", text)


def fetch_stats(client: Client, ids: list[str], out: Path) -> dict[str, int | None]:
    path = out / "video_stats.json"
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved.get("ids") == ids:
            return saved["comment_count"]
    counts: dict[str, int | None] = {}
    for index in range(0, len(ids), 50):
        batch = ids[index : index + 50]
        payload = client.call(
            "videos",
            {
                "part": "statistics",
                "id": ",".join(batch),
                "maxResults": 50,
                "fields": "items(id,statistics(commentCount))",
            },  # fmt: skip
            f"stats batch={index // 50}",
        )
        found = {item["id"]: item.get("statistics", {}).get("commentCount")
                 for item in payload.get("items") or []}  # fmt: skip
        for vid in batch:
            value = found.get(vid)
            counts[vid] = int(value) if isinstance(value, str) and value.isdigit() else None
        missing = sum(vid not in found for vid in batch)
        client.log(f"videos stats batch={index // 50} returned={len(found)} missing={missing}")
    atomic_json(path, {"source": SOURCE, "collected_at": datetime.now(UTC).isoformat(),
                       "delete_or_refresh_by": DELETE_BY, "ids": ids,
                       "comment_count": counts})  # fmt: skip
    return counts


def estimate(counts: dict[str, int | None], reply_share: float = 0.3,
             long_thread_share: float = 0.03) -> dict:  # fmt: skip
    """Call estimate from commentCount (which includes replies).

    lower: one commentThreads page per 100 comments (as if all were top-level), >= 1 per video.
    central: top-level = (1 - reply_share) * count, plus one comments.list call for an assumed
    ``long_thread_share`` of threads having more replies than the ≤5 included.
    """
    values = list(counts.values())
    known = [v for v in values if v is not None]
    lower = sum(max(1, math.ceil((v or 0) / 100)) for v in values)
    central = 0
    for v in values:
        top = (v or 0) * (1 - reply_share)
        central += max(1, math.ceil(top / 100)) + math.ceil(top * long_thread_share)
    return {
        "videos": len(values),
        "comment_count_hidden_or_missing": len(values) - len(known),
        "videos_zero_comments": sum(v == 0 for v in known),
        "total_comment_count": sum(known),
        "max_comment_count": max(known) if known else 0,
        "median_comment_count": sorted(known)[len(known) // 2] if known else 0,
        "calls_lower": lower,
        "calls_central": central,
        "assumptions": {"reply_share": reply_share, "long_thread_share": long_thread_share},
        "days_lower": round(lower / 10_000, 2),
        "days_central": round(central / 10_000, 2),
    }


class Progress:
    def __init__(self, out: Path, total: int, client: Client, now) -> None:
        self.out, self.total, self.client, self._now = out, total, client, now
        self.state, self.next_resume, self.current, self.reason = "running", None, None, None
        self.started = now()

    def update(self, *, state: str | None = None, next_resume=..., reason=None) -> None:
        if state is not None:
            self.state = state
        if next_resume is not ...:
            self.next_resume = next_resume
        if reason is not None:
            self.reason = reason
        ledger = read_ledger(self.out)
        by_status: dict[str, int] = {}
        for entry in ledger.values():
            by_status[entry["status"]] = by_status.get(entry["status"], 0) + 1
        ok = [e for e in ledger.values() if e["status"] == "ok"]
        atomic_json(self.out / "progress.json", {
            "source": SOURCE,
            "state": self.state,
            "stop_reason": self.reason,
            "videos_done": len(ledger),
            "videos_total": self.total,
            "by_status": by_status,
            "comments_saved": sum(e.get("comments", 0) for e in ok),
            "calls_total_all_runs": sum(e.get("calls", 0) for e in ledger.values()),
            "calls_this_run": self.client.calls,
            "calls_last_hour": len(self.client.recent),
            "units_today": self.client.units_today,
            "pacific_day": self.client.day,
            "daily_quota": 10_000,
            "next_resume_kst": kst(self.next_resume),
            "current_video": self.current,
            "run_started_kst": kst(self.started),
            "updated_kst": kst(self._now()),
            "stop_by_kst": kst(self.client.stop_by),
            "delete_or_refresh_by": DELETE_BY,
        })  # fmt: skip


def consolidate(out: Path) -> Path | None:
    import pandas as pd

    ledger = read_ledger(out)
    frames = []
    for vid, entry in ledger.items():
        path = out / "videos" / f"{vid}.jsonl"
        if entry["status"] == "ok" and path.exists() and path.stat().st_size:
            frames.append(pd.read_json(path, lines=True, dtype={"comment_id": str,
                                                                "parent_id": str}))  # fmt: skip
    if not frames:
        return None
    frame = pd.concat(frames, ignore_index=True)[COLUMNS]
    frame["like_count"] = frame["like_count"].astype("Int64")
    target = out / "comments.parquet"
    frame.to_parquet(target, index=False)
    return target


def collect(api_key: str, *, out: Path = OUT, root: Path = VIDEO_ROOT, session=None,
            sleep=time.sleep, now=lambda: datetime.now(UTC), pause: float = PAUSE_SECONDS,
            stop_by: datetime | None = None, ids: list[str] | None = None) -> dict:  # fmt: skip
    out.mkdir(parents=True, exist_ok=True)
    ids = ids if ids is not None else video_ids(root)
    progress_ref: list[Progress] = []
    client = Client(api_key, out, session=session, sleep=sleep, now=now, pause=pause,
                    stop_by=stop_by,
                    on_state=lambda **kw: progress_ref and progress_ref[0].update(**kw))  # fmt: skip
    progress = Progress(out, len(ids), client, now)
    progress_ref.append(progress)
    client.log(f"run start videos={len(ids)} out={out} stop_by={kst(stop_by)}")
    try:
        counts = fetch_stats(client, ids, out)
        client.log("estimate " + json.dumps(estimate(counts)))
        done = read_ledger(out)
        errors_in_row = 0
        for vid in visit_order(ids):
            if vid in done:
                continue
            progress.current = vid
            progress.update(state="running", next_resume=None)
            rows, info = collect_video(client, vid)
            if info["status"] == "ok":
                save_video(out, vid, rows)
            errors_in_row = errors_in_row + 1 if info["status"].startswith("error:") else 0
            if errors_in_row >= MAX_CONSECUTIVE_ERRORS:
                raise Stop(f"{errors_in_row} consecutive video errors (last {info['status']})")
            entry = {"video_id": vid, **info, "comment_count_stat": counts.get(vid),
                     "finished_at": now().isoformat(timespec="seconds")}  # fmt: skip
            append_ledger(out, entry)
            done[vid] = entry
            client.log(f"video {vid} done {json.dumps(info)} [{len(done)}/{len(ids)}]")
        progress.current = None
        target = consolidate(out)
        progress.update(state="finished", next_resume=None)
        client.log(f"run finished; parquet={target}")
    except Stop as stop:
        progress.update(state="stopped", next_resume=None, reason=str(stop))
        client.log(f"run STOPPED: {stop}")
        return {"state": "stopped", "reason": str(stop)}
    return {"state": "finished"}


def _sigterm(signum, frame):  # noqa: ARG001
    raise Stop(f"signal {signum}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python scripts/youtube_comments_v3.py")
    parser.add_argument("command", choices=["estimate", "collect", "status", "consolidate"])
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--stop-by", default=STOP_BY, help="aware ISO time; no request after it")
    args = parser.parse_args(argv)
    if args.command == "status":
        print((args.out / "progress.json").read_text(encoding="utf-8"))
        return 0
    if args.command == "consolidate":
        print(consolidate(args.out))
        return 0
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from housing_workbench.sources import load_credentials

    load_credentials()
    key = os.environ.get("YOUTUBE_API_KEY", "")
    stop_by = datetime.fromisoformat(args.stop_by)
    signal.signal(signal.SIGTERM, _sigterm)
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    if args.command == "estimate":
        args.out.mkdir(parents=True, exist_ok=True)
        client = Client(key, args.out, stop_by=stop_by)
        result = estimate(fetch_stats(client, video_ids(), args.out))
        result["calls_this_run"] = client.calls
        print(json.dumps(result, indent=2))
        return 0
    result = collect(key, out=args.out, stop_by=stop_by)
    return 0 if result["state"] == "finished" else 3


if __name__ == "__main__":
    sys.exit(main())
