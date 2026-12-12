"""유튜브 점수의 1·3·6개월 점검에 덧붙인 확인 네 가지 (2026-12-13).

사용자 지시(2026-12-13): 1·3·6개월 단위로 다시 점검하고, 놓친 부분이 없는지 본다. 결과를 본 뒤의 사후 확인이다.

(1) 업로드 시점 기준: 지금까지는 '전망한 달의 월 평균 지수 → h개월 뒤 월 평균 지수'를 봤다. 영상이 월말에 올라오면 그 달 지수는 이미 나온 값이다.
    주간 지수가 있으므로 '영상을 올린 날의 지수 → 14·28·63·91일이 지난 뒤 첫 조사일의 지수'로 다시 잰다(보름·1·2·3개월). 날짜는 달력으로 센다.
    직전 추세는 올린 날 7일 전까지 조사된 값에서 91일 전까지. [Codex 검토 반영: 처음에는 조사 순번을 더해 빈 주가 있으면 기간이 달라졌다]
(2) 전망의 기한·지역: 유튜버가 말한 기한(없음/단기/장기)과 지역(서울/수도권/미특정)에 따라 결과가 달라지는지.
(3) 하락 달의 수: 가격 기준·기한별로 내린 달이 몇 달이고 몇 번의 하락 구간에 몰려 있는지.
(4) 검정의 개수: 97번 채널별 검정이 몇 개였고, 보정 전 p<0.05가 우연으로 기대되는 수보다 많은지.

입력: poc/data/datasets/youtube_monthly/monthly_claims.csv, reports/youtube_monthly/셀별_가격대조.csv, 가설검정.csv, poc/data/raw/weekly_index/
출력: reports/youtube_monthly/기한별_추가확인.xlsx
실행: poc/.venv/bin/python -I poc/src/99_youtube_horizon_checks.py
"""
import importlib.util
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

warnings.filterwarnings('ignore')
POC = Path(__file__).resolve().parents[1]
YT = POC.parent / 'reports/youtube_monthly'
RAW = POC / 'data/raw/weekly_index'
DATA = POC / 'data/datasets/youtube_monthly'
_s = importlib.util.spec_from_file_location('m95', POC / 'src/95_youtube_by_channel.py')
m95 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(m95)
m90, m66 = m95.m94.m90, m95.m94.m66
SEED = 42
WEEKS = {0.5: 2, 1: 4, 2: 9, 3: 13}      # [2026-12-13 사용자 지시] 1·2·3개월. 보름(2주)은 주간 지수로만 잴 수 있어 여기서만 본다
HS = (1, 2, 3)
r1 = lambda v, k=1: None if v is None or pd.isna(v) else round(float(v), k)


def weekly():
    r = pd.read_csv(RAW / 'reb_매매가격지수.csv')
    r = r[(r.지역경로 == '서울') & (r.구분 == '원자료')]
    k = pd.read_csv(RAW / 'kb_아파트_가격지수.csv', dtype={'지역코드': str})
    k = k[(k.지역코드 == '1100000000') & (k.거래구분 == '매매')]
    out = {}
    for name, d in (('부동산원 지수', r), ('KB 지수', k)):
        s = d.assign(dt=pd.to_datetime(d.날짜)).groupby('dt').값.mean().sort_index()
        out[name] = s
    return out


def compare(x, rng, h):
    """x: ym, pred(U/D/N), actual_dir(U/D), mom_dir. 적중률과 기준선 대비 차이(월 단위 블록 붓스트랩)."""
    x = x[x.actual_dir.isin(['U', 'D'])]
    if not len(x):
        return {}
    hit = (x.pred == x.actual_dir).astype(float)
    up = (x.actual_dir == 'U').astype(float)
    mo = (x.mom_dir == x.actual_dir).astype(float)
    per = pd.DataFrame({'ym': x.ym, 'hit': hit, 'up': up, 'mo': mo, 'n': 1.0}).groupby('ym').sum()
    rows = {m: per.loc[m].to_numpy(float) for m in per.index}
    L = max(int(np.ceil(h)), 3)
    out = dict(셀=len(x), 달=len(per), 유튜브_pct=r1(100 * hit.mean()), 항상상승_pct=r1(100 * up.mean()), 직전추세_pct=r1(100 * mo.mean()))
    for name, j in (('항상상승', 1), ('직전추세', 2)):
        lo, hi, _ = m66.block_boot(rows, lambda s, j=j: (s[0] - s[j]) / s[3] if s[3] > 0 else np.nan, L, rng)
        out[f'{name}_차이_pp'] = r1(100 * (hit.mean() - [None, up, mo][j].mean()))
        out[f'{name}_lo'], out[f'{name}_hi'] = (r1(100 * lo), r1(100 * hi)) if not pd.isna(lo) else (None, None)
        out[f'{name}_판정'] = m66.verdict(lo, hi, len(per), len(x))
    pu = x[x.actual_dir == 'U']
    pdn = x[x.actual_dir == 'D']
    a = (pu.pred == 'U').mean() if len(pu) else np.nan
    b = (pdn.pred == 'D').mean() if len(pdn) else np.nan
    out['균형적중률_pct'] = r1(100 * np.nanmean([a, b])) if len(pu) and len(pdn) else None
    return out


