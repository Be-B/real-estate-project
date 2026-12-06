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


def submit(cap_usd: float) -> dict:
    from housing_nsi import llm, mainbatch

    ledger_path = OUT / "ledger.json"
    if ledger_path.exists():
        raise SystemExit("이미 제출했습니다(ledger.json). collect를 쓰세요.")
    items = build_items()
    reqs = _requests(items)
    worst = llm.max_cost_usd(
        [llm.count_tokens(llm.client(), reqs[0]["params"]) * 2] * len(reqs), MAX_TOKENS
    )
    if worst > cap_usd:
        raise SystemExit(f"최악 비용 ${worst:.2f}가 상한 ${cap_usd:.2f}를 넘어 제출하지 않습니다.")
    OUT.mkdir(parents=True, exist_ok=True)
    items.to_parquet(OUT / "items_private.parquet", index=False)
    batch = mainbatch._create(llm.client(), reqs)
    ledger = {"batch_id": batch.id, "requests": len(reqs), "cap_usd": cap_usd,
              "worst_case_usd": round(worst, 2), "submitted_at": datetime.now(UTC).isoformat()}  # fmt: skip
    ledger_path.write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    return ledger


def collect() -> dict:
    from housing_nsi import llm

    ledger = json.loads((OUT / "ledger.json").read_text())
    api = llm.client()
    batch = api.messages.batches.retrieve(ledger["batch_id"])
    if batch.processing_status != "ended":
        return {"status": batch.processing_status, "counts": batch.request_counts.to_dict()}
    rows, spent = [], 0.0
    for result in api.messages.batches.results(ledger["batch_id"]):
        row = {"video_id": result.custom_id, "type": result.result.type}
        if result.result.type == "succeeded":
            msg = result.result.message
            usage = msg.usage.to_dict()
            spent += llm.usage_cost(usage)
            text = next((b.text for b in msg.content if b.type == "text"), None)
            label, error = parse_label(text)
            row.update(stop_reason=msg.stop_reason, error=error, **(label or {}))
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame.to_parquet(OUT / "labels_private.parquet", index=False)
    ledger.update(collected_at=datetime.now(UTC).isoformat(), spent_usd=round(spent, 4),
                  counts=batch.request_counts.to_dict())  # fmt: skip
    (OUT / "ledger.json").write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    ok = frame[frame["type"].eq("succeeded") & frame["error"].isna()]
    return {"status": "collected", "rows": len(frame), "parsed": len(ok),
            "forecasts": int(ok["is_forecast"].sum()), "spent_usd": round(spent, 2)}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.youtube_forecast_labels")
    parser.add_argument("command", choices=["items", "estimate", "submit", "collect"])
    parser.add_argument("--cap", type=float, default=None)
    args = parser.parse_args(argv)
    if args.command == "items":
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
        out = submit(args.cap)
    else:
        out = collect()
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
