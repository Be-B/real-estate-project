"""금리·정책 사건연구를 2007-01 이후로 넓힌 견고성 분석 (59번의 확장). 규칙은 실행 전에 여기 고정한다.

[성격] 2020-01 이후 본문 결과(policy_rate2020)를 본 뒤 2026-12-12에 정한 사후 확장이다. 본문을 대체하지 않는 견고성 장이다.
       새 수집·LLM 호출 없음. 59·56·14·15번을 import해서 그대로 쓰고, 시작 월과 창만 바꾼다.
[창] 기준월 세 가지를 나란히 낸다. 가격 끝달(2026-09) − 12 = 2025-09가 마지막 기준월이다.
       W_all  2007-01 ~ 2025-09 (225개월),  W_pre  2007-01 ~ 2019-12 (156개월),  W_2020  2020-01 ~ 2025-09 (69개월, 59번 재현용).
       창은 기준월로 자른다. W_pre의 t+k 가격은 2020-12까지 간다.
[가격] 56번 gu_prices()·cumulative()·stats(). 구·월 ppm2 중위값(거래 5건 미만 결측), 구별 t→t+k 누적 변동률의 구 평균. k=1~12 전부.
[금리] data/raw/rate/bok_base_rate_changes.csv. 변경일이 있는 달 = 사건월. 인하 → U, 인상 → D (59번과 같다).
       59번에 없던 경우 하나: 2008-10처럼 한 달에 두 번 바뀐 달은 사건월 하나로 묶는다(방향이 같으면 그 방향, 다르면 혼재).
[정책] data/proc/policy_events.csv (09번 제목 키워드 규칙의 강화/완화). 완화 → U, 강화 → D. 같은 달 강화·완화 함께면 혼재(주 분석에서 뺌).
       hybrid(주): 2007~2019 행은 규칙 분류 원본 그대로('검토 안 됨'), 2020~ 행은 policy_rate2020/policy_events_reviewed.csv의 검토 후 분류.
       orig(민감도): 전 기간 규칙 분류 원본. W_pre에서는 hybrid와 같다. W_2020에서 hybrid = 59번의 reviewed.
[지표·구간·판정] 59번 run_variant()·summarize()를 그대로 호출한다.
       블록 부트스트랩(14번 blocks, 블록 12, 4000회, 시드 42)은 창마다 그 창의 기준월 배열을 다시 뽑는다. 사건월 부트스트랩(4000회, 시드 42)도 같이.
       시차별 판정: 블록 12 균형 일치율 구간 하한 > 0.5 추종, 상한 < 0.5 역행, 그 밖 구분 불가. U 또는 D 사건 5개 미만이면 판단 불가.
       12개 시차를 모두 낸다. 시차·표본을 결과를 보고 고르지 않는다.
[민감도] (a) 2022-06~2023-03 기준월 제외(59번과 같음; 그 달이 든 창에만). (b) Bonferroni 백분위 구간(2.5%/12, 1−2.5%/12), 같은 블록 인덱스.
[검토 영향] 2020~ 47행 중 사람 검토로 바뀐 건수와 유형을 적어, 검토 안 된 2007~2019 규칙 분류의 신뢰도를 가늠하게 한다.
[그레인저, 참고] 59번과 같다: 월별 Δ기준금리를 15번 granger()의 tone 자리에. 가격 계열은 15번 monthly_series()와 같은 정의로 2006-01부터 다시 만든다
       (15번은 뉴스 지수 기간으로 달을 자르므로 그대로 못 쓴다). 창: 2007-01~2026-09, 2007-01~2019-12, 2020-01~2026-09. 금리→가격 6개 검정만으로 Holm.
[재현] W_2020 결과를 policy_rate2020/ event_study.csv·event_study_intervals.csv·rate_granger.csv 와 대조한다(84번).
실행: poc/.venv/bin/python -I poc/src/80_policy_rate_events_2007.py
결과: poc/out/policy_rate2007/ policy_events_used.csv, policy_event_months.csv, rate_events.csv, events_by_year.csv, events_by_window.csv,
      review_change_summary.csv, rule_rows_title_patterns.csv, event_study.csv, event_study_intervals.csv, event_study_verdicts.csv, comparison.csv, rate_granger.csv
"""
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
spec = import_module('14_gu24')
g15 = import_module('15_granger')
lag = import_module('56_lag_analysis_2020')
p59 = import_module('59_policy_rate_events_2020')
OUT = ROOT/'out/policy_rate2007'
START = pd.Period('2007-01', freq='M')
SPLIT = pd.Period('2020-01', freq='M')
KS = range(1, 13)
MIN_EVENTS = 5
EXCL = p59.EXCL
P = lambda s: pd.Period(s, freq='M')


