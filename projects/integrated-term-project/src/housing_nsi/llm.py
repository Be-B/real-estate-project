"""Paid/free Anthropic API calls for the annotator pilot (protocol §4.3, user-approved 2026-12-04).

Everything written here goes to git-ignored ``data/pilot-v1/``. The API key is read from the
environment or from a git-ignored ``.env`` (the repository root's, then HOUSING_NSI_SOURCE's); it is never
printed, logged or written anywhere.
"""

from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_nsi import annotate, config
from housing_nsi.cost import BATCH, STANDARD

PILOT_DIR = config.DATA / "pilot-v1"
PER_M = 1_000_000


# ------------------------------------------------------------------ credentials


def _load_api_key() -> None:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return
    candidates = [Path(p) for p in [os.environ.get("HOUSING_NSI_ENV_FILE")] if p]
    candidates += [config.REPO / ".env", config.SOURCE / ".env"]
    for path in candidates:
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key.strip().removeprefix("export ").strip() == "ANTHROPIC_API_KEY":
                value = value.strip().strip("'\"")
                if value:
                    os.environ["ANTHROPIC_API_KEY"] = value
                    return
    raise SystemExit("ANTHROPIC_API_KEY가 환경변수나 .env에 없습니다.")


def client():
    import anthropic

    _load_api_key()
    return anthropic.Anthropic(max_retries=5)


# ------------------------------------------------------------------ pilot items and requests


def gold_items() -> list[annotate.Item]:
    sheet = pd.read_csv(config.GOLD_DIR / "sheet.csv", dtype=str, encoding="utf-8-sig").fillna("")
    return [annotate.Item(r.id, r.title, r.excerpt) for r in sheet.itertuples()]


def pilot_requests(items: list[annotate.Item]) -> list[dict]:
    similar = annotate.SimilarExamples()
    return [
        {"custom_id": annotate.custom_id(item.id, v),
         "params": annotate.request_params(item, v, similar)}
        for item in items for v in annotate.VARIANTS
    ]  # fmt: skip


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


# ------------------------------------------------------------------ token counting (free)


def count_tokens(api, params: dict) -> int:
    body = {k: v for k, v in params.items() if k != "max_tokens"}
    return api.messages.count_tokens(**body).input_tokens


def calibrate(sample_items: int = 12, out: Path = PILOT_DIR) -> dict:
    """Count a handful of requests per variant and the bare article text, to replace the
    1.0 token/char assumption (docs/cost-estimate.md). Free endpoint."""
    api = client()
    items = gold_items()[:sample_items]
    similar = annotate.SimilarExamples()
    rows = []
    for item in items:
        text = f"{item.title} {item.excerpt}"
        bare = count_tokens(api, {"model": annotate.MODEL,
                                  "messages": [{"role": "user", "content": text}]})  # fmt: skip
        row = {"chars": len(text), "bare_tokens": bare}
        for v in annotate.VARIANTS:
            row[f"request_{v}"] = count_tokens(api, annotate.request_params(item, v, similar))
        rows.append(row)
    frame = pd.DataFrame(rows)
    # Fixed per-variant part = request − article (system prompt, schema, wrapper; D: + examples).
    empty = annotate.Item("x", "", "")
    system_only = {}
    for v in annotate.VARIANTS:
        params = annotate.request_params(empty, v, similar if v == "D" else None)
        system_only[v] = count_tokens(api, params)
    one = count_tokens(
        api, {"model": annotate.MODEL, "messages": [{"role": "user", "content": "가"}]}
    )
    ratio = (frame.bare_tokens - one) / frame.chars  # remove the per-message overhead
    result = {
        "counted_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": annotate.MODEL,
        "items": len(frame),
        "message_overhead_tokens": one - 1,
        "article_tokens_per_char": {
            "mean": round(float(ratio.mean()), 3),
            "min": round(float(ratio.min()), 3),
            "max": round(float(ratio.max()), 3),
        },  # fmt: skip
        "article_chars_mean": round(float(frame.chars.mean()), 1),
        "request_tokens_mean": {
            v: round(float(frame[f"request_{v}"].mean()), 1) for v in annotate.VARIANTS
        },  # fmt: skip
        "request_tokens_empty_article": system_only,
    }
    _write_json(out / "token_calibration.json", result)
    return result


def count_all(requests: list[dict], workers: int = 4) -> dict[str, int]:
    """Exact input tokens for every pilot request (free endpoint) — the basis of the cap check."""
    api = client()

    def one(req):
        return req["custom_id"], count_tokens(api, req["params"])

    with ThreadPoolExecutor(workers) as pool:
        return dict(pool.map(one, requests))