def main():
    rng = np.random.default_rng(SEED)
    claims = pd.read_csv(DATA / 'monthly_claims.csv', dtype={'ym': str})
    claims = claims[claims.score.notna()].copy()
    claims['s5'] = claims.score.map(m90.five)
    claims['pred'] = np.where(claims.s5 > 0, 'U', np.where(claims.s5 < 0, 'D', 'N'))
    claims['up_dt'] = pd.to_datetime(claims.upload)
    cells = pd.read_csv(YT / '셀별_가격대조.csv', dtype={'ym': str})
    d, _ = m95.all_rows()
    wk = weekly()
    order = [c for c in m90.CH_ORDER if c in set(claims.channel)]

    # ---------- (1) 업로드 주 기준
    one, one_ch, size = [], [], []
    for name, s in wk.items():
        dates = s.index
        for h, w in WEEKS.items():
            rows = []
            # [2026-12-13 Codex 검토 반영] 조사 순번이 아니라 달력 날짜로 잰다. KB 지수는 빈 주가 34개 있어 '13번째 뒤 조사'가 91일이 아닌 경우가 많았고,
            # 보름 비교는 종료일이 올린 날에서 8~21일 뒤였다. 시작 = 올린 날 또는 그 전의 가장 가까운 조사일, 종료 = 올린 날에서 7w일이 지난 뒤 첫 조사일.
            # 직전 추세는 올린 날 7일 전까지의 조사일(그때 이미 공표된 값)에서 91일 전까지. 추세가 0이면 방향 없음(N)으로 두어 맞힌 것으로 세지 않는다.
            for r in claims.itertuples():
                i = dates.searchsorted(r.up_dt, side='right') - 1
                j = dates.searchsorted(r.up_dt + pd.Timedelta(days=7 * w), side='left')
                a = dates.searchsorted(r.up_dt - pd.Timedelta(days=7), side='right') - 1
                b = dates.searchsorted(dates[a] - pd.Timedelta(days=91), side='right') - 1 if a >= 0 else -1
                if i < 0 or b < 0 or j >= len(dates):
                    continue
                act = (s.iloc[j] / s.iloc[i] - 1) * 100
                mom = (s.iloc[a] / s.iloc[b] - 1) * 100
                rows.append(dict(channel=r.channel, ym=r.ym, s5=r.s5, pred=r.pred, actual=act, actual_dir='U' if act > 0 else 'D' if act < 0 else 'N',
                                 mom_dir='U' if mom > 0 else 'D' if mom < 0 else 'N', days=(dates[j] - r.up_dt).days, span=(dates[j] - dates[i]).days))
            x = pd.DataFrame(rows)
            mm = d[(d.measure == name) & (d.h == h)]
            one.append(dict(가격기준=name, h=h, 기준='올린 날 → %d일 뒤 첫 조사일' % (7 * w), **compare(x, rng, h), 점수_순위상관=round(spearmanr(x.s5, x.actual)[0], 3)))
            if len(mm):
                one.append(dict(가격기준=name, h=h, 기준='월 평균 → h개월 뒤(기존)', **compare(mm, rng, h), 점수_순위상관=round(spearmanr(mm.score, mm.actual)[0], 3)))
            # 주간 지수의 크기: 변화율 절댓값의 중앙값, 직전 13주 추세와 같은 방향으로 간 비율
            size.append(dict(가격기준=name, h=h, 주=w, 변화율_절댓값_중앙값=round(float(x.actual.abs().median()), 3), 변화율_02pct_이내_pct=r1(100 * (x.actual.abs() < 0.2).mean()),
                             올린날에서_종료일까지_일수=f'{int(x.days.min())}~{int(x.days.max())}', 시작_종료_조사일_간격_일수=f'{int(x.span.min())}~{int(x.span.max())}',
                             변화_0=int((x.actual_dir == 'N').sum()), 추세_0=int((x.mom_dir == 'N').sum())))
            for ch in order:
                c = compare(x[x.channel == ch], rng, h)
                if c:
                    one_ch.append(dict(가격기준=name, h=h, 채널=ch, **c))
    one, one_ch, size = pd.DataFrame(one), pd.DataFrame(one_ch), pd.DataFrame(size).drop_duplicates()

    # ---------- (2) 기한·지역별
    meta = claims[['channel', 'ym', 'score_horizon', 'target']]
    dm = d.merge(meta, on=['channel', 'ym'], how='left')
    subsets = [('전부', lambda x: x), ('기한: 언급 없음', lambda x: x[x.score_horizon == '기한 언급 없음']), ('기한: 단기(1년 이내)', lambda x: x[x.score_horizon == '단기(1년 이내)']),
               ('기한: 장기(1년 초과)', lambda x: x[x.score_horizon == '장기(1년 초과)']), ('기한: 장기 제외', lambda x: x[x.score_horizon != '장기(1년 초과)']),
               ('지역: 서울', lambda x: x[x.target == '서울']), ('지역: 수도권', lambda x: x[x.target == '수도권']), ('지역: 전국·미특정', lambda x: x[x.target == '전국·지역 미특정']),
               ('지역: 서울+수도권', lambda x: x[x.target.isin(['서울', '수도권'])])]
    two = []
    for mname in m95.MEASURES:
        for h in HS:
            x = dm[(dm.measure == mname) & (dm.h == h)]
            for label, f in subsets:
                c = compare(f(x), rng, h)
                if c:
                    two.append(dict(가격기준=mname, h=h, 표본=label, **c))
    two = pd.DataFrame(two)

    # ---------- (3) 하락 달의 수와 하락 구간
    three = []
    for mname in m95.MEASURES:
        for h in HS:
            x = d[(d.measure == mname) & (d.h == h)].drop_duplicates('ym').sort_values('ym')
            dn = x[x.actual_dir == 'D'].ym.tolist()
            runs, prev = 0, None
            for ym in dn:
                if prev is None or m66.add_months(prev, 1) != ym:
                    runs += 1
                prev = ym
            in22 = [m for m in dn if '2022-01' <= m <= '2023-06']
            three.append(dict(가격기준=mname, h=h, 달=len(x), 오른달=int((x.actual_dir == 'U').sum()), 내린달=len(dn), 보합=int((~x.actual_dir.isin(['U', 'D'])).sum()),
                              하락구간_수=runs, 내린달_중_2022_01_2023_06_pct=r1(100 * len(in22) / len(dn)) if dn else None))
    three = pd.DataFrame(three)

    # ---------- (4) 검정의 개수
    t = pd.read_csv(YT / '가설검정.csv')
    t = t[t.묶음 == '채널']
    four = []
    for h in HS:
        for label, pc, hc, sign in (('방향 검정', '방향_p', '방향_p_Holm', '방향_차이_pp'), ('추세 이상의 정보', '점수_p', '점수_p_Holm', '점수계수')):
            x = t[(t.h == h) & t[pc].notna()]
            four.append(dict(h=h, 검정=label, 검정_수=len(x), 보정전_p005=int((x[pc] < 0.05).sum()), 우연_기대=round(0.05 * len(x), 1), Holm_p005=int((x[hc] < 0.05).sum()),
                             Holm_중_양=int(((x[hc] < 0.05) & (x[sign] > 0)).sum()), Holm_중_음=int(((x[hc] < 0.05) & (x[sign] < 0)).sum())))
    four = pd.DataFrame(four)

    with pd.ExcelWriter(YT / '기한별_추가확인.xlsx', engine='openpyxl') as xw:
        pd.DataFrame({'항목': ['(1) 업로드 주 기준', '(2) 기한·지역별', '(3) 하락 달', '(4) 검정의 개수', '공통'],
                      '설명': ['월 평균 지수 대신, 영상을 올린 날 직전 조사 주의 지수에서 2·4·9·13주 뒤(보름·1·2·3개월) 지수까지의 변화로 다시 잰 것. 직전 추세는 같은 시점에서 13주 전까지.',
                             '유튜버가 말한 기한과 지역으로 표본을 나눈 것. 기한과 지역은 AI가 분류했다.',
                             '기한이 길수록 겹치는 구간이 많아 실제로 독립인 표본은 달 수보다 적다. 하락 구간 수는 내린 달이 이어진 덩어리의 수.',
                             '97번 채널별 검정의 수와, 보정 전 p<0.05가 우연으로 기대되는 수(검정 수의 5%)보다 많은지.',
                             '사후 확인. 점수는 AI가 매겼다. 상관관계이며 인과가 아니다. 구간은 월 단위 이동 블록 붓스트랩(블록 max(h, 3)개월, 4000회).']}).to_excel(xw, sheet_name='설명', index=False)
        for name, df in (('(1)업로드 주 기준', one), ('(1)변화율 크기', size), ('(1)채널별', one_ch), ('(2)기한·지역별', two), ('(3)하락 달', three), ('(4)검정의 개수', four)):
            df.to_excel(xw, sheet_name=name, index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = 'A2'
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 15
        xw.book['설명'].column_dimensions['B'].width = 130
    pd.set_option('display.width', 250)
    pd.set_option('display.max_columns', 30)
    for title, df in (('(1) 업로드 주 기준', one), ('(1) 변화율 크기', size), ('(1) 채널별: 균형 적중률', one_ch.pivot_table(index='채널', columns=['가격기준', 'h'], values='균형적중률_pct').reindex(order)),
                      ('(2) 기한·지역별', two[two.가격기준.isin(['부동산원 지수', 'KB 지수', '같은 단지·면적 짝'])]), ('(3) 하락 달', three), ('(4) 검정의 개수', four)):
        print(f'\n== {title}')
        print(df.to_string(index=not isinstance(df.index, pd.RangeIndex)))


if __name__ == '__main__':
    main()
