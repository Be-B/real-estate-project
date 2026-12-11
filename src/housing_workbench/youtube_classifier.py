"""Study v2 §17.13: title+description classifier trained on the Claude labels (exploratory, free).

    python -m housing_workbench.youtube_classifier

Targets are AI labels, so every metric is agreement with the AI labels, never accuracy against people.
Split by publish year: 2015-2021 train, 2022 validation, 2023-2025 test (used once).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import youtube_forecast_labels as yl
from housing_workbench import youtube_forecasts as yf
from housing_workbench import youtube_noncandidate as nc

CS = (0.25, 1.0, 4.0)
DESC_CHARS = 300
PARTS = 5


def dataset(out_dir: Path = yl.OUT) -> pd.DataFrame:
    main = pd.read_parquet(out_dir / "items_private.parquet").merge(
        pd.read_parquet(out_dir / "labels_private.parquet"), on="video_id"
    )
    ext_labels = pd.concat([pd.read_parquet(out_dir / nc.LABELS)]
                           + [pd.read_parquet(out_dir / f"labels_noncand_part{k}_private.parquet") for k in range(1, PARTS + 1)],
                           ignore_index=True)  # fmt: skip
    ext = nc.pool_items(out_dir).merge(ext_labels, on="video_id")
    frame = pd.concat(
        [main.assign(source="keyword"), ext.assign(source="expansion")], ignore_index=True
    )
    frame = frame[frame["type"].eq("succeeded") & frame["error"].isna()].copy()
    return prepare(frame)


def prepare(frame: pd.DataFrame) -> pd.DataFrame:
    desc = frame["description"].fillna("").replace("없음", "").str[:DESC_CHARS]
    frame = frame.assign(text=frame["title"].fillna("") + " " + desc,
                         year=frame["published"].str[:4].astype(int),
                         is_forecast=frame["is_forecast"].astype(bool),
                         keyword=frame["title"].map(yf.is_candidate))  # fmt: skip
    frame["split"] = np.select(
        [frame["year"] <= 2021, frame["year"] == 2022], ["train", "validation"], "test"
    )
    return frame.reset_index(drop=True)


def _binary(y: np.ndarray, pred: np.ndarray) -> dict:
    from sklearn.metrics import cohen_kappa_score, f1_score, precision_score, recall_score

    return {"n": int(len(y)), "positives": int(y.sum()),
            "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
            "f1": round(float(f1_score(y, pred, zero_division=0)), 4),
            "kappa": round(float(cohen_kappa_score(y, pred)), 4)}  # fmt: skip


def fit_task(frame: pd.DataFrame, target: str) -> dict:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score, f1_score

    tr, va, te = (frame[frame["split"].eq(s)] for s in ("train", "validation", "test"))
    vec = TfidfVectorizer(
        analyzer="char", ngram_range=(2, 4), sublinear_tf=True, min_df=2, dtype=np.float32
    )
    x_tr, x_va, x_te = (
        vec.fit_transform(tr["text"]),
        vec.transform(va["text"]),
        vec.transform(te["text"]),
    )
    y_tr, y_va, y_te = (d[target].to_numpy(bool) for d in (tr, va, te))
    best = None
    for c in CS:
        model = LogisticRegression(C=c, max_iter=2000).fit(x_tr, y_tr)
        p = model.predict_proba(x_va)[:, 1]
        grid = np.linspace(0.05, 0.95, 91)
        f1s = [f1_score(y_va, p >= t, zero_division=0) for t in grid]
        k = int(np.argmax(f1s))
        if best is None or f1s[k] > best[0]:
            best = (f1s[k], c, float(grid[k]), model)
    _, c, thr, model = best
    p_te = model.predict_proba(x_te)[:, 1]
    out = {"C": c, "threshold": round(thr, 2), "sizes": {"train": int(len(tr)), "validation": int(len(va)), "test": int(len(te))},
           "test": {**_binary(y_te, p_te >= thr), "pr_auc": round(float(average_precision_score(y_te, p_te)), 4)}}  # fmt: skip
    names = np.array(vec.get_feature_names_out())
    order = np.argsort(model.coef_[0])
    out["_top_private"] = {
        "positive": names[order[-30:]][::-1].tolist(),
        "negative": names[order[:30]].tolist(),
    }
    out["_model"] = (vec, model, thr)
    return out


def run(out_dir: Path = yl.OUT, human_csv: Path | None = None) -> dict:
    frame = dataset(out_dir)
    res = {"rows": int(len(frame)), "by_split": frame["split"].value_counts().to_dict()}
    fc = fit_task(frame, "is_forecast")
    te = frame[frame["split"].eq("test")]
    res["is_forecast"] = {k: v for k, v in fc.items() if not k.startswith("_")}
    res["is_forecast"]["keyword_rule_test"] = _binary(
        te["is_forecast"].to_numpy(bool), te["keyword"].to_numpy(bool)
    )
    d = frame[frame["is_forecast"] & frame["direction"].isin(["상승", "하락"])].assign(
        down=lambda x: x["direction"].eq("하락")
    )
    dr = fit_task(d, "down")
    res["direction_down"] = {k: v for k, v in dr.items() if not k.startswith("_")}
    vec, model, thr = dr["_model"]
    dte = d[d["split"].eq("test")]
    pred = model.predict_proba(vec.transform(dte["text"]))[:, 1] >= thr
    res["direction_down"]["test"]["accuracy"] = round(
        float((pred == dte["down"].to_numpy()).mean()), 4
    )
    human_csv = human_csv or out_dir / "watch_answers_private_partial46.csv"
    if Path(human_csv).exists():
        h = pd.read_csv(human_csv, dtype=str, keep_default_na=False)
        h = h[h["is_forecast"].isin(["O", "X"])].merge(
            frame[["video_id", "text", "is_forecast"]], on="video_id", suffixes=("_hum", "")
        )
        vec, model, thr = fc["_model"]
        p = model.predict_proba(vec.transform(h["text"]))[:, 1] >= thr
        y = h["is_forecast_hum"].eq("O").to_numpy()
        res["is_forecast"]["vs_human46"] = {"n": int(len(h)), "agree": round(float((p == y).mean()), 4),
                                            "classifier_yes": int(p.sum()), "human_yes": int(y.sum()),
                                            "claude_agree": round(float((h["is_forecast"].to_numpy(bool) == y).mean()), 4)}  # fmt: skip
    (out_dir / "classifier_summary.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (out_dir / "classifier_top_private.json").write_text(
        json.dumps({"is_forecast": fc["_top_private"], "direction_down": dr["_top_private"]}, ensure_ascii=False, indent=1),
        encoding="utf-8")  # fmt: skip
    return res


def main() -> int:
    print(json.dumps(run(), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
