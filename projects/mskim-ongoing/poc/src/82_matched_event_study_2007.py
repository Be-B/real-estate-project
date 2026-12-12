"""같은 단지·면적 짝 가격으로 본 금리·정책 사건연구 (2007-01 이후; 65번의 확장). 정의는 실행 전에 여기 고정한다.

[성격] 2020 결과를 본 뒤 정한 사후 확장(견고성). 65번의 가격 지표·통계·구간·판정을 그대로 import해서 쓰고 창과 신호만 넓힌다.
[창] 2007-01~2025-09(225), 2007-01~2019-12(156), 2020-01~2025-09(69; 65번 재현용). k=1~12 전부.
[신호] rate: policy_rate2007/rate_events.csv (U=인하, D=인상).
       policy_hybrid: policy_event_months.csv hybrid 열(U=완화, D=강화; 2007~2019 규칙 분류·검토 안 됨, 2020~ 검토 후). 혼재 달은 어느 그룹도 아님.
       policy_orig: 같은 파일 orig 열(전 기간 규칙 분류; 민감도).
[가격 지표] 65번 정의 그대로.
       A 구·월 중위가 변동률(56번). C 같은 (구, 동, 단지명, 면적) 짝 수익률의 구 안 중앙값(짝 5개 이상). B = A를 C와 같은 구·기준월 셀 S(k)에만 남긴 것.
       C_any = A 조건 없이 짝 5개 이상. D1·D2 = 65번 분해 단계(CSV에만 남긴다).
       가격 계열은 225개 기준월 전체에서 한 번 만들고 창별로 잘라 쓴다(기준월별 값은 다른 기준월과 독립이라 65번과 같다).
[지표·구간·판정] 65번 mstats()·verdict(). 블록 12(14번 blocks, 4000회, 시드 42)는 창마다 그 창의 달 배열을 다시 뽑는다.
       균형 일치율 구간 하한 > 0.5 추종, 상한 < 0.5 역행, 그 밖 구분 불가. U 또는 D 사건(값이 있는 달) 5건 미만이면 판단 불가.
[지표 간 대비] 같은 블록으로 함께 재추출한 diff 차이 C−B, C−A, B−A.
[한 달치 반응] 65번과 같다: 신호 s_t와 한 달치 변화 r(t+k−1→t+k)의 상관. rate는 인하 +1/인상 −1/그 밖 0, 정책은 완화 +1/강화 −1/그 밖 0(혼재 달은 결측).
[보조, 새 계산] 정책 강화 달 대 무신호 달, 완화 달 대 무신호 달의 diff를 가격 C로도 낸다(81번의 main 표본과 같은 그룹, 값이 있는 달만 압축해 블록 12).
       64번에는 없던 조합이다. 판정 문구는 81번과 같다(사건 5개 미만 판단 불가).
[짝 수] 구·기준월·k별 짝 수를 모두 저장하고, 창별·연도별로 요약한다(과거 구간 표본 수 보고용).
실행: poc/.venv/bin/python -I poc/src/82_matched_event_study_2007.py   (80번을 먼저 실행)
결과: poc/out/policy_rate2007/ matched_event_study.csv, matched_intervals.csv, matched_coverage.csv, matched_contrasts.csv,
      matched_rate_balanced_diagnostics.csv, matched_monthly_response.csv, matched_monthly_response_groups.csv, matched_policy_vs_none.csv,
      matched_pairs_by_gu_month.csv, matched_pairs_by_window.csv, matched_pairs_by_year.csv, matched_age_mismatch.csv
"""
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
spec = import_module('14_gu24')
lag = import_module('56_lag_analysis_2020')
p64 = import_module('64_policy_tight_vs_none')
p65 = import_module('65_matched_event_study_2020')
p80 = import_module('80_policy_rate_events_2007')
p81 = import_module('81_policy_vs_none_2007')
OUT = ROOT/'out/policy_rate2007'
KS = range(1, 13)
MIN_EVENTS = 5
PRICES = ('A', 'B', 'D1', 'D2', 'C', 'C_any')


def signals(origins):
    rate = pd.read_csv(OUT/'rate_events.csv')
    rs = pd.Series(rate.signal.to_numpy(), index=pd.PeriodIndex(rate.ym, freq='M')).reindex(origins)
    pm = pd.read_csv(OUT/'policy_event_months.csv')
    pm.index = pd.PeriodIndex(pm.ym, freq='M')
    out = {'rate': rs}
    for v in ('hybrid', 'orig'):
        out[f'policy_{v}'] = pm[v].reindex(origins)
    res = {}
    for name, s in out.items():
        num = np.where(s.eq('U'), 1.0, np.where(s.eq('D'), -1.0, np.where(s.eq('mixed'), np.nan, 0.0)))
        res[name] = (s.eq('U').to_numpy(), s.eq('D').to_numpy(), num, s)
    return res


