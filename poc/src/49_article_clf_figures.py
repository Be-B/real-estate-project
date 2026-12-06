"""기사 단위 분류 실험 정리 문서에 넣는 그림 세 장을 저장된 점수표에서 만든다.

실행: poc/.venv/bin/python -I poc/src/49_article_clf_figures.py   (46·47번 실행 뒤)
결과: poc/out/article_clf_2026/figures/ (scores.png, finetune_epochs.png, outlet_index.png)
"""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'out/article_clf_2026'
OUT = SRC/'figures'
INK, SUB, GRID, AXIS, MUTED = '#191919', '#666666', '#e7e7e7', '#c2c2c2', '#8f8f8f'
BLUE, ORANGE, AQUA = '#257de0', '#f47230', '#00b894'
plt.rcParams.update({'font.family': ['AppleGothic', 'DejaVu Sans'], 'axes.unicode_minus': False, 'font.size': 9.5,
                     'text.color': INK, 'axes.labelcolor': SUB, 'xtick.color': SUB, 'ytick.color': INK,
                     'axes.edgecolor': AXIS, 'figure.facecolor': 'white', 'axes.facecolor': 'white'})
RING = dict(mec='white', mew=1.4)


def tidy(ax, grid='x'):
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    ax.grid(axis=grid, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def scores_figure():
    fixed, tuned = pd.read_csv(SRC/'scores.csv'), pd.read_csv(SRC/'finetune_scores.csv')
    rows = [('majority', '다수 클래스로만 답함', MUTED), ('rule', '기존 규칙', MUTED),
            ('tfidf_lr', '글자 TF-IDF + 로지스틱 회귀', BLUE), ('ax_mean_lr', 'A.X 벡터 + 로지스틱 회귀', BLUE),
            ('ax_mean_lgbm', 'A.X 벡터 + LightGBM', BLUE), ('ax_finetune', 'A.X 미세조정', BLUE),
            ('ax_finetune_f1sel', 'A.X 미세조정 (검증 F1 기준, 사후)', BLUE)]
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.25), sharey=True)
    for ax, task, title in zip(axes, ('rel', 'dir'), ('관련성 정확도', '방향 정확도')):
        for k, (key, _, color) in enumerate(rows):
            y = len(rows)-1-k
            one = fixed[(fixed.task == task) & (fixed.model == key)]
            runs = tuned[(tuned.task == task) & (tuned.model == key)]
            if len(one) or len(runs) == 1:
                r = (one if len(one) else runs).iloc[0]
                ax.plot([r.acc_lo, r.acc_hi], [y, y], color=color, lw=1.4, solid_capstyle='round')
                ax.plot(r.accuracy, y, 'o', ms=7.5, color=color, **RING)
                ax.text(r.acc_hi+0.012, y, f'{r.accuracy:.3f}', va='center', fontsize=8.5)
            elif len(runs):
                acc = runs.accuracy.to_numpy()
                ax.plot(acc, np.full(len(acc), y), 'o', ms=7.5, color=color, **RING)
                label = f'{acc[0]:.3f}' if np.ptp(acc) < 5e-4 else f'{acc.min():.3f}~{acc.max():.3f}'
                ax.text(acc.max()+0.02, y, label, va='center', fontsize=8.5)
            else:
                ax.text(0.515, y, '돌리지 않음', va='center', fontsize=8.5, color=SUB)
        ax.set_xlim(0.5, 1.0)
        ax.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
        ax.set_title(title, loc='left', fontsize=10.5)
        tidy(ax)
    axes[0].set_yticks(range(len(rows)))
    axes[0].set_yticklabels([label for _, label, _ in rows][::-1])
    axes[0].set_ylim(-0.6, len(rows)-0.4)
    marks = [Line2D([], [], marker='o', ls='', ms=7.5, color=MUTED, **RING, label='기준선'),
             Line2D([], [], marker='o', ls='', ms=7.5, color=BLUE, **RING, label='학습한 모형 (미세조정의 방향 과제는 시드 세 개)'),
             Line2D([], [], color=BLUE, lw=1.4, label='95% 구간')]
    fig.legend(handles=marks, loc='lower center', ncol=3, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(OUT/'scores.png', dpi=200)
    plt.close(fig)


def epochs_figure():
    tuned = pd.read_csv(SRC/'finetune_scores.csv')
    runs = tuned[(tuned.task == 'dir') & (tuned.model == 'ax_finetune_f1sel')].sort_values('seed')
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.0))
    panels = (('val_loss', '검증 손실 (낮을수록 좋음)', np.argmin), ('val_f1', '검증 macro-F1 (높을수록 좋음)', np.argmax))
    for ax, (col, title, pick) in zip(axes, panels):
        for color, marker, r in zip((BLUE, ORANGE, AQUA), ('o', 's', 'D'), runs.itertuples()):
            v = np.array(getattr(r, col).split(), float)
            x = np.arange(1, len(v)+1)
            ax.plot(x, v, color=color, lw=1.8, marker=marker, ms=6.5, label=f'시드 {r.seed}', **RING)
            ax.plot(x[pick(v)], v[pick(v)], 'o', ms=13.5, mfc='none', mec=INK, mew=1.1)
        ax.set_xticks(x)
        ax.margins(x=0.06, y=0.14)
        ax.set_xlabel('에폭 (학습 기사를 한 바퀴 도는 횟수)')
        ax.set_title(title, loc='left', fontsize=10.5)
        tidy(ax, 'y')
    handles, _ = axes[0].get_legend_handles_labels()
    handles.append(Line2D([], [], marker='o', ls='', ms=11, mfc='none', mec=INK, mew=1.1, label='이 기준이 고르는 에폭'))
    fig.legend(handles=handles, loc='lower center', ncol=4, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(OUT/'finetune_epochs.png', dpi=200)
    plt.close(fig)


def outlet_figure():
    o = pd.read_csv(SRC/'outlet_index.csv')
    o = o[o.n_relevant_judge >= 30].sort_values('judge').reset_index(drop=True)
    cols = ['judge', 'rule', 'ax_mean_lr']
    y = np.arange(len(o))
    fig, ax = plt.subplots(figsize=(7.4, 4.1))
    ax.hlines(y, o[cols].min(axis=1), o[cols].max(axis=1), color='#d9d9d9', lw=2.2, zorder=1)
    ax.axvline(0, color=AXIS, lw=1, zorder=1)
    ax.plot(o.rule, y, 's', ms=7, color=ORANGE, label='기존 규칙', zorder=2, **RING)
    ax.plot(o.ax_mean_lr, y, 'o', ms=7.5, color=BLUE, label='분류기 (A.X 벡터 + 로지스틱 회귀)', zorder=3, **RING)
    ax.plot(o.judge, y, 'D', ms=10.5, mfc='none', mec=INK, mew=1.5, label='LLM 판정', zorder=4)
    ax.set_yticks(y)
    ax.set_yticklabels([f'{p} ({n}건)' for p, n in zip(o.provider, o.n_relevant_judge)])
    ax.set_xlabel('논조 지수 = (오름 기사 − 내림 기사) ÷ 관련 기사')
    tidy(ax)
    fig.legend(loc='lower center', ncol=3, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(OUT/'outlet_index.png', dpi=200)
    plt.close(fig)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    scores_figure()
    epochs_figure()
    outlet_figure()
    print(sorted(p.name for p in OUT.iterdir()))
