"""기준금리 변경과 정부 정책 발표를 뉴스와 같은 '신호 먼저' 사건연구로 본다 (2020-01 이후).

질문: 신호(금리·정책)가 한 방향을 가리킨 달 뒤 k개월(k=1~12) 동안 서울 아파트 가격은 어떻게 움직였나.

[가격] 56번 gu_prices()·cumulative()·stats()를 그대로 쓴다. 구·월 ppm2 중위값(거래 5건 미만 결측),
       구별 t→t+k 누적 변동률의 구 평균. 기준월은 2020-01 ~ 가격 끝달−12 (뉴스와 같은 69개월 창).
[금리] data/raw/rate/bok_base_rate_changes.csv. 변경일이 있는 달 = 사건월. 인하 → U(가격 상승 신호), 인상 → D.
[정책] data/proc/policy_events.csv (09번 제목 키워드 규칙의 강화/완화). 완화 → U, 강화 → D.
       같은 달 같은 구분 여러 건은 한 사건월. 강화·완화가 같은 달에 함께 있으면 '혼재'로 두고 주 분석에서 뺀다.
       혼재 판정은 행 검토 뒤에 달 단위로 한다(원 분류·검토 후 각각).
[정책 행 검토] 결과를 보기 전에 2020 이후 47행을 사람이 읽고 정했다. `python 59_... review`로 검토표만 먼저 저장한다.
       기준 (rule_id):
       R1 유지·강화: 대출·세제·규제지역·투기 단속 등 수요 억제 조치의 발표·시행·의결.
       R2 유지·완화: 수요 측 규제 완화·세 부담 경감·대출 허용 조치의 발표·시행.
       F1 방향 변경: 제목 키워드가 오인된 행. 제목 문구로 실제 방향을 정한다(reason에 근거 문구).
       X1 제외: 예고·해명·입장·참고·점검회의·간담회·이행 점검처럼 제목에 새 조치가 없는 자료.
       X2 제외: 공급·정비사업·PF 지원. 공급 확대(중장기 하락 압력)와 사업 규제 완화(상승 신호)로 해석이 갈려 방향을 정하지 않는다.
       X3 제외: 피해자 지원·연구용역 등 시장 방향과 무관한 자료.
       X4 제외: 한 발표 안에 강화·완화가 함께 있는 자료.
       주 결과는 검토 후, 원 분류는 민감도.
[지표] 56번 stats()와 같다: U·D 평균 누적 변화, diff = U평균 − D평균, agree_up·agree_down·agree_balanced, base_rise.
       덧붙여 사건 없는 달(U·D·혼재가 아닌 달) 평균.
[구간] ① 월 블록 부트스트랩(14번 blocks, 블록 12, 4000회, 시드 42): 69개월 전체를 다시 뽑고 그룹 마스크를 따라간다. share_valid를 남긴다.
       ② 사건월 부트스트랩: U 사건월과 D 사건월을 각각(층화) 복원 추출, 4000회, 시드 42.
       사건 수 U·D를 모든 표에 붙이고, 5개 미만 그룹이 있으면 diff·균형 일치율은 '판단 불가'.
[판정 — 미리 고정]
       시차별: 블록 12 균형 일치율 구간 하한 > 0.5 → 추종, 상한 < 0.5 → 역행, 0.5 포함 → 구분 불가. (뉴스 행과 같은 구간 종류)
       사건월 부트스트랩 판정을 옆에 두고, 둘이 다르면 표시한다. share_valid < 0.95면 구간에 표시한다.
       가장 뚜렷한 시차: k=1~12 중 블록 12 균형 일치율 구간이 0.5에서 가장 멀리 떨어진 k (하한−0.5 또는 0.5−상한이 최대).
       0.5를 벗어난 k가 없으면 '없음'.
       행 판정: 추종 k만 있으면 추종, 역행 k만 있으면 역행, 둘 다 있으면 혼재(시차별로 다름), 없으면 구분 불가.
[겹침] (a) 2022-06~2023-03 기준월을 뺀 민감도. (b) 금리 사건월과 정책 사건월이 겹치는 달과 그 방향(같음/반대).
[그레인저, 참고] 월별 Δ기준금리(월말 금리 − 전월말 금리)를 15번 granger()의 tone 자리에 넣는다. 2020-01 ~ 가격 끝달,
       price_return·pooled_return, 시차 1~6, HAC. 15번은 양방향 12개로 Holm 하지만, 여기서는 금리→가격 6개 검정만으로 Holm을 다시 낸다.
실행: poc/.venv/bin/python -I poc/src/59_policy_rate_events_2020.py review   (검토표만)
      poc/.venv/bin/python -I poc/src/59_policy_rate_events_2020.py          (전체)
결과: poc/out/policy_rate2020/ policy_events_reviewed.csv, policy_review_criteria.csv, policy_event_months.csv, rate_events.csv,
      event_overlap.csv, event_study.csv, event_study_intervals.csv, comparison.csv, rate_granger.csv, bonferroni_check.csv
      event_study·intervals의 inference 열: 5건 미만 그룹에 기대는 지표는 '판단 불가'(점추정은 기술용).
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
OUT = ROOT/'out/policy_rate2020'
START = pd.Period('2020-01', freq='M')
KS = range(1, 13)
SHOW_K = (1, 2, 3, 4, 6, 12)
EXCL = pd.period_range('2022-06', '2023-03', freq='M')
MIN_EVENTS = 5

CRITERIA = {
    'R1': '유지(강화): 대출·세제·규제지역·투기 단속 등 수요 억제 조치의 발표·시행·의결',
    'R2': '유지(완화): 수요 측 규제 완화·세 부담 경감·대출 허용 조치의 발표·시행',
    'F1': '방향 변경: 제목 키워드 오인. 제목 문구로 실제 방향을 정함',
    'X1': '제외: 예고·해명·입장·참고·점검회의·간담회·이행 점검 등 제목에 새 조치가 없는 자료',
    'X2': '제외: 공급·정비사업·PF 지원(공급 확대=중장기 하락 압력, 사업 규제 완화=상승 신호로 해석이 갈림)',
    'X3': '제외: 피해자 지원·연구용역 등 시장 방향과 무관',
    'X4': '제외: 한 발표 안에 강화·완화가 함께 있음',
}
# (날짜, 제목 앞부분) → (검토 후 구분, rule_id, 근거). 2020-01 이후 policy_events.csv 47행 전부. 결과를 보기 전에 정함.
REVIEW = [
    ('2020-01-16', '‘19.12.16. 「 주택 시장 안정화', '강화', 'R1', '12.16 대책 중 전세대출 조치 시행'),
    ('2020-05-06', '수도권 주택 공급 기반 강화', '제외', 'X2', "'강화'는 공급 기반 강화. 수요 억제 아님"),
    ('2020-06-17', '[보도참고] 주택 시장 안정을 위한 관리방안', '강화', 'R1', '6.17 관리방안 발표'),
    ('2020-06-30', '[보도참고] 「 주택 시장 안정을 위한 관리방안(6.17', '강화', 'R1', '6.17 주택담보대출 후속조치 시행'),
    ('2020-06-30', '소규모 주택 정비사업 활성화', '제외', 'X2', '정비사업 지원'),
    ('2020-07-10', '[보도참고] 「 주택 시장 안정 보완대책(7.10', '강화', 'R1', '7.10 보완대책 금융부문 조치 시행'),
    ('2020-07-28', '[보도참고] 부동산 시장 안정화를 위한 「종합', '강화', 'R1', '종부세·소득세·법인세 개정안 기재위 의결'),
    ('2020-11-03', '「 부동산 공시가격 현실화 계획」', '제외', 'X4', "공시가격 현실화(부담↑)와 '재산세 부담 완화'가 한 발표에 함께"),
    ('2021-03-23', '[보도참고] 「가계부채 관리방안」은 4월중', '제외', 'X1', "'발표될 예정입니다' — 예고"),
    ('2021-03-29', '「 부동산 투기근절 및 재발방지대책」', '강화', 'R1', '투기근절 대책 발표'),
    ('2021-04-29', '[보도자료] 「 가계부채 관리방안」발표', '강화', 'R1', '가계부채 관리방안 발표'),
    ('2021-10-26', '[보도자료] 「가계부채 관리 강화방안」', '강화', 'R1', '가계부채 관리 강화방안 발표'),
    ('2022-01-30', '정부는 확고한 주택시장 안정을 위해', '제외', 'X1', "'흔들림 없이 추진해나가겠습니다' — 입장 자료, 새 조치 없음"),
    ('2022-04-11', '(보도자료) 1세대 1 주택 자 종부세 완화방안', '제외', 'X1', "'관련 이슈 및 … 정부 입장' — 입장 자료('중과' 키워드로 강화 오인)"),
    ('2022-06-21', '제1차 부동산 관계장관회의 개최, 임대차', '완화', 'F1', "제목 '3분기 추진 정상화 과제'; 같은 패키지의 6.27 자료 제목이 '전세대출 보증 연장 허용'('안정' 키워드로 강화 오인)"),
    ('2022-06-27', '[보도참고] 고가주택에 대한 전세대출 보증 연장', '완화', 'F1', "제목 '전세대출 보증 연장 허용'('안정' 키워드로 강화 오인)"),
    ('2023-05-23', '부동산 이상거래 선별 고도화 방안 연구용역', '제외', 'X3', "'연구용역 착수'"),
    ('2023-09-26', '제6차 부동산 관계장관회의 개최 - 주택공급', '제외', 'X2', '주택공급 활성화 방안(공급)'),
    ('2023-10-05', '[보도자료] ｢주택공급 활성화 방안｣ 금융분야', '제외', 'X1', "'추진계획 점검·소통회의'"),
    ('2023-10-11', '[참고] 「 주택 공급 활성화 방안」 주택 업계', '제외', 'X1', "'[참고] … 소통 간담회'"),
    ('2023-10-16', '「주택공급 활성화 방안」 하위법령', '제외', 'X2', '공급 방안 하위법령 입법예고'),
    ('2023-10-25', '[참고] 관계기관 합동 ‘ 주택 공급 활성화', '제외', 'X1', "'[참고] … 후속조치 점검'"),
    ('2023-10-25', '주택 공급 활성화 방안 이행상황 점검', '제외', 'X1', "'이행상황 점검'"),
    ('2024-05-30', '[보도자료] 부동산 PF 연착륙 대책 관련 한시적 금융 규제완화 1차', '제외', 'X2', 'PF 금융 지원'),
    ('2024-06-16', '“ 전세 사기 피해자 주거안정 지원 강화방안”', '제외', 'X3', "전세사기 피해자 지원('강화방안' 키워드로 강화 오인)"),
    ('2024-07-01', '[보도자료] 부동산 PF 연착륙 대책 관련 한시적 금융 규제완화 조치 완료', '제외', 'X2', 'PF 금융 지원'),
    ('2024-11-14', '[보도자료] 부동산 PF 제도 개선방안', '제외', 'X2', 'PF 제도·주택공급'),
    ('2024-11-26', '[보도참고] 올해도 종합 부동산 세 정상화', '제외', 'X1', "'정상화 효과 지속' — 기존 조치 효과 설명, 새 조치 없음"),
    ('2025-02-27', "[보도자료] '25년도 가계부채 관리방안 발표", '강화', 'R1', "'25년도 가계부채 관리방안 발표"),
    ('2025-03-19', '[보도자료] ｢주택시장 안정화 방안｣ 발표', '강화', 'R1', '주택시장 안정화 방안 발표'),
    ('2025-05-20', '[보도자료] 3단계 스트레스 DSR', '강화', 'R1', '3단계 스트레스 DSR 시행방안 확정·발표'),
    ('2025-06-27', '[보도자료] 「긴급 가계부채 점검회의」를 개최하여', '강화', 'R1', "'가계부채 관리 강화 방안 발표'(회의이지만 제목에 새 조치 발표)"),
    ('2025-07-25', '[보도자료] 관계기관 합동 「가계부채 점검회의」 개최', '제외', 'X1', "'이행 상황 및 우회수단 점검'"),
    ('2025-09-07', '「주택공급 확대방안」 관련 「긴급 가계부채 점검회의」', '제외', 'X1', '점검회의, 제목에 새 조치 없음(X1을 다른 점검회의와 같게 적용)'),
    ('2025-10-15', '「주택시장 안정화 대책」 관련 「긴급 가계부채 점검회의」 개최 - 주택시', '강화', 'R1', "'대출수요 관리 방안 발표'"),
    ('2025-10-15', '토지거래허가구역·규제지역 지정', '강화', 'R1', '토허구역·규제지역 지정, 대출규제 보완'),
    ('2025-10-15', "' 주택 시장 안정화 대책' 관련 '긴급 가계부채", '제외', 'X1', '점검회의, 제목에 새 조치 없음(같은 날 대책 발표 행이 따로 있음)'),
    ('2025-10-15', '「 주택 시장 안정화 대책」 발표', '강화', 'R1', '10.15 주택시장 안정화 대책 발표'),
    ('2025-10-20', '9.7 주택 공급 확대방안 후속조치정비사업', '제외', 'X2', '정비사업 기금 지원'),
    ('2025-10-21', '<새정부 「 주택 공급 확대방안(9.7)」 후속조치> 우리동네', '제외', 'X2', '소규모 정비 기준 완화(공급)'),
    ('2025-10-26', '「주택시장 안정화 대책」 시행 관련 수도권', '강화', 'R1', '시장 교란행위 집중조사(투기 단속)'),
    ('2025-11-03', '<9.7 주택 공급 확대방안 후속조치> 주택 건설사업', '제외', 'X2', '인허가 부담 완화(공급)'),
    ('2025-11-07', '<새정부 주택 공급 확대방안(9.7) 후속조치> 모듈러', '제외', 'X2', '모듈러 공법(공급)'),
    ('2025-12-08', '<새정부 주택 공급 확대방안(9.7) 후속조치> 연계형', '제외', 'X2', '정비사업 요건 완화(공급)'),
    ('2026-04-01', "- 부동산 시장과 금융의 절연을 위한 -「'26년도", '강화', 'R1', "'26년도 가계부채 관리방안 발표"),
    ('2026-04-06', '<새정부 주택 공급 확대방안(9.7) 후속조치> 도심', '제외', 'X2', '공공주택 용적률 완화(공급)'),
    ('2026-04-20', "지역 주택 조합 '희망고문' 멈춘다", '제외', 'X3', '조합원 피해 예방'),
]


def window_end():
    return lag.gu_prices().index.max() - 12


def review_policy(last_origin):
    p = pd.read_csv(ROOT/'data/proc/policy_events.csv')
    p = p[p.date >= '2020-01-01'].reset_index(drop=True)
    assert len(p) == len(REVIEW), (len(p), len(REVIEW))
    out = []
    for (_, r), (date, head, label, rid, reason) in zip(p.iterrows(), REVIEW):
        assert r.date == date and r.title.startswith(head), (r.date, r.title, date, head)
        out.append(dict(date=r.date, ym=r.date[:7], dept=r.dept, title=r.title, 구분_orig=r['구분'], 구분_reviewed=label,
                        changed=label != r['구분'], rule_id=rid, reason=reason,
                        in_window=pd.Period(r.date[:7], freq='M') <= last_origin))
    out = pd.DataFrame(out)
    out.to_csv(OUT/'policy_events_reviewed.csv', index=False)
    pd.DataFrame([dict(rule_id=k, criterion=v) for k, v in CRITERIA.items()]).to_csv(OUT/'policy_review_criteria.csv', index=False)
    return out


def policy_months(rev, col):
    """행 → 사건월. 같은 달 강화·완화가 함께 있으면 혼재."""
    r = rev[rev[col].isin(['강화', '완화'])]
    g = r.groupby('ym')[col].agg(lambda s: '혼재' if s.nunique() > 1 else s.iloc[0])
    sig = g.map({'완화': 'U', '강화': 'D', '혼재': 'mixed'})
    return sig.rename(index=lambda s: pd.Period(s, freq='M'))


def rate_events(last_origin):
    r = pd.read_csv(ROOT/'data/raw/rate/bok_base_rate_changes.csv')
    r.columns = ['date', 'rate']
    r['change'] = r.rate.diff()
    r = r[r.date >= '2020-01-01'].copy()
    r['ym'] = r.date.str[:7]
    r['signal'] = np.where(r.change < 0, 'U', 'D')
    r['in_window'] = [pd.Period(m, freq='M') <= last_origin for m in r.ym]
    r['in_excl_2022_06_2023_03'] = [pd.Period(m, freq='M') in EXCL for m in r.ym]
    assert r.ym.is_unique
    return r


def monthly_rate(last):
    r = pd.read_csv(ROOT/'data/raw/rate/bok_base_rate_changes.csv')
    r.columns = ['date', 'rate']
    r['ym'] = pd.PeriodIndex(r.date.str[:7], freq='M')
    end = r.groupby('ym').rate.last()
    months = pd.period_range(end.index.min(), last, freq='M')
    return end.reindex(months).ffill()


def masks(sig, origins):
    s = pd.Series(sig).reindex(origins)
    return s.eq('U').to_numpy(), s.eq('D').to_numpy(), s.eq('mixed').to_numpy()


def event_boot(v, up, down, rng):
    """U 사건월과 D 사건월을 따로 복원 추출(층화)."""
    iu, idn = np.flatnonzero(up), np.flatnonzero(down)
    n = 4000
    res = {}
    cu = v[iu][rng.integers(len(iu), size=(n, len(iu)))] if len(iu) else np.full((n, 1), np.nan)
    cd = v[idn][rng.integers(len(idn), size=(n, len(idn)))] if len(idn) else np.full((n, 1), np.nan)
    res['up_mean'], res['down_mean'] = cu.mean(1), cd.mean(1)
    res['diff'] = res['up_mean'] - res['down_mean']
    # 빈 그룹은 NaN을 전파한다(NaN에 부등호를 쓰면 False가 되어 0으로 세지는 것을 막는다)
    res['agree_up'] = (cu > 0).mean(1) if len(iu) else np.full(n, np.nan)
    res['agree_down'] = (cd < 0).mean(1) if len(idn) else np.full(n, np.nan)
    res['agree_balanced'] = (res['agree_up'] + res['agree_down'])/2
    return res


def run_variant(price, origins, signal, variant, sig, sample):
    up, down, mixed = masks(sig, origins)
    none = ~(up | down | mixed)
    rows, iv = [], []
    for k in KS:
        ch = lag.cumulative(price, origins, k)
        v = ch.change.to_numpy()
        assert np.isfinite(v).all()
        est = lag.stats(v, up, down)
        rows.append(dict(signal=signal, variant=variant, sample=sample, k=k, months=len(v), up_n=int(up.sum()), down_n=int(down.sum()),
                         mixed_n=int(mixed.sum()), none_n=int(none.sum()), none_mean=float(v[none].mean()) if none.any() else np.nan,
                         min_districts=int(ch.districts.min()), **{m: float(x) for m, x in est.items()}))
        idx = spec.blocks(len(v), 12, np.random.default_rng(42))
        rep = lag.stats(v[idx], up[idx], down[idx])
        for m, x in est.items():
            ok = np.isfinite(rep[m])
            lo, hi = np.nanquantile(rep[m], [.025, .975]) if ok.any() else (np.nan, np.nan)
            iv.append(dict(signal=signal, variant=variant, sample=sample, k=k, method='block12', metric=m, estimate=float(x),
                           lo=lo, hi=hi, share_valid=float(ok.mean())))
        rep = event_boot(v, up, down, np.random.default_rng(42))
        for m, r in rep.items():
            ok = np.isfinite(r)
            lo, hi = np.nanquantile(r, [.025, .975]) if ok.any() else (np.nan, np.nan)
            iv.append(dict(signal=signal, variant=variant, sample=sample, k=k, method='event', metric=m, estimate=float(est[m]),
                           lo=lo, hi=hi, share_valid=float(ok.mean())))
    return rows, iv


def verdict(lo, hi):
    if not np.isfinite(lo):
        return '판단 불가'
    return '추종' if lo > .5 else '역행' if hi < .5 else '구분 불가'


def summarize(rows, iv):
    """신호·변형·표본마다 비교표 한 행."""
    out = []
    for key, g in rows.groupby(['signal', 'variant', 'sample'], sort=False):
        g = g.set_index('k')
        u, d = int(g.up_n.iloc[0]), int(g.down_n.iloc[0])
        ok = u >= MIN_EVENTS and d >= MIN_EVENTS
        rec = dict(signal=key[0], variant=key[1], sample=key[2], up_n=u, down_n=d, mixed_n=int(g.mixed_n.iloc[0]))
        best, best_gap, verdicts = None, 0, []
        for k in KS:
            b = iv[(iv.signal == key[0]) & (iv.variant == key[1]) & (iv['sample'] == key[2]) & (iv.k == k)]
            bb = b[b.method == 'block12'].set_index('metric')
            be = b[b.method == 'event'].set_index('metric')
            vb = verdict(*bb.loc['agree_balanced', ['lo', 'hi']]) if ok else '판단 불가'
            ve = verdict(*be.loc['agree_balanced', ['lo', 'hi']]) if ok else '판단 불가'
            verdicts.append(vb)
            if ok and vb in ('추종', '역행'):
                gap = bb.loc['agree_balanced', 'lo'] - .5 if vb == '추종' else .5 - bb.loc['agree_balanced', 'hi']
                if gap > best_gap:
                    best, best_gap = k, gap
            if k in SHOW_K:
                flag = lambda s: '' if s >= .95 else f'*{s:.2f}'
                if ok:
                    rec[f'k{k}_diff'] = (f"{g.loc[k, 'diff']:+.2f} [{bb.loc['diff', 'lo']:+.2f}, {bb.loc['diff', 'hi']:+.2f}]"
                                         f"{flag(bb.loc['diff', 'share_valid'])}")
                    rec[f'k{k}_balanced'] = (f"{g.loc[k, 'agree_balanced']:.2f} [{bb.loc['agree_balanced', 'lo']:.2f}, "
                                             f"{bb.loc['agree_balanced', 'hi']:.2f}]{flag(bb.loc['agree_balanced', 'share_valid'])}")
                    rec[f'k{k}_diff_event_ci'] = f"[{be.loc['diff', 'lo']:+.2f}, {be.loc['diff', 'hi']:+.2f}]"
                    rec[f'k{k}_balanced_event_ci'] = f"[{be.loc['agree_balanced', 'lo']:.2f}, {be.loc['agree_balanced', 'hi']:.2f}]"
                else:
                    rec[f'k{k}_diff'] = rec[f'k{k}_balanced'] = '판단 불가'
                    rec[f'k{k}_diff_event_ci'] = rec[f'k{k}_balanced_event_ci'] = ''
                rec[f'k{k}_verdict'] = vb
                rec[f'k{k}_verdict_event'] = ve
                rec[f'k{k}_agree_up'] = round(g.loc[k, 'agree_up'], 3) if u else np.nan
                rec[f'k{k}_agree_down'] = round(g.loc[k, 'agree_down'], 3) if d else np.nan
                rec[f'k{k}_base_rise'] = round(g.loc[k, 'base_rise'], 3)
        s = set(verdicts)
        rec['best_k'] = best if best else ('판단 불가' if not ok else '없음')
        rec['verdict'] = ('판단 불가' if not ok else '혼재' if {'추종', '역행'} <= s else '추종' if '추종' in s
                          else '역행' if '역행' in s else '구분 불가')
        rec['verdicts_by_k'] = ' '.join(f'{k}:{v[0] if v != "판단 불가" else "-"}' for k, v in zip(KS, verdicts))
        out.append(rec)
    return pd.DataFrame(out)


def inference_status(df):
    """행마다 추론 가능 여부. U·D 중 5건 미만 그룹이 있으면, 그 그룹에 기대는 지표는 '판단 불가'(점추정은 기술용으로만 남김)."""
    up_ok, down_ok = df.up_n >= MIN_EVENTS, df.down_n >= MIN_EVENTS
    if 'metric' not in df:
        return np.where(up_ok & down_ok, '판단 가능', '판단 불가(5건 미만 그룹)')
    m = df.metric
    ok = np.select([m.isin(['up_mean', 'agree_up']), m.isin(['down_mean', 'agree_down']), m.eq('base_rise')],
                   [up_ok, down_ok, True], default=up_ok & down_ok)
    return np.where(ok, '판단 가능', '판단 불가(5건 미만 그룹)')


def news_row():
    n = pd.read_csv(OUT/'news_ax_primary.csv')
    n = n[n.section == 'event_study'].set_index('k')
    u, d = int(n.up_n.iloc[0]), int(n.down_n.iloc[0])
    ok = u >= MIN_EVENTS and d >= MIN_EVENTS        # 뉴스 경로에도 같은 사건 수 규칙(시차별 판정까지)
    rec = dict(signal='news_ax', variant='ax_sign (사후 주 결과)', sample='full', up_n=u, down_n=d, mixed_n=0)
    best, best_gap = None, 0
    flag = lambda s: '' if s >= .95 else f'*{s:.2f}'
    for k in KS:
        r = n.loc[k]
        vb = verdict(r.agree_balanced_lo, r.agree_balanced_hi) if ok else '판단 불가'
        if vb in ('추종', '역행'):
            gap = r.agree_balanced_lo - .5 if vb == '추종' else .5 - r.agree_balanced_hi
            if gap > best_gap:
                best, best_gap = k, gap
        if k in SHOW_K:
            if ok:
                rec[f'k{k}_diff'] = f"{r['diff']:+.2f} [{r.diff_lo:+.2f}, {r.diff_hi:+.2f}]{flag(r.diff_share_valid)}"
                rec[f'k{k}_balanced'] = f"{r.agree_balanced:.2f} [{r.agree_balanced_lo:.2f}, {r.agree_balanced_hi:.2f}]{flag(r.agree_balanced_share_valid)}"
            else:
                rec[f'k{k}_diff'] = rec[f'k{k}_balanced'] = '판단 불가'
            rec[f'k{k}_verdict'] = vb
            rec[f'k{k}_agree_up'], rec[f'k{k}_agree_down'], rec[f'k{k}_base_rise'] = round(r.agree_up, 3), round(r.agree_down, 3), round(r.base_rise, 3)
    vs = [verdict(n.loc[k].agree_balanced_lo, n.loc[k].agree_balanced_hi) if ok else '판단 불가' for k in KS]
    s = set(vs)
    rec['best_k'] = best if best else ('판단 불가' if not ok else '없음')
    rec['verdict'] = '판단 불가' if not ok else '혼재' if {'추종', '역행'} <= s else '추종' if '추종' in s else '역행' if '역행' in s else '구분 불가'
    rec['verdicts_by_k'] = ' '.join(f'{k}:{v[0] if v != "판단 불가" else "-"}' for k, v in zip(KS, vs))
    return rec


def bonferroni_check(price, origins, rsig):
    """민감도(검토 지적 3): 신호별 12개 시차에 Bonferroni 백분위 구간(2.5%/12, 1−2.5%/12)을 같은 블록 추출(블록 12, 4000회, 시드 42)로 낸다.
    뉴스는 lag2020/event_months.csv의 ax 기준월별 변동률·그룹을 그대로 쓴다(56번과 같은 블록 인덱스). 꼬리당 약 8개 반복에 기대는 확인용이다."""
    a = .025/len(KS)
    em = pd.read_csv(ROOT/'out/lag2020/event_months.csv')
    em = em[em['index'] == 'ax']
    up_r, down_r, _ = masks(rsig, origins)
    out = []
    for k in KS:
        e = em[em.k == k]
        assert (e.ym.to_numpy() == origins.astype(str)).all()
        rate_v = lag.cumulative(price, origins, k).change.to_numpy()
        for signal, v, up, down in (('news_ax', e.change.to_numpy(), e.group.eq('up').to_numpy(), e.group.eq('down').to_numpy()),
                                    ('rate', rate_v, up_r, down_r)):
            idx = spec.blocks(len(v), 12, np.random.default_rng(42))
            rep_ = lag.stats(v[idx], up[idx], down[idx])['agree_balanced']
            est = lag.stats(v, up, down)['agree_balanced']
            lo, hi = np.nanquantile(rep_, [a, 1 - a])
            nu, nd = int(up.sum()), int(down.sum())
            vb = verdict(lo, hi) if nu >= MIN_EVENTS and nd >= MIN_EVENTS else '판단 불가'     # 5건 미만 그룹 규칙
            out.append(dict(signal=signal, k=k, up_n=int(up.sum()), down_n=int(down.sum()), metric='agree_balanced', estimate=float(est),
                            lo_bonf=lo, hi_bonf=hi, share_valid=float(np.isfinite(rep_).mean()), verdict_bonf=vb))
    return pd.DataFrame(out)


def rate_granger(last):
    monthly = g15.monthly_series()
    window = pd.period_range(START, last, freq='M')
    rate = monthly_rate(last)
    out = []
    for target in ('price_return', 'pooled_return'):
        data = monthly[['price_return', 'pooled_return']].reindex(window).copy()
        data['tone'] = rate.diff().reindex(window)
        table, _ = g15.granger(data, target, np.random.default_rng(42))
        t = table[table.source.eq('tone')].copy()
        t['p_holm_rate_only'] = multipletests(t.p, method='holm')[1]
        t['hac_p_holm_rate_only'] = multipletests(t.hac_p, method='holm')[1]
        t = t.rename(columns={'p_holm': 'p_holm_15_both_dirs', 'hac_p_holm': 'hac_p_holm_15_both_dirs'})
        t['source'] = 'd_base_rate'
        t['nonzero_months'] = int(data.tone.ne(0).sum())
        out.append(t)
    return pd.concat(out, ignore_index=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    last_origin = window_end()
    if sys.argv[1:] == ['review']:
        rev = review_policy(last_origin)
        print(rev[['date', '구분_orig', '구분_reviewed', 'rule_id', 'in_window']].to_string())
        return
    rev = pd.read_csv(OUT/'policy_events_reviewed.csv')        # 결과를 보기 전에 저장한 검토표를 입력으로 쓴다
    price = lag.gu_prices()
    last = price.index.max()
    origins = pd.period_range(START, last - 12, freq='M')

    pol = {'reviewed': policy_months(rev, '구분_reviewed'), 'orig': policy_months(rev, '구분_orig')}
    pm = pd.concat(pol, axis=1).rename_axis('ym').reset_index()
    pm['ym'] = pm.ym.astype(str)
    pm['in_window'] = [pd.Period(m, freq='M') <= origins[-1] for m in pm.ym]
    pm.to_csv(OUT/'policy_event_months.csv', index=False)

    rate = rate_events(origins[-1])
    rate.to_csv(OUT/'rate_events.csv', index=False)
    rsig = pd.Series(rate.signal.to_numpy(), index=pd.PeriodIndex(rate.ym, freq='M'))

    # (b) 겹침: 금리 사건월과 정책 사건월
    ov = []
    for m in sorted(set(rsig.index) | set(pol['reviewed'].index) | set(pol['orig'].index)):
        r, pr, po = rsig.get(m), pol['reviewed'].get(m), pol['orig'].get(m)
        if r is None or (pr is None and po is None):
            continue
        rel = lambda p: '' if p is None else ('같음' if p == r else '반대' if p in ('U', 'D') else '혼재')
        ov.append(dict(ym=str(m), rate=r, policy_reviewed=pr or '', policy_orig=po or '', reviewed_vs_rate=rel(pr), orig_vs_rate=rel(po),
                       in_window=m <= origins[-1]))
    pd.DataFrame(ov).to_csv(OUT/'event_overlap.csv', index=False)

    variants = [('rate', 'all_changes', rsig), ('policy', 'reviewed', pol['reviewed']), ('policy', 'orig', pol['orig'])]
    rows, iv = [], []
    for sample, ori in (('full', origins), ('excl_2022-06_2023-03', origins[~origins.isin(EXCL)])):
        for signal, variant, sig in variants:
            r, i = run_variant(price, ori, signal, variant, sig, sample)
            rows += r
            iv += i
    rows, iv = pd.DataFrame(rows), pd.DataFrame(iv)
    counts = rows[['signal', 'variant', 'sample', 'k', 'up_n', 'down_n']]
    iv = iv.merge(counts, on=['signal', 'variant', 'sample', 'k'], how='left')
    rows['inference'] = inference_status(rows)
    iv['inference'] = inference_status(iv)
    rows.to_csv(OUT/'event_study.csv', index=False)
    iv.to_csv(OUT/'event_study_intervals.csv', index=False)

    comp = pd.concat([pd.DataFrame([news_row()]), summarize(rows, iv)], ignore_index=True)
    comp.to_csv(OUT/'comparison.csv', index=False)

    gr = rate_granger(last)
    gr.to_csv(OUT/'rate_granger.csv', index=False)

    bonf = bonferroni_check(price, origins, rsig)
    bonf.to_csv(OUT/'bonferroni_check.csv', index=False)
    print(bonf.round(3).to_string(index=False))

    pd.set_option('display.width', 300, 'display.max_columns', 60, 'display.max_colwidth', 40)
    print(f'가격 끝달 {last} | 기준월 {origins[0]}~{origins[-1]} ({len(origins)}개월)')
    print(pm.to_string(index=False))
    print(pd.DataFrame(ov).to_string(index=False))
    print(rows[rows['sample'] == 'full'].round(3).to_string(index=False))
    print(comp.T.to_string())
    print(gr[['price_series', 'lags', 'n', 'nonzero_months', 'p', 'hac_p', 'p_holm_rate_only', 'hac_p_holm_rate_only']].round(3).to_string(index=False))


if __name__ == '__main__':
    main()
