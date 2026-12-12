"""56번 결과의 견고성 점검 (사후 점검이며 주 결과를 바꾸지 않는다).

(a) 그레인저를 2026년(교차 적합 예측 달)을 뺀 2020-01~2025-12로 다시 돌린다.
(b) 부호 기준 하락 우세 달이 몇 개의 연속 구간으로 이루어졌는지 센다 (사건연구 기준월 2020-01~2025-09).
(c) 하락 우세 달이 몰린 2022-06~2023-03 기준월을 빼고 사건연구(부호·3분위)를 다시 낸다. 3분위 경계는 남은 달로 다시 정한다.
(d) 3분위의 가운데 1/3을 기준으로 위·아래 1/3의 이후 누적 변화와 상승 비율 차이 (어느 쪽 보도가 차이를 만드는지).
(e) 56번 그레인저 p를 더 넓은 묶음(뉴스→가격 36개, 양방향 72개)으로 Holm 보정.
실행: poc/.venv/bin/python -I poc/src/57_lag_robustness_2020.py  (56번을 먼저 실행)
결과: poc/out/lag2020/granger_sensitivity.csv, down_runs.csv, event_study_excl_2022.csv,
      event_study_vs_middle.csv, granger_holm_pooled.csv
"""
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
lag = import_module('56_lag_analysis_2020')
g15 = lag.g15
OUT = lag.OUT
EXCL = pd.period_range('2022-06', '2023-03', freq='M')


