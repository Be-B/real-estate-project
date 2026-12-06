"""Draw the report's two-panel figure from the saved 12-month-block results."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import pandas as pd


OUT = Path(__file__).resolve().parents[1] / "out" / "horizons"
RF = "랜덤포레스트"
HORIZONS = [1, 3, 6, 12]
BLOCK = 12
INK = "#202b30"
TEAL = "#165e68"


def load_estimates():
    joint = pd.read_csv(OUT / "simultaneous.csv")
    joint = joint.loc[joint.model.eq(RF) & joint.block.eq(BLOCK)].set_index("h")
    joint = joint.loc[HORIZONS]
    scores = pd.read_csv(OUT / "scores.csv")
    scores = scores.loc[scores.model.eq(RF)].set_index("h").loc[HORIZONS]
    np.testing.assert_allclose(joint.delta, scores.news_mae - scores.base_mae)
    (n_full,) = scores.n.unique()

    review = pd.read_csv(OUT / "review_price_definition.csv")
    (paired,) = review.loc[
        review.h.eq(6) & review.metric.eq("news_mae") & review.block.eq(BLOCK)
    ].itertuples(index=False)
    np.testing.assert_allclose(paired.matched_minus_district, paired.matched - paired.district)
    return joint, n_full, paired


def point_interval(ax, x, estimate, low, high, *, contrast=False):
    color = TEAL if contrast else INK
    ax.errorbar(
        x, estimate, yerr=[[estimate - low], [high - estimate]], fmt="D" if contrast else "o",
        markersize=4.8 if contrast else 3.6, markerfacecolor=color, markeredgecolor=color,
        markeredgewidth=0.55,
        ecolor=color, elinewidth=1.35, capsize=3.5, capthick=1.1, zorder=3,
    )
    ax.annotate(
        f"{estimate:+.2f}".replace("-", "−"), (x, estimate), xytext=(5, 3 if estimate >= 0 else -3),
        textcoords="offset points", color=color, fontsize=9, ha="left",
        va="bottom" if estimate >= 0 else "top",
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.45},
    )


def main():
    joint, n_full, paired = load_estimates()
    installed = set(font_manager.get_font_names())
    korean = next(name for name in ("Apple SD Gothic Neo", "Noto Sans CJK KR",
                                    "Noto Sans KR", "NanumGothic", "Nanum Gothic", "Malgun Gothic")
                  if name in installed)
    plt.rcParams.update({"font.family": [korean, "DejaVu Sans"], "font.size": 9,
                         "text.color": INK, "axes.labelcolor": INK,
                         "xtick.color": INK, "ytick.color": INK})

    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.75), sharey=True,
                               gridspec_kw={"width_ratios": [1.13, 1]})
    fig.subplots_adjust(left=0.091, right=0.974, top=0.78, bottom=0.30, wspace=0.16)
    for ax, heading, subtitle in (
        (a, "(a)  예측 기간별 오차 변화", f"구 전체 중위가격 · {n_full:,}개 구·월"),
        (b, "(b)  6개월 예측의 가격 기준별 차이",
         f"공통 {paired.n_pairs:,}개 구·월 · 관측 {paired.observed_months}개월"),
    ):
        ax.text(0, 1.24, heading, transform=ax.transAxes, ha="left",
                va="bottom", fontsize=11.8, fontweight="bold")
        ax.text(0, 1.09, subtitle, transform=ax.transAxes, ha="left",
                va="bottom", color="#46545a", fontsize=9)
        ax.set_ylim(-3.1, 3.1)
        ax.set_yticks(range(-3, 4))
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#e2e6e7", linewidth=0.52)
        ax.axhline(0, linewidth=1.05, color="#6a7579")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=5)

    a.set_ylabel("평균절대오차 변화 (%p)", labelpad=6)
    a.set_xlim(-0.52, 3.63)
    a.set_xticks(range(len(HORIZONS)), [f"{h}개월" for h in HORIZONS])
    for x, row in enumerate(joint.itertuples()):
        point_interval(a, x, row.delta, row.lo, row.hi)

    b.set_xlim(-0.53, 2.64)
    b.set_xticks([0, 1, 2], ["구 전체\n중위가격", "같은 단지·면적", "직접 차이"])
    point_interval(b, 0, paired.district, paired.district_lo, paired.district_hi)
    point_interval(b, 1, paired.matched, paired.matched_lo, paired.matched_hi)
    point_interval(b, 2, paired.matched_minus_district,
                   paired.simultaneous_lo, paired.simultaneous_hi, contrast=True)

    notes = [
        "ΔMAE = 뉴스 추가 랜덤포레스트의 MAE − 정형 랜덤포레스트의 MAE. 음수이면 오차가 줄었다.",
        "(a) 4개 기간 × 2개 모형의 동시 95% 구간.   (b) 두 가격 기준은 개별 95% 구간.",
        "직접 차이(같은 단지·면적 − 구 전체)는 4개 기간 × 2개 지표의 동시 95% 구간. 모두 12개월 블록 부트스트랩.",
    ]
    for i, note in enumerate(notes):
        fig.text(0.02, 0.155 - i * 0.055, note, ha="left", va="center", fontsize=8.6)
    fig.savefig(OUT / "news_story_figure.png", dpi=300, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
