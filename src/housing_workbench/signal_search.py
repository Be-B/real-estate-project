"""Pre-registered news signal search (improvement-protocol appendix I, commit 8769b36).

Appendix K (2026-11-30) replaces the LLM-label location index with the classifier location
index (seoul-newskl) and the LLM topic tone with classifier title scores; no LLM is used.
Runs the fixed comparisons, then the package script applies one Benjamini–Hochberg
correction (FDR 10%) over every DM absolute-error p-value of the appendix.

    uv run --all-extras python -m housing_workbench.signal_search --artifacts artifacts
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

TEST_START = "2022-01"
REPORTING_LAG = 1
SEED = 42
MEASURES = {"location": "seoul-newskl-v1-panel", "lexicon": "seoul-full-news-v1-panel"}
H6_REFERENCES = {"location": "seoul-newskl-h6-models", "lexicon": "seoul-horizon-h6-models"}
TOPIC_COUNT = 10  # LDA topics; the protocol fixes only "top 4 training-period topics"
TOP_TOPICS = 4
DISTRICT_GROUPS = {
    "gangnam3": ("11680", "11650", "11710"),  # 강남·서초·송파
    "mapo_yongsan_seongdong": ("11440", "11170", "11200"),  # 마포·용산·성동
    "nowon_dobong_gangbuk": ("11350", "11320", "11305"),  # 노원·도봉·강북
}
# Pinned local classifier title scores (title_id, polarity), appendix J/K; no LLM.
SCORES_PATH = Path("data/processed/wide-news-v1/title_scores_private.csv")
NEWS_DIR = Path("data/raw/bigkinds")


def run_specs() -> list[dict]:
    """Every new holdout run of items 1-4 (item 5 reuses the saved 6-month runs)."""
    specs = []
    for measure in MEASURES:
        short = "kloc" if measure == "location" else "lex"
        for horizon in (1, 3):
            specs.append(
                {
                    "run_id": f"seoul-sig-h{horizon}-{short}",
                    "item": 1,
                    "measure": measure,
                    "horizon": horizon,
                    "target": "price",
                }
            )
        for horizon in (3, 6):
            specs.append(
                {
                    "run_id": f"seoul-sig-trade-h{horizon}-{short}",
                    "item": 2,
                    "measure": measure,
                    "horizon": horizon,
                    "target": "trade",
                }
            )
        specs.append(
            {
                "run_id": f"seoul-sig-jeonse-h6-{short}",
                "item": 3,
                "measure": measure,
                "horizon": 6,
                "target": "jeonse",
            }
        )
    specs.append(
        {
            "run_id": "seoul-sig-ktopic-h6",
            "item": 4,
            "measure": "location",
            "horizon": 6,
            "target": "price",
            "topic_tone": True,
        }
    )
    return specs


def test_end(as_of_month: str, horizon: int) -> str:
    """Last origin month whose label is mature at the data month (same as earlier runs)."""
    return str(pd.Period(as_of_month, freq="M") - horizon - REPORTING_LAG)


def topic_tone(
    articles: pd.DataFrame,
    labels: pd.DataFrame,
    training_end: str,
    *,
    n_topics: int = TOPIC_COUNT,
    top: int = TOP_TOPICS,
    tokenizer: str = "kiwi",
) -> tuple[pd.DataFrame, dict]:
    """Seoul monthly mean title score within each of the top training-period LDA topics.

    ``labels`` holds ``title_id`` and a numeric ``polarity`` (classifier score).

    The LDA is fitted on titles up to ``training_end`` only; every title gets its argmax
    topic, and topics are ranked by their share of training-period titles.
    """
    from housing_workbench.llm_tone import _title_id
    from housing_workbench.news import fit_news_topics

    articles = articles.reset_index(drop=True)
    fit = fit_news_topics(
        articles, training_end, n_topics=n_topics, tokenizer=tokenizer, return_article_topics=True
    )
    if fit.get("status") != "ok":
        raise ValueError(f"주제 모델을 적합하지 못했습니다: {fit.get('status')}")
    topics = pd.Series(fit.pop("article_topics"), index=articles.index)
    in_training = articles.month.le(training_end)
    prevalence = (
        topics.loc[in_training]
        .value_counts(normalize=True)
        .reindex(range(1, n_topics + 1))
        .fillna(0)
    )
    selected = sorted(prevalence.index, key=lambda k: (-prevalence[k], k))[:top]
    lookup = dict(zip(labels.title_id, labels.polarity.astype(float), strict=True))
    polarity = articles.title.map(lambda title: lookup.get(_title_id(title))).astype(float)
    work = pd.DataFrame({"month": articles.month, "topic": topics, "polarity": polarity})
    work = work.loc[work.topic.isin(selected) & work.polarity.notna()]
    grouped = work.groupby(["month", "topic"]).polarity
    months = sorted(articles.month.unique())
    columns = {k: f"topic_tone_{rank}" for rank, k in enumerate(selected, start=1)}
    table = grouped.mean().unstack().reindex(index=months, columns=selected).rename(columns=columns)
    counts = grouped.size().unstack().reindex(index=months, columns=selected).fillna(0)
    table.attrs["training_end"] = training_end
    terms = {row["topic"]: row["terms"] for row in fit["topics"]}
    info = {
        "training_end": training_end,
        "n_topics": n_topics,
        "selected_top": top,
        "text_processor": fit["text_processor"],
        "training_articles_fitted": fit["training_articles"],
        "vocabulary_size": fit["vocabulary_size"],
        "scored_title_share": float(polarity.notna().mean()),
        "topics": [
            {
                "rank": rank,
                "column": columns[k],
                "lda_topic": int(k),
                "training_title_share": float(prevalence[k]),
                "terms": terms[k],
                "monthly_scored_titles_min": int(counts[k].min()),
                "monthly_scored_titles_median": float(counts[k].median()),
                "months_missing": int(table[columns[k]].isna().sum()),
            }
            for rank, k in enumerate(selected, start=1)
        ],
        "all_topic_training_shares": {int(k): float(v) for k, v in prevalence.items()},
    }
    return table, info


def benjamini_hochberg(p_values) -> np.ndarray:
    """BH step-up adjusted p-values (q-values), capped at 1."""
    p = np.asarray(p_values, float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="stable")
    scaled = p[order] * m / np.arange(1, m + 1)
    adjusted = np.minimum.accumulate(scaled[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(adjusted, 1.0)
    return q


def subgroup_labels(predictions: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    """District group and regime (sign of the row district's origin-month ret_12m)."""
    from housing_workbench.validation import price_labels

    frame = price_labels(panel, 6, REPORTING_LAG)
    ret = frame.assign(gu_code=frame.gu_code.astype(str)).set_index(["gu_code", "month"]).ret_12m
    codes = predictions.gu_code.astype(str)
    group = pd.Series("other", index=predictions.index)
    for name, members in DISTRICT_GROUPS.items():
        group[codes.isin(members)] = name
    values = ret.reindex(pd.MultiIndex.from_arrays([codes, predictions.month.astype(str)]))
    values = pd.Series(values.to_numpy(), index=predictions.index)
    regime = pd.Series(pd.NA, index=predictions.index, dtype="object")
    regime[values.gt(0)] = "regime_positive"
    regime[values.lt(0)] = "regime_negative"
    return pd.DataFrame({"district_group": group, "regime": regime, "ret_12m": values})


def compare(
    predictions: pd.DataFrame, *, group: str, reference: str, horizon: int, block: int
) -> list[dict]:
    """Same-model group − reference mean monthly |error| difference, block CI and DM (HLN)."""
    from housing_workbench.forecast_tests import compare_forecasts
    from housing_workbench.news_sentiment import compare_runs

    runs = {
        row["model"]: row
        for row in compare_runs(
            predictions,
            predictions,
            group_a=reference,
            group_b=group,
            block_months=block,
            seed=SEED,
        )["models"]
    }
    output = []
    for model, run in runs.items():
        side = predictions.loc[predictions.model.eq(model)]
        tests = compare_forecasts(
            side.loc[side.feature_group.eq(group)],
            side.loc[side.feature_group.eq(reference)],
            horizon=horizon,
            nested=True,
        )
        dm = tests["dm_absolute"]
        output.append(
            {
                "model": model,
                "group": group,
                "reference_group": reference,
                "paired_rows": run["paired_rows"],
                "months": run["months"],
                "missing_calendar_months": tests["missing_calendar_months"],
                "mae_reference": run["mae_pp"]["a"],
                "mae_model": run["mae_pp"]["b"],
                "diff": run["mean_error_difference_pp"],
                "ci_95": run["ci_95"],
                "ci_status": run["status"],
                "block_months": block,
                "dm_statistic": dm["statistic"],
                "dm_p": dm["p_value"],
                "dm_status": dm["status"],
                "dm_squared_p": tests["dm_squared"]["p_value"],
            }
        )
    return output


def identity(new: pd.DataFrame, old: pd.DataFrame, groups=None) -> dict:
    """Shared (model, group) predictions must match exactly on identical keys."""
    keys = ["model", "feature_group", "gu_code", "month"]
    shared = sorted(set(new.feature_group) & set(old.feature_group))
    if groups is not None:
        shared = [g for g in shared if g in groups]
    new = new.loc[new.feature_group.isin(shared)].astype({"gu_code": str, "month": str})
    old = old.loc[old.feature_group.isin(shared)].astype({"gu_code": str, "month": str})
    paired = new.merge(old, on=keys, how="outer", suffixes=("_new", "_old"), indicator=True)
    matched = paired._merge.eq("both")
    difference = (paired.y_pred_new - paired.y_pred_old).abs()
    return {
        "compared_groups": shared,
        "rows": int(matched.sum()),
        "unmatched_rows": int((~matched).sum()),
        "identical": bool(
            matched.all()
            and np.array_equal(paired.y_pred_new, paired.y_pred_old)
            and np.array_equal(paired.y_true_new, paired.y_true_old)
        ),
        "max_abs_difference": float(difference.max()) if matched.any() else None,
    }


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _articles(manifest: dict, news_dir: Path) -> pd.DataFrame:
    from housing_workbench.llm_tone import END, START
    from housing_workbench.news_sentiment import load_articles

    inputs = manifest["news"]["inputs"]
    paths = [news_dir / item["name"] for item in inputs]
    for path, item in zip(paths, inputs, strict=True):
        if _sha256(path) != item["sha256"]:
            raise ValueError(f"뉴스 파일 해시가 패널 기록과 다릅니다: {path.name}")
    articles = load_articles(paths)
    return articles.loc[articles.month.between(START, END)].reset_index(drop=True)


def _run(spec: dict, root: Path, news_dir: Path, labels_path: Path) -> None:
    from housing_workbench.artifacts import load_bundle
    from housing_workbench.cli import _runtime_info
    from housing_workbench.experiments import run_holdout
    from housing_workbench.validation import holdout_masks, price_labels

    panel_id = MEASURES[spec["measure"]]
    bundle = load_bundle(root / panel_id)
    as_of = pd.Timestamp(bundle.manifest["data_as_of"]).strftime("%Y-%m")
    end = test_end(as_of, spec["horizon"])
    tones, topic_info = None, None
    if spec.get("topic_tone"):
        frame = price_labels(bundle.panel, spec["horizon"], REPORTING_LAG)
        train, _ = holdout_masks(frame, TEST_START, end, as_of_month=as_of)
        training_end = str(frame.loc[train, "month"].max())
        labels = pd.read_csv(labels_path, dtype={"title_id": str})
        tones, topic_info = topic_tone(_articles(bundle.manifest, news_dir), labels, training_end)
        topic_info["title_scores_sha256"] = _sha256(labels_path)
    metrics, predictions, context = run_holdout(
        bundle.panel,
        test_start=TEST_START,
        test_end=end,
        horizon=spec["horizon"],
        reporting_lag=REPORTING_LAG,
        as_of_month=as_of,
        target=spec["target"],
        topic_tone=tones,
    )
    if topic_info is not None:
        context["topic_tone_feature"].update(topic_info)
    output = root / spec["run_id"]
    output.mkdir()
    metrics.to_csv(output / "metrics.csv", index=False)
    predictions.to_csv(output / "predictions.csv", index=False)
    if tones is not None:
        tones.rename_axis("month").to_csv(output / "topic_tone_monthly.csv")
    manifest = {
        "run_id": spec["run_id"],
        "parent_run_id": panel_id,
        "created_at": datetime.now(UTC).isoformat(),
        "protocol": "docs/improvement-protocol.md 부록 I (커밋 8769b36), 부록 K 측정치 교체",
        "signal_search": spec,
        "runtime": _runtime_info(),
        "panel_sha256": bundle.manifest.get("panel_sha256"),
        "experiment": context,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1, default=str) + "\n"
    )


