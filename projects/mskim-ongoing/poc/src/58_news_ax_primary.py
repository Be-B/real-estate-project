"""뉴스 시차 결과를 A.X(ax) 지수 기준으로 다시 정리한다. 새로 계산하지 않고 poc/out/lag2020/ 의 행을 뽑기만 한다.

사후 결정(명시): 56번의 사전 지정 주 모형은 tfidf였다. tfidf는 2020~2025 과거 검증에서 하락 기사를 거의 못 잡아
부호 기준 하락 우세 달이 1개월뿐이라 판단 불가였다. ax는 과거 방향 macro F1 0.754로 검증을 통과했다
(reports/lag2020/summary.md 2절). 그래서 이 정리에서는 ax를 주 결과로 쓴다. 이 변경은 결과를 본 뒤의 결정이다.

뽑는 행: index == 'ax', 사건연구는 rule == 'sign'(주 기준), 구간은 block == 12.
판정(59번과 같은 규칙, 미리 고정): 시차별 균형 일치율 블록 12 구간이 50%를 넘으면 추종, 50% 아래면 역행, 포함하면 구분 불가.
실행: poc/.venv/bin/python -I poc/src/58_news_ax_primary.py
결과: poc/out/policy_rate2020/news_ax_primary.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'out/lag2020'
OUT = ROOT/'out/policy_rate2020'
MIN_EVENTS = 5
NOTE = 'ax 주 결과는 사후 결정(사전 지정 tfidf는 과거 검증에서 하락 미검출로 판단 불가)'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    es = pd.read_csv(SRC/'event_study.csv')
    es = es[(es['index'] == 'ax') & (es.rule == 'sign')]
    iv = pd.read_csv(SRC/'event_study_intervals.csv')
    iv = iv[(iv['index'] == 'ax') & (iv.rule == 'sign') & (iv.block == 12)]
    wide = iv.pivot(index='k', columns='metric', values=['lo', 'hi', 'share_valid'])
    wide.columns = [f'{m}_{s}' for s, m in wide.columns]
    rows = es.set_index('k').join(wide).reset_index()
    rows.insert(0, 'section', 'event_study')
    rows.insert(1, 'signal', 'news_ax')
    ok = (rows.up_n >= MIN_EVENTS) & (rows.down_n >= MIN_EVENTS)      # 59번과 같은 사건 수 규칙
    rows['inference'] = np.where(ok, '판단 가능', '판단 불가(5건 미만 그룹)')
    rows['verdict_k'] = [('판단 불가' if not g else '추종' if lo > .5 else '역행' if hi < .5 else '구분 불가')
                         for g, lo, hi in zip(ok, rows.agree_balanced_lo, rows.agree_balanced_hi)]

    lc = pd.read_csv(SRC/'lead_correlations.csv')
    lc = lc[lc['index'] == 'ax'].rename(columns={'news_lead_months': 'k'}).assign(section='lead_correlation', signal='news_ax')

    gt = pd.read_csv(SRC/'granger_tests.csv')
    gt = gt[(gt['index'] == 'ax') & gt.source.eq('tone')].assign(section='granger', signal='news_ax')
    sg = pd.read_csv(SRC/'granger_news_signs.csv')
    sg = sg[sg['index'] == 'ax'][['price_series', 'lags', 'news_beta_sum', 'news_beta_lag1']]
    gt = gt.merge(sg, on=['price_series', 'lags'], how='left')

    out = pd.concat([rows, lc, gt], ignore_index=True)
    out['note'] = NOTE
    out.to_csv(OUT/'news_ax_primary.csv', index=False)
    pd.set_option('display.width', 250, 'display.max_columns', 40)
    print(rows[['k', 'up_n', 'down_n', 'diff', 'diff_lo', 'diff_hi', 'agree_balanced', 'agree_balanced_lo', 'agree_balanced_hi',
                'agree_balanced_share_valid', 'verdict_k']].round(3).to_string(index=False))


if __name__ == '__main__':
    main()
