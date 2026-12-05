"""Score the full corpus with the frozen classifiers (protocol §4 ③④⑥, §13-8).

Every article gets P(포함) and sentiment probabilities; articles with P(포함) ≥ τ also get the
two time probabilities. Each task is a separate pass in 20,000-article chunks under git-ignored
``data/scores-v1/chunks/<task>``; a rerun skips chunks on disk (resume after a crash). The
relevance model has a single candidate, so its pass may run before the freeze; the merge step
checks every pass against the frozen run names and weight hashes.
"""

from __future__ import annotations

import json
import logging
import time

import numpy as np
import pandas as pd

from housing_nsi import config

SCORES_DIR = config.DATA / "scores-v1"
CORPUS_FILE = SCORES_DIR / "corpus_private.parquet"
CHUNK_DIR = SCORES_DIR / "chunks"
SCORES_FILE = SCORES_DIR / "scores_private.parquet"
CHUNK = 20_000
SCORE_COLUMNS = ["p_rel", "p_cur", "p_fut", "p_pos", "p_neu", "p_neg"]

log = logging.getLogger("housing_nsi.score")


def prepare_corpus() -> dict:
    """Corpus (load_corpus rules) with model text, title and location entities, once."""
    from housing_nsi import corpus

    if CORPUS_FILE.is_file():
        frame = pd.read_parquet(CORPUS_FILE, columns=["article_id", "month"])
        return {"articles": len(frame), "cached": True}
    articles = corpus.load_corpus()
    SCORES_DIR.mkdir(parents=True, exist_ok=True)
    columns = ["article_id", "date", "month", "title", "locations", "text"]
    articles[columns].to_parquet(CORPUS_FILE, index=False)
    return {"articles": len(articles), "cached": False}


TASK_COLUMNS = {"relevance": ["p_rel"], "time": ["p_cur", "p_fut"],
                "sentiment": ["p_pos", "p_neu", "p_neg"]}  # fmt: skip


def chunk_path(task: str, k: int):
    return CHUNK_DIR / task / f"part-{k:03d}.parquet"


def _empty_cache() -> None:
    try:
        import torch

        torch.mps.empty_cache()
    except Exception:  # noqa: BLE001
        pass


def score_task(task: str, run: str, tau: float | None = None) -> dict:
    """One task over the whole corpus in resumable chunks. ``time`` scores only articles with
    P(포함) ≥ τ (from the relevance chunks). The run name and weight hash are recorded in
    ``meta.json`` and must not change between resumed passes."""
    from housing_nsi import classify

    path = classify.MODELS_DIR / run
    digest = classify.sha256(path / "model.safetensors")
    meta = {"task": task, "run": run, "sha256": digest, "tau": tau, "chunk": CHUNK}
    folder = CHUNK_DIR / task
    folder.mkdir(parents=True, exist_ok=True)
    meta_path = folder / "meta.json"
    if meta_path.is_file():
        if json.loads(meta_path.read_text()) != meta:
            raise ValueError(f"{task} 청크가 다른 모형·τ로 만들어졌습니다: {meta_path}")
    else:
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    texts = pd.read_parquet(CORPUS_FILE, columns=["article_id", "text"])
    n_chunks = int(np.ceil(len(texts) / CHUNK))
    model, tok = classify.load_finetuned(path)
    started, done = time.time(), 0
    for k in range(n_chunks):
        if chunk_path(task, k).is_file():
            continue
        part = texts.iloc[k * CHUNK : (k + 1) * CHUNK]
        out = pd.DataFrame({"article_id": part.article_id.to_numpy()})
        if task == "time":
            rel = pd.read_parquet(chunk_path("relevance", k))
            if not rel.article_id.equals(out.article_id):
                raise ValueError("관련성 청크와 기사 순서가 다릅니다.")
            keep = np.flatnonzero(rel.p_rel.to_numpy() >= tau)
            proba = np.full((len(part), 2), np.nan, dtype=np.float32)
            if len(keep):
                ids = classify.encode(tok, part.text.iloc[keep])
                proba[keep] = classify.to_proba(task, classify.predict_logits(model, tok, ids=ids))
        else:
            ids = classify.encode(tok, part.text)
            proba = classify.to_proba(task, classify.predict_logits(model, tok, ids=ids))
            if task == "relevance":
                proba = proba[:, 1:2]
        for j, col in enumerate(TASK_COLUMNS[task]):
            out[col] = proba[:, j]
        tmp = chunk_path(task, k).with_suffix(".tmp")
        out.to_parquet(tmp, index=False)
        tmp.rename(chunk_path(task, k))
        done += 1
        rate = done * len(part) / (time.time() - started)
        log.info("%s chunk %d/%d rate %.0f art/s eta %.0f min", task, k + 1, n_chunks, rate,
                 (n_chunks - k - 1) * CHUNK / rate / 60)  # fmt: skip
        _empty_cache()
    return {"task": task, "chunks": n_chunks, **meta}


