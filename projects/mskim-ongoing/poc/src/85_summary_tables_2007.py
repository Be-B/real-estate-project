"""policy_rate2007 결과 CSV에서 요약 보고서용 마크다운 표를 만든다. 새 계산은 없다(읽어서 표로 옮기기만 한다).

실행: poc/.venv/bin/python -I poc/src/85_summary_tables_2007.py
결과: poc/out/policy_rate2007/summary_tables.md  (reports/policy_rate2007/요약.md 의 표는 이 파일에서 옮긴다)
      poc/src/85_summary_template_2007.md 가 있으면 그 안의 {{표이름}} 자리를 표로 바꿔 reports/policy_rate2007/요약.md 를 쓴다.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
O = ROOT/'out/policy_rate2007'
REP = ROOT.parent/'reports/policy_rate2007'
WS = ['2007-2025', '2007-2019', '2020-2025']
WN = {'2007-2025': '2007-01~2025-09', '2007-2019': '2007-01~2019-12', '2020-2025': '2020-01~2025-09'}
KS = range(1, 13)


def neg(s):
    return s.replace('-', '−')


def f(x, d=2, sign=True):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return '–'
    return neg(f'{x:+.{d}f}' if sign else f'{x:.{d}f}')


def ci(x, lo, hi, d=2, sign=True):
    if not np.isfinite(lo):
        return f'{f(x, d, sign)} [–]'
    return f'{f(x, d, sign)} [{f(lo, d, False)}, {f(hi, d, False)}]'


def md(header, rows):
    out = ['| ' + ' | '.join(header) + ' |', '|' + '---|'*len(header)]
    out += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def bold(s, on):
    return f'**{s}**' if on else s


def vshort(vs):
    """시차별 판정에서 구분 불가가 아닌 것만, 판정별로 묶어서."""
    vs = list(vs)
    if all(v == '판단 불가' for v in vs):
        return '판단 불가(전 시차)'
    kinds = [v for v in dict.fromkeys(vs) if v != '구분 불가']
    if not kinds:
        return '전 시차 구분 불가'
    return '; '.join(f'{v}: k=' + '·'.join(str(k) for k, x in zip(KS, vs) if x == v) for v in kinds)


T = {}

# --- 사건 수
ew = pd.read_csv(O/'events_by_window.csv').set_index('window')
T['창별사건수'] = md(['창(기준월)', '달 수', '금리 인하', '금리 인상', '정책 완화', '정책 강화', '정책 혼재(제외)', '정책 무신호', '(민감도) 규칙 분류만: 완화 / 강화 / 혼재'],
                [[WN[w], r.origin_months, r.rate_cut, r.rate_hike, r.policy_hybrid_ease, r.policy_hybrid_tight, r.policy_hybrid_mixed, r.policy_hybrid_none,
                  f'{r.policy_orig_ease} / {r.policy_orig_tight} / {r.policy_orig_mixed}'] for w, r in ew.iterrows()])
ey = pd.read_csv(O/'events_by_year.csv')
rows = [[r.year, r.origin_months, r.rate_cut or '', r.rate_hike or '', r.policy_hybrid_ease or '', r.policy_hybrid_tight or '', r.policy_hybrid_mixed or '',
         f'{r.rows_orig_ease} / {r.rows_orig_tight}', f'{r.rows_used_ease} / {r.rows_used_tight} / {r.rows_used_excluded}',
         '검토 안 됨' if r.year < 2020 else '사람 검토'] for r in ey.itertuples()]
tot = ey.sum(numeric_only=True)
rows.append(['합계', int(tot.origin_months), int(tot.rate_cut), int(tot.rate_hike), int(tot.policy_hybrid_ease), int(tot.policy_hybrid_tight), int(tot.policy_hybrid_mixed),
             f'{int(tot.rows_orig_ease)} / {int(tot.rows_orig_tight)}', f'{int(tot.rows_used_ease)} / {int(tot.rows_used_tight)} / {int(tot.rows_used_excluded)}', ''])
T['연도별사건수'] = md(['연도', '기준월 수', '금리 인하 달', '금리 인상 달', '정책 완화 달', '정책 강화 달', '정책 혼재 달', '정책 행(규칙 분류): 완화 / 강화',
                  '정책 행(사용): 완화 / 강화 / 제외', '분류 상태'], rows)
rc = pd.read_csv(O/'review_change_summary.csv')
T['검토영향'] = md(['범위', '규칙 분류', '행(달) 수', '그대로', '바뀜', '→ 강화', '→ 완화', '→ 제외'],
               [[r.scope, r.orig, r.rows, r.kept, r.changed, r.to_tight, r.to_ease, r.to_excluded] for r in rc.itertuples()])

tp = pd.read_csv(O/'rule_rows_title_patterns.csv')
T['제목유형'] = md(['구간', '제목 유형(기계적 검색)', '전체 행', '해당 행', '그중 규칙 분류 강화 / 완화', '그중 사람 검토에서 제외', '해당 행만 있는 달'],
               [[r.period, r.pattern, r.rows_total, r.rows_hit, f'{r.hit_orig_tight} / {r.hit_orig_ease}',
                 '(검토 없음)' if pd.isna(r.hit_excluded_by_review) else int(r.hit_excluded_by_review),
                 f'{r.months_only_hit_rows}' + (f' ({r.months_only_hit_list})' if isinstance(r.months_only_hit_list, str) and r.months_only_hit_rows <= 6 else '')]
                for r in tp.itertuples()])

# --- 사건연구 표 (세 창 나란히)
vt = pd.read_csv(O/'event_study_verdicts.csv')
ms = pd.read_csv(O/'matched_event_study.csv')


def es_table(get):
    """get(window, k) → dict(up_n, down_n, up_mean, down_mean, diff, diff_lo, diff_hi, bal, bal_lo, bal_hi, verdict, sv)"""
    head = ['k']
    for w in WS:
        r = get(w, 1)
        head += [f'{WN[w]} (U {r["up_n"]} / D {r["down_n"]}): U 뒤 / D 뒤 평균 %', 'diff %p [블록 12]', '균형 일치율 [블록 12]', '판정']
    rows = []
    for k in KS:
        row = [k]
        for w in WS:
            r = get(w, k)
            ok = r['verdict'] != '판단 불가'
            star = '' if r['sv'] >= .95 else f'\\*{r["sv"]:.2f}'
            row += [f'{f(r["up_mean"])} / {f(r["down_mean"])}',
                    bold(ci(r['diff'], r['diff_lo'], r['diff_hi']), ok and (r['diff_lo'] > 0 or r['diff_hi'] < 0)) + star if ok else f'({f(r["diff"])})',
                    ci(r['bal'], r['bal_lo'], r['bal_hi'], sign=False) + star if ok else f'({f(r["bal"], sign=False)})',
                    bold(r['verdict'], r['verdict'] in ('추종', '역행'))]
        rows.append(row)
    return md(head, rows)


def get_a(signal, variant, sample='full'):
    s = vt[(vt.signal == signal) & (vt.variant == variant) & (vt['sample'] == sample)].set_index(['window', 'k'])
    def g(w, k):
        r = s.loc[(w, k)]
        return dict(up_n=r.up_n, down_n=r.down_n, up_mean=r.up_mean, down_mean=r.down_mean, diff=r['diff'], diff_lo=r.diff_lo, diff_hi=r.diff_hi,
                    bal=r.agree_balanced, bal_lo=r.balanced_lo, bal_hi=r.balanced_hi, verdict=r.verdict, sv=r.share_valid)
    return g


def get_m(signal, price):
    s = ms[(ms.signal == signal) & (ms.price == price)].set_index(['window', 'k'])
    def g(w, k):
        r = s.loc[(w, k)]
        return dict(up_n=r.up_n, down_n=r.down_n, up_mean=r.up_mean, down_mean=r.down_mean, diff=r['diff'], diff_lo=r.diff_lo, diff_hi=r.diff_hi,
                    bal=r.agree_balanced, bal_lo=r.balanced_lo, bal_hi=r.balanced_hi, verdict=r.verdict, sv=r.balanced_share_valid)
    return g


T['금리_A'] = es_table(get_a('rate', 'all_changes'))
T['금리_C'] = es_table(get_m('rate', 'C'))
T['정책_A'] = es_table(get_a('policy', 'hybrid'))
T['정책_C'] = es_table(get_m('policy_hybrid', 'C'))

# 사건 없는 달 평균(참고)
s = vt[(vt['sample'] == 'full') & (vt.variant != 'orig')]
T['무사건평균'] = md(['신호', '창', '무사건 달 수'] + [f'k={k}' for k in KS],
                [[{'rate': '금리', 'policy': '정책'}[sg], WN[w], int(g.none_n.iloc[0])] + [f(x) for x in g.sort_values('k').none_mean]
                 for (sg, w), g in s.groupby(['signal', 'window'], sort=False)])

# 판정 요약: 지표·민감도별
rows = []
lab = {'rate': '금리(인하 U 대 인상 D)', 'policy': '정책(완화 U 대 강화 D)'}
for sg, variant, mname in (('rate', 'all_changes', 'rate'), ('policy', 'hybrid', 'policy_hybrid'), ('policy', 'orig', 'policy_orig')):
    name = lab[sg] + ('' if variant != 'orig' else ' — 규칙 분류만(민감도)')
    for w in WS:
        a = vt[(vt.signal == sg) & (vt.variant == variant) & (vt.window == w)]
        full = a[a['sample'] == 'full'].sort_values('k')
        ud = f'{full.up_n.iloc[0]} / {full.down_n.iloc[0]}'
        dz = [k for k, x in zip(full.k, full.diff_excludes_0) if x]
        rows.append([name, WN[w], ud, 'A 구 중위가', vshort(full.verdict), vshort(full.verdict_bonf), vshort(full.verdict_event),
                     ', '.join(f'k={k}' for k in dz) or '없음'])
        ex = a[a['sample'] != 'full'].sort_values('k')
        if len(ex):
            dz = [k for k, x in zip(ex.k, ex.diff_excludes_0) if x]
            rows.append([name, WN[w] + ' (2022-06~2023-03 제외)', f'{ex.up_n.iloc[0]} / {ex.down_n.iloc[0]}', 'A 구 중위가', vshort(ex.verdict),
                         vshort(ex.verdict_bonf), vshort(ex.verdict_event), ', '.join(f'k={k}' for k in dz) or '없음'])
        for price, pl in (('B', 'B (A를 C와 같은 셀에)'), ('C', 'C 같은 단지·면적 짝')):
            m = ms[(ms.signal == mname) & (ms.price == price) & (ms.window == w)].sort_values('k')
            okm = m.verdict.ne('판단 불가')
            dz = [k for k, lo, hi, o in zip(m.k, m.diff_lo, m.diff_hi, okm) if o and (lo > 0 or hi < 0)]
            rows.append([name, WN[w], f'{m.up_n.iloc[0]} / {m.down_n.iloc[0]}', pl, vshort(m.verdict), '(내지 않음)', '(내지 않음)',
                         ', '.join(f'k={k}' for k in dz) or '없음'])
T['판정요약'] = md(['신호', '창', 'U / D 사건월', '가격 지표', '판정이 난 시차 (블록 12 균형 일치율)', 'Bonferroni 12개 시차', '사건월 부트스트랩', 'diff 구간이 0을 벗어난 시차'], rows)

# --- 강화·완화 대 무신호
pv = pd.read_csv(O/'policy_vs_none.csv')
mv = pd.read_csv(O/'matched_policy_vs_none.csv')


def vs_table(comp):
    word = {'tight': '강화', 'ease': '완화'}[comp]
    head = ['k']
    for w in WS:
        r = pv[(pv.window == w) & (pv.comparison == comp) & (pv['sample'] == 'main')].iloc[0]
        head += [f'{WN[w]} ({word} {r.event_n} / 무신호 {r.none_n}): {word} 뒤 / 무신호 뒤 평균 %', 'diff %p [블록 12]', '판정', '직전 3개월 추세를 맞춘 계수 [블록 12]']
    rows = []
    for k in KS:
        row = [k]
        for w in WS:
            r = pv[(pv.window == w) & (pv.comparison == comp) & (pv['sample'] == 'main') & (pv.k == k)].iloc[0]
            hit = r.verdict_diff not in ('구분 불가', '판단 불가')
            row += [f'{f(r.event_mean)} / {f(r.none_mean)}', bold(ci(r['diff'], r.diff_lo, r.diff_hi), hit), bold(r.verdict_diff, hit),
                    bold(ci(r.adj_coef_event, r.adj_lo, r.adj_hi), r.verdict_adj not in ('구분 불가', '판단 불가'))]
        rows.append(row)
    return md(head, rows)


T['강화대무신호'] = vs_table('tight')
T['완화대무신호'] = vs_table('ease')
rows = []
for comp, word in (('tight', '강화 대 무신호'), ('ease', '완화 대 무신호 (새 비교)')):
    for w in WS:
        for smp in ('main', 'excl_rate_overlap', 'none_strict'):
            g = pv[(pv.window == w) & (pv.comparison == comp) & (pv['sample'] == smp)].sort_values('k')
            rows.append([word, WN[w], {'main': '주 표본', 'excl_rate_overlap': '금리 변경 달과 겹친 사건 달 제외', 'none_strict': '무신호 = 정책 자료 행이 없는 달'}[smp],
                         'A 구 중위가', f'{g.event_n.iloc[0]} / {g.none_n.iloc[0]}', vshort(g.verdict_diff), vshort(g.verdict_adj)])
        g = mv[(mv.window == w) & (mv.comparison == comp) & (mv.price == 'C')].sort_values('k')
        rows.append([word, WN[w], '주 표본 (보조, 새 계산)', 'C 같은 단지·면적 짝', f'{g.event_n.iloc[0]} / {g.none_n.iloc[0]}', vshort(g.verdict_diff), '(내지 않음)'])
T['무신호판정요약'] = md(['비교', '창', '표본', '가격 지표', '사건 달 / 무신호 달', 'diff 판정이 난 시차', '추세 맞춘 계수 판정이 난 시차'], rows)
rows = []
for comp, word in (('tight', '강화'), ('ease', '완화')):
    for k in KS:
        row = [f'{word} 대 무신호', k]
        for w in WS:
            r = mv[(mv.window == w) & (mv.comparison == comp) & (mv.price == 'C') & (mv.k == k)].iloc[0]
            hit = r.verdict_diff not in ('구분 불가', '판단 불가')
            row += [f'{f(r.event_mean)} / {f(r.none_mean)}', bold(ci(r['diff'], r.diff_lo, r.diff_hi), hit), bold(r.verdict_diff, hit)]
        rows.append(row)
head = ['비교', 'k']
for w in WS:
    head += [f'{WN[w]}: 사건 뒤 / 무신호 뒤 평균 %', 'diff %p [블록 12]', '판정']
T['무신호_C'] = md(head, rows)
pp = pd.read_csv(O/'policy_vs_none_pretrend.csv')
pp = pp[(pp['sample'] == 'main') & (pp.price_rule == 'all')]
T['무신호사전추세'] = md(['비교', '창', '사전 추세 창', '발표월 포함', '사건 달 / 무신호 달', '사건 달 평균 %', '무신호 달 평균 %', '차이 %p [블록 12]', '판정'],
                  [[{'tight': '강화', 'ease': '완화'}[r.comparison] + ' 대 무신호', WN[r.window], r.pre_window, '예' if r.includes_announce_month else '아니오',
                    f'{r.event_n} / {r.none_n}', f(r.event_mean), f(r.none_mean), ci(r.diff, r.lo, r.hi), r.verdict] for r in pp.itertuples()])

# --- 재현
rp = pd.read_csv(O/'replication_check.csv')
T['재현대조'] = md(['대조 항목', '기존 행 수', '맞춘 행 수', '숫자 열', '최대 절대차', '글자 열 불일치', '재현'],
               [[r.check, r.old_rows, r.matched_rows, r.numeric_cols, f'{r.max_abs_diff:.1e}' if r.max_abs_diff else '0', r.text_mismatch, '예' if r.match else '아니오']
                for r in rp.itertuples()])

# --- 겹침
om = pd.read_csv(O/'overlap_event_months.csv').fillna('')
T['겹친달'] = md(['달', '금리', '정책(주: 2007~2019 규칙·2020~ 검토)', '정책(규칙 분류만)', '방향 관계(주)', '방향 관계(규칙만)'],
              [[r.ym, r.rate, r.policy_hybrid or '–', r.policy_orig or '–', r.hybrid_vs_rate or '–', r.orig_vs_rate or '–'] for r in om.itertuples()])
a1 = pd.read_csv(O/'overlap_policy_vs_rate.csv').query("policy_variant == 'hybrid'")
T['정책달의금리'] = md(['창', '정책 사건', '달 수', '같은 달 금리 인하', '같은 달 금리 인상', '앞뒤 1개월 안 인하', '앞뒤 1개월 안 인상', '앞뒤 1개월 안 금리 변경(어느 쪽이든)',
                  '인하기에 속한 달', '인상기에 속한 달'],
                 [[WN[r.window], r.policy_group, r.months, r.same_month_rate_인하, r.same_month_rate_인상, r.within1_rate_인하, r.within1_rate_인상,
                   f'{r.within1_any_rate} ({r.within1_any_rate/r.months:.0%})' if r.months else '0', r.in_cut_regime, r.in_hike_regime] for r in a1.itertuples()])
a2 = pd.read_csv(O/'overlap_rate_vs_policy.csv').query("policy_variant == 'hybrid'")
T['금리달의정책'] = md(['창', '금리 사건', '달 수', '같은 달 정책 강화', '같은 달 정책 완화', '앞뒤 1개월 안 강화', '앞뒤 1개월 안 완화', '앞뒤 1개월 안 혼재',
                  '앞뒤 1개월 안 정책 사건(어느 쪽이든)'],
                 [[WN[r.window], r.rate_group, r.months, r.same_month_policy_강화, r.same_month_policy_완화, r.within1_policy_강화, r.within1_policy_완화,
                   r.within1_policy_혼재, f'{r.within1_any_policy} ({r.within1_any_policy/r.months:.0%})'] for r in a2.itertuples()])
ct = pd.read_csv(O/'regime_crosstab.csv')
T['국면교차'] = md(['창', '가격 국면 정의', '금리 국면', '달 수', '하락기 달', '상승기 달', '하락기 비율', '직전 누적 변화 평균 %'],
               [[WN[r.window], {'price_regime_12': '직전 12개월 변화 부호', 'price_regime_6': '직전 6개월 변화 부호'}[r.price_regime_def], r.rate_regime, r.months,
                 r.falling, r.rising, f'{r.falling_share:.1%}', f(r.mean_trailing)] for r in ct.itertuples()])
fw = pd.read_csv(O/'regime_forward.csv')
rows = []
for subset in ('모든 달', '금리 사건 없는 달'):
    for k in KS:
        row = [subset, k]
        for w in WS:
            r = fw[(fw.window == w) & (fw.subset == subset) & (fw.k == k)].iloc[0]
            row += [f'{f(r.cut_regime_mean)} / {f(r.hike_regime_mean)}', bold(ci(r['diff'], r.lo, r.hi), r.lo > 0 or r.hi < 0)]
        rows.append(row)
head = ['달 집합', 'k']
for w in WS:
    r = fw[(fw.window == w) & (fw.subset == '모든 달')].iloc[0]
    r2 = fw[(fw.window == w) & (fw.subset == '금리 사건 없는 달')].iloc[0]
    head += [f'{WN[w]} (인하기 {r.cut_regime_months}·{r2.cut_regime_months} / 인상기 {r.hike_regime_months}·{r2.hike_regime_months}달): 인하기 / 인상기 평균 %', '차이 %p [블록 12]']
T['국면별이후변화'] = md(head, rows)
ep = pd.read_csv(O/'event_pretrend.csv')
T['사건직전추세'] = md(['창', '신호', '직전 추세 창', '사건월 포함', 'U 그룹 (n): 평균 %, 직전에 내린 비율', 'D 그룹 (n): 평균 %, 직전에 내린 비율', '사건 없는 달 (n): 평균 %',
                 'U − D %p [블록 12]', '읽기'],
                [[WN[r.window], {'rate': '금리', 'policy_hybrid': '정책'}[r.signal], r.pre_window, '예' if r.includes_event_month else '아니오',
                  f'{r.U_group} ({r.U_n}): {f(r.U_mean)}, {r.U_negative_share:.0%}', f'{r.D_group} ({r.D_n}): {f(r.D_mean)}, {r.D_negative_share:.0%}',
                  f'({r.none_n}): {f(r.none_mean)}', ci(r.diff_U_minus_D, r.lo, r.hi), r.reading] for r in ep.itertuples()])
cl = pd.read_csv(O/'event_clusters.csv').query("signal != 'policy_orig'")
T['사건뭉침'] = md(['창', '신호', '그룹', '사건월 수', '묶음 수(간격 3개월 이하)', '묶음 수(간격 12개월 이하)', '사건이 있던 연도 수', '첫 사건', '마지막 사건'],
               [[WN[r.window], {'rate': '금리', 'policy_hybrid': '정책'}[r.signal], r.group, r.event_months, r.clusters_gap_le3, r.clusters_gap_le12,
                 r.years_with_event, r.first, r['last']] for _, r in cl.iterrows()])

# --- 짝 수
pw = pd.read_csv(O/'matched_pairs_by_window.csv')
T['짝수_창별'] = md(['창', 'k', '구·기준월 칸', '짝 5개 이상인 칸 (비율)', '짝 0개 칸', '쓴 칸의 짝 수 합', '칸당 짝 수 10% / 25% / 중앙 / 75%', '한 달에 쓴 구 수의 최솟값'],
                [[WN[r.window], int(r.k), int(r.cells), f'{int(r.cells_used)} ({r.share_used:.1%})', int(r.cells_zero_pairs), f'{int(r.pairs_in_used_cells):,}',
                  f'{r.pairs_p10:.0f} / {r.pairs_p25:.0f} / {r.pairs_median:.0f} / {r.pairs_p75:.0f}', int(r.min_districts_used_in_a_month)] for r in pw.itertuples()])
py = pd.read_csv(O/'matched_pairs_by_year.csv')
rows = []
for y, g in py.groupby('year'):
    g = g.set_index('k')
    rows.append([y] + [f'{g.loc[k, "pairs_median"]:.0f} ({g.loc[k, "share_used"]:.0%})' for k in KS] + [int(g.min_districts_used_in_a_month.min())])
T['짝수_연도별'] = md(['기준월 연도'] + [f'k={k}' for k in KS] + ['한 달에 쓴 구 수의 최솟값(12개 k 중)'], rows)
py1 = py.groupby('year').agg(pairs_k1=('pairs_in_used_cells', 'first'), pairs_k12=('pairs_in_used_cells', 'last'))

# --- 참고: 그레인저, 한 달치 반응
gr = pd.read_csv(O/'rate_granger.csv')
rows = []
for (w, ps), g in gr.groupby(['window', 'price_series'], sort=False):
    g = g.sort_values('lags')
    rows.append([w.replace('-', '-01~') + ('-09' if w.endswith('2026') else '-12'), {'price_return': '구 평균 변동률', 'pooled_return': '통합 중위가 변동률'}[ps],
                 f'{int(g.n.min())}~{int(g.n.max())}', int(g.nonzero_months.iloc[0])] + [f'{p:.3f}' for p in g.hac_p] + [f'{g.hac_p_holm_rate_only.min():.3f}'])
T['그레인저'] = md(['창', '가격 계열', 'n', '금리 변경 달 수'] + [f'시차 {i} HAC p' for i in range(1, 7)] + ['Holm 보정 p 최솟값(6개 검정)'], rows)
mr = pd.read_csv(O/'matched_monthly_response.csv').query("signal != 'policy_orig'")
rows = []
for (sg, pr, w), g in mr.groupby(['signal', 'price', 'window'], sort=False):
    g = g.sort_values('k')
    hit = [f'k={k} {rd} ({f(c)})' for k, rd, c in zip(g.k, g.reading, g['corr']) if rd != '구분 불가']
    rows.append([{'rate': '금리', 'policy_hybrid': '정책'}[sg], {'A': 'A 구 중위가', 'C': 'C 짝'}[pr], WN[w], f'{f(g["corr"].min())} ~ {f(g["corr"].max())}',
                 ', '.join(hit) or '전 시차 구분 불가'])
T['한달치반응'] = md(['신호', '가격 지표', '창', '상관 범위(k=1~12)', '구간이 0을 벗어난 시차(상관)'], rows)

(O/'summary_tables.md').write_text('\n\n'.join(f'### {k}\n\n{v}' for k, v in T.items()) + '\n', encoding='utf-8')
body = ROOT/'src/85_summary_template_2007.md'
if body.exists():
    text = body.read_text(encoding='utf-8')
    missing = [m for m in re.findall(r'\{\{(.+?)\}\}', text) if m not in T]
    assert not missing, missing
    text = re.sub(r'\{\{(.+?)\}\}', lambda m: T[m.group(1)], text)
    (REP/'요약.md').write_text(text, encoding='utf-8')
    print('요약.md 작성:', REP/'요약.md', '| 쓰지 않은 표:', [k for k in T if '{{' + k + '}}' not in body.read_text(encoding='utf-8')])
print('표', len(T), '개 →', O/'summary_tables.md')
