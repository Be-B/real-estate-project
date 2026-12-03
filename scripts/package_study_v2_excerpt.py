"""Package study v2 §13 (title + excerpt re-analysis) into public_artifacts/current/study_v2.json.

uv run --all-extras python scripts/package_study_v2_excerpt.py

Writes only the ``excerpt`` key of study_v2.json (other keys are left as they are). Every
news-dependent comparison is extracted with the same function from the original v2 output
directory and from each §13 workspace, so the rows line up one to one. Aggregates only: no
titles, excerpts, article ids or KB index values.
"""

import json
from pathlib import Path

import pandas as pd
from package_study_v2 import OUTPUT, _round

from housing_workbench.signal_search import compare

ORIGINAL = Path("data/processed/study-v2")
WORKSPACES = {"T": Path("tmp/x13-ws/T"), "D": Path("tmp/x13-ws/D"), "B": Path("tmp/x13-ws/B")}
MEASURES = {
    "T": Path("data/processed/direction-x13-tfidf"),
    "T15": Path("data/processed/direction-x13-tfidf15"),
    "D": Path("data/processed/direction-x13-dl"),
    "B": Path("data/processed/direction-x13-bridge"),
}
X13 = Path("data/processed/x13")
KIT = Path("data/processed/label-kit-v3/kit_summary.json")
V1_RUNS = {"original": "seoul-widet", "T": "seoul-x13t"}
V1_PLACEBO = {
    "original": Path("data/processed/wide-news-v1/placebo_widet_h6.json"),
    "T": X13 / "v1_placebo_h6.json",
}
V1_HORIZONS = (6, 12, 24)
RQ1_KEYS = ("positive_months", "negative_months", "positive_mean_pct", "negative_mean_pct",
            "difference_pp", "block_ci_95", "status")  # fmt: skip