def score_corpus(freeze: dict) -> dict:
    """All three tasks with the frozen runs, then one merged score file (§13-8)."""
    tau = float(freeze["tau"])
    for task in ("relevance", "sentiment", "time"):
        score_task(task, freeze["models"][task]["run"], tau if task == "time" else None)
    return merge_scores(freeze)


def merge_scores(freeze: dict) -> dict:
    tau = float(freeze["tau"])
    texts = pd.read_parquet(CORPUS_FILE, columns=["article_id"])
    n_chunks = int(np.ceil(len(texts) / CHUNK))
    merged = None
    for task in ("relevance", "time", "sentiment"):
        meta = json.loads((CHUNK_DIR / task / "meta.json").read_text())
        frozen = freeze["models"][task]
        if meta["run"] != frozen["run"] or meta["sha256"] != frozen["sha256"]:
            raise ValueError(f"{task} 점수가 동결된 모형과 다릅니다.")
        if task == "time" and meta["tau"] != tau:
            raise ValueError("시점 점수의 τ가 동결된 τ와 다릅니다.")
        part = pd.concat([pd.read_parquet(chunk_path(task, k)) for k in range(n_chunks)],
                         ignore_index=True)  # fmt: skip
        if not part.article_id.equals(texts.article_id):
            raise ValueError(f"{task} 점수 청크가 코퍼스와 맞지 않습니다.")
        merged = part if merged is None else merged.join(part.drop(columns="article_id"))
    merged.to_parquet(SCORES_FILE, index=False)
    summary = {"articles": len(merged), "relevant": int((merged.p_rel >= tau).sum()), "tau": tau,
               "chunks": n_chunks, "freeze": freeze["models"]}  # fmt: skip
    (SCORES_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


INDEX_DIR = config.DATA / "index-v1"


def build_index(freeze: dict) -> dict:
    """§6: monthly NSI/ENSI/CNSI/NSI-U + intensities, gu-month NSI, weekly NSI (private)."""
    from housing_nsi import districts, index

    tau = float(freeze["tau"])
    corpus = pd.read_parquet(CORPUS_FILE, columns=["article_id", "date", "month", "title",
                                                   "locations"])  # fmt: skip
    scores = pd.read_parquet(SCORES_FILE)
    if not scores.article_id.equals(corpus.article_id):
        raise ValueError("점수와 코퍼스의 기사 순서가 다릅니다.")
    labels = index.article_labels(scores, tau)
    labels["month"] = corpus.month.to_numpy()
    months = [p.strftime("%Y-%m") for p in pd.period_range(config.FIRST_MONTH, config.LAST_MONTH,
                                                            freq="M")]  # fmt: skip
    monthly = index.full_monthly(labels, months)
    matcher = districts.load_matcher()
    mentions = pd.Series([matcher.assign(t, loc) for t, loc in
                          zip(corpus.title, corpus.locations, strict=True)])  # fmt: skip
    gu = index.gu_monthly(labels, mentions, monthly, months, districts.DISTRICTS.values())
    gu["gu_code"] = gu.gu.map(districts.GU_CODE)
    weekly = index.weekly_index(labels, corpus.date)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    monthly.rename_axis("month").to_csv(INDEX_DIR / "monthly_private.csv")
    gu.to_csv(INDEX_DIR / "gu_monthly_private.csv", index=False)
    weekly.assign(week_end=weekly.index.end_time.normalize()).to_csv(
        INDEX_DIR / "weekly_private.csv", index_label="week"
    )
    rel = labels.relevant
    summary = {
        "tau": tau, "articles": int(len(labels)), "relevant": int(rel.sum()),
        "relevant_share": float(rel.mean()),
        "time_shares_relevant": labels.loc[rel, "time"].value_counts(normalize=True).to_dict(),
        "sentiment_shares_relevant": labels.loc[rel, "sentiment"].value_counts(normalize=True)
        .to_dict(),
        "sentiment_shares_all": labels.sentiment.value_counts(normalize=True).to_dict(),
        "months": len(months), "months_with_relevant": int(monthly.nsi_n.gt(0).sum()),
        "relevant_per_month": {"min": int(monthly.nsi_n.min()), "median": float(monthly.nsi_n.median()),
                               "max": int(monthly.nsi_n.max())},
        "articles_with_gu": float(mentions.map(len).gt(0).mean()),
        "relevant_with_gu": float(mentions[rel.to_numpy()].map(len).gt(0).mean()),
        "gu_month_rows": int(len(gu)), "gu_month_seoul_fallback": int(gu.seoul_fallback.sum()),
        "weeks": int(len(weekly)),
    }  # fmt: skip
    (INDEX_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary
