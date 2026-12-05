"""Agreement statistics for the annotator pilot and the human-gold scorer (protocol §4.3).

Inter-prompt agreement (no human labels needed): Fleiss κ over the four prompt variants and
pairwise Cohen κ, for each task. Time and sentiment are only defined for 포함 items, so their
κ is computed on items every compared variant labelled 포함 (reported with n).

Gold scorer: LLM labels (each variant and the majority vote) against the gold workbook.
Gates (protocol §4.3): relevance κ ≥ 0.6 and sentiment κ ≥ 0.5, else stop before the main batch.

Labeler kind (protocol §12): the gold may be human or AI (``ai:<model>``). Every score records
it; AI gold lives only in a marked copy (``…_AI라벨-….xlsx`` with a 라벨러 sheet) and its scores
are "AI(<model>) 기준 일치도", never "사람 기준 정확도".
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


# ------------------------------------------------------------------ labeler kind

LABELER_SHEET = "라벨러"
_MODEL_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789.-_")
AI_PART_COLUMNS = ["id", "relevance", "time", "sentiment", "memo"]


def parse_labeler(value: str) -> str:
    """``human`` or ``ai:<model>`` (lower-case model id)."""
    value = (value or "").strip()
    model = value.removeprefix("ai:")
    if value == "human" or (value.startswith("ai:") and model and set(model) <= _MODEL_CHARS):
        return value
    raise ValueError(f"--labeler는 human 또는 ai:<모델 id>여야 합니다: {value!r}")


def labeler_fields(labeler: str) -> dict:
    labeler = parse_labeler(labeler)
    ai = labeler != "human"
    basis = f"AI({labeler.removeprefix('ai:')}) 기준" if ai else "사람 기준"
    out = {
        "labeler": labeler,
        "labeler_kind": "ai" if ai else "human",
        "basis": basis,
        "metric_wording": f"{basis} 일치도" if ai else "사람 기준 정확도",
        "human_validation": not ai,
    }
    if ai:
        out["gate_note"] = (
            "관문 기준은 §4.3 그대로지만 AI 골드로 통과한 것은 사람 골드보다 약한 근거입니다 "
            "(같은 회사 계열 모델이라 오류가 상관되어 일치도가 부풀려질 수 있음, protocol §12)."
        )
    return out


def labeler_slug(labeler: str) -> str:
    return parse_labeler(labeler).replace(":", "-")


def workbook_labeler(path: Path) -> str:
    """The labeler written in the workbook's 라벨러 sheet (A1); ``human`` when there is none."""
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    if LABELER_SHEET not in book.sheetnames:
        return "human"
    return parse_labeler(str(book[LABELER_SHEET]["A1"].value or ""))


def check_workbook_labeler(path: Path, labeler: str) -> None:
    found = workbook_labeler(path)
    if found != parse_labeler(labeler):
        raise ValueError(
            f"{Path(path).name}의 라벨러는 {found}인데 --labeler {labeler}로 채점하려 했습니다."
        )


def read_ai_parts(paths, ids) -> tuple[pd.DataFrame, dict]:
    """AI gold part files → one frame of id/relevance/time/sentiment/memo.

    Refuses missing/extra/duplicate ids, unknown values, and 포함 rows without time or
    sentiment. Time/sentiment written on 제외 rows are blanked (the guideline leaves them empty)
    and counted in the returned notes."""
    frames = []
    for path in paths:
        frame = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
        frame.columns = [c.strip() for c in frame.columns]
        if not set(AI_PART_COLUMNS) <= set(frame.columns):
            raise ValueError(f"{Path(path).name}: 열이 {AI_PART_COLUMNS}가 아닙니다.")
        frame = frame[AI_PART_COLUMNS].map(lambda v: v.strip() if isinstance(v, str) else v)
        frames.append(frame)
    df = pd.concat(frames, ignore_index=True)
    problems = []
    if df.id.duplicated().any():
        problems.append(f"중복 id {int(df.id.duplicated().sum())}개")
    missing, extra = set(ids) - set(df.id), set(df.id) - set(ids)
    if missing:
        problems.append(f"빠진 id {len(missing)}개")
    if extra:
        problems.append(f"키에 없는 id {len(extra)}개")
    if (~df.relevance.isin(RELEVANCE)).any():
        problems.append(f"관련성 값 오류 {int((~df.relevance.isin(RELEVANCE)).sum())}개")
    inc = df.relevance == "포함"
    for task, cats in (("time", TIME), ("sentiment", SENTIMENT)):
        bad = inc & ~df[task].isin(cats)
        bad |= ~inc & (df[task] != "") & ~df[task].isin(cats)
        if bad.any():
            problems.append(f"{task} 값 오류 {int(bad.sum())}개")
    if problems:
        raise ValueError("AI 골드 라벨 파일 오류: " + "; ".join(problems))
    excluded_filled = int((~inc & ((df.time != "") | (df.sentiment != ""))).sum())
    df.loc[~inc, ["time", "sentiment"]] = ""
    df = df.where(df != "", None)
    return df.reset_index(drop=True), {
        "excluded_rows_with_time_or_sentiment_blanked": excluded_filled
    }


