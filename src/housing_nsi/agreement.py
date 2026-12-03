"""Agreement statistics for the annotator pilot and the human-gold scorer (protocol §4.3).

Inter-prompt agreement (no human labels needed): Fleiss κ over the four prompt variants and
pairwise Cohen κ, for each task. Time and sentiment are only defined for 포함 items, so their
κ is computed on items every compared variant labelled 포함 (reported with n).

Gold scorer: LLM labels (each variant and the majority vote) against the human gold workbook.
Gates (protocol §4.3): relevance κ ≥ 0.6 and sentiment κ ≥ 0.5, else stop before the main batch.
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from housing_nsi.annotate import RELEVANCE, SENTIMENT, TIME, VARIANTS

TASKS = {"relevance": RELEVANCE, "time": TIME, "sentiment": SENTIMENT}
GATES = {"relevance": 0.6, "sentiment": 0.5}


def cohen_kappa(a, b) -> float:
    a, b = np.asarray(a, dtype=object), np.asarray(b, dtype=object)
    if len(a) == 0:
        return float("nan")
    cats = sorted(set(a) | set(b))
    po = float(np.mean(a == b))
    pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def fleiss_kappa(labels: np.ndarray) -> float:
    """labels: items × raters array of category values (no missing)."""
    labels = np.asarray(labels, dtype=object)
    n_items, n_raters = labels.shape
    if n_items == 0:
        return float("nan")
    cats = sorted(set(labels.ravel()))
    counts = np.array([[np.sum(row == c) for c in cats] for row in labels], dtype=float)
    p_j = counts.sum(axis=0) / (n_items * n_raters)
    p_i = (np.sum(counts**2, axis=1) - n_raters) / (n_raters * (n_raters - 1))
    pe = float(np.sum(p_j**2))
    return float("nan") if pe == 1 else (float(p_i.mean()) - pe) / (1 - pe)


def wide(labels: pd.DataFrame, task: str) -> pd.DataFrame:
    """items × variants table of one task's labels (None where unparsed)."""
    return labels.pivot(index="id", columns="variant", values=task).reindex(columns=list(VARIANTS))


def _complete(table: pd.DataFrame, rel: pd.DataFrame, task: str, cols: list[str]) -> pd.DataFrame:
    sub = table[cols]
    keep = sub.notna().all(axis=1) & rel[cols].notna().all(axis=1)
    if task != "relevance":
        keep &= rel[cols].eq("포함").all(axis=1)
    return sub[keep]


def inter_prompt(labels: pd.DataFrame) -> dict:
    rel = wide(labels, "relevance")
    out = {}
    for task in TASKS:
        table = wide(labels, task)
        full = _complete(table, rel, task, list(VARIANTS))
        pairs = {}
        for a, b in combinations(VARIANTS, 2):
            sub = _complete(table, rel, task, [a, b])
            pairs[f"{a}-{b}"] = {"kappa": round(cohen_kappa(sub[a], sub[b]), 3), "n": len(sub),
                                 "agreement": round(float((sub[a] == sub[b]).mean()), 3)
                                 if len(sub) else None}  # fmt: skip
        out[task] = {
            "fleiss_kappa": round(fleiss_kappa(full.to_numpy()), 3),
            "n_all_four": len(full),
            "unanimous_share": round(float(full.nunique(axis=1).eq(1).mean()), 3) if len(full) else None,
            "pairwise": pairs,
            "mean_pairwise_kappa": round(float(np.nanmean([p["kappa"] for p in pairs.values()])), 3),
        }  # fmt: skip
    return out


def distributions(labels: pd.DataFrame) -> dict:
    out = {}
    for v in VARIANTS:
        sub = labels[labels.variant == v]
        inc = sub[sub.relevance == "포함"]
        out[v] = {
            "parsed": int(sub.relevance.notna().sum()),
            "relevance": {c: int((sub.relevance == c).sum()) for c in RELEVANCE},
            "time": {c: int((inc.time == c).sum()) for c in TIME},
            "sentiment": {c: int((inc.sentiment == c).sum()) for c in SENTIMENT},
        }
    return out


