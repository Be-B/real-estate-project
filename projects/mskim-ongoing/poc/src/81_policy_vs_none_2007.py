"""정책 강화 달 대 무신호 달, 완화 달 대 무신호 달 (2007-01 이후; 64번의 확장). 규칙은 실행 전에 여기 고정한다.

[성격] 2020 결과를 본 뒤 정한 사후 확장(견고성). 64번의 지표·구간·판정·민감도를 그대로 쓰고 창과 사건 종류만 넓힌다.
[입력] poc/out/policy_rate2007/policy_event_months.csv 의 hybrid 열(2007~2019 규칙 분류 원본·검토 안 됨, 2020~ 검토 후)과
       policy_events_used.csv(행 유무), rate_events.csv(금리 변경 달). 80번을 먼저 실행한다.
[창] 2007-01~2025-09(225), 2007-01~2019-12(156), 2020-01~2025-09(69; 64번 재현용). 가격·누적 변화는 56번.
[비교]
- tight(64번과 같은 비교): 강화 달(hybrid == D) 대 무신호 달(강화·완화·혼재 어느 사건월도 아닌 달). 완화·혼재 달은 뺀다.
- ease(새 비교, 64번에 없음): 완화 달(hybrid == U) 대 무신호 달. 강화·혼재 달은 뺀다. 그 창의 완화 달이 5개 이상일 때만 판정한다.
[지표] 64번과 같다.
- k=1~12 diff = 사건 달 평균 change_k − 무신호 달 평균. 비교 대상 달만 남긴 연속 배열을 블록 12로 다시 뽑는다(4000회, 시드 42).
- 사전 추세: t−3→t, t−6→t(발표월 포함), t−4→t−1, t−7→t−1(발표월 제외). 가격 규칙 'from_window_start_only'는 시작 가격월이 창 시작 전인 기준월을 뺀 것
  (64번의 '2020 이후 가격만'을 창 시작월로 일반화).
- 직전 추세를 맞춘 비교: change_k ~ const + 사건 + pre3 OLS. 사건 계수의 블록 12 구간, HAC(maxlags=k) p는 참고.
- 판정: 구간 하한 > 0 → '<강화|완화> 뒤 더 오름', 상한 < 0 → '덜 오름', 0 포함 → '구분 불가'. 사건 달 5개 미만이면 '판단 불가'.
[보조 표본] 64번의 세 가지를 일반화한다.
- main.
- excl_rate_overlap: 사건 달 가운데 금리 변경 달과 같은 달인 것을 비교에서 뺀다(64번은 2025-02·2025-05를 이름으로 뺐다. 여기서는 규칙으로).
- none_strict: 무신호를 정책 자료 행이 하나도 없는 달로 좁힌다. 2007~2019는 검토가 없어 '제외' 행이 없으므로 main과 같다.
[한계] 64번과 같다. 무신호 달에는 그 뒤 12개월 안에 사건이 오는 달도 들어 있다. 블록·HAC는 뺀 달을 압축한 배열에 적용한다.
       2007~2019의 강화·완화는 검토하지 않은 제목 키워드 분류다.
실행: poc/.venv/bin/python -I poc/src/81_policy_vs_none_2007.py
결과: poc/out/policy_rate2007/ policy_vs_none.csv, policy_vs_none_pretrend.csv, policy_none_excluded_only_months.csv
"""
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
spec = import_module('14_gu24')
lag = import_module('56_lag_analysis_2020')
p64 = import_module('64_policy_tight_vs_none')
p80 = import_module('80_policy_rate_events_2007')
OUT = ROOT/'out/policy_rate2007'
MIN_EVENTS = 5
EVENTS = {'tight': ('D', '강화'), 'ease': ('U', '완화')}
WINS = {'t-3→t': (3, 0), 't-6→t': (6, 0), 't-4→t-1': (3, 1), 't-7→t-1': (6, 1)}


def verdict(lo, hi, ok, word, when='뒤'):
    if not ok or not (np.isfinite(lo) and np.isfinite(hi)):
        return '판단 불가'
    if when == '발표월까지':
        return '발표월까지 상승폭이 더 큼' if lo > 0 else '발표월까지 상승폭이 더 작음' if hi < 0 else '구분 불가'
    return f'{word} {when} 더 오름' if lo > 0 else f'{word} {when} 덜 오름' if hi < 0 else '구분 불가'


