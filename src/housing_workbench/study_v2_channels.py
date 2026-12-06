"""Study v2 §15: YouTube channel-type clustering (post hoc, exploratory).

    python -m housing_workbench.study_v2_channels cluster
    python -m housing_workbench.study_v2_channels real
    python -m housing_workbench.study_v2_channels placebo --jobs 8
    python -m housing_workbench.study_v2_channels analyze
    python -m housing_workbench.study_v2_channels figure

Data (docs/study-v2-protocol.md §15.1): the §10.2 expanded sample's 7,549 selected videos
and their channel ids (``data/raw/youtube-study-v3``, search + videos.list only; the
still-collecting comments are not read) and the §10.2 per-video scores (§3 TF-IDF
classifier, P(낙관) − P(비관); sha256-pinned, not rescored).

Channels with >= 10 videos get six features (§15.2), standardized; K-means K in 3..6 by
silhouette (n_init 50, seed 42), seed and bootstrap stability, names from centroid z
values (§15.3). One downstream check (§15.4): per cluster, its channels' monthly title
index (§10 rules) added to S+ at h = 3 (SCk+ − S+), §10.2 model/rows/tests, Holm across
clusters. Public output is aggregates only: no channel or video identifiers or text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_robustness as rb
from housing_workbench import study_v2_youtube as yt
from housing_workbench import study_v2_youtube_expanded as yx
from housing_workbench import youtube_expand as ye

LABEL = "사후·탐색적(§15 유튜브 채널 성향 군집화, 군집·예측 결과 계산 전 고정)"
PROTOCOL = "docs/study-v2-protocol.md §15"
CORPUS = ye.DEFAULT_DIR
SCORES = yx.SCORES
SCORES_SHA256 = "d2185cc065b31f58ca5db87fd2eaf89a250f904ade34e21cc4a5deceba38229d"
EXPECTED_VIDEOS = 7549
MIN_VIDEOS = 10
SENSITIVITY_MIN_VIDEOS = 5
FEATURES = ["n_log", "span_months", "rate_log", "tone_rel", "tone_sd", "desc_rel"]
FEATURE_LABELS = {
    "n_log": "영상 수(log)",
    "span_months": "활동 기간(개월)",
    "rate_log": "월 영상 수(log)",
    "tone_rel": "제목 성향(시장 대비)",
    "tone_sd": "제목 논조 기복",
    "desc_rel": "설명란 성향(시장 대비)",
}
K_GRID = list(range(2, 9))
K_CHOICES = (3, 4, 5, 6)
SEED = 42
N_INIT = 50
WEAK_SILHOUETTE = 0.25
STABLE_ARI = 0.6
SEED_RUNS = 100
BOOTSTRAPS = 200
HORIZON = 3

OUT = v2.OUT
FEATURES_PRIVATE = OUT / "channels_features_private.csv"
INDEX_PRIVATE = OUT / "channels_monthly_index_private.csv"
CLUSTERS = OUT / "channels_clusters.json"
REAL = OUT / "channels_predictions.csv"
PLACEBO = OUT / "channels_placebo.csv"
AR1 = OUT / "channels_ar1_private.json"
RESULTS = OUT / "channels_results.json"
FIGURE = Path("artifacts/study-v2-figures/channels_profile.png")


# ---------------------------------------------------------------------------- data


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def attach(videos: pd.DataFrame, channels: pd.DataFrame, scores: pd.DataFrame) -> pd.DataFrame:
    """Join §10.2 videos (month, description), channel ids and scores; the sets must agree."""
    ids = set(videos.video_id)
    if set(channels.video_id) != ids or set(scores.video_id) != ids:
        raise ValueError("영상 집합이 §10.2 점수 파일·검색 선택과 다릅니다.")
    out = videos[["video_id", "month", "description"]].merge(
        channels[["video_id", "channel_id"]], on="video_id", validate="one_to_one"
    )
    out = out.merge(
        scores[["video_id", "month", "polarity", "desc_polarity"]].rename(
            columns={"month": "score_month"}
        ),
        on="video_id",
        validate="one_to_one",
    )
    if not (out.month == out.score_month).all():
        raise ValueError("게시 월이 §10.2 점수 파일과 다릅니다.")
    out["has_desc"] = out.description.fillna("").str.strip().ne("")
    return out.drop(columns=["score_month", "description"])


def load_channel_videos(corpus: Path = CORPUS, scores_path: Path = SCORES) -> pd.DataFrame:
    if sha256(scores_path) != SCORES_SHA256:
        raise ValueError("§10.2 영상 점수 파일의 sha256이 계획서 §15.1과 다릅니다.")
    videos = yx.load_videos(corpus)
    manifest = json.loads((Path(corpus) / "manifest.json").read_text(encoding="utf-8"))
    month_list = ye.months(manifest["months"]["start"], manifest["months"]["end"])
    channels = pd.DataFrame(ye.select_videos(Path(corpus), month_list)["videos"])
    scores = pd.read_csv(scores_path, dtype={"month": str})
    out = attach(videos, channels, scores)
    if len(out) != EXPECTED_VIDEOS:
        raise ValueError(f"선택 영상이 {EXPECTED_VIDEOS}개가 아닙니다: {len(out)}")
    return out


def month_index(month: pd.Series) -> np.ndarray:
    stamp = pd.PeriodIndex(month, freq="M")
    return (stamp.year * 12 + stamp.month).to_numpy()


def channel_features(videos: pd.DataFrame, months: list[str], min_videos: int) -> pd.DataFrame:
    """§15.2 features for channels with >= ``min_videos`` in-window videos (all videos set
    the month means)."""
    inside = videos.loc[videos.month.isin(months)].copy()
    inside["tone_dev"] = inside.polarity - inside.groupby("month").polarity.transform("mean")
    described = inside.loc[inside.has_desc]
    desc_mean = described.groupby("month").desc_polarity.mean()
    inside["desc_dev"] = np.where(
        inside.has_desc, inside.desc_polarity - inside.month.map(desc_mean), np.nan
    )
    inside["m"] = month_index(inside.month)
    rows = []
    for channel, part in inside.groupby("channel_id", sort=True):
        n = len(part)
        if n < min_videos:
            continue
        span = int(part.m.max() - part.m.min() + 1)
        desc = part.desc_dev.dropna()
        rows.append(
            {
                "channel_id": channel,
                "n_videos": n,
                "n_desc": int(len(desc)),
                "n_log": float(np.log1p(n)),
                "span_months": float(span),
                "rate_log": float(np.log(n / span)),
                "tone_rel": float(part.tone_dev.mean()),
                "tone_sd": float(part.polarity.std(ddof=1)),
                "desc_rel": float(desc.mean()) if len(desc) else 0.0,
            }
        )
    return pd.DataFrame(rows, columns=["channel_id", "n_videos", "n_desc", *FEATURES])


def standardize(features: pd.DataFrame) -> tuple[np.ndarray, dict]:
    values = features[FEATURES].to_numpy(float)
    mean, sd = values.mean(axis=0), values.std(axis=0)
    if (sd == 0).any():
        raise ValueError("표준편차가 0인 특성이 있습니다.")
    return (values - mean) / sd, {
        "mean": dict(zip(FEATURES, mean.tolist(), strict=True)),
        "sd": dict(zip(FEATURES, sd.tolist(), strict=True)),
    }


# ---------------------------------------------------------------------------- clustering


def kmeans(z: np.ndarray, k: int, seed: int = SEED, n_init: int = N_INIT):
    from sklearn.cluster import KMeans

    return KMeans(n_clusters=k, n_init=n_init, random_state=seed).fit(z)


def k_grid(z: np.ndarray, ks=K_GRID, seed: int = SEED) -> list[dict]:
    from sklearn.metrics import silhouette_score

    rows = []
    for k in ks:
        if k >= len(z):
            continue
        fit = kmeans(z, k, seed)
        rows.append(
            {
                "k": int(k),
                "inertia": float(fit.inertia_),
                "silhouette": float(silhouette_score(z, fit.labels_)),
            }
        )
    return rows


def choose_k(grid: list[dict], choices=K_CHOICES) -> int:
    """Largest silhouette among ``choices``; ties go to the smaller K."""
    allowed = [row for row in grid if row["k"] in choices]
    if not allowed:
        raise ValueError("K 후보(3~6)를 적합할 채널이 부족합니다.")
    best = max(row["silhouette"] for row in allowed)
    return min(row["k"] for row in allowed if np.isclose(row["silhouette"], best))


def relabel(labels: np.ndarray, centers: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Cluster numbers ordered by size (largest = 0), ties by first appearance."""
    sizes = np.bincount(labels, minlength=len(centers))
    order = sorted(range(len(centers)), key=lambda c: (-sizes[c], int(np.argmax(labels == c))))
    mapping = np.empty(len(centers), dtype=int)
    mapping[order] = np.arange(len(centers))
    return mapping[labels], centers[order]


