"""Study v2 §17.10: AI labels from transcripts for the 100-video check sample (paid; after approval).

    python -m housing_workbench.youtube_transcript_labels estimate
    python -m housing_workbench.youtube_transcript_labels submit --cap 5
    python -m housing_workbench.youtube_transcript_labels collect
    python -m housing_workbench.youtube_transcript_labels compare
    python -m housing_workbench.youtube_transcript_labels draw                 # §17.11 sample
    python -m housing_workbench.youtube_transcript_labels estimate --sample s400
    python -m housing_workbench.youtube_transcript_labels rescore

Prompt v3 (``prompts/youtube-predictions-v3-transcript.md``) keeps v2's rules and schema; the input
is the publish date, title, and the transcript's first 3,000 + last 2,000 characters. Outputs stay in
git-ignored ``data/processed/youtube-predictions-v1/`` (``*_transcript_*``). These are AI labels too.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_workbench import youtube_forecast_labels as yl
from housing_workbench import youtube_forecasts as yf
from housing_workbench import youtube_transcripts as yt

PROMPT = Path("prompts/youtube-predictions-v3-transcript.md")
HEAD, TAIL = 3000, 2000
# sample name -> (id file, output suffix). "watch" = §17.10 (100 human-check videos);
# "s400" = §17.11 (400 random scored forecasts, seed 20261208).
SAMPLES = {"watch": ("watch_sample_private.json", ""), "s400": ("transcript_sample400_private.json", "_s400"),
           "m10": ("transcript_sample_m10_private.json", "_m10")}  # fmt: skip
S400_N, S400_SEED = 400, 20261208
# §17.14: up to M10_PER_MONTH transcripts per month 2020-01..2025-12 (seed 20261211)
M10_PER_MONTH, M10_SEED, M10_START, M10_END = 10, 20261211, "2020-01", "2025-12"
M10_REGIONS = {"서울", "서울_구", "수도권", "전국_불명"}


def draw_s400(out_dir: Path = yl.OUT) -> list[str]:
    """§17.11: fixed once, before any transcript of the sample is fetched."""
    path = out_dir / SAMPLES["s400"][0]
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["video_ids"]
    scored = pd.read_parquet(out_dir / "scored_private.parquet")
    pool = scored.loc[scored["status"].eq("scored"), "video_id"].sort_values()
    ids = pool.sample(n=S400_N, random_state=S400_SEED).tolist()
    payload = {"video_ids": ids, "n": S400_N, "seed": S400_SEED, "pool": int(len(pool)),
               "drawn_at": datetime.now(UTC).isoformat()}  # fmt: skip
    path.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return ids


def m10_draw_rows(
    labels: pd.DataFrame, have: set[str], attempted: set[str] = frozenset()
) -> list[str]:
    """§17.14 rule. labels: video_id, published, is_forecast, direction, region (title AI labels).

    have = videos with a transcript label (count toward the 10); attempted = already fetched (never redrawn).
    """
    f = labels[labels["is_forecast"].astype(bool) & labels["direction"].isin(["상승", "하락"])
               & labels["region"].isin(M10_REGIONS)]  # fmt: skip
    f = f.assign(month=f["published"].str[:7])
    f = f[f["month"].between(M10_START, M10_END)].drop_duplicates("video_id")
    ids: list[str] = []
    for _, g in f.groupby("month", sort=True):
        done = g["video_id"].isin(have)
        k = max(0, M10_PER_MONTH - int(done.sum()))
        pool = g.loc[~done & ~g["video_id"].isin(attempted), "video_id"].sort_values()
        if k and len(pool):
            ids += pool.sample(n=min(k, len(pool)), random_state=M10_SEED).tolist()
    return ids


def draw_m10(out_dir: Path = yl.OUT, raw: Path = yf.DEFAULT_DIR) -> list[str]:
    """§17.14: fixed once, before any transcript of the sample is fetched."""
    from housing_workbench import youtube_classifier as yc

    path = out_dir / SAMPLES["m10"][0]
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["video_ids"]
    labels = yc.dataset(out_dir)[["video_id", "published", "is_forecast", "direction", "region"]]
    have = set(pd.concat([pd.read_parquet(_paths(k)[1]) for k in ("watch", "s400")])["video_id"])
    ids = m10_draw_rows(labels, have, set(yt.load_transcripts(raw)))
    payload = {"video_ids": ids, "n": len(ids), "seed": M10_SEED, "per_month": M10_PER_MONTH,
               "drawn_at": datetime.now(UTC).isoformat()}  # fmt: skip
    path.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return ids


def sample_ids(sample: str = "watch", out_dir: Path = yl.OUT) -> list[str]:
    return json.loads((out_dir / SAMPLES[sample][0]).read_text(encoding="utf-8"))["video_ids"]


def excerpt(segments: list[dict]) -> str:
    text = " ".join(s["text"].replace("\n", " ") for s in segments).strip()
    if len(text) <= HEAD + TAIL:
        return text
    return text[:HEAD] + " … (중략) … " + text[-TAIL:]


def build_items(
    out_dir: Path = yl.OUT, raw: Path = yf.DEFAULT_DIR, sample: str = "watch"
) -> tuple[pd.DataFrame, dict]:
    ids = sample_ids(sample, out_dir)
    details = yf.load_details(raw)
    if sample == "m10":  # §17.14 includes §17.12 expansion uploads, which have no details record
        details = {**{r["video_id"]: r for r in yf.upload_rows(raw)}, **details}
    saved = yt.load_transcripts(raw)
    rows, counts = [], {"sample": len(ids), "ok": 0, "none": 0, "missing": 0}
    for vid in ids:
        rec = saved.get(vid)
        if rec is None:
            counts["missing"] += 1
            continue
        if rec.get("status") != "ok" or not rec.get("segments"):
            counts["none"] += 1
            continue
        counts["ok"] += 1
        d = details[vid]
        rows.append({"video_id": vid, "published": yf._parse(d["published_at"]).astimezone(yl.SEOUL).strftime("%Y-%m-%d"),
                     "title": d["title"], "transcript": excerpt(rec["segments"])})  # fmt: skip
    return pd.DataFrame(rows), counts


def user_message(item: dict, template: str) -> str:
    return (
        template.replace("{YYYY-MM-DD}", item["published"])
        .replace("{title}", item["title"])
        .replace("{transcript}", item["transcript"])
    )


def _requests(items: pd.DataFrame) -> list[dict]:
    blocks = yl.prompt_blocks(PROMPT)
    out = []
    for r in items.to_dict("records"):
        params = yl.request_params(
            {"published": "", "title": "", "tags": "", "description": ""}, blocks
        )
        params["messages"] = [{"role": "user", "content": user_message(r, blocks["user"])}]
        out.append({"custom_id": r["video_id"], "params": params})
    return out


def _paths(sample: str) -> tuple[Path, Path]:
    suffix = SAMPLES[sample][1]
    return (yl.OUT / f"ledger_transcript{suffix}.json",
            yl.OUT / f"labels_transcript{suffix}_private.parquet")  # fmt: skip


def estimate(sample: str = "watch") -> dict:
    from housing_nsi import llm

    items, counts = build_items(sample=sample)
    reqs = _requests(items)
    api = llm.client()
    tokens = [llm.count_tokens(api, r["params"]) for r in reqs]
    worst = llm.max_cost_usd(tokens, yl.MAX_TOKENS)
    return {
        **counts,
        "requests": len(reqs),
        "input_tokens": sum(tokens),
        "worst_case_usd": round(worst, 2),
    }


def submit(cap_usd: float, sample: str = "watch") -> dict:
    from housing_nsi import llm, mainbatch

    ledger_path = _paths(sample)[0]
    if ledger_path.exists():
        raise SystemExit(f"이미 제출했습니다({ledger_path.name}).")
    items, counts = build_items(sample=sample)
    reqs = _requests(items)
    api = llm.client()
    worst = llm.max_cost_usd([llm.count_tokens(api, r["params"]) for r in reqs], yl.MAX_TOKENS)
    if worst > cap_usd:
        raise SystemExit(f"최악 비용 ${worst:.2f}가 상한 ${cap_usd:.2f}를 넘어 제출하지 않습니다.")
    batch = mainbatch._create(api, reqs)
    ledger = {"batch_id": batch.id, "requests": len(reqs), "counts": counts, "cap_usd": cap_usd,
              "worst_case_usd": round(worst, 2), "submitted_at": datetime.now(UTC).isoformat()}  # fmt: skip
    ledger_path.write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    return ledger


def collect(sample: str = "watch") -> dict:
    from housing_nsi import llm

    ledger_path, labels_path = _paths(sample)
    ledger = json.loads(ledger_path.read_text())
    api = llm.client()
    batch = api.messages.batches.retrieve(ledger["batch_id"])
    if batch.processing_status != "ended":
        return {"status": batch.processing_status}
    rows, spent = [], 0.0
    for result in api.messages.batches.results(ledger["batch_id"]):
        row = {"video_id": result.custom_id, "type": result.result.type}
        if result.result.type == "succeeded":
            msg = result.result.message
            spent += llm.usage_cost(msg.usage.to_dict())
            text = next((b.text for b in msg.content if b.type == "text"), None)
            label, error = yl.parse_label(text)
            row.update(error=error, **(label or {}))
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame.to_parquet(labels_path, index=False)
    ledger.update(collected_at=datetime.now(UTC).isoformat(), spent_usd=round(spent, 4))
    ledger_path.write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    return {"status": "collected", "rows": len(frame), "spent_usd": round(spent, 2)}


def _agreement(a: pd.Series, b: pd.Series) -> dict:
    n = len(a)
    if n == 0:
        return {"n": 0}
    po = float((a == b).mean())
    p1, p2 = float(a.mean()), float(b.mean())
    pe = p1 * p2 + (1 - p1) * (1 - p2)
    kappa = (po - pe) / (1 - pe) if pe < 1 else math.nan
    lo, hi = _wilson(int((a == b).sum()), n)
    return {"n": n, "agree": round(po, 3), "wilson95": [lo, hi], "kappa": round(kappa, 3),
            "a_yes": int(a.sum()), "b_yes": int(b.sum())}  # fmt: skip


def _wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(c - w, 3), round(c + w, 3)


def _direction(x: pd.DataFrame, a: str, b: str) -> dict:
    both = x[x[f"is_forecast_{a}"] & x[f"is_forecast_{b}"]]
    both = both[
        both[f"direction_{a}"].isin(["상승", "하락", "보합"])
        & both[f"direction_{b}"].isin(["상승", "하락", "보합"])
    ]
    k = int((both[f"direction_{a}"] == both[f"direction_{b}"]).sum())
    return {
        "n": len(both),
        "agree": k,
        "wilson95": list(_wilson(k, len(both))) if len(both) else None,
    }


def compare(human_csv: Path | None = None) -> dict:
    """Headline AI (v2) vs transcript AI (v3), and the human answers vs each, on the same videos."""
    head = pd.read_parquet(yl.OUT / "labels_private.parquet")
    head = head[head["type"].eq("succeeded") & head["error"].isna()][
        ["video_id", "is_forecast", "direction"]
    ]
    tr = pd.read_parquet(yl.OUT / "labels_transcript_private.parquet")
    tr = tr[tr["type"].eq("succeeded") & tr["error"].isna()][
        ["video_id", "is_forecast", "direction"]
    ]
    x = (
        head.add_suffix("_head")
        .rename(columns={"video_id_head": "video_id"})
        .merge(tr.add_suffix("_tr").rename(columns={"video_id_tr": "video_id"}), on="video_id")
    )
    for c in ("is_forecast_head", "is_forecast_tr"):
        x[c] = x[c].astype(bool)
    out = {"headline_vs_transcript": {"is_forecast": _agreement(x["is_forecast_head"], x["is_forecast_tr"]),
                                      "direction": _direction(x, "head", "tr")}}  # fmt: skip
    if human_csv is not None and Path(human_csv).exists():
        h = pd.read_csv(human_csv, dtype=str, keep_default_na=False)
        h = h[h["is_forecast"].isin(["O", "X"])][["video_id", "is_forecast", "direction"]]
        h["is_forecast"] = h["is_forecast"].eq("O")
        y = x.merge(
            h.add_suffix("_hum").rename(columns={"video_id_hum": "video_id"}), on="video_id"
        )
        out["human_vs_transcript"] = {"is_forecast": _agreement(y["is_forecast_hum"], y["is_forecast_tr"]),
                                      "direction": _direction(y, "hum", "tr")}  # fmt: skip
        out["human_vs_headline"] = {"is_forecast": _agreement(y["is_forecast_hum"], y["is_forecast_head"]),
                                    "direction": _direction(y, "hum", "head")}  # fmt: skip
    (yl.OUT / "transcript_compare.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return out


def rescore_rows(scored: pd.DataFrame, tr: pd.DataFrame, ids: list[str]) -> dict:
    """§17.11 direction-only re-score: region, horizon, m0, realized change and baselines come from
    the frozen headline scoring; only the direction is replaced by the transcript label."""
    from scipy.stats import binomtest

    base = scored[scored["video_id"].isin(ids) & scored["status"].eq("scored")]
    ok = tr[tr["type"].eq("succeeded") & tr["error"].isna()].set_index("video_id")
    x = base.join(ok[["is_forecast", "direction"]].add_suffix("_tr"), on="video_id")
    labelled = x[x["is_forecast_tr"].notna()]
    keep = labelled[labelled["is_forecast_tr"].astype(bool) & labelled["direction_tr"].isin(["상승", "하락"])]  # fmt: skip
    head_hit = keep["hit"].astype(bool)
    tr_hit = (keep["realized"] > 0) == keep["direction_tr"].eq("상승")
    mom = keep["base_momentum"].astype(bool)
    b, c = int((head_hit & ~tr_hit).sum()), int((~head_hit & tr_hit).sum())

    def rate(s: pd.Series) -> dict:
        k = int(s.sum())
        return {"hits": k, "rate": round(k / len(s), 4) if len(s) else None,
                "wilson95": list(_wilson(k, len(s))) if len(s) else None}  # fmt: skip

    dir_same = int((keep["direction"] == keep["direction_tr"]).sum())
    return {
        "sample": len(ids),
        "scored_in_sample": int(len(base)),
        "transcript_labelled": int(len(labelled)),
        "still_forecast": int(labelled["is_forecast_tr"].astype(bool).sum()),
        "dropped_not_forecast": int((~labelled["is_forecast_tr"].astype(bool)).sum()),
        "dropped_flat_or_none": int(
            len(labelled) - len(keep) - (~labelled["is_forecast_tr"].astype(bool)).sum()
        ),
        "rescored_n": int(len(keep)),
        "direction_same": dir_same,
        "direction_same_wilson95": list(_wilson(dir_same, len(keep))) if len(keep) else None,
        "headline_hit": rate(head_hit),
        "transcript_hit": rate(tr_hit),
        "momentum_hit": rate(mom),
        "mcnemar_headline_vs_transcript": {
            "headline_only": b,
            "transcript_only": c,
            "p_exact": round(binomtest(b, b + c, 0.5).pvalue, 4) if b + c else None,
        },  # fmt: skip
    }


def rescore() -> dict:
    scored = pd.read_parquet(yl.OUT / "scored_private.parquet")
    tr = pd.read_parquet(_paths("s400")[1])
    out = rescore_rows(scored, tr, sample_ids("s400"))
    (yl.OUT / "transcript_rescore_s400.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.youtube_transcript_labels")
    parser.add_argument("command", choices=["items", "estimate", "submit", "collect", "compare", "draw", "rescore"])  # fmt: skip
    parser.add_argument("--sample", choices=sorted(SAMPLES), default="watch")
    parser.add_argument("--cap", type=float, default=None)
    parser.add_argument("--human", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.command == "draw":
        out = {"n": len(draw_m10() if args.sample == "m10" else draw_s400())}
    elif args.command == "rescore":
        out = rescore()
    elif args.command == "items":
        out = build_items(sample=args.sample)[1]
    elif args.command == "estimate":
        out = estimate(args.sample)
    elif args.command == "submit":
        if args.cap is None:
            raise SystemExit("--cap(달러 상한)이 필요합니다.")
        out = submit(args.cap, args.sample)
    elif args.command == "collect":
        out = collect(args.sample)
    else:
        out = compare(args.human)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
