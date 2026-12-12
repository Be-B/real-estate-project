"""같은 동·단지·면적 짝 가격으로 다시 본 뉴스 사건연구를 2007-01 이후로 넓힌다 (65번의 2007 확장, 견고성 분석).

이 확장은 2020 결과를 본 뒤 정한 사후 분석이다. 지수·시차를 새로 고르지 않고 세 지수(tfidf, ax, rule)와 k=1~12를 모두 낸다.
65번의 함수를 그대로 부른다: cell_medians(), matched(), decomposition(), gu_return(), row_mean(), mstats(), verdict().
금리 신호(rate)는 다른 작업(80번대)이 맡으므로 여기서는 뉴스 신호만 다룬다.

[가격 지표] 65번과 같다.
  A  : 56번 구·월 ppm2 중위값(거래 5건 미만 결측)의 t→t+k 변동률.
  C  : 같은 (gu, dong, 단지명, area)가 t와 t+k에 모두 거래된 짝의 수익률, 구 안 중앙값(짝 5개 미만인 구·기준월은 결측).
  B  : A를 C가 있는 구·기준월 셀에만 남긴 것.  S(k) = A가 있고 C 짝이 5개 이상인 셀. B·C는 정확히 S(k)를 쓴다.
  D1, D2: B→C 사이 단계(65번 검토 반영 정의).  C_any: A 조건 없이 짝 5개 이상만으로 만든 C(진단).
  모두 같은 달의 구끼리 동일 가중 평균. 쓸 구가 하나도 없는 달은 그 지표·k에서 빠진다.
[신호] poc/out/lag2007/monthly_index.csv 의 tone_tfidf, tone_ax, tone_rule. > 0 상승 우세, < 0 하락 우세, 0·결측은 어느 그룹도 아님.
[세 창] full 2007-01~2025-09, past 2007-01~2019-12, main 2020-01~2025-09. main 창의 ax·rule 행이 기존
  poc/out/matched2020/event_study_by_price.csv 와 같은지 대조한다.
[구간·판정] 14번 blocks(n, 12, rng(42)) 월 블록 12, 4,000회. 균형 일치율 구간 하한 > 0.5 추종, 상한 < 0.5 역행, 그 밖 구분 불가,
  상승 또는 하락 우세 달(값이 있는 달)이 5개 미만이면 판단 불가.
[짝 표본(coverage)] k마다 구·기준월 셀의 짝 수를 기간(2007~2013, 2014~2019, 2020~2025)·연도별로 요약한다:
  셀 수, 짝 5개 이상 셀 비율, 짝 0개 셀 비율, 셀당 짝 수 중앙값·10% 분위, 달마다 쓴 구 수의 최소·중앙값.
실행: poc/.venv/bin/python -I poc/src/79_matched_event_study_2007.py  (75번을 먼저 실행)
결과: poc/out/matched2007/ event_study_by_price.csv, intervals_by_price.csv, price_contrasts.csv, monthly_response.csv,
      coverage_by_k.csv, pair_coverage_by_period.csv, pair_coverage_by_year.csv, age_mismatch_pairs.csv, replication_main_window.csv
"""
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
m65 = import_module('65_matched_event_study_2020')
lag, spec = m65.lag, m65.spec
OUT = ROOT/'out/matched2007'
REF = ROOT/'out/matched2020'
KS = m65.KS
MIN_EVENTS = m65.MIN_EVENTS
SIGNALS = {'tfidf': 'tone_tfidf', 'ax': 'tone_ax', 'rule': 'tone_rule'}
WINDOWS = {'full': ('2007-01', '2025-09'), 'past': ('2007-01', '2019-12'), 'main': ('2020-01', '2025-09')}
PERIODS = {'2007-2013': ('2007-01', '2013-12'), '2014-2019': ('2014-01', '2019-12'), '2020-2025': ('2020-01', '2025-09')}
PRICES = ('A', 'B', 'D1', 'D2', 'C', 'C_any')
CONTRASTS = (('C', 'B'), ('C', 'A'), ('B', 'A'), ('D1', 'B'), ('D2', 'D1'), ('C', 'D2'))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    price = lag.gu_prices()
    last = price.index.max()
    origins = pd.period_range('2007-01', last - 12, freq='M')
    assert str(origins[-1]) == '2025-09'
    gus = price.columns
    cells = m65.cell_medians()
    trades = m65.trades_keyed()
    idx = pd.read_csv(ROOT/'out/lag2007/monthly_index.csv', index_col='ym')
    idx.index = pd.PeriodIndex(idx.index, freq='M')
    tones = {name: idx[col].reindex(origins) for name, col in SIGNALS.items()}

    # --- 가격 지표(달마다 독립이므로 전체 기준월에서 한 번 만들고 창별로 잘라 쓴다)
    series, npairs_k, used_k, age_rows = {}, {}, {}, []
    for k in KS:
        A = m65.gu_return(price, origins, k)
        Cm, npairs = m65.matched(cells, origins, k, gus)
        S = A.notna() & Cm.notna()
        B, C = A.where(S), Cm.where(S)
        D1, D2, bmis = m65.decomposition(trades, cells, origins, k, gus)
        D1, D2 = D1.where(S), D2.where(S)
        assert D1.notna().equals(S) and D2.notna().equals(S)
        Sl = S.copy()
        Sl.index.name, Sl.columns.name = 'ym', 'gu'
        used_pairs = bmis.merge(Sl.stack().rename('s').reset_index(), on=['ym', 'gu'])
        used_pairs = used_pairs[used_pairs.s]
        for w, (a, b) in WINDOWS.items():
            u = used_pairs[(used_pairs.ym >= pd.Period(a, freq='M')) & (used_pairs.ym <= pd.Period(b, freq='M'))]
            age_rows.append(dict(window=w, k=k, used_pairs=len(u), age_range_disjoint_pairs=int(u.age_mismatch.sum())))
        frames = dict(A=A, B=B, D1=D1, D2=D2, C=C, C_any=Cm)
        for name, df in frames.items():
            series[(name, k)] = m65.row_mean(df)
        npairs_k[k], used_k[k] = npairs, {name: df.notna() for name, df in frames.items()}
        print(f'k={k} 가격 지표 완료', flush=True)
    pd.DataFrame(age_rows).to_csv(OUT/'age_mismatch_pairs.csv', index=False)

    # --- 짝 표본: 기간·연도별
    cov_p, cov_y = [], []
    def cover(label_col, label, sel, k):
        n = npairs_k[k].loc[sel].to_numpy()
        s = used_k[k]['C'].loc[sel].to_numpy()             # S(k): A도 있고 짝 5개 이상
        a = used_k[k]['A'].loc[sel].to_numpy()
        per_month = s.sum(1)
        return {label_col: label, 'k': k, 'months': int(sel.sum()), 'cells': int(n.size), 'pairs_total': int(n.sum()),
                'pairs_per_cell_median': float(np.median(n)), 'pairs_per_cell_p10': float(np.quantile(n, .1)),
                'pairs_per_cell_mean': float(n.mean()), 'share_cells_ge5_pairs': float((n >= 5).mean()),
                'share_cells_zero_pairs': float((n == 0).mean()), 'share_cells_used_S': float(s.mean()),
                'share_cells_A_valid': float(a.mean()), 'districts_per_month_min': int(per_month.min()),
                'districts_per_month_median': float(np.median(per_month)), 'months_without_any_district': int((per_month == 0).sum())}
    for k in KS:
        for p, (a, b) in PERIODS.items():
            sel = (origins >= pd.Period(a, freq='M')) & (origins <= pd.Period(b, freq='M'))
            cov_p.append(cover('period', p, sel, k))
        for y in sorted(set(origins.year)):
            cov_y.append(cover('year', y, origins.year == y, k))
    pd.DataFrame(cov_p).to_csv(OUT/'pair_coverage_by_period.csv', index=False)
    pd.DataFrame(cov_y).to_csv(OUT/'pair_coverage_by_year.csv', index=False)

    # --- 창별 사건연구
    rows, iv, con, coverage, mr = [], [], [], [], []
    months_all = pd.period_range('2007-01', last, freq='M')
    oneA = m65.gu_return(price, months_all, 1)
    oneC, _ = m65.matched(cells, months_all, 1, gus)
    one = {'A': pd.Series(m65.row_mean(oneA)[0], index=months_all), 'C': pd.Series(m65.row_mean(oneC)[0], index=months_all)}
    for w, (a, b) in WINDOWS.items():
        sel = np.asarray((origins >= pd.Period(a, freq='M')) & (origins <= pd.Period(b, freq='M')))
        org = origins[sel]
        n = len(org)
        for k in KS:
            for name in PRICES:
                v, nd = series[(name, k)]
                v, nd = v[sel], nd[sel]
                used = used_k[k][name].loc[sel]
                coverage.append(dict(window=w, price=name, k=k, possible_cells=int(used.size), used_cells=int(used.to_numpy().sum()),
                                     months_with_value=int(np.isfinite(v).sum()),
                                     min_districts=int(nd[np.isfinite(v)].min()) if np.isfinite(v).any() else 0, max_districts=int(nd.max()),
                                     pairs_in_used_cells=int(npairs_k[k].loc[sel].where(used).sum().sum()) if name in ('C', 'C_any') else np.nan))
        for sname, tone in tones.items():
            t = tone[sel]
            up, down = t.gt(0).to_numpy(), t.lt(0).to_numpy()
            reps_diff, est_diff = {}, {}
            for pname in PRICES:
                for k in KS:
                    v = series[(pname, k)][0][sel]
                    nd = series[(pname, k)][1][sel]
                    valid = np.isfinite(v)
                    nu, ndn = int((up & valid).sum()), int((down & valid).sum())
                    est = m65.mstats(v, up, down)
                    bidx = spec.blocks(n, 12, np.random.default_rng(42))
                    rep = m65.mstats(v[bidx], up[bidx], down[bidx])
                    reps_diff[(pname, k)], est_diff[(pname, k)] = rep['diff'], est['diff']
                    ok = nu >= MIN_EVENTS and ndn >= MIN_EVENTS
                    ci = {}
                    for m, x in est.items():
                        r = rep[m]
                        good = np.isfinite(r)
                        lo, hi = np.nanquantile(r, [.025, .975]) if good.any() else (np.nan, np.nan)
                        ci[m] = (lo, hi)
                        iv.append(dict(window=w, signal=sname, price=pname, k=k, metric=m, estimate=float(x), lo=lo, hi=hi,
                                       share_valid=float(good.mean())))
                    rows.append(dict(window=w, signal=sname, price=pname, k=k, months=int(valid.sum()), up_n=nu, down_n=ndn,
                                     min_districts=int(nd[valid].min()) if valid.any() else 0,
                                     **{m: float(x) for m, x in est.items()},
                                     diff_lo=ci['diff'][0], diff_hi=ci['diff'][1],
                                     balanced_lo=ci['agree_balanced'][0], balanced_hi=ci['agree_balanced'][1],
                                     verdict=m65.verdict(*ci['agree_balanced'], ok)))
            for x, y in CONTRASTS:
                for k in KS:
                    d = reps_diff[(x, k)] - reps_diff[(y, k)]
                    good = np.isfinite(d)
                    lo, hi = np.nanquantile(d, [.025, .975]) if good.any() else (np.nan, np.nan)
                    con.append(dict(window=w, signal=sname, contrast=f'{x}-{y}', k=k, estimate=est_diff[(x, k)] - est_diff[(y, k)],
                                    lo=lo, hi=hi, share_valid=float(good.mean())))
            # 한 달치 반응 (65번과 같은 정의)
            s = t.to_numpy(dtype=float)
            for pname, r1 in one.items():
                for k in KS:
                    yv = r1.reindex(org + k - 1).to_numpy()
                    ok = np.isfinite(s) & np.isfinite(yv)
                    r = np.corrcoef(s[ok], yv[ok])[0, 1]
                    bidx = spec.blocks(n, 12, np.random.default_rng(42))
                    reps = []
                    with np.errstate(all='ignore'):
                        for i in bidx:
                            mm = ok[i]
                            reps.append(np.corrcoef(s[i][mm], yv[i][mm])[0, 1] if mm.sum() > 2 else np.nan)
                    reps = np.array(reps)
                    lo, hi = np.nanquantile(reps, [.025, .975])
                    mr.append(dict(window=w, signal=sname, price=pname, k=k, months=int(ok.sum()), corr=r, lo=lo, hi=hi,
                                   share_valid=float(np.isfinite(reps).mean()),
                                   reading='신호 방향' if lo > 0 else '반대 방향' if hi < 0 else '구분 불가'))
        print(f'{w}: 기준월 {org[0]}~{org[-1]} ({n}개월) 완료', flush=True)
    rows, iv = pd.DataFrame(rows), pd.DataFrame(iv)
    rows.to_csv(OUT/'event_study_by_price.csv', index=False)
    iv.to_csv(OUT/'intervals_by_price.csv', index=False)
    pd.DataFrame(con).to_csv(OUT/'price_contrasts.csv', index=False)
    pd.DataFrame(coverage).to_csv(OUT/'coverage_by_k.csv', index=False)
    pd.DataFrame(mr).to_csv(OUT/'monthly_response.csv', index=False)

    # --- main 창의 ax·rule 행이 65번 결과와 같은가
    rep = []
    def compare(label, mine, ref, keys):
        m = mine.merge(ref, on=keys, suffixes=('', '_ref'), validate='one_to_one')
        num = [c for c in ref.columns if c not in keys and pd.api.types.is_numeric_dtype(ref[c]) and c in mine.columns]
        text = [c for c in ref.columns if c not in keys and c not in num and c in mine.columns]
        d = {c: float(np.nan_to_num((m[c] - m[c + '_ref']).abs().max())) for c in num}
        nan_mis = int(sum((m[c].isna() != m[c + '_ref'].isna()).sum() for c in num))
        txt_mis = int(sum((m[c].astype(str) != m[c + '_ref'].astype(str)).sum() for c in text))
        rep.append(dict(check=label, rows_mine=len(mine), rows_ref=len(ref), rows_matched=len(m), max_abs_diff=max(d.values()),
                        worst_column=max(d, key=d.get), missing_mismatch=nan_mis, text_mismatch=txt_mis,
                        match=bool(len(m) == len(ref) == len(mine) and max(d.values()) < 1e-9 and nan_mis == 0 and txt_mis == 0)))
    news = lambda df: df[df.signal.isin(['ax', 'rule'])]
    main_w = lambda df: df[df.window == 'main'].drop(columns='window')
    compare('event_study_by_price', news(main_w(rows)), news(pd.read_csv(REF/'event_study_by_price.csv')), ['signal', 'price', 'k'])
    compare('intervals_by_price', news(main_w(iv)), news(pd.read_csv(REF/'intervals_by_price.csv')), ['signal', 'price', 'k', 'metric'])
    compare('price_contrasts', news(main_w(pd.DataFrame(con))), news(pd.read_csv(REF/'price_contrasts.csv')), ['signal', 'contrast', 'k'])
    compare('monthly_response', news(main_w(pd.DataFrame(mr))), news(pd.read_csv(REF/'monthly_response.csv')), ['signal', 'price', 'k'])
    compare('coverage_by_k', main_w(pd.DataFrame(coverage)), pd.read_csv(REF/'coverage_by_k.csv'), ['price', 'k'])
    rep = pd.DataFrame(rep)
    rep.to_csv(OUT/'replication_main_window.csv', index=False)

    pd.set_option('display.width', 300, 'display.max_columns', 60, 'display.max_rows', 700)
    print(rep.to_string(index=False))
    print(pd.DataFrame(cov_p).round(3).to_string(index=False))
    show = rows[rows.price.isin(['A', 'B', 'C'])][['window', 'signal', 'price', 'k', 'months', 'up_n', 'down_n', 'up_mean', 'down_mean', 'diff',
                                                    'diff_lo', 'diff_hi', 'agree_balanced', 'balanced_lo', 'balanced_hi', 'verdict']]
    print(show.round(3).to_string(index=False))


if __name__ == '__main__':
    main()
