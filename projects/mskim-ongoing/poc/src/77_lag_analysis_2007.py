"""뉴스 기준 시차 분석을 2007-01 이후로 넓혀 다시 돌린다 (56·57·58번의 2007 확장, 견고성 분석).

이 확장은 2020 결과를 본 뒤 정한 사후 분석이다. 본문 분석(2020-01 이후)을 바꾸지 않는다.
지수·시차를 새로 고르지 않는다: 세 지수(tfidf, ax, rule)와 12개 시차(k=1~12)를 모두 같은 방식으로 낸다.
2020 분석에서 사전에 정한 지수는 tfidf였고, ax와 4개월은 결과를 본 뒤 고른 것이다.

56번의 함수를 그대로 부른다: gu_prices()(구·월 ppm2 중위값, 거래 5건 미만 결측), cumulative(), groups(), stats(), event_study().
부트스트랩은 14번 blocks(월 블록 6·12·24, 4,000회, 시드 42). 판정은 58·65번과 같다: 부호 기준 균형 일치율의 블록 12 구간
하한 > 0.5 → 추종, 상한 < 0.5 → 역행, 그 밖 구분 불가. 상승 우세 또는 하락 우세 달이 5개 미만이면 판단 불가.

[세 창] 기준월(뉴스 달) 기준
  full : 2007-01 ~ 2025-09 (가격 끝달 2026-09 − 12)
  past : 2007-01 ~ 2019-12
  main : 2020-01 ~ 2025-09  — 기존 poc/out/lag2020/ 결과와 같은지 대조한다(replication_main_window.csv)
  3분위 경계는 창마다 그 창의 달로 다시 정한다.
[선행 상관] 56번과 같은 정의. 기준월 t가 창 안에 있고 t+k ≤ 가격 끝달인 쌍만 쓴다(past 창은 t ≤ 2019-12).
[그레인저·ADF] 15번 granger()(시차 1~6, HAC, 가격 계열마다 양방향 12개 Holm). 달 범위: full 2007-01~2026-09, past 2007-01~2019-12,
  main 2020-01~2026-09. 가격 계열은 15번 monthly_series()와 같은 식을 2007-01부터 다시 계산한다(15번은 2014-01부터라서).
  2014년 이후가 15번 값과 같은지 검사한다.
[견고성: 57번과 같은 항목]
  (a) 2026년(교차 적합 예측 달)을 뺀 그레인저: full → 2007-01~2025-12, main → 2020-01~2025-12.
  (b) 부호 기준 하락 우세 달의 연속 구간(창마다).
  (c) 2022-06~2023-03 기준월을 뺀 사건연구(full·main 창).
  (d) 3분위 가운데 1/3 대비 위·아래 1/3(창마다).
  (e) 그레인저 p를 넓은 묶음(뉴스→가격 36개, 양방향 72개)으로 Holm 보정(창마다).
  덧붙여 (f) 사건연구 판정 12개 시차 × 3개 지수 = 36개를 한 묶음으로 본 다중비교 민감도: 균형 일치율의 Bonferroni 백분위 구간
  (0.069%/99.931% = 5%/36/2, 블록 12)과 그 판정. 4,000회 재추출이라 꼬리 분위는 거칠다(꼬리당 약 3회). 주 판정은 바꾸지 않는다.
실행: poc/.venv/bin/python -I poc/src/77_lag_analysis_2007.py  (75번을 먼저 실행)
결과: poc/out/lag2007/ event_study.csv, event_study_intervals.csv, event_months.csv, verdicts.csv, lead_correlations.csv,
      granger_tests.csv, granger_coefficients.csv, granger_news_signs.csv, stationarity.csv, granger_sensitivity.csv, down_runs.csv,
      event_study_excl_2022.csv, event_study_vs_middle.csv, granger_holm_pooled.csv, replication_main_window.csv, price_series_check.csv
"""
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from statsmodels.tsa.stattools import adfuller

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
lag = import_module('56_lag_analysis_2020')
spec, g15 = lag.spec, lag.g15
OUT = ROOT/'out/lag2007'
REF = ROOT/'out/lag2020'
INDICES = lag.INDICES
KS = lag.KS
MIN_EVENTS = 5
WINDOWS = {'full': ('2007-01', None), 'past': ('2007-01', '2019-12'), 'main': ('2020-01', None)}
EXCL = pd.period_range('2022-06', '2023-03', freq='M')
BONF = 0.05/36/2


