"""Deck figures from aggregates only (no article text, no KB values) → artifacts/figures/*.png.

Palette: dataviz reference categorical order (validated light mode: blue, orange, aqua,
yellow); low-contrast slots always carry direct labels or line-style redundancy.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from housing_nsi import config, score
from housing_nsi import validate as v

FIG_DIR = config.REPO / "artifacts" / "figures"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
# Slide-legible type (2026-12-05, cosmetic only): sizes in points for figures shown ~1,400–1,660 px
# wide on a 1920×1080 slide.
FS, FS_SMALL, FS_TITLE = 15, 13, 17
SURVEY_KO = {"buyer_superiority": "매수우위", "price_outlook": "매매가격 전망",
             "trade_activity": "매매거래활발"}  # fmt: skip


def _style():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": ["AppleGothic", "Apple SD Gothic Neo", "sans-serif"],
        "axes.unicode_minus": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
        "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED,
        "ytick.color": MUTED, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False, "font.size": FS,
        "axes.titlesize": FS_TITLE - 1, "axes.titleweight": "bold", "axes.titlecolor": INK,
        "lines.linewidth": 2, "legend.frameon": False, "savefig.dpi": 200, "axes.axisbelow": True,
    })  # fmt: skip
    return plt


def _load(name):
    return json.loads((v.OUT_DIR / name).read_text())


def fig_index(plt) -> str:
    monthly = pd.read_csv(score.INDEX_DIR / "monthly_private.csv", dtype={"month": str})
    x = pd.to_datetime(monthly.month)
    fig, ax = plt.subplots(figsize=(11, 4.8))
    styles = [("nsi", "NSI (관련 기사 전체)", "-"), ("ensi", "ENSI (미래 시점)", "-"),
              ("cnsi", "CNSI (현재 시점)", "--"), ("nsi_u", "NSI-U (필터 없음)", ":")]  # fmt: skip
    ends = []
    for (col, label, ls), color in zip(styles, SERIES, strict=True):
        y = monthly[col].rolling(3, min_periods=1).mean()
        ax.plot(x, y, color=color, linestyle=ls, label=label)
        ends.append([float(y.iloc[-1]), label.split(" ")[0]])
    ends.sort()
    for k in range(1, len(ends)):  # keep end labels at least 3.2 points apart
        ends[k][0] = max(ends[k][0], ends[k - 1][0] + 3.2)
    for yv, name in ends:
        ax.annotate(name, (x.iloc[-1], yv), xytext=(4, 0), textcoords="offset points",
                    color=INK, fontsize=FS_SMALL, va="center")  # fmt: skip
    ax.axhline(100, color=MUTED, linewidth=0.8)
    ax.axvspan(pd.Timestamp("2014-01-01"), pd.Timestamp("2019-12-31"), color=GRID, alpha=0.35,
               linewidth=0)  # fmt: skip
    ax.text(pd.Timestamp("2014-03-01"), ax.get_ylim()[1], "기준·학습 기간 (평균 100, 표준편차 10)",
            va="top", fontsize=FS_SMALL, color=MUTED)  # fmt: skip
    ax.set_title("서울 주택시장 뉴스심리지수 (월별, 3개월 이동평균)")
    fig.legend(*ax.get_legend_handles_labels(), loc="lower center", ncol=4, fontsize=FS_SMALL)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    path = FIG_DIR / "index.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def fig_leadcorr(plt) -> str:
    r2 = _load("rq2.json")
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.6), sharey=True)
    for ax, (s, e) in zip(axes, r2["surveys"].items(), strict=True):
        for k, (x, color) in enumerate((("nsi", SERIES[0]), ("nsi_u", SERIES[1]))):
            lags = np.array(v.LAGS) + (k - 0.5) * 0.25
            corr = [e["lead_corr"][f"{x}|{i}"]["corr"] for i in v.LAGS]
            lo = [e["lead_corr"][f"{x}|{i}"]["ci95"][0] for i in v.LAGS]
            hi = [e["lead_corr"][f"{x}|{i}"]["ci95"][1] for i in v.LAGS]
            ax.vlines(lags, lo, hi, color=color, linewidth=1.5, alpha=0.7)
            ax.plot(lags, corr, "o", color=color, markersize=6,
                    label="NSI" if x == "nsi" else "NSI-U (필터 없음)")  # fmt: skip
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.set_title(SURVEY_KO[s])
        ax.set_xlabel("뉴스 시차 i (개월)")
        ax.set_xticks(list(v.LAGS))
    axes[0].set_ylabel("corr(설문 t, 뉴스 t−i)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=2, fontsize=FS_SMALL)
    fig.suptitle(
        "뉴스지수와 KB 설문 심리의 시차 상관 (정상성 변환 후)",
        fontweight="bold",
        color=INK,
        fontsize=FS_TITLE,
    )
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    path = FIG_DIR / "lead_correlation.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def fig_irf(plt) -> str:
    r5 = _load("rq5.json")
    names = {"log_kb_seoul_apt_price": "KB 서울 아파트 매매가격 (100×log)",
             "log_molit_seoul_trades": "국토부 서울 아파트 거래량 (100×log)",
             "kb_trade_activity": "KB 매매거래활발지수"}  # fmt: skip
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.6))
    for ax, (key, label) in zip(axes, names.items(), strict=True):
        rows = r5["responses"][key]
        k = [r["k"] for r in rows]
        ax.fill_between(k, [r["ci95"][0] for r in rows], [r["ci95"][1] for r in rows],
                        color=SERIES[0], alpha=0.15, linewidth=0, label="95%")  # fmt: skip
        ax.fill_between(k, [r["ci68"][0] for r in rows], [r["ci68"][1] for r in rows],
                        color=SERIES[0], alpha=0.3, linewidth=0, label="68%")  # fmt: skip
        ax.plot(k, [r["beta"] for r in rows], color=SERIES[0], marker="o", markersize=4)
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.set_title(label, fontsize=FS)
        ax.set_xlabel("개월 k")
    axes[0].legend(loc="upper left", fontsize=FS_SMALL)
    fig.suptitle("NSI 충격(1 표준편차)에 대한 국소투영 반응, Newey–West 구간", fontweight="bold",
                 color=INK, fontsize=FS_TITLE)  # fmt: skip
    fig.tight_layout()
    path = FIG_DIR / "impulse_response.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def fig_forecast(plt) -> str:
    r6 = _load("rq6.json")
    models = {"lasso": "LASSO", "en": "Elastic Net", "dipls": "DI-PLS"}
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.6), sharey=True)
    for ax, h in zip(axes, (1, 3, 0), strict=True):
        for j, (pair, label, color) in enumerate((("FN-F", "F + 뉴스 vs F", SERIES[0]),
                                                  ("SN-S", "S + 뉴스 vs S", SERIES[1]),
                                                  ("FNU-F", "F + 무필터 뉴스 vs F", SERIES[2]))):  # fmt: skip
            xs = np.arange(len(models)) + (j - 1) * 0.25
            c = [r6["comparisons"][f"{pair}|h{h}|{m}"] for m in models]
            ax.bar(xs, [x["improvement_pct"] for x in c], width=0.22, color=color, label=label)
            ax.vlines(xs, [x["improvement_ci95"][0] for x in c], [x["improvement_ci95"][1] for x in c],
                      color=INK, linewidth=1)  # fmt: skip
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.set_xticks(range(len(models)), list(models.values()))
        ax.set_title(f"h = {h}" + (" (나우캐스트, 탐색적)" if h == 0 else "개월"), fontsize=FS)
    axes[0].set_ylabel("RMSE 개선율 (%)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=FS_SMALL)
    fig.suptitle("구별 아파트 가격 표본 외 예측: 뉴스 추가 효과 (95% 블록 부트스트랩)",
                 fontweight="bold", color=INK, fontsize=FS_TITLE)  # fmt: skip
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    path = FIG_DIR / "forecast_improvement.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def fig_classifier(plt) -> str:
    from housing_nsi import evaluate

    ev = json.loads(evaluate.EVAL_FILE.read_text())
    metrics = [("relevance", "recall", "관련성 포함 재현율"), ("relevance", "f1", "관련성 F1"),
               ("time", "current_accuracy", "시점 현재 정확도"),
               ("time", "future_accuracy", "시점 미래 정확도"),
               ("sentiment", "macro_f1", "감성 macro-F1")]  # fmt: skip
    sets = [("AI 골드 OOT (AI 기준)", ev["ai_gold_oot"]["klue"]["sample"], SERIES[0]),
            ("LLM OOT 3,000 (LLM 기준)", ev["llm_oot"]["klue"], SERIES[1]),
            ("TF-IDF, AI 골드 OOT", ev["ai_gold_oot"]["tfidf"]["sample"], SERIES[2])]  # fmt: skip
    fig, ax = plt.subplots(figsize=(12, 4.6))
    x = np.arange(len(metrics))
    for j, (label, table, color) in enumerate(sets):
        vals = [table[t][m] for t, m, _ in metrics]
        ax.bar(x + (j - 1) * 0.26, vals, width=0.24, color=color, label=label)
        for xi, val in zip(x + (j - 1) * 0.26, vals, strict=True):
            ax.text(xi, val + 0.01, f"{val:.2f}", ha="center", fontsize=FS_SMALL - 1, color=INK)
    ax.set_xticks(x, [name for *_, name in metrics])
    ax.set_ylim(0, 1.08)
    fig.legend(*ax.get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=FS_SMALL)
    ax.set_title("KLUE-RoBERTa 표본 외(2020–) 성능 — 사람 기준이 아닌 AI·LLM 라벨 기준")
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    path = FIG_DIR / "classifier_oot.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def make_all() -> dict:
    plt = _style()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    made = [fig_classifier(plt), fig_index(plt)]
    for name, fn in (("rq2.json", fig_leadcorr), ("rq5.json", fig_irf), ("rq6.json", fig_forecast)):
        if (v.OUT_DIR / name).is_file():
            made.append(fn(plt))
    return {"figures": made, "dir": str(FIG_DIR)}
