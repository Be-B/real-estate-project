"""Slide figure for study v2 §15: silhouette by K and the cluster profile heatmap.

Drawn only from the public aggregates in ``channels_clusters.json`` (no channel data).
Diverging blue <-> gray <-> red for centroid z values (reference dataviz palette); text
stays in text inks, each cell also carries its value so colour is never the only cue.
"""

from __future__ import annotations

from pathlib import Path

INK, MUTED, GRID, SURFACE = "#191919", "#666666", "#dddddd", "#ffffff"
BLUE, MID, RED = "#257de0", "#efefef", "#ec4647"
FS, FS_SMALL, FS_TITLE = 17, 15, 20
FORMATS = {
    "n_log": "{:.2f}",
    "span_months": "{:.0f}",
    "rate_log": "{:.2f}",
    "tone_rel": "{:+.3f}",
    "tone_sd": "{:.3f}",
    "desc_rel": "{:+.3f}",
}


def draw(clusters: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap

    plt.rcParams.update({
        "font.family": ["AppleGothic", "Apple SD Gothic Neo", "sans-serif"],
        "axes.unicode_minus": False, "font.size": FS, "axes.edgecolor": GRID,
        "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.spines.top": False, "axes.spines.right": False,
    })  # fmt: skip
    features = clusters["features"]
    labels = [clusters["feature_labels"][f].replace("(", "\n(").replace(" 기복", "\n기복")
               for f in features]  # fmt: skip
    rows = clusters["clusters"]
    z = np.array([[row["center_z"][f] for f in features] for row in rows])
    fig = plt.figure(figsize=(16, 7.2), facecolor=SURFACE)
    grid = fig.add_gridspec(1, 2, width_ratios=[1, 3.2], wspace=0.55)

    ax = fig.add_subplot(grid[0])
    ks = [r["k"] for r in clusters["k_grid"]]
    sil = [r["silhouette"] for r in clusters["k_grid"]]
    ax.plot(ks, sil, color=BLUE, lw=2, marker="o", ms=8, zorder=3)
    chosen = clusters["k"]
    ax.plot([chosen], [clusters["silhouette"]], marker="o", ms=14, mfc="none", mec=INK, mew=2)
    ax.annotate(f"K = {chosen}\n{clusters['silhouette']:.2f}", (chosen, clusters["silhouette"]),
                xytext=(-30, -48), textcoords="offset points", fontsize=FS_SMALL,
                color=INK)  # fmt: skip
    ax.axvspan(2.5, 6.5, color=MID, zorder=0)
    ax.text(4.5, 0.02, "후보 K 3–6", ha="center", va="bottom", fontsize=FS_SMALL, color=MUTED,
            transform=ax.get_xaxis_transform())  # fmt: skip
    ax.set_xticks(ks)
    ax.set_xlabel("군집 수 K")
    ax.set_title("실루엣 계수", fontsize=FS_TITLE, color=INK, loc="left")
    ax.grid(axis="y", color=GRID, lw=1)
    ax.set_ylim(0, max(sil) * 1.25)

    ax2 = fig.add_subplot(grid[1])
    cmap = LinearSegmentedColormap.from_list("div", [BLUE, MID, RED])
    ax2.imshow(np.clip(z, -2, 2), cmap=cmap, vmin=-2, vmax=2, aspect="auto")
    for i, row in enumerate(rows):
        for j, f in enumerate(features):
            ax2.text(j, i, FORMATS[f].format(row["mean"][f]), ha="center", va="center",
                     fontsize=FS_SMALL, color=INK)  # fmt: skip
    ax2.set_xticks(range(len(features)), labels, fontsize=FS_SMALL)
    ax2.set_yticks(range(len(rows)),
                   [f"{r['name']}\n채널 {r['channels']} · 영상 {r['videos']:,}" for r in rows],
                   fontsize=FS_SMALL)  # fmt: skip
    ax2.tick_params(length=0)
    for spine in ax2.spines.values():
        spine.set_visible(False)
    ax2.set_xticks(np.arange(-0.5, len(features)), minor=True)
    ax2.set_yticks(np.arange(-0.5, len(rows)), minor=True)
    ax2.grid(which="minor", color=SURFACE, lw=3)
    ax2.tick_params(which="minor", length=0)
    ax2.set_title("군집 프로파일 (칸 = 원 단위 평균, 색 = 전체 대비 z: 파랑 낮음 · 빨강 높음)",
                  fontsize=FS_TITLE, color=INK, loc="left")  # fmt: skip
    fig.text(0.01, -0.06,
             f"유튜브 '부동산 전망' 확대 표본(2020-01~2026-10), 영상 {clusters['min_videos']}개 이상 채널 "
             f"{clusters['channels_eligible']}개, K-means(seed 42). 성향 = 같은 달 평균 대비 제목 논조"
             "(§3 분류기, 사람 라벨 아님). 사후·탐색적.",
             fontsize=13, color=MUTED)  # fmt: skip
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
