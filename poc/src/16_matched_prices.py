"""같은 법정동·단지·전용면적끼리 비교한 24개월 변동률로 기존 결론을 재점검한다."""
from importlib import import_module
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
spec = import_module('14_gu24')
OUT = ROOT / 'out/gu24'


def paired_targets(horizon=24):
    keys = ['gu', 'dong', '단지명', 'area', 'ym']
    sales = pd.read_parquet(ROOT / 'data/proc/trades_clean.parquet', columns=keys + ['ppm2'])
    medians = sales.groupby(keys, as_index=False).ppm2.median()
    later = medians.rename(columns={'ppm2': 'future'}).copy()
    later['ym'] = (pd.PeriodIndex(later.ym, freq='M') - horizon).astype(str)
    pairs = medians.merge(later, on=keys, validate='one_to_one')
    pairs['change'] = 100 * (pairs.future / pairs.ppm2 - 1)
    return pairs.groupby(['gu', 'ym']).agg(pairs=('change', 'size'), matched=('change', 'median'))


def main():
    panel = pd.read_parquet(OUT / 'panel.parquet').join(paired_targets(), on=['gu', 'ym'])
    panel['pairs'] = panel.pairs.fillna(0).astype(int)
    panel = panel.dropna(subset=['ret24'])
    train = panel[panel.label_available < pd.Period('2022-01', freq='M')]
    test = panel[panel.ym.between('2022-01', '2024-09')].copy()
    assert len(train) == 1750 and len(test) == 823
    audits = []
    for minimum in (1, 3, 5, 10):
        eligible = test[test.pairs >= minimum]
        old_drop = eligible.ret24 < 0
        new_drop = eligible.matched < 0
        audits.append(dict(minimum_pairs=minimum, n=len(eligible), original_drops=old_drop.sum(),
                           confirmed=(old_drop & new_drop).sum(), matched_drops=new_drop.sum(),
                           newly_flagged=(~old_drop & new_drop).sum(), sign_agreement=(old_drop == new_drop).mean(),
                           median_abs_difference=(eligible.ret24 - eligible.matched).abs().median()))
    # Five common apartment/area groups is the working threshold; other cutoffs show coverage sensitivity.
    tr, te = train[train.pairs >= 5], test[test.pairs >= 5]
    scores = []
    intervals = []
    for target in ('ret24', 'matched'):
        predictions = {'무변동': np.zeros(len(te))}
        for name, features in [('정형', spec.BASE), ('논조', spec.BASE + spec.TONE),
                               ('논조+토픽', spec.BASE + spec.TONE + spec.TOPICS)]:
            model = make_pipeline(SimpleImputer(strategy='median'), LinearRegression())
            predictions[name] = model.fit(tr[features], tr[target]).predict(te[features])
        for name, pred in predictions.items():
            if name in ('논조', '논조+토픽'):
                months = te[['ym', target]].rename(columns={target: spec.Y})
                ci = spec.paired_intervals(months, predictions['정형'], pred)
                intervals.extend(dict(target=target, features=name, **row) for row in ci)
            drop = te[target] < 0
            scores.append(dict(target=target, features=name, train_n=len(tr), test_n=len(te),
                               mae=np.abs(pred-te[target]).mean(), declines=drop.sum(),
                               flagged=(pred<0).sum(), hits=((pred<0)&drop).sum()))
    # A point is one district/month, with equal units on both axes.
    plt.rcParams['font.family'] = ['AppleGothic', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    fig, ax = plt.subplots(figsize=(7, 4.4), layout='constrained')
    switched = te.ret24.lt(0) != te.matched.lt(0)
    for mask, color, label in [(~switched, '#307574', '하락 여부 일치'), (switched, '#ba673f', '하락 여부 변경')]:
        ax.scatter(te.loc[mask, 'ret24'], te.loc[mask, 'matched'], color=color, s=12, alpha=.52, label=label)
    low = min(te.ret24.min(), te.matched.min()) - 3
    high = max(te.ret24.max(), te.matched.max()) + 3
    ax.plot([low, high], [low, high], '--', color='#888888', lw=.9)
    ax.axvline(0, color='#555555', lw=.75)
    ax.axhline(0, color='#555555', lw=.75)
    ax.set(xlim=(low, high), ylim=(low, high), aspect='equal', xlabel='구 전체 중위가격 변동률 (%)',
           ylabel='공통 단지·면적 변동률 (%)', title='같은 구·월을 두 가격 지표로 측정한 결과')
    ax.legend(fontsize=9, frameon=False)
    fig.savefig(OUT / 'matched_comparison.png', dpi=180)
    plt.close(fig)
    pd.DataFrame(audits).to_csv(OUT/'matched_coverage.csv', index=False)
    pd.DataFrame(intervals).to_csv(OUT/'matched_intervals.csv', index=False)
    pd.DataFrame(scores).to_csv(OUT/'matched_scores.csv', index=False)
    test[['ym','gu','pairs','ret24','matched']].to_csv(OUT/'matched_targets.csv', index=False)


if __name__ == '__main__':
    main()
