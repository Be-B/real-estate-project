"""Study v2 §17.16: each channel's hit rate versus "always up" and "one fixed direction".

    uv run --extra analysis python -m housing_workbench.youtube_channel_baseline

Post-hoc and exploratory. Reuses the frozen scoring helpers (block bootstrap, exact McNemar,
Holm, channel labels) from ``youtube_forecast_score``; nothing there is changed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import youtube_forecast_labels as yl
from housing_workbench import youtube_forecast_score as ys
from housing_workbench import youtube_forecasts as yf

OUT_NAME = "channel_vs_always_up.json"
NOTES = [
    "AI labels from video titles and descriptions; no transcripts.",
    "Post-hoc and exploratory (protocol 17.16); not a confirmatory test.",
    "Always-up and fixed-direction baselines use the realized direction only; no forecasts "
    "are recommended and no channel is recommended.",
    "p-values: one-sided exact McNemar on paired hits (channel better), Holm over all tested "
    "channels; 'worse' uses the opposite side, Holm separately.",
]


def fixed_direction_hit(g: pd.DataFrame) -> pd.Series:
    """Hit of applying the channel's most frequent call direction (ties -> 상승) to every row."""
    counts = g["direction"].value_counts()
    up = counts.get("상승", 0) >= counts.get("하락", 0)
    realized = g["realized"].astype(float)
    return (realized > 0) if up else (realized < 0)


def paired_counts(hit: pd.Series, base: pd.Series) -> tuple[int, int]:
    """(channel right and baseline wrong, channel wrong and baseline right)."""
    h, b = hit.astype(bool), base.astype(bool)
    return int((h & ~b).sum()), int((~h & b).sum())


def compare(g: pd.DataFrame, base_col: str) -> dict:
    """Paired difference, block-bootstrap CI and one-sided exact McNemar p for one baseline."""
    data = g.assign(hit=g["hit"].astype(float), **{base_col: g[base_col].astype(float)})
    boot = ys.block_bootstrap_diff(data, "hit", base_col)
    better, worse = paired_counts(g["hit"], g[base_col])
    return {
        "baseline_hit_rate": boot["rate_b"],
        "diff": boot["diff"],
        "ci95": boot["ci95"],
        "better": better,
        "worse": worse,
        "p_better": ys.mcnemar_one_sided(better, worse),
        "p_worse": ys.mcnemar_one_sided(worse, better),
    }


def channel_rows(scored: pd.DataFrame, final: dict[str, dict] | None = None) -> list[dict]:
    """One anonymous row per channel with >= 10 scored forecasts, labels as in ``channel_table``."""
    s = scored[scored["status"] == "scored"].copy()
    labels = {r["key"]: r["label"] for r in ys.channel_table(scored, final)}
    s["fixed_dir"] = False
    rows = []
    for cid, label in labels.items():
        g = s[s["channel_id"] == cid].copy()
        g["fixed_dir"] = fixed_direction_hit(g)
        rows.append(
            {
                "label": label,
                "n": int(len(g)),
                "share_up_calls": round(float((g["direction"] == "상승").mean()), 4),
                "hit_rate": round(float(g["hit"].astype(float).mean()), 4),
                "always_up": compare(g, "base_up"),
                "fixed_direction": compare(g, "fixed_dir"),
            }
        )
    for key in ("always_up", "fixed_direction"):
        adj_b = ys.holm([r[key]["p_better"] for r in rows])
        adj_w = ys.holm([r[key]["p_worse"] for r in rows])
        for r, ab, aw in zip(rows, adj_b, adj_w, strict=True):
            r[key]["holm_p_better"], r[key]["holm_p_worse"] = round(ab, 4), round(aw, 4)
    return rows


def summary_counts(rows: list[dict], key: str) -> dict:
    return {
        "ci_lower_above_0": sum(r[key]["ci95"][0] > 0 for r in rows),
        "holm_better": sum(r[key]["holm_p_better"] < 0.05 for r in rows),
        "ci_upper_below_0": sum(r[key]["ci95"][1] < 0 for r in rows),
        "holm_worse": sum(r[key]["holm_p_worse"] < 0.05 for r in rows),
    }


def build(scored: pd.DataFrame, final: dict[str, dict] | None = None) -> dict:
    rows = channel_rows(scored, final)
    return {
        "channels_tested": len(rows),
        "channels": rows,
        "summary": {
            "always_up": summary_counts(rows, "always_up"),
            "fixed_direction": summary_counts(rows, "fixed_direction"),
        },
        "notes": NOTES,
    }


SPLIT_NAME = "best_channel_split.json"
SPLIT_NOTES = [
    "AI labels from video titles and descriptions; no transcripts.",
    "Post-hoc and exploratory (protocol 17.17); one channel, no recommendation.",
    "Boundary = lower median of scored publish months, from dates only; first half is "
    "m0 <= boundary. Selection uses first-half rows only.",
    "Second-half fixed-direction baseline applies the first-half majority direction.",
]