def main():
    index = pd.read_csv(OUT/'monthly_index.csv', index_col='ym')
    index.index = pd.PeriodIndex(index.index, freq='M')
    price = lag.gu_prices()
    last = price.index.max()
    monthly = g15.monthly_series()

    # (a)
    window = pd.period_range(lag.START, '2025-12', freq='M')
    tests = []
    for name, col in lag.INDICES.items():
        data = monthly[['price_return', 'pooled_return']].reindex(window).copy()
        data['tone'] = index[col].reindex(window)
        for target in ('price_return', 'pooled_return'):
            table, _ = g15.granger(data, target, np.random.default_rng(42))
            tests.append(table.assign(index=name, window='2020-01~2025-12'))
    tests = pd.concat(tests, ignore_index=True)
    tests['direction'] = np.where(tests.source.eq('tone'), '뉴스→가격(주)', '가격→뉴스(참고)')
    tests.to_csv(OUT/'granger_sensitivity.csv', index=False)

    # (b)
    origins = pd.period_range(lag.START, last - 12, freq='M')
    runs = []
    for name, col in lag.INDICES.items():
        down = index[col].reindex(origins).lt(0)
        start = down & ~down.shift(1, fill_value=False)
        run_id = start.cumsum().where(down)
        for rid, g in run_id.dropna().groupby(run_id.dropna()):
            runs.append(dict(index=name, run=int(rid), start=str(g.index[0]), end=str(g.index[-1]), months=len(g)))
    pd.DataFrame(runs).to_csv(OUT/'down_runs.csv', index=False)

    # (c)
    keep = origins[~origins.isin(EXCL)]
    rows = []
    for name, col in lag.INDICES.items():
        tone = index[col].reindex(keep)
        for rule in ('sign', 'tertile'):
            up, down = lag.groups(tone, rule)
            for k in lag.KS:
                v = lag.cumulative(price, keep, k).change.to_numpy()
                est = lag.stats(v, up, down)
                idx = lag.spec.blocks(len(v), 12, np.random.default_rng(42))
                rep = lag.stats(v[idx], up[idx], down[idx])
                row = dict(index=name, rule=rule, k=k, months=len(v), up_n=int(up.sum()), down_n=int(down.sum()),
                           **{m: float(x) for m, x in est.items()})
                for m in ('diff', 'agree_balanced'):
                    row[f'{m}_lo'], row[f'{m}_hi'] = np.nanquantile(rep[m], [.025, .975])
                rows.append(row)
    pd.DataFrame(rows).to_csv(OUT/'event_study_excl_2022.csv', index=False)

    # (d) 어느 쪽 보도가 역행을 만드는가: 3분위에서 가운데 1/3을 기준으로 위·아래 1/3을 비교
    #     (부호 기준은 그룹 크기가 달라 전체 기준선과의 차이가 작은 그룹 쪽에 몰리므로 가운데 그룹과 직접 비교한다)
    mids = []
    for name, col in lag.INDICES.items():
        tone = index[col].reindex(origins)
        lo_q, hi_q = tone.quantile([1/3, 2/3])
        top, bottom = tone.ge(hi_q).to_numpy(), tone.le(lo_q).to_numpy()
        middle = (tone.gt(lo_q) & tone.lt(hi_q)).to_numpy()
        for k in lag.KS:
            v = lag.cumulative(price, origins, k).change.to_numpy()
            idx = lag.spec.blocks(len(v), 12, np.random.default_rng(42))

            def measure(vv, t, m, b):
                def avg(x, g):
                    c = g.sum(-1)
                    return np.where(c > 0, (x*g).sum(-1)/np.maximum(c, 1), np.nan)
                rise = (vv > 0).astype(float)
                return dict(top_minus_mid=avg(vv, t) - avg(vv, m), bottom_minus_mid=avg(vv, b) - avg(vv, m),
                            top_minus_mid_rise=avg(rise, t) - avg(rise, m), bottom_minus_mid_rise=avg(rise, b) - avg(rise, m),
                            top_mean=avg(vv, t), mid_mean=avg(vv, m), bottom_mean=avg(vv, b))
            est = measure(v, top, middle, bottom)
            rep = measure(v[idx], top[idx], middle[idx], bottom[idx])
            row = dict(index=name, k=k, top_n=int(top.sum()), mid_n=int(middle.sum()), bottom_n=int(bottom.sum()))
            for m, x in est.items():
                row[m] = float(x)
                row[m + '_lo'], row[m + '_hi'] = np.nanquantile(rep[m], [.025, .975])
            mids.append(row)
    mids = pd.DataFrame(mids)
    mids.to_csv(OUT/'event_study_vs_middle.csv', index=False)

    # (e) Holm 묶음을 넓혔을 때: 56번 granger_tests.csv의 검정을 뉴스→가격 36개, 양방향 72개 한 묶음으로 보정
    from statsmodels.stats.multitest import multipletests
    g = pd.read_csv(OUT/'granger_tests.csv')
    pooled = []
    for family, sub in [('news_to_price_36', g[g.source.eq('tone')]), ('all_72', g)]:
        sub = sub.copy()
        for col in ('hac_p', 'p'):
            sub[f'{col}_holm_wide'] = multipletests(sub[col], method='holm')[1]
        pooled.append(sub.assign(family=family)[['family', 'index', 'price_series', 'direction', 'lags', 'n', 'p', 'hac_p',
                                                 'p_holm', 'hac_p_holm', 'p_holm_wide', 'hac_p_holm_wide']])
    pooled = pd.concat(pooled, ignore_index=True)
    pooled.to_csv(OUT/'granger_holm_pooled.csv', index=False)
    print(pooled.sort_values('hac_p_holm_wide').groupby('family').head(4).round(3).to_string(index=False))
    cols = ['index', 'k', 'top_minus_mid', 'top_minus_mid_lo', 'top_minus_mid_hi', 'bottom_minus_mid', 'bottom_minus_mid_lo',
            'bottom_minus_mid_hi', 'top_minus_mid_rise', 'bottom_minus_mid_rise', 'bottom_minus_mid_rise_lo', 'bottom_minus_mid_rise_hi']
    print(mids[cols].round(2).to_string(index=False))

    pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_rows', 200)
    t = tests[tests.source.eq('tone')]
    print(t[['index', 'price_series', 'lags', 'n', 'p', 'hac_p', 'p_holm', 'hac_p_holm']].round(3).to_string(index=False))
    print(pd.DataFrame(runs).to_string(index=False))
    r = pd.DataFrame(rows)
    print(r[r.k.le(6)][['index', 'rule', 'k', 'up_n', 'down_n', 'up_mean', 'down_mean', 'diff', 'diff_lo', 'diff_hi',
                        'agree_down', 'agree_balanced', 'base_rise']].round(2).to_string(index=False))


if __name__ == '__main__':
    main()
