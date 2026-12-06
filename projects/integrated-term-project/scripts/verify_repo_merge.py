"""Check that merging housing-nsi into one package/env left its results unchanged.

Runs only housing_nsi code, never writes into data/nsi or artifacts/nsi, never calls an
API, never trains. Records hashes and aggregate numbers only (no article text or ids).

  python scripts/verify_repo_merge.py hashes OUT.json            # SHA-256 of the frozen outputs
  python scripts/verify_repo_merge.py rerun DIR                  # index → rq2/rq5/weekly/rq6/summary/figures into DIR
  python scripts/verify_repo_merge.py infer OUT.parquet [--n 2000]   # re-score a seed-42 sample
  python scripts/verify_repo_merge.py compare-infer A.parquet B.parquet
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from housing_nsi import config

OUTPUTS = {
    "index-v1": ["monthly_private.csv", "gu_monthly_private.csv", "weekly_private.csv",
                 "summary.json"],
    "validation-v1": ["rq2.json", "rq5.json", "weekly.json", "rq6.json", "summary.json",
                      "forecasts_private.parquet"],
    "figures": ["index.png", "lead_correlation.png", "impulse_response.png",
                "forecast_improvement.png", "classifier_oot.png"],
}  # fmt: skip
SCORE_COLS = ["p_rel", "p_cur", "p_fut", "p_pos", "p_neu", "p_neg"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def frozen_dirs() -> dict[str, Path]:
    return {"index-v1": config.DATA / "index-v1", "validation-v1": config.DATA / "validation-v1",
            "figures": config.ARTIFACTS / "figures"}  # fmt: skip


def content_sha256(path: Path) -> str:
    """File hash, except JSON and parquet. The validation JSONs stamp ``created_at`` at write
    time, so they are hashed without that one top-level key (canonical dump, every other value
    kept). Parquet files embed the writing ``pandas_version`` in their schema metadata, so they
    are hashed as Arrow IPC of the table with schema metadata dropped (all columns, types, rows)."""
    if path.suffix == ".parquet":
        import pyarrow as pa
        import pyarrow.parquet as pq

        table = pq.read_table(path).replace_schema_metadata(None)
        sink = pa.BufferOutputStream()
        with pa.ipc.new_stream(sink, table.schema) as writer:
            writer.write_table(table)
        return hashlib.sha256(sink.getvalue().to_pybytes()).hexdigest()
    if path.suffix != ".json":
        return sha256(path)
    data = json.loads(path.read_text())
    if isinstance(data, dict):
        data.pop("created_at", None)
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def hashes(dirs: dict[str, Path]) -> dict[str, dict[str, str]]:
    return {f"{k}/{n}": {"file": sha256(dirs[k] / n), "content": content_sha256(dirs[k] / n)}
            for k, names in OUTPUTS.items() for n in names if (dirs[k] / n).is_file()}  # fmt: skip


def rerun(out: Path) -> dict:
    from housing_nsi import analysis, evaluate, figures, score
    from housing_nsi import validate as v

    out = out.resolve()
    if any(out.is_relative_to(d.resolve()) for d in (config.DATA, config.ARTIFACTS)):
        raise SystemExit("재실행 출력은 data/nsi·artifacts/nsi 밖의 임시 폴더여야 합니다.")
    dirs = {"index-v1": out / "index-v1", "validation-v1": out / "validation-v1",
            "figures": out / "figures"}  # fmt: skip
    score.INDEX_DIR, v.OUT_DIR, figures.FIG_DIR = dirs["index-v1"], dirs["validation-v1"], dirs["figures"]
    score.build_index(evaluate.load_freeze())
    analysis.rq2()
    analysis.rq5()
    analysis.weekly()
    analysis.rq6(n_jobs=6, placebo=True)
    analysis.summary()
    figures.make_all()
    return hashes(dirs)


def infer(out: Path, n: int) -> dict:
    """Re-score a fixed sample with the frozen checkpoints, same helpers and device as score.py."""
    from housing_nsi import classify, evaluate, score

    freeze = evaluate.load_freeze()
    stored = pd.read_parquet(score.SCORES_FILE)
    corpus = pd.read_parquet(score.CORPUS_FILE, columns=["article_id", "text"])
    if not stored.article_id.equals(corpus.article_id):
        raise ValueError("점수와 코퍼스 순서가 다릅니다.")
    rows = np.sort(np.random.default_rng(42).choice(len(stored), size=n, replace=False))
    texts = corpus.text.iloc[rows].reset_index(drop=True)
    result = pd.DataFrame({"row": rows})
    for task in ("relevance", "sentiment", "time"):
        path = classify.MODELS_DIR / freeze["models"][task]["run"]
        if classify.sha256(path / "model.safetensors") != freeze["models"][task]["sha256"]:
            raise ValueError(f"{task} 가중치 해시가 동결 기록과 다릅니다.")
        model, tok = classify.load_finetuned(path)
        if task == "time":
            keep = np.flatnonzero(stored.p_rel.to_numpy()[rows] >= float(freeze["tau"]))
            proba = np.full((n, 2), np.nan, dtype=np.float32)
            ids = classify.encode(tok, texts.iloc[keep])
            proba[keep] = classify.to_proba(task, classify.predict_logits(model, tok, ids=ids))
        else:
            ids = classify.encode(tok, texts)
            proba = classify.to_proba(task, classify.predict_logits(model, tok, ids=ids))
            if task == "relevance":
                proba = proba[:, 1:2]
        for j, col in enumerate(score.TASK_COLUMNS[task]):
            result[col] = proba[:, j]
        del model
    out.parent.mkdir(parents=True, exist_ok=True)
    result.to_parquet(out, index=False)
    import torch
    import transformers

    return {"n": n, "device": str(classify._device()), "torch": torch.__version__,
            "transformers": transformers.__version__}  # fmt: skip


def _labels(frame: pd.DataFrame, tau: float) -> pd.DataFrame:
    from housing_nsi import index

    return index.article_labels(frame[SCORE_COLS].reset_index(drop=True), tau)


def compare(a: pd.DataFrame, b: pd.DataFrame, tau: float) -> dict:
    diff = (a[SCORE_COLS].to_numpy(dtype=float) - b[SCORE_COLS].to_numpy(dtype=float))
    nan_mismatch = int((np.isnan(a[SCORE_COLS].to_numpy(dtype=float))
                        != np.isnan(b[SCORE_COLS].to_numpy(dtype=float))).sum())  # fmt: skip
    la, lb = _labels(a, tau), _labels(b, tau)
    same = {c: float((la[c].fillna("-") == lb[c].fillna("-")).mean())
            for c in ("relevant", "time", "sentiment")}  # fmt: skip
    return {"max_abs_prob_diff": float(np.nanmax(np.abs(diff))),
            "mean_abs_prob_diff": float(np.nanmean(np.abs(diff))),
            "nan_pattern_mismatch": nan_mismatch, "label_agreement": same,
            "all_labels_identical": all(v == 1.0 for v in same.values())}  # fmt: skip


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("hashes").add_argument("out", type=Path)
    sub.add_parser("rerun").add_argument("dir", type=Path)
    inf = sub.add_parser("infer")
    inf.add_argument("out", type=Path)
    inf.add_argument("--n", type=int, default=2000)
    cmp_ = sub.add_parser("compare-infer")
    cmp_.add_argument("a", type=Path)
    cmp_.add_argument("b", type=Path)
    args = p.parse_args(argv)
    if args.cmd == "hashes":
        res = hashes(frozen_dirs())
        args.out.write_text(json.dumps(res, indent=1))
    elif args.cmd == "rerun":
        res = rerun(args.dir)
        (args.dir / "hashes.json").write_text(json.dumps(res, indent=1))
    elif args.cmd == "infer":
        res = infer(args.out, args.n)
        args.out.with_suffix(".json").write_text(json.dumps(res, indent=1))
    else:
        from housing_nsi import evaluate, score

        tau = float(evaluate.load_freeze()["tau"])
        frames = []
        for path in (args.a, args.b):
            if path.name == "stored":
                frames.append(None)
            else:
                frames.append(pd.read_parquet(path))
        if frames[0] is None:
            stored = pd.read_parquet(score.SCORES_FILE, columns=SCORE_COLS)
            frames[0] = stored.iloc[frames[1].row.to_numpy()].reset_index(drop=True)
        res = compare(frames[0], frames[1], tau)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