def monthly_series(start='2007-01'):
    """15번 monthly_series()의 가격 계열(price_return, pooled_return)을 start부터 같은 식으로."""
    sales = pd.read_parquet(ROOT/'data/proc/trades_clean.parquet', columns=['ym', 'gu', 'ppm2'])
    sales['ym'] = pd.PeriodIndex(sales.ym, freq='M')
    months = pd.period_range(start, sales.ym.max(), freq='M')
    by_gu = sales.groupby(['ym', 'gu']).ppm2.agg(['median', 'count'])
    price = by_gu['median'].where(by_gu['count'] >= 5).unstack().reindex(pd.period_range(months.min() - 1, months.max(), freq='M'))
    returns = 100*price.pct_change(fill_method=None)
    data = pd.DataFrame(index=months)
    data['districts'] = returns.count(axis=1)
    data['price_return'] = returns.mean(axis=1)
    pooled = sales.groupby('ym').ppm2.median().reindex(price.index)
    data['pooled_return'] = 100*pooled.pct_change(fill_method=None)
    assert data.index.is_unique and data.districts.between(1, 25).all()
    return data.rename_axis('ym')


def origins_of(window, last, k=12):
    start, end = WINDOWS[window]
    stop = last - k if end is None else min(pd.Period(end, freq='M'), last - k)
    return pd.period_range(start, stop, freq='M')


def verdict(lo, hi, ok):
    if not ok or not np.isfinite(lo):
        return '판단 불가'
    return '추종' if lo > .5 else '역행' if hi < .5 else '구분 불가'


def lead_correlations(index, monthly, price, window, last):
    rows = []
    for name, col in INDICES.items():
        tone = index[col]
        for k in range(0, 13):
            org = origins_of(window, last, k)
            x_all = tone.reindex(org).to_numpy()
            for target in ('price_return', 'pooled_return'):
                y_all = monthly[target].reindex(org + k).to_numpy()
                ok = np.isfinite(x_all) & np.isfinite(y_all)
                x, y = x_all[ok], y_all[ok]
                idx = spec.blocks(len(x), 12, np.random.default_rng(42))
                reps = [np.corrcoef(x[i], y[i])[0, 1] for i in idx]
                lo, hi = np.nanquantile(reps, [.025, .975])
                rows.append(dict(window=window, index=name, measure=f'monthly_{target}', news_lead_months=k, n=len(x),
                                 correlation=np.corrcoef(x, y)[0, 1], lo=lo, hi=hi))
            if k >= 1:
                y_all = lag.cumulative(price, org, k).change.to_numpy()
                ok = np.isfinite(x_all) & np.isfinite(y_all)
                x, y = x_all[ok], y_all[ok]
                idx = spec.blocks(len(x), 12, np.random.default_rng(42))
                reps = [np.corrcoef(x[i], y[i])[0, 1] for i in idx]
                lo, hi = np.nanquantile(reps, [.025, .975])
                rows.append(dict(window=window, index=name, measure='cumulative_change', news_lead_months=k, n=len(x),
                                 correlation=np.corrcoef(x, y)[0, 1], lo=lo, hi=hi))
    return pd.DataFrame(rows)


