"""Study v2 §17.16: each channel's hit rate versus "always up" and "one fixed direction".

    uv run --extra analysis python -m housing_workbench.youtube_channel_baseline

Post-hoc and exploratory. Reuses the frozen scoring helpers (block bootstrap, exact McNemar,
Holm, channel labels) from ``youtube_forecast_score``; nothing there is changed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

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


def run(out: Path = yl.OUT) -> dict:
    scored = pd.read_parquet(out / "scored_private.parquet")
    path = Path(yf.DEFAULT_DIR) / "channels_final.json"
    final = {c["channel_id"]: c for c in json.loads(path.read_text(encoding="utf-8"))["channels"]}
    result = build(scored, final)
    (out / OUT_NAME).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def main() -> int:
    result = run()
    print(json.dumps(result["summary"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
