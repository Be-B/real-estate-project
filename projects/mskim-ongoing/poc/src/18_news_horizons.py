"""월말 뉴스와 이후 1·3·6·12개월 가격 변화를 같은 기준월에서 비교한다."""
from importlib import import_module
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
spec = import_module('14_gu24')
HORIZONS = (1, 3, 6, 12)
OUT = ROOT / 'out/horizons'
STRUCTURED = spec.BASE + ['past1', 'past3']


def origin_panel():
    panel = pd.read_parquet(ROOT / 'out/gu24/panel.parquet')
    price = panel.set_index(['gu', 'origin']).price
    assert price.index.is_unique
    def shifted(offset):
        keys = pd.MultiIndex.from_arrays([panel.gu, panel.origin + offset])
        return price.reindex(keys).to_numpy()
    # Source pre-2014 history is needed for the first training months.
    trades = pd.read_parquet(ROOT / 'data/proc/trades_clean.parquet', columns=['gu', 'ym', 'ppm2'])
    historical = trades.groupby(['gu', 'ym']).ppm2.agg(['median','size'])
    past = historical['median'].where(historical['size'] >= 5)
    for h in (1, 3):
        key = pd.MultiIndex.from_arrays([panel.gu, (panel.origin - 2 - h).astype(str)])
        panel[f'past{h}'] = 100 * (panel.price_lag / past.reindex(key).to_numpy() - 1)
    for h in HORIZONS:
        panel[f'y{h}'] = 100 * (shifted(h) / panel.price - 1)
    np.testing.assert_allclose(100 * (shifted(24) / panel.price - 1), panel.ret24, equal_nan=True)
    return panel


def get_predictions(panel):
    results = []
    valid = panel[[f'y{h}' for h in HORIZONS]].notna().all(axis=1)
    for year in range(2019, 2026):
        start = pd.Period(f'{year}-01', freq='M')
        test = panel[valid & (panel.origin >= start) & (panel.origin < start+12) & (panel.ym <= '2025-09')]
        for h in HORIZONS:
            target = f'y{h}'
            train = panel[(panel.origin+h+2 < start) & panel[target].notna()]
            assert train.origin.max()+h+2 < test.origin.min()
            rows = test[['gu', 'ym', 'tone_index', target]].rename(columns={target:'actual'}).copy()
            rows['h'] = h
            rows['train_n'] = len(train)
            rows['last_train_origin'] = str(train.origin.max())
            for model_name in ('선형회귀','랜덤포레스트'):
                for label, features in [('정형', STRUCTURED), ('뉴스', STRUCTURED + spec.TONE)]:
                    model = make_pipeline(SimpleImputer(strategy='median'), spec.MODELS[model_name]())
                    rows[f'{model_name}_{label}'] = model.fit(train[features], train[target]).predict(test[features])
            results.append(rows)
    return pd.concat(results, ignore_index=True)


def bootstrap_months(values, index, group):
    sums = values.where(group, 0).to_numpy()[index].sum(axis=1)
    counts = group.to_numpy()[index].sum(axis=1)
    return np.divide(sums, counts, out=np.full(len(index), np.nan), where=counts>0)


def summarize(pred):
    observed, scores, uncertainty = [], [], []
    for h, rows in pred.groupby('h'):
        monthly = rows.groupby('ym').agg(change=('actual','mean'), tone=('tone_index','first'))
        up, down = monthly.tone.gt(0), monthly.tone.lt(0)
        diff = monthly.loc[up,'change'].mean() - monthly.loc[down,'change'].mean()
        observed.append(dict(h=h, n=len(rows), months=len(monthly), up_n=up.sum(), down_n=down.sum(),
                             up_mean=monthly.loc[up,'change'].mean(), down_mean=monthly.loc[down,'change'].mean(),
                             diff=diff, avg=monthly.change.mean(), zero=monthly.tone.eq(0).sum(), missing=monthly.tone.isna().sum()))
        for length in (6, 12, 24):
            idx = spec.blocks(len(monthly),length,np.random.default_rng(42))
            rep = bootstrap_months(monthly.change,idx,up)-bootstrap_months(monthly.change,idx,down)
            lo, hi = np.nanquantile(rep,[.025,.975])
            uncertainty.append(dict(h=h,comparison='상승우세−하락우세',block=length,estimate=diff,lo=lo,hi=hi))
        reference = rows.actual.abs().mean()
        for model in ('선형회귀','랜덤포레스트'):
            base, news = rows[f'{model}_정형'], rows[f'{model}_뉴스']
            a, b = (base-rows.actual).abs().mean(), (news-rows.actual).abs().mean()
            scores.append(dict(h=h,model=model,n=len(rows),zero_mae=reference,base_mae=a,news_mae=b,delta=b-a))
            for ci in spec.paired_intervals(rows.rename(columns={'actual':spec.Y}),np.zeros(len(rows)),news):
                uncertainty.append(dict(h=h,comparison=model+' 대 무변동',block=ci['block'],estimate=ci['delta'],lo=ci['lo'],hi=ci['hi']))
            for ci in spec.paired_intervals(rows.rename(columns={'actual':spec.Y}),base,news):
                uncertainty.append(dict(h=h,comparison=model,block=ci['block'],estimate=ci['delta'],lo=ci['lo'],hi=ci['hi']))
    return pd.DataFrame(observed), pd.DataFrame(scores), pd.DataFrame(uncertainty)



