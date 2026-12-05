"""Main LLM labelling batch (protocol §4.2–4.3, §11): 33,000 items, each under its assigned
prompt variant, submitted in resumable chunks with a local ledger and a hard cost cap.

State lives in git-ignored ``data/main-v1/``:
  items_private.parquet   custom_id → article, split, variant, cleaned title/excerpt
  ledger.json             chunks (batch id, custom_ids, worst-case cost, status), stop record
  results/<chunk>.jsonl   raw results per chunk (labels, usage; errors)
Re-running ``housing-nsi main run`` resumes: it collects chunks still in flight, then submits
only custom_ids without a parsed label. Billing / auth errors stop submission immediately and
are not retried in a loop; other failures (errored, expired, unparsable) are retried once.
"""

from __future__ import annotations

import json
import math
import re
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_nsi import annotate, config, llm
from housing_nsi.cost import BATCH

MAIN_DIR = config.DATA / "main-v1"
MAX_ATTEMPTS = 2  # first pass + one retry (non-billing failures)
TOKENS_PER_CHAR_BOUND = 1.25  # measured 0.97–1.11 (docs/cost-estimate.md)
BOUND_MARGIN = 1.10
_BILLING = re.compile(r"credit|billing|balance|payment", re.I)
_STOP_ERROR_TYPES = {"billing_error", "authentication_error", "permission_error"}


class StopSubmitting(Exception):
    """Billing, auth or cap stop: keep results, submit nothing more."""

    def __init__(self, kind: str, detail: str):
        super().__init__(f"{kind}: {detail}")
        self.kind, self.detail = kind, detail


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ------------------------------------------------------------------ items


def build_items(out: Path = MAIN_DIR) -> pd.DataFrame:
    path = out / "items_private.parquet"
    if path.is_file():
        return pd.read_parquet(path)
    from housing_nsi import corpus
    from housing_nsi.preprocess import clean_text

    manifest = pd.read_parquet(config.LLM_SAMPLE_DIR / "manifest_private.parquet")
    articles = corpus.load_corpus()[["article_id", "title", "excerpt"]]
    items = manifest.merge(articles, on="article_id", how="left", validate="one_to_one")
    if items.title.isna().any():
        raise SystemExit(f"코퍼스에서 못 찾은 표본 기사 {int(items.title.isna().sum())}건")
    items["title"] = items.title.map(clean_text)
    items["excerpt"] = items.excerpt.map(clean_text)
    items["item_id"] = [f"M{i:05d}" for i in range(len(items))]
    items["custom_id"] = [
        annotate.custom_id(i, v) for i, v in zip(items.item_id, items.variant, strict=True)
    ]
    out.mkdir(parents=True, exist_ok=True)
    columns = ["custom_id", "item_id", "article_id", "date", "split", "variant", "title", "excerpt"]
    items[columns].to_parquet(path, index=False)
    return items[columns]


def requests_for(items: pd.DataFrame, similar: annotate.SimilarExamples) -> list[dict]:
    return [
        {"custom_id": r.custom_id,
         "params": annotate.request_params(annotate.Item(r.item_id, r.title, r.excerpt), r.variant, similar)}
        for r in items.itertuples()
    ]  # fmt: skip


# ------------------------------------------------------------------ worst-case bound


def fixed_tokens_by_variant(pilot_dir: Path = llm.PILOT_DIR) -> dict[str, int]:
    """Max over pilot requests of (counted prompt tokens − article characters), per variant:
    the system prompt, schema, wrapper and (D) per-item examples."""
    counts = json.loads((pilot_dir / "batch_token_counts.json").read_text())
    chars = {i.id: len(f"{i.title} {i.excerpt}") for i in llm.gold_items()}
    fixed: dict[str, int] = {}
    for cid, tokens in counts.items():
        item_id, variant = annotate.split_custom_id(cid)
        fixed[variant] = max(fixed.get(variant, 0), tokens - chars[item_id])
    return fixed