def main():
    price = lag.gu_prices()
    wins = p80.windows(price.index.max() - 12)
    origins = wins['2007-2025']
    pos = {w: origins.get_indexer(o) for w, o in wins.items()}
    assert all((p >= 0).all() for p in pos.values())
    gus = price.columns
    cells = p65.cell_medians()
    trades = p65.trades_keyed()
    sig = signals(origins)

    series, cover, pair_long, age_rows = {}, [], [], []
    for k in KS:
        A = p65.gu_return(price, origins, k)
        Cm, npairs = p65.matched(cells, origins, k, gus)
        S = A.notna() & Cm.notna()
        B, C = A.where(S), Cm.where(S)
        D1, D2, bmis = p65.decomposition(trades, cells, origins, k, gus)
        D1, D2 = D1.where(S), D2.where(S)
        assert D1.notna().equals(S) and D2.notna().equals(S)
        Sl = S.copy()
        Sl.index.name, Sl.columns.name = 'ym', 'gu'
        up = bmis.merge(Sl.stack().rename('s').reset_index(), on=['ym', 'gu'])
        up = up[up.s]
        frames = {'A': A, 'B': B, 'D1': D1, 'D2': D2, 'C': C, 'C_any': Cm}
        for name, df in frames.items():
            series[(name, k)] = p65.row_mean(df)
        long = npairs.copy()
        long.index.name, long.columns.name = 'ym', 'gu'
        long = long.stack().rename('pairs').reset_index()
        long['k'] = k
        assert len(long) == A.size and (long.ym.to_numpy() == np.repeat(origins.to_numpy(), len(gus))).all()
        long['a_available'] = A.notna().to_numpy().ravel(order='C')
        long['used'] = S.to_numpy().ravel(order='C')
        long['pairs'] = long.pairs.astype(int)
        pair_long.append(long)
        for w, ix in pos.items():
            wo = wins[w]
            age_w = up[up.ym.isin(wo)]
            age_rows.append(dict(window=w, k=k, used_pairs=len(age_w), age_range_disjoint_pairs=int(age_w.age_mismatch.sum())))
            for name, df in frames.items():
                d = df.iloc[ix]
                v, nd = p65.row_mean(d)
                used = d.notna()
                np_w = npairs.iloc[ix]
                cover.append(dict(window=w, price=name, k=k, possible_cells=int(d.size), used_cells=int(used.to_numpy().sum()),
                                  months=len(ix), months_with_value=int(np.isfinite(v).sum()),
                                  min_districts=int(nd[np.isfinite(v)].min()) if np.isfinite(v).any() else 0, max_districts=int(nd.max()),
                                  pairs_in_used_cells=int(np_w.where(used).sum().sum()) if name in ('C', 'C_any') else np.nan))
    pd.DataFrame(cover).to_csv(OUT/'matched_coverage.csv', index=False)
    pd.DataFrame(age_rows).to_csv(OUT/'matched_age_mismatch.csv', index=False)
    pairs = pd.concat(pair_long, ignore_index=True)
    pairs['ym'] = pairs.ym.astype(str)
    pairs[['ym', 'gu', 'k', 'pairs', 'a_available', 'used']].to_csv(OUT/'matched_pairs_by_gu_month.csv', index=False)

    # 짝 수 요약: 창별, 연도별 (구·기준월 셀 단위)
    def pair_summary(g):
        q = g.pairs.quantile([.1, .25, .5, .75])
        per_month = g.groupby('ym').agg(d5=('pairs', lambda s: int((s >= 5).sum())), used=('used', 'sum'))
        return pd.Series(dict(cells=len(g), cells_pairs_ge5=int((g.pairs >= 5).sum()), share_pairs_ge5=(g.pairs >= 5).mean(),
                              cells_used=int(g.used.sum()), share_used=g.used.mean(), cells_zero_pairs=int((g.pairs == 0).sum()),
                              pairs_total=int(g.pairs.sum()), pairs_in_used_cells=int(g.pairs[g.used].sum()),
                              pairs_p10=q[.1], pairs_p25=q[.25], pairs_median=q[.5], pairs_p75=q[.75],
                              min_districts_ge5_in_a_month=int(per_month.d5.min()), min_districts_used_in_a_month=int(per_month.used.min()),
                              months_no_used_district=int((per_month.used == 0).sum())))
    pairs['year'] = pairs.ym.str[:4].astype(int)
    byw = []
    for w, o in wins.items():
        g = pairs[pairs.ym.isin(o.astype(str))]
        t = g.groupby('k').apply(pair_summary, include_groups=False).reset_index()
        t.insert(0, 'window', w)
        byw.append(t)
    pd.concat(byw, ignore_index=True).to_csv(OUT/'matched_pairs_by_window.csv', index=False)
    pairs.groupby(['year', 'k']).apply(pair_summary, include_groups=False).reset_index().to_csv(OUT/'matched_pairs_by_year.csv', index=False)

    rows, iv, con, diag = [], [], [], []
    for w, ix in pos.items():
        n = len(ix)
        idx = spec.blocks(n, 12, np.random.default_rng(42))
        for sname, (up_all, down_all, _, _) in sig.items():
            up, down = up_all[ix], down_all[ix]
            reps_diff, est_diff = {}, {}
            for pname in PRICES:
                for k in KS:
                    v, nd = (a[ix] for a in series[(pname, k)])
                    valid = np.isfinite(v)
                    nu, ndn = int((up & valid).sum()), int((down & valid).sum())
                    est = p65.mstats(v, up, down)
                    rep = p65.mstats(v[idx], up[idx], down[idx])
                    reps_diff[(pname, k)], est_diff[(pname, k)] = rep['diff'], est['diff']
                    if sname == 'rate' and pname in ('A', 'B', 'C'):
                        upi, dni = (up & valid)[idx], (down & valid)[idx]
                        empty = (upi.sum(1) == 0) | (dni.sum(1) == 0)
                        half = ~empty & np.isclose(rep['agree_balanced'], .5)
                        diag.append(dict(window=w, signal=sname, price=pname, k=k, reps=len(idx), empty_group_reps=int(empty.sum()),
                                         valid_reps=int((~empty).sum()), balanced_eq_half=int(half.sum()),
                                         half_with_up_agree_1_down_agree_0=int((half & np.isclose(rep['agree_up'], 1) & np.isclose(rep['agree_down'], 0)).sum()),
                                         half_up_draws_min=int(upi.sum(1)[half].min()) if half.any() else np.nan,
                                         half_up_draws_max=int(upi.sum(1)[half].max()) if half.any() else np.nan,
                                         agree_up_point=float(est['agree_up']), up_rise=int(round(est['agree_up']*nu)) if nu else 0, up_n=nu,
                                         down_fall=int(round(est['agree_down']*ndn)) if ndn else 0, down_n=ndn))
                    ok = nu >= MIN_EVENTS and ndn >= MIN_EVENTS
                    ci = {}
                    for m, x in est.items():
                        r = rep[m]
                        good = np.isfinite(r)
                        lo, hi = np.nanquantile(r, [.025, .975]) if good.any() else (np.nan, np.nan)
                        ci[m] = (lo, hi, float(good.mean()))
                        iv.append(dict(window=w, signal=sname, price=pname, k=k, metric=m, estimate=float(x), lo=lo, hi=hi, share_valid=float(good.mean())))
                    rows.append(dict(window=w, signal=sname, price=pname, k=k, months=int(valid.sum()), up_n=nu, down_n=ndn,
                                     min_districts=int(nd[valid].min()) if valid.any() else 0,
                                     **{m: float(x) for m, x in est.items()},
                                     diff_lo=ci['diff'][0], diff_hi=ci['diff'][1],
                                     balanced_lo=ci['agree_balanced'][0], balanced_hi=ci['agree_balanced'][1], balanced_share_valid=ci['agree_balanced'][2],
                                     verdict=p65.verdict(ci['agree_balanced'][0], ci['agree_balanced'][1], ok)))
            for a, b in (('C', 'B'), ('C', 'A'), ('B', 'A')):
                for k in KS:
                    d = reps_diff[(a, k)] - reps_diff[(b, k)]
                    good = np.isfinite(d)
                    lo, hi = np.nanquantile(d, [.025, .975]) if good.any() else (np.nan, np.nan)
                    con.append(dict(window=w, signal=sname, contrast=f'{a}-{b}', k=k, estimate=est_diff[(a, k)] - est_diff[(b, k)],
                                    lo=lo, hi=hi, share_valid=float(good.mean())))
    rows = pd.DataFrame(rows)
    rows.to_csv(OUT/'matched_event_study.csv', index=False)
    pd.DataFrame(iv).to_csv(OUT/'matched_intervals.csv', index=False)
    pd.DataFrame(con).to_csv(OUT/'matched_contrasts.csv', index=False)
    pd.DataFrame(diag).to_csv(OUT/'matched_rate_balanced_diagnostics.csv', index=False)

    # 한 달치 반응 (65번과 같은 정의)
    months_all = pd.period_range(origins[0], price.index.max(), freq='M')
    oneA = p65.gu_return(price, months_all, 1)
    oneC, _ = p65.matched(cells, months_all, 1, gus)
    one = {'A': pd.Series(p65.row_mean(oneA)[0], index=months_all), 'C': pd.Series(p65.row_mean(oneC)[0], index=months_all)}
    mr, grp = [], []
    for w, ix in pos.items():
        wo = wins[w]
        idx = spec.blocks(len(ix), 12, np.random.default_rng(42))
        for sname, (up_all, down_all, num, _) in sig.items():
            up, down, x = up_all[ix], down_all[ix], num[ix]
            for pname, r1 in one.items():
                for k in KS:
                    y = r1.reindex(wo + k - 1).to_numpy()
                    ok = np.isfinite(x) & np.isfinite(y)
                    r = np.corrcoef(x[ok], y[ok])[0, 1]
                    reps = []
                    with np.errstate(all='ignore'):
                        for i in idx:
                            m = ok[i]
                            reps.append(np.corrcoef(x[i][m], y[i][m])[0, 1] if m.sum() > 2 else np.nan)
                    reps = np.array(reps)
                    lo, hi = np.nanquantile(reps, [.025, .975])
                    for g, gm in (('up', up), ('none', ~up & ~down & np.isfinite(x)), ('down', down)):
                        mm = gm & np.isfinite(y)
                        grp.append(dict(window=w, signal=sname, price=pname, k=k, group=g, months=int(mm.sum()),
                                        mean_one_month=float(y[mm].mean()) if mm.any() else np.nan))
                    mr.append(dict(window=w, signal=sname, price=pname, k=k, months=int(ok.sum()), corr=r, lo=lo, hi=hi,
                                   share_valid=float(np.isfinite(reps).mean()),
                                   reading='신호 방향' if lo > 0 else '반대 방향' if hi < 0 else '구분 불가'))
    pd.DataFrame(mr).to_csv(OUT/'matched_monthly_response.csv', index=False)
    pd.DataFrame(grp).to_csv(OUT/'matched_monthly_response_groups.csv', index=False)

    # 보조(새 계산): 강화·완화 대 무신호를 가격 C(와 같은 방식의 A)로
    vn = []
    for w, ix in pos.items():
        s = sig['policy_hybrid'][3].iloc[ix]
        for comparison, (code, word) in p81.EVENTS.items():
            for pname in ('A', 'C'):
                for k in KS:
                    v = series[(pname, k)][0][ix]
                    keep = ((s.isna() | s.eq(code)).to_numpy()) & np.isfinite(v)
                    vv, ev = v[keep], s.eq(code).to_numpy()[keep]
                    ok = ev.sum() >= MIN_EVENTS and (~ev).sum() > 0
                    idx = spec.blocks(int(keep.sum()), 12, np.random.default_rng(42))
                    (lo, hi), sv = p64.ci(p64.group_diff(vv, ev, idx))
                    if not ok:
                        lo = hi = np.nan
                    vn.append(dict(window=w, comparison=comparison, price=pname, k=k, event_n=int(ev.sum()), none_n=int((~ev).sum()),
                                   event_mean=vv[ev].mean() if ev.any() else np.nan, none_mean=vv[~ev].mean(),
                                   diff=vv[ev].mean() - vv[~ev].mean() if ev.any() else np.nan, diff_lo=lo, diff_hi=hi, diff_share_valid=sv,
                                   event_fall_share=(vv[ev] < 0).mean() if ev.any() else np.nan, none_fall_share=(vv[~ev] < 0).mean(),
                                   verdict_diff=p81.verdict(lo, hi, ok, word)))
    pd.DataFrame(vn).to_csv(OUT/'matched_policy_vs_none.csv', index=False)

    pd.set_option('display.width', 320, 'display.max_columns', 40, 'display.max_rows', 3000)
    print(pd.read_csv(OUT/'matched_pairs_by_window.csv').round(2).to_string(index=False))
    show = rows[rows.price.isin(['A', 'C']) & (rows.signal != 'policy_orig')]
    print(show[['window', 'signal', 'price', 'k', 'months', 'up_n', 'down_n', 'min_districts', 'up_mean', 'down_mean', 'diff', 'diff_lo', 'diff_hi',
                'agree_balanced', 'balanced_lo', 'balanced_hi', 'balanced_share_valid', 'verdict']].round(3).to_string(index=False))
    print(pd.DataFrame(vn).round(3).to_string(index=False))
    print(pd.DataFrame(mr).round(3).to_string(index=False))


if __name__ == '__main__':
    main()