def majority_vote(labels: pd.DataFrame) -> pd.DataFrame:
    """Majority over parsed variants. Relevance ties (2–2) go to 포함 (recall first, protocol §4 ③).
    Time/sentiment: plurality among variants that said 포함; ties → None (flagged)."""
    rows = []
    for item_id, group in labels.groupby("id", sort=True):
        g = group[group.relevance.notna()]
        row = {"id": item_id, "n_parsed": len(g), "relevance": None, "time": None,
               "sentiment": None, "relevance_tie": False, "time_tie": False,
               "sentiment_tie": False}  # fmt: skip
        if len(g):
            votes = Counter(g.relevance)
            row["relevance_tie"] = votes["포함"] == votes["제외"]
            row["relevance"] = "포함" if votes["포함"] >= votes["제외"] else "제외"
            if row["relevance"] == "포함":
                inc = g[g.relevance == "포함"]
                for task in ("time", "sentiment"):
                    top = Counter(inc[task]).most_common()
                    if len(top) > 1 and top[0][1] == top[1][1]:
                        row[f"{task}_tie"] = True
                    else:
                        row[task] = top[0][0]
        rows.append(row)
    return pd.DataFrame(rows)


def majority_summary(majority: pd.DataFrame) -> dict:
    inc = majority[majority.relevance == "포함"]
    return {
        "items": len(majority),
        "relevance": {c: int((majority.relevance == c).sum()) for c in RELEVANCE},
        "relevance_ties": int(majority.relevance_tie.sum()),
        "time": {c: int((inc.time == c).sum()) for c in TIME} | {"tie": int(inc.time_tie.sum())},
        "sentiment": {c: int((inc.sentiment == c).sum()) for c in SENTIMENT}
        | {"tie": int(inc.sentiment_tie.sum())},
    }


# ------------------------------------------------------------------ human gold scorer

GOLD_COLUMNS = {
    "id": "id",
    "관련성": "relevance",
    "시점": "time",
    "감성": "sentiment",
    "메모": "memo",
}


def read_gold(workbook: Path) -> pd.DataFrame:
    sheet = pd.read_excel(workbook, sheet_name="라벨링", dtype=str)
    gold = sheet.rename(columns=GOLD_COLUMNS)[list(GOLD_COLUMNS.values())]
    for col in ("relevance", "time", "sentiment"):
        gold[col] = gold[col].where(gold[col].notna(), None)
        gold[col] = gold[col].map(lambda x: x.strip() if isinstance(x, str) else x)
    return gold


def _macro_f1(y_true, y_pred, cats) -> float:
    y_true, y_pred = np.asarray(y_true, dtype=object), np.asarray(y_pred, dtype=object)
    scores = []
    for c in cats:
        tp = np.sum((y_true == c) & (y_pred == c))
        fp = np.sum((y_true != c) & (y_pred == c))
        fn = np.sum((y_true == c) & (y_pred != c))
        denom = 2 * tp + fp + fn
        scores.append(2 * tp / denom if denom else np.nan)
    return float(np.nanmean(scores)) if scores else float("nan")