def windows(last_origin):
    """창 이름 → 기준월 배열."""
    return {'2007-2025': pd.period_range(START, last_origin, freq='M'),
            '2007-2019': pd.period_range(START, SPLIT - 1, freq='M'),
            '2020-2025': pd.period_range(SPLIT, last_origin, freq='M')}


def last_origin():
    return lag.gu_prices().index.max() - 12


def rate_events(last):
    """금리 변경 달(2007-01~). 같은 달 여러 번이면 한 사건월."""
    r = pd.read_csv(ROOT/'data/raw/rate/bok_base_rate_changes.csv')
    r.columns = ['date', 'rate']
    r['change'] = r.rate.diff()
    r = r[r.date >= '2007-01-01'].copy()
    r['ym'] = r.date.str[:7]
    g = r.groupby('ym').agg(dates=('date', ' '.join), n_changes=('change', 'size'), net_change=('change', 'sum'),
                            n_cut=('change', lambda s: int((s < 0).sum())), n_hike=('change', lambda s: int((s > 0).sum())),
                            rate_end=('rate', 'last')).reset_index()
    g['signal'] = np.where((g.n_cut > 0) & (g.n_hike > 0), 'mixed', np.where(g.n_cut > 0, 'U', 'D'))
    g['in_window'] = [P(m) <= last for m in g.ym]
    g['in_excl_2022_06_2023_03'] = [P(m) in EXCL for m in g.ym]
    return g


def rate_signal(rate):
    return pd.Series(rate.signal.to_numpy(), index=pd.PeriodIndex(rate.ym, freq='M'))


def policy_rows(last):
    """정책 행 전체(2007~). 2020~는 검토본을 붙이고, 그 앞은 규칙 분류 원본을 쓴다."""
    p = pd.read_csv(ROOT/'data/proc/policy_events.csv')
    rev = pd.read_csv(ROOT/'out/policy_rate2020/policy_events_reviewed.csv')
    new = p[p.date >= '2020-01-01'].reset_index(drop=True)
    assert len(new) == len(rev) and (new.date == rev.date).all() and (new.title == rev.title).all() and (new['구분'] == rev['구분_orig']).all()
    old = p[p.date < '2020-01-01'].copy()
    assert old.date.min() >= '2007-01-01'
    old = old.assign(ym=old.date.str[:7], 구분_orig=old['구분'], 구분_used=old['구분'], review='검토 안 됨(규칙 분류 그대로)', rule_id='', reason='')
    new = rev.assign(구분_used=rev['구분_reviewed'], review='사람 검토(59번)')
    cols = ['date', 'ym', 'dept', 'title', '구분_orig', '구분_used', 'review', 'rule_id', 'reason']
    out = pd.concat([old[cols], new[cols]], ignore_index=True)
    out['in_window'] = [P(m) <= last for m in out.ym]
    return out


def policy_signals(rows):
    return {'hybrid': p59.policy_months(rows, '구분_used'), 'orig': p59.policy_months(rows, '구분_orig')}


