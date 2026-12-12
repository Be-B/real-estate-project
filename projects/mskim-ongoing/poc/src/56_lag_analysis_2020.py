"""뉴스 기준 시차 분석 (2020-01 이후): 뉴스가 한 방향으로 우세했던 달 뒤에 서울 아파트 가격이 어떻게 움직였나.

지수 세 가지를 같은 방식으로 돌린다: tfidf(주 분류기), ax(비교 분류기), rule(기존 키워드 규칙 tone_index).
① 사건연구: 기준월 t의 뉴스 방향(주 기준: tone > 0 상승 우세, tone < 0 하락 우세 — 18번과 같다)과
   t → t+k (k=1~12) 누적 가격 변화. 가격은 18번과 같다: 구·월 거래 ppm2 중위값(거래 5건 미만 구·월은 결측),
   구별 100·(P[t+k]/P[t] − 1)을 같은 달의 구끼리 평균. 기준월 집합은 모든 k에서 같다(2020-01 ~ 가격 끝달−12).
   k마다 그 k에서 가격이 있는 구를 쓴다. 구간은 월 블록 부트스트랩(14번 blocks, 블록 6·12·24, 4000회, 시드 42).
   일치율: 상승 우세 달 중 이후 가격이 오른 비율, 하락 우세 달 중 내린 비율, 둘을 합친 비율, 두 비율의 평균(균형).
   추세 기준선: 같은 k에서 모든 기준월 중 이후 가격이 오른 비율.
   민감도: 상·하위 3분위(tertile) 기준.
② 선행 상관: tone_t 대 한 달 가격 변동률(15번 price_return) t+k, k=0~12 (15번 correlations.csv와 같은 정의).
   덧붙여 tone_t 대 누적 변화(t→t+k)도 낸다.
③ 그레인저: 15번 granger()를 그대로 호출 (price_return·pooled_return, 시차 1~6, HAC, 가격 계열마다 양방향 12개 Holm).
   정상성: 15번과 같은 ADF.
재현 검사: 규칙 지수로 18번 observed.csv와 15번 correlations.csv(lag 2)를 다시 낸다.
실행: poc/.venv/bin/python -I poc/src/56_lag_analysis_2020.py  (55번을 먼저 실행)
결과: poc/out/lag2020/ event_study.csv, event_study_intervals.csv, event_months.csv, lead_correlations.csv,
      granger_tests.csv, granger_coefficients.csv, stationarity.csv, replication.csv
"""
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
spec = import_module('14_gu24')
g15 = import_module('15_granger')
OUT = ROOT/'out/lag2020'
INDICES = {'tfidf': 'tone_tfidf', 'ax': 'tone_ax', 'rule': 'tone_rule'}
START = pd.Period('2020-01', freq='M')
KS = range(1, 13)


def gu_prices():
    trades = pd.read_parquet(ROOT/'data/proc/trades_clean.parquet', columns=['gu', 'ym', 'ppm2'])
    g = trades.groupby(['ym', 'gu']).ppm2.agg(['median', 'size'])
    price = g['median'].where(g['size'] >= 5).unstack()
    price.index = pd.PeriodIndex(price.index, freq='M')
    return price.reindex(pd.period_range(price.index.min(), price.index.max(), freq='M'))


def cumulative(price, origins, k):
    """기준월마다 구별 t→t+k 누적 변동률(%)의 구 평균과 쓴 구 수."""
    now = price.reindex(origins).to_numpy()
    later = price.reindex(origins + k).to_numpy()
    r = 100*(later/now - 1)
    with np.errstate(all='ignore'):
        return pd.DataFrame({'change': np.nanmean(r, axis=1), 'districts': np.isfinite(r).sum(1)}, index=origins)


def groups(tone, rule):
    if rule == 'sign':
        return tone.gt(0).to_numpy(), tone.lt(0).to_numpy()
    lo, hi = tone.quantile([1/3, 2/3])
    return tone.ge(hi).to_numpy(), tone.le(lo).to_numpy()


def stats(change, up, down):
    """변동률 행렬(반복 × 달)과 그룹 마스크로 사건연구 지표를 한꺼번에 계산한다."""
    def avg(v, m):
        c = m.sum(-1)
        return np.where(c > 0, (v*m).sum(-1)/np.maximum(c, 1), np.nan)
    rise, fall = (change > 0).astype(float), (change < 0).astype(float)
    a_up, a_down = avg(rise, up), avg(fall, down)
    both = up | down
    agree = np.where(up, rise, fall)
    return dict(up_mean=avg(change, up), down_mean=avg(change, down), diff=avg(change, up) - avg(change, down),
                agree_up=a_up, agree_down=a_down, agree_all=avg(agree, both),
                agree_balanced=(a_up + a_down)/2, base_rise=avg(rise, np.ones_like(up)))


