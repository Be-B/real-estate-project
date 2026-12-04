"""Study v2 §13: title + body-excerpt direction classifier (re-analysis, all exploratory).

docs/study-v2-protocol.md §13 was committed before any stage below ran. The new measure
reads ``title + " " + first 200 body characters`` from the git-ignored re-download
``data/raw/bigkinds-wide-v2``; training labels are the already-collected appendix-B title
annotator labels (weak labels, no new LLM call). Every downstream analysis reuses the
existing v2/v1 code unchanged: ``workspace`` builds a directory whose
``data/processed/direction-v1`` points at the new measure, and the original stages run
there (``scripts/run_study_v2_excerpt.sh``).

    python -m housing_workbench.study_v2_excerpt corpus
    python -m housing_workbench.study_v2_excerpt tfidf --name T
    python -m housing_workbench.study_v2_excerpt tfidf --name T15 --train-end 2015-12
    python -m housing_workbench.study_v2_excerpt bridge
    python -m housing_workbench.study_v2_excerpt dl-train
    python -m housing_workbench.study_v2_excerpt dl-score
    python -m housing_workbench.study_v2_excerpt workspace --name T --measure DIR
    python -m housing_workbench.study_v2_excerpt c2news --jobs 8
    python -m housing_workbench.study_v2_excerpt v1-rq3
    python -m housing_workbench.study_v2_excerpt label-kit [--copy-to PATH]
    python -m housing_workbench.study_v2_excerpt ai-labels --labeler ai:<model> --parts CSV...
    python -m housing_workbench.study_v2_excerpt label-score --labeler human|ai:<model> --sheet PATH [--sheet2 PATH]

Titles, ids and excerpts stay in git-ignored ``data/`` and ``tmp/``; public outputs are
aggregates only. No LLM, no paid API; the DL stage downloads only the pinned public weights.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import direction_classifier as dc
from housing_workbench import study_v2 as v2

PROTOCOL = "docs/study-v2-protocol.md §13"
LABEL = "재분석·탐색적 (§13, 원래 결과를 모두 본 뒤 등록)"
LLM_ROLE = (
    "appendix-B title annotator labels reused as weak labels for title+excerpt text "
    "(already collected; no new LLM call)"
)
WIDE_V2 = Path("data/raw/bigkinds-wide-v2")
OLD_WIDE = Path("data/raw/bigkinds-wide")
LABELS = Path("data/processed/llm-tone-v1/title_labels_private.csv")
DICTIONARY = Path("data/reference/seoul_dong_to_gu.csv")
X13 = Path("data/processed/x13")
FILES_LIST = Path("tmp/x13_files.txt")
LAST_ANALYSIS_FILE_START = "20261001"
C_GRID = [0.25, 0.5, 1, 2, 4, 8, 16, 32, 64]
T15_TRAIN_END = "2015-12"
DL_MAX_LENGTH = 160
SCORE_CHUNK = 50_000
MEASURES = {
    "T": Path("data/processed/direction-x13-tfidf"),
    "T15": Path("data/processed/direction-x13-tfidf15"),
    "D": Path("data/processed/direction-x13-dl"),
    "B": Path("data/processed/direction-x13-bridge"),
}
ORIGINAL_TFIDF = Path("data/processed/direction-v1")
WORKSPACES = Path("tmp/x13-ws")
KIT = Path("data/processed/label-kit-v3")
OLD_KIT_KEY = Path("data/processed/label-kit-v2/key_private.csv")
WORKBOOK = KIT / "뉴스제목+발췌-라벨링.xlsx"


# ---------------------------------------------------------------------------- corpus


def analysis_files(root: Path = WIDE_V2) -> list[Path]:
    """Projected monthly CSVs 2014-01..2026-10 (the 2026-11 file is stored, not analysed)."""
    files = sorted(root.glob("NewsResult_*.csv"))
    return [p for p in files if p.stem.split("_")[1][:8] <= LAST_ANALYSIS_FILE_START]


def read_excerpts(files) -> pd.Series:
    """article id → 200-character excerpt ('' when the export had no body)."""
    frames = []
    for path in files:
        meta = json.loads(path.with_suffix(".json").read_text())
        frames.append(pd.read_parquet(path.parent / meta["excerpt"]["file"]))
    table = pd.concat(frames, ignore_index=True).drop_duplicates("article_id")
    return table.set_index("article_id").excerpt.fillna("").astype(str)


def combined_text(title: pd.Series, excerpt: pd.Series) -> pd.Series:
    return (title.fillna("").astype(str) + " " + excerpt.fillna("").astype(str)).str.strip()


def load_corpus(files) -> pd.DataFrame:
    from housing_workbench.news_sentiment import load_articles

    articles = load_articles(files).reset_index(drop=True)
    excerpts = read_excerpts(files)
    articles["excerpt"] = articles.article_id.map(excerpts).fillna("").to_numpy()
    articles["text"] = combined_text(articles.title, articles.excerpt).to_numpy()
    articles["title_id"] = articles.title.map(dc._title_id).to_numpy()
    return articles


def earliest_texts(articles: pd.DataFrame) -> pd.DataFrame:
    """Unique titles as in ``direction_classifier.earliest_titles`` with the text (title +
    excerpt) of the earliest article carrying that title (month, date, id order)."""
    frame = articles[["title_id", "title", "month", "published_at", "article_id", "text"]]
    frame = frame.sort_values(["month", "published_at", "article_id"], kind="stable")
    frame = frame.drop_duplicates("title_id")
    return frame.reset_index(drop=True)


def split_texts(texts: pd.DataFrame, labels: dict[str, str], train_end: str, holdout_start: str):
    labeled = texts.assign(label=texts.title_id.map(labels)).dropna(subset=["label"])
    train = labeled.loc[labeled.month <= train_end].sort_values("month", kind="stable")
    holdout = labeled.loc[labeled.month >= holdout_start]
    return train.reset_index(drop=True), holdout.reset_index(drop=True)


def read_label_lookup(path: Path = LABELS) -> dict[str, str]:
    frame = pd.read_csv(path, dtype=str)
    return dict(zip(frame.title_id, frame.label, strict=True))


def title_mean_scores(articles: pd.DataFrame, polarity: np.ndarray) -> pd.DataFrame:
    """Unique-title score = mean over the corpus articles with that title (§13.2)."""
    frame = pd.DataFrame({"title_id": articles.title_id.to_numpy(), "polarity": polarity})
    return frame.groupby("title_id", sort=True).polarity.mean().reset_index()


def district_index(files, articles: pd.DataFrame, scores: pd.DataFrame):
    """The §3 index steps (appendix-F primary rule) with title-keyed scores."""
    from housing_workbench.dong_matching import _months, _read_dictionary, expand_mentions
    from housing_workbench.location_matching import assign, entity_names
    from housing_workbench.wide_news import read_wide_locations

    dictionary, ambiguous = _read_dictionary(DICTIONARY)
    months = _months()
    base = articles.drop(columns=["excerpt", "text", "title_id"])
    expanded = expand_mentions(base, dictionary, ambiguous)
    assigned = assign(expanded, read_wide_locations(files), entity_names(dictionary, "primary"))
    scope = assigned.loc[assigned.month.isin(months)].copy()
    scope["polarity"] = scope.title.map(dc._title_id).map(scores.set_index("title_id").polarity)
    return dc.build_index(scope, months)


def _old_counts() -> dict[str, int]:
    out = {}
    for path in sorted(OLD_WIDE.glob("NewsResult_*.json")):
        meta = json.loads(path.read_text())
        out[meta["start"]] = int(meta["expected"])
    return out


def _ids(path: Path) -> set[str]:
    frame = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    return set(frame["뉴스 식별자"].str.strip()) - {""}


def _stage_corpus(args) -> None:
    files = sorted(WIDE_V2.glob("NewsResult_*.csv"))
    old = _old_counts()
    rows, missing_old, new_only = [], 0, 0
    for path in files:
        meta = json.loads(path.with_suffix(".json").read_text())
        start = meta["start"]
        old_path = OLD_WIDE / path.name
        row = {
            "start": start,
            "rows": meta["rows"],
            "ui_count_matches": meta["checks"]["rows_match"],
            "rows_with_excerpt": meta["checks"]["rows_with_body"],
            "previous_rows": old.get(start),
        }
        if old_path.exists():
            new_ids, old_ids = _ids(path), _ids(old_path)
            row["previous_ids_missing"] = len(old_ids - new_ids)
            row["new_ids"] = len(new_ids - old_ids)
            missing_old += row["previous_ids_missing"]
            new_only += row["new_ids"]
        rows.append(row)
    frame = pd.DataFrame(rows)
    analysis = analysis_files()
    FILES_LIST.parent.mkdir(parents=True, exist_ok=True)
    FILES_LIST.write_text("\n".join(str(p.resolve()) for p in analysis) + "\n")
    expected_months = pd.period_range("2014-01", "2026-11", freq="M").strftime("%Y%m01")
    summary = {
        "created_at": v2._now(),
        "protocol": PROTOCOL,
        "files": len(files),
        "analysis_files": len(analysis),
        "months_missing": sorted(set(expected_months) - set(frame.start)),
        "all_ui_counts_match": bool(frame.ui_count_matches.all()),
        "rows_total": int(frame.rows.sum()),
        "rows_analysis_months": int(frame.loc[frame.start <= LAST_ANALYSIS_FILE_START].rows.sum()),
        "rows_with_excerpt": int(frame.rows_with_excerpt.sum()),
        "previous_rows_total": int(sum(old.values())),
        "months_with_row_change": int(
            (frame.previous_rows.notna() & frame.rows.ne(frame.previous_rows)).sum()
        ),
        "previous_ids_missing_from_new": int(missing_old),
        "ids_only_in_new": int(new_only),
        "per_month": frame.replace({np.nan: None}).to_dict("records"),
    }
    v2._write_json(X13 / "corpus_check.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "per_month"}, ensure_ascii=False))


# ---------------------------------------------------------------------------- TF-IDF (T, T15)


def _fold_fit(train_matrix, train_labels, test_matrix, test_labels, c: float) -> float:
    from sklearn.metrics import f1_score

    model = dc.make_model(c).fit(train_matrix, train_labels)
    return float(
        f1_score(test_labels, model.predict(test_matrix), labels=dc.CLASSES, average="macro")
    )


def cross_validate(train: pd.DataFrame, grid, folds: int = 5, jobs: int = 6) -> list[dict]:
    """``direction_classifier.cross_validate`` on ``text``; the per-fold vectorizer (which
    depends only on the fold) is fitted once and shared by every C."""
    from joblib import Parallel, delayed
    from sklearn.model_selection import TimeSeriesSplit

    splits = list(TimeSeriesSplit(n_splits=folds).split(train))
    scores = {c: [] for c in grid}
    for fit_idx, test_idx in splits:
        vectorizer = dc.make_vectorizer()
        fit_matrix = vectorizer.fit_transform(train.text.iloc[fit_idx])
        test_matrix = vectorizer.transform(train.text.iloc[test_idx])
        fold = Parallel(n_jobs=jobs)(
            delayed(_fold_fit)(
                fit_matrix, train.label.iloc[fit_idx].to_numpy(), test_matrix,
                train.label.iloc[test_idx].to_numpy(), c,
            )
            for c in grid
        )  # fmt: skip
        for c, value in zip(grid, fold, strict=True):
            scores[c].append(value)
        print(f"  fold done: {[round(v, 4) for v in fold]}", flush=True)
    return [
        {"C": c, "fold_macro_f1": scores[c], "mean_macro_f1": float(np.mean(scores[c]))}
        for c in grid
    ]


def chunked_proba(vectorizer, model, texts: pd.Series) -> np.ndarray:
    out = np.zeros((len(texts), len(model.classes_)))
    for start in range(0, len(texts), SCORE_CHUNK):
        part = texts.iloc[start : start + SCORE_CHUNK]
        out[start : start + len(part)] = model.predict_proba(vectorizer.transform(part))
    return out


def _class_columns(proba: np.ndarray, classes) -> np.ndarray:
    """Columns reordered to ``direction_classifier.CLASSES``."""
    order = [list(classes).index(name) for name in dc.CLASSES]
    return proba[:, order]


def _write_measure(output, files, articles, proba, extra: dict) -> dict:
    """Article + title scores, district index and summary for one measure."""
    from housing_workbench.news_sentiment import _save_new_json, _sha256

    polarity = proba[:, dc.CLASSES.index("낙관")] - proba[:, dc.CLASSES.index("비관")]
    article = pd.DataFrame({"article_id": articles.article_id, "polarity": polarity})
    for k, name in enumerate(dc.CLASSES):
        article[f"p_{name}"] = proba[:, k]
    article.to_parquet(output / "article_scores_private.parquet", index=False)
    titles = title_mean_scores(articles, polarity)
    titles.to_csv(output / "title_scores_private.csv", index=False)
    index, stats = district_index(files, articles, titles)
    index.to_csv(output / "district_month_index.csv", index=False)
    original = pd.read_csv(ORIGINAL_TFIDF / "district_month_index.csv", dtype={"gu_code": str})
    merged = original.merge(index, on=["gu_code", "month"], suffixes=("_orig", ""))
    monthly = merged.groupby("month")[["seoul_tone_orig", "seoul_tone"]].first()
    summary = {
        "protocol": PROTOCOL,
        "label": LABEL,
        "llm_role": LLM_ROLE,
        **extra,
        "index_stats": stats,
        "articles_scored": int(len(articles)),
        "articles_without_excerpt": int(articles.excerpt.eq("").sum()),
        "corr_with_original_title_index": {
            "district_month_tone": float(merged[["news_tone_orig", "news_tone"]].corr().iloc[0, 1]),
            "seoul_monthly_tone": float(monthly.corr().iloc[0, 1]),
            "news_count_equal": bool((merged.news_count_orig == merged.news_count).all()),
        },
        "sha256": {
            "inputs": {p.name: _sha256(p) for p in [*files, LABELS, DICTIONARY]},
            "outputs": {
                name: _sha256(output / name)
                for name in ("title_scores_private.csv", "district_month_index.csv")
            },
        },
        "public_files": ["district_month_index.csv", "summary.json"],
        "original_text_public": False,
        "created_at": v2._now(),
    }
    _save_new_json(output / "summary.json", summary)
    return summary


def _stage_tfidf(args) -> None:
    import joblib

    output = MEASURES[args.name]
    if output.exists():
        raise ValueError(f"{output}가 이미 있습니다.")
    started = time.time()
    files = [Path(p) for p in FILES_LIST.read_text().split()]
    articles = load_corpus(files)
    texts = earliest_texts(articles)
    holdout_start = str(pd.Period(args.train_end, "M") + 1)
    train, holdout = split_texts(texts, read_label_lookup(), args.train_end, holdout_start)
    if args.name == "T15":  # report on the C2 window only; later titles are not needed
        holdout = holdout.loc[holdout.month <= "2019-12"].reset_index(drop=True)
    print(f"{args.name}: titles {len(texts)} train {len(train)} holdout {len(holdout)}", flush=True)
    cv = cross_validate(train, C_GRID, jobs=args.jobs)
    best = max(cv, key=lambda row: row["mean_macro_f1"])["C"]
    vectorizer, model = dc.fit(train.text, train.label, best)
    holdout_pred = model.predict(vectorizer.transform(holdout.text))
    proba = _class_columns(chunked_proba(vectorizer, model, articles.text), model.classes_)
    output.mkdir(parents=True)
    joblib.dump({"vectorizer": vectorizer, "model": model}, output / "model_private.joblib")
    reference = json.loads((ORIGINAL_TFIDF / "summary.json").read_text())
    extra = {
        "measure": args.name,
        "method": "TfidfVectorizer(char_wb 2-4gram) + multinomial LogisticRegression on "
        "title + ' ' + 200-char excerpt; score = P(낙관) - P(비관)",
        "hyperparameters": {
            "vectorizer": {**dc.VECTORIZER, "ngram_range": list(dc.VECTORIZER["ngram_range"])},
            "c_grid": C_GRID,
            "chosen_C": best,
            "cv": "TimeSeriesSplit(n_splits=5) over training titles sorted by month, macro-F1",
        },
        "train_end": args.train_end,
        "cv": cv,
        "chosen_C": best,
        "holdout_window": [holdout_start, holdout.month.max() if len(holdout) else None],
        "holdout_metrics": dc.metrics(holdout.label, holdout_pred),
        "title_only_reference": {"chosen_C": reference["chosen_C"], **reference["holdout_metrics"]}
        if args.name == "T"
        else None,
        "baseline": dc.baseline_accuracy(train.label, holdout.label),
        "counts": {
            "unique_titles": int(len(texts)),
            "labeled_train": int(len(train)),
            "labeled_holdout": int(len(holdout)),
            "train_label_counts": train.label.value_counts().to_dict(),
            "holdout_label_counts": holdout.label.value_counts().to_dict(),
            "vocabulary": int(len(vectorizer.vocabulary_)),
            "train_texts_without_excerpt": int((train.text == train.title.str.strip()).sum()),
        },
        "runtime_seconds": round(time.time() - started, 1),
    }
    summary = _write_measure(output, files, articles, proba, extra)
    m = summary["holdout_metrics"]
    print(
        f"{args.name}: C={best} acc={m['accuracy']:.3f} F1={m['macro_f1']:.3f} κ={m['cohen_kappa']:.3f}"
    )


def _stage_bridge(args) -> None:
    """§13.1 bridge: the unchanged direction-v1 title model on the new corpus."""
    import joblib

    from housing_workbench.news_sentiment import _save_new_json

    output = MEASURES["B"]
    if output.exists():
        raise ValueError(f"{output}가 이미 있습니다.")
    files = [Path(p) for p in FILES_LIST.read_text().split()]
    articles = load_corpus(files)
    bundle = joblib.load(ORIGINAL_TFIDF / "model_private.joblib")
    titles = dc.earliest_titles(articles)
    scores = pd.DataFrame(
        {
            "title_id": titles.title_id,
            "polarity": dc.score(bundle["vectorizer"], bundle["model"], titles.title),
        }
    )
    output.mkdir(parents=True)
    scores.to_csv(output / "title_scores_private.csv", index=False)
    index, stats = district_index(files, articles, scores)
    index.to_csv(output / "district_month_index.csv", index=False)
    original = pd.read_csv(ORIGINAL_TFIDF / "district_month_index.csv", dtype={"gu_code": str})
    merged = original.merge(index, on=["gu_code", "month"], suffixes=("_orig", ""))
    identical = bool(
        len(merged) == len(original) == len(index)
        and np.allclose(merged.news_tone_orig, merged.news_tone)
        and (merged.news_count_orig == merged.news_count).all()
        and np.allclose(merged.seoul_tone_orig, merged.seoul_tone)
    )
    summary = {
        "protocol": PROTOCOL + ".1 (다리 측정)",
        "unique_titles": int(len(titles)),
        "index_stats": stats,
        "identical_to_original_index": identical,
        "max_abs_tone_difference": float((merged.news_tone_orig - merged.news_tone).abs().max()),
        "rows_with_count_change": int((merged.news_count_orig != merged.news_count).sum()),
        "created_at": v2._now(),
    }
    _save_new_json(output / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))


# ---------------------------------------------------------------------------- DL (D)


def _dl_frames():
    files = [Path(p) for p in FILES_LIST.read_text().split()]
    articles = load_corpus(files)
    texts = earliest_texts(articles)
    train, holdout = split_texts(texts, read_label_lookup(), dc.TRAIN_END, dc.HOLDOUT_START)
    return files, articles, texts, train, holdout


def make_encode(tokenizer, max_length: int = DL_MAX_LENGTH):
    def encode(batch: list[str]) -> dict:
        return tokenizer(
            batch, truncation=True, max_length=max_length, padding=True, return_tensors="pt"
        )

    return encode


def _stage_dl_train(args) -> None:
    from housing_workbench import direction_dl as dd

    output = MEASURES["D"]
    model_dir = output / dd.MODEL_DIR
    if model_dir.exists():
        raise ValueError(f"{model_dir}가 이미 있습니다.")
    torch = dd._setup()
    import transformers

    started = time.time()
    digest = dd.verified_weights()
    _, _, texts, train, holdout = _dl_frames()
    fit_part, valid_part = dd.validation_split(train)
    dd.log.info("x13 D: titles %d train %d (fit %d valid %d) holdout %d", len(texts),
                len(train), len(fit_part), len(valid_part), len(holdout))  # fmt: skip
    device = dd._device(torch)
    model, tokenizer = dd.load_pretrained(dd.MODEL_ID, dd.MODEL_REVISION)
    model.to(device)

    def save(fitted):
        fitted.save_pretrained(model_dir, safe_serialization=True)
        tokenizer.save_pretrained(model_dir)

    output.mkdir(parents=True, exist_ok=True)
    valid_part[["title_id"]].to_csv(output / "validation_ids_private.csv", index=False)
    result = dd.train_classifier(
        fit_part.text.tolist(), fit_part.label.tolist(),
        valid_part.text.tolist(), valid_part.label.tolist(),
        model=model, encode=make_encode(tokenizer), device=device, save=save,
    )  # fmt: skip
    training = {
        "protocol": PROTOCOL,
        "label": LABEL,
        "llm_role": LLM_ROLE,
        "base_model": {
            "id": dd.MODEL_ID,
            "revision": dd.MODEL_REVISION,
            "safetensors_sha256_verified": digest,
            "license": dd.MODEL_LICENSE,
        },
        "hyperparameters": {
            "input": "title + ' ' + 200-char excerpt",
            "max_length": DL_MAX_LENGTH,
            "epochs": dd.EPOCHS,
            "learning_rate": dd.LEARNING_RATE,
            "batch_size": dd.BATCH_SIZE,
            "warmup_share": dd.WARMUP_SHARE,
            "weight_decay": dd.WEIGHT_DECAY,
            "max_grad_norm": dd.MAX_GRAD_NORM,
            "seed": dd.SEED,
            "device": device,
            "validation": f"{dd.VALID_SHARE:.0%} of {dd.VALID_YEAR} training titles (§9.4 rule)",
        },
        "versions": {"torch": torch.__version__, "transformers": transformers.__version__},
        "counts": {
            "unique_titles": int(len(texts)),
            "labeled_train": int(len(train)),
            "fit": int(len(fit_part)),
            "validation": int(len(valid_part)),
            "labeled_holdout": int(len(holdout)),
        },
        **result,
        "nondeterminism": "MPS kernels are not bitwise deterministic.",
        "runtime_seconds": round(time.time() - started, 1),
        "created_at": v2._now(),
    }
    (output / "training.json").write_text(json.dumps(training, ensure_ascii=False, indent=2))
    dd.log.info(
        "x13 D best step %d macro-F1 %.4f", result["best_step"], result["best_valid_macro_f1"]
    )


def _stage_dl_score(args) -> None:
    from housing_workbench import direction_dl as dd

    output = MEASURES["D"]
    if (output / "summary.json").exists():
        raise ValueError("D summary.json이 이미 있습니다.")
    training = json.loads((output / "training.json").read_text())
    torch = dd._setup()
    started = time.time()
    files, articles, texts, train, holdout = _dl_frames()
    device = dd._device(torch)
    model, tokenizer = dd.load_pretrained(output / dd.MODEL_DIR, None)
    model.to(device).eval()
    dd.log.info("x13 D: scoring %d articles on %s", len(articles), device)
    predict = dd.make_predict(model, make_encode(tokenizer), device)
    proba = dd.length_sorted_proba(articles.text, predict)
    row = pd.Series(np.arange(len(articles)), index=articles.article_id)
    row = row[~row.index.duplicated()]
    holdout_pred = dd.predicted_labels(proba[row[holdout.article_id].to_numpy()])
    tfidf = json.loads((MEASURES["T"] / "summary.json").read_text())
    title_dl = json.loads(Path("data/processed/direction-dl-v1/summary.json").read_text())
    extra = {
        "measure": "D",
        "method": f"{dd.MODEL_ID}@{dd.MODEL_REVISION[:12]} fine-tuned on title + excerpt "
        f"(max {DL_MAX_LENGTH} tokens); score = P(낙관) - P(비관)",
        "training": training,
        "holdout_metrics": dc.metrics(holdout.label, holdout_pred),
        "title_only_reference": title_dl["holdout_metrics"],
        "x13_tfidf_holdout_metrics": tfidf["holdout_metrics"],
        "baseline": dc.baseline_accuracy(train.label, holdout.label),
        "score_runtime_seconds": round(time.time() - started, 1),
    }
    summary = _write_measure(output, files, articles, proba, extra)
    m = summary["holdout_metrics"]
    dd.log.info(
        "x13 D holdout acc %.4f F1 %.4f κ %.4f", m["accuracy"], m["macro_f1"], m["cohen_kappa"]
    )


# ---------------------------------------------------------------------------- workspace


WORKSPACE_LINKS = [
    "data/processed/kb-v1",
    "data/processed/direction-dl-v1",
    "data/processed/direction-v1-wideC",
    "data/reference",
    "artifacts/seoul-full-news-v1-panel",
    "artifacts/seoul-ext2011-v1-panel",
]


def make_workspace(name: str, measure: Path, root: Path = Path(".")) -> Path:
    """A directory where the original v2 stages read ``measure`` as direction-v1."""
    root = root.resolve()
    workspace = (root / WORKSPACES / name).resolve()
    if workspace.exists():
        raise ValueError(f"{workspace}가 이미 있습니다.")
    for item in WORKSPACE_LINKS:
        link = workspace / item
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(root / item)
    (workspace / "data/processed/direction-v1").symlink_to((root / measure).resolve())
    for item in ("data/processed/study-v2", "artifacts/study-v2-models", "tmp/logs"):
        (workspace / item).mkdir(parents=True)
    return workspace


def _stage_workspace(args) -> None:
    print(make_workspace(args.name, args.measure))


# ---------------------------------------------------------------------------- C2 news arm


def c2_news_specs() -> dict:
    from housing_workbench import study_v2_replication as rep

    spec = {"table": "c2n", "horizon": 3, "start": rep.C2_START, "end": rep.C2_END,
            "grids": ("wide",), "role": "§13 C2 news arm"}  # fmt: skip
    return {"C2_N+": {**spec, "b": "N+", "a": "F+"}, "C2_SN+": {**spec, "b": "SN+", "a": "S+"}}


def c2_news_features() -> dict:
    from housing_workbench import study_v2_robustness as rb

    return {
        "F+": rb.GROUPS["F+"],
        "S+": rb.GROUPS["S+"],
        "N+": rb.GROUPS["N+"],
        "SN+": [*rb.GROUPS["S+"], *v2.NEWS],
    }


def build_c2_news_table(news: pd.DataFrame) -> pd.DataFrame:
    from housing_workbench import study_v2_replication as rep
    from housing_workbench import study_v2_robustness as rb

    base = v2.build_table(
        v2._read(v2.KB_MONTHLY), v2._read(v2.PANEL), news, v2._read(v2.PANEL_HISTORY)
    )
    kb_weekly = pd.read_csv(v2.KB_WEEKLY, dtype={"gu_code": str})
    post = rb.post_survey_returns(kb_weekly, sorted(base.month.unique()))
    table = base.drop(columns="complete").merge(
        post[["gu_code", "month", "post_survey_ret"]], on=["gu_code", "month"], how="left",
        validate="one_to_one",
    )  # fmt: skip
    columns = sorted({c for features in c2_news_features().values() for c in features})
    table["complete"] = table[columns].notna().all(axis=1) & table.month.between(
        rep.C2_TRAIN_START, rep.C2_END
    )
    return v2.prepare(table)


def _stage_c2news(args) -> None:
    from housing_workbench import study_v2_replication as rep

    output = X13 / "c2news_results.json"
    if output.exists():
        raise ValueError(f"{output}가 이미 있습니다.")
    rep.FEATURES["c2n"] = c2_news_features()
    news = v2._read(MEASURES["T15"] / "district_month_index.csv")
    table = build_c2_news_table(news)
    specs = c2_news_specs()
    parts, rows, ar = [], [], {}
    for name, spec in specs.items():
        for group in (spec["a"], spec["b"]):
            part = rep.real_predictions(table, spec, group, "wide")
            part["comparison"], part["grid"] = name, "wide"
            parts.append(part)
        diffs, params = rep.run_placebo(table, spec, "wide", rep.PLACEBO_SEEDS, args.jobs)
        rows += [{"comparison": name, "grid": "wide", "seed": s, "diff": d}
                 for s, d in zip(rep.PLACEBO_SEEDS, diffs, strict=True)]  # fmt: skip
        ar[f"{name}/wide"] = params
        print(f"{name} done", flush=True)
    predictions = pd.concat(parts, ignore_index=True)
    placebo = pd.DataFrame(rows)
    results = rep.analyze(predictions, placebo, ar, comparisons=specs, stored=lambda n, s: None)
    stored = json.loads(Path("data/processed/study-v2/replication_results.json").read_text())
    c2 = stored["comparisons"]["C2"]["grids"]["wide"]
    f_plus = predictions.loc[
        predictions.comparison.eq("C2_SN+") & predictions.feature_group.eq("S+")
    ]
    t15 = json.loads((MEASURES["T15"] / "summary.json").read_text())
    X13.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(X13 / "c2news_predictions_private.csv", index=False)
    placebo.to_csv(X13 / "c2news_placebo.csv", index=False)
    v2._write_json(
        output,
        {
            "created_at": v2._now(),
            "protocol": PROTOCOL + ".3 (C2 뉴스 팔)",
            "label": LABEL,
            "classifier": "T15: §13 T 설정을 가장 이른 달 2014-01~2015-12 라벨 제목으로만 학습",
            "classifier_holdout_2016_2019": t15["holdout_metrics"],
            "classifier_chosen_C": t15["chosen_C"],
            "complete_rows": int(table.complete.sum()),
            "c2_stored_mae_s_plus": c2["mae_b"],
            "c2_reproduced_mae_s_plus": float(
                (f_plus.y_pred - f_plus.y_true).abs().groupby(f_plus.month).mean().mean()
            ),
            "note": "2014-01~2015-12 학습 행의 뉴스 점수는 T15의 학습 표본 안 점수입니다. "
            "원점 2016-01 이후 시험 행은 학습 밖 점수입니다.",
            **results,
        },
    )
    for name in specs:
        row = results["comparisons"][name]["grids"]["wide"]
        print(name, round(row["diff_b_minus_a"], 4), row["ci_95"], row["dm_one_sided_p"],
              row["strong_placebo"]["empirical_p"], row["bh_q"])  # fmt: skip


# ---------------------------------------------------------------------------- v1 RQ3


V1_PANELS = {
    "original_lexicon": Path("artifacts/seoul-full-news-v1-panel"),
    "j1_title_classifier": Path("artifacts/seoul-widet-v1-panel"),
    "x13_title_excerpt": Path("artifacts/seoul-x13t-v1-panel"),
}


def _stage_v1_rq3(args) -> None:
    from housing_workbench.clustering import cluster_districts
    from housing_workbench.plan_tests import (
        CLUSTER_TRAINING_END,
        panel_as_of_month,
        rq3_interaction_test,
    )

    lexicon = pd.read_csv(
        V1_PANELS["original_lexicon"] / "district_month.csv", dtype={"gu_code": str}
    )
    clustering = cluster_districts(lexicon, training_end=CLUSTER_TRAINING_END, seed=42)
    assignments = pd.DataFrame(clustering["assignments"])
    runs = {}
    for name, directory in V1_PANELS.items():
        panel = pd.read_csv(directory / "district_month.csv", dtype={"gu_code": str})
        manifest = json.loads((directory / "manifest.json").read_text())
        runs[name] = rq3_interaction_test(
            panel, assignments, horizon=24, as_of_month=panel_as_of_month(manifest)
        )
        print(name, runs[name]["joint_wald"]["p_value"])
    v2._write_json(
        X13 / "v1_rq3.json",
        {
            "created_at": v2._now(),
            "protocol": PROTOCOL + ".3 (v1 RQ3)",
            "model": "target ~ news_tone × C(type) + price_per_m2 + jeonse_ratio + base_rate "
            "+ trade_cnt + ret_12m (24개월, Driscoll–Kraay)",
            "selected_k": clustering["selected_k"],
            "runs": runs,
        },
    )


# ---------------------------------------------------------------------------- label kit


KIT_COLUMNS = ["id", "날짜", "제목", "본문 발췌", "라벨_1", "라벨_2", "메모"]
KIT_GUIDE_REPLACE = {
    "뉴스 제목 라벨링 안내": "뉴스 제목 + 본문 발췌 라벨링 안내",
    "'라벨링' 시트의 제목 200개마다, 그 제목이": "'라벨링' 시트의 기사 200개마다, 제목과 본문 발췌가",
    "1. 제목만 보고 판단합니다.": "1. 제목과 본문 발췌(본문 앞 200자)를 함께 보고 판단합니다.",
    "id·날짜·제목 열과": "id·날짜·제목·본문 발췌 열과",
}


def kit_guide() -> list[str]:
    from housing_workbench import study_v2_more as more

    lines = []
    for line in more.GUIDE:
        for old, new in KIT_GUIDE_REPLACE.items():
            line = line.replace(old, new)
        lines.append(line)
    return lines


def write_kit_workbook(sample: pd.DataFrame, path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    from housing_workbench import study_v2_more as more

    font, bold = Font(name="맑은 고딕", size=12), Font(name="맑은 고딕", size=12, bold=True)
    book = Workbook()
    guide = book.active
    guide.title = "안내"
    guide.column_dimensions["A"].width = 110
    for i, line in enumerate(kit_guide(), start=1):
        cell = guide.cell(row=i, column=1, value=line)
        cell.font = Font(name="맑은 고딕", size=14, bold=True) if i == 1 else font
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet = book.create_sheet("라벨링")
    sheet.append(KIT_COLUMNS)
    for row in sample.itertuples(index=False):
        sheet.append([row.id, row.month, row.title, row.excerpt, None, None, None])
    for column, width in {"A": 8, "B": 10, "C": 50, "D": 80, "E": 10, "F": 10, "G": 30}.items():
        sheet.column_dimensions[column].width = width
    fill = PatternFill("solid", fgColor="DDE6F0")
    for cell in sheet[1]:
        cell.font, cell.fill = bold, fill
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.font = font
            cell.alignment = Alignment(wrap_text=cell.column_letter in "CDG", vertical="top")
    sheet.freeze_panes = "A2"
    validation = DataValidation(
        type="list", formula1='"' + ",".join(more.HUMAN_LABELS) + '"', allow_blank=True,
        showErrorMessage=True, errorTitle="허용되지 않는 값", error="상승, 하락, 중립 중 하나를 고르세요.",
    )  # fmt: skip
    validation.add(f"E2:F{len(sample) + 1}")
    sheet.add_data_validation(validation)
    book.active = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def _stage_label_kit(args) -> None:
    import shutil

    import joblib

    from housing_workbench import study_v2_more as more

    if KIT.exists() and any(KIT.iterdir()):
        raise ValueError(f"{KIT}가 이미 있습니다. 라벨을 지우지 않도록 덮어쓰지 않습니다.")
    files = [Path(p) for p in FILES_LIST.read_text().split()]
    articles = load_corpus(files)
    texts = earliest_texts(articles)
    old = set(pd.read_csv(OLD_KIT_KEY, dtype=str).title_id)
    pool = texts.loc[texts.month.between(*more.HOLDOUT) & ~texts.title_id.isin(old)]
    pool = pool.reset_index(drop=True)
    bundle = joblib.load(MEASURES["T"] / "model_private.joblib")
    proba = _class_columns(chunked_proba(bundle["vectorizer"], bundle["model"], pool.text),
                           bundle["model"].classes_)  # fmt: skip
    scored = pool.copy()
    for k, name in enumerate(dc.CLASSES):
        scored[f"p_{name}"] = proba[:, k]
    scored["predicted"] = np.asarray(dc.CLASSES)[proba.argmax(axis=1)]
    scored["polarity"] = scored["p_낙관"] - scored["p_비관"]
    sample = more.stratified_sample(scored)
    sample["excerpt"] = sample.article_id.map(articles.set_index("article_id").excerpt)
    d_scores = MEASURES["D"] / "article_scores_private.parquet"
    if d_scores.exists():
        d = pd.read_parquet(d_scores).set_index("article_id")
        columns = [f"p_{name}" for name in dc.CLASSES]
        sample["predicted_d"] = np.asarray(dc.CLASSES)[
            d.loc[sample.article_id, columns].to_numpy().argmax(axis=1)
        ]
    KIT.mkdir(parents=True, exist_ok=True)
    write_kit_workbook(sample, WORKBOOK)
    sheet = sample[["id", "month", "title", "excerpt"]].assign(
        annotator_1="", annotator_2="", adjudicated="", memo=""
    )
    sheet.to_csv(KIT / "sheet.csv", index=False, encoding="utf-8-sig")
    key_columns = ["id", "title_id", "article_id", "month", "stratum", "stratum_population",
                   "predicted", "p_낙관", "p_중립", "p_비관", "polarity"]  # fmt: skip
    if "predicted_d" in sample:
        key_columns.append("predicted_d")
    sample[key_columns].to_csv(KIT / "key_private.csv", index=False, encoding="utf-8-sig")
    population = scored.predicted.value_counts().to_dict()
    v2._write_json(
        KIT / "kit_summary.json",
        {
            "created_at": v2._now(),
            "protocol": PROTOCOL + ".5",
            "holdout_months": list(more.HOLDOUT),
            "pool_unique_titles": int(len(pool)),
            "excluded_label_kit_v2_titles": int(len(old)),
            "population_by_predicted_class": population,
            "sample_by_predicted_class": more.PER_CLASS,
            "seed": more.KIT_SEED,
            "files": {
                p.name: v2._sha(p) for p in (WORKBOOK, KIT / "sheet.csv", KIT / "key_private.csv")
            },
            "llm_used": False,
            "labels_filled": False,
        },
    )
    if args.copy_to:
        shutil.copyfile(WORKBOOK, args.copy_to)
    print(f"kit: {len(sample)} articles, population {population}")


def ai_workbook_path(labeler: str) -> Path:
    model = labeler.removeprefix("ai:")
    short = model.split("-")[1] if model.startswith("claude-") and "-" in model else model
    return KIT / f"{WORKBOOK.stem}_AI라벨-{short}.xlsx"


def _stage_ai_labels(args) -> None:
    """Merge AI part files into a marked COPY of the blank kit workbook (protocol §13.6)."""
    from housing_workbench import study_v2_more as more

    labeler = more.parse_labeler(args.labeler)
    if labeler == "human":
        raise ValueError("ai-labels는 ai:<모델> 라벨러만 받습니다.")
    key = pd.read_csv(KIT / "key_private.csv", dtype=str, encoding="utf-8-sig")
    labels = more.read_ai_parts(args.parts, set(key.id))
    dest = ai_workbook_path(labeler)
    more.write_ai_workbook(WORKBOOK, labels, dest, labeler, {"라벨_1": "label"}, "메모")
    print(json.dumps({"labeler": labeler, "items": len(labels), "workbook": dest.name,
                      "label_counts": labels.label.value_counts().to_dict(),
                      "sha256": v2._sha(dest)}, ensure_ascii=False))  # fmt: skip


def _stage_label_score(args) -> None:
    from housing_workbench import study_v2_more as more

    labeler = more.parse_labeler(args.labeler)
    for sheet in (args.sheet, args.sheet2):
        if sheet:
            more.check_sheet_labeler(sheet, labeler)
    key = pd.read_csv(KIT / "key_private.csv", dtype=str, encoding="utf-8-sig")
    key = key.astype({"stratum_population": int})
    labels = more.read_labels(args.sheet)
    if args.sheet2:
        second = more.read_labels(args.sheet2)[["id", "label_2"]]
        labels = labels.drop(columns="label_2").merge(second, on="id", how="left")
    result = {**more.labeler_fields(labeler), "label_input": "제목 + 본문 발췌(앞 200자)"}
    result["T"] = more.score_labels(labels, key, bootstrap=True)
    if "predicted_d" in key:
        result["D"] = more.score_labels(
            labels, key.assign(predicted=key.predicted_d), bootstrap=True
        )
        merged = key.merge(labels, on="id", how="left", validate="one_to_one")
        result["T_vs_D"] = more.compare_models(
            merged.label_1.map(more.TO_CLASSIFIER), merged.predicted, merged.predicted_d, merged
        )
    result.update(created_at=v2._now(), protocol=PROTOCOL + ".5", llm_used=labeler != "human")
    if labeler != "human":
        result["protocol_amendment"] = PROTOCOL + ".6"
    result["sheets"] = {str(p): v2._sha(p) for p in (args.sheet, args.sheet2) if p}
    out = more.label_scores_path(X13 / "label_scores.json", labeler)
    v2._write_json(out, result)
    print(result["basis"], out.name,
          json.dumps({m: result[m]["vs_label_1"]["accuracy"] for m in ("T", "D") if m in result}))  # fmt: skip


# ---------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_excerpt")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("corpus")
    p = sub.add_parser("tfidf")
    p.add_argument("--name", choices=["T", "T15"], required=True)
    p.add_argument("--train-end", default=dc.TRAIN_END)
    p.add_argument("--jobs", type=int, default=5)
    sub.add_parser("bridge")
    sub.add_parser("dl-train")
    sub.add_parser("dl-score")
    p = sub.add_parser("workspace")
    p.add_argument("--name", required=True)
    p.add_argument("--measure", type=Path, required=True)
    p = sub.add_parser("c2news")
    p.add_argument("--jobs", type=int, default=8)
    sub.add_parser("v1-rq3")
    p = sub.add_parser("label-kit")
    p.add_argument("--copy-to", type=Path)
    p = sub.add_parser("ai-labels")
    p.add_argument("--labeler", required=True, help="ai:<모델 id>")
    p.add_argument("--parts", type=Path, nargs="+", required=True)
    p = sub.add_parser("label-score")
    p.add_argument("--sheet", type=Path, required=True)
    p.add_argument("--sheet2", type=Path)
    p.add_argument("--labeler", required=True, help="human 또는 ai:<모델 id> (출력에 기록)")
    args = parser.parse_args(argv)
    if args.command == "tfidf" and args.name == "T15":
        args.train_end = T15_TRAIN_END
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    stages = {
        "corpus": _stage_corpus,
        "tfidf": _stage_tfidf,
        "bridge": _stage_bridge,
        "dl-train": _stage_dl_train,
        "dl-score": _stage_dl_score,
        "workspace": _stage_workspace,
        "c2news": _stage_c2news,
        "v1-rq3": _stage_v1_rq3,
        "label-kit": _stage_label_kit,
        "ai-labels": _stage_ai_labels,
        "label-score": _stage_label_score,
    }
    try:
        stages[args.command](args)
    except (ValueError, FileNotFoundError, FileExistsError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