def _read(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def _row(label, diff, ci, p, q=None, holm=None, placebo=None, extra=None) -> dict:
    return {"test": label, "diff": diff, "ci_95": ci, "p": p, "bh_q": q, "holm_p": holm,
            "placebo_p": placebo, **(extra or {})}  # fmt: skip


def significant(row: dict) -> bool | None:
    """The original decision rule of each row: Holm 5%, else BH 10%, else CI excludes 0."""
    if row.get("holm_p") is not None:
        return row["holm_p"] < 0.05
    if row.get("bh_q") is not None:
        return row["bh_q"] < 0.10
    ci = row.get("ci_95")
    if ci and None not in ci:
        return ci[0] > 0 or ci[1] < 0
    return None


def v2_rows(out: Path) -> dict[str, dict]:
    """Every news-dependent v2 comparison in one output directory, keyed by test label."""
    rows: dict[str, dict] = {}
    results = _read(out / "results.json")
    if results is None:
        return rows
    bh = {r["test"]: r["bh_q"] for r in results["bh_fdr_10pct"]}
    for name in ("Q1", "Q2"):
        r = results["primary"][name]
        rows[f"{name} ridge h=1 (주)"] = _row(
            f"{name} ridge h=1", r["diff_b_minus_a"], r["ci_95"], r["p_value"],
            holm=r["holm_p"], placebo=r["placebo"]["empirical_p"],
            extra={"mae_a": r["mae_a"], "mae_b": r["mae_b"]},
        )  # fmt: skip
    for r in results["secondary"]:
        label = f"{r['question']} {r['model']} h={r['horizon']}"
        rows[label] = _row(
            label, r["diff_b_minus_a"], r["ci_95"], r["p_value"], q=bh.get(label),
            placebo=(r.get("placebo") or {}).get("empirical_p"),
        )  # fmt: skip
    for r in (results.get("weekly") or {}).get("comparisons", []):
        label = f"weekly {r['question']}"
        rows[label] = _row(label, r["diff_b_minus_a"], r["ci_95"], r["p_value"], q=bh.get(label))
    for variable, block in results["q3"].items():
        for kind in ("level", "change"):
            label = f"Q3 {kind} {variable}"
            item = block[kind]
            rows[label] = _row(
                label, item.get("r"), None, item.get("p_value_adjusted"), q=bh.get(label)
            )
    d = results["districts"]["Q2"]
    rows["Q2 구별 안정성"] = _row(
        "Q2 districts", None, None, d["stability_perm_p_one_sided"],
        extra={k: d[k] for k in ("districts_improving", "stability_spearman",
                                 "districts_fdr_10pct", "placebo_share_at_least_real")},
    )  # fmt: skip
    robust = _read(out / "robustness_results.json")
    for r in (robust or {}).get("comparisons", []):
        label = f"§8 {r['check']} {r['b']} − {r['a']} h={r['horizon']}"
        rows[label] = _row(
            label, r["diff_b_minus_a"], r["ci_95"], r["p_value"], q=r["bh_q"],
            placebo=r["placebo"]["empirical_p"],
        )  # fmt: skip
    replication = _read(out / "replication_results.json")
    for name, block in (replication or {}).get("comparisons", {}).items():
        for grid, r in block["grids"].items():
            label = f"§9 {name} {grid}"
            rows[label] = _row(
                label, r["diff_b_minus_a"], r["ci_95"], r.get("dm_one_sided_p"),
                q=r.get("bh_q"), holm=r.get("holm_p"),
                placebo=(r.get("strong_placebo") or {}).get("empirical_p"),
            )  # fmt: skip
    q2 = _read(out / "dl_q2_results.json")
    for r in (q2 or {}).get("indexes", {}).get("tfidf_v1", {}).get("comparisons", []):
        label = f"§9.4 wide α {r['b']} − {r['a']} h={r['horizon']}"
        rows[label] = _row(label, r["diff_b_minus_a"], r["ci_95"], r["p_value"])
    weekly = _read(out / "dl_weekly_timing.json")
    for variant, block in (weekly or {}).get("variants", {}).items():
        for r in block["comparisons"]:
            label = f"§9.4 weekly {variant} {r['question']}"
            rows[label] = _row(label, r["diff_b_minus_a"], r["ci_95"], r["p_value"])
    return rows


def v1_rows(prefix: str, placebo_path: Path) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    for h in V1_HORIZONS:
        models = Path("artifacts") / f"{prefix}-h{h}-models" / "predictions.csv"
        research = _read(Path("artifacts") / f"{prefix}-h{h}-research" / "research.json")
        if not models.exists() or research is None:
            continue
        predictions = pd.read_csv(models, dtype={"gu_code": str, "month": str})
        for group in ("B1", "B2"):
            for r in compare(predictions, group=group, reference="B0", horizon=h, block=h):
                label = f"v1 RQ2 {r['model']} {group}−B0 h={h}"
                rows[label] = _row(label, r["diff"], r["ci_95"], r["dm_p"],
                                   extra={"ci_status": r["ci_status"]})  # fmt: skip
        hyp = research["news_hypothesis"]
        rows[f"v1 RQ1 h={h}"] = _row(
            f"v1 RQ1 h={h}", hyp.get("difference_pp"), hyp.get("block_ci_95"), None,
            extra={k: hyp.get(k) for k in RQ1_KEYS},
        )  # fmt: skip
    placebo = _read(placebo_path)
    if placebo:
        for r in placebo["original"]:
            shuffled = [
                c["diff"] for s in placebo["shuffled"] for c in s["comparisons"]
                if c["model"] == r["model"]
            ]  # fmt: skip
            key = f"v1 RQ2 {r['model']} B1−B0 h=6"
            if key in rows:
                rows[key]["placebo_shuffles"] = shuffled
                rows[key]["placebo_beats_real"] = int(sum(d <= r["diff"] for d in shuffled))
    return rows


def side_by_side(original: dict, new: dict[str, dict]) -> list[dict]:
    out = []
    for label, row in original.items():
        item = {"test": label, "original": row}
        for name, rows in new.items():
            other = rows.get(label)
            item[name] = other
            if other is None or row.get("diff") is None or other.get("diff") is None:
                continue
            same_sign = (row["diff"] < 0) == (other["diff"] < 0)
            item[f"verdict_{name}"] = (
                "원래와 같음" if same_sign and significant(row) == significant(other) else "달라짐"
            )
        out.append(item)
    return out


def _classifier(name: str) -> dict | None:
    summary = _read(MEASURES[name] / "summary.json")
    if summary is None:
        return None
    keep = ("measure", "method", "chosen_C", "holdout_window", "holdout_metrics",
            "title_only_reference", "baseline", "counts", "index_stats", "articles_scored",
            "articles_without_excerpt", "corr_with_original_title_index")  # fmt: skip
    out = {k: summary.get(k) for k in keep if k in summary}
    if "training" in summary:
        t = summary["training"]
        out["training"] = {k: t.get(k) for k in ("hyperparameters", "counts", "best_step",
                                                 "best_valid_macro_f1", "train_seconds")}  # fmt: skip
    return out


def excerpt() -> dict:
    original = v2_rows(ORIGINAL)
    new = {name: v2_rows(path / "data/processed/study-v2") for name, path in WORKSPACES.items()}
    new = {name: rows for name, rows in new.items() if rows}
    v1_original = v1_rows(V1_RUNS["original"], V1_PLACEBO["original"])
    v1_new = {"T": v1_rows(V1_RUNS["T"], V1_PLACEBO["T"])}
    c2 = _read(X13 / "c2news_results.json")
    rq3 = _read(X13 / "v1_rq3.json")
    corpus = _read(X13 / "corpus_check.json")
    kit = _read(KIT)
    return {
        "protocol": "docs/study-v2-protocol.md §13",
        "label": "재분석·탐색적: 원래 결과를 모두 본 뒤 등록. 원래 판정을 대체하지 않음",
        "verdict_rule": "원래와 같음 = 부호와 원래 기준(홀름 5% → BH 10% → CI)의 유의 여부가 같음",
        "corpus": {k: v for k, v in (corpus or {}).items() if k != "per_month"},
        "bridge": _read(MEASURES["B"] / "summary.json"),
        "classifiers": {name: _classifier(name) for name in ("T", "D", "T15")},
        "v2": side_by_side(original, new),
        "v1": side_by_side(v1_original, v1_new),
        "v1_rq3": {
            name: {k: run.get(k) for k in ("joint_wald", "sample", "news_tone_slopes") if k in run}
            for name, run in (rq3 or {}).get("runs", {}).items()
        },
        "c2_news_arm": None
        if c2 is None
        else {
            "classifier_holdout_2016_2019": c2["classifier_holdout_2016_2019"],
            "classifier_chosen_C": c2["classifier_chosen_C"],
            "c2_reproduced_mae_s_plus": c2["c2_reproduced_mae_s_plus"],
            "c2_stored_mae_s_plus": c2["c2_stored_mae_s_plus"],
            "note": c2["note"],
            "comparisons": {
                name: {
                    k: block["grids"]["wide"].get(k)
                    for k in (
                        "mae_a",
                        "mae_b",
                        "diff_b_minus_a",
                        "ci_95",
                        "dm_one_sided_p",
                        "bh_q",
                        "significant_fdr_10pct",
                    )
                }
                | {"strong_placebo_p": block["grids"]["wide"]["strong_placebo"]["empirical_p"]}
                for name, block in c2["comparisons"].items()
            },  # fmt: skip
        },
        "label_kit": None
        if kit is None
        else {
            k: kit[k]
            for k in (
                "pool_unique_titles",
                "population_by_predicted_class",
                "sample_by_predicted_class",
                "seed",
                "llm_used",
                "labels_filled",
            )
        },  # fmt: skip
        "label_scores": _read(X13 / "label_scores.json"),
        "unchanged": "Q1·C2(설문), RQ4(§11), RQ5–RQ8(§12), §10 유튜브는 뉴스 지수를 입력으로 "
        "쓰지 않아 다시 계산하지 않았습니다.",
    }


def main() -> None:
    payload = json.loads(OUTPUT.read_text())
    payload["excerpt"] = _round(excerpt())
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(
        f"excerpt: {len(payload['excerpt']['v2'])} v2 rows, {len(payload['excerpt']['v1'])} v1 rows"
    )


if __name__ == "__main__":
    main()