def worst_case_usd(items: pd.DataFrame, fixed: dict[str, int]) -> float:
    """Every prompt token at the 1-hour cache-write price, every request at max_tokens."""
    chars = (items.title.str.len() + items.excerpt.str.len() + 1).to_numpy()
    tokens = sum(
        math.ceil((fixed[v] + TOKENS_PER_CHAR_BOUND * c) * BOUND_MARGIN)
        for v, c in zip(items.variant, chars, strict=True)
    )
    per_input = max(BATCH["input"], BATCH["cache_write_1h"])
    return (tokens * per_input + len(items) * annotate.MAX_TOKENS * BATCH["output"]) / llm.PER_M


# ------------------------------------------------------------------ ledger and results


def load_ledger(out: Path = MAIN_DIR) -> dict:
    path = out / "ledger.json"
    return json.loads(path.read_text()) if path.is_file() else {"chunks": []}


def save_ledger(ledger: dict, out: Path = MAIN_DIR) -> None:
    llm._write_json(out / "ledger.json", ledger)


def is_stop_error(error: dict | None) -> bool:
    """Billing or auth failure in a per-request error object (ErrorResponse dict)."""
    if not error:
        return False
    inner = error.get("error", error)
    return inner.get("type") in _STOP_ERROR_TYPES or bool(
        _BILLING.search(str(inner.get("message", "")))
    )


def classify(row: dict) -> tuple[str, dict | None]:
    """('ok', label) | ('stop', None) | ('fail', None) for one raw result row."""
    if row["type"] == "succeeded":
        label, _ = annotate.parse_label(row.get("text"))
        return ("ok", label) if label else ("fail", None)
    if row["type"] == "errored" and is_stop_error(row.get("error")):
        return "stop", None
    return "fail", None


def result_rows(out: Path = MAIN_DIR) -> list[dict]:
    rows = []
    for chunk in load_ledger(out)["chunks"]:
        path = out / "results" / f"{chunk['name']}.jsonl"
        if path.is_file():
            rows += [
                json.loads(line) | {"chunk": chunk["name"]}
                for line in path.read_text(encoding="utf-8").splitlines()
                if line
            ]
    return rows


def status(all_ids: list[str], ledger: dict, rows: list[dict]) -> dict:
    """done ids, counted failed attempts per id, ids in flight, ids still to submit."""
    done, attempts = set(), {}
    for row in rows:
        kind, _ = classify(row)
        if kind == "ok":
            done.add(row["custom_id"])
        elif kind == "fail":
            attempts[row["custom_id"]] = attempts.get(row["custom_id"], 0) + 1
    in_flight = {
        cid for c in ledger["chunks"] if c["status"] == "in_flight" for cid in c["custom_ids"]
    }
    todo = [cid for cid in all_ids if cid not in done and cid not in in_flight]
    first = [cid for cid in todo if attempts.get(cid, 0) == 0]
    retry = [cid for cid in todo if 0 < attempts.get(cid, 0) < MAX_ATTEMPTS]
    given_up = [cid for cid in todo if attempts.get(cid, 0) >= MAX_ATTEMPTS]
    return {
        "done": done,
        "in_flight": in_flight,
        "first": first,
        "retry": retry,
        "given_up": given_up,
    }


def spent_usd(out: Path = MAIN_DIR, include_pilot: bool = True) -> float:
    total = sum(llm.usage_cost(r["usage"]) for r in result_rows(out) if r.get("usage"))
    if include_pilot and (llm.PILOT_DIR / "batch_results.jsonl").is_file():
        total += llm.actual_cost()["total_usd"]
    return total


# ------------------------------------------------------------------ API steps


def _create(api, requests: list[dict]):
    import anthropic
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    try:
        return api.messages.batches.create(requests=[
            Request(custom_id=r["custom_id"], params=MessageCreateParamsNonStreaming(**r["params"]))
            for r in requests
        ])  # fmt: skip
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        raise StopSubmitting(
            type(e).__name__, f"HTTP {e.status_code}: {str(e.message)[:200]}"
        ) from None
    except anthropic.APIStatusError as e:
        if e.status_code == 402 or _BILLING.search(str(e.message)):
            raise StopSubmitting(
                type(e).__name__, f"HTTP {e.status_code}: {str(e.message)[:200]}"
            ) from None
        raise