def stability(z: np.ndarray, k: int, labels: np.ndarray, seed: int = SEED,
              seed_runs: int = SEED_RUNS, bootstraps: int = BOOTSTRAPS) -> dict:  # fmt: skip
    from sklearn.metrics import adjusted_rand_score

    seed_ari = [
        float(adjusted_rand_score(labels, kmeans(z, k, s, n_init=1).labels_))
        for s in range(seed_runs)
    ]
    rng = np.random.default_rng(seed)
    boot = []
    for _ in range(bootstraps):
        sample = rng.integers(0, len(z), len(z))
        if len(np.unique(sample)) <= k:
            continue
        fit = kmeans(z[sample], k, seed, n_init=10)
        boot.append(float(adjusted_rand_score(labels, fit.predict(z))))
    median = float(np.median(boot))
    return {
        "seed_runs": seed_runs,
        "seed_ari_median": float(np.median(seed_ari)),
        "seed_ari_p05": float(np.quantile(seed_ari, 0.05)),
        "bootstraps": len(boot),
        "bootstrap_ari_median": median,
        "bootstrap_ari_p05": float(np.quantile(boot, 0.05)),
        "bootstrap_ari_p95": float(np.quantile(boot, 0.95)),
        "stable": bool(median >= STABLE_ARI),
    }


