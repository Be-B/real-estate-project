"""뉴스 신호의 표본 밖 예측을 2007-01 이후 창으로 다시 돌린다 (63번의 2007 확장, 견고성 분석).

이 확장은 2020 결과를 본 뒤 정한 사후 분석이다. 아래 설계는 결과를 보기 전에 여기 고정한다(2026-12-12).
63번의 expanding()·score()·split_eval()을 그대로 부르고, 모듈의 START·EVAL_START·SPLIT_END만 바꾼다.
지표·판정·시점 규칙(기준월 t의 예측에는 s+k ≤ t 인 학습 쌍만)·부트스트랩(블록 6·12, 4,000회, 시드 42)은 63번과 같다.

[신호] poc/out/lag2007/monthly_index.csv 의 tone_tfidf, tone_ax, tone_rule 세 가지 모두(63번은 ax·rule만 썼다. 지수를 새로 고르지 않으려고 셋 다 낸다).
[시차] 63번과 같다: k ∈ {1, 3, 6, 12}(사전), k=4(2020 분석이 표본 전체를 보고 고른 값, 사후 지정).
[확장 창] 모형 change_k = a + b·tone (OLS), naive = 학습 쌍 평균. MAE 비 = MAE(모형)/MAE(naive), 1보다 작으면 개선.
  ref2020   : 학습 시작 2020-01, 평가 2023-01~ — 63번 그대로(ax·rule 행이 기존 poc/out/oos2020/news_oos_scores.csv 와 같은지 대조)
  same_eval : 학습 시작 2007-01, 평가 2023-01~ — 평가 달은 63번과 같고 학습 창만 길다
  long_eval : 학습 시작 2007-01, 평가 2010-01~ — 63번과 같은 '첫 36개월 뒤부터 평가' 규칙을 2007년 시작에 적용. 2010~2013 하락기가 평가에 들어간다
[고정 분할] 학습 구간에서 부호 기준 diff로 방향(역행/추종)을 정하고 평가 구간의 균형 일치율로 판정(63번 split_eval).
  ref2020    : 학습 2020-01~2023-12−k, 평가 2024-01~ — 63번 그대로(대조)
  same_eval  : 학습 2007-01~2023-12−k, 평가 2024-01~
  split_2019 : 학습 2007-01~2019-12−k, 평가 2020-01~ — 과거 구간에서 정한 방향이 본문 분석 기간(2020년 이후)에 맞는가
[다중비교] 창마다 점수 15행(3 지수 × 5 k)의 dm_p에 Holm(dm_p_holm15). 63번 score()가 내는 bonf10 열은 10개 검정 기준 분위(0.25%)
  그대로이므로 15개 기준보다 조금 느슨하다. 판정(verdict)은 63번과 같이 블록 12의 95% 구간으로 한다.
[한계] 분류기는 2026년 기사로 학습했다(평가 시점에 없던 정보). 2026년 tone은 교차 적합 값이다.
실행: poc/.venv/bin/python -I poc/src/78_news_oos_2007.py  (75번을 먼저 실행)
결과: poc/out/oos2007/ news_oos_predictions.csv, news_oos_scores.csv, news_split_eval.csv, replication_ref2020.csv
"""
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
o63 = import_module('63_news_oos_2020')
lag = o63.lag
OUT = ROOT/'out/oos2007'
REF = ROOT/'out/oos2020'
SIGNALS = {'tfidf': 'tone_tfidf', 'ax': 'tone_ax', 'rule': 'tone_rule'}
EXPANDING = {'ref2020': ('2020-01', '2023-01'), 'same_eval': ('2007-01', '2023-01'), 'long_eval': ('2007-01', '2010-01')}
SPLITS = {'ref2020': ('2020-01', '2023-12'), 'same_eval': ('2007-01', '2023-12'), 'split_2019': ('2007-01', '2019-12')}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    idx = pd.read_csv(ROOT/'out/lag2007/monthly_index.csv', index_col='ym')
    idx.index = pd.PeriodIndex(idx.index, freq='M')
    price = lag.gu_prices()
    last = price.index.max()
    preds, scores, splits = [], [], []
    for design, (start, eval_start) in EXPANDING.items():
        o63.START, o63.EVAL_START = pd.Period(start, freq='M'), pd.Period(eval_start, freq='M')
        rows = []
        for name, col in SIGNALS.items():
            tone = idx[col].loc[o63.START:]
            for k, role in o63.KS.items():
                ch = o63.change_series(price, k)
                assert np.isfinite(ch.to_numpy()).all()
                p = o63.expanding(tone, ch, k, last)
                assert (pd.PeriodIndex(p.train_last_outcome, freq='M') <= pd.PeriodIndex(p.t, freq='M')).all()
                assert (pd.PeriodIndex(p.train_first, freq='M') >= o63.START).all()
                preds.append(p.assign(design=design, train_start=start, signal=name, k=k, k_role=role))
                rows.append(dict(design=design, train_start=start, signal=name, k=k, k_role=role, n_train_first=int(p.n_train.iloc[0]),
                                 n_train_last=int(p.n_train.iloc[-1]), **o63.score(p, k)))
        rows = pd.DataFrame(rows)
        rows['dm_p_holm15'] = multipletests(rows.dm_p, method='holm')[1]
        scores.append(rows)
    for design, (start, split_end) in SPLITS.items():
        o63.START, o63.SPLIT_END = pd.Period(start, freq='M'), pd.Period(split_end, freq='M')
        for name, col in SIGNALS.items():
            tone = idx[col].loc[o63.START:]
            for k, role in o63.KS.items():
                ch = o63.change_series(price, k)
                splits += [dict(design=design, signal=name, k_role=role, **r) for r in o63.split_eval(tone, ch, k, last)]
    preds = pd.concat(preds, ignore_index=True)
    scores = pd.concat(scores, ignore_index=True)
    splits = pd.DataFrame(splits)
    preds.to_csv(OUT/'news_oos_predictions.csv', index=False)
    scores.to_csv(OUT/'news_oos_scores.csv', index=False)
    splits.to_csv(OUT/'news_split_eval.csv', index=False)

    # ref2020 설계의 ax·rule 행이 63번 결과와 같은가
    rep = []
    for label, mine, ref, keys in (
            ('expanding_scores', scores[(scores.design == 'ref2020') & scores.signal.isin(['ax', 'rule'])],
             pd.read_csv(REF/'news_oos_scores.csv'), ['signal', 'k']),
            ('split_eval', splits[(splits.design == 'ref2020') & splits.signal.isin(['ax', 'rule'])],
             pd.read_csv(REF/'news_split_eval.csv'), ['signal', 'k', 'rule'])):
        m = mine.merge(ref, on=keys, suffixes=('', '_ref'), validate='one_to_one')
        num = [c for c in ref.columns if c not in keys and pd.api.types.is_numeric_dtype(ref[c]) and c in mine.columns and c != 'dm_p_holm10']
        text = [c for c in ref.columns if c not in keys and c not in num and c in mine.columns]
        d = {c: float(np.nan_to_num((m[c] - m[c + '_ref']).abs().max())) for c in num}
        nan_mis = int(sum((m[c].isna() != m[c + '_ref'].isna()).sum() for c in num))
        txt_mis = int(sum((m[c].astype(str) != m[c + '_ref'].astype(str)).sum() for c in text))
        rep.append(dict(check=label, rows_mine=len(mine), rows_ref=len(ref), rows_matched=len(m), max_abs_diff=max(d.values()),
                        worst_column=max(d, key=d.get), missing_mismatch=nan_mis, text_mismatch=txt_mis,
                        match=bool(len(m) == len(ref) == len(mine) and max(d.values()) < 1e-9 and nan_mis == 0 and txt_mis == 0)))
    rep = pd.DataFrame(rep)
    rep.to_csv(OUT/'replication_ref2020.csv', index=False)

    pd.set_option('display.width', 320, 'display.max_columns', 70, 'display.max_rows', 300)
    print(f'가격 끝달 {last}')
    print(rep.to_string(index=False))
    print(scores[['design', 'signal', 'k', 'k_role', 'n_eval', 'eval_start', 'eval_end', 'n_train_first', 'mae_model', 'mae_naive', 'mae_ratio',
                  'mean_d', 'd_lo_b12', 'd_hi_b12', 'dm_p', 'dm_p_holm15', 'sign_agree', 'b_neg_share', 'b_first', 'b_last', 'verdict',
                  'hypothesis_support']].round(3).to_string(index=False))
    print(splits[['design', 'signal', 'k', 'rule', 'train_start', 'train_end', 'train_up_n', 'train_down_n', 'train_diff_sign', 'train_direction',
                  'eval_start', 'eval_end', 'eval_up_n', 'eval_down_n', 'eval_diff', 'eval_diff_lo', 'eval_diff_hi', 'eval_balanced',
                  'eval_balanced_lo', 'eval_balanced_hi', 'verdict']].round(3).to_string(index=False))


if __name__ == '__main__':
    main()