def split_months(scored: pd.DataFrame) -> str:
    """Lower-median publish month of scored forecasts (dates only, hits are not looked at)."""
    months = sorted(scored.loc[scored["status"] == "scored", "m0"])
    return months[(len(months) - 1) // 2]


def majority_up(g: pd.DataFrame) -> bool:
    counts = g["direction"].value_counts()
    return bool(counts.get("상승", 0) >= counts.get("하락", 0))


def _stance_hit(g: pd.DataFrame, up: bool) -> pd.Series:
    realized = g["realized"].astype(float)
    return (realized > 0) if up else (realized < 0)


def _diff(g: pd.DataFrame, base: pd.Series) -> dict:
    data = g.assign(hit=g["hit"].astype(float), _b=base.astype(float))
    boot = ys.block_bootstrap_diff(data, "hit", "_b")
    return {"baseline_hit_rate": boot["rate_b"], "diff": boot["diff"], "ci95": boot["ci95"]}


def split_stats(g1: pd.DataFrame) -> dict:
    """First-half numbers for one channel; only first-half rows are read."""
    up = majority_up(g1)
    hit = float(g1["hit"].astype(float).mean())
    fixed = float(_stance_hit(g1, up).mean())
    return {
        "n": int(len(g1)),
        "share_up_calls": round(float((g1["direction"] == "상승").mean()), 4),
        "hit_rate": round(hit, 4),
        "fixed_direction_hit_rate": round(fixed, 4),
        "diff": round(hit - fixed, 4),
        "_raw": (hit - fixed, hit, len(g1)),
        "_up": up,
    }


def select_channels(first: dict[str, dict]) -> tuple[str, str]:
    """(best by hit-rate minus fixed-direction, top by raw hit rate); ties -> more forecasts."""
    key = {c: (v["_raw"][0], v["n"]) for c, v in first.items()}
    raw = {c: (v["_raw"][1], v["n"]) for c, v in first.items()}
    best = min(key, key=lambda c: (-key[c][0], -key[c][1], c))
    top = min(raw, key=lambda c: (-raw[c][0], -raw[c][1], c))
    return best, top


def second_half(g2: pd.DataFrame, up: bool) -> dict:
    return {
        "n": int(len(g2)),
        "share_up_calls": round(float((g2["direction"] == "상승").mean()), 4),
        "hit_rate": round(float(g2["hit"].astype(float).mean()), 4),
        "vs_always_up": _diff(g2, g2["base_up"]),
        "vs_fixed_direction": _diff(g2, _stance_hit(g2, up)),
        "vs_momentum": _diff(g2, g2["base_momentum"]),
    }


def spearman(x: list[float], y: list[float]) -> float:
    rx, ry = pd.Series(x).rank().to_numpy(), pd.Series(y).rank().to_numpy()
    if rx.std() == 0 or ry.std() == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def spearman_bootstrap(
    x: list[float], y: list[float], *, seed: int = ys.SEED, reps: int = ys.REPS
) -> dict:
    """Spearman correlation with a percentile bootstrap over channels."""
    rng = np.random.default_rng(seed)
    xa, ya = np.array(x), np.array(y)
    stats = []
    for _ in range(reps):
        i = rng.integers(len(xa), size=len(xa))
        r = spearman(xa[i].tolist(), ya[i].tolist())
        if not np.isnan(r):
            stats.append(r)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return {"rho": round(spearman(x, y), 4), "ci95": [round(float(lo), 4), round(float(hi), 4)]}


def _public(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def best_channel_split(scored: pd.DataFrame, final: dict[str, dict] | None = None) -> dict:
    s = scored[scored["status"] == "scored"]
    boundary = split_months(scored)
    s1, s2 = s[s["m0"] <= boundary], s[s["m0"] > boundary]
    labels = {r["key"]: r["label"] for r in ys.channel_table(scored, final)}
    first, halves = {}, {}
    for cid in labels:
        g1, g2 = s1[s1["channel_id"] == cid], s2[s2["channel_id"] == cid]
        if len(g1) >= ys.MIN_CHANNEL and len(g2) >= ys.MIN_CHANNEL:
            first[cid], halves[cid] = split_stats(g1), g2
    if not first:
        return {"boundary_month": boundary, "eligible_channels": 0}
    best, top = select_channels(first)
    second = {c: second_half(halves[c], first[c]["_up"]) for c in first}
    x = [first[c]["_raw"][0] for c in first]
    y = [second[c]["vs_fixed_direction"]["diff"] for c in first]

    def block(c: str) -> dict:
        return {"label": labels[c], "first_half": _public(first[c]), "second_half": second[c]}

    lower = second[best]["vs_fixed_direction"]["ci95"][0]
    verdict = (
        "앞 기간 1등은 뒤 기간에도 기준보다 나았다(채널 1개, 탐색적)"
        if lower > 0
        else "앞 기간 1등의 성적은 뒤 기간에 유지되지 않았다"
    )
    return {
        "boundary_month": boundary,
        "rows_first_half": int(len(s1)),
        "rows_second_half": int(len(s2)),
        "eligible_channels": len(first),
        "selected_by_rule": block(best),
        "first_half_top_raw_hit_rate": block(top),
        "rank_correlation_first_vs_second_diff": spearman_bootstrap(x, y),
        "verdict": verdict,
        "notes": SPLIT_NOTES,
    }


def run(out: Path = yl.OUT) -> dict:
    scored = pd.read_parquet(out / "scored_private.parquet")
    path = Path(yf.DEFAULT_DIR) / "channels_final.json"
    final = {c["channel_id"]: c for c in json.loads(path.read_text(encoding="utf-8"))["channels"]}
    result = build(scored, final)
    (out / OUT_NAME).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def run_split(out: Path = yl.OUT) -> dict:
    scored = pd.read_parquet(out / "scored_private.parquet")
    path = Path(yf.DEFAULT_DIR) / "channels_final.json"
    final = {c["channel_id"]: c for c in json.loads(path.read_text(encoding="utf-8"))["channels"]}
    result = best_channel_split(scored, final)
    (out / SPLIT_NAME).write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return result


def main() -> int:
    result = run()
    run_split()
    print(json.dumps(result["summary"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
