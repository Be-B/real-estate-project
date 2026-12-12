"""정책 신호 재정의: 강화 발표 달 대 정책 발표 없는 달 (2020-01 이후). 규칙은 결과를 보기 전에 고정한다 (reports/oos2020/spec.md 2절).

[입력] poc/out/policy_rate2020/policy_event_months.csv 의 reviewed 열(검토 후 분류; 행 근거는 policy_events_reviewed.csv).
       강화 달 = reviewed == 'D'. 발표 없는 달 = 검토 후 강화·완화·혼재 어느 사건월도 아닌 달
       (검토에서 '제외'된 자료만 있는 달은 사건이 아니므로 '없음'에 든다). 완화·혼재 달은 비교에서 뺀다.
[기준월] 2020-01 ~ 가격 끝달−12 (69개월). 가격·누적 변화는 56번 gu_prices()·cumulative().
[지표]
- k=1~12: 강화 달 평균 change_k − 없는 달 평균 change_k (diff). 블록 12 부트스트랩(14번 blocks, 4000회, 시드 42)으로
  비교 대상 달만 남긴 연속 배열을 다시 뽑는다(완화·혼재 달을 뺀 뒤 이어 붙인 배열). share_valid를 남긴다.
- 사전 추세: 직전 3·6개월 누적 변화 pre3 = t−3→t, pre6 = t−6→t (구 평균, 같은 정의). 강화·없음 그룹 평균과 차이, 같은 블록 구간.
  (검토 반영) 종점 t는 발표월 전체 거래의 중위값이라 발표 뒤 거래가 섞인다. 그래서 발표월을 뺀 t−4→t−1, t−7→t−1을 나란히 낸다.
  초기값: 2020-01~06 기준월의 pre6(·pre3 일부)는 2019년 가격에서 시작한다. 기준월만 2020 이후로 제한한 것이다.
  민감도 '2020 이후 가격만': 시작 가격월이 2020-01 이전인 기준월을 그 창의 비교에서 뺀다.
- 직전 추세를 맞춘 비교: change_k ~ const + tight + pre3 OLS(강화·없음 달만). tight 계수와 블록 12 부트스트랩 구간,
  HAC(maxlags=k) p는 참고. 한계: pre3의 종점(발표월 가격)이 결과 change_k의 분모이기도 하다. 단일 공변량으로 국면을 분리하지 못한다.
  비교군 '없음'은 '기준월에 강화 신호가 없던 달'이다. 그 뒤 12개월 안에 강화가 오는 달도 들어 있다.
  블록·HAC는 뺀 달을 압축한 연속 배열에 적용한다(실제 달력 간격과 다를 수 있음).
- 추정 불가(한쪽 그룹이 비었거나, 구간이 유한하지 않거나, 회귀 설계의 랭크가 부족함)면 '판단 불가'로 두고 p는 결측으로 둔다.
- 판정: 구간 하한 > 0 → '강화 뒤 더 오름', 상한 < 0 → '강화 뒤 덜 오름', 0 포함 → '구분 불가'. 강화 달 5개 미만이면 '판단 불가'.
[민감도] (1) 금리 변경 달과 겹치는 강화 달(2025-02, 2025-05)을 비교에서 뺀다.
       (2) none_strict: '없음'을 정책 자료 행이 하나도 없는 달로 좁힌다(검토에서 제외된 자료만 있는 달도 뺀다).
[사전 추세 판정 문구] 발표월을 포함한 창(t−3→t, t−6→t): '발표월까지 상승폭이 더 큼/더 작음' / '구분 불가'.
       발표월을 뺀 창(t−4→t−1, t−7→t−1): '강화 전 더 오름/덜 오름' / '구분 불가'.
       강화 1~4건이면 기술용 차이는 남기고 구간·판정만 '판단 불가'(사후 결과표도 같음).
       2019년 초기 가격이 필요한 마지막 기준월: t−3→t 2020-03, t−4→t−1 2020-04, t−6→t 2020-06, t−7→t−1 2020-07.
실행: poc/.venv/bin/python -I poc/src/64_policy_tight_vs_none.py
결과: poc/out/oos2020/ policy_tight_vs_none.csv, policy_pretrend.csv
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
OUT = ROOT/'out/oos2020'
START = pd.Period('2020-01', freq='M')
RATE_OVERLAP = [pd.Period('2025-02', freq='M'), pd.Period('2025-05', freq='M')]
MIN_EVENTS = 5


def verdict(lo, hi, ok, when='뒤'):
    if not ok or not (np.isfinite(lo) and np.isfinite(hi)):
        return '판단 불가'
    if when == '발표월까지':      # 발표월 가격을 포함하는 사전 추세 창: 시간 순서('전')를 말하지 않는다
        return '발표월까지 상승폭이 더 큼' if lo > 0 else '발표월까지 상승폭이 더 작음' if hi < 0 else '구분 불가'
    return f'강화 {when} 더 오름' if lo > 0 else f'강화 {when} 덜 오름' if hi < 0 else '구분 불가'


def ci(x):
    ok = np.isfinite(x)
    return (np.quantile(x[ok], [.025, .975]) if ok.any() else (np.nan, np.nan)), float(ok.mean())


def group_diff(v, tight, idx):
    vv, tt = v[idx], tight[idx]
    nt, nn = tt.sum(1), (~tt).sum(1)
    with np.errstate(all='ignore'):
        return np.where((nt > 0) & (nn > 0), (vv*tt).sum(1)/nt - (vv*~tt).sum(1)/nn, np.nan)


def coef_tight(y, tight, pre):
    X = np.column_stack([np.ones(len(y)), tight.astype(float), pre])
    beta, _, rank, _ = np.linalg.lstsq(X, y, rcond=None)
    return beta[1] if rank == 3 and 0 < tight.sum() < len(y) else np.nan


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pm = pd.read_csv(ROOT/'out/policy_rate2020/policy_event_months.csv')
    sig = pd.Series(pm.reviewed.to_numpy(), index=pd.PeriodIndex(pm.ym, freq='M'))
    price = lag.gu_prices()
    origins = pd.period_range(START, price.index.max() - 12, freq='M')
    s = sig.reindex(origins)
    # 창 이름 → (변화, 시작 가격월)
    wins = {'t-3→t': (3, 0), 't-6→t': (6, 0), 't-4→t-1': (3, 1), 't-7→t-1': (6, 1)}
    pre_w = {w: lag.cumulative(price, origins - h - off, h).change.to_numpy() for w, (h, off) in wins.items()}
    start_w = {w: origins - h - off for w, (h, off) in wins.items()}
    pre = {3: pre_w['t-3→t'], 6: pre_w['t-6→t']}
    assert all(np.isfinite(p).all() for p in pre_w.values())

    rows, pret = [], []
    rev = pd.read_csv(ROOT/'out/policy_rate2020/policy_events_reviewed.csv')
    any_row = origins.isin(pd.PeriodIndex(rev.ym, freq='M'))
    excluded_only = origins[s.isna().to_numpy() & any_row]
    print('제외 자료만 있는 달(main에서는 없음 그룹):', ' '.join(map(str, excluded_only)))
    pd.DataFrame({'ym': excluded_only.astype(str)}).to_csv(OUT/'policy_none_excluded_only_months.csv', index=False)
    for sample in ('main', 'excl_rate_overlap', 'none_strict'):
        keep = s.isna() | s.eq('D')
        if sample == 'excl_rate_overlap':
            keep &= ~origins.isin(RATE_OVERLAP)
        if sample == 'none_strict':
            keep &= ~(s.isna() & any_row)
        keep = keep.to_numpy()
        tight = s.eq('D').to_numpy()[keep]
        ok = tight.sum() >= MIN_EVENTS and (~tight).sum() > 0
        n = keep.sum()
        idx = spec.blocks(n, 12, np.random.default_rng(42))
        months = origins[keep]
        tight_months = ' '.join(str(m) for m in months[tight])
        for w in wins:
            for price_rule in ('all', 'from_2020_only'):
                if price_rule == 'all':
                    m, tt = np.ones(n, bool), tight
                    ii = idx
                else:
                    m = (start_w[w] >= START)[keep]
                    if m.all():
                        continue
                    tt = tight[m]
                    ii = spec.blocks(int(m.sum()), 12, np.random.default_rng(42))
                v = pre_w[w][keep][m]
                okw = tt.sum() >= MIN_EVENTS and (~tt).sum() > 0
                both = tt.sum() > 0 and (~tt).sum() > 0
                d = v[tt].mean() - v[~tt].mean() if both else np.nan     # 기술용 차이는 두 집단이 있으면 남긴다
                (lo, hi), sv = ci(group_diff(v, tt, ii))
                if not okw:                                               # 5건 미만: 구간·판정만 판단 불가
                    lo = hi = np.nan
                pret.append(dict(sample=sample, window=w, includes_announce_month=wins[w][1] == 0, price_rule=price_rule,
                                 tight_n=int(tt.sum()), none_n=int((~tt).sum()),
                                 tight_mean=v[tt].mean(), none_mean=v[~tt].mean(), diff=d, lo=lo, hi=hi, share_valid=sv,
                                 tight_rise_share=(v[tt] > 0).mean(), none_rise_share=(v[~tt] > 0).mean(),
                                 verdict=verdict(lo, hi, okw, '발표월까지' if wins[w][1] == 0 else '전'), tight_months=' '.join(str(x) for x in months[m][tt])))
        p3 = pre[3][keep]
        for k in range(1, 13):
            v = lag.cumulative(price, origins, k).change.to_numpy()[keep]
            assert np.isfinite(v).all()
            d = v[tight].mean() - v[~tight].mean()
            (lo, hi), sv = ci(group_diff(v, tight, idx))
            if not ok:
                lo = hi = np.nan
            b = coef_tight(v, tight, p3)
            reps = np.array([coef_tight(v[i], tight[i], p3[i]) for i in idx])
            (blo, bhi), bsv = ci(reps)
            if not ok:
                blo = bhi = np.nan
            X = np.column_stack([np.ones(n), tight.astype(float), p3])
            full_rank = np.linalg.matrix_rank(X) == 3
            fit = sm.OLS(v, X).fit(cov_type='HAC', cov_kwds={'maxlags': k}) if full_rank else None
            rows.append(dict(sample=sample, k=k, tight_n=int(tight.sum()), none_n=int((~tight).sum()),
                             tight_mean=v[tight].mean(), none_mean=v[~tight].mean(), diff=d, diff_lo=lo, diff_hi=hi, diff_share_valid=sv,
                             tight_fall_share=(v[tight] < 0).mean(), none_fall_share=(v[~tight] < 0).mean(),
                             verdict_diff=verdict(lo, hi, ok),
                             adj_coef_tight=b, adj_lo=blo, adj_hi=bhi, adj_share_valid=bsv, adj_hac_p=float(fit.pvalues[1]) if fit is not None else np.nan,
                             adj_coef_pre3=float(fit.params[2]) if fit is not None else np.nan,
                             verdict_adj=verdict(blo, bhi, ok and full_rank and np.isfinite(b)), tight_months=tight_months))
    rows, pret = pd.DataFrame(rows), pd.DataFrame(pret)
    rows.to_csv(OUT/'policy_tight_vs_none.csv', index=False)
    pret.to_csv(OUT/'policy_pretrend.csv', index=False)
    pd.set_option('display.width', 300, 'display.max_columns', 40)
    print(pret.drop(columns='tight_months').round(3).to_string(index=False))
    print(rows.drop(columns='tight_months').round(3).to_string(index=False))
    print(rows.tight_months.unique())


if __name__ == '__main__':
    main()