def year_table(rate, rows, pol, last):
    months = pd.period_range(START, last, freq='M')
    rs = rate_signal(rate).reindex(months)
    d = pd.DataFrame({'year': months.year, 'origin_months': 1,
                      'rate_cut': rs.eq('U').to_numpy(), 'rate_hike': rs.eq('D').to_numpy(), 'rate_mixed': rs.eq('mixed').to_numpy()})
    for v, s in pol.items():
        s = s.reindex(months)
        d[f'policy_{v}_tight'], d[f'policy_{v}_ease'], d[f'policy_{v}_mixed'] = s.eq('D').to_numpy(), s.eq('U').to_numpy(), s.eq('mixed').to_numpy()
    by = d.groupby('year').sum().astype(int)
    r = rows[rows.in_window].assign(year=lambda x: x.ym.str[:4].astype(int))
    by['rows_orig_tight'] = r[r['구분_orig'] == '강화'].groupby('year').size()
    by['rows_orig_ease'] = r[r['구분_orig'] == '완화'].groupby('year').size()
    by['rows_used_tight'] = r[r['구분_used'] == '강화'].groupby('year').size()
    by['rows_used_ease'] = r[r['구분_used'] == '완화'].groupby('year').size()
    by['rows_used_excluded'] = r[r['구분_used'] == '제외'].groupby('year').size()
    return by.fillna(0).astype(int).reset_index()


def window_table(rate, pol, wins):
    rs = rate_signal(rate)
    out = []
    for w, ori in wins.items():
        rec = dict(window=w, start=str(ori[0]), end=str(ori[-1]), origin_months=len(ori))
        s = rs.reindex(ori)
        rec.update(rate_cut=int(s.eq('U').sum()), rate_hike=int(s.eq('D').sum()), rate_mixed=int(s.eq('mixed').sum()))
        for v, ps in pol.items():
            s = ps.reindex(ori)
            rec.update({f'policy_{v}_ease': int(s.eq('U').sum()), f'policy_{v}_tight': int(s.eq('D').sum()), f'policy_{v}_mixed': int(s.eq('mixed').sum()),
                        f'policy_{v}_none': int(s.isna().sum())})
        out.append(rec)
    return pd.DataFrame(out)


def review_change(last):
    """2020~ 47행에서 규칙 분류가 사람 검토로 얼마나 바뀌었나."""
    rev = pd.read_csv(ROOT/'out/policy_rate2020/policy_events_reviewed.csv')
    out = []
    for scope, r in (('2020~ 전체 행', rev), ('기준월 창 안(~2025-09) 행', rev[rev.in_window])):
        for o in ('강화', '완화', '전체'):
            s = r if o == '전체' else r[r['구분_orig'] == o]
            out.append(dict(scope=scope, orig=o, rows=len(s), kept=int((~s.changed).sum()), changed=int(s.changed.sum()),
                            to_tight=int(((s['구분_reviewed'] == '강화') & s.changed).sum()), to_ease=int(((s['구분_reviewed'] == '완화') & s.changed).sum()),
                            to_excluded=int((s['구분_reviewed'] == '제외').sum()),
                            **{f'rule_{k}': int((s.rule_id == k).sum()) for k in ('R1', 'R2', 'F1', 'X1', 'X2', 'X3', 'X4')}))
    # 달 단위: 원 분류 사건월과 검토 후 사건월
    pm = pd.read_csv(ROOT/'out/policy_rate2020/policy_event_months.csv')
    pm = pm[pm.in_window]
    same = (pm.reviewed.fillna('') == pm.orig.fillna(''))
    out.append(dict(scope='기준월 창 안 사건월(달 단위)', orig='원 분류 사건월(혼재 포함)', rows=int(pm.orig.notna().sum()), kept=int((same & pm.orig.notna()).sum()),
                    changed=int((~same & pm.orig.notna()).sum()), to_tight=int((pm.reviewed.eq('D') & ~same).sum()), to_ease=int((pm.reviewed.eq('U') & ~same).sum()),
                    to_excluded=int((pm.reviewed.isna() & pm.orig.notna()).sum())))
    return pd.DataFrame(out)


