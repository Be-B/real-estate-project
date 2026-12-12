"""재현 대조: 80~82번의 2020-01~2025-09 창 결과가 기존 2020 산출물과 같은 숫자인지 확인한다.

기존 파일은 읽기만 한다: poc/out/policy_rate2020/, oos2020/, matched2020/.
같은 키의 행을 맞춰 숫자 열의 최대 절대차와 글자 열(판정 등)의 일치를 낸다. 최대 절대차 < 1e-9이고 글자 열이 모두 같으면 '재현'.
대응: 80번 policy hybrid(2020 창) = 59번 policy reviewed. 81번 tight = 64번. 82번 signal=rate = 65번 signal=rate.
실행: poc/.venv/bin/python -I poc/src/84_replication_check_2007.py
결과: poc/out/policy_rate2007/replication_check.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NEW, W = ROOT/'out/policy_rate2007', '2020-2025'
OLD = {n: ROOT/'out'/n for n in ('policy_rate2020', 'oos2020', 'matched2020')}
out = []


def compare(name, new, old, keys, rename=None, skip=()):
    new, old = new.copy(), old.copy()
    if rename:
        new = new.rename(columns=rename)
    cols = [c for c in old.columns if c in new.columns and c not in keys and c not in skip]
    missing = [c for c in old.columns if c not in new.columns and c not in skip]
    m = old.merge(new, on=keys, how='outer', suffixes=('_old', '_new'), indicator=True, validate='one_to_one')
    both = m[m._merge == 'both']
    num = [c for c in cols if pd.api.types.is_numeric_dtype(old[c]) and pd.api.types.is_numeric_dtype(new[c]) and old[c].dtype != bool]
    txt = [c for c in cols if c not in num]
    mad, nan_mismatch = 0.0, 0
    for c in num:
        a, b = both[f'{c}_old'].to_numpy(float), both[f'{c}_new'].to_numpy(float)
        nan_mismatch += int((np.isnan(a) != np.isnan(b)).sum())
        d = np.abs(a - b)
        if np.isfinite(d).any():
            mad = max(mad, float(np.nanmax(d)))
    txt_diff = sum(int((both[f'{c}_old'].fillna('').astype(str) != both[f'{c}_new'].fillna('').astype(str)).sum()) for c in txt)
    rec = dict(check=name, old_rows=len(old), new_rows=len(new), matched_rows=len(both), numeric_cols=len(num), text_cols=len(txt),
               max_abs_diff=mad, nan_mismatch=nan_mismatch, text_mismatch=txt_diff, old_cols_not_compared=' '.join(missing),
               match=len(both) == len(old) == len(new) and mad < 1e-9 and nan_mismatch == 0 and txt_diff == 0)
    out.append(rec)


# 1. 사건 목록
r_new = pd.read_csv(NEW/'rate_events.csv')
r_old = pd.read_csv(OLD['policy_rate2020']/'rate_events.csv')
compare('rate_events 2020~ (ym, signal, in_window)', r_new[r_new.ym >= '2020-01'][['ym', 'signal', 'in_window', 'rate_end']].rename(columns={'rate_end': 'rate'}),
        r_old[['ym', 'signal', 'in_window', 'rate']], ['ym'])
p_new = pd.read_csv(NEW/'policy_event_months.csv')
p_old = pd.read_csv(OLD['policy_rate2020']/'policy_event_months.csv')
compare('policy_event_months 2020~ (hybrid=reviewed, orig)', p_new[p_new.ym >= '2020-01'][['ym', 'hybrid', 'orig', 'in_window']],
        p_old, ['ym'], rename={'hybrid': 'reviewed'})

# 2. 사건연구 (59번)
vmap = {'hybrid': 'reviewed'}
e_new = pd.read_csv(NEW/'event_study.csv').query('window == @W').drop(columns='window')
e_new['variant'] = e_new.variant.replace(vmap)
compare('event_study (59): rate·policy reviewed·policy orig, 두 표본, k=1~12', e_new, pd.read_csv(OLD['policy_rate2020']/'event_study.csv'),
        ['signal', 'variant', 'sample', 'k'])
i_new = pd.read_csv(NEW/'event_study_intervals.csv').query('window == @W').drop(columns='window')
i_new['variant'] = i_new.variant.replace(vmap)
compare('event_study_intervals (59): 블록 12·사건월 부트스트랩 구간', i_new, pd.read_csv(OLD['policy_rate2020']/'event_study_intervals.csv'),
        ['signal', 'variant', 'sample', 'k', 'method', 'metric'])
c_new = pd.read_csv(NEW/'comparison.csv').query('window == @W').drop(columns='window')
c_new['variant'] = c_new.variant.replace(vmap)
c_old = pd.read_csv(OLD['policy_rate2020']/'comparison.csv')
c_old = c_old[c_old.signal != 'news_ax']
c_old2 = c_old.merge(pd.DataFrame({'signal': ['rate', 'policy', 'policy'], 'variant': ['all_changes', 'reviewed', 'orig'], 'sample': 'full'}))
compare('comparison (59): 금리·정책 행의 판정·시차별 판정', c_new[c_new['sample'] == 'full'].astype({'best_k': str}), c_old2.astype({'best_k': str}),
        ['signal', 'variant', 'sample'])
v_new = pd.read_csv(NEW/'event_study_verdicts.csv').query("window == @W and signal == 'rate' and sample == 'full'")
b_old = pd.read_csv(OLD['policy_rate2020']/'bonferroni_check.csv').query("signal == 'rate'")
compare('bonferroni_check (59): 금리', v_new[['k', 'balanced_bonf_lo', 'balanced_bonf_hi', 'verdict_bonf']].rename(
    columns={'balanced_bonf_lo': 'lo_bonf', 'balanced_bonf_hi': 'hi_bonf'}), b_old[['k', 'lo_bonf', 'hi_bonf', 'verdict_bonf']], ['k'])
g_new = pd.read_csv(NEW/'rate_granger.csv').query("window == '2020-2026'").drop(columns='window')
compare('rate_granger (59): 2020-01~2026-09', g_new, pd.read_csv(OLD['policy_rate2020']/'rate_granger.csv'), ['price_series', 'lags'])

# 3. 강화 대 무신호 (64번)
t_new = pd.read_csv(NEW/'policy_vs_none.csv').query("window == @W and comparison == 'tight'").drop(columns=['window', 'comparison'])
ren = {'event_n': 'tight_n', 'event_mean': 'tight_mean', 'event_fall_share': 'tight_fall_share', 'adj_coef_event': 'adj_coef_tight', 'event_months': 'tight_months'}
compare('policy_tight_vs_none (64): 세 표본, k=1~12', t_new, pd.read_csv(OLD['oos2020']/'policy_tight_vs_none.csv'), ['sample', 'k'], rename=ren)
pt_new = pd.read_csv(NEW/'policy_vs_none_pretrend.csv').query("window == @W and comparison == 'tight'").drop(columns=['window', 'comparison'])
pt_new['price_rule'] = pt_new.price_rule.replace({'from_window_start_only': 'from_2020_only'})
ren = {'pre_window': 'window', 'event_n': 'tight_n', 'event_mean': 'tight_mean', 'event_rise_share': 'tight_rise_share', 'event_months': 'tight_months'}
compare('policy_pretrend (64): 사전 추세', pt_new, pd.read_csv(OLD['oos2020']/'policy_pretrend.csv'), ['sample', 'window', 'price_rule'], rename=ren)
x_new = pd.read_csv(NEW/'policy_none_excluded_only_months.csv').query('window == @W')[['ym']].assign(flag=1)
compare('policy_none_excluded_only_months (64)', x_new, pd.read_csv(OLD['oos2020']/'policy_none_excluded_only_months.csv').assign(flag=1), ['ym'])

# 4. 같은 단지·면적 짝 (65번, signal=rate)
m_new = pd.read_csv(NEW/'matched_event_study.csv').query("window == @W and signal == 'rate'").drop(columns=['window', 'balanced_share_valid'])
m_old = pd.read_csv(OLD['matched2020']/'event_study_by_price.csv').query("signal == 'rate'")
compare('matched event_study_by_price (65): rate, A·B·D1·D2·C·C_any', m_new, m_old, ['signal', 'price', 'k'])
mi_new = pd.read_csv(NEW/'matched_intervals.csv').query("window == @W and signal == 'rate'").drop(columns='window')
compare('matched intervals_by_price (65): rate', mi_new, pd.read_csv(OLD['matched2020']/'intervals_by_price.csv').query("signal == 'rate'"),
        ['signal', 'price', 'k', 'metric'])
cv_new = pd.read_csv(NEW/'matched_coverage.csv').query('window == @W').drop(columns=['window', 'months'])
compare('matched coverage_by_k (65)', cv_new, pd.read_csv(OLD['matched2020']/'coverage_by_k.csv'), ['price', 'k'])
d_new = pd.read_csv(NEW/'matched_rate_balanced_diagnostics.csv').query('window == @W').drop(columns='window')
compare('matched rate_balanced_diagnostics (65)', d_new, pd.read_csv(OLD['matched2020']/'rate_balanced_diagnostics.csv'), ['signal', 'price', 'k'])
mr_new = pd.read_csv(NEW/'matched_monthly_response.csv').query("window == @W and signal == 'rate'").drop(columns='window')
compare('matched monthly_response (65): rate', mr_new, pd.read_csv(OLD['matched2020']/'monthly_response.csv').query("signal == 'rate'"),
        ['signal', 'price', 'k'])
mg_new = pd.read_csv(NEW/'matched_monthly_response_groups.csv').query("window == @W and signal == 'rate'").drop(columns='window')
compare('matched monthly_response_groups (65): rate', mg_new, pd.read_csv(OLD['matched2020']/'monthly_response_groups.csv').query("signal == 'rate'"),
        ['signal', 'price', 'k', 'group'])
ct_new = pd.read_csv(NEW/'matched_contrasts.csv').query("window == @W and signal == 'rate'").drop(columns='window')
ct_old = pd.read_csv(OLD['matched2020']/'price_contrasts.csv').query("signal == 'rate' and contrast in ['C-B', 'C-A', 'B-A']")
compare('matched price_contrasts (65): rate, C−B·C−A·B−A', ct_new, ct_old, ['signal', 'contrast', 'k'])
ag_new = pd.read_csv(NEW/'matched_age_mismatch.csv').query('window == @W').drop(columns='window')
compare('matched age_mismatch_pairs (65)', ag_new, pd.read_csv(OLD['matched2020']/'age_mismatch_pairs.csv'), ['k'])

res = pd.DataFrame(out)
res.to_csv(NEW/'replication_check.csv', index=False)
pd.set_option('display.width', 300, 'display.max_columns', 30, 'display.max_colwidth', 70)
print(res.to_string(index=False))
print('모두 재현' if res.match.all() else '불일치 있음')
