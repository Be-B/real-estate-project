"""LLM annotation cost estimate (protocol §4.4). No API is called here.

Prices: Anthropic pricing page, retrieved 2026-12-03
(https://platform.claude.com/docs/en/about-claude/pricing). Claude Sonnet 5.5
(`claude-sonnet-5-5`): input $2, output $10, 5-minute cache write $2.50, 1-hour cache write $4,
cache hit $0.10 per million tokens. The Batch API halves every one of these, and the batch and
caching discounts stack (same page).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

MODEL = "claude-sonnet-5-5"
PRICING_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing (retrieved 2026-12-03)"
STANDARD = {"input": 2.00, "output": 10.00, "cache_write_5m": 2.50, "cache_write_1h": 4.00,
            "cache_read": 0.10}  # fmt: skip
BATCH_DISCOUNT = 0.5
BATCH = {k: v * BATCH_DISCOUNT for k, v in STANDARD.items()}
SIMILAR_EXAMPLES = 6  # prompt variant D (prompts/annotate-v1.md)


@dataclass(frozen=True)
class Job:
    """One labelling pass. Token counts are per request."""

    name: str
    requests: int
    prefix_tokens: int  # shared, cacheable system prompt (guideline + few-shot examples)
    item_tokens: int  # per-article user turn (title + excerpt + wrapper)
    output_tokens: int  # JSON label (+ thinking tokens, if any)
    cache_hit_rate: float  # share of requests whose prefix is read from cache
    cache_writes: int = 0  # prefix writes (1-hour TTL)


def job_cost(job: Job, prices: dict = BATCH) -> dict:
    hits = round(job.requests * job.cache_hit_rate)
    misses = job.requests - hits
    per_m = 1_000_000
    parts = {
        "prefix_uncached": misses * job.prefix_tokens * prices["input"] / per_m,
        "prefix_cache_read": hits * job.prefix_tokens * prices["cache_read"] / per_m,
        "prefix_cache_write": job.cache_writes
        * job.prefix_tokens
        * prices["cache_write_1h"]
        / per_m,
        "items": job.requests * job.item_tokens * prices["input"] / per_m,
        "output": job.requests * job.output_tokens * prices["output"] / per_m,
    }
    return {**asdict(job), **{k: round(v, 2) for k, v in parts.items()},
            "total_usd": round(sum(parts.values()), 2)}  # fmt: skip


def plan_jobs(
    train_items: int,
    oot_items: int,
    pilot_items: int,
    item_tokens: int,
    prefix_tokens: int,
    output_tokens: int,
    cache_hit_rate: float,
) -> list[Job]:
    """Pilot: every gold item under all 4 prompt variants (prompt-agreement check before scaling).
    Main: each training/validation item once, under its assigned variant. OOT: same.

    Variant D (a quarter of the items) carries 6 per-item similar examples in the user turn,
    which cannot be cached: on average +0.25 × 6 × (item + 15 label tokens) uncached tokens."""
    writes = 4 * 24  # one 1-hour write per variant per hour over ~24 h of batch (upper bound)
    effective_items = round(item_tokens + 0.25 * SIMILAR_EXAMPLES * (item_tokens + 15))
    common = dict(prefix_tokens=prefix_tokens, item_tokens=effective_items,
                  output_tokens=output_tokens, cache_hit_rate=cache_hit_rate)  # fmt: skip
    return [
        Job(
            "pilot_gold_x4", pilot_items * 4, cache_writes=writes if cache_hit_rate else 0, **common
        ),
        Job(
            "train_validation", train_items, cache_writes=writes if cache_hit_rate else 0, **common
        ),
        Job("oot_validation", oot_items, cache_writes=writes if cache_hit_rate else 0, **common),
    ]


def scenarios(train_items: int, oot_items: int, pilot_items: int, item_tokens: int) -> list[dict]:
    """Low / base / high cost scenarios (see docs/cost-estimate.md for the assumptions)."""
    settings = {
        "low": dict(prefix_tokens=4000, output_tokens=60, cache_hit_rate=0.9),
        "base": dict(prefix_tokens=6000, output_tokens=80, cache_hit_rate=0.5),
        "high_no_cache": dict(prefix_tokens=8000, output_tokens=120, cache_hit_rate=0.0),
        "high_no_cache_thinking": dict(prefix_tokens=8000, output_tokens=520, cache_hit_rate=0.0),
    }
    rows = []
    for name, s in settings.items():
        jobs = plan_jobs(train_items, oot_items, pilot_items, item_tokens, **s)
        costs = [job_cost(j) for j in jobs]
        rows.append({"scenario": name, **s, "item_tokens": item_tokens,
                     "requests": sum(j.requests for j in jobs),
                     "jobs": costs, "total_usd": round(sum(c["total_usd"] for c in costs), 2)})  # fmt: skip
    return rows