def compare(price, origins, s, any_row, rate_months, window, comparison):
    code, word = EVENTS[comparison]
    pre_w = {w: lag.cumulative(price, origins - h - off, h).change.to_numpy() for w, (h, off) in WINS.items()}
    start_w = {w: origins - h - off for w, (h, off) in WINS.items()}
    assert all(np.isfinite(p).all() for p in pre_w.values())
    rows, pret = [], []
    for sample in ('main', 'excl_rate_overlap', 'none_strict'):
        keep = s.isna() | s.eq(code)
        if sample == 'excl_rate_overlap':
            keep &= ~(s.eq(code) & origins.isin(rate_months))
        if sample == 'none_strict':
            keep &= ~(s.isna() & any_row)
        keep = keep.to_numpy()
        ev = s.eq(code).to_numpy()[keep]
        ok = ev.sum() >= MIN_EVENTS and (~ev).sum() > 0
        n = keep.sum()
        idx = spec.blocks(n, 12, np.random.default_rng(42))
        months = origins[keep]
        ev_months = ' '.join(str(m) for m in months[ev])
        base = dict(window=window, comparison=comparison, sample=sample)
        for w in WINS:
            for price_rule in ('all', 'from_window_start_only'):
                if price_rule == 'all':
                    m, tt, ii = np.ones(n, bool), ev, idx
                else:
                    m = (start_w[w] >= origins[0])[keep]
                    if m.all():
                        continue
                    tt = ev[m]
                    ii = spec.blocks(int(m.sum()), 12, np.random.default_rng(42))
                v = pre_w[w][keep][m]
                okw = tt.sum() >= MIN_EVENTS and (~tt).sum() > 0
                both = tt.sum() > 0 and (~tt).sum() > 0
                d = v[tt].mean() - v[~tt].mean() if both else np.nan
                (lo, hi), sv = p64.ci(p64.group_diff(v, tt, ii))
                if not okw:
                    lo = hi = np.nan
                pret.append(dict(**base, pre_window=w, includes_announce_month=WINS[w][1] == 0, price_rule=price_rule,
                                 event_n=int(tt.sum()), none_n=int((~tt).sum()),
                                 event_mean=v[tt].mean() if tt.any() else np.nan, none_mean=v[~tt].mean(), diff=d, lo=lo, hi=hi, share_valid=sv,
                                 event_rise_share=(v[tt] > 0).mean() if tt.any() else np.nan, none_rise_share=(v[~tt] > 0).mean(),
                                 verdict=verdict(lo, hi, okw, word, '발표월까지' if WINS[w][1] == 0 else '전'),
                                 event_months=' '.join(str(x) for x in months[m][tt])))
        p3 = pre_w['t-3→t'][keep]
        for k in range(1, 13):
            v = lag.cumulative(price, origins, k).change.to_numpy()[keep]
            assert np.isfinite(v).all()
            d = v[ev].mean() - v[~ev].mean() if ev.any() else np.nan
            (lo, hi), sv = p64.ci(p64.group_diff(v, ev, idx))
            if not ok:
                lo = hi = np.nan
            b = p64.coef_tight(v, ev, p3)
            reps = np.array([p64.coef_tight(v[i], ev[i], p3[i]) for i in idx])
            (blo, bhi), bsv = p64.ci(reps)
            if not ok:
                blo = bhi = np.nan
            X = np.column_stack([np.ones(n), ev.astype(float), p3])
            full_rank = np.linalg.matrix_rank(X) == 3
            fit = sm.OLS(v, X).fit(cov_type='HAC', cov_kwds={'maxlags': k}) if full_rank else None
            rows.append(dict(**base, k=k, event_n=int(ev.sum()), none_n=int((~ev).sum()),
                             event_mean=v[ev].mean() if ev.any() else np.nan, none_mean=v[~ev].mean(), diff=d, diff_lo=lo, diff_hi=hi, diff_share_valid=sv,
                             event_fall_share=(v[ev] < 0).mean() if ev.any() else np.nan, none_fall_share=(v[~ev] < 0).mean(),
                             verdict_diff=verdict(lo, hi, ok, word),
                             adj_coef_event=b, adj_lo=blo, adj_hi=bhi, adj_share_valid=bsv,
                             adj_hac_p=float(fit.pvalues[1]) if fit is not None else np.nan,
                             adj_coef_pre3=float(fit.params[2]) if fit is not None else np.nan,
                             verdict_adj=verdict(blo, bhi, ok and full_rank and np.isfinite(b), word), event_months=ev_months))
    return rows, pret


def main():
    price = lag.gu_prices()
    wins = p80.windows(price.index.max() - 12)
    pm = pd.read_csv(OUT/'policy_event_months.csv')
    sig = pd.Series(pm.hybrid.to_numpy(), index=pd.PeriodIndex(pm.ym, freq='M')).dropna()
    used = pd.read_csv(OUT/'policy_events_used.csv')
    row_months = pd.PeriodIndex(used.ym.unique(), freq='M')
    rate = pd.read_csv(OUT/'rate_events.csv')
    rate_months = pd.PeriodIndex(rate.ym, freq='M')
    rows, pret, excl = [], [], []
    for w, origins in wins.items():
        s = sig.reindex(origins)
        any_row = origins.isin(row_months)
        for m in origins[s.isna().to_numpy() & any_row]:
            excl.append(dict(window=w, ym=str(m)))
        for comparison in EVENTS:
            r, p = compare(price, origins, s, any_row, rate_months, w, comparison)
            rows += r
            pret += p
    rows, pret = pd.DataFrame(rows), pd.DataFrame(pret)
    rows.to_csv(OUT/'policy_vs_none.csv', index=False)
    pret.to_csv(OUT/'policy_vs_none_pretrend.csv', index=False)
    pd.DataFrame(excl).to_csv(OUT/'policy_none_excluded_only_months.csv', index=False)
    pd.set_option('display.width', 320, 'display.max_columns', 40, 'display.max_rows', 2000)
    print(pret.drop(columns='event_months').round(3).to_string(index=False))
    print(rows.drop(columns='event_months').round(3).to_string(index=False))
    print(rows[['window', 'comparison', 'sample', 'event_n', 'event_months']].drop_duplicates().to_string(index=False))


if __name__ == '__main__':
    main()