def granger_block(index, monthly, months, label, signs_too=True):
    tests, coefs, diag, signs = [], [], [], []
    for name, col in INDICES.items():
        data = monthly[['price_return', 'pooled_return']].reindex(months).copy()
        data['tone'] = index[col].reindex(months)
        for column in ('tone', 'price_return', 'pooled_return'):
            x = data[column]
            segment = max((s for _, s in x.dropna().groupby(x.isna().cumsum())), key=len)
            stat, p, lags, *_ = adfuller(segment, regression='c', autolag='AIC')
            diag.append(dict(window=label, index=name, series=column, start=str(segment.index[0]), end=str(segment.index[-1]),
                             months=len(segment), adf=stat, p=p, lags=lags))
        rng = np.random.default_rng(42)
        for target in ('price_return', 'pooled_return'):
            table, est = g15.granger(data, target, rng)
            tests.append(table.assign(index=name, window=label))
            coefs.extend(dict(window=label, index=name, **e) for e in est)
            if not signs_too:
                continue
            z = data[[target, 'tone']].rename(columns={target: 'price'})
            z = (z - z.mean())/z.std()
            for order in range(1, g15.MAX_LAG + 1):
                d = pd.DataFrame({'y': z.price, 'const': 1.0})
                for c in ('price', 'tone'):
                    for i in range(1, order + 1):
                        d[f'{c}_{i}'] = z[c].shift(i)
                d = d.dropna()
                fit = sm.OLS(d.y, d.drop(columns='y')).fit()
                signs.append(dict(window=label, index=name, price_series=target, lags=order, n=len(d),
                                  news_beta_sum=sum(fit.params[f'tone_{i}'] for i in range(1, order + 1)),
                                  news_beta_lag1=fit.params['tone_1']))
    tests = pd.concat(tests, ignore_index=True)
    tests['direction'] = np.where(tests.source.eq('tone'), '뉴스→가격(주)', '가격→뉴스(참고)')
    return tests, pd.DataFrame(coefs), pd.DataFrame(diag), pd.DataFrame(signs)


def excl_2022(index, price, origins, window):
    keep = origins[~origins.isin(EXCL)]
    rows = []
    for name, col in INDICES.items():
        tone = index[col].reindex(keep)
        for rule in ('sign', 'tertile'):
            up, down = lag.groups(tone, rule)
            for k in KS:
                v = lag.cumulative(price, keep, k).change.to_numpy()
                est = lag.stats(v, up, down)
                idx = spec.blocks(len(v), 12, np.random.default_rng(42))
                rep = lag.stats(v[idx], up[idx], down[idx])
                row = dict(window=window, index=name, rule=rule, k=k, months=len(v), up_n=int(up.sum()), down_n=int(down.sum()),
                           **{m: float(x) for m, x in est.items()})
                for m in ('diff', 'agree_balanced'):
                    row[f'{m}_lo'], row[f'{m}_hi'] = np.nanquantile(rep[m], [.025, .975])
                rows.append(row)
    return rows


def vs_middle(index, price, origins, window):
    mids = []
    for name, col in INDICES.items():
        tone = index[col].reindex(origins)
        lo_q, hi_q = tone.quantile([1/3, 2/3])
        top, bottom = tone.ge(hi_q).to_numpy(), tone.le(lo_q).to_numpy()
        middle = (tone.gt(lo_q) & tone.lt(hi_q)).to_numpy()
        for k in KS:
            v = lag.cumulative(price, origins, k).change.to_numpy()
            idx = spec.blocks(len(v), 12, np.random.default_rng(42))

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
            row = dict(window=window, index=name, k=k, top_n=int(top.sum()), mid_n=int(middle.sum()), bottom_n=int(bottom.sum()))
            for m, x in est.items():
                row[m] = float(x)
                row[m + '_lo'], row[m + '_hi'] = np.nanquantile(rep[m], [.025, .975])
            mids.append(row)
    return mids