AI_WORKBOOK_COLUMNS = {"관련성": "relevance", "시점": "time", "감성": "sentiment", "메모": "memo"}


def write_ai_workbook(original: Path, labels: pd.DataFrame, dest: Path, labeler: str) -> None:
    """Copy of the blank gold workbook with AI labels and a 라벨러 marker sheet.

    Never writes the original or a file without ``AI라벨`` in its name; refuses a source that
    already holds labels (so human labels are never mixed with AI labels)."""
    from openpyxl import load_workbook

    labeler = parse_labeler(labeler)
    if labeler == "human":
        raise ValueError("AI 골드 사본에는 ai:<모델> 라벨러가 필요합니다.")
    original, dest = Path(original), Path(dest)
    if dest.resolve() == original.resolve() or "AI라벨" not in dest.name:
        raise ValueError(f"AI 라벨은 원본이 아닌 'AI라벨' 사본에만 씁니다: {dest.name}")
    book = load_workbook(original)
    if LABELER_SHEET in book.sheetnames:
        raise ValueError(f"{original.name}은 이미 라벨러 표시가 있는 사본입니다.")
    sheet = book["라벨링"]
    header = [c.value for c in sheet[1]]
    cols = {name: header.index(name) + 1 for name in AI_WORKBOOK_COLUMNS}
    by_id = labels.set_index("id")
    seen = set()
    for row in range(2, sheet.max_row + 1):
        item = sheet.cell(row=row, column=1).value
        if item is None:
            continue
        if any(sheet.cell(row=row, column=c).value not in (None, "") for c in cols.values()):
            raise ValueError(
                f"{original.name}에 이미 라벨이 있습니다. 빈 원본에서만 사본을 만듭니다."
            )
        if item not in by_id.index:
            raise ValueError(f"{original.name}의 id가 AI 라벨에 없습니다.")
        for name, source in AI_WORKBOOK_COLUMNS.items():
            value = by_id.at[item, source]
            sheet.cell(row=row, column=cols[name]).value = (
                value if isinstance(value, str) and value else None
            )
        seen.add(item)
    if seen != set(by_id.index):
        raise ValueError("워크북 id와 AI 라벨 id가 다릅니다.")
    marker = book.create_sheet(LABELER_SHEET, 0)
    marker["A1"] = labeler
    marker["A2"] = (
        f"이 파일의 골드 라벨은 사람이 아니라 AI({labeler.removeprefix('ai:')})가 붙였습니다. "
        "채점 결과는 AI 기준 일치도이며 사람 기준 정확도가 아닙니다(protocol §12)."
    )
    marker.column_dimensions["A"].width = 110
    dest.parent.mkdir(parents=True, exist_ok=True)
    book.save(dest)


def ai_workbook_path(original: Path, labeler: str) -> Path:
    model = parse_labeler(labeler).removeprefix("ai:")
    short = model.split("-")[1] if model.startswith("claude-") and "-" in model else model
    return Path(original).with_name(f"{Path(original).stem}_AI라벨-{short}.xlsx")


def gold_score_path(directory: Path, labeler: str) -> Path:
    labeler = parse_labeler(labeler)
    name = "gold_score.json" if labeler == "human" else f"gold_score_{labeler_slug(labeler)}.json"
    return Path(directory) / name


# ------------------------------------------------------------------ gold scorer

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


def score_pilot(
    gold: pd.DataFrame, labels: pd.DataFrame, key: pd.DataFrame | None = None, *, labeler: str
) -> dict:
    labelled = gold[gold.relevance.isin(RELEVANCE)]
    result = {**labeler_fields(labeler), "gold_labelled": len(labelled), "gates": GATES,
              "by_variant": {}}  # fmt: skip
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