def max_cost_usd(input_tokens: list[int], max_tokens: int, prices: dict = BATCH) -> float:
    """Upper bound: every input token billed at the dearer of input and 1-hour cache write, every
    request generating max_tokens."""
    per_input = max(prices["input"], prices["cache_write_1h"])
    return (
        sum(input_tokens) * per_input + len(input_tokens) * max_tokens * prices["output"]
    ) / PER_M


# ------------------------------------------------------------------ cost from usage


def usage_cost(usage: dict, prices: dict = BATCH) -> float:
    creation = usage.get("cache_creation") or {}
    write_1h = creation.get("ephemeral_1h_input_tokens", 0) or 0
    write_5m = creation.get("ephemeral_5m_input_tokens", 0) or 0
    if not creation:  # older shape: undifferentiated creation tokens, assume the dearer 1h
        write_1h = usage.get("cache_creation_input_tokens", 0) or 0
    return (
        (usage.get("input_tokens", 0) or 0) * prices["input"]
        + write_1h * prices["cache_write_1h"]
        + write_5m * prices["cache_write_5m"]
        + (usage.get("cache_read_input_tokens", 0) or 0) * prices["cache_read"]
        + (usage.get("output_tokens", 0) or 0) * prices["output"]
    ) / PER_M


# ------------------------------------------------------------------ smoke test, batch


def smoke(items: list[annotate.Item], out: Path = PILOT_DIR) -> dict:
    """One standard (non-batch) call per variant to validate the request shape before batching."""
    api = client()
    similar = annotate.SimilarExamples()
    rows = []
    for v in annotate.VARIANTS:
        msg = api.messages.create(**annotate.request_params(items[0], v, similar))
        text = next((b.text for b in msg.content if b.type == "text"), None)
        label, error = annotate.parse_label(text)
        usage = msg.usage.to_dict()
        rows.append({"variant": v, "stop_reason": msg.stop_reason, "parsed": label is not None,
                     "error": error, "usage": usage,
                     "cost_usd": round(usage_cost(usage, STANDARD), 5)})  # fmt: skip
    result = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "calls": rows,
              "cost_usd": round(sum(r["cost_usd"] for r in rows), 5)}  # fmt: skip
    _write_json(out / "smoke.json", result)
    return result


def submit(
    requests: list[dict], cap_usd: float, out: Path = PILOT_DIR, name: str = "batch"
) -> dict:
    counts = count_all(requests)
    _write_json(out / f"{name}_token_counts.json", counts)
    bound = max_cost_usd([counts[r["custom_id"]] for r in requests], annotate.MAX_TOKENS)
    spent = _spent_so_far(out)
    if spent + bound > cap_usd:
        raise SystemExit(
            f"상한 초과 가능: 이미 ${spent:.2f} + 최대 ${bound:.2f} > ${cap_usd:.2f}. 제출 안 함."
        )
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    batch = client().messages.batches.create(requests=[
        Request(custom_id=r["custom_id"], params=MessageCreateParamsNonStreaming(**r["params"]))
        for r in requests
    ])  # fmt: skip
    info = {"batch_id": batch.id, "submitted_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "requests": len(requests), "input_tokens": sum(counts.values()),
            "max_cost_usd": round(bound, 4), "spent_before_usd": round(spent, 4),
            "cap_usd": cap_usd}  # fmt: skip
    _write_json(out / f"{name}.json", info)
    return info


def _spent_so_far(out: Path) -> float:
    total = 0.0
    smoke_file = out / "smoke.json"
    if smoke_file.is_file():
        total += json.loads(smoke_file.read_text())["cost_usd"]
    for raw in out.glob("*_results.jsonl"):
        for line in raw.read_text(encoding="utf-8").splitlines():
            usage = json.loads(line).get("usage")
            if usage:
                total += usage_cost(usage)
    return total


def wait_and_collect(name: str = "batch", interval: int = 300, out: Path = PILOT_DIR) -> dict:
    """Poll every ``interval`` seconds until the batch ends, then save raw results."""
    info = json.loads((out / f"{name}.json").read_text())
    api = client()
    while True:
        batch = api.messages.batches.retrieve(info["batch_id"])
        if batch.processing_status == "ended":
            break
        print(datetime.now(UTC).isoformat(timespec="seconds"), batch.processing_status,
              batch.request_counts.to_dict(), flush=True)  # fmt: skip
        time.sleep(interval)
    lines = []
    for result in api.messages.batches.results(info["batch_id"]):
        row = {"custom_id": result.custom_id, "type": result.result.type}
        if result.result.type == "succeeded":
            msg = result.result.message
            row.update(stop_reason=msg.stop_reason, usage=msg.usage.to_dict(),
                       text=next((b.text for b in msg.content if b.type == "text"), None))  # fmt: skip
        elif result.result.type == "errored":
            row["error"] = result.result.error.to_dict()
        lines.append(json.dumps(row, ensure_ascii=False))
    (out / f"{name}_results.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    info.update(ended_at=datetime.now(UTC).isoformat(timespec="seconds"),
                request_counts=batch.request_counts.to_dict())  # fmt: skip
    _write_json(out / f"{name}.json", info)
    return info


