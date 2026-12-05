"""Steps ③④⑥ local classifiers (protocol §5, decisions §13-2..7).

Three fine-tuned ``klue/roberta-base`` models on the LLM labels of ``data/main-v1``:

* relevance — 2-way softmax, cross-entropy; P(포함) ≥ τ keeps an article (τ from §4 ③).
* time — two sigmoid outputs (현재, 미래) on 포함 items; MiLe (γ=1) vs focal (γ=2).
* sentiment — 3-way softmax on 포함 items; MiLe γ∈{0.5,1,2}, CE, focal, class-weighted CE.

Pure helpers (label coding, τ rule, metrics, bootstrap) import no torch, so tests stay fast.
Model weights and per-item predictions stay in git-ignored ``data/models-v1``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from housing_nsi import config
from housing_nsi.annotate import SENTIMENT, TIME
from housing_nsi.preprocess import model_text

MODEL_ID = "klue/roberta-base"
MODEL_REVISION = "02f94ba5e3fcb7e2a58a390b8639b0fac974a8da"
MAX_LENGTH = 160
LEARNING_RATE = 2e-5
BATCH_SIZE = 32
EPOCHS = 4
EVALS_PER_EPOCH = 2
WARMUP_SHARE = 0.06
WEIGHT_DECAY = 0.01
MAX_GRAD_NORM = 1.0
SEED = 42
PREDICT_BATCH = 64
TAU_GRID = tuple(round(0.1 * k, 1) for k in range(1, 10))
TAU_MIN_RECALL = 0.90
FOCAL_GAMMA = 2.0

MAIN_DIR = config.DATA / "main-v1"
MODELS_DIR = config.DATA / "models-v1"
LOG_DIR = config.DATA / "logs"

# Candidate losses per task (protocol §5, §13-4). Name -> (kind, gamma).
LOSSES = {
    "relevance": {"ce": ("ce", 0.0)},
    "time": {"mile1": ("mile", 1.0), "focal2": ("focal", FOCAL_GAMMA)},
    "sentiment": {
        "mile0.5": ("mile", 0.5),
        "mile1": ("mile", 1.0),
        "mile2": ("mile", 2.0),
        "ce": ("ce", 0.0),
        "focal2": ("focal", FOCAL_GAMMA),
        "weighted": ("weighted", 0.0),
    },
}
NUM_OUTPUTS = {"relevance": 2, "time": 2, "sentiment": 3}
# Checkpoint metric per task (§13-3): name, larger_is_better.
SELECT_METRIC = {
    "relevance": ("average_precision", True),
    "time": ("hamming_loss", False),
    "sentiment": ("macro_f1", True),
}

log = logging.getLogger("housing_nsi.classify")


# ---------------------------------------------------------------------------- label coding


def time_targets(labels) -> np.ndarray:
    """현재 → [1,0], 미래 → [0,1], 현재+미래 → [1,1] (two sigmoid outputs)."""
    labels = list(labels)
    if any(label not in TIME for label in labels):
        raise ValueError("시점 라벨은 현재·미래·현재+미래만 됩니다.")
    current = [label in ("현재", "현재+미래") for label in labels]
    future = [label in ("미래", "현재+미래") for label in labels]
    return np.column_stack([current, future]).astype(np.float32)


def decode_time(p_current, p_future, threshold: float = 0.5) -> np.ndarray:
    """§4 ④: both ≥ 0.5 → 현재+미래, only future → 미래, otherwise 현재."""
    cur = np.asarray(p_current, dtype=float) >= threshold
    fut = np.asarray(p_future, dtype=float) >= threshold
    return np.where(cur & fut, "현재+미래", np.where(fut, "미래", "현재")).astype(object)


def sentiment_ids(labels) -> np.ndarray:
    lookup = {label: k for k, label in enumerate(SENTIMENT)}
    return np.array([lookup[label] for label in labels], dtype=np.int64)


# ---------------------------------------------------------------------------- metrics


def choose_tau(y_true, p, grid=TAU_GRID, min_recall: float = TAU_MIN_RECALL) -> dict:
    """§4 ③: among τ with recall ≥ 0.90 pick max F1; if none, max recall (ties → larger τ)."""
    y_true = np.asarray(y_true).astype(bool)
    p = np.asarray(p, dtype=float)
    rows = []
    for tau in grid:
        pred = p >= tau
        tp = int(np.sum(pred & y_true))
        fp = int(np.sum(pred & ~y_true))
        fn = int(np.sum(~pred & y_true))
        recall = tp / (tp + fn) if tp + fn else 0.0
        precision = tp / (tp + fp) if tp + fp else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows.append({"tau": tau, "recall": recall, "precision": precision, "f1": f1})
    eligible = [r for r in rows if r["recall"] >= min_recall]
    if eligible:
        best = max(eligible, key=lambda r: (r["f1"], r["tau"]))
        rule = "recall>=0.90, max F1"
    else:
        best = max(rows, key=lambda r: (r["recall"], r["tau"]))
        rule = "no tau reaches recall 0.90: max recall"
    return {"tau": best["tau"], "rule": rule, "grid": rows}


def _weights(n: int, weights) -> np.ndarray:
    w = np.ones(n) if weights is None else np.asarray(weights, dtype=float)
    return w / w.sum()


def binary_metrics(y_true, y_pred, weights=None) -> dict:
    """Accuracy, precision/recall/F1 of the positive class, optionally weighted."""
    y_true = np.asarray(y_true).astype(bool)
    y_pred = np.asarray(y_pred).astype(bool)
    w = _weights(len(y_true), weights)
    tp = float(np.sum(w * (y_true & y_pred)))
    fp = float(np.sum(w * (~y_true & y_pred)))
    fn = float(np.sum(w * (y_true & ~y_pred)))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "n": int(len(y_true)),
        "accuracy": float(np.sum(w * (y_true == y_pred))),
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def multiclass_metrics(y_true, y_pred, classes, weights=None) -> dict:
    """Accuracy and macro precision/recall/F1 (BOK Box 2 table), optionally weighted."""
    y_true = np.asarray(y_true, dtype=object)
    y_pred = np.asarray(y_pred, dtype=object)
    w = _weights(len(y_true), weights)
    per = {}
    for c in classes:
        tp = float(np.sum(w * ((y_true == c) & (y_pred == c))))
        fp = float(np.sum(w * ((y_true != c) & (y_pred == c))))
        fn = float(np.sum(w * ((y_true == c) & (y_pred != c))))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per[c] = {"precision": precision, "recall": recall, "f1": f1}
    return {
        "n": int(len(y_true)),
        "accuracy": float(np.sum(w * (y_true == y_pred))),
        "macro_precision": float(np.mean([v["precision"] for v in per.values()])),
        "macro_recall": float(np.mean([v["recall"] for v in per.values()])),
        "macro_f1": float(np.mean([v["f1"] for v in per.values()])),
        "per_class": per,
    }


def time_metrics(y_true_labels, y_pred_labels, weights=None) -> dict:
    """BOK-style per-output accuracy/F1 (현재, 미래), Hamming loss and 3-way accuracy."""
    t = time_targets(y_true_labels).astype(bool)
    p = time_targets(y_pred_labels).astype(bool)
    w = _weights(len(t), weights)
    out = {"n": int(len(t))}
    for k, name in enumerate(("current", "future")):
        m = binary_metrics(t[:, k], p[:, k], weights)
        out[f"{name}_accuracy"] = m["accuracy"]
        out[f"{name}_f1"] = m["f1"]
    out["hamming_loss"] = float(np.sum(w * (t != p).mean(axis=1)))
    out["exact_accuracy"] = float(np.sum(w * (t == p).all(axis=1)))
    return out


def average_precision(y_true, scores) -> float:
    from sklearn.metrics import average_precision_score

    return float(average_precision_score(np.asarray(y_true).astype(int), scores))


def paired_bootstrap_diff(metric, y_true, pred_a, pred_b, n: int = 5000, seed: int = SEED):
    """Percentile CI of metric(a) − metric(b), resampling items with replacement."""
    y_true = np.asarray(y_true, dtype=object)
    pred_a = np.asarray(pred_a, dtype=object)
    pred_b = np.asarray(pred_b, dtype=object)
    rng = np.random.default_rng(seed)
    point = metric(y_true, pred_a) - metric(y_true, pred_b)
    draws = np.empty(n)
    for i in range(n):
        idx = rng.integers(0, len(y_true), len(y_true))
        draws[i] = metric(y_true[idx], pred_a[idx]) - metric(y_true[idx], pred_b[idx])
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"diff": float(point), "ci95": [float(lo), float(hi)], "n": int(len(y_true)),
            "draws": n, "seed": seed, "share_positive": float(np.mean(draws > 0))}  # fmt: skip


def stratum_weights(strata: pd.Series, population: dict, period: str) -> np.ndarray:
    """Inverse-sampling weights so each stratum counts by its population share."""
    counts = strata.value_counts()
    return np.array([population[f"{period}/{s}"] / counts[s] for s in strata], dtype=float)


# ---------------------------------------------------------------------------- data


@dataclass
class Split:
    texts: list[str]
    labels: pd.DataFrame  # relevance/time/sentiment columns


def load_labelled(main_dir: Path = MAIN_DIR) -> pd.DataFrame:
    """LLM labels joined to the annotator input text (protocol §13-2)."""
    labels = pd.read_parquet(main_dir / "labels_private.parquet")
    items = pd.read_parquet(main_dir / "items_private.parquet", columns=["custom_id", "title",
                                                                         "excerpt"])  # fmt: skip
    frame = labels.merge(items, on="custom_id", how="left", validate="one_to_one")
    if frame.relevance.isna().any():
        raise ValueError("본 배치 라벨에 관련성이 빠진 항목이 있습니다.")
    frame["text"] = [model_text(t, e) for t, e in zip(frame.title, frame.excerpt, strict=True)]
    return frame.drop(columns=["title", "excerpt"])


def task_frame(frame: pd.DataFrame, task: str, split: str) -> pd.DataFrame:
    scope = frame.loc[frame.split.eq(split)]
    if task != "relevance":
        scope = scope.loc[scope.relevance.eq("포함")]
    return scope.reset_index(drop=True)


def task_targets(scope: pd.DataFrame, task: str) -> np.ndarray:
    if task == "relevance":
        return scope.relevance.eq("포함").to_numpy().astype(np.int64)
    if task == "time":
        return time_targets(scope.time)
    return sentiment_ids(scope.sentiment)


def class_weights(y: np.ndarray, k: int) -> np.ndarray:
    counts = np.bincount(y, minlength=k).astype(float)
    return len(y) / (k * counts)


# ---------------------------------------------------------------------------- torch: losses


def loss_fn(kind: str, gamma: float, task: str, weights=None):
    """Return f(logits, targets) -> scalar. MiLe: Su et al. 2024 eq. 6, −(1+H(p))^γ log p_t."""
    import torch
    import torch.nn.functional as F

    if task == "time":

        def binary(logits, y):
            logp = F.logsigmoid(logits)
            log1mp = F.logsigmoid(-logits)
            nll = -(y * logp + (1 - y) * log1mp)
            p = torch.sigmoid(logits)
            if kind == "mile":
                entropy = -(p * logp + (1 - p) * log1mp)
                return ((1 + entropy) ** gamma * nll).mean()
            if kind == "focal":
                p_t = y * p + (1 - y) * (1 - p)
                return ((1 - p_t) ** gamma * nll).mean()
            if kind == "ce":
                return nll.mean()
            raise ValueError(kind)

        return binary

    weight = None if weights is None else torch.tensor(weights, dtype=torch.float32)

    def categorical(logits, y):
        logp = F.log_softmax(logits, dim=-1)
        logp_t = logp.gather(1, y[:, None]).squeeze(1)
        if kind == "ce":
            return -logp_t.mean()
        if kind == "weighted":
            return F.nll_loss(logp, y, weight=weight.to(logits.device))
        if kind == "mile":
            entropy = -(logp.exp() * logp).sum(dim=-1)
            return (-((1 + entropy) ** gamma) * logp_t).mean()
        if kind == "focal":
            return (-((1 - logp_t.exp()) ** gamma) * logp_t).mean()
        raise ValueError(kind)

    return categorical


# ---------------------------------------------------------------------------- torch: model io


def _device():
    import torch

    return "mps" if torch.backends.mps.is_available() else "cpu"


def setup_logging(name: str) -> None:
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger("housing_nsi")
    if not root.handlers:
        fmt = logging.Formatter("%(asctime)s %(message)s")
        for handler in (logging.FileHandler(LOG_DIR / f"{name}.log", encoding="utf-8"),
                        logging.StreamHandler(sys.stdout)):  # fmt: skip
            handler.setFormatter(fmt)
            root.addHandler(handler)
        root.setLevel(logging.INFO)


def load_base(num_labels: int):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL_ID, revision=MODEL_REVISION, num_labels=num_labels, dtype=torch.float32,
        use_safetensors=True,
    )  # fmt: skip
    return model, tokenizer


def load_finetuned(path: Path):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(path)
    model = AutoModelForSequenceClassification.from_pretrained(path, dtype=torch.float32)
    return model.to(_device()).eval(), tokenizer


def encode(tokenizer, texts) -> list[list[int]]:
    return tokenizer(list(texts), truncation=True, max_length=MAX_LENGTH)["input_ids"]


def _collate(ids: list[list[int]], pad_id: int):
    import torch

    width = max(len(x) for x in ids)
    input_ids = torch.full((len(ids), width), pad_id, dtype=torch.long)
    mask = torch.zeros((len(ids), width), dtype=torch.long)
    for row, seq in enumerate(ids):
        input_ids[row, : len(seq)] = torch.tensor(seq)
        mask[row, : len(seq)] = 1
    return input_ids, mask


def predict_logits(
    model, tokenizer, texts=None, ids=None, batch_size: int = PREDICT_BATCH, fp16=True
):
    """Logits in input order; length-sorted batches, fp16 autocast on MPS (§13-3)."""
    import torch

    if ids is None:
        ids = encode(tokenizer, texts)
    device = next(model.parameters()).device
    order = np.argsort([len(x) for x in ids], kind="stable")
    out = None
    was_training = model.training
    model.eval()
    with torch.inference_mode():
        for start in range(0, len(order), batch_size):
            rows = order[start : start + batch_size]
            input_ids, mask = _collate([ids[i] for i in rows], tokenizer.pad_token_id)
            with torch.autocast(
                device.type, dtype=torch.float16, enabled=fp16 and device.type == "mps"
            ):
                logits = model(input_ids=input_ids.to(device), attention_mask=mask.to(device))
            logits = logits.logits.float().cpu().numpy()
            if out is None:
                out = np.zeros((len(ids), logits.shape[1]), dtype=np.float32)
            out[rows] = logits
    if was_training:
        model.train()
    return out if out is not None else np.zeros((0, 0), dtype=np.float32)


def to_proba(task: str, logits: np.ndarray) -> np.ndarray:
    if task == "time":
        return 1 / (1 + np.exp(-logits))
    z = logits - logits.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def evaluate_task(task: str, proba: np.ndarray, targets: np.ndarray) -> dict:
    if task == "relevance":
        p = proba[:, 1]
        m = binary_metrics(targets.astype(bool), p >= 0.5)
        m["average_precision"] = average_precision(targets, p)
        return m
    if task == "time":
        truth = decode_time(targets[:, 0], targets[:, 1])
        pred = decode_time(proba[:, 0], proba[:, 1])
        return time_metrics(truth, pred)
    truth = np.asarray(SENTIMENT, dtype=object)[targets]
    pred = np.asarray(SENTIMENT, dtype=object)[proba.argmax(axis=1)]
    return multiclass_metrics(truth, pred, SENTIMENT)


def lr_factor(step: int, warmup: int, total: int) -> float:
    if step < warmup:
        return step / max(1, warmup)
    return max(0.0, (total - step) / max(1, total - warmup))


def eval_steps(steps_per_epoch: int, epochs: int = EPOCHS, per_epoch: int = EVALS_PER_EPOCH):
    return sorted({min(steps_per_epoch * epochs, math.ceil(steps_per_epoch * (k / per_epoch)))
                   for k in range(1, epochs * per_epoch + 1)})  # fmt: skip


def _better(task: str, value: float, best: float | None) -> bool:
    if best is None:
        return True
    return value > best if SELECT_METRIC[task][1] else value < best


def run_dir(task: str, loss: str) -> Path:
    return MODELS_DIR / f"{task}-{loss}"


def train_run(task: str, loss: str, frame: pd.DataFrame | None = None) -> dict:
    """Fine-tune one (task, loss) run; keeps the best validation checkpoint. Resumable: a run
    with ``done.json`` is skipped."""
    import torch

    out = run_dir(task, loss)
    if (out / "done.json").is_file():
        log.info("skip %s-%s (done)", task, loss)
        return json.loads((out / "done.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    frame = load_labelled() if frame is None else frame
    fit, valid = task_frame(frame, task, "train"), task_frame(frame, task, "validation")
    y_fit, y_valid = task_targets(fit, task), task_targets(valid, task)
    kind, gamma = LOSSES[task][loss]
    weights = class_weights(y_fit, NUM_OUTPUTS[task]) if kind == "weighted" else None
    criterion = loss_fn(kind, gamma, task, weights)

    torch.manual_seed(SEED)
    np.random.seed(SEED)
    device = _device()
    model, tokenizer = load_base(NUM_OUTPUTS[task])
    model.to(device)
    fit_ids, valid_ids = encode(tokenizer, fit.text), encode(tokenizer, valid.text)
    y_tensor = torch.tensor(y_fit)
    steps_per_epoch = math.ceil(len(fit_ids) / BATCH_SIZE)
    total = steps_per_epoch * EPOCHS
    warmup = math.ceil(WARMUP_SHARE * total)
    evaluations = set(eval_steps(steps_per_epoch))
    no_decay = ("bias", "LayerNorm.weight")
    named = list(model.named_parameters())
    optimizer = torch.optim.AdamW(
        [{"params": [p for n, p in named if not n.endswith(no_decay)], "weight_decay": WEIGHT_DECAY},
         {"params": [p for n, p in named if n.endswith(no_decay)], "weight_decay": 0.0}],
        lr=LEARNING_RATE,
    )  # fmt: skip
    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda s: lr_factor(s, warmup, total))
    generator = torch.Generator().manual_seed(SEED)
    metric_name = SELECT_METRIC[task][0]
    history, best, step, running = [], None, 0, []
    started = time.time()
    log.info("train %s-%s: fit %d valid %d steps %d device %s", task, loss, len(fit_ids),
             len(valid_ids), total, device)  # fmt: skip
    model.train()
    for epoch in range(EPOCHS):
        order = torch.randperm(len(fit_ids), generator=generator).tolist()
        for start in range(0, len(order), BATCH_SIZE):
            rows = order[start : start + BATCH_SIZE]
            input_ids, mask = _collate([fit_ids[i] for i in rows], tokenizer.pad_token_id)
            logits = model(input_ids=input_ids.to(device), attention_mask=mask.to(device)).logits
            loss_value = criterion(logits, y_tensor[rows].to(device))
            loss_value.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), MAX_GRAD_NORM)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            step += 1
            running.append(float(loss_value.detach()))
            if step % 100 == 0:
                rate = step / (time.time() - started)
                log.info("%s-%s step %d/%d epoch %d loss %.4f %.2f it/s eta %.0f min", task, loss,
                         step, total, epoch + 1, np.mean(running[-100:]), rate,
                         (total - step) / rate / 60)  # fmt: skip
            if step in evaluations:
                proba = to_proba(task, predict_logits(model, tokenizer, ids=valid_ids))
                metrics = evaluate_task(task, proba, y_valid)
                value = metrics[metric_name]
                improved = _better(task, value, best)
                if improved:
                    best = value
                    model.save_pretrained(out, safe_serialization=True)
                    tokenizer.save_pretrained(out)
                history.append({"step": step, "epoch": round(step / steps_per_epoch, 3),
                                "train_loss": float(np.mean(running)), metric_name: value,
                                "metrics": metrics, "best_so_far": improved,
                                "elapsed_s": round(time.time() - started, 1)})  # fmt: skip
                log.info("%s-%s eval step %d %s %.4f best=%s", task, loss, step, metric_name,
                         value, improved)  # fmt: skip
                running = []
                if device == "mps":
                    torch.mps.empty_cache()
    chosen = (max if SELECT_METRIC[task][1] else min)(history, key=lambda r: r[metric_name])
    result = {
        "task": task, "loss": loss, "loss_kind": kind, "gamma": gamma,
        "class_weights": None if weights is None else weights.tolist(),
        "fit_items": len(fit_ids), "valid_items": len(valid_ids),
        "select_metric": metric_name, "best_step": chosen["step"],
        "best_epoch": chosen["epoch"], "best_value": chosen[metric_name],
        "best_valid_metrics": chosen["metrics"], "history": history,
        "steps_per_epoch": steps_per_epoch, "total_steps": total, "warmup_steps": warmup,
        "train_seconds": round(time.time() - started, 1),
        "hyperparameters": {"max_length": MAX_LENGTH, "lr": LEARNING_RATE,
                            "batch_size": BATCH_SIZE, "epochs": EPOCHS, "seed": SEED,
                            "weight_decay": WEIGHT_DECAY, "warmup_share": WARMUP_SHARE,
                            "max_grad_norm": MAX_GRAD_NORM, "train_dtype": "float32",
                            "predict": "fp16 autocast (mps), length-sorted, batch 64"},
        "base_model": {"id": MODEL_ID, "revision": MODEL_REVISION},
        "versions": _versions(),
    }  # fmt: skip
    (out / "done.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
    del model, optimizer
    if device == "mps":
        torch.mps.empty_cache()
    return result


def _versions() -> dict:
    import torch
    import transformers

    return {"torch": torch.__version__, "transformers": transformers.__version__}


def select_runs() -> dict:
    """Best completed run per task by its validation selection metric (§13-4)."""
    chosen = {}
    for task, losses in LOSSES.items():
        results = []
        for loss in losses:
            path = run_dir(task, loss) / "done.json"
            if not path.is_file():
                raise FileNotFoundError(f"{task}-{loss} 학습이 끝나지 않았습니다.")
            results.append(json.loads(path.read_text()))
        pick = (max if SELECT_METRIC[task][1] else min)(results, key=lambda r: r["best_value"])
        chosen[task] = {"loss": pick["loss"], "best_value": pick["best_value"],
                        "candidates": {r["loss"]: r["best_value"] for r in results}}  # fmt: skip
    return chosen


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# ---------------------------------------------------------------------------- TF-IDF baseline


def tfidf_baseline(frame: pd.DataFrame, task: str, cs=(0.25, 1.0, 4.0)):
    """Char 2–4gram TF-IDF + logistic (§13-5). Returns (vectorizer, models, chosen C, history).

    ``models`` is a list: one multinomial model (relevance/sentiment) or two binary models
    (time: 현재, 미래)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    fit, valid = task_frame(frame, task, "train"), task_frame(frame, task, "validation")
    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 4), sublinear_tf=True, min_df=2,
                                 dtype=np.float32)  # fmt: skip
    x_fit, x_valid = vectorizer.fit_transform(fit.text), vectorizer.transform(valid.text)
    y_fit, y_valid = task_targets(fit, task), task_targets(valid, task)
    history, best = [], None
    for c in cs:
        if task == "time":
            models = [LogisticRegression(C=c, max_iter=2000).fit(x_fit, y_fit[:, k])
                      for k in range(2)]  # fmt: skip
            proba = np.column_stack([m.predict_proba(x_valid)[:, 1] for m in models])
        else:
            models = [LogisticRegression(C=c, max_iter=2000).fit(x_fit, y_fit)]
            proba = models[0].predict_proba(x_valid)
        metrics = evaluate_task(task, proba, y_valid)
        value = metrics[SELECT_METRIC[task][0]]
        history.append({"C": c, SELECT_METRIC[task][0]: value})
        if best is None or _better(task, value, best[0]):
            best = (value, c, models)
    return vectorizer, best[2], best[1], history


def tfidf_proba(vectorizer, models, task: str, texts) -> np.ndarray:
    x = vectorizer.transform(list(texts))
    if task == "time":
        return np.column_stack([m.predict_proba(x)[:, 1] for m in models])
    return models[0].predict_proba(x)
