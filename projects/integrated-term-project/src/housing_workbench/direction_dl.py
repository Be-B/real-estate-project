"""Deep-learning housing-direction classifier (study-v2 §9.4, secondary and exploratory).

Fine-tunes the pinned ``klue/roberta-base`` for 3-class 낙관/중립/비관 on exactly the §3
training titles (2014-01..2019-12, appendix-B annotator labels), with 10% of the 2019
titles held out for early stopping. Training runs locally on the Mac MPS GPU in fp32. The
fitted model, title scores and validation ids stay in git-ignored ``data/processed``.

    python -m housing_workbench.direction_dl train --files-list tmp/wide_news_files.txt \
        --labels data/processed/llm-tone-v1/title_labels_private.csv \
        --output data/processed/direction-dl-v1
    python -m housing_workbench.direction_dl score --files-list tmp/wide_news_files.txt \
        --labels data/processed/llm-tone-v1/title_labels_private.csv \
        --dictionary data/reference/seoul_dong_to_gu.csv --output data/processed/direction-dl-v1
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.direction_classifier import (
    CLASSES,
    LLM_ROLE,
    baseline_accuracy,
    build_index,
    earliest_titles,
    metrics,
    split_labeled,
)

MODEL_ID = "klue/roberta-base"
MODEL_REVISION = "02f94ba5e3fcb7e2a58a390b8639b0fac974a8da"
SAFETENSORS_SHA256 = "0833ea5b78f6d45cc713d097ebd8206d30c892ddbb46ae6c6122aae2efcb7c59"
MODEL_LICENSE = (
    "Hugging Face model card declares no license; KLUE project materials are CC BY-SA 4.0. "
    "Weights and the fine-tuned model are used locally and never redistributed."
)
PROTOCOL = "docs/study-v2-protocol.md §9.4"
LABEL = "보조·탐색적 (§9.4, 재현 결과 계산 전 고정)"
MAX_LENGTH = 64
EPOCHS = 2
LEARNING_RATE = 2e-5
BATCH_SIZE = 32
WARMUP_SHARE = 0.06
WEIGHT_DECAY = 0.01
MAX_GRAD_NORM = 1.0
SEED = 42
VALID_YEAR = "2019"
VALID_SHARE = 0.10
EVALS_PER_EPOCH = 2
SCORE_BATCH = 256
TORCH_THREADS = 2
LOG_EVERY = 200
LOG_FILE = Path("tmp/logs/dl_classifier.log")
TFIDF_SUMMARY = Path("data/processed/direction-v1/summary.json")
TFIDF_SCORES = Path("data/processed/direction-v1/title_scores_private.csv")
TFIDF_INDEX = Path("data/processed/direction-v1/district_month_index.csv")
WIDE_C_SUMMARY = Path("data/processed/direction-v1-wideC/summary.json")
MODEL_DIR = "model_private"

log = logging.getLogger("direction_dl")


# ---------------------------------------------------------------------------- pure helpers


def validation_split(
    train: pd.DataFrame, share: float = VALID_SHARE, seed: int = SEED
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """§3 training titles → (fit, validation); validation = ``share`` of the 2019 titles."""
    pool = np.flatnonzero(train.month.str.startswith(VALID_YEAR).to_numpy())
    chosen = np.random.default_rng(seed).choice(pool, size=round(share * len(pool)), replace=False)
    mask = np.zeros(len(train), dtype=bool)
    mask[chosen] = True
    return train.loc[~mask].reset_index(drop=True), train.loc[mask].reset_index(drop=True)


def eval_steps(steps_per_epoch: int, epochs: int = EPOCHS) -> list[int]:
    """Optimizer steps after which validation runs: every half epoch, last step included."""
    count = epochs * EVALS_PER_EPOCH
    return sorted({math.ceil(steps_per_epoch * k / EVALS_PER_EPOCH) for k in range(1, count + 1)})


def lr_factor(step: int, warmup: int, total: int) -> float:
    """Linear warmup then linear decay to 0 (transformers get_linear_schedule_with_warmup)."""
    if step < warmup:
        return step / max(1, warmup)
    return max(0.0, (total - step) / max(1, total - warmup))


def length_sorted_proba(
    texts, predict: Callable[[list[str]], np.ndarray], batch_size: int = SCORE_BATCH
) -> np.ndarray:
    """Class probabilities (CLASSES order) in input order, batched by text length."""
    texts = pd.Series(list(texts), dtype=object).fillna("").astype(str)
    order = np.argsort(texts.str.len().to_numpy(), kind="stable")
    out = np.zeros((len(texts), len(CLASSES)))
    for start in range(0, len(order), batch_size):
        rows = order[start : start + batch_size]
        out[rows] = predict(texts.iloc[rows].tolist())
    return out


def polarity(proba: np.ndarray) -> np.ndarray:
    """P(낙관) − P(비관), the same score as the TF-IDF classifier."""
    return proba[:, CLASSES.index("낙관")] - proba[:, CLASSES.index("비관")]


def predicted_labels(proba: np.ndarray) -> np.ndarray:
    return np.asarray(CLASSES)[proba.argmax(axis=1)]


# ---------------------------------------------------------------------------- torch parts


def _device(torch) -> str:
    return "mps" if torch.backends.mps.is_available() else "cpu"


def make_encode(tokenizer) -> Callable[[list[str]], dict]:
    def encode(texts: list[str]) -> dict:
        return tokenizer(
            texts, truncation=True, max_length=MAX_LENGTH, padding=True, return_tensors="pt"
        )

    return encode


def make_predict(model, encode, device: str) -> Callable[[list[str]], np.ndarray]:
    import torch

    def predict(texts: list[str]) -> np.ndarray:
        inputs = {k: v.to(device) for k, v in encode(texts).items()}
        with torch.inference_mode():
            logits = model(**inputs).logits
        return torch.softmax(logits.float(), dim=-1).cpu().numpy()

    return predict


def train_classifier(
    fit_texts: list[str],
    fit_labels: list[str],
    valid_texts: list[str],
    valid_labels: list[str],
    *,
    model,
    encode: Callable[[list[str]], dict],
    device: str,
    save: Callable[[object], None],
    epochs: int = EPOCHS,
    batch_size: int = BATCH_SIZE,
    learning_rate: float = LEARNING_RATE,
    seed: int = SEED,
) -> dict:
    """AdamW + linear warmup (6%) fine-tuning; validation macro-F1 every half epoch.

    ``encode(texts)`` returns model inputs (tensors on CPU); ``model(**inputs, labels=y)``
    must return an object with ``loss`` and ``logits``. ``save(model)`` persists a new
    best checkpoint (strictly higher validation macro-F1).
    """
    import torch
    from sklearn.metrics import f1_score

    torch.manual_seed(seed)
    generator = torch.Generator().manual_seed(seed)
    label_id = {label: k for k, label in enumerate(CLASSES)}
    y = torch.tensor([label_id[label] for label in fit_labels])
    steps_per_epoch = math.ceil(len(fit_texts) / batch_size)
    total = steps_per_epoch * epochs
    warmup = math.ceil(WARMUP_SHARE * total)
    evaluations = set(eval_steps(steps_per_epoch, epochs))
    no_decay = ("bias", "LayerNorm.weight", "layer_norm.weight")
    named = list(model.named_parameters())
    optimizer = torch.optim.AdamW(
        [
            {
                "params": [p for n, p in named if not n.endswith(no_decay)],
                "weight_decay": WEIGHT_DECAY,
            },
            {"params": [p for n, p in named if n.endswith(no_decay)], "weight_decay": 0.0},
        ],
        lr=learning_rate,
    )
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda step: lr_factor(step, warmup, total)
    )
    predict = make_predict(model, encode, device)
    history, best, step, running = [], -1.0, 0, []
    started = time.time()
    for epoch in range(epochs):
        order = torch.randperm(len(fit_texts), generator=generator).tolist()
        model.train()
        for start in range(0, len(order), batch_size):
            rows = order[start : start + batch_size]
            inputs = {k: v.to(device) for k, v in encode([fit_texts[i] for i in rows]).items()}
            output = model(**inputs, labels=y[rows].to(device))
            output.loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), MAX_GRAD_NORM)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            step += 1
            running.append(output.loss.detach())
            if step % LOG_EVERY == 0:
                rate = step / (time.time() - started)
                log.info(
                    "step %d/%d epoch %d loss %.4f lr %.2e %.2f it/s eta %.0f min",
                    step, total, epoch + 1, float(torch.stack(running[-LOG_EVERY:]).mean()),
                    scheduler.get_last_lr()[0], rate, (total - step) / rate / 60,
                )  # fmt: skip
            if step in evaluations:
                model.eval()
                proba = length_sorted_proba(valid_texts, predict)
                macro_f1 = float(
                    f1_score(valid_labels, predicted_labels(proba), labels=CLASSES, average="macro")
                )
                accuracy = float(np.mean(predicted_labels(proba) == np.asarray(valid_labels)))
                improved = macro_f1 > best
                if improved:
                    best = macro_f1
                    save(model)
                history.append(
                    {
                        "step": step,
                        "epoch": round(step / steps_per_epoch, 3),
                        "train_loss_since_last_eval": float(torch.stack(running).mean()),
                        "valid_macro_f1": macro_f1,
                        "valid_accuracy": accuracy,
                        "best_so_far": improved,
                        "elapsed_seconds": round(time.time() - started, 1),
                    }
                )
                log.info("eval step %d macro-F1 %.4f acc %.4f best=%s", step, macro_f1,
                         accuracy, improved)  # fmt: skip
                running = []
                model.train()
    chosen = max(history, key=lambda row: row["valid_macro_f1"])
    return {
        "history": history,
        "best_step": chosen["step"],
        "best_valid_macro_f1": chosen["valid_macro_f1"],
        "steps_per_epoch": steps_per_epoch,
        "total_steps": total,
        "warmup_steps": warmup,
        "train_seconds": round(time.time() - started, 1),
    }


def load_pretrained(path_or_id: str | Path, revision: str | None):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(path_or_id, revision=revision)
    model = AutoModelForSequenceClassification.from_pretrained(
        path_or_id,
        revision=revision,
        use_safetensors=True,
        dtype=torch.float32,
        num_labels=len(CLASSES),
        id2label=dict(enumerate(CLASSES)),
        label2id={label: k for k, label in enumerate(CLASSES)},
    )
    return model, tokenizer


def verified_weights() -> str:
    from huggingface_hub import hf_hub_download

    from housing_workbench.news_sentiment import _sha256

    weights = Path(hf_hub_download(MODEL_ID, "model.safetensors", revision=MODEL_REVISION))
    digest = _sha256(weights)
    if digest != SAFETENSORS_SHA256:
        raise ValueError("klue/roberta-base safetensors checksum이 고정값과 다릅니다.")
    return digest


# ---------------------------------------------------------------------------- stages


def _setup(threads: int = TORCH_THREADS):
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    import torch

    torch.set_num_threads(threads)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not log.handlers:
        handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        log.addHandler(handler)
        log.addHandler(logging.StreamHandler(sys.stdout))
        log.setLevel(logging.INFO)
    return torch


def _labeled(files_list: Path, labels_path: Path):
    from housing_workbench.news_sentiment import load_articles

    files = [Path(p) for p in files_list.read_text().split()]
    articles = load_articles(files)
    titles = earliest_titles(articles)
    frame = pd.read_csv(labels_path, dtype=str)
    labels = dict(zip(frame.title_id, frame.label, strict=True))
    train, holdout = split_labeled(titles, labels)
    return files, articles, titles, train, holdout


def _stage_train(args) -> None:
    from housing_workbench.news_sentiment import _sha256

    torch = _setup()
    import transformers

    model_dir = args.output / MODEL_DIR
    if model_dir.exists():
        raise ValueError("model_private가 이미 있습니다. 새로운 경로를 지정하세요.")
    started = time.time()
    digest = verified_weights()
    files, _, titles, train, holdout = _labeled(args.files_list, args.labels)
    fit_part, valid_part = validation_split(train)
    log.info("titles %d train %d (fit %d valid %d) holdout %d", len(titles), len(train),
             len(fit_part), len(valid_part), len(holdout))  # fmt: skip
    device = _device(torch)
    model, tokenizer = load_pretrained(MODEL_ID, MODEL_REVISION)
    model.to(device)

    def save(fitted):
        fitted.save_pretrained(model_dir, safe_serialization=True)
        tokenizer.save_pretrained(model_dir)

    args.output.mkdir(parents=True, exist_ok=True)
    valid_part[["title_id"]].to_csv(args.output / "validation_ids_private.csv", index=False)
    result = train_classifier(
        fit_part.title.tolist(),
        fit_part.label.tolist(),
        valid_part.title.tolist(),
        valid_part.label.tolist(),
        model=model,
        encode=make_encode(tokenizer),
        device=device,
        save=save,
    )
    training = {
        "protocol": PROTOCOL,
        "label": LABEL,
        "llm_role": LLM_ROLE,
        "base_model": {
            "id": MODEL_ID,
            "revision": MODEL_REVISION,
            "safetensors_sha256_verified": digest,
            "license": MODEL_LICENSE,
        },
        "hyperparameters": {
            "max_length": MAX_LENGTH,
            "epochs": EPOCHS,
            "learning_rate": LEARNING_RATE,
            "batch_size": BATCH_SIZE,
            "optimizer": f"torch AdamW (betas 0.9/0.999, eps 1e-8, weight_decay {WEIGHT_DECAY} "
            "except bias/LayerNorm)",
            "schedule": f"linear warmup {WARMUP_SHARE:.0%} then linear decay to 0",
            "max_grad_norm": MAX_GRAD_NORM,
            "dropout": "model default 0.1",
            "seed": SEED,
            "dtype": "float32",
            "device": device,
            "eval_every": "half epoch; keep best validation macro-F1 checkpoint",
            "validation": f"{VALID_SHARE:.0%} of {VALID_YEAR} training titles, "
            f"numpy default_rng({SEED}).choice without replacement",
            "torch_threads": TORCH_THREADS,
        },
        "versions": {"torch": torch.__version__, "transformers": transformers.__version__},
        "counts": {
            "unique_titles": int(len(titles)),
            "labeled_train_section3": int(len(train)),
            "fit": int(len(fit_part)),
            "validation": int(len(valid_part)),
            "labeled_holdout": int(len(holdout)),
            "fit_label_counts": fit_part.label.value_counts().to_dict(),
            "validation_label_counts": valid_part.label.value_counts().to_dict(),
        },
        **result,
        "inputs_sha256": {p.name: _sha256(p) for p in [*files, args.labels]},
        "nondeterminism": "MPS kernels are not bitwise deterministic; seed fixes data order "
        "and initialization of the classification head.",
        "runtime_seconds": round(time.time() - started, 1),
        "created_at": datetime.now(UTC).isoformat(),
    }
    (args.output / "training.json").write_text(json.dumps(training, ensure_ascii=False, indent=2))
    log.info("best step %d macro-F1 %.4f", result["best_step"], result["best_valid_macro_f1"])


def _tfidf_reference(path: Path, n: int) -> dict | None:
    if not path.exists():
        return None
    summary = json.loads(path.read_text())
    if summary["holdout_metrics"]["n"] != n:
        raise ValueError(f"TF-IDF 보류 표본 크기가 다릅니다: {path}")
    return {"chosen_C": summary["chosen_C"], **summary["holdout_metrics"]}


def _stage_score(args) -> None:
    from housing_workbench.dong_matching import _months, _read_dictionary, expand_mentions
    from housing_workbench.llm_tone import _title_id
    from housing_workbench.location_matching import assign, entity_names
    from housing_workbench.news_sentiment import _save_new_json, _sha256
    from housing_workbench.wide_news import read_wide_locations

    torch = _setup()
    output = args.output
    training = json.loads((output / "training.json").read_text())
    if (output / "summary.json").exists():
        raise ValueError("summary.json이 이미 있습니다.")
    started = time.time()
    files, articles, titles, train, holdout = _labeled(args.files_list, args.labels)
    device = _device(torch)
    model, tokenizer = load_pretrained(output / MODEL_DIR, None)
    model.to(device).eval()
    log.info("scoring %d titles on %s", len(titles), device)
    proba = length_sorted_proba(titles.title, make_predict(model, make_encode(tokenizer), device))
    scores = pd.DataFrame({"title_id": titles.title_id, "polarity": polarity(proba)})
    for k, label in enumerate(CLASSES):
        scores[f"p_{label}"] = proba[:, k]
    scores.to_csv(output / "title_scores_private.csv", index=False)
    log.info("scored in %.0f s", time.time() - started)

    row = pd.Series(np.arange(len(titles)), index=titles.title_id)
    holdout_pred = predicted_labels(proba[row[holdout.title_id].to_numpy()])
    holdout_metrics = metrics(holdout.label, holdout_pred)
    tfidf = _tfidf_reference(TFIDF_SUMMARY, holdout_metrics["n"])
    wide = _tfidf_reference(WIDE_C_SUMMARY, holdout_metrics["n"])
    tfidf_scores = pd.read_csv(TFIDF_SCORES).set_index("title_id").polarity
    polarity_corr = float(np.corrcoef(scores.polarity, tfidf_scores[scores.title_id])[0, 1])

    dictionary, ambiguous = _read_dictionary(args.dictionary)
    months = _months()
    expanded = expand_mentions(articles, dictionary, ambiguous)
    assigned = assign(expanded, read_wide_locations(files), entity_names(dictionary, "primary"))
    scope = assigned.loc[assigned.month.isin(months)].copy()
    ids = scope.title.map(_title_id)
    # Reproduction check: the same steps with the TF-IDF scores must give direction-v1.
    scope["polarity"] = ids.map(tfidf_scores)
    check, _ = build_index(scope, months)
    saved = pd.read_csv(TFIDF_INDEX, dtype={"gu_code": str})
    merged = saved.merge(check, on=["gu_code", "month"], suffixes=("", "_new"))
    reproduced = bool(
        len(merged) == len(saved)
        and np.allclose(merged.news_tone, merged.news_tone_new)
        and (merged.news_count == merged.news_count_new).all()
    )
    if not reproduced:
        raise ValueError("TF-IDF 점수로 다시 만든 지수가 direction-v1과 다릅니다.")
    scope["polarity"] = ids.map(scores.set_index("title_id").polarity)
    index, stats = build_index(scope, months)
    index.to_csv(output / "district_month_index.csv", index=False)
    tfidf_monthly = saved.groupby("month").seoul_tone.first()
    dl_monthly = index.groupby("month").seoul_tone.first()
    summary = {
        "protocol": PROTOCOL,
        "label": LABEL,
        "method": f"{MODEL_ID}@{MODEL_REVISION[:12]} fine-tuned (3 classes); "
        "score = P(낙관) - P(비관); district rule appendix F primary; direction-v1 fallback",
        "llm_role": LLM_ROLE,
        "training": training,
        "holdout_metrics": holdout_metrics,
        "tfidf_holdout_metrics": tfidf,
        "tfidf_wide_c_holdout_metrics": wide,
        "baseline": baseline_accuracy(train.label, holdout.label),
        "title_polarity_corr_with_tfidf": polarity_corr,
        "seoul_monthly_tone_corr_with_tfidf": float(
            np.corrcoef(dl_monthly, tfidf_monthly[dl_monthly.index])[0, 1]
        ),
        "index_pipeline_reproduces_direction_v1": reproduced,
        "index_stats": stats,
        "sha256": {
            "inputs": {p.name: _sha256(p) for p in [*files, args.labels, args.dictionary]},
            "outputs": {
                name: _sha256(output / name)
                for name in ("title_scores_private.csv", "district_month_index.csv")
            },
            "model": _sha256(output / MODEL_DIR / "model.safetensors"),
        },
        "public_files": ["district_month_index.csv", "summary.json"],
        "original_text_public": False,
        "score_runtime_seconds": round(time.time() - started, 1),
        "created_at": datetime.now(UTC).isoformat(),
    }
    _save_new_json(output / "summary.json", summary)
    log.info("holdout acc %.4f macro-F1 %.4f kappa %.4f (TF-IDF %.4f / %.4f / %.4f)",
             holdout_metrics["accuracy"], holdout_metrics["macro_f1"],
             holdout_metrics["cohen_kappa"], tfidf["accuracy"], tfidf["macro_f1"],
             tfidf["cohen_kappa"])  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.direction_dl")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("train", "score"):
        p = sub.add_parser(name)
        p.add_argument("--files-list", type=Path, required=True)
        p.add_argument("--labels", type=Path, required=True)
        p.add_argument("--output", type=Path, required=True)
        if name == "score":
            p.add_argument("--dictionary", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        {"train": _stage_train, "score": _stage_score}[args.command](args)
    except (ValueError, FileExistsError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