def matched_observations(pred, panel):
    targets = import_module('16_matched_prices').paired_targets
    parts = []
    all_targets = {}
    for h, rows in pred.groupby('h'):
        all_targets[h] = targets(h)
        data = rows[['ym', 'gu', 'h', 'tone_index', 'actual']].join(all_targets[h], on=['gu', 'ym'])
        parts.append(data[data.pairs >= 5])
    eligible = pd.concat(parts, ignore_index=True)
    eligible = eligible[eligible.groupby(['ym','gu']).h.transform('size') == len(HORIZONS)]
    records = []
    for h, group in eligible.groupby('h'):
        by_month = group.groupby('ym').agg(tone=('tone_index','first'),
                                           district=('actual','mean'), matched=('matched','mean'))
        for price in ('district', 'matched'):
            up = by_month.loc[by_month.tone.gt(0), price].mean()
            down = by_month.loc[by_month.tone.lt(0), price].mean()
            records.append(dict(h=h,n=len(group),months=len(by_month),price=price,
                                up_mean=up,down_mean=down,diff=up-down))
    # Compare price definitions with identical training and test rows for each horizon.
    refits = []
    for h in HORIZONS:
        history = panel.join(all_targets[h], on=['gu','ym'])
        history = history[(history.pairs >= 5) & history[f'y{h}'].notna()]
        sample = eligible[eligible.h == h][['ym','gu']].merge(history, on=['ym','gu'], validate='one_to_one')
        for year in range(2019,2026):
            start = pd.Period(f'{year}-01', freq='M')
            train = history[history.origin + h + 2 < start]
            test = sample[(sample.origin >= start) & (sample.origin < start + 12)]
            for price, target in [('district', f'y{h}'), ('matched', 'matched')]:
                result = test[['ym', 'gu', target]].rename(columns={target: 'actual'}).copy()
                result['h'] = h
                result['price'] = price
                for label, cols in [('base', STRUCTURED), ('news', STRUCTURED + spec.TONE)]:
                    model = make_pipeline(SimpleImputer(strategy='median'), spec.MODELS['랜덤포레스트']())
                    result[label] = model.fit(train[cols], train[target]).predict(test[cols])
                refits.append(result)
    predictions = pd.concat(refits, ignore_index=True)
    predictions.to_csv(OUT/'matched_predictions.csv', index=False)
    metrics = []
    for (h, price), rows in predictions.groupby(['h','price']):
        base = (rows.base - rows.actual).abs().mean()
        news = (rows.news - rows.actual).abs().mean()
        for interval in spec.paired_intervals(rows.rename(columns={'actual':spec.Y}), rows.base, rows.news):
            metrics.append(dict(h=h, price=price, n=len(rows), base=base, news=news,
                                zero=rows.actual.abs().mean(), **interval))
    metrics = pd.DataFrame(metrics)
    observations = pd.DataFrame(records)
    metrics.to_csv(OUT/'matched_scores.csv', index=False)
    plot_price_definitions(observations, metrics)
    return observations