def event_study(index, price, origins):
    rows, intervals, months = [], [], []
    for name, col in INDICES.items():
        tone = index[col].reindex(origins)       # 규칙 지수는 방향 기사가 없는 달이 결측이며, 어느 그룹에도 들지 않는다
        assert name == 'rule' or tone.notna().all(), name
        for rule in ('sign', 'tertile'):
            up, down = groups(tone, rule)
            for k in KS:
                ch = cumulative(price, origins, k)
                v = ch.change.to_numpy()
                assert np.isfinite(v).all()
                est = stats(v, up, down)
                rows.append(dict(index=name, rule=rule, k=k, months=len(v), tone_missing=int(tone.isna().sum()), up_n=int(up.sum()), down_n=int(down.sum()),
                                 min_districts=int(ch.districts.min()), **{m: float(x) for m, x in est.items()}))
                if rule == 'sign':
                    months.append(pd.DataFrame(dict(index=name, k=k, ym=origins.astype(str), tone=tone.to_numpy(),
                                                    group=np.where(up, 'up', np.where(down, 'down', 'zero')),
                                                    change=v, districts=ch.districts.to_numpy())))
                for length in (6, 12, 24):
                    idx = spec.blocks(len(v), length, np.random.default_rng(42))
                    rep = stats(v[idx], up[idx], down[idx])
                    for m, x in est.items():
                        lo, hi = np.nanquantile(rep[m], [.025, .975])
                        intervals.append(dict(index=name, rule=rule, k=k, block=length, metric=m, estimate=float(x),
                                              lo=lo, hi=hi, share_valid=float(np.isfinite(rep[m]).mean())))
    return pd.DataFrame(rows), pd.DataFrame(intervals), pd.concat(months, ignore_index=True)


def replicate_18(price):
    """18번 observed.csv 재현: 규칙 지수, 기준월 2019-01~2025-09, 구·월에서 y1·y3·y6·y12가 모두 있는 행."""
    rule = pd.read_csv(ROOT/'out/seoul_news/monthly.csv', index_col='ym').tone_index
    rule.index = pd.PeriodIndex(rule.index, freq='M')
    origins = pd.period_range('2019-01', '2025-09', freq='M')
    now = price.reindex(origins)
    ys = {h: 100*(price.reindex(origins + h).to_numpy()/now.to_numpy() - 1) for h in (1, 3, 6, 12)}
    valid = np.all([np.isfinite(y) for y in ys.values()], axis=0)
    ref = pd.read_csv(ROOT/'out/horizons/observed.csv').set_index('h')
    out = []
    tone = rule.reindex(origins)
    for h, y in ys.items():
        y = np.where(valid, y, np.nan)
        with np.errstate(all='ignore'):
            change = pd.Series(np.nanmean(y, axis=1), index=origins)
        ok = valid.any(axis=1)
        change, t = change[ok], tone[ok]
        up, down = t.gt(0), t.lt(0)
        out.append(dict(check='18_observed', h=h, months=int(ok.sum()), up_n=int(up.sum()), down_n=int(down.sum()),
                        up_mean=change[up].mean(), down_mean=change[down].mean(),
                        ref_up_mean=ref.loc[h, 'up_mean'], ref_down_mean=ref.loc[h, 'down_mean'], ref_months=ref.loc[h, 'months']))
    return out