PLACEBO_SEEDS = (42, 43, 44, 45, 46)


def placebo(spec: dict, root: Path, seeds=PLACEBO_SEEDS) -> dict:
    """Within-district shuffled news (appendix I placebo) for one item 1-3 run."""
    from housing_workbench.artifacts import load_bundle
    from housing_workbench.experiments import run_holdout
    from housing_workbench.wide_news import within_district_shuffle

    if spec.get("topic_tone"):
        raise ValueError("주제 논조 실행에는 구 안 섞기 검사를 적용하지 않습니다.")
    bundle = load_bundle(root / MEASURES[spec["measure"]])
    as_of = pd.Timestamp(bundle.manifest["data_as_of"]).strftime("%Y-%m")
    kwargs = dict(
        test_start=TEST_START,
        test_end=test_end(as_of, spec["horizon"]),
        horizon=spec["horizon"],
        reporting_lag=REPORTING_LAG,
        as_of_month=as_of,
        target=spec["target"],
    )
    saved = pd.read_csv(
        root / spec["run_id"] / "predictions.csv", dtype={"gu_code": str, "month": str}
    )
    original = compare(
        saved, group="B1", reference="B0", horizon=spec["horizon"], block=spec["horizon"]
    )
    shuffled = []
    for seed in seeds:
        _, predictions, _ = run_holdout(within_district_shuffle(bundle.panel, seed), **kwargs)
        rows = compare(
            predictions, group="B1", reference="B0", horizon=spec["horizon"], block=spec["horizon"]
        )
        shuffled.append({"seed": seed, "comparisons": rows})
        if seed == seeds[0]:
            # B0 has no news columns, so it must equal the saved run exactly.
            replay = identity(predictions, saved, groups=["baseline", "B0"])
    return {
        "run_id": spec["run_id"],
        "placebo": "news_tone and news_count permuted across months within each district",
        "seeds": list(seeds),
        "b0_replay_identity": replay,
        "original": original,
        "shuffled": shuffled,
        "created_at": datetime.now(UTC).isoformat(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    parser.add_argument("--news-dir", type=Path, default=NEWS_DIR)
    parser.add_argument("--labels", type=Path, default=SCORES_PATH, help="title_id,polarity CSV")
    parser.add_argument(
        "--placebo-runs", nargs="+", help="items 1-3 run ids: write <run>/placebo.json"
    )
    args = parser.parse_args(argv)
    if args.placebo_runs:
        specs = {spec["run_id"]: spec for spec in run_specs()}
        for run_id in args.placebo_runs:
            target = args.artifacts / run_id / "placebo.json"
            if target.exists():
                print(f"건너뜀(이미 있음): {target}")
                continue
            result = placebo(specs[run_id], args.artifacts)
            target.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
            print(f"저장: {target}")
        return 0
    for spec in run_specs():
        if (args.artifacts / spec["run_id"]).exists():
            print(f"건너뜀(이미 있음): {spec['run_id']}")
            continue
        _run(spec, args.artifacts, args.news_dir, args.labels)
        print(f"저장: {spec['run_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
