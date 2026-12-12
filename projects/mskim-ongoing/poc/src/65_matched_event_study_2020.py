"""같은 단지·면적 가격(구성 보정)으로 다시 본 신호 사건연구 (2020-01 이후). 정의는 실행 전에 여기 고정한다.

근거: reports/ds_expert_review/review.md 1절 ('같은 단지·면적 가격으로 바꾸면 뉴스 4개월 결과의 부호가 바뀐다').

[기준월] 2020-01 ~ 2025-09 (69개월). 56번 gu_prices() 가격 끝달(2026-09) − 12. k = 1~12.
[신호] (모든 가격 지표에 같은 그룹을 쓴다)
  - ax   : lag2020/monthly_index.csv tone_ax. > 0 상승(U), < 0 하락(D), 0은 어느 그룹도 아님 (주).
  - rule : 같은 파일 tone_rule, 같은 부호 규칙. 결측 달(방향 기사 없음)은 어느 그룹도 아님 (비교).
  - rate : policy_rate2020/rate_events.csv의 signal(U=인하, D=인상) 사건월. 나머지 달은 그룹 없음.
[가격 지표] 모두 구별 t→t+k 변동률(%)을 같은 달의 구끼리 동일 가중 평균한다.
  (A) 원 분석: 56번 gu_prices()·cumulative() 그대로. 구·월 ppm2 중위값(거래 5건 미만 결측), 100·(P[t+k]/P[t]−1).
  (C) 짝 지표: 16_matched_prices.py:21–29 방식. trades_clean의 (gu, dong, 단지명, area, ym)별 ppm2 중위값을 만들고,
      같은 (gu, dong, 단지명, area)가 t와 t+k에 모두 있으면 짝 하나. 짝 수익률 100·(m[t+k]/m[t]−1)의 구 안 중앙값.
      구의 짝이 5개 이상일 때만 그 구·기준월을 쓴다.
  (B) A와 같은 구 중위가 변동률을, C를 쓴 구·기준월 셀에만 남긴 것.
  공통 셀 S(k) = A 변동률이 있고(두 끝 달 거래 5건 이상) C 짝이 5개 이상인 구·기준월. B와 C는 정확히 S(k)를 쓴다
  (리뷰의 '완전히 같은 구·월'). 진단(재현 차이를 설명하는 용도): C를 A 조건 없이 짝 5개 이상만으로 만든 C_any.
  어떤 달에 쓸 구가 하나도 없으면 그 달의 값은 결측이고, 그 지표·k에서는 사건·추세 계산에서 빠진다(사건 수를 따로 기록).
[지표] 56번 stats()와 같은 정의: up_mean, down_mean, diff, agree_up, agree_down, agree_all, agree_balanced, base_rise.
  결측 달을 뺀 마스크로 계산한다(base_rise 분모도 값이 있는 달).
  구간: 14번 blocks(n, 12, rng(42)) 순환 월 블록 12, 4000회, 2.5·97.5% 분위(nanquantile), share_valid 기록.
[판정] policy_rate2020과 같다: 균형 일치율 블록 12 구간 하한 > 0.5 → 추종, 상한 < 0.5 → 역행, 그 밖 구분 불가.
  U 또는 D 사건(값이 있는 달)이 5건 미만이면 판단 불가. diff 구간은 함께 보고만 한다.
[재현 확인] 리뷰 1절 표의 ax·k=4 값: A up +2.42 / down +5.66 / diff −3.24 / 균형 32.8% [19.7, 42.6],
  B +2.55 / +4.63 / −2.08 / 39.3% [26.4, 51.8], C +3.39 / +0.83 / +2.56 / 54.7% [38.9, 65.7],
  diff 구간 A [−7.32, −0.86], C [−1.88, +4.96], C 사용 셀 1,475 / 1,725, 달별 구 3~25.
  A는 lag2020/event_months.csv(ax, k별 change)와 최대 절대차도 본다. 소수 둘째 자리(%p)·셋째 자리(비율)에서 같으면 '재현'.
[한 달치 반응] 신호 s_t 와 한 달치 변화 r(t+k−1 → t+k)의 피어슨 상관, k=1~12, 가격 지표 A·C.
  A 한 달치: 구 중위가 두 달 모두 5건 이상인 구의 변동률 평균. C 한 달치: 연속 두 달 공통 짝 5개 이상인 구의 짝 중앙값 평균.
  s_t: ax·rule은 tone 값(rule 결측 달 제외), rate는 인하 +1 / 인상 −1 / 그 밖 0. 양(+)의 상관 = 신호 방향으로 움직임.
  구간: (s, r) 쌍을 블록 12로 4000회 재추출한 상관의 2.5·97.5% 분위.
[검토 반영 추가 정의 (reports/matched_price2020/codex_review.md, 2026-12-06; 재실행 전에 고정)]
  - 분해(검토 1): S(k)의 같은 셀에서 B→C 사이 두 단계를 더 만든다.
    D1 = 공통 묶음(두 끝 달 모두 거래된 키)에 속한 모든 거래의 구 안 ppm2 중위가 두 개의 비, 100·(중위[t+k]/중위[t]−1).
    D2 = 공통 묶음별 월 중위가의 구 안 중앙값(묶음 동등가중) 두 개의 비. C = 짝 수익률의 구 안 중앙값.
    결과는 같은 지표 계산(event_study_by_price.csv의 price=D1·D2)에 넣는다. 원인 분해가 아니라 단계별 기술이다.
  - 지표 간 대비: 같은 블록 인덱스(rng 42)로 함께 재추출한 diff 차이(C−B, C−A, B−A, D1−B, D2−D1, C−D2)의
    2.5·97.5% 분위 → price_contrasts.csv.
  - 금리 균형 일치율 진단: 반복마다 U 또는 D가 빈 반복 수(구간에서 제외됨)와, 정확히 0.5인 반복 수·그때 U 추출 건수
    범위 → rate_balanced_diagnostics.csv.
  - 한 달치 반응: 블록은 69개월 달력 위에서 뽑고 반복마다 결측 쌍을 지운다(규칙 지수 2020-07). 신호 집단(U/무신호/D)별
    한 달치 평균도 기록 → monthly_response_groups.csv. 상관은 세 집단을 함께 쓴 값이다.
  - 연식: 04번 age = 거래연도 − 건축년도에서 건축년도를 되살려, 사용 짝 중 두 끝 달 건축년도 범위가 겹치지 않는 짝 수
    → age_mismatch_pairs.csv.
  - 자동 검사: 69개 월 키·유효 마스크 일치, B·C 커버리지(1,475/1,725, 3~25개 구), B·C 같은 셀을 match에 넣는다.
실행: poc/.venv/bin/python -I poc/src/65_matched_event_study_2020.py
결과: poc/out/matched2020/ replication_check.csv, event_study_by_price.csv, intervals_by_price.csv,
      monthly_response.csv, coverage_by_k.csv, (검토 반영) price_contrasts.csv, rate_balanced_diagnostics.csv,
      monthly_response_groups.csv, age_mismatch_pairs.csv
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
OUT = ROOT/'out/matched2020'
START = pd.Period('2020-01', freq='M')
KS = range(1, 13)
MIN_PAIRS = 5
MIN_EVENTS = 5
KEYS = ['gu', 'dong', '단지명', 'area']
REVIEW = {'A': (2.42, 5.66, -3.24, .328, .197, .426), 'B': (2.55, 4.63, -2.08, .393, .264, .518),
          'C': (3.39, 0.83, 2.56, .547, .389, .657)}
REVIEW_DIFF_CI = {'A': (-7.32, -0.86), 'C': (-1.88, 4.96)}


def cell_medians():
    t = pd.read_parquet(ROOT/'data/proc/trades_clean.parquet', columns=KEYS + ['ym', 'ppm2'])
    m = t.groupby(KEYS + ['ym'], as_index=False).ppm2.median()
    m['ym'] = pd.PeriodIndex(m.ym, freq='M')
    return m


def pair_frame(cells, starts, k):
    now = cells[cells.ym.isin(starts)]
    later = cells[cells.ym.isin(starts + k)].copy()
    later['ym'] = later.ym - k
    p = now.merge(later, on=KEYS + ['ym'], suffixes=('', '_f'), validate='one_to_one')
    p['r'] = 100*(p.ppm2_f/p.ppm2 - 1)
    return p


def matched(cells, starts, k, gus):
    """시작월 집합 starts에서 t→t+k 짝 수익률의 구 안 중앙값(짝 5개 미만 NaN)과 짝 수(구 × 시작월)."""
    p = pair_frame(cells, starts, k)
    g = p.groupby(['ym', 'gu']).r.agg(['median', 'size'])
    med = g['median'].where(g['size'] >= MIN_PAIRS).unstack().reindex(index=starts, columns=gus)
    n = g['size'].unstack().reindex(index=starts, columns=gus).fillna(0)
    return med, n


def trades_keyed():
    t = pd.read_parquet(ROOT/'data/proc/trades_clean.parquet', columns=KEYS + ['ym', 'ppm2', 'age'])
    t['built'] = t.ym.str[:4].astype(int) - t.age          # 04번: age = 거래연도 − 건축년도
    t['ym'] = pd.PeriodIndex(t.ym, freq='M')
    return t


def decomposition(trades, cells, starts, k, gus):
    """(검토 반영) B→C 사이의 단계. 같은 공통 묶음(두 끝 달 모두 거래된 키) 집합을 쓴다.
    D1: 공통 묶음에 속한 모든 거래의 구 안 월 중위가 두 개의 비. D2: 묶음 중위가들의 구 안 중앙값(묶음 동등가중) 두 개의 비.
    또 건축년도 범위가 두 끝 달에서 겹치지 않는 짝 표시를 돌려준다."""
    p = pair_frame(cells, starts, k)[KEYS + ['ym', 'ppm2', 'ppm2_f']]
    key = p[KEYS + ['ym']]
    now = trades.merge(key, on=KEYS + ['ym'])
    lat = trades.assign(ym=trades.ym - k).merge(key, on=KEYS + ['ym'])
    d1 = 100*(lat.groupby(['ym', 'gu']).ppm2.median()/now.groupby(['ym', 'gu']).ppm2.median() - 1)
    d2 = 100*(p.groupby(['ym', 'gu']).ppm2_f.median()/p.groupby(['ym', 'gu']).ppm2.median() - 1)
    shape = lambda s: s.unstack().reindex(index=starts, columns=gus)
    bn = now.groupby(KEYS + ['ym']).built.agg(['min', 'max'])
    bl = lat.groupby(KEYS + ['ym']).built.agg(['min', 'max'])
    b = bn.join(bl, lsuffix='_now', rsuffix='_later').reset_index()
    b['age_mismatch'] = (b.max_now < b.min_later) | (b.max_later < b.min_now)
    return shape(d1), shape(d2), b[KEYS + ['ym', 'age_mismatch']]


def gu_return(price, starts, k):
    now = price.reindex(starts).to_numpy()
    later = price.reindex(starts + k).to_numpy()
    return pd.DataFrame(100*(later/now - 1), index=starts, columns=price.columns)


def row_mean(df):
    a = df.to_numpy()
    with np.errstate(all='ignore'):
        return np.nanmean(a, axis=1), np.isfinite(a).sum(1)


def mstats(v, up, down):
    """56번 stats()를 결측 달 마스크로 감싼다."""
    valid = np.isfinite(v)
    v0 = np.where(valid, v, 0.0)
    up, down = up & valid, down & valid
    est = lag.stats(v0, up, down)
    rise = (v0 > 0).astype(float)
    c = valid.sum(-1)
    est['base_rise'] = np.where(c > 0, (rise*valid).sum(-1)/np.maximum(c, 1), np.nan)
    return est


def verdict(lo, hi, ok):
    if not ok or not np.isfinite(lo):
        return '판단 불가'
    return '추종' if lo > .5 else '역행' if hi < .5 else '구분 불가'


def signals(origins):
    idx = pd.read_csv(ROOT/'out/lag2020/monthly_index.csv', index_col='ym')
    idx.index = pd.PeriodIndex(idx.index, freq='M')
    rate = pd.read_csv(ROOT/'out/policy_rate2020/rate_events.csv')
    rs = pd.Series(rate.signal.to_numpy(), index=pd.PeriodIndex(rate.ym, freq='M')).reindex(origins)
    out = {}
    for name, col in (('ax', 'tone_ax'), ('rule', 'tone_rule')):
        t = idx[col].reindex(origins)
        out[name] = (t.gt(0).to_numpy(), t.lt(0).to_numpy(), t)
    out['rate'] = (rs.eq('U').to_numpy(), rs.eq('D').to_numpy(),
                   pd.Series(np.where(rs.eq('U'), 1.0, np.where(rs.eq('D'), -1.0, 0.0)), index=origins))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    price = lag.gu_prices()
    origins = pd.period_range(START, price.index.max() - 12, freq='M')
    assert len(origins) == 69
    gus = price.columns
    cells = cell_medians()
    trades = trades_keyed()
    sig = signals(origins)

    series, coverage, age_rows = {}, [], []
    for k in KS:
        A = gu_return(price, origins, k)
        Cm, npairs = matched(cells, origins, k, gus)
        S = A.notna() & Cm.notna()
        B, C = A.where(S), Cm.where(S)
        D1, D2, bmis = decomposition(trades, cells, origins, k, gus)
        D1, D2 = D1.where(S), D2.where(S)
        assert D1.notna().equals(S) and D2.notna().equals(S)
        Sl = S.copy()
        Sl.index.name, Sl.columns.name = 'ym', 'gu'
        used_pairs = bmis.merge(Sl.stack().rename('s').reset_index(), on=['ym', 'gu'])
        used_pairs = used_pairs[used_pairs.s]
        age_rows.append(dict(k=k, used_pairs=len(used_pairs), age_range_disjoint_pairs=int(used_pairs.age_mismatch.sum())))
        for name, df in (('A', A), ('B', B), ('D1', D1), ('D2', D2), ('C', C), ('C_any', Cm)):
            v, nd = row_mean(df)
            series[(name, k)] = (v, nd)
            used = df.notna()
            coverage.append(dict(price=name, k=k, possible_cells=int(df.size), used_cells=int(used.to_numpy().sum()),
                                 months_with_value=int(np.isfinite(v).sum()), min_districts=int(nd[np.isfinite(v)].min()) if np.isfinite(v).any() else 0,
                                 max_districts=int(nd.max()),
                                 pairs_in_used_cells=int(npairs.where(used).sum().sum()) if name in ('C', 'C_any') else np.nan))
    pd.DataFrame(coverage).to_csv(OUT/'coverage_by_k.csv', index=False)

    pd.DataFrame(age_rows).to_csv(OUT/'age_mismatch_pairs.csv', index=False)

    rows, iv, reps_diff, est_diff, diag = [], [], {}, {}, []
    for sname, (up, down, _) in sig.items():
        for pname in ('A', 'B', 'D1', 'D2', 'C', 'C_any'):
            for k in KS:
                v, nd = series[(pname, k)]
                valid = np.isfinite(v)
                nu, ndn = int((up & valid).sum()), int((down & valid).sum())
                est = mstats(v, up, down)
                idx = spec.blocks(len(v), 12, np.random.default_rng(42))
                rep = mstats(v[idx], up[idx], down[idx])
                reps_diff[(sname, pname, k)], est_diff[(sname, pname, k)] = rep['diff'], est['diff']
                if sname == 'rate' and pname in ('A', 'B', 'C'):
                    upi, dni = (up & valid)[idx], (down & valid)[idx]
                    empty = (upi.sum(1) == 0) | (dni.sum(1) == 0)
                    half = ~empty & np.isclose(rep['agree_balanced'], .5)
                    diag.append(dict(signal=sname, price=pname, k=k, reps=len(idx), empty_group_reps=int(empty.sum()),
                                     valid_reps=int((~empty).sum()), balanced_eq_half=int(half.sum()),
                                     half_with_up_agree_1_down_agree_0=int((half & np.isclose(rep['agree_up'], 1) & np.isclose(rep['agree_down'], 0)).sum()),
                                     half_up_draws_min=int(upi.sum(1)[half].min()) if half.any() else np.nan,
                                     half_up_draws_max=int(upi.sum(1)[half].max()) if half.any() else np.nan,
                                     agree_up_point=float(est['agree_up']), up_rise=int(round(est['agree_up']*nu)), up_n=nu,
                                     down_fall=int(round(est['agree_down']*ndn)), down_n=ndn))
                ok = nu >= MIN_EVENTS and ndn >= MIN_EVENTS
                ci = {}
                for m, x in est.items():
                    r = rep[m]
                    good = np.isfinite(r)
                    lo, hi = np.nanquantile(r, [.025, .975]) if good.any() else (np.nan, np.nan)
                    ci[m] = (lo, hi)
                    iv.append(dict(signal=sname, price=pname, k=k, metric=m, estimate=float(x), lo=lo, hi=hi, share_valid=float(good.mean())))
                rows.append(dict(signal=sname, price=pname, k=k, months=int(valid.sum()), up_n=nu, down_n=ndn,
                                 min_districts=int(nd[valid].min()) if valid.any() else 0,
                                 **{m: float(x) for m, x in est.items()},
                                 diff_lo=ci['diff'][0], diff_hi=ci['diff'][1],
                                 balanced_lo=ci['agree_balanced'][0], balanced_hi=ci['agree_balanced'][1],
                                 verdict=verdict(*ci['agree_balanced'], ok)))
    rows, iv = pd.DataFrame(rows), pd.DataFrame(iv)
    rows.to_csv(OUT/'event_study_by_price.csv', index=False)
    iv.to_csv(OUT/'intervals_by_price.csv', index=False)
    pd.DataFrame(diag).to_csv(OUT/'rate_balanced_diagnostics.csv', index=False)

    # (검토 반영) 같은 블록으로 함께 재추출한 지표 간 diff 차이
    con = []
    for sname in sig:
        for a, b in (('C', 'B'), ('C', 'A'), ('B', 'A'), ('D1', 'B'), ('D2', 'D1'), ('C', 'D2')):
            for k in KS:
                d = reps_diff[(sname, a, k)] - reps_diff[(sname, b, k)]
                good = np.isfinite(d)
                lo, hi = np.nanquantile(d, [.025, .975])
                con.append(dict(signal=sname, contrast=f'{a}-{b}', k=k, estimate=est_diff[(sname, a, k)] - est_diff[(sname, b, k)],
                                lo=lo, hi=hi, share_valid=float(good.mean())))
    pd.DataFrame(con).to_csv(OUT/'price_contrasts.csv', index=False)

    # 재현 확인 (ax, k=4)
    em = pd.read_csv(ROOT/'out/lag2020/event_months.csv')
    rep_rows = []
    for k in KS:
        sub = em[(em['index'] == 'ax') & (em.k == k)]
        ref = sub.set_index('ym').change.reindex(origins.astype(str)).to_numpy()
        mine = series[('A', k)][0]
        keys_ok = sorted(sub.ym) == list(origins.astype(str))
        mask_ok = bool((np.isfinite(ref) == np.isfinite(mine)).all())
        mad = float(np.nanmax(np.abs(mine - ref)))
        rep_rows.append(dict(check='A_vs_lag2020_event_months', price='A', k=k, max_abs_diff=mad,
                             month_keys_match=keys_ok, valid_mask_match=mask_ok, match=keys_ok and mask_ok and mad < 1e-9))
    r4 = rows[(rows.signal == 'ax') & (rows.k == 4)].set_index('price')
    cov4 = pd.DataFrame(coverage).query('k == 4').set_index('price')
    for p, (u, d, df_, b, blo, bhi) in REVIEW.items():
        x = r4.loc[p]
        got = (round(x.up_mean, 2), round(x.down_mean, 2), round(x['diff'], 2), round(x.agree_balanced, 3), round(x.balanced_lo, 3), round(x.balanced_hi, 3))
        rec = dict(check='review_table_k4', price=p, review_up=u, got_up=got[0], review_down=d, got_down=got[1], review_diff=df_, got_diff=got[2],
                   review_balanced=b, got_balanced=got[3], review_bal_lo=blo, got_bal_lo=got[4], review_bal_hi=bhi, got_bal_hi=got[5],
                   got_diff_lo=round(x.diff_lo, 2), got_diff_hi=round(x.diff_hi, 2),
                   review_diff_lo=REVIEW_DIFF_CI.get(p, (np.nan, np.nan))[0], review_diff_hi=REVIEW_DIFF_CI.get(p, (np.nan, np.nan))[1],
                   used_cells=int(cov4.loc[p, 'used_cells']), possible_cells=int(cov4.loc[p, 'possible_cells']),
                   min_districts=int(cov4.loc[p, 'min_districts']), max_districts=int(cov4.loc[p, 'max_districts']))
        tgt = (u, d, df_, b, blo, bhi)
        cov_ok = rec['possible_cells'] == 1725 and (
            (rec['used_cells'], rec['min_districts'], rec['max_districts']) == (1475, 3, 25) if p in ('B', 'C') else True)
        rec['coverage_match'] = cov_ok
        rec['match'] = all(abs(g - t) < 1e-9 for g, t in zip(got, tgt)) and cov_ok and \
            (p not in REVIEW_DIFF_CI or (rec['got_diff_lo'] == REVIEW_DIFF_CI[p][0] and rec['got_diff_hi'] == REVIEW_DIFF_CI[p][1]))
        rep_rows.append(rec)
    same_mask = all(np.array_equal(np.isfinite(series[('B', k)][0]), np.isfinite(series[('C', k)][0])) and
                    np.array_equal(series[('B', k)][1], series[('C', k)][1]) for k in KS)
    rep_rows.append(dict(check='B_C_same_district_months_all_k', match=same_mask))
    pd.DataFrame(rep_rows).to_csv(OUT/'replication_check.csv', index=False)

    # 한 달치 반응
    mr = []
    months_all = pd.period_range(START, price.index.max(), freq='M')
    oneA = gu_return(price, months_all, 1)
    oneC, _ = matched(cells, months_all, 1, gus)
    one = {'A': pd.Series(row_mean(oneA)[0], index=months_all), 'C': pd.Series(row_mean(oneC)[0], index=months_all)}
    grp = []
    for sname, (up, down, s) in sig.items():
        for pname, r1 in one.items():
            for k in KS:
                y = r1.reindex(origins + k - 1).to_numpy()
                x = s.to_numpy(dtype=float)
                ok = np.isfinite(x) & np.isfinite(y)
                r = np.corrcoef(x[ok], y[ok])[0, 1]
                # 69개월 달력에서 블록을 뽑은 뒤 각 반복에서 결측 쌍을 지운다(검토 7).
                idx = spec.blocks(len(x), 12, np.random.default_rng(42))
                reps = []
                with np.errstate(all='ignore'):
                    for i in idx:
                        m = ok[i]
                        reps.append(np.corrcoef(x[i][m], y[i][m])[0, 1] if m.sum() > 2 else np.nan)
                reps = np.array(reps)
                lo, hi = np.nanquantile(reps, [.025, .975])
                for g, gm in (('up', up), ('none', ~up & ~down), ('down', down)):
                    mm = gm & np.isfinite(y)
                    grp.append(dict(signal=sname, price=pname, k=k, group=g, months=int(mm.sum()), mean_one_month=float(y[mm].mean()) if mm.any() else np.nan))
                mr.append(dict(signal=sname, price=pname, k=k, months=int(ok.sum()), corr=r, lo=lo, hi=hi,
                               share_valid=float(np.isfinite(reps).mean()),
                               reading='신호 방향' if lo > 0 else '반대 방향' if hi < 0 else '구분 불가'))
    pd.DataFrame(mr).to_csv(OUT/'monthly_response.csv', index=False)
    pd.DataFrame(grp).to_csv(OUT/'monthly_response_groups.csv', index=False)

    pd.set_option('display.width', 250, 'display.max_columns', 40)
    print(pd.DataFrame(rep_rows).to_string())
    print(rows[rows.price != 'C_any'][['signal', 'price', 'k', 'up_n', 'down_n', 'up_mean', 'down_mean', 'diff', 'diff_lo', 'diff_hi',
                                       'agree_balanced', 'balanced_lo', 'balanced_hi', 'verdict']].round(3).to_string())
    print(pd.DataFrame(mr).round(3).to_string())
    print(pd.DataFrame(coverage).to_string())


if __name__ == '__main__':
    main()