PATTERNS = {'참고·보도참고 표시': r'\[참고\]|참고자료|보도참고', '회의·간담회·점검·세미나·논의·협의': r'간담회|점검|세미나|논의|협의',
            '보도 관련·QnA': r'보도 관련|QnA', '청약종합저축 이자율': r'청약종합저축.*이자율'}


def title_patterns(rows):
    """가늠용: 59번 검토에서 제외 사유(X1 등)가 된 제목 유형이 검토 안 된 2007~2019 행에 얼마나 있나. 분류는 바꾸지 않는다."""
    out = []
    for period, r in (('2007~2019 (검토 안 됨)', rows[rows.ym < '2020-01']), ('2020~ (사람 검토)', rows[rows.ym >= '2020-01'])):
        any_hit = np.zeros(len(r), bool)
        for name, pat in list(PATTERNS.items()) + [('위 유형 중 하나 이상', None)]:
            m = r.title.str.contains(pat).to_numpy() if pat else any_hit
            any_hit |= m
            h = r[m]
            only = h.groupby('ym').size().eq(r[r.ym.isin(h.ym)].groupby('ym').size())
            out.append(dict(period=period, pattern=name, rows_total=len(r), rows_hit=int(m.sum()),
                            hit_orig_tight=int((h['구분_orig'] == '강화').sum()), hit_orig_ease=int((h['구분_orig'] == '완화').sum()),
                            hit_excluded_by_review=int((h['구분_used'] == '제외').sum()) if period.startswith('2020') else np.nan,
                            months_with_hit=int(h.ym.nunique()), months_only_hit_rows=int(only.sum()),
                            months_only_hit_list=' '.join(only[only].index)))
    return pd.DataFrame(out)


def bonferroni(price, origins, sig):
    """시차 12개 Bonferroni 백분위 구간(균형 일치율), 59번 bonferroni_check와 같은 방식."""
    a = .025/len(KS)
    up, down, _ = p59.masks(sig, origins)
    out = {}
    for k in KS:
        v = lag.cumulative(price, origins, k).change.to_numpy()
        idx = spec.blocks(len(v), 12, np.random.default_rng(42))
        rep = lag.stats(v[idx], up[idx], down[idx])['agree_balanced']
        out[k] = tuple(np.nanquantile(rep, [a, 1 - a])) if np.isfinite(rep).any() else (np.nan, np.nan)
    return out


def verdict_table(rows, iv, bonf):
    """창·신호·변형·표본·k마다 한 행: 평균, diff·균형 일치율과 블록 12 구간, 판정(블록·사건월·Bonferroni)."""
    key = ['window', 'signal', 'variant', 'sample', 'k']
    w = iv.pivot_table(index=key + ['method'], columns='metric', values=['lo', 'hi', 'share_valid'], dropna=False)
    out = []
    for _, r in rows.iterrows():
        k5 = tuple(r[c] for c in key)
        b, e = w.loc[k5 + ('block12',)], w.loc[k5 + ('event',)]
        ok = r.up_n >= MIN_EVENTS and r.down_n >= MIN_EVENTS
        v = lambda lo, hi: p59.verdict(lo, hi) if ok else '판단 불가'
        blo, bhi = bonf[k5[:4]][r.k]
        out.append(dict(**{c: r[c] for c in key}, months=r.months, up_n=r.up_n, down_n=r.down_n, mixed_n=r.mixed_n, none_n=r.none_n,
                        up_mean=r.up_mean, down_mean=r.down_mean, none_mean=r.none_mean, base_rise=r.base_rise,
                        diff=r['diff'], diff_lo=b[('lo', 'diff')], diff_hi=b[('hi', 'diff')],
                        agree_up=r.agree_up, agree_down=r.agree_down, agree_balanced=r.agree_balanced,
                        balanced_lo=b[('lo', 'agree_balanced')], balanced_hi=b[('hi', 'agree_balanced')],
                        share_valid=b[('share_valid', 'agree_balanced')], verdict=v(b[('lo', 'agree_balanced')], b[('hi', 'agree_balanced')]),
                        diff_excludes_0=bool(ok and (b[('lo', 'diff')] > 0 or b[('hi', 'diff')] < 0)),
                        balanced_event_lo=e[('lo', 'agree_balanced')], balanced_event_hi=e[('hi', 'agree_balanced')],
                        verdict_event=v(e[('lo', 'agree_balanced')], e[('hi', 'agree_balanced')]),
                        balanced_bonf_lo=blo, balanced_bonf_hi=bhi, verdict_bonf=v(blo, bhi)))
    return pd.DataFrame(out)