def name_clusters(centers_z: np.ndarray, sizes: list[int]) -> list[str]:
    """§15.3 names from centroid z values only; duplicates get A, B… by size."""
    col = {f: i for i, f in enumerate(FEATURES)}
    names = []
    for center in centers_z:
        tone = center[col["tone_rel"]]
        stance = "낙관" if tone >= 0.5 else "비관" if tone <= -0.5 else "중립"
        act = center[col["n_log"]]
        activity = "다작" if act >= 0.5 else "소량" if act <= -0.5 else "보통"
        name = f"{activity}·{stance}형"
        if center[col["tone_sd"]] >= 0.5:
            name += "(기복 큼)"
        names.append(name)
    out = list(names)
    for name in set(names):
        members = [i for i, n in enumerate(names) if n == name]
        if len(members) > 1:
            for letter, i in zip("ABCDEFGH", sorted(members, key=lambda i: -sizes[i]),
                                 strict=False):  # fmt: skip
                out[i] = f"{name} {letter}"
    return out


def profiles(features: pd.DataFrame, labels: np.ndarray, centers_z: np.ndarray,
             names: list[str]) -> list[dict]:  # fmt: skip
    rows = []
    for c, name in enumerate(names):
        part = features.loc[labels == c]
        rows.append(
            {
                "cluster": c,
                "name": name,
                "channels": int(len(part)),
                "videos": int(part.n_videos.sum()),
                "channels_without_description": int((part.n_desc == 0).sum()),
                "mean": {f: float(part[f].mean()) for f in FEATURES},
                "median_videos": float(part.n_videos.median()),
                "center_z": dict(zip(FEATURES, centers_z[c].tolist(), strict=True)),
            }
        )
    return rows


def cluster_assignments(features: pd.DataFrame) -> dict:
    z, scale = standardize(features)
    grid = k_grid(z)
    k = choose_k(grid)
    fit = kmeans(z, k)
    labels, centers = relabel(fit.labels_, fit.cluster_centers_)
    sizes = np.bincount(labels, minlength=k).tolist()
    names = name_clusters(centers, sizes)
    chosen = next(row for row in grid if row["k"] == k)
    return {
        "z": z,
        "scale": scale,
        "grid": grid,
        "k": k,
        "silhouette": chosen["silhouette"],
        "weak": bool(chosen["silhouette"] < WEAK_SILHOUETTE),
        "labels": labels,
        "centers": centers,
        "names": names,
        "sizes": sizes,
    }


# ---------------------------------------------------------------------------- downstream


def cluster_columns(c: int) -> list[str]:
    return [f"ch{c}_title_tone", f"ch{c}_video_count_log", f"ch{c}_title_missing"]


def cluster_index(videos: pd.DataFrame, labels: dict, k: int, months: list[str]) -> pd.DataFrame:
    """§10 title-index rules per cluster over its channels' videos."""
    index = pd.DataFrame({"month": months})
    for c in range(k):
        members = {ch for ch, lab in labels.items() if lab == c}
        part = yt.title_index(videos.loc[videos.channel_id.isin(members)], months)
        tone, count_log, missing = cluster_columns(c)
        index[tone] = part.yt_title_tone.to_numpy()
        index[f"ch{c}_video_count"] = part.yt_video_count.to_numpy()
        index[count_log] = part.yt_video_count_log.to_numpy()
        index[missing] = part.yt_title_missing.to_numpy()
    return index