def load_results(out: Path = PILOT_DIR) -> pd.DataFrame:
    """Parsed labels, one row per (item, variant); a later retry batch overrides earlier rows."""
    rows = {}
    for name in ("batch", "retry"):
        path = out / f"{name}_results.jsonl"
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            label, error = (None, r["type"])
            if r["type"] == "succeeded":
                label, error = annotate.parse_label(r.get("text"))
                if r.get("stop_reason") not in ("end_turn", "stop_sequence") and label is None:
                    error = f"stop:{r.get('stop_reason')}"
            item_id, variant = annotate.split_custom_id(r["custom_id"])
            if name == "retry" and label is None and (item_id, variant) in rows:
                continue  # keep the earlier failure record, mark nothing new
            rows[(item_id, variant)] = {
                "id": item_id, "variant": variant, "source": name, "error": error,
                **(label or {"relevance": None, "time": None, "sentiment": None}),
            }  # fmt: skip
    return pd.DataFrame(rows.values())


def actual_cost(out: Path = PILOT_DIR) -> dict:
    parts = {"smoke_standard_usd": 0.0, "batch_usd": 0.0, "retry_usd": 0.0}
    tokens = {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0}
    smoke_file = out / "smoke.json"
    if smoke_file.is_file():
        parts["smoke_standard_usd"] = json.loads(smoke_file.read_text())["cost_usd"]
    for name in ("batch", "retry"):
        path = out / f"{name}_results.jsonl"
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            usage = json.loads(line).get("usage")
            if not usage:
                continue
            parts[f"{name}_usd"] += usage_cost(usage)
            tokens["input"] += usage.get("input_tokens", 0) or 0
            tokens["cache_write"] += usage.get("cache_creation_input_tokens", 0) or 0
            tokens["cache_read"] += usage.get("cache_read_input_tokens", 0) or 0
            tokens["output"] += usage.get("output_tokens", 0) or 0
    parts = {k: round(v, 4) for k, v in parts.items()}
    return {**parts, "total_usd": round(sum(parts.values()), 4), "tokens": tokens}


def main_batch_projection(main_requests: int = 33_000, out: Path = PILOT_DIR) -> dict:
    """Main-batch cost from the pilot's measured usage (variants assigned in equal shares).

    expected: the pilot's mean cost per request, i.e. its observed cache behaviour;
    no_cache: every prompt token at the plain batch input price, the pilot's output length;
    worst: every prompt token at the 1-hour cache-write price and every request at max_tokens."""
    rows = []
    path = out / "batch_results.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("usage"):
            u = r["usage"]
            prompt = sum(u.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                    "cache_read_input_tokens"))  # fmt: skip
            rows.append({"variant": annotate.split_custom_id(r["custom_id"])[1],
                         "prompt": prompt, "output": u.get("output_tokens", 0) or 0,
                         "read": u.get("cache_read_input_tokens", 0) or 0,
                         "cost": usage_cost(u)})  # fmt: skip
    frame = pd.DataFrame(rows).groupby("variant").mean()
    share = main_requests / len(annotate.VARIANTS)
    expected = float((frame.cost * share).sum())
    no_cache = float(((frame.prompt * BATCH["input"] + frame.output * BATCH["output"]) / PER_M
                      * share).sum())  # fmt: skip
    worst = float(((frame.prompt * max(BATCH["input"], BATCH["cache_write_1h"])
                    + annotate.MAX_TOKENS * BATCH["output"]) / PER_M * share).sum())  # fmt: skip
    return {
        "main_requests": main_requests,
        "per_variant_mean": {
            v: {k: round(float(x), 6 if k == "cost" else 1) for k, x in r.items()}
            for v, r in frame.to_dict(orient="index").items()
        },
        "pilot_cache_read_share": round(float(frame.read.sum() / frame.prompt.sum()), 3),
        "expected_usd": round(expected, 2),
        "no_cache_usd": round(no_cache, 2),
        "worst_case_usd": round(worst, 2),
    }
