"""서울 월별 기사 논조와 거래가격 변동률의 양방향 그레인저 검정."""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from statsmodels.tsa.stattools import adfuller

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'out/granger'
MAX_LAG = 6


def monthly_series():
    news = pd.read_csv(ROOT / 'out/seoul_news/monthly.csv', index_col='ym')
    news.index = pd.PeriodIndex(news.index, freq='M')
    sales = pd.read_parquet(ROOT / 'data/proc/trades_clean.parquet', columns=['ym', 'gu', 'ppm2'])
    sales['ym'] = pd.PeriodIndex(sales.ym, freq='M')
    months = pd.period_range(news.index.min(), min(sales.ym.max(), news.index.max()), freq='M')
    by_gu = sales.groupby(['ym', 'gu']).ppm2.agg(['median', 'count'])
    price = by_gu['median'].where(by_gu['count'] >= 5).unstack().reindex(
        pd.period_range(months.min() - 1, months.max(), freq='M'))
    returns = 100 * price.pct_change(fill_method=None)
    data = news[['tone_index']].reindex(months).rename(columns={'tone_index': 'tone'})
    data['directional_articles'] = news[['up', 'flat', 'down']].sum(axis=1)
    data['districts'] = returns.count(axis=1)
    data['price_return'] = returns.mean(axis=1)
    pooled = sales.groupby('ym').ppm2.median().reindex(price.index)
    data['pooled_return'] = 100 * pooled.pct_change(fill_method=None)
    assert data.index.is_unique and data.districts.between(1, 25).all()
    assert (data.directional_articles.eq(0) == data.tone.isna()).all()
    return data.rename_axis('ym')


def calendar_hac(model, calendar, used):
    # Missing months contribute zero scores, preserving calendar distance in the covariance.
    scores = np.zeros((len(calendar), len(model.params)))
    scores[calendar.get_indexer(used)] = model.model.exog * model.resid.to_numpy()[:, None]
    meat = scores.T @ scores
    for h in range(1, MAX_LAG + 1):
        cov = scores[h:].T @ scores[:-h]
        meat += (1 - h / (MAX_LAG + 1)) * (cov + cov.T)
    bread = model.normalized_cov_params.to_numpy()
    return (model.nobs / model.df_resid) * bread @ meat @ bread


def block_intervals(design, positions, source_terms, rng):
    # Resample blocks of already aligned regression rows, keeping missing positions.
    matrix = design.to_numpy()
    length = len(matrix)
    draws = []
    for _ in range(1999):
        starts = rng.integers(length, size=(length + 5) // 6)
        idx = ((starts[:, None] + np.arange(6)) % length).ravel()[:length]
        sample = matrix[idx[positions[idx]]]
        beta, _, rank, _ = np.linalg.lstsq(sample[:, 1:], sample[:, 0], rcond=None)
        if rank == sample.shape[1] - 1:
            draws.append(beta[-source_terms:])
    return np.quantile(draws, [.025, .975], axis=0)


def granger(data, price_col, rng):
    series = data[[price_col, 'tone']].rename(columns={price_col: 'price'})
    z = (series - series.mean()) / series.std()
    tests, coefs = [], []
    for target, source in [('price', 'tone'), ('tone', 'price')]:
        for order in range(1, MAX_LAG + 1):
            own = [f'{target}_{i}' for i in range(1, order + 1)]
            extra = [f'{source}_{i}' for i in range(1, order + 1)]
            design = pd.DataFrame({'y': z[target], 'const': 1.0}, index=z.index)
            for col in (target, source):
                for i in range(1, order + 1):
                    design[f'{col}_{i}'] = z[col].shift(i)
            rows = design.dropna()
            restricted = sm.OLS(rows.y, rows[['const', *own]]).fit()
            model = sm.OLS(rows.y, rows[['const', *own, *extra]]).fit()
            statistic, p, _ = model.compare_f_test(restricted)
            restriction = np.eye(len(model.params))[-order:]
            robust = model.f_test(restriction, cov_p=calendar_hac(model, z.index, rows.index))
            tests.append(dict(price_series=price_col, source=source, target=target, lags=order,
                              n=len(rows), df_resid=int(model.df_resid), F=statistic, p=p,
                              hac_p=float(robust.pvalue),
                              partial_r2=1-model.ssr/restricted.ssr))
            if price_col == 'price_return':
                lo, hi = block_intervals(design, design.notna().all(axis=1).to_numpy(), order, rng)
                for i, term in enumerate(extra):
                    coefs.append(dict(target=target, source=source, lags=order, lag=i+1,
                                      standardized_beta=model.params[term], lo95=lo[i], hi95=hi[i]))
    result = pd.DataFrame(tests)
    for col in ('p', 'hac_p'):
        result[col + '_holm'] = multipletests(result[col], method='holm')[1]
    return result, coefs


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    data = monthly_series()
    data.to_csv(OUT / 'monthly.csv')
    diagnostics = []
    for column in ('tone', 'price_return', 'pooled_return'):
        x = data[column]
        # Use a contiguous series so the ADF lag operator has its usual interpretation.
        segment = max((s for _, s in x.dropna().groupby(x.isna().cumsum())), key=len)
        stat, p, lags, *_ = adfuller(segment, regression='c', autolag='AIC')
        diagnostics.append(dict(series=column, start=segment.index[0], end=segment.index[-1],
                                months=len(segment), adf=stat, p=p, lags=lags))
    pd.DataFrame(diagnostics).to_csv(OUT / 'stationarity.csv', index=False)
    corr = []
    for lag in range(-MAX_LAG, MAX_LAG + 1):
        pair = pd.concat([data.tone.shift(lag), data.price_return], axis=1).dropna()
        corr.append(dict(news_lead_months=lag, n=len(pair), correlation=pair.corr().iloc[0, 1]))
    pd.DataFrame(corr).to_csv(OUT / 'correlations.csv', index=False)
    tests, coefs = [], []
    rng = np.random.default_rng(42)
    for col in ('price_return', 'pooled_return'):
        table, estimates = granger(data, col, rng)
        tests.append(table)
        coefs.extend(estimates)
    pd.concat(tests).to_csv(OUT / 'tests.csv', index=False)
    pd.DataFrame(coefs).to_csv(OUT / 'coefficients.csv', index=False)


if __name__ == '__main__':
    main()
