"""Study v2 §14: bridge to the housing-nsi news sentiment index (post hoc, all exploratory).

docs/study-v2-protocol.md §14 was committed before any stage below ran. The v2 design is
unchanged; only the news measure is replaced by an index rebuilt from the housing-nsi
article scores (read-only, ``data/nsi/scores-v1``; ``housing-nsi/data/scores-v1`` in the protocol):

* NSI   relevant articles (p_rel >= tau), score +1/0/-1 for 긍정/중립/부정
* NSIU  every article (no relevance filter, same sentiment model)
* ENSI  relevant articles whose time label is 미래 or 현재+미래

The original district rule, Seoul fallback (original code: monthly < 10 articles, weekly < 5;
protocol §14.9), publication-month timing and v2 stages are reused: ``workspace`` builds a directory whose ``data/processed/direction-v1``
points at the measure, and ``stage`` runs an original v2 stage there with
``study_v2.scored_scope`` swapped for the article-level measure scope
(``scripts/run_study_v2_bridge.sh``).

    python -m housing_workbench.study_v2_nsi measures
    python -m housing_workbench.study_v2_nsi workspace --name NSI
    python -m housing_workbench.study_v2_nsi stage study_v2 table        (inside a workspace)
    python -m housing_workbench.study_v2_nsi check --step table|predictions  (inside a workspace)

Titles and ids stay in git-ignored ``data/`` and ``tmp/``; public outputs are aggregates.
No LLM, no paid API, and the housing-nsi repository is only read.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import study_v2 as v2

PROTOCOL = "docs/study-v2-protocol.md §14"
LABEL = "사후·탐색적 (§14, v2·§13·housing-nsi 결과를 모두 본 뒤 등록)"
ROOT = Path(__file__).resolve().parents[2]
# housing_nsi private data (protocol §14.1 cites them under ``housing-nsi/data``; moved 2026-12-06).
NSI_DATA = ROOT / "data/nsi"
SCORES = NSI_DATA / "scores-v1/scores_private.parquet"
SCORES_SUMMARY = NSI_DATA / "scores-v1/summary.json"
NSI_MONTHLY = NSI_DATA / "index-v1/monthly_private.csv"
NSI_GU = NSI_DATA / "index-v1/gu_monthly_private.csv"
NSI_CORPUS = NSI_DATA / "scores-v1/corpus_private.parquet"
# §14.1: sha256 recorded in the protocol; a different file stops the run.
INPUT_SHA256 = {
    SCORES: "91f9f4fe9b2619a66cde32e58f24e8970ffa0b9160bf38a06044a1c6ff2263bd",
    SCORES_SUMMARY: "a6c33011396db3a19ea76e0996a71a91746d1c87cc85207c13042de8614335e0",
    NSI_MONTHLY: "056ef50dc670f40f011a3050fdc436817dedf8ee350e75813b9b1d6f12191938",
    NSI_GU: "55e3117b889f1565f95a257aa9fd63a53a9e71bc367081d21daaff8af80356d8",
    NSI_CORPUS: "8cdc6be44fd888f82a55f661f68cda785d56e39eb4a4c1a51712ee70985a1091",  # §14.10
}
# §14.10: the near-duplicate articles housing-nsi keeps and the original v2 loader drops.
EXPECTED_DROPPED_MONTHS = ["2014-07", "2014-12", "2014-12", "2015-01"]
FILES_LIST = Path("tmp/x13_files.txt")
DICTIONARY = Path("data/reference/seoul_dong_to_gu.csv")
MEASURES = {
    "NSI": Path("data/processed/direction-nsi-nsi"),
    "NSIU": Path("data/processed/direction-nsi-nsiu"),
    "ENSI": Path("data/processed/direction-nsi-ensi"),
}
# housing-nsi monthly columns each measure must reproduce (raw index, article count).
REFERENCE_COLUMNS = {
    "NSI": ("nsi_raw", "nsi_n"),
    "NSIU": ("nsi_u_raw", "all_n"),
    "ENSI": ("ensi_raw", "ensi_n"),
}
SCOPE_FILE = "scope_private.parquet"
SCOPE_COLUMNS = ["article_id", "published_at", "month", "title", "gu_mentions", "polarity"]
WORKSPACES = Path("tmp/nsi-ws")
ORIGINAL_OUT = ROOT / "data/processed/study-v2"
SENTIMENTS = ("긍정", "중립", "부정")
SENTIMENT_COLUMNS = ("p_pos", "p_neu", "p_neg")
POLARITY = {"긍정": 1.0, "중립": 0.0, "부정": -1.0}
FUTURE_TIMES = ("미래", "현재+미래")
TOLERANCE = 1e-12
STAGE_MODULES = ("study_v2", "study_v2_robustness", "study_v2_replication", "study_v2_extensions")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_inputs(expected: dict[Path, str] = INPUT_SHA256) -> dict[str, str]:
    out = {}
    for path, digest in expected.items():
        actual = sha256(path)
        if actual != digest:
            raise ValueError(f"housing-nsi 입력 파일이 계획서 §14.1의 해시와 다릅니다: {path.name}")
        out[path.name] = actual
    return out


# ---------------------------------------------------------------------------- labels


def article_labels(scores: pd.DataFrame, tau: float) -> pd.DataFrame:
    """housing-nsi ``index.article_labels`` rule (protocol §14.2) plus the score s."""
    out = pd.DataFrame({"article_id": scores.article_id.to_numpy()})
    out["relevant"] = scores.p_rel.to_numpy() >= tau
    cur, fut = scores.p_cur.to_numpy() >= 0.5, scores.p_fut.to_numpy() >= 0.5
    time = np.where(cur & fut, "현재+미래", np.where(fut, "미래", "현재")).astype(object)
    out["time"] = np.where(out.relevant, time, None)
    proba = scores[list(SENTIMENT_COLUMNS)].to_numpy()
    out["sentiment"] = np.asarray(SENTIMENTS, dtype=object)[proba.argmax(axis=1)]
    out["s"] = out.sentiment.map(POLARITY).astype(float)
    return out


def measure_mask(labels: pd.DataFrame, name: str) -> np.ndarray:
    """The article set A of a measure (protocol §14.2)."""
    if name == "NSI":
        return labels.relevant.to_numpy(bool)
    if name == "NSIU":
        return np.ones(len(labels), bool)
    if name == "ENSI":
        return labels.relevant.to_numpy(bool) & labels.time.isin(FUTURE_TIMES).to_numpy()
    raise ValueError(f"알 수 없는 측정입니다: {name}")


def raw_index(s: pd.Series) -> float:
    """(긍정 − 부정) / (긍정 + 중립 + 부정) = mean of s (the BOK/housing-nsi raw index)."""
    return float(s.mean())


# ---------------------------------------------------------------------------- scope and index


def assigned_scope(files_list: Path, dictionary_path: Path) -> pd.DataFrame:
    """``study_v2.scored_scope`` without the title scores: same articles, district rule
    and months."""
    from housing_workbench.dong_matching import _months, _read_dictionary, expand_mentions
    from housing_workbench.location_matching import assign, entity_names
    from housing_workbench.news_sentiment import load_articles
    from housing_workbench.wide_news import read_wide_locations

    files = [Path(p) for p in files_list.read_text().split()]
    dictionary, ambiguous = _read_dictionary(dictionary_path)
    articles = expand_mentions(load_articles(files), dictionary, ambiguous)
    assigned = assign(articles, read_wide_locations(files), entity_names(dictionary, "primary"))
    return assigned.loc[assigned.month.isin(_months())].reset_index(drop=True)


def measure_scope(scope: pd.DataFrame, labels: pd.DataFrame, name: str) -> pd.DataFrame:
    """Articles of measure ``name`` with polarity = s (article level)."""
    keyed = labels.set_index("article_id")
    missing = ~scope.article_id.isin(keyed.index)
    if missing.any():
        raise ValueError(f"housing-nsi 점수가 없는 기사가 {int(missing.sum())}건 있습니다.")
    joined = labels.loc[:, ["article_id"]].assign(keep=measure_mask(labels, name), s=labels.s)
    joined = joined.set_index("article_id").loc[scope.article_id]
    out = scope.loc[joined.keep.to_numpy()].copy()
    out["polarity"] = joined.s.to_numpy()[joined.keep.to_numpy()]
    return out.reset_index(drop=True)


def seoul_reproduction(index: pd.DataFrame, monthly: pd.DataFrame, name: str) -> dict:
    """Rebuilt Seoul raw index and counts vs housing-nsi ``monthly_private.csv`` (§14.4;
    reported only since §14.10, the original set lacks 4 near-duplicate articles)."""
    raw_col, n_col = REFERENCE_COLUMNS[name]
    seoul = index.groupby("month")[["seoul_tone", "seoul_count"]].first()
    reference = monthly.set_index("month").reindex(seoul.index)
    diff = (seoul.seoul_tone - reference[raw_col]).abs()
    counts_equal = bool((seoul.seoul_count.to_numpy() == reference[n_col].to_numpy()).all())
    return {
        "months": int(len(seoul)),
        "reference_columns": [raw_col, n_col],
        "max_abs_raw_difference": float(diff.max()),
        "counts_equal": counts_equal,
        "passed": bool(
            reference[raw_col].notna().all() and diff.max() <= TOLERANCE and counts_equal
        ),  # fmt: skip
    }


def own_set_reproduction(
    labels: pd.DataFrame, corpus: pd.DataFrame, monthly: pd.DataFrame, name: str, months
) -> dict:
    """§14.10 check 1: the label rule and formula on housing-nsi's own article set
    (``corpus``: article_id, month) reproduce ``monthly_private.csv`` exactly."""
    raw_col, n_col = REFERENCE_COLUMNS[name]
    frame = corpus.loc[corpus.month.isin(months), ["article_id", "month"]].merge(
        labels, on="article_id", how="left", validate="one_to_one"
    )
    if frame.s.isna().any():
        raise ValueError("housing-nsi 코퍼스에 점수가 없는 기사가 있습니다.")
    part = frame.loc[measure_mask(frame, name)]
    own = part.groupby("month").s.agg(["mean", "size"]).reindex(months)
    reference = monthly.set_index("month").reindex(months)
    diff = (own["mean"] - reference[raw_col]).abs()
    counts_equal = bool((own["size"].to_numpy() == reference[n_col].to_numpy()).all())
    return {
        "months": len(months),
        "reference_columns": [raw_col, n_col],
        "max_abs_raw_difference": float(diff.max()),
        "counts_equal": counts_equal,
        "passed": bool(diff.notna().all() and diff.max() <= TOLERANCE and counts_equal),
    }


def article_set_check(scope: pd.DataFrame, corpus: pd.DataFrame, months) -> dict:
    """§14.10 check 2: original set = housing-nsi set minus the 4 near-duplicates, same months."""
    reference = corpus.loc[corpus.month.isin(months), ["article_id", "month"]]
    merged = scope[["article_id", "month"]].merge(
        reference, on="article_id", how="outer", suffixes=("", "_nsi"), indicator=True
    )
    only_original = int(merged._merge.eq("left_only").sum())
    dropped = sorted(merged.loc[merged._merge.eq("right_only"), "month_nsi"].tolist())
    both = merged.loc[merged._merge.eq("both")]
    month_mismatch = int((both.month != both.month_nsi).sum())
    return {
        "original_articles": int(len(scope)),
        "housing_nsi_articles": int(len(reference)),
        "only_in_original": only_original,
        "only_in_housing_nsi_months": dropped,
        "shared_month_mismatches": month_mismatch,
        "passed": bool(
            only_original == 0 and month_mismatch == 0 and dropped == EXPECTED_DROPPED_MONTHS
        ),
    }


def gu_comparison(index: pd.DataFrame, gu: pd.DataFrame, name: str) -> dict | None:
    """Reported, not enforced: housing-nsi re-implemented the appendix-F rule (§14.4)."""
    count_col = {"NSI": "gu_n", "NSIU": "gu_all_n"}.get(name)
    if count_col is None:
        return None
    merged = index.merge(gu.astype({"gu_code": str}), on=["gu_code", "month"], how="left")
    out = {
        "cells": int(len(merged)),
        "count_column": count_col,
        "count_differs": int((merged.news_count != merged[count_col]).sum()),
    }
    if name == "NSI":
        own = ~merged.used_seoul_fallback
        tone_diff = (merged.news_tone - merged.gu_nsi_raw).abs()
        out["tone_differs_gt_1e-9"] = int((own & (tone_diff > 1e-9)).sum())
        out["max_abs_tone_difference"] = float(tone_diff[own].max()) if own.any() else None
    return out


def write_scope(scope: pd.DataFrame, path: Path) -> None:
    frame = scope[SCOPE_COLUMNS].copy()
    frame["gu_mentions"] = frame.gu_mentions.map(list)
    frame.to_parquet(path, index=False)


def read_scope(path: Path) -> pd.DataFrame:
    frame = pd.read_parquet(path)
    frame["gu_mentions"] = frame.gu_mentions.map(lambda values: tuple(values))
    return frame


def _stage_measures(args) -> None:
    from housing_workbench.direction_classifier import build_index
    from housing_workbench.dong_matching import _months

    for name in args.names:
        if MEASURES[name].exists():
            raise ValueError(f"{MEASURES[name]}가 이미 있습니다.")
    inputs = verify_inputs()
    tau = float(json.loads(SCORES_SUMMARY.read_text())["tau"])
    scores = pd.read_parquet(SCORES)
    labels = article_labels(scores, tau)
    del scores
    scope = assigned_scope(FILES_LIST, DICTIONARY)
    monthly = pd.read_csv(NSI_MONTHLY, dtype={"month": str})
    gu = pd.read_csv(NSI_GU, dtype={"gu_code": str, "month": str})
    corpus = pd.read_parquet(NSI_CORPUS, columns=["article_id", "month"])
    months = _months()
    set_check = article_set_check(scope, corpus, months)
    if not set_check["passed"]:
        raise ValueError(f"기사 묶음 점검(§14.10-2) 실패: {set_check}")
    for name in args.names:
        own = own_set_reproduction(labels, corpus, monthly, name, months)
        if not own["passed"]:
            raise ValueError(f"{name} 라벨·산식 점검(§14.10-1) 실패: {own}")
        part = measure_scope(scope, labels, name)
        index, stats = build_index(part, months)
        check = seoul_reproduction(index, monthly, name)  # reported, not enforced (§14.10)
        output = MEASURES[name]
        output.mkdir(parents=True)
        index.to_csv(output / "district_month_index.csv", index=False)
        write_scope(part, output / SCOPE_FILE)
        summary = {
            "protocol": PROTOCOL,
            "label": LABEL,
            "measure": name,
            "article_rule": "relevant = p_rel >= tau; time 현재/미래/현재+미래 from p_cur, p_fut >= 0.5; "
            "sentiment = argmax(긍정, 중립, 부정); s = +1/0/-1",
            "tau": tau,
            "labels": "claude-sonnet-5-5 training annotations; AI-only gold (claude-opus-5-5); "
            "no human validation",
            "scope_articles": int(len(scope)),
            "measure_articles": int(len(part)),
            "share_of_scope": float(len(part) / len(scope)),
            "months": [months[0], months[-1]],
            "index_stats": stats,
            "reproduction_on_housing_nsi_set": own,
            "article_set_check": set_check,
            "original_set_vs_housing_nsi_monthly": check,
            "gu_comparison_with_housing_nsi": gu_comparison(index, gu, name),
            "files_list_sha256": sha256(FILES_LIST),
            "dictionary_sha256": sha256(DICTIONARY),
            "inputs_sha256": inputs,
            "outputs_sha256": {
                f: sha256(output / f) for f in ("district_month_index.csv", SCOPE_FILE)
            },
            "public_files": ["district_month_index.csv", "summary.json"],
            "created_at": v2._now(),
        }
        v2._write_json(output / "summary.json", summary)
        print(name, json.dumps({k: summary[k] for k in ("measure_articles", "index_stats",
              "reproduction_on_housing_nsi_set", "original_set_vs_housing_nsi_monthly",
              "gu_comparison_with_housing_nsi")}, ensure_ascii=False))  # fmt: skip


# ---------------------------------------------------------------------------- stages in a workspace


def nsi_scored_scope(files_list: Path, dictionary_path: Path) -> pd.DataFrame:
    """Drop-in for ``study_v2.scored_scope``: the article-level scope of the measure that
    ``data/processed/direction-v1`` points at, refused unless built from the same files."""
    measure = Path("data/processed/direction-v1")
    summary = json.loads((measure / "summary.json").read_text())
    if sha256(files_list) != summary["files_list_sha256"]:
        raise ValueError("기사 파일 목록이 측정을 만든 목록과 다릅니다.")
    if sha256(dictionary_path) != summary["dictionary_sha256"]:
        raise ValueError("법정동 사전이 측정을 만든 사전과 다릅니다.")
    return read_scope(measure / SCOPE_FILE)


def run_stage(module_name: str, argv: list[str]) -> int:
    if module_name not in STAGE_MODULES:
        raise ValueError(f"허용되지 않은 단계 모듈입니다: {module_name}")
    module = importlib.import_module(f"housing_workbench.{module_name}")
    v2.scored_scope = nsi_scored_scope
    return int(module.main(argv) or 0)


def make_workspace(name: str, measure: Path, root: Path = Path(".")) -> Path:
    """§13 ``make_workspace`` layout under ``tmp/nsi-ws``."""
    from housing_workbench.study_v2_excerpt import WORKSPACE_LINKS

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
    print(make_workspace(args.name, MEASURES[args.name]))


# ---------------------------------------------------------------------------- sample checks


NEWS_FREE = ["gu_code", "month", *v2.GROUPS["S"], *(f"target_{h}" for h in v2.HORIZONS)]


def table_check(workspace: pd.DataFrame, original: pd.DataFrame) -> dict:
    """§14.5: same complete rows and identical non-news columns as the original v2 table."""
    same_keys = workspace[["gu_code", "month"]].equals(original[["gu_code", "month"]])
    same_mask = same_keys and bool((workspace.complete == original.complete).all())
    a, b = workspace[NEWS_FREE[2:]], original[NEWS_FREE[2:]]
    same_features = same_keys and bool(((a == b) | (a.isna() & b.isna())).all().all())
    return {
        "rows": int(len(workspace)),
        "complete_rows": int(workspace.complete.sum()),
        "original_complete_rows": int(original.complete.sum()),
        "same_complete_mask": bool(same_mask),
        "same_news_free_columns": bool(same_features),
        "news_fallback_rows": int(workspace.used_seoul_fallback.fillna(False).astype(bool).sum()),
        "passed": bool(same_mask and same_features),
    }


def prediction_check(workspace: pd.DataFrame, original: pd.DataFrame, groups) -> dict:
    keys = ["model", "feature_group", "horizon", "gu_code", "month"]
    out = {}
    for group in groups:
        a = workspace.loc[workspace.feature_group.eq(group)].sort_values(keys)
        b = original.loc[original.feature_group.eq(group)].sort_values(keys)
        same = len(a) == len(b) and a[keys].to_numpy().tolist() == b[keys].to_numpy().tolist()
        out[group] = {
            "rows": int(len(a)),
            "max_abs_difference": float(np.abs(a.y_pred.to_numpy() - b.y_pred.to_numpy()).max())
            if same
            else None,
        }
    return out


def _stage_check(args) -> None:
    path = v2.OUT / "bridge_checks.json"
    checks = json.loads(path.read_text()) if path.exists() else {}
    if args.step == "table":
        table = v2._read(v2.OUT / "model_table.csv")
        original = v2._read(ORIGINAL_OUT / "model_table.csv")
        result = table_check(table, original)
        checks["table"] = result
        v2._write_json(path, checks)
        print(json.dumps(result, ensure_ascii=False))
        if not result["passed"]:
            raise ValueError("모델링 표본이 원래 v2와 다릅니다(§14.5).")
        return
    dtype = {"gu_code": str, "month": str}
    base = prediction_check(
        pd.read_csv(v2.OUT / "predictions_base.csv", dtype=dtype),
        pd.read_csv(ORIGINAL_OUT / "predictions_base.csv", dtype=dtype),
        ("G0", "F", "baseline"),
    )
    survey = prediction_check(
        pd.read_csv(v2.OUT / "predictions_sentiment.csv", dtype=dtype),
        pd.read_csv(ORIGINAL_OUT / "predictions_sentiment.csv", dtype=dtype),
        ("S",),
    )
    checks["news_free_predictions"] = {**base, **survey}
    v2._write_json(path, checks)
    print(json.dumps(checks["news_free_predictions"], ensure_ascii=False))


# ---------------------------------------------------------------------------- NSI vs NSI-U


# §14.7 filter contrast: (file in the workspace, news group, horizon).
CONTRASTS = {
    "Q2 N − F h=1": ("predictions_sentiment.csv", "N", 1),
    "N − F h=3": ("predictions_sentiment.csv", "N", 3),
    "§8 N+ − F+ h=1": ("robustness_predictions.csv", "N+", 1),
    "§8 N+ − F+ h=3": ("robustness_predictions.csv", "N+", 3),
}


def filter_contrast(nsi: pd.DataFrame, nsiu: pd.DataFrame, group: str, horizon: int) -> dict:
    """Mean monthly |error_NSI| − |error_NSI-U| of the same ridge news model (= d_NSI − d_NSIU,
    the F/F+ side being identical), moving-block CI with block = h, seed 42. Descriptive."""
    from housing_workbench.news_sentiment import compare_runs

    def pick(frame):
        keep = frame.model.eq("ridge") & frame.feature_group.eq(group) & frame.horizon.eq(horizon)
        return frame.loc[keep]

    result = compare_runs(pick(nsiu), pick(nsi), group_a=group, group_b=group,
                          block_months=horizon, seed=v2.SEED)["models"][0]  # fmt: skip
    return {
        "nsi_minus_nsiu": result["mean_error_difference_pp"],
        "ci_95": result["ci_95"],
        "months": result["months"],
        "block_months": horizon,
        "mae_nsi": result["mae_pp"]["b"],
        "mae_nsiu": result["mae_pp"]["a"],
    }


# ---------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        if argv[:1] == ["stage"]:
            if len(argv) < 2:
                raise ValueError("stage 다음에 모듈 이름이 필요합니다.")
            return run_stage(argv[1], argv[2:])
        parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_nsi")
        sub = parser.add_subparsers(dest="command", required=True)
        p = sub.add_parser("measures")
        p.add_argument("--names", nargs="+", choices=list(MEASURES), default=list(MEASURES))
        p = sub.add_parser("workspace")
        p.add_argument("--name", choices=list(MEASURES), required=True)
        p = sub.add_parser("check")
        p.add_argument("--step", choices=["table", "predictions"], required=True)
        args = parser.parse_args(argv)
        {"measures": _stage_measures, "workspace": _stage_workspace, "check": _stage_check}[
            args.command
        ](args)
    except (ValueError, FileNotFoundError, FileExistsError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