def groups_for(k: int) -> dict:
    out = {"S+": rb.GROUPS["S+"]}
    for c in range(k):
        out[f"SC{c}+"] = [*rb.GROUPS["S+"], *cluster_columns(c)]
    return out


def comparisons_for(k: int) -> dict:
    return {
        f"C{c}": {
            "b": f"SC{c}+",
            "a": "S+",
            "horizon": HORIZON,
            "index": f"cluster{c}",
            "role": "§15",
        }  # fmt: skip
        for c in range(k)
    }


def holm_family(results: dict) -> dict:
    names = [n for n, r in results.items() if r["dm_one_sided_p"] is not None]
    adjusted = v2.holm([results[n]["dm_one_sided_p"] for n in names]) if names else []
    for name in results:
        results[name]["holm_p"], results[name]["significant_holm_5pct"] = None, None
    for name, value in zip(names, adjusted, strict=True):
        results[name]["holm_p"] = float(value)
        results[name]["significant_holm_5pct"] = bool(value < 0.05)
    return results


def load_clusters() -> dict:
    return json.loads(CLUSTERS.read_text())


def load_table(k: int) -> pd.DataFrame:
    base = v2._read(OUT / "model_table.csv")
    kb_weekly = pd.read_csv(v2.KB_WEEKLY, dtype={"gu_code": str})
    post = rb.post_survey_returns(kb_weekly, sorted(base.month.unique()))
    q4_index = pd.read_csv(yt.INDEX, dtype={"month": str})
    x_index = pd.read_csv(yx.INDEX, dtype={"month": str})
    table = yx.build_table(yt.build_table(base, post, q4_index), x_index)
    index = pd.read_csv(INDEX_PRIVATE, dtype={"month": str})
    columns = [col for c in range(k) for col in cluster_columns(c)]
    table = table.merge(index[["month", *columns]], on="month", how="left")
    table["complete"] = table.complete & table[columns].notna().all(axis=1)
    return v2.prepare(table)


# ---------------------------------------------------------------------------- stages


def _stage_cluster(args) -> None:
    months = yt.months_between(yt.INDEX_START, yt.INDEX_END)
    videos = load_channel_videos()
    features = channel_features(videos, months, MIN_VIDEOS)
    main = cluster_assignments(features)
    stab = stability(main["z"], main["k"], main["labels"])
    labels = dict(zip(features.channel_id, main["labels"].tolist(), strict=True))
    # Sensitivity: >= 5 videos.
    wide = channel_features(videos, months, SENSITIVITY_MIN_VIDEOS)
    sens = cluster_assignments(wide)
    from sklearn.metrics import adjusted_rand_score

    common = wide.channel_id.isin(features.channel_id).to_numpy()
    sens_labels = dict(zip(wide.channel_id, sens["labels"].tolist(), strict=True))
    ari_common = float(
        adjusted_rand_score(
            [labels[c] for c in features.channel_id],
            [sens_labels[c] for c in features.channel_id],
        )
    )
    in_window = videos.loc[videos.month.isin(months)]
    index = cluster_index(in_window, labels, main["k"], months)
    OUT.mkdir(parents=True, exist_ok=True)
    private = features.copy()
    private["cluster"] = main["labels"]
    private.to_csv(FEATURES_PRIVATE, index=False)
    index.to_csv(INDEX_PRIVATE, index=False)
    origin_part = index.loc[index.month >= yt.ORIGIN_START]
    payload = {
        "created_at": v2._now(),
        "label": LABEL,
        "protocol": PROTOCOL,
        "scores_sha256": SCORES_SHA256,
        "videos": int(len(videos)),
        "videos_in_window": int(len(in_window)),
        "channels_total": int(in_window.channel_id.nunique()),
        "min_videos": MIN_VIDEOS,
        "channels_eligible": int(len(features)),
        "videos_in_eligible": int(features.n_videos.sum()),
        "channels_without_description": int((features.n_desc == 0).sum()),
        "features": FEATURES,
        "feature_labels": FEATURE_LABELS,
        "scale": main["scale"],
        "k_grid": main["grid"],
        "k": main["k"],
        "silhouette": main["silhouette"],
        "weak_structure": main["weak"],
        "stability": stab,
        "clusters": profiles(features, main["labels"], main["centers"], main["names"]),
        "cluster_index": [
            {
                "cluster": c,
                "months": int(len(index)),
                "missing_months": int(index[f"ch{c}_title_missing"].sum()),
                "missing_months_from_origins": int(origin_part[f"ch{c}_title_missing"].sum()),
                "months_from_origins": int(len(origin_part)),
            }
            for c in range(main["k"])
        ],
        "sensitivity_min5": {
            "min_videos": SENSITIVITY_MIN_VIDEOS,
            "channels_eligible": int(len(wide)),
            "k_grid": sens["grid"],
            "k": sens["k"],
            "silhouette": sens["silhouette"],
            "ari_on_common_channels": ari_common,
            "common_channels": int(common.sum()),
        },
    }
    v2._write_json(CLUSTERS, payload)
    summary = {k: v for k, v in payload.items() if k not in {"scale", "feature_labels"}}
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def _stage_real(args) -> None:
    log = yt._logger("channels_real")
    k = load_clusters()["k"]
    table = load_table(k)
    groups = groups_for(k)
    parts = [yt.real_predictions(table, g, HORIZON, groups) for g in groups]
    pd.concat(parts, ignore_index=True).to_csv(REAL, index=False)
    log(f"wrote {REAL}")