def score_against_gold(
    gold: pd.DataFrame, pred: pd.DataFrame, key: pd.DataFrame | None = None
) -> dict:
    """gold/pred: id, relevance, time, sentiment. Unparsed predictions count as errors for
    relevance (as 제외, the costlier miss). Time/sentiment on items both gold and pred say 포함."""
    df = gold.merge(pred, on="id", how="left", suffixes=("_g", "_p"))
    df = df[df.relevance_g.isin(RELEVANCE)]
    rel_p = df.relevance_p.where(df.relevance_p.isin(RELEVANCE), "제외")
    tp = int(((df.relevance_g == "포함") & (rel_p == "포함")).sum())
    recall = tp / max(int((df.relevance_g == "포함").sum()), 1)
    precision = tp / max(int((rel_p == "포함").sum()), 1)
    both = df[(df.relevance_g == "포함") & (rel_p == "포함")]
    t = both[both.time_g.isin(TIME) & both.time_p.isin(TIME)]
    s = both[both.sentiment_g.isin(SENTIMENT) & both.sentiment_p.isin(SENTIMENT)]
    out = {
        "n": len(df),
        "relevance": {"kappa": round(cohen_kappa(df.relevance_g, rel_p), 3),
                      "accuracy": round(float((df.relevance_g == rel_p).mean()), 3),
                      "include_recall": round(recall, 3), "include_precision": round(precision, 3),
                      "f1": round(2 * precision * recall / (precision + recall), 3)
                      if precision + recall else None},  # fmt: skip
        "time": {"n": len(t), "accuracy": round(float((t.time_g == t.time_p).mean()), 3) if len(t) else None,
                 "kappa": round(cohen_kappa(t.time_g, t.time_p), 3),
                 "current_accuracy": _binary_acc(t, "현재"), "future_accuracy": _binary_acc(t, "미래")},
        "sentiment": {"n": len(s), "kappa": round(cohen_kappa(s.sentiment_g, s.sentiment_p), 3),
                      "accuracy": round(float((s.sentiment_g == s.sentiment_p).mean()), 3) if len(s) else None,
                      "macro_f1": round(_macro_f1(s.sentiment_g, s.sentiment_p, SENTIMENT), 3)},
    }  # fmt: skip
    out["gate_pass"] = bool(out["relevance"]["kappa"] >= GATES["relevance"]
                            and out["sentiment"]["kappa"] >= GATES["sentiment"])  # fmt: skip
    if key is not None:
        by = {}
        for period, ids in key.groupby("period").id:
            sub_g = gold[gold.id.isin(set(ids))]
            if sub_g.relevance.isin(RELEVANCE).any():
                inner = score_against_gold(sub_g, pred)
                by[period] = {k: inner[k] for k in ("n", "relevance", "time", "sentiment")}
        out["by_period"] = by
    return out


def _binary_acc(frame: pd.DataFrame, part: str) -> float | None:
    """BOK-style per-output accuracy: does each side mark `part` (현재+미래 counts for both)?"""
    if not len(frame):
        return None
    g = frame.time_g.str.contains(part, regex=False)
    p = frame.time_p.str.contains(part, regex=False)
    return round(float((g == p).mean()), 3)


def score_pilot(gold: pd.DataFrame, labels: pd.DataFrame, key: pd.DataFrame | None = None) -> dict:
    labelled = gold[gold.relevance.isin(RELEVANCE)]
    result = {"gold_labelled": len(labelled), "gates": GATES, "by_variant": {}}
    for v in VARIANTS:
        pred = labels.loc[labels.variant == v, ["id", "relevance", "time", "sentiment"]]
        result["by_variant"][v] = score_against_gold(gold, pred, key)
    maj = majority_vote(labels)[["id", "relevance", "time", "sentiment"]]
    result["majority"] = score_against_gold(gold, maj, key)
    return result


def include_by_stratum(majority: pd.DataFrame, key: pd.DataFrame, population: dict) -> dict:
    """Majority-vote 포함 share by period/stratum, and population-weighted per period (the gold
    sample oversamples the ad / non-Seoul / future cue strata, protocol §4.1)."""
    df = majority.merge(key, on="id")
    df["cell"] = df.period + "/" + df.stratum
    cells = df.groupby("cell").relevance.apply(lambda s: float((s == "포함").mean()))
    weighted = {}
    for period in sorted(df.period.unique()):
        names = [c for c in cells.index if c.startswith(period + "/")]
        total = sum(population[c] for c in names)
        weighted[period] = round(sum(cells[c] * population[c] for c in names) / total, 3)
    return {"by_cell": {c: round(v, 3) for c, v in cells.items()}, "population_weighted": weighted}
