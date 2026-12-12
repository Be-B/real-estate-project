"""겹침 진단 (2007-01 이후): 금리 사건·정책 사건·가격 국면이 얼마나 함께 움직였나. 정의는 실행 전에 여기 고정한다.

[목적] 사건연구의 차이를 인과로 읽을 수 없다는 한계를 숫자로 보인다. 판정을 새로 만들지 않는다(기술 통계와 구간만).
[창] 2007-01~2025-09, 2007-01~2019-12, 2020-01~2025-09. 입력은 80번 산출물(rate_events.csv, policy_event_months.csv).
(a) 사건 달 겹침: 정책 사건월(강화·완화·혼재; hybrid, orig)마다 같은 달 금리 인하·인상, 앞뒤 1개월 안(같은 달 포함) 금리 인하·인상 수.
    금리 사건월(인하·인상)마다 같은 달·앞뒤 1개월 안 정책 강화·완화 수. 겹친 달 목록에는 방향 관계(같음 = 둘 다 U 또는 둘 다 D, 반대)를 적는다.
(b) 금리 국면과 가격 국면.
    금리 국면: 그 달까지(그 달 포함) 가장 최근 금리 변경의 방향. 인하면 '인하기', 인상이면 '인상기'. 1999년부터의 변경 이력으로 정한다.
    가격 국면: 56번 가격으로 본 직전 12개월 누적 변화(t−12→t, 구 평균)가 0보다 크면 '상승기', 아니면 '하락기'. 직전 6개월(t−6→t)도 함께.
    교차표(달 수), 인하기 가운데 하락기 비율과 인상기 가운데 하락기 비율.
    국면별 이후 변화: k=1~12에서 인하기 달과 인상기 달의 평균 change_k, 사건 달을 뺀 달만으로도 낸다. 차이의 블록 12 구간(14번 blocks, 4000회, 시드 42).
    사건이 없는 달에서도 국면에 따라 이후 가격이 다르면, 사건 달의 차이는 사건이 아니라 국면에서 온 것일 수 있다.
(c) 사건 직전 추세: t−3→t, t−6→t, t−12→t(사건월 포함), t−4→t−1, t−7→t−1(사건월 제외) 누적 변화의 그룹 평균.
    금리: 인하 달, 인상 달, 사건 없는 달. 정책(hybrid): 완화 달, 강화 달, 사건 없는 달. U − D 차이의 블록 12 구간(전체 달 배열을 다시 뽑는다).
    직전 추세가 음수였던 사건 달의 비율도 낸다.
(d) 사건 뭉침: 같은 방향 사건월 사이 간격이 3개월 이하(또는 12개월 이하)면 한 묶음으로 센 묶음 수. 묶음 수가 사건 수보다 훨씬 적으면 독립 사건이 적다.
실행: poc/.venv/bin/python -I poc/src/83_overlap_diagnostics_2007.py   (80번을 먼저 실행)
결과: poc/out/policy_rate2007/ overlap_event_months.csv, overlap_policy_vs_rate.csv, overlap_rate_vs_policy.csv, regime_months.csv,
      regime_crosstab.csv, regime_forward.csv, event_pretrend.csv, event_clusters.csv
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
p80 = import_module('80_policy_rate_events_2007')
OUT = ROOT/'out/policy_rate2007'
KS = range(1, 13)
PRE = {'t-3→t': (3, 0), 't-6→t': (6, 0), 't-12→t': (12, 0), 't-4→t-1': (3, 1), 't-7→t-1': (6, 1)}
NAME = {'rate': {'U': '인하', 'D': '인상'}, 'policy': {'U': '완화', 'D': '강화', 'mixed': '혼재'}}


def rate_regime(months):
    r = pd.read_csv(ROOT/'data/raw/rate/bok_base_rate_changes.csv')
    r.columns = ['date', 'rate']
    r['change'] = r.rate.diff()
    r = r.dropna(subset=['change'])
    r['ym'] = pd.PeriodIndex(r.date.str[:7], freq='M')
    last = r.groupby('ym').change.last()           # 같은 달 여러 번이면 마지막 변경의 방향
    full = pd.period_range(last.index.min(), months.max(), freq='M')
    d = np.sign(last).reindex(full).ffill().reindex(months)
    return d.map({-1.0: '인하기', 1.0: '인상기'})


def near(event_idx, other_idx, months, width):
    """event 달마다 other 달이 ±width 안에 있는지."""
    pos_e, pos_o = months.get_indexer(event_idx), months.get_indexer(other_idx)
    pos_e, pos_o = pos_e[pos_e >= 0], pos_o[pos_o >= 0]
    return np.array([np.any(np.abs(pos_o - p) <= width) for p in pos_e], bool) if len(pos_e) else np.zeros(0, bool)


def clusters(idx, gap):
    if len(idx) == 0:
        return 0
    o = np.sort(idx.astype('int64') if hasattr(idx, 'astype') else idx)
    return int(1 + (np.diff(o) > gap).sum())


def main():
    price = lag.gu_prices()
    wins = p80.windows(price.index.max() - 12)
    allm = wins['2007-2025']
    rate = pd.read_csv(OUT/'rate_events.csv')
    rs = pd.Series(rate.signal.to_numpy(), index=pd.PeriodIndex(rate.ym, freq='M'))
    pm = pd.read_csv(OUT/'policy_event_months.csv')
    pm.index = pd.PeriodIndex(pm.ym, freq='M')
    pol = {v: pm[v].dropna() for v in ('hybrid', 'orig')}
    # 사건 달 근처 판단은 창 밖 이웃 달(예: 2019-12 사건의 2020-01 이웃)도 보도록 전체 달력에서 한다
    cal = pd.period_range('2006-12', price.index.max(), freq='M')

    # (a) 겹친 달 목록과 수
    ov = []
    for m in allm:
        r = rs.get(m)
        ph, po = pol['hybrid'].get(m), pol['orig'].get(m)
        if r is None or (ph is None and po is None):
            continue
        rel = lambda p: '' if p is None else ('같음' if p == r else '반대' if p in ('U', 'D') else '혼재')
        ov.append(dict(ym=str(m), rate=NAME['rate'][r], policy_hybrid=NAME['policy'].get(ph, ''), policy_orig=NAME['policy'].get(po, ''),
                       hybrid_vs_rate=rel(ph), orig_vs_rate=rel(po)))
    pd.DataFrame(ov).to_csv(OUT/'overlap_event_months.csv', index=False)

    regime_all = rate_regime(cal)
    a1, a2 = [], []
    for w, ori in wins.items():
        r = rs[rs.index.isin(ori)]
        for v, ps in pol.items():
            p = ps[ps.index.isin(ori)]
            for code in ('D', 'U', 'mixed'):
                e = p[p == code].index
                rec = dict(window=w, policy_variant=v, policy_group=NAME['policy'][code], months=len(e))
                for rc in ('U', 'D'):
                    o = rs[rs == rc].index
                    rec[f'same_month_rate_{NAME["rate"][rc]}'] = int(e.isin(o).sum())
                    rec[f'within1_rate_{NAME["rate"][rc]}'] = int(near(e, o, cal, 1).sum())
                rec['same_month_any_rate'] = int(e.isin(rs.index).sum())
                rec['within1_any_rate'] = int(near(e, rs.index, cal, 1).sum())
                rec['in_cut_regime'] = int((regime_all.reindex(e) == '인하기').sum())
                rec['in_hike_regime'] = int((regime_all.reindex(e) == '인상기').sum())
                a1.append(rec)
            for rc in ('U', 'D'):
                e = r[r == rc].index
                rec = dict(window=w, policy_variant=v, rate_group=NAME['rate'][rc], months=len(e))
                for code in ('D', 'U', 'mixed'):
                    o = ps[ps == code].index
                    rec[f'same_month_policy_{NAME["policy"][code]}'] = int(e.isin(o).sum())
                    rec[f'within1_policy_{NAME["policy"][code]}'] = int(near(e, o, cal, 1).sum())
                rec['same_month_any_policy'] = int(e.isin(ps.index).sum())
                rec['within1_any_policy'] = int(near(e, ps.index, cal, 1).sum())
                a2.append(rec)
    pd.DataFrame(a1).to_csv(OUT/'overlap_policy_vs_rate.csv', index=False)
    pd.DataFrame(a2).to_csv(OUT/'overlap_rate_vs_policy.csv', index=False)

    # (b) 국면
    pre12 = lag.cumulative(price, allm - 12, 12).change.to_numpy()
    pre6 = lag.cumulative(price, allm - 6, 6).change.to_numpy()
    assert np.isfinite(pre12).all() and np.isfinite(pre6).all()
    reg = pd.DataFrame({'ym': allm.astype(str), 'rate_regime': regime_all.reindex(allm).to_numpy(),
                        'rate_event': rs.reindex(allm).map(NAME['rate']).fillna('').to_numpy(),
                        'policy_hybrid': pol['hybrid'].reindex(allm).map(NAME['policy']).fillna('').to_numpy(),
                        'pre12': pre12, 'pre6': pre6,
                        'price_regime_12': np.where(pre12 > 0, '상승기', '하락기'), 'price_regime_6': np.where(pre6 > 0, '상승기', '하락기')})
    for k in KS:
        reg[f'change_{k}'] = lag.cumulative(price, allm, k).change.to_numpy()
    reg.to_csv(OUT/'regime_months.csv', index=False)
    reg.index = allm

    ct, fw = [], []
    for w, ori in wins.items():
        g = reg.loc[ori]
        for col in ('price_regime_12', 'price_regime_6'):
            for rr in ('인하기', '인상기'):
                s = g[g.rate_regime == rr]
                ct.append(dict(window=w, price_regime_def=col, rate_regime=rr, months=len(s), falling=int((s[col] == '하락기').sum()),
                               rising=int((s[col] == '상승기').sum()), falling_share=(s[col] == '하락기').mean() if len(s) else np.nan,
                               mean_trailing=s['pre12' if col.endswith('12') else 'pre6'].mean() if len(s) else np.nan))
            ct.append(dict(window=w, price_regime_def=col, rate_regime='전체', months=len(g), falling=int((g[col] == '하락기').sum()),
                           rising=int((g[col] == '상승기').sum()), falling_share=(g[col] == '하락기').mean(),
                           mean_trailing=g['pre12' if col.endswith('12') else 'pre6'].mean()))
        for subset, mask in (('모든 달', np.ones(len(g), bool)), ('금리 사건 없는 달', (g.rate_event == '').to_numpy())):
            s = g[mask]
            cut = (s.rate_regime == '인하기').to_numpy()
            idx = spec.blocks(len(s), 12, np.random.default_rng(42))
            for k in KS:
                v = s[f'change_{k}'].to_numpy()
                (lo, hi), sv = p64.ci(p64.group_diff(v, cut, idx))
                fw.append(dict(window=w, subset=subset, k=k, cut_regime_months=int(cut.sum()), hike_regime_months=int((~cut).sum()),
                               cut_regime_mean=v[cut].mean() if cut.any() else np.nan, hike_regime_mean=v[~cut].mean() if (~cut).any() else np.nan,
                               diff=v[cut].mean() - v[~cut].mean() if cut.any() and (~cut).any() else np.nan, lo=lo, hi=hi, share_valid=sv,
                               cut_regime_rise_share=(v[cut] > 0).mean() if cut.any() else np.nan,
                               hike_regime_rise_share=(v[~cut] > 0).mean() if (~cut).any() else np.nan))
    pd.DataFrame(ct).to_csv(OUT/'regime_crosstab.csv', index=False)
    pd.DataFrame(fw).to_csv(OUT/'regime_forward.csv', index=False)

    # (c) 사건 직전 추세
    pt = []
    for w, ori in wins.items():
        idx = spec.blocks(len(ori), 12, np.random.default_rng(42))
        for signal, s in (('rate', rs.reindex(ori)), ('policy_hybrid', pol['hybrid'].reindex(ori))):
            up, down = s.eq('U').to_numpy(), s.eq('D').to_numpy()
            none = s.isna().to_numpy()
            names = NAME['rate' if signal == 'rate' else 'policy']
            for pw, (h, off) in PRE.items():
                v = lag.cumulative(price, ori - h - off, h).change.to_numpy()
                assert np.isfinite(v).all()
                rep = lag.stats(v[idx], up[idx], down[idx])['diff']
                okr = np.isfinite(rep)
                lo, hi = np.quantile(rep[okr], [.025, .975]) if okr.any() else (np.nan, np.nan)
                ok = up.sum() >= 5 and down.sum() >= 5
                pt.append(dict(window=w, signal=signal, pre_window=pw, includes_event_month=off == 0,
                               U_group=names['U'], U_n=int(up.sum()), U_mean=v[up].mean() if up.any() else np.nan,
                               U_negative_share=(v[up] < 0).mean() if up.any() else np.nan,
                               D_group=names['D'], D_n=int(down.sum()), D_mean=v[down].mean() if down.any() else np.nan,
                               D_negative_share=(v[down] < 0).mean() if down.any() else np.nan,
                               none_n=int(none.sum()), none_mean=v[none].mean(), none_negative_share=(v[none] < 0).mean(),
                               diff_U_minus_D=v[up].mean() - v[down].mean() if up.any() and down.any() else np.nan,
                               lo=lo if ok else np.nan, hi=hi if ok else np.nan, share_valid=float(okr.mean()),
                               reading=('판단 불가' if not ok else 'U 사건 전 덜 오름(더 내림)' if hi < 0 else 'U 사건 전 더 오름' if lo > 0 else '구분 불가')))
    pd.DataFrame(pt).to_csv(OUT/'event_pretrend.csv', index=False)

    # (d) 사건 뭉침
    cl = []
    for w, ori in wins.items():
        for signal, s in (('rate', rs), ('policy_hybrid', pol['hybrid']), ('policy_orig', pol['orig'])):
            s = s[s.index.isin(ori)]
            for code in ('U', 'D'):
                e = s[s == code].index
                o = e.year.to_numpy()*12 + e.month.to_numpy()
                names = NAME['rate' if signal == 'rate' else 'policy']
                cl.append(dict(window=w, signal=signal, group=names[code], event_months=len(e), clusters_gap_le3=clusters(o, 3),
                               clusters_gap_le12=clusters(o, 12), years_with_event=int(pd.Index(e.year).nunique()),
                               first=str(e.min()) if len(e) else '', last=str(e.max()) if len(e) else ''))
    pd.DataFrame(cl).to_csv(OUT/'event_clusters.csv', index=False)

    pd.set_option('display.width', 320, 'display.max_columns', 40, 'display.max_rows', 2000)
    for f in ('overlap_event_months', 'overlap_policy_vs_rate', 'overlap_rate_vs_policy', 'regime_crosstab', 'regime_forward', 'event_pretrend', 'event_clusters'):
        print(f'== {f}')
        print(pd.read_csv(OUT/f'{f}.csv').round(3).to_string(index=False))


if __name__ == '__main__':
    main()