def lead_correlations(index, monthly, price, last):
    rows = []
    for name, col in INDICES.items():
        tone = index[col]
        for k in range(0, 13):
            for target in ('price_return', 'pooled_return'):
                pair = pd.concat([tone.shift(k), monthly[target]], axis=1).loc[START:last].dropna()
                r = pair.corr().iloc[0, 1]
                x, y = pair.iloc[:, 0].to_numpy(), pair.iloc[:, 1].to_numpy()
                idx = spec.blocks(len(x), 12, np.random.default_rng(42))
                reps = [np.corrcoef(x[i], y[i])[0, 1] for i in idx]
                lo, hi = np.nanquantile(reps, [.025, .975])
                rows.append(dict(index=name, measure=f'monthly_{target}', news_lead_months=k, n=len(pair),
                                 correlation=r, lo=lo, hi=hi))
            if k >= 1:
                origins = pd.period_range(START, last - k, freq='M')
                ch = cumulative(price, origins, k).change
                x, y = tone.reindex(origins).to_numpy(), ch.to_numpy()
                ok = np.isfinite(x) & np.isfinite(y)           # 규칙 지수의 결측 달은 뺀다
                x, y = x[ok], y[ok]
                idx = spec.blocks(len(x), 12, np.random.default_rng(42))
                reps = [np.corrcoef(x[i], y[i])[0, 1] for i in idx]
                lo, hi = np.nanquantile(reps, [.025, .975])
                rows.append(dict(index=name, measure='cumulative_change', news_lead_months=k, n=len(x),
                                 correlation=np.corrcoef(x, y)[0, 1], lo=lo, hi=hi))
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    index = pd.read_csv(OUT/'monthly_index.csv', index_col='ym')
    index.index = pd.PeriodIndex(index.index, freq='M')
    price = gu_prices()
    last = price.index.max()                         # 가격 자료 마지막 달
    monthly = g15.monthly_series()                   # 15번 가격 계열 (price_return, pooled_return)

    # 재현 검사
    rep = replicate_18(price)
    full = monthly[['tone', 'price_return']]
    pair = pd.concat([full.tone.shift(2), full.price_return], axis=1).dropna()
    old = pd.read_csv(ROOT/'out/granger/correlations.csv').set_index('news_lead_months').loc[2]
    rep.append(dict(check='15_correlation_lag2', months=len(pair), value=pair.corr().iloc[0, 1],
                    ref_value=old.correlation, ref_months=old.n))
    pd.DataFrame(rep).to_csv(OUT/'replication.csv', index=False)
    print(pd.DataFrame(rep).round(4).to_string(index=False), flush=True)

    # ① 사건연구
    origins = pd.period_range(START, last - 12, freq='M')
    rows, intervals, months = event_study(index, price, origins)
    rows.to_csv(OUT/'event_study.csv', index=False)
    intervals.to_csv(OUT/'event_study_intervals.csv', index=False)
    months.to_csv(OUT/'event_months.csv', index=False)

    # ② 선행 상관
    corr = lead_correlations(index, monthly, price, last)
    corr.to_csv(OUT/'lead_correlations.csv', index=False)

    # ③ 그레인저와 정상성 (2020-01 ~ 가격 끝달)
    window = pd.period_range(START, last, freq='M')
    tests, coefs, diag, signs = [], [], [], []
    for name, col in INDICES.items():
        data = monthly[['price_return', 'pooled_return']].reindex(window).copy()
        data['tone'] = index[col].reindex(window)
        for column in ('tone', 'price_return', 'pooled_return'):
            x = data[column]
            segment = max((s for _, s in x.dropna().groupby(x.isna().cumsum())), key=len)
            stat, p, lags, *_ = adfuller(segment, regression='c', autolag='AIC')
            diag.append(dict(index=name, series=column, start=str(segment.index[0]), end=str(segment.index[-1]),
                             months=len(segment), adf=stat, p=p, lags=lags))
        rng = np.random.default_rng(42)
        for target in ('price_return', 'pooled_return'):
            table, est = g15.granger(data, target, rng)
            tests.append(table.assign(index=name))
            coefs.extend(dict(index=name, **e) for e in est)
            # 뉴스→가격 계수의 부호 (15번 granger는 price_return만 계수를 남기므로 두 계열 모두 따로 낸다)
            z = data[[target, 'tone']].rename(columns={target: 'price'})
            z = (z - z.mean())/z.std()
            for order in range(1, g15.MAX_LAG + 1):
                d = pd.DataFrame({'y': z.price, 'const': 1.0})
                for col in ('price', 'tone'):
                    for i in range(1, order + 1):
                        d[f'{col}_{i}'] = z[col].shift(i)
                d = d.dropna()
                fit = sm.OLS(d.y, d.drop(columns='y')).fit()
                signs.append(dict(index=name, price_series=target, lags=order, n=len(d),
                                  news_beta_sum=sum(fit.params[f'tone_{i}'] for i in range(1, order + 1)),
                                  news_beta_lag1=fit.params['tone_1']))
    pd.DataFrame(signs).to_csv(OUT/'granger_news_signs.csv', index=False)
    tests = pd.concat(tests, ignore_index=True)
    tests['direction'] = np.where(tests.source.eq('tone'), '뉴스→가격(주)', '가격→뉴스(참고)')
    tests.to_csv(OUT/'granger_tests.csv', index=False)
    pd.DataFrame(coefs).to_csv(OUT/'granger_coefficients.csv', index=False)
    pd.DataFrame(diag).to_csv(OUT/'stationarity.csv', index=False)

    pd.set_option('display.width', 250, 'display.max_columns', 40)
    print(f'가격 끝달 {last} | 사건연구 기준월 {origins[0]}~{origins[-1]} ({len(origins)}개월)')
    print(rows.round(3).to_string(index=False))
    main_ci = intervals[(intervals.block == 12) & intervals.metric.isin(['diff', 'agree_balanced'])]
    print(main_ci.round(3).to_string(index=False))
    print(corr[corr.measure != 'monthly_pooled_return'].round(3).to_string(index=False))
    print(tests[tests.source.eq('tone')][['index', 'price_series', 'lags', 'n', 'hac_p', 'hac_p_holm', 'p_holm']].round(3).to_string(index=False))
    print(pd.DataFrame(diag).round(3).to_string(index=False))


if __name__ == '__main__':
    main()