def joint_intervals(pred):
    """Use the same month blocks for all short horizons and both model families."""
    rows = []
    for length in (6, 12, 24):
        draws, estimates, names = [], [], []
        for h, group in pred.groupby('h'):
            for model in ('선형회귀', '랜덤포레스트'):
                err = (group[f'{model}_뉴스'] - group.actual).abs()
                diff = err - (group[f'{model}_정형'] - group.actual).abs()
                monthly = diff.groupby(group.ym).agg(['sum', 'count'])
                idx = spec.blocks(len(monthly), length, np.random.default_rng(42))
                sample = monthly['sum'].to_numpy()[idx].sum(axis=1) / monthly['count'].to_numpy()[idx].sum(axis=1)
                draws.append(sample)
                estimates.append(diff.mean())
                names.append((h, model))
        estimates = np.array(estimates)
        draws = np.column_stack(draws)
        se = draws.std(axis=0, ddof=1)
        max_deviation = np.max(np.abs((draws - estimates) / se), axis=1)
        radius = np.quantile(max_deviation, .95) * se
        for (h, model), est, r in zip(names, estimates, radius):
            rows.append(dict(h=h, model=model, block=length, delta=est, lo=est-r, hi=est+r))
    return pd.DataFrame(rows)


def plot_price_definitions(groups, metrics):
    import matplotlib.pyplot as plt
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.6), layout='constrained')
    for label, name, color, offset in [('district','구 전체 중위가격','#276c76',-.10),
                                       ('matched','공통 단지·면적','#ae623d',.10)]:
        observed = groups[groups.price.eq(label)].sort_values('h')
        rows = metrics[metrics.price.eq(label) & metrics.block.eq(12)].sort_values('h')
        positions = np.arange(len(rows))+offset
        left.bar(positions, observed['diff'], width=.18, label=name, color=color)
        right.errorbar(positions, rows.delta, yerr=[rows.delta-rows.lo, rows.hi-rows.delta],
                       fmt='o', capsize=4, label=name, color=color)
    for ax in (left,right):
        ax.set_xticks(np.arange(len(HORIZONS)), [f'{h}개월' for h in HORIZONS])
        ax.axhline(0, color='#666666', lw=1)
        ax.grid(axis='y', alpha=.2)
    left.set(title='상승 보도 우세 월과 하락 보도 우세 월의 차이', ylabel='누적 가격변동률 차이 (%p)')
    right.set(title='랜덤포레스트의 뉴스 추가 오차 변화', ylabel='MAE 차이와 개별 95% 구간 (%p)')
    left.legend(frameon=False, fontsize=8)
    fig.savefig(OUT/'price_definitions.png', dpi=180)
    plt.close(fig)


def plot_horizons(observed, scores):
    import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = ['AppleGothic', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.7), layout='constrained')
    short = observed
    x = np.arange(len(short))
    left.plot(x, short.up_mean, 'o-', color='#ae623d', label='상승 보도 우세 월')
    left.plot(x, short.down_mean, 's-', color='#276c76', label='하락 보도 우세 월')
    left.set(title='보도 이후 실제 누적 가격변동률', ylabel='구 평균의 월별 평균 (%)')
    for name, marker, color in [('선형회귀','o','#626985'), ('랜덤포레스트','s','#276c76')]:
        values = scores[scores.model.eq(name)]
        right.plot(x, values.delta, marker=marker, color=color, label=name)
    right.axhline(0, color='#666666', lw=1)
    right.set(title='뉴스 추가 후 평균절대오차의 변화', ylabel='뉴스 추가 MAE − 정형 MAE (%p)')
    for ax in (left,right):
        ax.set_xticks(x,[f'{h}개월' for h in short.h])
        ax.grid(axis='y', alpha=.22)
        ax.legend(frameon=False, fontsize=8)
    fig.savefig(OUT/'horizons.png', dpi=180)
    plt.close(fig)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    panel = origin_panel()
    predictions = get_predictions(panel)
    assert not predictions.duplicated(['ym','gu','h']).any()
    assert predictions.groupby(['ym','gu']).size().eq(len(HORIZONS)).all()
    predictions.to_csv(OUT/'predictions.csv', index=False)
    summaries = summarize(predictions)
    plot_horizons(*summaries[:2])
    joint_intervals(predictions).to_csv(OUT/'simultaneous.csv', index=False)
    for table, name in zip(summaries, ['observed','scores','intervals']):
        table.to_csv(OUT/f'{name}.csv', index=False)
    matched_observations(predictions, panel).to_csv(OUT/'matched_observed.csv', index=False)
