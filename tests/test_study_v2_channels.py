"""Study v2 §15 channel clustering: synthetic data only."""

import json

import numpy as np
import pandas as pd
import pytest

from housing_workbench import study_v2_channels as ch

MONTHS = [f"2020-{m:02d}" for m in range(1, 13)]


def _videos(spec, seed=0):
    """spec: {channel: (n_videos, polarity_level, first_month_index)}."""
    rng = np.random.default_rng(seed)
    rows = []
    for channel, (n, level, start) in spec.items():
        for i in range(n):
            month = MONTHS[min(start + i % 6, len(MONTHS) - 1)]
            rows.append(
                {
                    "video_id": f"{channel}-{i}",
                    "channel_id": channel,
                    "month": month,
                    "polarity": level + rng.normal(0, 0.05),
                    "desc_polarity": level / 2,
                    "has_desc": i % 2 == 0,
                }
            )
    return pd.DataFrame(rows)


def test_attach_requires_same_video_set_and_month():
    videos = pd.DataFrame({"video_id": ["a", "b"], "month": ["2020-01", "2020-02"],
                           "description": ["x", " "]})  # fmt: skip
    channels = pd.DataFrame({"video_id": ["a", "b"], "channel_id": ["c1", "c2"]})
    scores = pd.DataFrame({"video_id": ["a", "b"], "month": ["2020-01", "2020-02"],
                           "polarity": [0.1, -0.1], "desc_polarity": [0.0, 0.0]})  # fmt: skip
    out = ch.attach(videos, channels, scores)
    assert out.has_desc.tolist() == [True, False]
    with pytest.raises(ValueError):
        ch.attach(videos, channels.iloc[:1], scores)
    bad = scores.assign(month=["2020-01", "2020-03"])
    with pytest.raises(ValueError):
        ch.attach(videos, channels, bad)


def test_channel_features_threshold_and_definitions():
    videos = _videos({"up": (12, 0.6, 0), "down": (10, -0.6, 2), "few": (3, 0.0, 0)})
    feats = ch.channel_features(videos, MONTHS, min_videos=10).set_index("channel_id")
    assert set(feats.index) == {"up", "down"}
    up = feats.loc["up"]
    assert up.n_videos == 12 and up.n_log == pytest.approx(np.log1p(12))
    assert up.span_months == 6 and up.rate_log == pytest.approx(np.log(12 / 6))
    assert up.tone_rel > 0 > feats.loc["down"].tone_rel  # relative to same-month mean
    assert up.n_desc == 6


def test_desc_rel_zero_when_no_description():
    videos = _videos({"a": (10, 0.3, 0), "b": (10, -0.3, 0)})
    videos.loc[videos.channel_id == "a", "has_desc"] = False
    feats = ch.channel_features(videos, MONTHS, 10).set_index("channel_id")
    assert feats.loc["a"].desc_rel == 0.0 and feats.loc["a"].n_desc == 0


def test_choose_k_largest_silhouette_ties_to_smaller():
    grid = [{"k": 2, "silhouette": 0.9}, {"k": 3, "silhouette": 0.4},
            {"k": 4, "silhouette": 0.4}, {"k": 5, "silhouette": 0.3}]  # fmt: skip
    assert ch.choose_k(grid) == 3
    with pytest.raises(ValueError):
        ch.choose_k([{"k": 2, "silhouette": 0.5}])


def test_clustering_recovers_separated_groups_and_is_stable():
    rng = np.random.default_rng(1)
    centers = np.array([[2, 0, 0, 2, 0, 0], [-2, 0, 0, -2, 0, 0], [0, 2, 2, 0, 2, 2]], float)
    z = np.vstack([c + rng.normal(0, 0.2, (15, 6)) for c in centers])
    truth = np.repeat([0, 1, 2], 15)
    grid = ch.k_grid(z, ks=[2, 3, 4, 5, 6])
    assert ch.choose_k(grid) == 3
    fit = ch.kmeans(z, 3)
    labels, _ = ch.relabel(fit.labels_, fit.cluster_centers_)
    from sklearn.metrics import adjusted_rand_score

    assert adjusted_rand_score(truth, labels) == pytest.approx(1.0)
    stab = ch.stability(z, 3, labels, seed_runs=10, bootstraps=20)
    assert stab["stable"] and stab["bootstrap_ari_median"] > 0.9


def test_relabel_orders_by_size():
    labels = np.array([2, 2, 2, 0, 1, 1])
    centers = np.array([[0.0], [1.0], [2.0]])
    new, new_centers = ch.relabel(labels, centers)
    assert new.tolist() == [0, 0, 0, 2, 1, 1]
    assert new_centers.ravel().tolist() == [2.0, 1.0, 0.0]


def test_name_rule_and_duplicates():
    f = {name: i for i, name in enumerate(ch.FEATURES)}
    centers = np.zeros((3, len(ch.FEATURES)))
    centers[0, f["tone_rel"]], centers[0, f["n_log"]] = 0.8, 1.0
    centers[1, f["tone_rel"]], centers[1, f["tone_sd"]] = -0.6, 0.7
    centers[2, f["tone_rel"]] = -0.7
    centers[2, f["tone_sd"]] = 0.9
    names = ch.name_clusters(centers, sizes=[5, 3, 8])
    assert names[0] == "다작·낙관형"
    assert names[1] == "보통·비관형(기복 큼) B" and names[2] == "보통·비관형(기복 큼) A"


def test_cluster_index_uses_title_rules_per_cluster():
    videos = _videos({"a": (4, 0.5, 0), "b": (4, -0.5, 0)})
    index = ch.cluster_index(videos, {"a": 0, "b": 1}, 2, MONTHS)
    first = index.loc[index.month == "2020-01"].iloc[0]
    assert first.ch0_title_tone > 0 > first.ch1_title_tone
    assert first.ch0_video_count == 1 and first.ch0_title_missing == 0
    last = index.loc[index.month == "2020-12"].iloc[0]
    assert last.ch0_title_missing == 1 and last.ch0_title_tone == 0.0


def test_groups_and_holm_family():
    groups = ch.groups_for(2)
    assert groups["SC1+"][-3:] == ch.cluster_columns(1)
    assert set(ch.comparisons_for(2)) == {"C0", "C1"}
    rows = {"C0": {"dm_one_sided_p": 0.01}, "C1": {"dm_one_sided_p": 0.04},
            "C2": {"dm_one_sided_p": None}}  # fmt: skip
    out = ch.holm_family(rows)
    assert out["C0"]["holm_p"] == pytest.approx(0.02)
    assert out["C1"]["holm_p"] == pytest.approx(0.04)
    assert out["C0"]["significant_holm_5pct"] and out["C2"]["holm_p"] is None


def test_figure_draws_from_aggregates(tmp_path):
    from housing_workbench.study_v2_channels_figure import draw

    rows = [{"name": f"군집{c}", "channels": 3, "videos": 30,
             "mean": {f: 0.1 * c for f in ch.FEATURES},
             "center_z": {f: c - 1.0 for f in ch.FEATURES}} for c in range(3)]  # fmt: skip
    clusters = {"features": ch.FEATURES, "feature_labels": ch.FEATURE_LABELS, "clusters": rows,
                "k_grid": [{"k": k, "silhouette": 0.2 + 0.01 * k} for k in range(2, 9)],
                "k": 3, "silhouette": 0.23, "min_videos": 10, "channels_eligible": 9}  # fmt: skip
    out = tmp_path / "fig.png"
    draw(json.loads(json.dumps(clusters)), out)
    assert out.stat().st_size > 1000