def _collect(api, chunk: dict, out: Path) -> bool:
    """Download a finished chunk's results. Returns False while it is still processing."""
    batch = api.messages.batches.retrieve(chunk["batch_id"])
    if batch.processing_status != "ended":
        return False
    lines = []
    for result in api.messages.batches.results(chunk["batch_id"]):
        row = {"custom_id": result.custom_id, "type": result.result.type}
        if result.result.type == "succeeded":
            msg = result.result.message
            row.update(stop_reason=msg.stop_reason, usage=msg.usage.to_dict(),
                       text=next((b.text for b in msg.content if b.type == "text"), None))  # fmt: skip
        elif result.result.type == "errored":
            row["error"] = result.result.error.to_dict()
        lines.append(json.dumps(row, ensure_ascii=False))
    path = out / "results" / f"{chunk['name']}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    chunk.update(status="collected", ended_at=_now(), request_counts=batch.request_counts.to_dict())
    return True


def run(cap_usd: float = 300.0, chunk_size: int = 3300, max_in_flight: int = 3,
        interval: int = 120, out: Path = MAIN_DIR) -> dict:  # fmt: skip
    items = build_items(out).set_index("custom_id", drop=False)
    all_ids = list(items.custom_id)
    fixed = fixed_tokens_by_variant()
    similar = annotate.SimilarExamples()
    api = llm.client()
    ledger = load_ledger(out)
    ledger.pop("stopped", None)
    save_ledger(ledger, out)
    while True:
        fresh = []
        for chunk in [c for c in ledger["chunks"] if c["status"] == "in_flight"]:
            if _collect(api, chunk, out):
                save_ledger(ledger, out)
                fresh.append(chunk["name"])
                print(_now(), "collected", chunk["name"], chunk["request_counts"], flush=True)
        rows = result_rows(out)
        # Billing/auth errors from chunks collected now stop the run; older ones (already
        # reported) are simply resubmitted, since they do not count as attempts.
        stops = [r for r in rows if r.get("chunk") in fresh and classify(r)[0] == "stop"]
        if stops:
            raise StopSubmitting("per-request " + str(stops[0]["error"].get("error", {}).get("type")),
                                 str(stops[0]["error"].get("error", {}).get("message", ""))[:200])  # fmt: skip
        st = status(all_ids, ledger, rows)
        # Retries go out only once every first-pass request has a result.
        queue = st["first"] or ([] if st["in_flight"] else st["retry"])
        n_flight = sum(c["status"] == "in_flight" for c in ledger["chunks"])
        while queue and n_flight < max_in_flight:
            ids, queue = queue[:chunk_size], queue[chunk_size:]
            worst = worst_case_usd(items.loc[ids], fixed)
            pending_worst = sum(
                c["max_cost_usd"] for c in ledger["chunks"] if c["status"] == "in_flight"
            )
            spent = spent_usd(out)
            if spent + pending_worst + worst > cap_usd:
                if n_flight:
                    # In-flight worst cases will shrink to actual cost once collected: wait.
                    break
                raise StopSubmitting("cap", f"spent ${spent:.2f} + in-flight worst ${pending_worst:.2f}"
                                            f" + next chunk worst ${worst:.2f} > ${cap_usd:.2f}")  # fmt: skip
            batch = _create(api, requests_for(items.loc[ids], similar))
            name = f"c{len(ledger['chunks']) + 1:02d}"
            ledger["chunks"].append({"name": name, "batch_id": batch.id, "custom_ids": ids,
                                     "submitted_at": _now(), "status": "in_flight",
                                     "max_cost_usd": round(worst, 4),
                                     "retry": bool(st["first"] == [])})  # fmt: skip
            save_ledger(ledger, out)
            n_flight += 1
            print(_now(), "submitted", name, len(ids), f"worst ${worst:.2f}", flush=True)
        if not n_flight and not queue:
            break
        time.sleep(interval)
    st = status(all_ids, ledger, result_rows(out))
    summary = {"done": len(st["done"]), "total": len(all_ids), "given_up": len(st["given_up"]),
               "spent_usd_incl_pilot": round(spent_usd(out), 4),
               "spent_usd_main": round(spent_usd(out, include_pilot=False), 4)}  # fmt: skip
    ledger["finished_at"] = _now()
    save_ledger(ledger, out)
    return summary


def record_stop(err: StopSubmitting, out: Path = MAIN_DIR) -> dict:
    ledger = load_ledger(out)
    items = pd.read_parquet(out / "items_private.parquet", columns=["custom_id"])
    st = status(list(items.custom_id), ledger, result_rows(out))
    info = {"at": _now(), "kind": err.kind, "detail": err.detail, "done": len(st["done"]),
            "total": len(items), "spent_usd_incl_pilot": round(spent_usd(out), 4),
            "in_flight_chunks": [c["name"] for c in ledger["chunks"] if c["status"] == "in_flight"],
            "resume": "cd housing-nsi && uv run housing-nsi main run"}  # fmt: skip
    ledger["stopped"] = info
    save_ledger(ledger, out)
    return info


# ------------------------------------------------------------------ analysis


def labels(out: Path = MAIN_DIR) -> pd.DataFrame:
    items = pd.read_parquet(out / "items_private.parquet").drop(columns=["title", "excerpt"])
    final = {}
    for row in result_rows(out):  # chunk order: a later success overrides an earlier failure
        kind, label = classify(row)
        if kind == "ok" or row["custom_id"] not in final:
            final[row["custom_id"]] = {"custom_id": row["custom_id"], "result": row["type"],
                                       **(label or {"relevance": None, "time": None, "sentiment": None})}  # fmt: skip
    return items.merge(pd.DataFrame(final.values()), on="custom_id", how="left")


def variant_tests(frame: pd.DataFrame) -> dict:
    """Each item has one variant, so between-variant κ is undefined on the main sample; instead
    compare the label distributions of the four (near-randomly interleaved) variant groups:
    χ² test of independence and Cramér's V, per task (time/sentiment on 포함 items)."""
    from scipy.stats import chi2_contingency

    out = {}
    for task in ("relevance", "time", "sentiment"):
        sub = frame[frame[task].notna()]
        table = pd.crosstab(sub.variant, sub[task])
        chi2, p, dof, _ = chi2_contingency(table)
        v = math.sqrt(chi2 / (table.to_numpy().sum() * (min(table.shape) - 1)))
        out[task] = {"chi2": round(float(chi2), 2), "dof": int(dof), "p": float(f"{p:.3g}"),
                     "cramers_v": round(v, 3)}  # fmt: skip
    return out


def analyze(out: Path = MAIN_DIR) -> dict:
    from housing_nsi import agreement

    frame = labels(out)
    frame.to_parquet(out / "labels_private.parquet", index=False)
    parsed = frame.relevance.notna()
    by_split = {}
    for split, sub in frame.groupby("split"):
        inc = sub[sub.relevance == "포함"]
        by_split[split] = {"items": len(sub), "parsed": int(sub.relevance.notna().sum()),
                           "include_share": round(float((sub.relevance == "포함").mean()), 3),
                           "time": {c: int((inc.time == c).sum()) for c in annotate.TIME},
                           "sentiment": {c: int((inc.sentiment == c).sum()) for c in annotate.SENTIMENT}}  # fmt: skip
    rows = [r for r in result_rows(out) if r.get("usage")]
    tokens = {k: sum(r["usage"].get(f, 0) or 0 for r in rows) for k, f in
              [("input", "input_tokens"), ("cache_write", "cache_creation_input_tokens"),
               ("cache_read", "cache_read_input_tokens"), ("output", "output_tokens")]}  # fmt: skip
    result = {
        "items": len(frame),
        "parsed": int(parsed.sum()),
        "parse_rate": round(float(parsed.mean()), 4),
        "results_by_type": {
            k: int(v) for k, v in frame.result.fillna("missing").value_counts().items()
        },
        "distributions_by_variant": agreement.distributions(frame),
        "variant_distribution_tests": variant_tests(frame[parsed]),
        "by_split": by_split,
        "cost": {
            "main_usd": round(spent_usd(out, include_pilot=False), 4),
            "incl_pilot_usd": round(spent_usd(out), 4),
            "tokens": tokens,
            "requests_billed": len(rows),
            "chunks": len(load_ledger(out)["chunks"]),
        },  # fmt: skip
    }
    llm._write_json(out / "analysis.json", result)
    return result