def monthly_price_series():
    """15번 monthly_series()와 같은 정의의 한 달 변동률(구 평균, 통합 중위가)을 가격 자료 전체 기간으로 만든다."""
    sales = pd.read_parquet(ROOT/'data/proc/trades_clean.parquet', columns=['ym', 'gu', 'ppm2'])
    sales['ym'] = pd.PeriodIndex(sales.ym, freq='M')
    by_gu = sales.groupby(['ym', 'gu']).ppm2.agg(['median', 'count'])
    price = by_gu['median'].where(by_gu['count'] >= 5).unstack()
    price = price.reindex(pd.period_range(price.index.min(), price.index.max(), freq='M'))
    out = pd.DataFrame({'price_return': (100*price.pct_change(fill_method=None)).mean(axis=1)})
    pooled = sales.groupby('ym').ppm2.median().reindex(price.index)
    out['pooled_return'] = 100*pooled.pct_change(fill_method=None)
    return out


def rate_granger(last):
    monthly = monthly_price_series()
    ref = g15.monthly_series()
    both = ref.index.intersection(monthly.index)
    assert np.allclose(monthly.loc[both, 'price_return'], ref.loc[both, 'price_return'], equal_nan=True)
    assert np.allclose(monthly.loc[both, 'pooled_return'], ref.loc[both, 'pooled_return'], equal_nan=True)
    rate = p59.monthly_rate(last)
    out = []
    for name, (a, b) in {'2007-2026': (START, last), '2007-2019': (START, SPLIT - 1), '2020-2026': (SPLIT, last)}.items():
        window = pd.period_range(a, b, freq='M')
        for target in ('price_return', 'pooled_return'):
            data = monthly.reindex(window).copy()
            data['tone'] = rate.diff().reindex(window)
            table, _ = g15.granger(data, target, np.random.default_rng(42))
            t = table[table.source.eq('tone')].copy()
            t['p_holm_rate_only'] = multipletests(t.p, method='holm')[1]
            t['hac_p_holm_rate_only'] = multipletests(t.hac_p, method='holm')[1]
            t = t.rename(columns={'p_holm': 'p_holm_15_both_dirs', 'hac_p_holm': 'hac_p_holm_15_both_dirs'})
            t['source'] = 'd_base_rate'
            t['nonzero_months'] = int(data.tone.ne(0).sum())
            t.insert(0, 'window', name)
            out.append(t)
    return pd.concat(out, ignore_index=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    price = lag.gu_prices()
    last = price.index.max()
    wins = windows(last - 12)
    assert [len(o) for o in wins.values()] == [225, 156, 69]

    rate = rate_events(last - 12)
    rate.to_csv(OUT/'rate_events.csv', index=False)
    rsig = rate_signal(rate)
    rows_p = policy_rows(last - 12)
    rows_p.to_csv(OUT/'policy_events_used.csv', index=False)
    pol = policy_signals(rows_p)
    pm = pd.concat(pol, axis=1).rename_axis('ym').sort_index().reset_index()
    pm['review'] = np.where(pm.ym < SPLIT, '검토 안 됨(규칙 분류 그대로)', '사람 검토(59번)')
    pm['in_window'] = pm.ym <= last - 12
    pm['ym'] = pm.ym.astype(str)
    pm.to_csv(OUT/'policy_event_months.csv', index=False)
    year_table(rate, rows_p, pol, last - 12).to_csv(OUT/'events_by_year.csv', index=False)
    window_table(rate, pol, wins).to_csv(OUT/'events_by_window.csv', index=False)
    review_change(last - 12).to_csv(OUT/'review_change_summary.csv', index=False)
    title_patterns(rows_p).to_csv(OUT/'rule_rows_title_patterns.csv', index=False)

    variants = [('rate', 'all_changes', rsig), ('policy', 'hybrid', pol['hybrid']), ('policy', 'orig', pol['orig'])]
    rows, iv, comp, bonf = [], [], [], {}
    for w, origins in wins.items():
        samples = [('full', origins)]
        if origins.isin(EXCL).any():
            samples.append(('excl_2022-06_2023-03', origins[~origins.isin(EXCL)]))
        wr, wi = [], []
        for sample, ori in samples:
            for signal, variant, sig in variants:
                r, i = p59.run_variant(price, ori, signal, variant, sig, sample)
                wr += r
                wi += i
                bonf[(w, signal, variant, sample)] = bonferroni(price, ori, sig)
        wr, wi = pd.DataFrame(wr), pd.DataFrame(wi)
        wi = wi.merge(wr[['signal', 'variant', 'sample', 'k', 'up_n', 'down_n']], on=['signal', 'variant', 'sample', 'k'], how='left')
        wr['inference'] = p59.inference_status(wr)
        wi['inference'] = p59.inference_status(wi)
        c = p59.summarize(wr, wi)
        for d in (wr, wi, c):
            d.insert(0, 'window', w)
        rows.append(wr)
        iv.append(wi)
        comp.append(c)
    rows, iv, comp = (pd.concat(x, ignore_index=True) for x in (rows, iv, comp))
    rows.to_csv(OUT/'event_study.csv', index=False)
    iv.to_csv(OUT/'event_study_intervals.csv', index=False)
    comp.to_csv(OUT/'comparison.csv', index=False)
    vt = verdict_table(rows, iv, bonf)
    vt.to_csv(OUT/'event_study_verdicts.csv', index=False)
    gr = rate_granger(last)
    gr.to_csv(OUT/'rate_granger.csv', index=False)

    pd.set_option('display.width', 320, 'display.max_columns', 60, 'display.max_colwidth', 50, 'display.max_rows', 2000)
    print(f'가격 끝달 {last} | 기준월 끝 {last - 12}')
    print(pd.read_csv(OUT/'events_by_window.csv').T.to_string())
    print(pd.read_csv(OUT/'events_by_year.csv').to_string(index=False))
    print(pd.read_csv(OUT/'review_change_summary.csv').to_string(index=False))
    print(rate.to_string(index=False))
    print(pm.to_string(index=False))
    print(comp[['window', 'signal', 'variant', 'sample', 'up_n', 'down_n', 'mixed_n', 'best_k', 'verdict', 'verdicts_by_k']].to_string(index=False))
    show = vt[vt['sample'] == 'full'][['window', 'signal', 'variant', 'k', 'up_n', 'down_n', 'up_mean', 'down_mean', 'none_mean', 'diff', 'diff_lo', 'diff_hi',
                                       'agree_balanced', 'balanced_lo', 'balanced_hi', 'share_valid', 'verdict', 'verdict_event', 'verdict_bonf']]
    print(show.round(3).to_string(index=False))
    print(gr[['window', 'price_series', 'lags', 'n', 'nonzero_months', 'p', 'hac_p', 'p_holm_rate_only', 'hac_p_holm_rate_only']].round(3).to_string(index=False))


if __name__ == '__main__':
    main()
