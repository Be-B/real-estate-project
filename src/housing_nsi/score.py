"""Score the full corpus with the frozen classifiers (protocol §4 ③④⑥, §13-8).

Every article gets P(포함) and sentiment probabilities; articles with P(포함) ≥ τ also get the
two time probabilities. Work runs in 20,000-article chunks written to git-ignored
``data/scores-v1/chunks``; a rerun skips chunks already on disk (resume after a crash).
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


def chunk_path(k: int):
    return CHUNK_DIR / f"part-{k:03d}.parquet"


def score_corpus(freeze: dict) -> dict:
    from housing_nsi import classify

    tau = float(freeze["tau"])
    texts = pd.read_parquet(CORPUS_FILE, columns=["article_id", "text"])
    n_chunks = int(np.ceil(len(texts) / CHUNK))
    CHUNK_DIR.mkdir(parents=True, exist_ok=True)
    models = {}
    for task in ("relevance", "time", "sentiment"):
        path = classify.MODELS_DIR / freeze["models"][task]["run"]
        digest = classify.sha256(path / "model.safetensors")
        if digest != freeze["models"][task]["sha256"]:
            raise ValueError(f"{task} 가중치 해시가 동결 기록과 다릅니다.")
        models[task] = classify.load_finetuned(path)
    started, done = time.time(), 0
    for k in range(n_chunks):
        if chunk_path(k).is_file():
            continue
        part = texts.iloc[k * CHUNK : (k + 1) * CHUNK]
        model, tok = models["relevance"]
        ids = classify.encode(tok, part.text)
        p_rel = classify.to_proba("relevance", classify.predict_logits(model, tok, ids=ids))[:, 1]
        model, tok = models["sentiment"]
        sent = classify.to_proba("sentiment", classify.predict_logits(model, tok, ids=ids))
        keep = np.flatnonzero(p_rel >= tau)
        times = np.full((len(part), 2), np.nan, dtype=np.float32)
        if len(keep):
            model, tok = models["time"]
            logits = classify.predict_logits(model, tok, ids=[ids[i] for i in keep])
            times[keep] = classify.to_proba("time", logits)
        out = pd.DataFrame({"article_id": part.article_id.to_numpy(), "p_rel": p_rel,
                            "p_cur": times[:, 0], "p_fut": times[:, 1], "p_pos": sent[:, 0],
                            "p_neu": sent[:, 1], "p_neg": sent[:, 2]})  # fmt: skip
        tmp = chunk_path(k).with_suffix(".tmp")
        out.to_parquet(tmp, index=False)
        tmp.rename(chunk_path(k))
        done += 1
        rate = done * CHUNK / (time.time() - started)
        log.info("chunk %d/%d kept %d rate %.0f art/s eta %.0f min", k + 1, n_chunks, len(keep),
                 rate, (n_chunks - k - 1) * CHUNK / rate / 60)  # fmt: skip
        try:
            import torch

            torch.mps.empty_cache()
        except Exception:  # noqa: BLE001
            pass
    parts = [pd.read_parquet(chunk_path(k)) for k in range(n_chunks)]
    scores = pd.concat(parts, ignore_index=True)
    if len(scores) != len(texts) or not scores.article_id.equals(texts.article_id):
        raise ValueError("점수 청크가 코퍼스와 맞지 않습니다.")
    scores.to_parquet(SCORES_FILE, index=False)
    summary = {"articles": len(scores), "relevant": int((scores.p_rel >= tau).sum()), "tau": tau,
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
