"""Study v2 §17.3: AI labels of YouTube price forecasts (paid; run only after user approval).

    python -m housing_workbench.youtube_forecast_labels estimate        # free token count
    python -m housing_workbench.youtube_forecast_labels submit --cap 20 # paid, after approval
    python -m housing_workbench.youtube_forecast_labels collect         # download results

The prompt and schema are read verbatim from ``prompts/youtube-predictions-v2.md`` (§17.7). Inputs are
the publish date, title, tags and the first 1,500 characters of the description (no channel
name). Everything written goes to git-ignored ``data/processed/youtube-predictions-v1/`` and is
deleted with the raw data by 2027-01-06. These are AI labels, never human judgements.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from housing_workbench import youtube_forecasts as yf

PROMPT = Path("prompts/youtube-predictions-v2.md")
OUT = Path("data/processed/youtube-predictions-v1")
MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 200
DESCRIPTION_CHARS = 1500
REGIONS = {"서울", "서울_구", "수도권", "전국_불명", "기타지역"}
DIRECTIONS = {"상승", "하락", "보합"}
STANCES = {"단정", "조건부"}
SEOUL = ZoneInfo("Asia/Seoul")


def prompt_blocks(path: Path = PROMPT) -> dict:
    text = path.read_text(encoding="utf-8")
    blocks = re.findall(r"```(\w+)\n(.*?)\n```", text, flags=re.S)
    return {"system": blocks[0][1], "schema": json.loads(blocks[1][1]), "user": blocks[2][1]}


def build_items(raw: Path = yf.DEFAULT_DIR) -> pd.DataFrame:
    """Title candidates (§17.2) among in-window search videos and screened-channel uploads (§17.7)."""
    rows, _ = yf.search_videos(raw)
    searched = {r["video_id"] for r in rows}
    corpus = searched | set(yf.upload_ids(raw, candidates_only=True))
    final = set(yf.final_channel_ids(raw))
    details = yf.load_details(raw)
    items = []
    for vid in sorted(corpus):
        d = details.get(vid)
        if not d or not d.get("published_at"):
            continue
        published = yf._parse(d["published_at"])
        if not (yf.WINDOW_START <= published < yf.WINDOW_END) or not yf.is_candidate(d["title"]):
            continue
        items.append(
            {
                "video_id": vid,
                "channel_id": d["channel_id"],
                "published": published.astimezone(SEOUL).strftime("%Y-%m-%d"),
                "title": d["title"],
                "tags": ", ".join(d.get("tags") or []) or "없음",
                "description": (d.get("description") or "")[:DESCRIPTION_CHARS] or "없음",
                "from_search": vid in searched,
                "screened_channel": d["channel_id"] in final,
            }
        )
    return pd.DataFrame(items)


def user_message(item: dict, template: str) -> str:
    return (
        template.replace("{YYYY-MM-DD}", item["published"])
        .replace("{title}", item["title"])
        .replace('{tags, 쉼표로 이음; 없으면 "없음"}', item["tags"])
        .replace('{description 앞 1,500자; 없으면 "없음"}', item["description"])
    )


def request_params(item: dict, blocks: dict) -> dict:
    return {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "system": [
            {
                "type": "text",
                "text": blocks["system"],
                "cache_control": {"type": "ephemeral", "ttl": "1h"},
            }
        ],  # fmt: skip
        "messages": [{"role": "user", "content": user_message(item, blocks["user"])}],
        "thinking": {"type": "between_tools"},
        "output_config": {
            "effort": "low",
            "format": {"type": "json_schema", "schema": blocks["schema"]},
        },
    }


def parse_label(text: str | None) -> tuple[dict | None, str | None]:
    if not text:
        return None, "empty"
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, "json"
    if not isinstance(data, dict) or not isinstance(data.get("is_forecast"), bool):
        return None, "is_forecast"
    keys = (
        "region",
        "district",
        "direction",
        "horizon_months",
        "magnitude_pct",
        "stance",
        "speaker",
    )
    if not data["is_forecast"]:
        return {"is_forecast": False, **{k: None for k in keys}}, None
    if data.get("region") not in REGIONS:
        return None, "region"
    if data.get("direction") not in DIRECTIONS:
        return None, "direction"
    if data.get("stance") not in STANCES:
        return None, "stance"
    h = data.get("horizon_months")
    if h is not None and (not isinstance(h, int) or isinstance(h, bool)):
        return None, "horizon"
    m = data.get("magnitude_pct")
    if m is not None and (not isinstance(m, int | float) or isinstance(m, bool)):
        return None, "magnitude"
    return {"is_forecast": True, **{k: data.get(k) for k in keys}}, None


# -- §17.9 human-watch validation sample (drawn before any AI label is submitted) -----------

WATCH_N = 100
WATCH_SEED = 20261207
WATCH_COLUMNS = ["is_forecast(O/X)", "region", "direction", "stance", "메모"]


def watch_sample(items: pd.DataFrame, n: int = WATCH_N, seed: int = WATCH_SEED) -> pd.DataFrame:
    ordered = items.sort_values("video_id").reset_index(drop=True)
    return ordered.sample(n=min(n, len(ordered)), random_state=seed).reset_index(drop=True)


def write_watch_sheet(sample: pd.DataFrame, path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    guide = wb.active
    guide.title = "안내"
    for line in [
        "§17.9 사람 시청 검증표 (비공개, 2027-01-06까지 삭제)",
        "영상을 직접 보고(앞 10분과 결론부) 아래 정의대로 적습니다. AI 라벨은 보지 않습니다.",
        "is_forecast: 화자가 앞으로의 집값 방향을 말하면 O, 아니면 X (O일 때만 나머지 칸).",
        "region: 서울 / 서울_구 / 수도권 / 전국_불명 / 기타지역",
        "direction: 상승 / 하락 / 보합     stance: 단정 / 조건부",
        "다 못 보면 본 것만 적고 나머지는 비워 둡니다(표본을 바꾸지 않습니다).",
    ]:
        guide.append([line])
    ws = wb.create_sheet("시청표")
    header = ["번호", "video_id", "링크", "게시일", "제목", *WATCH_COLUMNS]
    ws.append(header)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for i, r in enumerate(sample.to_dict("records"), 1):
        url = f"https://www.youtube.com/watch?v={r['video_id']}"
        ws.append([i, r["video_id"], url, r["published"], r["title"], *[None] * len(WATCH_COLUMNS)])
    last = len(sample) + 1
    for col, values in [
        ("F", "O,X"),
        ("G", ",".join(sorted(REGIONS))),
        ("H", ",".join(sorted(DIRECTIONS))),
        ("I", ",".join(sorted(STANCES))),
    ]:
        dv = DataValidation(type="list", formula1=f'"{values}"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{last}")
    for col, width in {"C": 45, "E": 60}.items():
        ws.column_dimensions[col].width = width
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def watch(out: Path, items: pd.DataFrame | None = None, out_dir: Path = OUT) -> dict:
    """Draw (once) and write the §17.9 sheet. Refuses after an AI label batch was submitted."""
    if _ledgers(out_dir):
        raise SystemExit("AI 라벨을 이미 제출했습니다. §17.9 표본은 제출 전에 뽑아야 합니다.")
    record = out_dir / "watch_sample_private.json"
    items = build_items() if items is None else items
    if record.exists():
        ids = json.loads(record.read_text(encoding="utf-8"))["video_ids"]
        missing = set(ids) - set(items["video_id"])
        if missing:
            raise SystemExit(
                f"표본의 {len(missing)}개가 현재 라벨 대상에 없습니다. 다시 뽑지 말고 확인하세요."
            )
        sample = items.set_index("video_id").loc[ids].reset_index()
    else:
        sample = watch_sample(items)
        out_dir.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps({"video_ids": sample["video_id"].tolist(), "seed": WATCH_SEED,
                                      "population": len(items), "drawn_at": datetime.now(UTC).isoformat()},
                                     ensure_ascii=False, indent=1), encoding="utf-8")  # fmt: skip
    if Path(out).suffix == ".html":
        from housing_workbench import youtube_watch_page

        youtube_watch_page.write(sample, Path(out))
    else:
        write_watch_sheet(sample, out)
    return {"sample": len(sample), "population": len(items), "sheet": str(out)}


def watch_import(csv: Path | None, out_dir: Path = OUT) -> dict:
    """Validate the page's CSV against the drawn sample and keep it (private, git-ignored)."""
    from housing_workbench import youtube_watch_page

    if csv is None:
        raise SystemExit("--csv(내보낸 CSV 경로)가 필요합니다.")
    ids = json.loads((out_dir / "watch_sample_private.json").read_text(encoding="utf-8"))[
        "video_ids"
    ]
    frame = youtube_watch_page.read_answers(csv, ids)
    frame.to_csv(out_dir / "watch_answers_private.csv", index=False)
    return {"rows": len(frame), "complete": int(frame["complete"].sum()),
            "watched": int(frame["watched"].eq("1").sum()), "differs": int(frame["differs"].eq("1").sum())}  # fmt: skip


# -- paid / free API steps (reuse the 2부 helpers) -------------------------------------------


def _requests(items: pd.DataFrame) -> list[dict]:
    blocks = prompt_blocks()
    return [{"custom_id": r["video_id"], "params": request_params(r, blocks)}
            for r in items.to_dict("records")]  # fmt: skip


def estimate(sample: int = 25) -> dict:
    """Free count_tokens on a fixed sample; expected cost assumes the cached system prompt."""
    from housing_nsi import llm
    from housing_nsi.cost import BATCH

    items = build_items()
    reqs = _requests(items)
    api = llm.client()
    picked = reqs[:: max(1, len(reqs) // sample)][:sample]
    counts = [llm.count_tokens(api, r["params"]) for r in picked]
    blocks = prompt_blocks()
    system_tokens = llm.count_tokens(api, {"model": MODEL, "system": blocks["system"],
                                           "messages": [{"role": "user", "content": "가"}]})  # fmt: skip
    mean_total = sum(counts) / len(counts)
    per_item = max(mean_total - system_tokens, 0)
    n = len(reqs)
    expected = (
        n * per_item * BATCH["input"] + n * system_tokens * BATCH["cache_read"]
        + system_tokens * BATCH["cache_write_1h"] + n * 60 * BATCH["output"]
    ) / llm.PER_M  # fmt: skip
    worst = llm.max_cost_usd([int(mean_total * 1.5)] * n, MAX_TOKENS)
    result = {
        "items": n,
        "from_search": int(items["from_search"].sum()),
        "system_tokens": system_tokens,
        "mean_request_tokens": round(mean_total, 1),
        "expected_usd": round(expected, 2),
        "worst_case_usd": round(worst, 2),
        "model": MODEL,
        "at": datetime.now(UTC).isoformat(),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "estimate.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return result


PART_SEED = 20261207


def _ledgers(out_dir: Path = OUT) -> list[Path]:
    return sorted(out_dir.glob("ledger_part*.json")) + (
        [out_dir / "ledger.json"] if (out_dir / "ledger.json").exists() else []
    )


def part_ids(items: pd.DataFrame, part: int, size: int) -> list[str]:
    """Fixed random split (seeded, independent of labels): part k = k-th slice of a shuffled order."""
    order = items["video_id"].sort_values().sample(frac=1, random_state=PART_SEED).tolist()
    return order[(part - 1) * size : part * size]


def submit(cap_usd: float, *, part: int = 1, size: int | None = None, out_dir: Path = OUT,
           items: pd.DataFrame | None = None, api=None, create=None) -> dict:  # fmt: skip
    """Submit one part. The split size is fixed at the first submit (parts.json) and reused."""
    from housing_nsi import llm, mainbatch

    out_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = out_dir / f"ledger_part{part}.json"
    if ledger_path.exists() or (out_dir / "ledger.json").exists():
        raise SystemExit(f"이미 제출했습니다({ledger_path.name}). collect를 쓰세요.")
    items = build_items() if items is None else items
    parts_path = out_dir / "parts.json"
    if parts_path.exists():
        plan = json.loads(parts_path.read_text(encoding="utf-8"))
        if size is not None and size != plan["size"]:
            raise SystemExit(f"분할 크기는 처음 정한 {plan['size']}로 고정입니다.")
        size = plan["size"]
        if plan["population"] != len(items):
            raise SystemExit("라벨 대상 수가 첫 제출 때와 다릅니다. 확인하세요.")
    else:
        size = size or len(items)
        plan = {"size": size, "population": len(items), "seed": PART_SEED,
                "parts": -(-len(items) // size), "at": datetime.now(UTC).isoformat()}  # fmt: skip
    ids = set(part_ids(items, part, size))
    if not ids:
        raise SystemExit(f"part {part}은 비어 있습니다(전체 {plan['parts']}개).")
    reqs = _requests(items[items["video_id"].isin(ids)])
    api = api or llm.client()
    worst = llm.max_cost_usd([llm.count_tokens(api, reqs[0]["params"]) * 2] * len(reqs), MAX_TOKENS)
    if worst > cap_usd:
        raise SystemExit(f"최악 비용 ${worst:.2f}가 상한 ${cap_usd:.2f}를 넘어 제출하지 않습니다.")
    if not parts_path.exists():
        parts_path.write_text(json.dumps(plan, indent=1), encoding="utf-8")
        items.to_parquet(out_dir / "items_private.parquet", index=False)
    batch = (create or mainbatch._create)(api, reqs)
    ledger = {"batch_id": batch.id, "part": part, "size": size, "requests": len(reqs), "cap_usd": cap_usd,
              "worst_case_usd": round(worst, 2), "submitted_at": datetime.now(UTC).isoformat()}  # fmt: skip
    ledger_path.write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    return ledger


def collect(*, part: int = 1, out_dir: Path = OUT, api=None) -> dict:
    from housing_nsi import llm

    ledger_path = out_dir / f"ledger_part{part}.json"
    ledger = json.loads(ledger_path.read_text())
    api = api or llm.client()
    batch = api.messages.batches.retrieve(ledger["batch_id"])
    if batch.processing_status != "ended":
        return {"status": batch.processing_status, "counts": batch.request_counts.to_dict()}
    rows, spent = [], 0.0
    for result in api.messages.batches.results(ledger["batch_id"]):
        row = {"video_id": result.custom_id, "type": result.result.type, "part": part}
        if result.result.type == "succeeded":
            msg = result.result.message
            usage = msg.usage.to_dict()
            spent += llm.usage_cost(usage)
            text = next((b.text for b in msg.content if b.type == "text"), None)
            label, error = parse_label(text)
            row.update(stop_reason=msg.stop_reason, error=error, **(label or {}))
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame.to_parquet(out_dir / f"labels_private_part{part}.parquet", index=False)
    ledger.update(collected_at=datetime.now(UTC).isoformat(), spent_usd=round(spent, 4),
                  counts=batch.request_counts.to_dict())  # fmt: skip
    ledger_path.write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    merged = pd.concat([pd.read_parquet(f) for f in sorted(out_dir.glob("labels_private_part*.parquet"))],
                       ignore_index=True)  # fmt: skip
    merged.to_parquet(out_dir / "labels_private.parquet", index=False)
    plan = json.loads((out_dir / "parts.json").read_text(encoding="utf-8"))
    ok = frame[frame["type"].eq("succeeded") & frame["error"].isna()]
    total = sum(
        json.loads(p.read_text()).get("spent_usd", 0)
        for p in sorted(out_dir.glob("ledger_part*.json"))
    )
    return {"status": "collected", "part": part, "rows": len(frame), "parsed": len(ok),
            "forecasts": int(ok["is_forecast"].sum()), "spent_usd": round(spent, 2),
            "spent_total_usd": round(total, 2), "labeled_total": len(merged), "population": plan["population"]}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.youtube_forecast_labels")
    parser.add_argument(
        "command", choices=["items", "watch", "watch-import", "estimate", "submit", "collect"]
    )
    parser.add_argument("--cap", type=float, default=None)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--csv", type=Path, default=None)
    parser.add_argument("--part", type=int, default=1)
    parser.add_argument("--size", type=int, default=None)
    args = parser.parse_args(argv)
    if args.command == "watch-import":
        out = watch_import(args.csv)
    elif args.command == "watch":
        if args.out is None:
            raise SystemExit("--out(시청표 xlsx 경로)이 필요합니다.")
        out = watch(args.out)
    elif args.command == "items":
        items = build_items()
        out = {
            "items": len(items),
            "from_search": int(items["from_search"].sum()) if len(items) else 0,
        }
    elif args.command == "estimate":
        out = estimate()
    elif args.command == "submit":
        if args.cap is None:
            raise SystemExit("--cap(달러 상한)이 필요합니다.")
        out = submit(args.cap, part=args.part, size=args.size)
    else:
        out = collect(part=args.part)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
