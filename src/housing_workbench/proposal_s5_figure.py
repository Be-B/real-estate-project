"""Slide figures for study v2 §16 (proposal §5 leftovers), drawn from the §16 aggregates.

Figure A: segment MAE / overall MAE by base-rate regime (1.5× line) and the district
K-means SSE by K (chosen K marked). Figure B: 24-month target box plots by district type
and by base-rate regime. Reference dataviz palette; values are labelled, not colour-only.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

INK, MUTED, GRID, SURFACE = "#191919", "#666666", "#dddddd", "#ffffff"
BLUE, ORANGE, RED, GRAY = "#257de0", "#e8833a", "#ec4647", "#9a9a9a"
FS, FS_SMALL = 17, 15
REGIMES = ["인상기", "동결기", "인하기"]
MODEL_COLORS = {"선형회귀": GRAY, "랜덤포레스트": ORANGE, "XGBoost": BLUE}


def _style():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": ["AppleGothic", "Apple SD Gothic Neo", "sans-serif"],
        "axes.unicode_minus": False, "font.size": FS, "axes.edgecolor": GRID,
        "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.spines.top": False, "axes.spines.right": False,
    })  # fmt: skip
    return plt


def draw_regime_elbow(result: dict, path: Path) -> None:
    plt = _style()
    rows = pd.DataFrame(result["ratio_rule"]["rows"])
    rows = rows.loc[rows.dimension.eq("rate_regime")]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(16, 7), facecolor=SURFACE, gridspec_kw={"width_ratios": [1.5, 1], "wspace": 0.3})  # fmt: skip
    offsets = {"선형회귀": -0.22, "랜덤포레스트": 0.0, "XGBoost": 0.22}
    for _, r in rows.iterrows():
        x = REGIMES.index(r.segment)
        if r.model in offsets:
            ax.scatter(x + offsets[r.model], r.ratio, s=70, color=MODEL_COLORS[r.model], zorder=3,
                       alpha=0.35 if r.months < 3 else 0.9)  # fmt: skip
        else:
            ax.scatter(
                x,
                r.ratio,
                s=90,
                marker="D",
                color=INK,
                zorder=3,
                alpha=0.35 if r.months < 3 else 0.9,
            )
    ax.axhline(1.5, color=RED, lw=2, ls="--")
    ax.text(2.45, 1.5, "1.5배", color=RED, va="bottom", ha="right", fontsize=FS_SMALL)
    ax.axhline(1.0, color=GRID, lw=1)
    counts = result["rate_regime_month_counts"]
    ax.set_xticks(range(3), [f"{g}\n(원점 {counts.get(g, 0)}개월)" for g in REGIMES])
    ax.set_ylabel("국면 MAE ÷ 같은 모델 전체 MAE")
    ax.set_title("금리 국면별 오차 (24개월 holdout)", loc="left", fontsize=FS + 2, color=INK)
    for name, color in MODEL_COLORS.items():
        ax.scatter([], [], color=color, s=60, label=f"{name} (S0·B0·B1·B2)")
    ax.scatter([], [], color=INK, marker="D", s=60, label="기준선 2개")
    ax.legend(frameon=False, fontsize=FS_SMALL - 1, loc="lower left")
    ax.set_ylim(0, 1.65)
    ax.grid(axis="y", color=GRID, lw=0.8)
    e = result["district_elbow"]
    ks = sorted(int(k) for k in e["sse_by_k"])
    sse = [e["sse_by_k"][str(k)] for k in ks]
    bx.plot(ks, sse, color=BLUE, lw=2, marker="o", ms=8)
    chosen = e["selected_k"]
    bx.plot([chosen], [e["sse_by_k"][str(chosen)]], marker="o", ms=15, mfc="none", mec=INK, mew=2)
    bx.annotate(f"선택 K = {chosen}\n엘보우 K = {e['elbow_k']}", (chosen, e["sse_by_k"][str(chosen)]),
                xytext=(18, 18), textcoords="offset points", fontsize=FS_SMALL, color=INK)  # fmt: skip
    bx.axvspan(2.5, 6.5, color="#efefef", zorder=0)
    bx.set_xticks(ks)
    bx.set_xlabel("군집 수 K")
    bx.set_ylabel("군집 내 제곱합(SSE)")
    bx.set_title("지역 군집 엘보우 (25개 구)", loc="left", fontsize=FS + 2, color=INK)
    bx.grid(axis="y", color=GRID, lw=0.8)
    fig.text(0.01, -0.04, "옅은 점 = 원점 3개월 미만(판정 보류). 국면 = 원점 월 기준금리 6개월 변화 부호. 1차 연구 holdout, 기획안 §5, 계획서 §16(늦게 수행, 탐색적).",
             fontsize=FS_SMALL - 2, color=MUTED)  # fmt: skip
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)


def draw_boxplots(frame: pd.DataFrame, path: Path) -> None:
    plt = _style()
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(16, 7), facecolor=SURFACE, sharey=True, gridspec_kw={"wspace": 0.08})  # fmt: skip
    clusters = sorted(frame.cluster_name.dropna().unique())
    data = [frame.loc[frame.cluster_name.eq(c), "target"].dropna() for c in clusters]
    style = {"patch_artist": True, "widths": 0.55, "medianprops": {"color": INK, "lw": 2},
             "flierprops": {"marker": ".", "markersize": 3, "markerfacecolor": GRAY, "markeredgecolor": GRAY}}  # fmt: skip
    b = ax.boxplot(
        data,
        tick_labels=[f"{c}\n(n={len(d)})" for c, d in zip(clusters, data, strict=True)],
        **style,
    )
    for patch in b["boxes"]:
        patch.set(facecolor="#d6e6f9", edgecolor=BLUE)
    ax.set_title("구 유형별 (K-means K=3)", loc="left", fontsize=FS + 2, color=INK)
    ax.set_ylabel("24개월 뒤 면적당 가격 변동률(%)")
    regimes = [g for g in REGIMES if frame.rate_regime.eq(g).any()]
    data = [frame.loc[frame.rate_regime.eq(g), "target"].dropna() for g in regimes]
    b = bx.boxplot(
        data,
        tick_labels=[f"{g}\n(n={len(d)})" for g, d in zip(regimes, data, strict=True)],
        **style,
    )
    for patch in b["boxes"]:
        patch.set(facecolor="#fbe1cf", edgecolor=ORANGE)
    bx.set_title("금리 국면별 (원점 월 기준)", loc="left", fontsize=FS + 2, color=INK)
    for axis in (ax, bx):
        axis.axhline(0, color=GRID, lw=1)
        axis.grid(axis="y", color=GRID, lw=0.8)
    first, last = frame.month.min(), frame.month.max()
    fig.text(0.01, -0.01, f"원점 {first}~{last}, 정답이 성숙한 구·월. 서술용(검정 없음). 기획안 §4.1 ②, 계획서 §16.6 B2.",
             fontsize=FS_SMALL - 2, color=MUTED)  # fmt: skip
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
