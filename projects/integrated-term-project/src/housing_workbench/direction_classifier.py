"""Housing-direction news classifier: TF-IDF + multinomial logistic regression (study-v2 §3).

The appendix-B Sonnet title labels serve only as annotator labels (already collected). The
measure itself is a classical model trained on 2014-01..2019-12 titles; every file holding
titles or the fitted model stays in git-ignored ``data/processed``.

    python -m housing_workbench.direction_classifier run --files-list tmp/wide_news_files.txt \
        --labels data/processed/llm-tone-v1/title_labels_private.csv \
        --dictionary data/reference/seoul_dong_to_gu.csv --output data/processed/direction-v1
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    cohen_kappa_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.model_selection import TimeSeriesSplit

from housing_workbench.dong_matching import _months, _read_dictionary, expand_mentions
from housing_workbench.llm_tone import _title_id
from housing_workbench.location_matching import assign, entity_names
from housing_workbench.news_sentiment import _save_new_json, _sha256, load_articles
from housing_workbench.wide_news import read_wide_locations, tone_index

TRAIN_END = "2019-12"
HOLDOUT_START = "2020-01"
CLASSES = ["낙관", "중립", "비관"]
C_GRID = [0.25, 0.5, 1, 2, 4]
SEED = 42
LLM_ROLE = "annotator labels only (appendix B, already collected); measure is TF-IDF+LR"
VECTORIZER = {"analyzer": "char_wb", "ngram_range": (2, 4), "min_df": 5, "sublinear_tf": True}


def earliest_titles(articles: pd.DataFrame) -> pd.DataFrame:
    """Unique titles (title_id, title, month); a title in several months keeps the earliest."""
    frame = articles[["title", "month"]].copy()
    frame["title_id"] = frame.title.map(_title_id)
    frame = frame.sort_values("month", kind="stable").drop_duplicates("title_id")
    return frame[["title_id", "title", "month"]].reset_index(drop=True)


def split_labeled(
    titles: pd.DataFrame, labels: dict[str, str]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Labeled titles → (train: month <= 2019-12 sorted by month, holdout: month >= 2020-01)."""
    labeled = titles.assign(label=titles.title_id.map(labels)).dropna(subset=["label"])
    train = labeled.loc[labeled.month <= TRAIN_END].sort_values("month", kind="stable")
    return train.reset_index(drop=True), labeled.loc[labeled.month >= HOLDOUT_START].reset_index(
        drop=True
    )


def make_vectorizer() -> TfidfVectorizer:
    return TfidfVectorizer(**VECTORIZER)


def make_model(c: float) -> LogisticRegression:
    return LogisticRegression(C=c, max_iter=2000, random_state=SEED, class_weight=None)


def fit(texts, labels, c: float) -> tuple[TfidfVectorizer, LogisticRegression]:
    vectorizer = make_vectorizer()
    return vectorizer, make_model(c).fit(vectorizer.fit_transform(texts), labels)


def score(vectorizer, model, texts) -> np.ndarray:
    """P(낙관) - P(비관)."""
    proba = model.predict_proba(vectorizer.transform(texts))
    column = {label: k for k, label in enumerate(model.classes_)}
    return proba[:, column["낙관"]] - proba[:, column["비관"]]


def metrics(truth, predicted) -> dict:
    precision, recall, f1, support = precision_recall_fscore_support(
        truth, predicted, labels=CLASSES, zero_division=0
    )
    return {
        "n": int(len(truth)),
        "accuracy": float(accuracy_score(truth, predicted)),
        "macro_f1": float(f1_score(truth, predicted, labels=CLASSES, average="macro")),
        "cohen_kappa": float(cohen_kappa_score(truth, predicted, labels=CLASSES)),
        "confusion_matrix": {
            "labels": CLASSES,
            "rows_true_cols_predicted": confusion_matrix(truth, predicted, labels=CLASSES).tolist(),
        },
        "per_class": {
            label: {
                "precision": float(precision[k]),
                "recall": float(recall[k]),
                "f1": float(f1[k]),
                "support": int(support[k]),
            }
            for k, label in enumerate(CLASSES)
        },
    }


def cross_validate(train: pd.DataFrame, grid=C_GRID, folds: int = 5) -> list[dict]:
    """Time-ordered CV (train sorted by month); macro-F1 per fold and its mean for each C."""
    splits = list(TimeSeriesSplit(n_splits=folds).split(train))
    rows = []
    for c in grid:
        fold_f1 = []
        for fit_idx, test_idx in splits:
            vec, model = fit(train.title.iloc[fit_idx], train.label.iloc[fit_idx], c)
            predicted = model.predict(vec.transform(train.title.iloc[test_idx]))
            fold_f1.append(
                float(
                    f1_score(train.label.iloc[test_idx], predicted, labels=CLASSES, average="macro")
                )
            )
        rows.append({"C": c, "fold_macro_f1": fold_f1, "mean_macro_f1": float(np.mean(fold_f1))})
    return rows


