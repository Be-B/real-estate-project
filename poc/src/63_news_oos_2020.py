"""뉴스 가설("하락 보도 우세 → 몇 개월 뒤 상대적 상승")의 표본 밖 검증 (2020-01 이후).

규칙·지표·시차 집합은 결과를 보기 전에 여기 고정한다 (reports/oos2020/spec.md 1절).

[신호] poc/out/lag2020/monthly_index.csv 의 tone_ax(주), tone_rule(비교). tone_rule 결측 달(2020-07)은 학습·평가에서 뺀다.
[가격] 56번 gu_prices()·cumulative(): 구·월 ppm2 중위값(5건 미만 결측), 구별 t→t+k 누적 변동률(%)의 구 평균 = change_k(t).
[시차] 사전 지정 k ∈ {1, 3, 6, 12}. k=4는 앞 분석이 표본 전체를 보고 고른 값이므로 '사후 지정'으로 따로 보고한다.
[시점 규칙] 기준월 t의 예측에는 s ≥ 2020-01, s+k ≤ t 인 학습 쌍 (tone_s, change_k(s))만 쓴다.

[주 방법 — 확장 창]
- 평가 기준월 t = 2023-01 ~ (가격 끝달 − k).
- 모형: 학습 쌍으로 change_k = a + b·tone OLS → 예측 a + b·tone_t.  naive: 같은 학습 쌍 change_k 평균.
- 지표
  · MAE(모형), MAE(naive), MAE 비 = MAE(모형)/MAE(naive) (<1이면 개선).
  · 방향 일치율: sign(예측−naive) 와 sign(실제−naive) 가 같은 비율 (둘 중 하나가 0이면 불일치로 센다).
  · b의 부호: 평가 시점 중 b<0(역행) 비율, 첫·마지막 시점의 b.
  · 손실 차이 d_t = |실제−naive| − |실제−모형| (양수면 모형이 낫다). 평균 d의 블록 부트스트랩 구간(블록 6·12, 4000회, 시드 42, 14번 blocks).
  · Diebold-Mariano(참고): d_t를 상수에 OLS, HAC(Newey-West, maxlags=k). dm_p는 표준정규 근사 양측 p다(유한표본 t 검정이 아님).
    같은 통계량을 t(n−1)에 대어 본 dm_p_t도 함께 적는다. naive는 기울기 0인 중첩 모형이고 평가열이 짧아 어느 쪽도 정확히 교정된 p가 아니다.
  · 블록 구간 한계: 블록 12는 33~44개월 평가열을 3~4개 블록으로 채우며 끝과 시작을 순환 연결한다. 4000회는 모의 반복 수이지 독립 평가 기간 수가 아니다.
  · 다중비교 민감도(검토 반영, 판정은 바꾸지 않음): 10개 점수 행(2 지수 × 5 k)의 dm_p에 Holm(dm_p_holm10),
    같은 손실 차이로 Bonferroni 백분위 구간(0.25%/99.75%, 블록 6·12; 꼬리당 약 10회)과 그 판정.
- 판정(블록 12 기준): 평균 d 구간 하한 > 0 → '통했다(naive보다 나음)', 상한 < 0 → '나빠졌다', 0 포함 → '구분 불가'.
  가설 지지(hypothesis_support): 판정이 '통했다'이고 평가 시점 중 b<0 비율 ≥ 0.8일 때만 '지지'. '통했다'인데 b<0 비율 < 0.8이면
  '예측력은 있으나 역행 아님', 그 밖은 '지지 안 됨'. 확장 창은 고정 규칙이 아니라 '매 시점 다시 추정하는 절차'를 검증한다.
  고정 규칙 검증은 아래 고정 분할이 주 답이다.

[보조 — 고정 분할]
- 규칙 선택: 기준월 s가 2020-01 ~ 2023-12−k (즉 s+k ≤ 2023-12). 부호 기준(tone>0 상승 우세, tone<0 하락 우세)으로
  56번 stats()의 diff(상승 우세 평균 − 하락 우세 평균)를 구해 diff<0이면 '역행', diff≥0이면 '추종'으로 방향을 고정한다.
  (학습 구간에서 상승·하락 우세가 각각 5개 미만이면 방향을 정하지 않는다.)
- 평가: 기준월 2024-01 ~ (가격 끝달 − k). 균형 일치율(상승 우세 뒤 상승·하락 우세 뒤 하락 비율의 평균)과 diff, 블록 12 부트스트랩(4000회, 시드 42).
  학습 방향이 '역행'이면 균형 일치율 구간 상한 < 0.5일 때 '통했다', 하한 > 0.5면 '반대로 갔다', 0.5 포함이면 '구분 불가'.
  '추종'이면 그 반대. 평가 구간 하락(또는 상승) 우세 달이 5개 미만이면 '판단 불가'.
- 민감도(판단 불가일 때도 같이 냄): 학습 기준월 tone의 1/3·2/3 분위를 경계로 평가 구간을 상·하위로 나눈 같은 지표.
  방향은 부호 기준 학습 결과를 그대로 쓴다(3분위 학습 diff는 참고 열로만 남긴다).

[한계 — 이번 작업에서 없애지 않음] ax 분류기는 2026년 기사로 학습했다(평가 시점에 없던 정보). 2026년 tone은 교차 적합 값이다. 평가 구간이 짧다.
실행: poc/.venv/bin/python -I poc/src/63_news_oos_2020.py
결과: poc/out/oos2020/ news_oos_predictions.csv, news_oos_scores.csv, news_split_eval.csv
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
EVAL_START = pd.Period('2023-01', freq='M')
SPLIT_END = pd.Period('2023-12', freq='M')
KS = {1: '사전', 3: '사전', 6: '사전', 12: '사전', 4: '사후 지정'}
SIGNALS = {'ax': 'tone_ax', 'rule': 'tone_rule'}
MIN_EVENTS = 5


def change_series(price, k):
    origins = pd.period_range(START, price.index.max() - k, freq='M')
    return lag.cumulative(price, origins, k).change


def boot_mean(x, length, q=(.025, .975)):
    idx = spec.blocks(len(x), length, np.random.default_rng(42))
    return np.quantile(x[idx].mean(1), q)


def expanding(tone, ch, k, last):
    rows = []
    for t in pd.period_range(EVAL_START, last - k, freq='M'):
        if pd.isna(tone.get(t)):
            continue
        s = pd.period_range(START, t - k, freq='M')
        train = pd.DataFrame({'tone': tone.reindex(s), 'y': ch.reindex(s)}).dropna()
        fit = sm.OLS(train.y, sm.add_constant(train.tone)).fit()
        a, b = fit.params['const'], fit.params['tone']
        last_out = train.index.max() + k
        assert last_out <= t                      # 시점 규칙: 학습 쌍의 결과월 ≤ t
        rows.append(dict(t=str(t), n_train=len(train), train_first=str(train.index.min()), train_last_outcome=str(last_out), tone=tone[t], a=a, b=b, pred=a + b*tone[t],
                         naive=train.y.mean(), actual=ch[t]))
    return pd.DataFrame(rows)


def score(p, k):
    e_m, e_n = (p.actual - p.pred).abs(), (p.actual - p.naive).abs()
    d = (e_n - e_m).to_numpy()
    agree = (np.sign(p.pred - p.naive) == np.sign(p.actual - p.naive)) & (p.pred != p.naive) & (p.actual != p.naive)
    dm = sm.OLS(d, np.ones(len(d))).fit(cov_type='HAC', cov_kwds={'maxlags': k})
    lo6, hi6 = boot_mean(d, 6)
    lo12, hi12 = boot_mean(d, 12)
    blo6, bhi6 = boot_mean(d, 6, (.0025, .9975))
    blo12, bhi12 = boot_mean(d, 12, (.0025, .9975))
    from scipy import stats as st
    dm_p_t = float(2*st.t.sf(abs(dm.tvalues[0]), len(d) - 1))
    return dict(n_eval=len(p), eval_start=p.t.iloc[0], eval_end=p.t.iloc[-1], mae_model=e_m.mean(), mae_naive=e_n.mean(),
                mae_ratio=e_m.mean()/e_n.mean(), mean_d=d.mean(), d_lo_b6=lo6, d_hi_b6=hi6, d_lo_b12=lo12, d_hi_b12=hi12,
                dm_p=float(dm.pvalues[0]), dm_p_t=dm_p_t,
                d_lo_b6_bonf10=blo6, d_hi_b6_bonf10=bhi6, d_lo_b12_bonf10=blo12, d_hi_b12_bonf10=bhi12,
                verdict_b6_bonf10='통했다' if blo6 > 0 else '나빠졌다' if bhi6 < 0 else '구분 불가',
                verdict_b12_bonf10='통했다' if blo12 > 0 else '나빠졌다' if bhi12 < 0 else '구분 불가', sign_agree=agree.mean(), b_neg_share=(p.b < 0).mean(), b_first=p.b.iloc[0], b_last=p.b.iloc[-1],
                b_min=p.b.min(), b_max=p.b.max(),
                verdict=(v := '통했다' if lo12 > 0 else '나빠졌다' if hi12 < 0 else '구분 불가'),
                hypothesis_support=('지지' if v == '통했다' and (p.b < 0).mean() >= .8 else
                                    '예측력은 있으나 역행 아님' if v == '통했다' else '지지 안 됨'))


def split_eval(tone, ch, k, last):
    tr = pd.period_range(START, SPLIT_END - k, freq='M')
    ev = pd.period_range(SPLIT_END + 1, last - k, freq='M')
    out = []
    t_tr, c_tr = tone.reindex(tr), ch.reindex(tr)
    ok = t_tr.notna().to_numpy()
    lo_q, hi_q = t_tr.quantile([1/3, 2/3])
    sign_up, sign_dn = t_tr.gt(0).to_numpy(), t_tr.lt(0).to_numpy()
    sign_est = lag.stats(c_tr.to_numpy()[ok], sign_up[ok], sign_dn[ok])
    sign_ok = sign_up[ok].sum() >= MIN_EVENTS and sign_dn[ok].sum() >= MIN_EVENTS
    direction = ('역행' if sign_est['diff'] < 0 else '추종') if sign_ok else '판단 불가'   # 두 행 모두 부호 기준 방향
    for rule in ('sign', 'tertile_train'):
        if rule == 'sign':
            up_tr, dn_tr = t_tr.gt(0).to_numpy(), t_tr.lt(0).to_numpy()
        else:
            up_tr, dn_tr = t_tr.ge(hi_q).to_numpy(), t_tr.le(lo_q).to_numpy()
        est_tr = lag.stats(c_tr.to_numpy()[ok], up_tr[ok], dn_tr[ok])
        train_ok = sign_ok
        t_ev, c_ev = tone.reindex(ev), ch.reindex(ev)
        m = t_ev.notna().to_numpy()
        v = c_ev.to_numpy()[m]
        if rule == 'sign':
            up, dn = t_ev.gt(0).to_numpy()[m], t_ev.lt(0).to_numpy()[m]
        else:
            up, dn = t_ev.ge(hi_q).to_numpy()[m], t_ev.le(lo_q).to_numpy()[m]
        est = lag.stats(v, up, dn)
        idx = spec.blocks(len(v), 12, np.random.default_rng(42))
        rep = lag.stats(v[idx], up[idx], dn[idx])
        ci = {mm: np.nanquantile(rep[mm], [.025, .975]) if np.isfinite(rep[mm]).any() else (np.nan, np.nan) for mm in ('diff', 'agree_balanced')}
        sv = float(np.isfinite(rep['agree_balanced']).mean())
        ev_ok = up.sum() >= MIN_EVENTS and dn.sum() >= MIN_EVENTS
        lo, hi = ci['agree_balanced']
        if not (ev_ok and train_ok):
            verdict = '판단 불가'
        elif direction == '역행':
            verdict = '통했다' if hi < .5 else '반대로 갔다' if lo > .5 else '구분 불가'
        else:
            verdict = '통했다' if lo > .5 else '반대로 갔다' if hi < .5 else '구분 불가'
        out.append(dict(k=k, rule=rule, role='주' if rule == 'sign' else '민감도', train_start=str(tr[0]), train_end=str(tr[-1]),
                        train_up_n=int(up_tr[ok].sum()), train_down_n=int(dn_tr[ok].sum()), train_diff_this_rule=float(est_tr['diff']),
                        train_diff_sign=float(sign_est['diff']),
                        train_direction=direction, tertile_lo=lo_q, tertile_hi=hi_q,
                        eval_start=str(ev[0]), eval_end=str(ev[-1]), eval_months=int(m.sum()), eval_up_n=int(up.sum()), eval_down_n=int(dn.sum()),
                        eval_up_mean=float(est['up_mean']), eval_down_mean=float(est['down_mean']), eval_diff=float(est['diff']),
                        eval_diff_lo=ci['diff'][0], eval_diff_hi=ci['diff'][1],
                        eval_agree_up=float(est['agree_up']), eval_agree_down=float(est['agree_down']), eval_balanced=float(est['agree_balanced']),
                        eval_balanced_lo=lo, eval_balanced_hi=hi, share_valid=sv, eval_base_rise=float(est['base_rise']), verdict=verdict))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    idx = pd.read_csv(ROOT/'out/lag2020/monthly_index.csv', index_col='ym')
    idx.index = pd.PeriodIndex(idx.index, freq='M')
    price = lag.gu_prices()
    last = price.index.max()
    preds, scores, splits = [], [], []
    for name, col in SIGNALS.items():
        tone = idx[col]
        for k, role in KS.items():
            ch = change_series(price, k)
            assert np.isfinite(ch.to_numpy()).all()
            p = expanding(tone, ch, k, last)
            assert (pd.PeriodIndex(p.train_last_outcome, freq='M') <= pd.PeriodIndex(p.t, freq='M')).all()
            preds.append(p.assign(signal=name, k=k, k_role=role))
            scores.append(dict(signal=name, k=k, k_role=role, **score(p, k)))
            splits += [dict(signal=name, k_role=role, **r) for r in split_eval(tone, ch, k, last)]
    preds = pd.concat(preds, ignore_index=True)
    preds.to_csv(OUT/'news_oos_predictions.csv', index=False)
    scores = pd.DataFrame(scores)
    from statsmodels.stats.multitest import multipletests
    scores['dm_p_holm10'] = multipletests(scores.dm_p, method='holm')[1]
    scores.to_csv(OUT/'news_oos_scores.csv', index=False)
    splits = pd.DataFrame(splits)
    splits.to_csv(OUT/'news_split_eval.csv', index=False)
    pd.set_option('display.width', 300, 'display.max_columns', 60)
    print(f'가격 끝달 {last}')
    print(scores.round(3).to_string(index=False))
    print(splits.round(3).to_string(index=False))


if __name__ == '__main__':
    main()