def compare(mine, ref, keys, label):
    """main 창 결과가 기존 lag2020 결과와 같은지: 키로 맞춘 뒤 숫자 열의 최대 절대차."""
    m = mine.merge(ref, on=keys, suffixes=('', '_ref'), validate='one_to_one')
    num = [c for c in ref.columns if c not in keys and pd.api.types.is_numeric_dtype(ref[c]) and c in mine.columns]
    diffs = {c: float((m[c] - m[c + '_ref']).abs().max()) for c in num}
    diffs = {c: (0.0 if np.isnan(x) else x) for c, x in diffs.items()}     # 양쪽 모두 결측인 열
    nan_mismatch = int(sum((m[c].isna() != m[c + '_ref'].isna()).sum() for c in num))
    text = [c for c in ref.columns if c not in keys and c not in num and c in mine.columns]
    text_mismatch = int(sum((m[c].astype(str) != m[c + '_ref'].astype(str)).sum() for c in text))
    worst = max(diffs, key=diffs.get) if diffs else ''
    mad = max(diffs.values()) if diffs else np.nan
    return dict(check=label, rows_mine=len(mine), rows_ref=len(ref), rows_matched=len(m), max_abs_diff=mad, worst_column=worst,
                missing_mismatch=nan_mismatch, text_mismatch=text_mismatch,
                match=bool(len(m) == len(ref) == len(mine) and mad < 1e-9 and nan_mismatch == 0 and text_mismatch == 0))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    index = pd.read_csv(OUT/'monthly_index.csv', index_col='ym')
    index.index = pd.PeriodIndex(index.index, freq='M')
    price = lag.gu_prices()
    last = price.index.max()
    monthly = monthly_series('2007-01')

    # 가격 계열 검사: 2014년 이후가 15번과 같은가
    old = g15.monthly_series()
    pc = []
    for col in ('price_return', 'pooled_return'):
        d = (monthly[col].reindex(old.index) - old[col]).abs()
        pc.append(dict(series=col, months=len(old), max_abs_diff=float(d.max()), match=bool(d.max() < 1e-12)))
    pd.DataFrame(pc).to_csv(OUT/'price_series_check.csv', index=False)
    print(pd.DataFrame(pc).to_string(index=False), flush=True)

    es, iv, em, corr, verdicts = [], [], [], [], []
    g_tests, g_coefs, g_diag, g_signs, g_sens, runs, excl, mids, holm = [], [], [], [], [], [], [], [], []
    for window in WINDOWS:
        origins = origins_of(window, last)
        rows, intervals, months = lag.event_study(index, price, origins)
        es.append(rows.assign(window=window))
        iv.append(intervals.assign(window=window))
        em.append(months.assign(window=window))
        # 판정표 (58번과 같은 규칙, 세 지수 모두, 부호 기준이 주·3분위는 민감도)
        wide = intervals[intervals.block == 12].pivot(index=['index', 'rule', 'k'], columns='metric', values=['lo', 'hi', 'share_valid'])
        wide.columns = [f'{m}_{s}' for s, m in wide.columns]
        v = rows.set_index(['index', 'rule', 'k']).join(wide).reset_index()
        ok = (v.up_n >= MIN_EVENTS) & (v.down_n >= MIN_EVENTS)
        v['verdict'] = [verdict(lo, hi, g) for g, lo, hi in zip(ok, v.agree_balanced_lo, v.agree_balanced_hi)]
        # (f) 36개 한 묶음 Bonferroni 구간 (부호 기준, 블록 12)
        blo, bhi = {}, {}
        for name, col in INDICES.items():
            tone = index[col].reindex(origins)
            up, down = lag.groups(tone, 'sign')
            for k in KS:
                ch = lag.cumulative(price, origins, k).change.to_numpy()
                idx = spec.blocks(len(ch), 12, np.random.default_rng(42))
                rep = lag.stats(ch[idx], up[idx], down[idx])['agree_balanced']
                blo[(name, 'sign', k)], bhi[(name, 'sign', k)] = np.nanquantile(rep, [BONF, 1 - BONF])
        key = list(zip(v['index'], v.rule, v.k))
        v['agree_balanced_lo_bonf36'] = [blo.get(x, np.nan) for x in key]
        v['agree_balanced_hi_bonf36'] = [bhi.get(x, np.nan) for x in key]
        v['verdict_bonf36'] = [verdict(lo, hi, g) if r == 'sign' else '' for g, lo, hi, r in
                               zip(ok, v.agree_balanced_lo_bonf36, v.agree_balanced_hi_bonf36, v.rule)]
        v.insert(0, 'origin_end', str(origins[-1]))
        v.insert(0, 'origin_start', str(origins[0]))
        v.insert(0, 'window', window)
        verdicts.append(v)

        corr.append(lead_correlations(index, monthly, price, window, last))
        start, end = WINDOWS[window]
        months_g = pd.period_range(start, last if end is None else end, freq='M')
        t, c, d, s = granger_block(index, monthly, months_g, window)
        g_tests.append(t); g_coefs.append(c); g_diag.append(d); g_signs.append(s)
        # (e) 넓은 Holm 묶음
        for family, sub in [('news_to_price_36', t[t.source.eq('tone')]), ('all_72', t)]:
            sub = sub.copy()
            for col in ('hac_p', 'p'):
                sub[f'{col}_holm_wide'] = multipletests(sub[col], method='holm')[1]
            holm.append(sub.assign(family=family)[['window', 'family', 'index', 'price_series', 'direction', 'lags', 'n', 'p', 'hac_p',
                                                   'p_holm', 'hac_p_holm', 'p_holm_wide', 'hac_p_holm_wide']])
        # (a) 2026년을 뺀 그레인저
        if end is None:
            m26 = pd.period_range(start, '2025-12', freq='M')
            t2, _, _, _ = granger_block(index, monthly, m26, window, signs_too=False)
            g_sens.append(t2.assign(months=f'{start}~2025-12'))
        # (b) 하락 우세 달의 연속 구간
        for name, col in INDICES.items():
            down = index[col].reindex(origins).lt(0)
            first = down & ~down.shift(1, fill_value=False)
            run_id = first.cumsum().where(down)
            for rid, g in run_id.dropna().groupby(run_id.dropna()):
                runs.append(dict(window=window, index=name, run=int(rid), start=str(g.index[0]), end=str(g.index[-1]), months=len(g)))
        # (c) 2022-06~2023-03 제외
        if end is None:
            excl += excl_2022(index, price, origins, window)
        # (d) 가운데 1/3 대비
        mids += vs_middle(index, price, origins, window)
        print(f'{window}: 기준월 {origins[0]}~{origins[-1]} ({len(origins)}개월) 완료', flush=True)

    es, iv, em, corr, verdicts = (pd.concat(x, ignore_index=True) for x in (es, iv, em, corr, verdicts))
    g_tests, g_coefs, g_diag, g_signs, g_sens, holm = (pd.concat(x, ignore_index=True) for x in (g_tests, g_coefs, g_diag, g_signs, g_sens, holm))
    runs, excl, mids = pd.DataFrame(runs), pd.DataFrame(excl), pd.DataFrame(mids)
    es.to_csv(OUT/'event_study.csv', index=False)
    iv.to_csv(OUT/'event_study_intervals.csv', index=False)
    em.to_csv(OUT/'event_months.csv', index=False)
    cols = ['window', 'origin_start', 'origin_end', 'index', 'rule', 'k', 'months', 'tone_missing', 'up_n', 'down_n', 'up_mean', 'down_mean',
            'diff', 'diff_lo', 'diff_hi', 'agree_up', 'agree_down', 'agree_balanced', 'agree_balanced_lo', 'agree_balanced_hi',
            'agree_balanced_share_valid', 'base_rise', 'verdict', 'agree_balanced_lo_bonf36', 'agree_balanced_hi_bonf36', 'verdict_bonf36']
    verdicts[cols].to_csv(OUT/'verdicts.csv', index=False)
    corr.to_csv(OUT/'lead_correlations.csv', index=False)
    g_tests.to_csv(OUT/'granger_tests.csv', index=False)
    g_coefs.to_csv(OUT/'granger_coefficients.csv', index=False)
    g_diag.to_csv(OUT/'stationarity.csv', index=False)
    g_signs.to_csv(OUT/'granger_news_signs.csv', index=False)
    g_sens.to_csv(OUT/'granger_sensitivity.csv', index=False)
    holm.to_csv(OUT/'granger_holm_pooled.csv', index=False)
    runs.to_csv(OUT/'down_runs.csv', index=False)
    excl.to_csv(OUT/'event_study_excl_2022.csv', index=False)
    mids.to_csv(OUT/'event_study_vs_middle.csv', index=False)

    # main 창이 기존 lag2020 결과와 같은가
    w = lambda df: df[df.window == 'main'].drop(columns='window')
    rep = [compare(w(es), pd.read_csv(REF/'event_study.csv'), ['index', 'rule', 'k'], 'event_study'),
           compare(w(iv), pd.read_csv(REF/'event_study_intervals.csv'), ['index', 'rule', 'k', 'block', 'metric'], 'event_study_intervals'),
           compare(w(corr), pd.read_csv(REF/'lead_correlations.csv'), ['index', 'measure', 'news_lead_months'], 'lead_correlations'),
           compare(w(g_tests), pd.read_csv(REF/'granger_tests.csv'), ['index', 'price_series', 'source', 'target', 'lags'], 'granger_tests'),
           compare(w(g_sens).drop(columns='months'), pd.read_csv(REF/'granger_sensitivity.csv').drop(columns='window'),
                   ['index', 'price_series', 'source', 'target', 'lags'], 'granger_sensitivity_excl_2026'),
           compare(w(runs), pd.read_csv(REF/'down_runs.csv'), ['index', 'run'], 'down_runs'),
           compare(w(excl), pd.read_csv(REF/'event_study_excl_2022.csv'), ['index', 'rule', 'k'], 'event_study_excl_2022'),
           compare(w(mids), pd.read_csv(REF/'event_study_vs_middle.csv'), ['index', 'k'], 'event_study_vs_middle')]
    ref58 = pd.read_csv(ROOT/'out/policy_rate2020/news_ax_primary.csv')
    ref58 = ref58[ref58.section == 'event_study'][['k', 'verdict_k']]
    mine58 = verdicts[(verdicts.window == 'main') & (verdicts['index'] == 'ax') & (verdicts.rule == 'sign')][['k', 'verdict']]
    j = mine58.merge(ref58, on='k')
    rep.append(dict(check='ax_sign_verdicts_vs_58', rows_mine=len(mine58), rows_ref=len(ref58), rows_matched=len(j),
                    max_abs_diff=float((j.verdict != j.verdict_k).sum()), worst_column='verdict', match=bool((j.verdict == j.verdict_k).all())))
    rep = pd.DataFrame(rep)
    rep.to_csv(OUT/'replication_main_window.csv', index=False)

    pd.set_option('display.width', 300, 'display.max_columns', 60, 'display.max_rows', 500)
    print(rep.to_string(index=False))
    show = verdicts[verdicts.rule == 'sign'][['window', 'index', 'k', 'up_n', 'down_n', 'up_mean', 'down_mean', 'diff', 'diff_lo', 'diff_hi',
                                               'agree_balanced', 'agree_balanced_lo', 'agree_balanced_hi', 'verdict', 'verdict_bonf36']]
    print(show.round(3).to_string(index=False))
    print(runs.groupby(['window', 'index']).agg(runs=('run', 'size'), down_months=('months', 'sum'), longest=('months', 'max')).to_string())
    t = g_tests[g_tests.source.eq('tone')]
    print(t[['window', 'index', 'price_series', 'lags', 'n', 'p', 'hac_p', 'p_holm', 'hac_p_holm']].round(3).to_string(index=False))


if __name__ == '__main__':
    main()