def last_fold_metrics(train: pd.DataFrame, c: float, folds: int = 5) -> dict:
    fit_idx, test_idx = list(TimeSeriesSplit(n_splits=folds).split(train))[-1]
    vec, model = fit(train.title.iloc[fit_idx], train.label.iloc[fit_idx], c)
    predicted = model.predict(vec.transform(train.title.iloc[test_idx]))
    return metrics(train.label.iloc[test_idx], predicted)


def baseline_accuracy(train_labels, holdout_labels) -> dict:
    majority = pd.Series(train_labels).value_counts().idxmax()
    return {
        "train_majority_class": majority,
        "accuracy_with_train_majority": float((pd.Series(holdout_labels) == majority).mean()),
        "holdout_majority_share": float(
            pd.Series(holdout_labels).value_counts(normalize=True).max()
        ),
    }


def seoul_monthly_tone(scope: pd.DataFrame, months) -> pd.Series:
    return scope.loc[scope.month.isin(months)].groupby("month").polarity.mean().rename("seoul_tone")


def build_index(scope: pd.DataFrame, months) -> tuple[pd.DataFrame, dict]:
    index, stats = tone_index(scope, months)
    index = index.merge(seoul_monthly_tone(scope, months), on="month", how="left")
    return index, stats


def _run(args) -> None:
    started = time.time()
    output = args.output
    if output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    files = [Path(p) for p in args.files_list.read_text().split()]
    dictionary, ambiguous = _read_dictionary(args.dictionary)
    articles = load_articles(files)
    titles = earliest_titles(articles)
    frame = pd.read_csv(args.labels, dtype=str)
    labels = dict(zip(frame.title_id, frame.label, strict=True))
    train, holdout = split_labeled(titles, labels)
    cv = cross_validate(train, grid=args.c_grid)
    best = max(cv, key=lambda row: row["mean_macro_f1"])["C"]
    vectorizer, model = fit(train.title, train.label, best)
    holdout_metrics = metrics(holdout.label, model.predict(vectorizer.transform(holdout.title)))
    last_fold = last_fold_metrics(train, best)
    scores = pd.DataFrame(
        {"title_id": titles.title_id, "polarity": score(vectorizer, model, titles.title)}
    )
    output.mkdir(parents=True)
    scores.to_csv(output / "title_scores_private.csv", index=False)
    joblib.dump({"vectorizer": vectorizer, "model": model}, output / "model_private.joblib")
    months = _months()
    expanded = expand_mentions(articles, dictionary, ambiguous)
    assigned = assign(expanded, read_wide_locations(files), entity_names(dictionary, "primary"))
    scope = assigned.loc[assigned.month.isin(months)].copy()
    scope["polarity"] = scope.title.map(_title_id).map(scores.set_index("title_id").polarity)
    index, stats = build_index(scope, months)
    index.to_csv(output / "district_month_index.csv", index=False)
    summary = {
        "protocol": "docs/study-v2-protocol.md 3",
        "method": "TfidfVectorizer(char_wb 2-4gram) + multinomial LogisticRegression; "
        "score = P(낙관) - P(비관); district rule appendix F primary; MIN_ARTICLES fallback",
        "llm_role": LLM_ROLE,
        "hyperparameters": {
            "vectorizer": {**VECTORIZER, "ngram_range": list(VECTORIZER["ngram_range"])},
            "logistic_regression": {"C": best, "max_iter": 2000, "class_weight": None},
            "c_grid": args.c_grid,
            "cv": "TimeSeriesSplit(n_splits=5) over training titles sorted by month, macro-F1",
            "random_state": SEED,
        },
        "cv": cv,
        "chosen_C": best,
        "last_cv_fold_metrics": last_fold,
        "holdout_metrics": holdout_metrics,
        "baseline": baseline_accuracy(train.label, holdout.label),
        "counts": {
            "unique_titles": int(len(titles)),
            "labeled_train": int(len(train)),
            "labeled_holdout": int(len(holdout)),
            "train_label_counts": train.label.value_counts().to_dict(),
            "holdout_label_counts": holdout.label.value_counts().to_dict(),
            "vocabulary": int(len(vectorizer.vocabulary_)),
        },
        "index_stats": stats,
        "sha256": {
            "inputs": {p.name: _sha256(p) for p in [*files, args.labels, args.dictionary]},
            "outputs": {
                name: _sha256(output / name)
                for name in (
                    "title_scores_private.csv",
                    "model_private.joblib",
                    "district_month_index.csv",
                )
            },
        },
        "public_files": ["district_month_index.csv", "summary.json"],
        "original_text_public": False,
        "runtime_seconds": round(time.time() - started, 1),
        "created_at": datetime.now(UTC).isoformat(),
    }
    _save_new_json(output / "summary.json", summary)
    print(
        f"C={best} holdout={holdout_metrics['accuracy']:.3f} fallback={stats['seoul_fallback_share']:.3f}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.direction_classifier")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run")
    p.add_argument("--files-list", type=Path, required=True)
    p.add_argument("--labels", type=Path, required=True)
    p.add_argument("--dictionary", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--c-grid", type=float, nargs="+", default=C_GRID)
    args = parser.parse_args(argv)
    try:
        _run(args)
    except (ValueError, FileExistsError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
