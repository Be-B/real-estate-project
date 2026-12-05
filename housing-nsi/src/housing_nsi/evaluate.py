"""Out-of-time evaluation and freeze of the local classifiers (protocol §5, RQ1, §13-5..7).

Two evaluation sets, always named by who labelled them:
  * "AI(claude-opus-5-5) 기준" — AI gold OOT 210 (as sampled, and stratum-population weighted);
  * "LLM(claude-sonnet-5-5) 기준" — the main batch OOT split (3,000).
Time and sentiment are scored on items the evaluation label calls 포함 (task-wise, BOK Box 2).
Only aggregates go to ``evaluation.json``; per-item predictions stay private.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from housing_nsi import agreement, classify, config
from housing_nsi.annotate import SENTIMENT

AI_GOLD = "ai:claude-opus-5-5"
AI_BASIS = "AI(claude-opus-5-5) 기준"
LLM_BASIS = "LLM(claude-sonnet-5-5) 기준"
GOLD_PARTS = [config.GOLD_DIR / "ai_labels" / f"opus_part{k}.csv" for k in (1, 2, 3)]
EVAL_FILE = classify.MODELS_DIR / "evaluation.json"
FREEZE_FILE = classify.MODELS_DIR / "freeze.json"
PRED_FILE = classify.MODELS_DIR / "predictions_private.parquet"
H1A_RECALL = 0.85

log = logging.getLogger("housing_nsi.evaluate")


def load_gold() -> pd.DataFrame:
    from housing_nsi import score

    key = pd.read_csv(config.GOLD_DIR / "key_private.csv", dtype=str)
    labels, _ = agreement.read_ai_parts(GOLD_PARTS, set(key.id))
    gold = key.merge(labels, on="id", validate="one_to_one")
    corpus = pd.read_parquet(score.CORPUS_FILE, columns=["article_id", "text"])
    gold = gold.merge(corpus, on="article_id", how="left", validate="one_to_one")
    if gold.text.isna().any():
        raise ValueError("골드 기사 일부가 코퍼스에 없습니다.")
    majority = pd.read_csv(config.DATA / "pilot-v1" / "majority_private.csv", dtype=str)
    majority = majority.rename(columns={c: f"llm_{c}" for c in ("relevance", "time", "sentiment")})
    return gold.merge(majority[["id", "llm_relevance", "llm_time", "llm_sentiment"]], on="id",
                      how="left")  # fmt: skip


def task_scores(truth: pd.DataFrame, pred: pd.DataFrame, weights=None) -> dict:
    """truth/pred columns: relevance (bool), time, sentiment; time/sentiment on truth-포함."""
    out = {"relevance": classify.binary_metrics(truth.relevance, pred.relevance, weights)}
    inc = truth.relevance.to_numpy(bool)
    w = None if weights is None else np.asarray(weights)[inc]
    t_true, t_pred = truth.time.to_numpy(object)[inc], pred.time.to_numpy(object)[inc]
    ok = pd.notna(t_pred) & pd.notna(t_true)
    out["time"] = classify.time_metrics(t_true[ok], t_pred[ok], None if w is None else w[ok])
    s_true, s_pred = truth.sentiment.to_numpy(object)[inc], pred.sentiment.to_numpy(object)[inc]
    ok = pd.notna(s_pred) & pd.notna(s_true)
    out["sentiment"] = classify.multiclass_metrics(s_true[ok], s_pred[ok], SENTIMENT,
                                                   None if w is None else w[ok])  # fmt: skip
    return out


def _label_frame(relevance, time, sentiment) -> pd.DataFrame:
    return pd.DataFrame({"relevance": np.asarray(relevance, bool), "time": time,
                         "sentiment": sentiment})  # fmt: skip


def _predict_all(texts: list[str], runs: dict) -> dict:
    """Probabilities of the three selected KLUE models for ``texts``."""
    out = {}
    for task, run in runs.items():
        model, tok = classify.load_finetuned(classify.MODELS_DIR / run)
        out[task] = classify.to_proba(task, classify.predict_logits(model, tok, texts))
        del model
    return out


def _labels_from(proba: dict, tau: float) -> pd.DataFrame:
    rel = proba["relevance"][:, 1] >= tau
    time = classify.decode_time(proba["time"][:, 0], proba["time"][:, 1])
    sent = np.asarray(SENTIMENT, dtype=object)[proba["sentiment"].argmax(axis=1)]
    return _label_frame(rel, time, sent)


def run_evaluation() -> dict:
    chosen = classify.select_runs()
    runs = {task: f"{task}-{info['loss']}" for task, info in chosen.items()}
    frame = classify.load_labelled()
    gold = load_gold()
    valid = frame.loc[frame.split.eq("validation")].reset_index(drop=True)
    oot = frame.loc[frame.split.eq("oot")].reset_index(drop=True)

    # τ (§4 ③) from the validation split, KLUE relevance model.
    model, tok = classify.load_finetuned(classify.MODELS_DIR / runs["relevance"])
    valid_ids = classify.encode(tok, valid.text)
    p_valid = classify.to_proba("relevance", classify.predict_logits(model, tok, ids=valid_ids))
    logits32 = classify.predict_logits(model, tok, ids=valid_ids, fp16=False)
    p_valid32 = classify.to_proba("relevance", logits32)
    del model
    y_valid = valid.relevance.eq("포함").to_numpy()
    tau = classify.choose_tau(y_valid, p_valid[:, 1])
    fp16_check = {
        "relevance_valid_items": int(len(valid)),
        "max_abs_diff_p_include": float(np.max(np.abs(p_valid[:, 1] - p_valid32[:, 1]))),
        "decision_agreement_at_tau": float(np.mean((p_valid[:, 1] >= tau["tau"])
                                                   == (p_valid32[:, 1] >= tau["tau"]))),
    }  # fmt: skip

    texts = {"oot": oot.text.tolist(), "gold": gold.text.tolist()}
    proba = {name: _predict_all(t, runs) for name, t in texts.items()}
    klue = {name: _labels_from(p, tau["tau"]) for name, p in proba.items()}

    # TF-IDF + logistic baselines (§13-5).
    baseline, base_info = {"oot": {}, "gold": {}}, {}
    for task in ("relevance", "time", "sentiment"):
        vec, models, c, history = classify.tfidf_baseline(frame, task)
        base_info[task] = {"C": c, "validation": history}
        if task == "relevance":
            pv = classify.tfidf_proba(vec, models, task, valid.text)[:, 1]
            base_info["tau"] = classify.choose_tau(y_valid, pv)
        for name, t in texts.items():
            baseline[name][task] = classify.tfidf_proba(vec, models, task, t)
    base = {name: _labels_from(p, base_info["tau"]["tau"]) for name, p in baseline.items()}

    llm_truth = _label_frame(oot.relevance.eq("포함"), oot.time, oot.sentiment)
    gold_truth = _label_frame(gold.relevance.eq("포함"), gold.time, gold.sentiment)
    annot = _label_frame(gold.llm_relevance.eq("포함"),
                         gold.llm_time.where(gold.llm_relevance.eq("포함")),
                         gold.llm_sentiment.where(gold.llm_relevance.eq("포함")))  # fmt: skip
    population = json.loads((config.GOLD_DIR / "summary.json").read_text())
    population = population["population_by_period_stratum"]

    def gold_tables(period: str) -> dict:
        mask = gold.period.eq(period).to_numpy()
        w = classify.stratum_weights(gold.stratum[mask].reset_index(drop=True), population, period)
        t = gold_truth[mask].reset_index(drop=True)
        rows = {}
        for name, pred in (("klue", klue["gold"]), ("tfidf", base["gold"]),
                           ("llm_annotator_majority", annot)):  # fmt: skip
            p = pred[mask].reset_index(drop=True)
            rows[name] = {"sample": task_scores(t, p), "population_weighted": task_scores(t, p, w)}
        return rows

    oot_gold = gold_tables("oot")
    # H1b: paired bootstrap of sentiment macro-F1 (KLUE − TF-IDF) on AI-gold OOT 포함 items.
    mask = (gold.period.eq("oot") & gold.relevance.eq("포함")).to_numpy()

    def macro(t, p):
        return classify.multiclass_metrics(t, p, SENTIMENT)["macro_f1"]

    h1b = classify.paired_bootstrap_diff(macro, gold.sentiment.to_numpy(object)[mask],
                                         klue["gold"].sentiment.to_numpy(object)[mask],
                                         base["gold"].sentiment.to_numpy(object)[mask])  # fmt: skip
    h1a_recall = oot_gold["klue"]["sample"]["relevance"]["recall"]
    h1b_ok = h1b["ci95"][0] > 0
    result = {
        "created_at": datetime.now(UTC).isoformat(),
        "protocol": "docs/protocol.md §5, RQ1; §12 (AI gold), §13-3..7",
        "exploratory": True,
        "selected": chosen,
        "runs": runs,
        "tau": tau,
        "fp16_vs_fp32": fp16_check,
        "baseline": base_info,
        "llm_oot": {
            "basis": LLM_BASIS,
            "n": int(len(oot)),
            "klue": task_scores(llm_truth, klue["oot"]),
            "tfidf": task_scores(llm_truth, base["oot"]),
            "klue_relevance_average_precision": classify.average_precision(
                llm_truth.relevance, proba["oot"]["relevance"][:, 1]
            ),
        },  # fmt: skip
        "ai_gold_oot": {
            "basis": AI_BASIS,
            "labeler": AI_GOLD,
            "n": int(gold.period.eq("oot").sum()),
            **oot_gold,
        },  # fmt: skip
        "ai_gold_train": {
            "basis": AI_BASIS,
            "n": int(gold.period.eq("train").sum()),
            **gold_tables("train"),
        },  # fmt: skip
        "rq1": {
            "basis": AI_BASIS,
            "H1a": {
                "recall_include": h1a_recall,
                "threshold": H1A_RECALL,
                "verdict": "지지" if h1a_recall >= H1A_RECALL else "기각",
                "bok_reference": 0.906,
            },  # fmt: skip
            "H1b": h1b | {"verdict": "지지" if h1b_ok else "기각(CI 하한 ≤ 0)"},
            "time_bok_reference": {"current_accuracy": 0.876, "future_accuracy": 0.789},
        },
    }
    classify.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    EVAL_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    private = pd.concat([
        pd.DataFrame({"set": "oot", "item": oot.custom_id,
                      "p_rel": proba["oot"]["relevance"][:, 1]}),
        pd.DataFrame({"set": "gold", "item": gold.id, "p_rel": proba["gold"]["relevance"][:, 1]}),
    ])  # fmt: skip
    private.to_parquet(PRED_FILE, index=False)
    return result


def freeze() -> dict:
    """§5 freeze: weight hashes, τ and chosen losses, written before any KB join."""
    evaluation = json.loads(EVAL_FILE.read_text())
    models = {}
    for task, run in evaluation["runs"].items():
        path = classify.MODELS_DIR / run / "model.safetensors"
        models[task] = {"run": run, "loss": evaluation["selected"][task]["loss"],
                        "sha256": classify.sha256(path)}  # fmt: skip
    record = {"created_at": datetime.now(UTC).isoformat(), "tau": evaluation["tau"]["tau"],
              "models": models, "base_model": {"id": classify.MODEL_ID,
                                               "revision": classify.MODEL_REVISION}}  # fmt: skip
    FREEZE_FILE.write_text(json.dumps(record, ensure_ascii=False, indent=1))
    return record


def load_freeze(path: Path = FREEZE_FILE) -> dict:
    return json.loads(Path(path).read_text())


def tau_preview(run: str = "relevance-ce") -> dict:
    """τ by the §4 ③ rule on the validation split, before the full evaluation (used to start the
    time pass early; ``run_evaluation`` recomputes it and the score merge checks they agree)."""
    frame = classify.load_labelled()
    valid = frame.loc[frame.split.eq("validation")].reset_index(drop=True)
    model, tok = classify.load_finetuned(classify.MODELS_DIR / run)
    p = classify.to_proba("relevance", classify.predict_logits(model, tok, valid.text))[:, 1]
    result = classify.choose_tau(valid.relevance.eq("포함").to_numpy(), p)
    (classify.MODELS_DIR / "tau_preview.json").write_text(json.dumps(result, indent=1))
    return result
