"""Study v2 §17.12: hidden-forecast rate among uploads the title keyword filter excluded (paid; after approval).

    python -m housing_workbench.youtube_noncandidate draw
    python -m housing_workbench.youtube_noncandidate estimate
    python -m housing_workbench.youtube_noncandidate submit --cap 2
    python -m housing_workbench.youtube_noncandidate collect
    python -m housing_workbench.youtube_noncandidate report

Prompt v2 and settings as §17.3. Inputs: publish date, title, the upload listing's description
(first 1,500 chars); the listing has no tags, so tags are "없음". AI labels only; outputs stay in
git-ignored ``data/processed/youtube-predictions-v1/`` (``*noncand*``).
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

N, SEED = 500, 20261210
SAMPLE = "noncand_sample500_private.json"
LEDGER = "ledger_noncand.json"
LABELS = "labels_noncand_private.parquet"
SCORED_REGIONS = {"서울", "서울_구", "수도권", "전국_불명"}  # §17.4


def pool(rows: list[dict], done: set[str]) -> list[dict]:
    return [r for r in rows if not yf.is_candidate(r["title"]) and r["video_id"] not in done]


def draw(
    out_dir: Path = yl.OUT, raw: Path = yf.DEFAULT_DIR, rows: list[dict] | None = None
) -> list[str]:
    path = out_dir / SAMPLE
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["video_ids"]
    done = set(pd.read_parquet(out_dir / "items_private.parquet")["video_id"])
    p = pool(yf.upload_rows(raw) if rows is None else rows, done)
    ids = pd.Series(sorted(r["video_id"] for r in p)).sample(n=N, random_state=SEED).tolist()
    payload = {"video_ids": ids, "n": N, "seed": SEED, "pool": len(p), "drawn_at": datetime.now(UTC).isoformat()}  # fmt: skip
    path.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return ids


def items(out_dir: Path = yl.OUT, raw: Path = yf.DEFAULT_DIR) -> pd.DataFrame:
    ids = json.loads((out_dir / SAMPLE).read_text(encoding="utf-8"))["video_ids"]
    by_id = {r["video_id"]: r for r in yf.upload_rows(raw)}
    out = []
    for vid in ids:
        r = by_id[vid]
        out.append({"video_id": vid,
                    "published": yf._parse(r["published_at"]).astimezone(yl.SEOUL).strftime("%Y-%m-%d"),
                    "title": r["title"], "tags": "없음",
                    "description": (r.get("description") or "")[: yl.DESCRIPTION_CHARS] or "없음"})  # fmt: skip
    return pd.DataFrame(out)


def _requests(frame: pd.DataFrame) -> list[dict]:
    blocks = yl.prompt_blocks()
    return [{"custom_id": r["video_id"], "params": yl.request_params(r, blocks)} for r in frame.to_dict("records")]  # fmt: skip


def estimate() -> dict:
    from housing_nsi import llm

    reqs = _requests(items())
    api = llm.client()
    tokens = [llm.count_tokens(api, r["params"]) for r in reqs]
    return {"requests": len(reqs), "input_tokens": sum(tokens),
            "worst_case_usd": round(llm.max_cost_usd(tokens, yl.MAX_TOKENS), 2)}  # fmt: skip


def submit(cap_usd: float) -> dict:
    from housing_nsi import llm, mainbatch

    ledger_path = yl.OUT / LEDGER
    if ledger_path.exists():
        raise SystemExit(f"이미 제출했습니다({LEDGER}).")
    reqs = _requests(items())
    api = llm.client()
    worst = llm.max_cost_usd([llm.count_tokens(api, r["params"]) for r in reqs], yl.MAX_TOKENS)
    if worst > cap_usd:
        raise SystemExit(f"최악 비용 ${worst:.2f}가 상한 ${cap_usd:.2f}를 넘어 제출하지 않습니다.")
    batch = mainbatch._create(api, reqs)
    ledger = {"batch_id": batch.id, "requests": len(reqs), "cap_usd": cap_usd,
              "worst_case_usd": round(worst, 2), "submitted_at": datetime.now(UTC).isoformat()}  # fmt: skip
    ledger_path.write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    return ledger


def collect() -> dict:
    from housing_nsi import llm

    ledger_path = yl.OUT / LEDGER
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
    pd.DataFrame(rows).to_parquet(yl.OUT / LABELS, index=False)
    ledger.update(collected_at=datetime.now(UTC).isoformat(), spent_usd=round(spent, 4))
    ledger_path.write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    return {"status": "collected", "rows": len(rows), "spent_usd": round(spent, 2)}


def _wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - w, 4), round(c + w, 4)]


def report_rows(labels: pd.DataFrame, pool_n: int) -> dict:
    ok = labels[labels["type"].eq("succeeded") & labels["error"].isna()]
    n = len(ok)
    fc = ok["is_forecast"].astype(bool)
    scorable = fc & ok["direction"].isin(["상승", "하락"]) & ok["region"].isin(SCORED_REGIONS)

    def share(mask: pd.Series) -> dict:
        k = int(mask.sum())
        lo, hi = _wilson(k, n)
        return {"k": k, "rate": round(k / n, 4), "wilson95": [lo, hi],
                "pool_estimate": [round(lo * pool_n), round(k / n * pool_n), round(hi * pool_n)]}  # fmt: skip

    s = share(scorable)
    return {"labelled": n, "failed": int(len(labels) - n), "pool": pool_n,
            "forecast": share(fc), "scorable": s,
            "direction": ok.loc[fc, "direction"].value_counts().to_dict(),
            "expand_rule_2pct_met": s["rate"] >= 0.02}  # fmt: skip


def report() -> dict:
    pool_n = json.loads((yl.OUT / SAMPLE).read_text(encoding="utf-8"))["pool"]
    out = report_rows(pd.read_parquet(yl.OUT / LABELS), pool_n)
    (yl.OUT / "noncand_report.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.youtube_noncandidate")
    parser.add_argument("command", choices=["draw", "estimate", "submit", "collect", "report",
                                            "submit-part", "collect-part", "rescore"])  # fmt: skip
    parser.add_argument("--cap", type=float, default=None)
    parser.add_argument("--part", type=int, default=None)
    args = parser.parse_args(argv)
    if args.command in ("submit-part", "collect-part") and args.part is None:
        raise SystemExit("--part가 필요합니다.")
    if args.command == "submit-part":
        out = submit_part(args.part)
    elif args.command == "collect-part":
        out = collect_part(args.part)
    elif args.command == "rescore":
        out = rescore_extended()
    elif args.command == "draw":
        out = {"n": len(draw())}
    elif args.command == "estimate":
        out = estimate()
    elif args.command == "submit":
        if args.cap is None:
            raise SystemExit("--cap(달러 상한)이 필요합니다.")
        out = submit(args.cap)
    elif args.command == "collect":
        out = collect()
    else:
        out = report()
    print(json.dumps(out, ensure_ascii=False))
    return 0


# -- §17.12 supplement: full expansion in parts, then exploratory re-score --------------------

PART_SEED, PART_SIZE, PART_CAP = 20261210, 13000, 100.0


def pool_items(out_dir: Path = yl.OUT, raw: Path = yf.DEFAULT_DIR) -> pd.DataFrame:
    done = set(pd.read_parquet(out_dir / "items_private.parquet")["video_id"])
    out = []
    for r in pool(yf.upload_rows(raw), done):
        out.append({"video_id": r["video_id"], "channel_id": r["channel_id"],
                    "published": yf._parse(r["published_at"]).astimezone(yl.SEOUL).strftime("%Y-%m-%d"),
                    "title": r["title"], "tags": "없음",
                    "description": (r.get("description") or "")[: yl.DESCRIPTION_CHARS] or "없음"})  # fmt: skip
    return pd.DataFrame(out).sort_values("video_id").reset_index(drop=True)


def part_ids(frame: pd.DataFrame, sample: list[str], part: int) -> list[str]:
    rest = frame.loc[~frame["video_id"].isin(set(sample)), "video_id"].sort_values()
    shuffled = rest.sample(frac=1, random_state=PART_SEED).tolist()
    return shuffled[(part - 1) * PART_SIZE : part * PART_SIZE]


def submit_part(part: int) -> dict:
    from housing_nsi import llm, mainbatch

    ledger_path = yl.OUT / f"ledger_noncand_part{part}.json"
    if ledger_path.exists():
        raise SystemExit(f"이미 제출했습니다({ledger_path.name}).")
    frame = pool_items()
    sample = json.loads((yl.OUT / SAMPLE).read_text(encoding="utf-8"))["video_ids"]
    ids = set(part_ids(frame, sample, part))
    if not ids:
        raise SystemExit(f"묶음 {part}는 비어 있습니다.")
    reqs = _requests(frame[frame["video_id"].isin(ids)])
    tokens = llm.count_all(reqs, workers=8)
    worst = llm.max_cost_usd(list(tokens.values()), yl.MAX_TOKENS)
    if worst > PART_CAP:
        raise SystemExit(f"최악 비용 ${worst:.2f}가 상한 ${PART_CAP:.2f}를 넘어 제출하지 않습니다.")
    batch = mainbatch._create(llm.client(), reqs)
    ledger = {"batch_id": batch.id, "part": part, "requests": len(reqs), "cap_usd": PART_CAP,
              "worst_case_usd": round(worst, 2), "submitted_at": datetime.now(UTC).isoformat()}  # fmt: skip
    ledger_path.write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    return ledger


def collect_part(part: int) -> dict:
    from housing_nsi import llm

    ledger_path = yl.OUT / f"ledger_noncand_part{part}.json"
    ledger = json.loads(ledger_path.read_text())
    api = llm.client()
    batch = api.messages.batches.retrieve(ledger["batch_id"])
    if batch.processing_status != "ended":
        return {"part": part, "status": batch.processing_status}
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
    pd.DataFrame(rows).to_parquet(
        yl.OUT / f"labels_noncand_part{part}_private.parquet", index=False
    )
    ledger.update(collected_at=datetime.now(UTC).isoformat(), spent_usd=round(spent, 4))
    ledger_path.write_text(json.dumps(ledger, indent=1), encoding="utf-8")
    return {"part": part, "status": "collected", "rows": len(rows), "spent_usd": round(spent, 2)}


def extended_scores(main_forecasts: pd.DataFrame, new_forecasts: pd.DataFrame, index: dict, outlook: dict) -> dict:  # fmt: skip
    from housing_workbench import youtube_forecast_score as ys

    out = {}
    for name, frame in (("A_extended_all", pd.concat([main_forecasts, new_forecasts], ignore_index=True)),
                        ("B_expansion_only", new_forecasts)):  # fmt: skip
        s12 = ys.score_rows(frame, index, outlook)
        s6 = ys.score_rows(frame, index, outlook, default_h=ys.SENSITIVITY_H)
        out[name] = {"forecasts": int(len(frame)), "status": s12["status"].value_counts().to_dict(),
                     "main_default_h12": ys.summarize(s12),
                     "sensitivity_default_h6": {k: v for k, v in ys.summarize(s6).items() if k.startswith("vs_") or k == "scored"},
                     "aggregate_signal": ys.aggregate_signal(s12, index)}  # fmt: skip
    return out


def rescore_extended(parts: int = 5) -> dict:
    from housing_workbench import youtube_forecast_score as ys

    missing = [k for k in range(1, parts + 1) if not (yl.OUT / f"labels_noncand_part{k}_private.parquet").exists()]  # fmt: skip
    if missing:
        raise SystemExit(f"아직 안 들어온 묶음: {missing} (모든 묶음 전에는 채점하지 않음)")
    labels = pd.concat([pd.read_parquet(yl.OUT / LABELS)]
                       + [pd.read_parquet(yl.OUT / f"labels_noncand_part{k}_private.parquet") for k in range(1, parts + 1)],
                       ignore_index=True)  # fmt: skip
    new = pool_items().merge(labels, on="video_id", how="inner")
    new = new[new["type"].eq("succeeded") & new["error"].isna() & new["is_forecast"].astype(bool)]
    main = pd.read_parquet(yl.OUT / "items_private.parquet").merge(
        pd.read_parquet(yl.OUT / "labels_private.parquet"), on="video_id", how="left"
    )
    main = main[
        main["type"].eq("succeeded") & main["error"].isna() & main["is_forecast"].astype(bool)
    ]
    index, outlook = ys.load_kb()
    out = {
        "labels_total": int(len(labels)),
        "labels_ok": int(
            (labels["type"].eq("succeeded") & labels["error"].isna()).sum()
        ),  # fmt: skip
        **extended_scores(main, new, index, outlook),
    }
    (yl.OUT / "extended_summary_private.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")  # fmt: skip
    return out


if __name__ == "__main__":
    sys.exit(main())
