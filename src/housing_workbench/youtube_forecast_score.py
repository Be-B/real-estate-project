"""Study v2 §17.4: score YouTube price forecasts against the KB monthly apartment index.

    python -m housing_workbench.youtube_forecast_score            # writes private + public outputs

Frozen before any label existed (protocol §17.4 and the §17.4 clarification). Baselines use only
information published before the video's month: momentum = sign of log(I[m0-1] / I[m0-7]),
outlook = KB Seoul price-outlook index at m0-1 > 100. Realized = log(I[m0+h] / I[m0]).
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import kb_data
from housing_workbench import youtube_forecast_labels as yl
from housing_workbench import youtube_forecasts as yf

KB_FILE = Path("data/raw/kb") / kb_data.MONTHLY_FILE
LAST_MONTH = "2026-11"
SCORED_REGIONS = {"서울", "서울_구", "수도권", "전국_불명"}
DEFAULT_H, SENSITIVITY_H = 12, 6
SEED, REPS, BLOCK = 20261207, 5000, 6
MIN_CHANNEL, MIN_MONTH = 10, 5
PUBLIC_KEY = "youtube_forecasts"


def month_add(month: str, k: int) -> str:
    y, m = (int(p) for p in month.split("-"))
    total = y * 12 + (m - 1) + k
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def load_kb(path: Path = KB_FILE) -> tuple[dict, dict]:
    table = kb_data.build_monthly(path)
    index = {
        region: dict(zip(g["month"], g["apt_sale_index"], strict=True))
        for region, g in table.dropna(subset=["apt_sale_index"]).groupby("region")
    }
    seoul = table[table["region"] == kb_data.SEOUL].dropna(subset=["price_outlook"])
    outlook = dict(zip(seoul["month"], seoul["price_outlook"], strict=True))
    return index, outlook


def kb_region(label: dict, index: dict) -> str:
    """서울_구 with a recognised district -> that 구; everything else -> 서울."""
    if label.get("region") == "서울_구" and label.get("district"):
        name = str(label["district"]).strip().split()[0]
        for candidate in (name, name + "구"):
            if candidate in index and candidate not in {"서울"}:
                return candidate
    return kb_data.SEOUL


def score_rows(
    frame: pd.DataFrame, index: dict, outlook: dict, default_h: int = DEFAULT_H
) -> pd.DataFrame:
    """One row per labelled forecast with status, realized change, hit and baseline hits."""
    rows = []
    for rec in frame.to_dict("records"):
        out = {**rec, "status": "scored"}
        if rec.get("direction") not in ("상승", "하락"):
            out["status"] = "not_directional"
        elif rec.get("region") not in SCORED_REGIONS:
            out["status"] = "other_region"
        else:
            h = rec.get("horizon_months")
            stated = h is not None and not (isinstance(h, float) and math.isnan(h))
            h = int(min(max(int(h), 1), 36)) if stated else default_h
            m0 = rec["published"][:7]
            target = month_add(m0, h)
            region = kb_region(rec, index)
            series = index[region]
            out.update(h=h, horizon_stated=stated, m0=m0, kb_region=region)
            if target > LAST_MONTH:
                out["status"] = "not_yet_realized"
            elif any(m not in series for m in (m0, target, month_add(m0, -1), month_add(m0, -7))):
                out["status"] = "no_kb"
            else:
                realized = math.log(series[target] / series[m0])
                momentum = math.log(series[month_add(m0, -1)] / series[month_add(m0, -7)])
                prior = outlook.get(month_add(m0, -1))
                up = rec["direction"] == "상승"
                out.update(
                    realized=realized,
                    hit=(realized > 0) if up else (realized < 0),
                    base_up=realized > 0,
                    base_momentum=(momentum > 0) == (realized > 0) and realized != 0,
                    momentum_log=momentum,
                    base_outlook=None
                    if prior is None
                    else ((prior > 100) == (realized > 0) and realized != 0),
                )
        rows.append(out)
    return pd.DataFrame(rows)


def block_bootstrap_diff(scored: pd.DataFrame, a: str, b: str, *, seed: int = SEED, reps: int = REPS,
                         block: int = BLOCK) -> dict:  # fmt: skip
    """mean(a) - mean(b) with a moving-block bootstrap over publish months (empty months kept)."""
    data = scored.dropna(subset=[a, b])
    if data.empty:
        return {"n": 0}
    months = [
        month_add(data["m0"].min(), k) for k in range(_span(data["m0"].min(), data["m0"].max()))
    ]
    by_month = {m: g[[a, b]].astype(float).to_numpy() for m, g in data.groupby("m0")}
    point = float(data[a].astype(float).mean() - data[b].astype(float).mean())
    rng = np.random.default_rng(seed)
    starts_max = max(len(months) - block + 1, 1)
    stats = []
    for _ in range(reps):
        picked = []
        while len(picked) < len(months):
            s = int(rng.integers(starts_max))
            picked.extend(months[s : s + block])
        arrays = [by_month[m] for m in picked[: len(months)] if m in by_month]
        if not arrays:
            continue
        sample = np.vstack(arrays)
        stats.append(sample[:, 0].mean() - sample[:, 1].mean())
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return {"n": int(len(data)), "diff": round(point, 4), "ci95": [round(float(lo), 4), round(float(hi), 4)],
            "rate_a": round(float(data[a].astype(float).mean()), 4),
            "rate_b": round(float(data[b].astype(float).mean()), 4)}  # fmt: skip


def _span(first: str, last: str) -> int:
    y0, m0 = (int(p) for p in first.split("-"))
    y1, m1 = (int(p) for p in last.split("-"))
    return (y1 - y0) * 12 + (m1 - m0) + 1


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [float("nan"), float("nan")]
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(centre - half, 4), round(centre + half, 4)]


def mcnemar_one_sided(better: int, worse: int) -> float:
    """P(X >= better), X ~ Binomial(better + worse, 0.5): the YouTuber beats the baseline."""
    n = better + worse
    if n == 0:
        return 1.0
    return float(sum(math.comb(n, k) for k in range(better, n + 1)) / 2**n)


def holm(pvalues: list[float]) -> list[float]:
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    adjusted, running = [0.0] * len(pvalues), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvalues) - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def summarize(scored: pd.DataFrame) -> dict:
    s = scored[scored["status"] == "scored"].copy()
    for col in ("hit", "base_up", "base_momentum", "base_outlook"):
        s[col] = s[col].astype("float")
    out = {
        "scored": int(len(s)),
        "vs_momentum": block_bootstrap_diff(s, "hit", "base_momentum"),
        "vs_always_up": block_bootstrap_diff(s, "hit", "base_up"),
        "vs_outlook": block_bootstrap_diff(s, "hit", "base_outlook"),
    }
    splits = {
        "direction": "direction",
        "stance": "stance",
        "horizon_stated": "horizon_stated",
        "year": None,
    }
    out["splits"] = {}
    for name, col in splits.items():
        key = s[col] if col else s["m0"].str[:4]
        out["splits"][name] = {
            str(level): {
                "n": int(len(g)),
                "hit": round(float(g["hit"].mean()), 4),
                "momentum": round(float(g["base_momentum"].mean()), 4),
                "always_up": round(float(g["base_up"].mean()), 4),
            }  # fmt: skip
            for level, g in s.groupby(key)
        }
    seoul_only = s[s["region"].isin(["서울", "서울_구"])]
    out["seoul_only_vs_momentum"] = block_bootstrap_diff(seoul_only, "hit", "base_momentum")
    return out


def _track_record(g: pd.DataFrame) -> dict:
    hit, mom = g["hit"].astype(bool), g["base_momentum"].astype(bool)
    better, worse = int((hit & ~mom).sum()), int((~hit & mom).sum())
    return {"n": int(len(g)), "hits": int(hit.sum()), "hit_rate": round(float(hit.mean()), 4),
            "wilson95": wilson(int(hit.sum()), len(g)), "momentum_rate": round(float(mom.mean()), 4),
            "share_down_calls": round(float((g["direction"] == "하락").mean()), 4),
            "better": better, "worse": worse, "p_one_sided": mcnemar_one_sided(better, worse)}  # fmt: skip


def _label_rows(rows: list[dict], prefix: str, letters: bool) -> list[dict]:
    rows.sort(key=lambda r: (-r["n"], r["key"]))
    for rank, (row, adj) in enumerate(
        zip(rows, holm([r["p_one_sided"] for r in rows]), strict=True)
    ):
        row["holm_p"] = round(adj, 4)
        row["label"] = (
            f"{prefix} {chr(ord('A') + rank)}" if letters and rank < 26 else f"{prefix} {rank + 1}"
        )
    return rows


def channel_table(scored: pd.DataFrame, final: dict[str, dict] | None = None) -> list[dict]:
    """Screened channels (§17.7) with >= 10 scored forecasts; type and size tier attached."""
    s = scored[scored["status"] == "scored"]
    rows = []
    for cid, g in s.groupby("channel_id"):
        if (final is not None and cid not in final) or len(g) < MIN_CHANNEL:
            continue
        meta = (final or {}).get(cid, {})
        rows.append({"key": cid, "channel_id": cid, "type": meta.get("type"), "tier": meta.get("tier"),
                     **_track_record(g)})  # fmt: skip
    return _label_rows(rows, "채널", letters=True)


def normalize_speaker(name) -> str | None:
    if not isinstance(name, str) or not name.strip():
        return None
    return re.sub(r"\s+", "", name).casefold()


def speaker_table(scored: pd.DataFrame, final: dict[str, dict]) -> list[dict]:
    """Guests on interview·talk channels (§17.7) with >= 10 scored forecasts."""
    s = scored[(scored["status"] == "scored")].copy()
    talk = {cid for cid, meta in final.items() if meta.get("type") == "인터뷰·토크"}
    s = s[s["channel_id"].isin(talk)]
    s["speaker_key"] = s["speaker"].map(normalize_speaker) if "speaker" in s else None
    rows = [{"key": key, "speaker": key, **_track_record(g)}
            for key, g in s.dropna(subset=["speaker_key"]).groupby("speaker_key") if len(g) >= MIN_CHANNEL]  # fmt: skip
    return _label_rows(rows, "출연자", letters=False)


def group_rates(scored: pd.DataFrame, final: dict[str, dict], field: str) -> dict:
    s = scored[(scored["status"] == "scored") & scored["channel_id"].isin(final)].copy()
    s[field] = s["channel_id"].map(lambda c: final[c].get(field))
    return {str(k): {"channels": int(g["channel_id"].nunique()), "n": int(len(g)),
                     "hit": round(float(g["hit"].astype(float).mean()), 4),
                     "momentum": round(float(g["base_momentum"].astype(float).mean()), 4)}
            for k, g in s.groupby(field)}  # fmt: skip


def magnitude(scored: pd.DataFrame) -> dict:
    s = scored[(scored["status"] == "scored") & scored["magnitude_pct"].notna()].copy()
    if s.empty:
        return {"n": 0}
    actual = (np.exp(s["realized"]) - 1) * 100
    trend = (np.exp(s["momentum_log"] * s["h"] / 6) - 1) * 100
    return {"n": int(len(s)), "mae_youtuber_pct": round(float((s["magnitude_pct"] - actual).abs().mean()), 2),
            "mae_trend_pct": round(float((trend - actual).abs().mean()), 2),
            "median_said_pct": round(float(s["magnitude_pct"].median()), 2),
            "median_actual_pct": round(float(actual.median()), 2)}  # fmt: skip


def aggregate_signal(
    scored: pd.DataFrame, index: dict, *, seed: int = SEED, reps: int = REPS
) -> dict:
    s = scored[scored["status"].isin(["scored", "not_yet_realized"])]
    seoul = index[kb_data.SEOUL]
    rows = []
    for m0, g in s.groupby("m0"):
        target = month_add(m0, 12)
        if len(g) >= MIN_MONTH and target <= LAST_MONTH and m0 in seoul:
            rows.append(
                (m0, float((g["direction"] == "하락").mean()), math.log(seoul[target] / seoul[m0]))
            )
    if len(rows) < 8:
        return {"months": len(rows)}
    x = np.array([r[1] for r in rows])
    y = np.array([r[2] for r in rows])
    point = float(np.corrcoef(x, y)[0, 1])
    rng = np.random.default_rng(seed)
    n, stats = len(rows), []
    for _ in range(reps):
        idx = []
        while len(idx) < n:
            start = int(rng.integers(max(n - BLOCK + 1, 1)))
            idx.extend(range(start, min(start + BLOCK, n)))
        idx = np.array(idx[:n])
        if np.std(x[idx]) > 0 and np.std(y[idx]) > 0:
            stats.append(np.corrcoef(x[idx], y[idx])[0, 1])
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return {"months": n, "corr_down_share_vs_next12m": round(point, 4),
            "ci95": [round(float(lo), 4), round(float(hi), 4)],
            "mean_down_share": round(float(x.mean()), 4)}  # fmt: skip


def run(out: Path = yl.OUT) -> dict:
    labels = pd.read_parquet(out / "labels_private.parquet")
    items = pd.read_parquet(out / "items_private.parquet")
    frame = items.merge(labels, on="video_id", how="left")
    parsed = frame[frame["type"].eq("succeeded") & frame["error"].isna()]
    forecasts = parsed[parsed["is_forecast"].astype(bool)]
    index, outlook = load_kb()
    scored = score_rows(forecasts, index, outlook)
    scored6 = score_rows(forecasts, index, outlook, default_h=SENSITIVITY_H)
    raw = Path(yf.DEFAULT_DIR)
    manifest = json.loads((raw / "manifest.json").read_text())
    final_path = raw / "channels_final.json"
    final = {
        c["channel_id"]: c for c in json.loads(final_path.read_text(encoding="utf-8"))["channels"]
    }
    channels = channel_table(scored, final)
    speakers = speaker_table(scored, final)
    private = [{**c, "channel_title": final[c["channel_id"]]["title"]} for c in channels]
    (out / "speakers_private.json").write_text(
        json.dumps(speakers, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    scored.to_parquet(out / "scored_private.parquet", index=False)
    (out / "channels_private.json").write_text(
        json.dumps(private, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    public = {
        "status": "사후·탐색적, AI 라벨(claude-sonnet-5-5), 계획서 §17",
        "collection": {
            k: manifest.get(k)
            for k in (
                "queries",
                "halves",
                "search",
                "channels_final",
                "upload_videos_in_window",
                "upload_title_candidates",
                "title_candidates",
            )
        },  # fmt: skip
        "labels": {
            "items": int(len(frame)),
            "parsed": int(len(parsed)),
            "forecasts": int(len(forecasts)),
            "by_region": forecasts["region"].value_counts().to_dict(),
            "by_direction": forecasts["direction"].value_counts().to_dict(),
            "status": scored["status"].value_counts().to_dict(),
        },  # fmt: skip
        "main_default_h12": summarize(scored),
        "sensitivity_default_h6": {
            k: v for k, v in summarize(scored6).items() if k.startswith("vs_") or k == "scored"
        },
        "channels": [
            {k: v for k, v in c.items() if k not in ("channel_id", "key")} for c in channels
        ],
        "speakers": [{k: v for k, v in c.items() if k not in ("speaker", "key")} for c in speakers],
        "by_channel_type": group_rates(scored, final, "type"),
        "by_channel_tier": group_rates(scored, final, "tier"),
        "magnitude": magnitude(scored),
        "aggregate_signal": aggregate_signal(scored, index),
    }
    (out / "public_summary.json").write_text(
        json.dumps(public, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return public


def main() -> int:
    print(json.dumps(run(), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
