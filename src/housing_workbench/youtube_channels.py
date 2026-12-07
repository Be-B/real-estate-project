"""Study v2 §17.7: screen diverse real-estate YouTubers before any forecast label exists.

    python -m housing_workbench.youtube_channels collect   # pool -> info -> recent -> uploads
    python -m housing_workbench.youtube_channels review     # Excel for the user's review
    python -m housing_workbench.youtube_channels finalize --xlsx <reviewed.xlsx>

Official YouTube Data API v3 only (search.list type=channel, channels.list, playlistItems.list).
Everything is git-ignored under ``data/raw/youtube-predictions-v1/pool`` and deleted by
2027-01-06. The key is never printed, logged or written.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from housing_workbench import youtube_forecasts as yf
from housing_workbench.youtube import YouTubeError

POOL_QUERIES = ("부동산", "부동산 투자", "아파트 투자", "부동산 전망", "집값", "내집마련")
POOL_PAGES = 2
MIN_SUBSCRIBERS = 10_000
MIN_REALESTATE_SHARE = 0.5
MIN_CANDIDATES, MIN_YEARS = 10, 2
STRATUM_CAP = 15
REALESTATE_RE = re.compile(
    "부동산|아파트|집값|주택|분양|청약|재건축|재개발|전세|매매|임대|토지|상가|경매|입주|강남|서울|수도권|투자"
)
GUEST_RE = re.compile(
    r"대표|교수|박사|소장|센터장|위원|원장|작가|출연|[ㅣ|]\s*[가-힣]{2,4}\s*(\d+부)?\s*($|\[|\()"
)
BROKER_RE = re.compile("공인중개|중개사|부동산중개")
TYPES = ("1인 분석가", "인터뷰·토크", "중개사·실무자", "개인 투자자", "경제 일반", "기타·제외")
TIERS = (
    (10_000, 100_000, "1만–10만"),
    (100_000, 500_000, "10만–50만"),
    (500_000, 10**12, "50만 이상"),
)


def pool_dir(root: Path) -> Path:
    return Path(root) / "pool"


# -- A. pool -------------------------------------------------------------------------------


def discover(client: yf.Client, root: Path) -> None:
    for qi, query in enumerate(POOL_QUERIES):
        token = None
        for page in range(1, POOL_PAGES + 1):
            path = pool_dir(root) / "search" / f"q{qi}_p{page}.json"
            saved = yf._load(path)
            if saved is None:
                params = {"q": query, "part": "snippet", "type": "channel", "regionCode": "KR",
                          "relevanceLanguage": "ko", "maxResults": yf.PER_PAGE,
                          "fields": "nextPageToken,items(snippet(channelId,channelTitle))"}  # fmt: skip
                if token:
                    params["pageToken"] = token
                payload = client.call("search", params, f"channels q={qi} page={page}")
                rows = [{"channel_id": i["snippet"]["channelId"], "channel_title": i["snippet"].get("channelTitle", "")}
                        for i in payload.get("items", []) if i.get("snippet", {}).get("channelId")]  # fmt: skip
                saved = yf._save(path, {"query": query, "page": page, "rows": rows,
                                        "next_page_token": payload.get("nextPageToken")})  # fmt: skip
            token = saved["next_page_token"]
            if not token:
                break


def pool_ids(root: Path) -> list[str]:
    rows, _ = yf.search_videos(root)
    ids = [r["channel_id"] for r in rows]
    for path in sorted((pool_dir(root) / "search").glob("*.json")):
        ids += [
            r["channel_id"]
            for r in yf._load(path)["rows"]
            if not yf.is_news_publisher(r["channel_title"])
        ]
    return list(dict.fromkeys(ids))


# -- B. channel info and recent titles ---------------------------------------------------------


def fetch_info(client: yf.Client, root: Path, ids: list[str]) -> None:
    for start in range(0, len(ids), yf.PER_PAGE):
        batch = ids[start : start + yf.PER_PAGE]
        path = pool_dir(root) / "channels" / f"batch_{start // yf.PER_PAGE:04d}.json"
        saved = yf._load(path)
        if saved is not None and saved["ids"] == batch:
            continue
        payload = client.call(
            "channels",
            {"part": "snippet,statistics,contentDetails", "id": ",".join(batch), "maxResults": yf.PER_PAGE,
             "fields": "items(id,snippet(title,publishedAt,country),statistics(subscriberCount,"
                       "hiddenSubscriberCount,videoCount,viewCount),contentDetails(relatedPlaylists(uploads)))"},
            f"info batch={start // yf.PER_PAGE} ids={len(batch)}",
        )  # fmt: skip
        items = []
        for item in payload.get("items", []):
            st, sn = item.get("statistics", {}), item.get("snippet", {})
            items.append({
                "channel_id": item["id"], "title": sn.get("title", ""), "created": sn.get("publishedAt"),
                "country": sn.get("country"),
                "subscribers": None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0)),
                "videos": int(st.get("videoCount", 0)), "views": int(st.get("viewCount", 0)),
                "uploads": item.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads"),
            })  # fmt: skip
        yf._save(path, {"ids": batch, "items": items})


def load_info(root: Path) -> dict[str, dict]:
    out = {}
    for path in sorted((pool_dir(root) / "channels").glob("*.json")):
        for item in yf._load(path)["items"]:
            out[item["channel_id"]] = item
    return out


def _uploads_page(client: yf.Client, playlist: str, token: str | None, label: str) -> dict:
    params = {"part": "snippet,contentDetails", "playlistId": playlist, "maxResults": yf.PER_PAGE,
              "fields": "nextPageToken,items(snippet(title,description),contentDetails(videoId,videoPublishedAt))"}  # fmt: skip
    if token:
        params["pageToken"] = token
    try:
        payload = client.call("playlistItems", params, label)
    except YouTubeError as error:
        if error.status_code != 404:
            raise
        # The channel's uploads playlist is missing or hidden: record it as having no uploads.
        return {"rows": [], "next_page_token": None, "error": "playlist_not_found"}
    rows = [
        {"video_id": i["contentDetails"]["videoId"], "published_at": i["contentDetails"].get("videoPublishedAt"),
         "title": i.get("snippet", {}).get("title", ""), "description": i.get("snippet", {}).get("description", "")}
        for i in payload.get("items", []) if i.get("contentDetails", {}).get("videoId")
    ]  # fmt: skip
    return {"rows": rows, "next_page_token": payload.get("nextPageToken")}


def stage_one_ok(info: dict) -> bool:
    return (
        not yf.is_news_publisher(info["title"])
        and info["subscribers"] is not None
        and info["subscribers"] >= MIN_SUBSCRIBERS
        and bool(info["uploads"])
    )


def fetch_recent(client: yf.Client, root: Path, info: dict[str, dict]) -> None:
    for cid, item in info.items():
        if not stage_one_ok(item):
            continue
        path = pool_dir(root) / "recent" / f"{cid}.json"
        if yf._load(path) is None:
            yf._save(
                path,
                {
                    "channel_id": cid,
                    **_uploads_page(client, item["uploads"], None, f"recent ch={cid[-4:]}"),
                },
            )


def realestate_share(root: Path, cid: str) -> float | None:
    saved = yf._load(pool_dir(root) / "recent" / f"{cid}.json")
    if saved is None or not saved["rows"]:
        return None
    return sum(bool(REALESTATE_RE.search(r["title"])) for r in saved["rows"]) / len(saved["rows"])


def fetch_uploads(client: yf.Client, root: Path, info: dict[str, dict]) -> None:
    for cid, item in info.items():
        share = realestate_share(root, cid)
        if not stage_one_ok(item) or share is None or share < MIN_REALESTATE_SHARE:
            continue
        token = None
        for page in range(1, yf.MAX_UPLOAD_PAGES + 1):
            path = pool_dir(root) / "uploads" / f"{cid}_p{page:02d}.json"
            saved = yf._load(path)
            if saved is None:
                saved = yf._save(path, {"channel_id": cid, "page": page,
                                        **_uploads_page(client, item["uploads"], token, f"all ch={cid[-4:]} p={page}")})  # fmt: skip
            dates = [yf._parse(r["published_at"]) for r in saved["rows"] if r.get("published_at")]
            token = saved["next_page_token"]
            if not token or (dates and min(dates) < yf.WINDOW_START):
                break


def channel_uploads(root: Path, cid: str) -> list[dict]:
    rows = []
    for path in sorted((pool_dir(root) / "uploads").glob(f"{cid}_p*.json")):
        rows += [r for r in yf._load(path)["rows"]
                 if r.get("published_at") and yf.WINDOW_START <= yf._parse(r["published_at"]) < yf.WINDOW_END]  # fmt: skip
    return list({r["video_id"]: r for r in rows}.values())


# -- C/D. eligibility and suggested type ------------------------------------------------------


def tier(subscribers: int) -> str:
    return next(name for lo, hi, name in TIERS if lo <= subscribers < hi)


def suggest_type(info: dict, share: float, candidates: list[dict]) -> str:
    if BROKER_RE.search(info["title"]):
        return "중개사·실무자"
    guest = sum(bool(GUEST_RE.search(r["title"])) for r in candidates) / max(len(candidates), 1)
    if guest >= 0.3:
        return "인터뷰·토크"
    if share < 0.7:
        return "경제 일반"
    return "1인 분석가"


def screen(root: Path) -> dict:
    info = load_info(root)
    funnel = {"pool": len(pool_ids(root)), "info": len(info)}
    stage1 = {c: i for c, i in info.items() if not yf.is_news_publisher(i["title"])}
    funnel["not_news"] = len(stage1)
    stage2 = {
        c: i
        for c, i in stage1.items()
        if i["subscribers"] is not None and i["subscribers"] >= MIN_SUBSCRIBERS
    }
    funnel["subscribers_10k"] = len(stage2)
    shares = {c: realestate_share(root, c) for c in stage2}
    stage3 = {
        c: i
        for c, i in stage2.items()
        if shares[c] is not None and shares[c] >= MIN_REALESTATE_SHARE
    }
    funnel["realestate_50pct"] = len(stage3)
    eligible = []
    for cid, item in stage3.items():
        uploads = channel_uploads(root, cid)
        cands = [r for r in uploads if yf.is_candidate(r["title"])]
        years = sorted({yf._parse(r["published_at"]).astimezone(yf.SEOUL).year for r in cands})
        if len(cands) < MIN_CANDIDATES or len(years) < MIN_YEARS:
            continue
        rng = random.Random(f"{yf.SOURCE}:{cid}")
        eligible.append({
            "channel_id": cid, "title": item["title"], "subscribers": item["subscribers"], "videos": item["videos"],
            "created": (item["created"] or "")[:10], "realestate_share": round(shares[cid], 3),
            "uploads_2015_2025": len(uploads), "candidates": len(cands), "first_year": years[0],
            "last_year": years[-1], "years": len(years), "tier": tier(item["subscribers"]),
            "guest_share": round(sum(bool(GUEST_RE.search(r["title"])) for r in cands) / len(cands), 3),
            "suggested_type": suggest_type(item, shares[cid], cands),
            "examples": [r["title"] for r in rng.sample(cands, min(5, len(cands)))],
        })  # fmt: skip
    funnel["candidates_10_years_2"] = len(eligible)
    eligible.sort(key=lambda e: (-e["candidates"], e["channel_id"]))
    result = {"source": yf.SOURCE, "rule": "§17.7", "funnel": funnel, "eligible": eligible,
              "at": datetime.now(UTC).isoformat()}  # fmt: skip
    yf._atomic_json(pool_dir(root) / "screening.json", result)
    return result


# -- E. review workbook and finalize --------------------------------------------------------


def write_review(result: dict, path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    guide = wb.active
    guide.title = "안내"
    lines = [
        "유튜버 선별 검토 (계획서 §17.7 E단계)",
        "",
        "규칙(언론사 제외 → 구독자 1만 이상 → 최근 제목 50% 이상 부동산 → 2015–2025 예측 후보 10개·2개 연도 이상)을 통과한 채널입니다.",
        "아직 아무 예측도 채점하지 않았습니다. 누가 맞혔는지 모르는 상태에서 고르는 단계입니다.",
        "",
        "할 일: '채널목록' 시트에서 채널마다",
        "  1) '유형(확정)'을 고르세요. 제안 유형이 맞으면 그대로 두셔도 됩니다(비우면 제안 유형 사용).",
        "  2) '포함'을 O/X로 고르세요(비우면 O). 부동산 예측과 무관하면 X.",
        "  3) 필요하면 '메모'에 이유를 적어 주세요.",
        "유형: " + " / ".join(TYPES),
        "인터뷰·토크 = 여러 출연자가 나오는 채널(예측은 출연자별로도 채점).",
        "",
        "주의: YouTube API 정책상 이 파일(채널·제목 정보)은 2027-01-06까지 지워야 합니다. 외부 공유 금지.",
        "",
        "선별 단계별 채널 수: " + ", ".join(f"{k} {v}" for k, v in result["funnel"].items()),
    ]
    for i, line in enumerate(lines, 1):
        guide.cell(i, 1, line)
    guide.column_dimensions["A"].width = 120
    ws = wb.create_sheet("채널목록")
    headers = ["번호", "채널 이름", "링크", "구독자", "영상 수", "개설일", "부동산 제목 비율", "예측 후보 수(2015–2025)",
               "첫 연도", "마지막 연도", "출연자 표기 비율", "규모", "제안 유형", "제목 예시 1", "제목 예시 2", "제목 예시 3",
               "제목 예시 4", "제목 예시 5", "유형(확정)", "포함(O/X)", "메모", "channel_id"]  # fmt: skip
    ws.append(headers)
    for n, e in enumerate(result["eligible"], 1):
        ex = e["examples"] + [""] * (5 - len(e["examples"]))
        ws.append([n, e["title"], f"https://www.youtube.com/channel/{e['channel_id']}", e["subscribers"], e["videos"],
                   e["created"], e["realestate_share"], e["candidates"], e["first_year"], e["last_year"],
                   e["guest_share"], e["tier"], e["suggested_type"], *ex, "", "", "", e["channel_id"]])  # fmt: skip
    fill = PatternFill("solid", fgColor="FFF2CC")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    last = ws.max_row
    for col in ("S", "T", "U"):
        for row in range(2, last + 1):
            ws[f"{col}{row}"].fill = fill
    dv_type = DataValidation(type="list", formula1='"' + ",".join(TYPES) + '"', allow_blank=True)
    dv_inc = DataValidation(type="list", formula1='"O,X"', allow_blank=True)
    ws.add_data_validation(dv_type)
    ws.add_data_validation(dv_inc)
    dv_type.add(f"S2:S{last}")
    dv_inc.add(f"T2:T{last}")
    widths = {
        "B": 24,
        "C": 20,
        "M": 12,
        "N": 40,
        "O": 40,
        "P": 40,
        "Q": 40,
        "R": 40,
        "S": 14,
        "T": 9,
        "U": 24,
    }
    for col, width in widths.items():
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "C2"
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def finalize(root: Path, xlsx: Path | None = None) -> dict:
    """Apply the review (blank = suggested type, include O), then the stratum cap (§17.7 F)."""
    result = json.loads((pool_dir(root) / "screening.json").read_text(encoding="utf-8"))
    decisions = {}
    if xlsx is not None:
        from openpyxl import load_workbook

        ws = load_workbook(xlsx)["채널목록"]
        header = [c.value for c in ws[1]]
        col = {name: header.index(name) for name in ("유형(확정)", "포함(O/X)", "channel_id")}
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[col["channel_id"]]:
                decisions[row[col["channel_id"]]] = (row[col["유형(확정)"]], row[col["포함(O/X)"]])
    kept, removed = [], Counter()
    for e in result["eligible"]:
        chosen, include = decisions.get(e["channel_id"], (None, None))
        kind = chosen if chosen in TYPES else e["suggested_type"]
        if (include or "O").strip().upper() == "X" or kind == "기타·제외":
            removed["review"] += 1
            continue
        kept.append({**e, "type": kind, "type_changed": kind != e["suggested_type"]})
    final, per = [], Counter()
    for e in sorted(kept, key=lambda e: (-e["candidates"], e["channel_id"])):
        key = (e["type"], e["tier"])
        if per[key] >= STRATUM_CAP:
            removed["stratum_cap"] += 1
            continue
        per[key] += 1
        final.append(e)
    out = {"source": yf.SOURCE, "rule": "§17.7 E–F", "reviewed": xlsx is not None, "channels": final,
           "removed": dict(removed), "strata": {f"{t}|{s}": n for (t, s), n in per.items()},
           "type_changed": sum(e["type_changed"] for e in final), "at": datetime.now(UTC).isoformat()}  # fmt: skip
    yf._atomic_json(Path(root) / "channels_final.json", out)
    return out


def collect(api_key: str, *, root: Path = yf.DEFAULT_DIR, session=None, sleep=None,
            log_path: Path = Path("tmp/logs/youtube_channels.log"), pause: float | None = None) -> dict:  # fmt: skip
    kwargs = (
        {"session": session, "log_path": log_path}
        if session is not None
        else {"log_path": log_path}
    )
    if sleep is not None:
        kwargs["sleep"] = sleep
    if pause is not None:
        kwargs["pause"] = pause
    client = yf.Client(api_key, **kwargs)
    client.log(f"screen start root={root}")
    stopped = None
    try:
        discover(client, root)
        fetch_info(client, root, pool_ids(root))
        info = load_info(root)
        fetch_recent(client, root, info)
        fetch_uploads(client, root, info)
    except yf.QuotaStop as stop:
        stopped = {"reason": stop.reason, "http_status": stop.status_code}
        client.log(f"screen stopped reason={stop.reason} units={client.units}")
    result = screen(root)
    client.log(f"screen end units={client.units} funnel={result['funnel']}")
    return {"funnel": result["funnel"], "stopped": stopped, "units": client.units}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.youtube_channels")
    parser.add_argument("command", choices=["collect", "screen", "review", "finalize"])
    parser.add_argument("--dir", type=Path, default=yf.DEFAULT_DIR)
    parser.add_argument("--xlsx", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--pause", type=float, default=None)
    args = parser.parse_args(argv)
    if args.command == "collect":
        from housing_workbench.sources import load_credentials

        load_credentials()
        out = collect(os.environ.get("YOUTUBE_API_KEY", ""), root=args.dir, pause=args.pause)
    elif args.command == "screen":
        out = screen(args.dir)["funnel"]
    elif args.command == "review":
        target = args.out or Path("data/processed/youtube-predictions-v1/channel_review.xlsx")
        out = {"written": str(write_review(screen(args.dir), target))}
    else:
        out = finalize(args.dir, args.xlsx)
        out = {k: out[k] for k in ("reviewed", "removed", "strata", "type_changed")} | {
            "channels": len(out["channels"])
        }
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
