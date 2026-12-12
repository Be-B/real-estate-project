"""정적 PNG 그림(matplotlib, Agg). 한글 글꼴이 없으면 기본 글꼴로 그리고 그 사실을 기록한다."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

KOREAN_FONTS = (
    "AppleGothic",
    "Apple SD Gothic Neo",
    "NanumGothic",
    "Noto Sans CJK KR",
    "Malgun Gothic",
)
COLORS = ["#4C72B0", "#DD8452", "#55A868", "#C44E52", "#8172B3", "#937860"]


def setup() -> dict:
    """Select the first installed Korean font; returns what was used for the result JSON."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import font_manager, rcParams

    installed = {font.name for font in font_manager.fontManager.ttflist}
    chosen = next((name for name in KOREAN_FONTS if name in installed), None)
    if chosen:
        rcParams["font.family"] = [chosen, "sans-serif"]
    rcParams["axes.unicode_minus"] = False
    rcParams["figure.dpi"] = 110
    rcParams["axes.spines.top"] = False
    rcParams["axes.spines.right"] = False
    return {
        "korean_font": chosen,
        "note": None if chosen else "한글 글꼴이 없어 기본 글꼴로 그렸습니다(한글이 깨질 수 있음).",
    }


def _save(fig, path: Path) -> str:
    import matplotlib.pyplot as plt

    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path.name


def target_distribution(observed: pd.DataFrame, directory: Path) -> list[str]:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.4, 4))
    ax.hist(observed.target, bins=30, color=COLORS[0], edgecolor="white")
    ax.axvline(observed.target.median(), color=COLORS[3], linestyle="--", label="중앙값")
    ax.set_xlabel("24개월 뒤 면적당 매매가 변동률(%)")
    ax.set_ylabel("구·월 수")
    ax.set_title("목표 변수 분포")
    ax.legend()
    first = _save(fig, directory / "target_histogram.png")

    years = sorted(observed.month.str[:4].unique())
    fig, ax = plt.subplots(figsize=(7.2, 4))
    ax.boxplot(
        [observed.loc[observed.month.str[:4].eq(y), "target"] for y in years],
        tick_labels=years,
        showfliers=False,
    )
    ax.axhline(0, color="grey", linewidth=0.8)
    ax.set_xlabel("예측 원점 연도")
    ax.set_ylabel("24개월 변동률(%)")
    ax.set_title("원점 연도별 목표 변수")
    second = _save(fig, directory / "target_by_year.png")
    return [first, second]


def scatter(observed: pd.DataFrame, columns: dict[str, str], directory: Path) -> str:
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, len(columns), figsize=(4 * len(columns), 3.6), sharey=True)
    for ax, (column, label) in zip(np.atleast_1d(axes), columns.items(), strict=True):
        rows = observed[[column, "target"]].dropna()
        ax.scatter(rows[column], rows.target, s=6, alpha=0.3, color=COLORS[0])
        ax.set_xlabel(label)
        ax.axhline(0, color="grey", linewidth=0.8)
    np.atleast_1d(axes)[0].set_ylabel("24개월 변동률(%)")
    fig.suptitle("주요 변수와 목표 변수")
    return _save(fig, directory / "scatter.png")


def heatmap(matrix: pd.DataFrame, directory: Path) -> str:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7.5, 6.2))
    image = ax.imshow(matrix.to_numpy(float), cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(matrix.columns)), matrix.columns, rotation=60, ha="right")
    ax.set_yticks(range(len(matrix.index)), matrix.index)
    for i in range(len(matrix.index)):
        for j in range(len(matrix.columns)):
            value = matrix.iat[i, j]
            if pd.notna(value):
                ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=7)
    fig.colorbar(image, ax=ax, shrink=0.8, label="Spearman ρ")
    ax.set_title("변수 상관(Spearman)")
    return _save(fig, directory / "correlation_heatmap.png")


def boxplot(groups: dict[str, pd.Series], title: str, xlabel: str, path: Path) -> str:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.4, 4))
    labels = list(groups)
    ax.boxplot([groups[k].dropna() for k in labels], tick_labels=labels, showfliers=False)
    ax.axhline(0, color="grey", linewidth=0.8)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("24개월 변동률(%)")
    ax.set_title(title)
    return _save(fig, path)


def topic_shares(monthly: pd.DataFrame, training_end: str, directory: Path) -> str:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    x = pd.PeriodIndex(monthly.index, freq="M").to_timestamp()
    for i, column in enumerate(monthly.columns):
        ax.plot(x, monthly[column], color=COLORS[i % len(COLORS)], label=column)
    ax.axvline(pd.Period(training_end, freq="M").to_timestamp(), color="grey", linestyle="--")
    ax.set_ylabel("월평균 토픽 비중")
    ax.set_title("LDA 토픽 비중(점선까지 학습)")
    ax.legend(fontsize=8)
    return _save(fig, directory / "topic_shares.png")


def pca_map(assignments: pd.DataFrame, directory: Path) -> str:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.8, 5))
    for i, (name, rows) in enumerate(assignments.groupby("cluster_name")):
        ax.scatter(rows.pc1, rows.pc2, s=40, color=COLORS[i % len(COLORS)], label=name)
        for row in rows.itertuples():
            ax.annotate(
                row.gu, (row.pc1, row.pc2), fontsize=7, xytext=(3, 3), textcoords="offset points"
            )
    ax.set_xlabel("PC1")
    ax.set_ylabel("PC2")
    ax.set_title("구 유형 PCA 지도(학습 기간)")
    ax.legend()
    return _save(fig, directory / "pca_map.png")


def elbow(sse: dict[str, float], directory: Path) -> str:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    ks = sorted(int(k) for k in sse)
    ax.plot(ks, [sse[str(k)] for k in ks], marker="o", color=COLORS[0])
    ax.set_xlabel("K")
    ax.set_ylabel("군집 내 제곱합(SSE)")
    ax.set_title("엘보우")
    return _save(fig, directory / "elbow.png")