def _stage_placebo(args) -> None:
    log = yt._logger("channels_placebo")
    k = load_clusters()["k"]
    table = load_table(k)
    groups = groups_for(k)
    seeds = yt.PLACEBO_SEEDS[: args.draws]
    rows, ar = [], {}
    for name, spec in comparisons_for(k).items():
        started = time.time()
        diffs, params = yt.run_placebo(
            table, spec, seeds, args.jobs, log=lambda m, n=name: log(f"{n}: {m}"), groups=groups
        )
        rows += [
            {"comparison": name, "seed": s, "diff": d} for s, d in zip(seeds, diffs, strict=True)
        ]
        ar[name] = params
        log(f"{name}: done in {time.time() - started:.0f}s")
    pd.DataFrame(rows).to_csv(PLACEBO, index=False)
    v2._write_json(AR1, ar)


def _stage_analyze(args) -> None:
    clusters = load_clusters()
    k = clusters["k"]
    predictions = pd.read_csv(REAL, dtype={"gu_code": str, "month": str})
    placebo = pd.read_csv(PLACEBO)
    ar = json.loads(AR1.read_text())
    groups, comparisons = groups_for(k), comparisons_for(k)
    results = yt.analyze(predictions, placebo, ar, comparisons, groups)
    rows = holm_family(results["comparisons"])
    for name, row in rows.items():
        c = int(name[1:])
        row["cluster_name"] = clusters["clusters"][c]["name"]
        row.pop("bh_q", None)
        row.pop("significant_fdr_10pct", None)
    used = load_table(k).loc[lambda t: t.complete]
    payload = {
        "created_at": v2._now(),
        "label": LABEL,
        "protocol": PROTOCOL,
        "alphas": "logspace(-3,6,19)",
        "placebo_seeds": [yt.PLACEBO_SEEDS[0], yt.PLACEBO_SEEDS[args.draws - 1]],
        "block_seed": v2.SEED,
        "sample": {
            "train_from": used.month.min(),
            "rows_to": used.month.max(),
            "rows": int(len(used)),
            "origins_from": yt.ORIGIN_START,
        },
        "groups": groups,
        "comparisons": rows,
        "holm_family": list(rows),
        "alphas_chosen": results["alphas"],
    }
    v2._write_json(RESULTS, payload)
    for name, row in rows.items():
        strong = row.get("strong_placebo", {})
        print(
            name, row["cluster_name"], round(row["diff_b_minus_a"], 4), row["ci_95"],
            row["dm_one_sided_p"], row["holm_p"], strong.get("empirical_p"),
        )  # fmt: skip


def _stage_figure(args) -> None:
    from housing_workbench.study_v2_channels_figure import draw

    draw(load_clusters(), FIGURE)
    print(f"wrote {FIGURE}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_channels")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("cluster")
    sub.add_parser("real")
    p = sub.add_parser("placebo")
    p.add_argument("--jobs", type=int, default=8)
    p.add_argument("--draws", type=int, default=len(yt.PLACEBO_SEEDS))
    a = sub.add_parser("analyze")
    a.add_argument("--draws", type=int, default=len(yt.PLACEBO_SEEDS))
    sub.add_parser("figure")
    args = parser.parse_args(argv)
    stages = {
        "cluster": _stage_cluster,
        "real": _stage_real,
        "placebo": _stage_placebo,
        "analyze": _stage_analyze,
        "figure": _stage_figure,
    }
    try:
        stages[args.command](args)
    except (ValueError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
