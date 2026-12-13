"""유튜브 월별 대표 영상의 전망을 공식 가격지수(한국부동산원·KB부동산)로 다시 대조한다 (2026-12-12).

사후 분석이다. 실거래가 기준 결과(90번)를 본 뒤, 가격 기준을 공식 지수로 바꿔도 같은지 보려고 추가했다.
바꾼 것은 가격 기준 하나뿐이다. 셀(채널×월)·점수·기한(1·3·6·12개월)·마지막 달(2026-07)·기준선(항상 상승, 직전 추세)·
구간 추정(월 단위 블록 부트스트랩, seed 42)은 90번과 같다.

정한 규칙(결과를 보기 전에 정함):
  - 월 지수 = 그 달에 조사 기준일(월요일)이 든 주간 지수의 평균. 서울 아파트 매매가격지수.
  - 변화율 = (t+h월 지수 / t월 지수 - 1) x 100.  직전 추세 = t-4월 -> t-1월 변화율(90번과 같다).
  - 방향 판정 두 가지를 모두 낸다.
      (가) 보합 ±1.0%: 90번과 같은 기준. 지수는 실거래 중위가보다 움직임이 작아 '보합'으로 빠지는 셀이 많다.
      (나) 부호만: 0보다 크면 상승, 작으면 하락. 지수는 잡음이 작아 부호만으로 방향을 정할 수 있다.
  - 전망 방향은 90번과 같다(점수 +1 이상 상승, -1 이하 하락, 0 보합).

입력: reports/youtube_monthly/셀별_가격대조.csv (90번 출력), poc/data/raw/weekly_index/ (93번 출력)
출력: reports/weekly_index/유튜브_지수기준_대조.xlsx, 유튜브_지수기준_대조.csv, 측정별_월변화.csv
실행: poc/.venv/bin/python -I poc/src/94_youtube_vs_weekly_index.py
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

POC = Path(__file__).resolve().parents[1]
RAW = POC / 'data/raw/weekly_index'
YT = POC.parent / 'reports/youtube_monthly'
OUT = POC.parent / 'reports/weekly_index'

_s = importlib.util.spec_from_file_location('m90', POC / 'src/90_youtube_monthly_score.py')
m90 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(m90)
m66 = m90.m66
BANDS = (('(가) 보합 ±1.0%', 1.0), ('(나) 부호만', 0.0))


def monthly_index():
    r = pd.read_csv(RAW / 'reb_매매가격지수.csv')
    r = r[(r.지역경로 == '서울') & (r.구분 == '원자료')]
    k = pd.read_csv(RAW / 'kb_아파트_가격지수.csv', dtype={'지역코드': str})
    k = k[(k.지역코드 == '1100000000') & (k.거래구분 == '매매')]
    out = {}
    for name, d in (('부동산원 지수', r), ('KB 지수', k)):
        s = d.assign(ym=d.날짜.str[:7]).groupby('ym').값.mean()
        out[name] = s
    return out


def change(s, t, t2):
    if t not in s.index or t2 not in s.index:
        return np.nan
    return (s[t2] / s[t] - 1) * 100


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    base = pd.read_csv(YT / '셀별_가격대조.csv', dtype={'ym': str})
    cells = base[['channel', 'ym', 'phase', 'score', 'pred', 'stance_type']].drop_duplicates(['channel', 'ym'])
    idx = monthly_index()
    rows = []
    for mname, s in idx.items():
        for r in cells.itertuples():
            for h in m66.HORIZONS:
                t2 = m66.add_months(r.ym, h)
                if t2 > m66.FINAL_LAST:
                    continue
                act = change(s, r.ym, t2)
                mom = change(s, m66.add_months(r.ym, -4), m66.add_months(r.ym, -1))
                rows.append(dict(measure=mname, h=h, channel=r.channel, ym=r.ym, phase=r.phase, score=r.score, pred=r.pred, stance_type=r.stance_type, actual=act, mom=mom))
    d = pd.DataFrame(rows)
    res = []
    for bname, band in BANDS:
        dd = d.assign(actual_dir=d.actual.map(lambda v: m90.direction(v, band)), mom_dir=d.mom.map(lambda v: m90.direction(v, band)))
        if band == 0:   # 부호만: 정확히 0이면 보합
            dd.loc[dd.actual == 0, 'actual_dir'] = 'N'
            dd.loc[dd.mom == 0, 'mom_dir'] = 'N'
        for sample, sub in (('점수 있는 달 전부', dd), ('직접 전망만', dd[dd.stance_type == '직접 전망'])):
            rng = np.random.default_rng(m66.SEED)
            for mname in idx:
                for h in m66.HORIZONS:
                    x = sub[(sub.measure == mname) & (sub.h == h)]
                    n_all = len(x)
                    c = m90.compare(x, rng, h)
                    if c:
                        res.append(dict(표본=sample, 가격기준=mname, 방향판정=bname, h=h, 전체셀=n_all, 보합이라_빠진_셀=n_all - c['셀'], **c))
    res = pd.DataFrame(res)
    res.to_csv(OUT / '유튜브_지수기준_대조.csv', index=False, encoding='utf-8-sig')

    # 가격 기준끼리 비교: 2020-01 ~ 마지막 달, 각 달에서 h개월 뒤 방향
    main_tab = base[base.h.isin(m66.HORIZONS)].drop_duplicates(['measure', 'h', 'ym'])[['measure', 'h', 'ym', 'actual']]
    idx_tab = d.drop_duplicates(['measure', 'h', 'ym'])[['measure', 'h', 'ym', 'actual']]
    allm = pd.concat([main_tab, idx_tab], ignore_index=True)
    allm.to_csv(OUT / '측정별_월변화.csv', index=False, encoding='utf-8-sig')
    w = allm.pivot_table(index=['h', 'ym'], columns='measure', values='actual', aggfunc='first').reset_index()
    names = [c for c in ('구 중위가 평균', '같은 단지·면적 짝', '부동산원 지수', 'KB 지수') if c in w.columns]
    agree = []
    for h in m66.HORIZONS:
        x = w[w.h == h]
        row = dict(h=h, 달=len(x))
        for n in names:
            v = x[n].dropna()
            row[f'{n}_상승한_달_pct'] = round(100 * (v > 0).mean(), 1) if len(v) else None
            row[f'{n}_변화율_중앙값'] = round(v.median(), 2) if len(v) else None
        for a, b in (('구 중위가 평균', '부동산원 지수'), ('구 중위가 평균', 'KB 지수'), ('부동산원 지수', 'KB 지수')):
            if a in x.columns and b in x.columns:
                y = x[[a, b]].dropna()
                row[f'부호일치_{a}_대_{b}_pct'] = round(100 * ((y[a] > 0) == (y[b] > 0)).mean(), 1) if len(y) else None
        agree.append(row)
    agree = pd.DataFrame(agree)

    guide = pd.DataFrame({'항목': ['이 파일', '사후 분석', '가격 기준', '방향 판정', '기준선', '판정', '주의'],
                          '설명': ['유튜브 월별 대표 영상의 전망 점수를 실거래가 대신 공식 가격지수(한국부동산원, KB부동산)로 대조한 결과.',
                                 '실거래가 기준 결과를 본 뒤 추가한 분석이다. 가격 기준만 바꾸었고 셀·점수·기한·기준선·구간 추정 방법은 그대로다.',
                                 '서울 아파트 매매가격지수. 월 지수는 그 달 주간 지수의 평균. 변화율은 전망한 달에서 h개월 뒤까지.',
                                 '(가) 변화율이 ±1.0% 안이면 보합으로 보고 뺀다(본 분석과 같은 기준). (나) 부호만 본다. 지수는 움직임이 작아 (가)에서는 빠지는 셀이 많다.',
                                 '항상 상승: 매번 "오른다"고 했을 때의 적중률. 직전 추세: 직전 3개월 방향이 이어진다고 했을 때의 적중률.',
                                 '차이의 95% 구간이 0보다 아래면 "역효과", 위면 "도움 됨", 0을 포함하면 "구분 불가". "구분 불가"는 효과가 없다는 뜻이 아니다.',
                                 '채점은 AI가 했다. 상관관계이며 인과가 아니다. 유튜브 수집이 끝나지 않은 채널은 빠져 있다.']})
    with pd.ExcelWriter(OUT / '유튜브_지수기준_대조.xlsx', engine='openpyxl') as xw:
        res.to_excel(xw, sheet_name='지수 기준 대조', index=False)
        guide.to_excel(xw, sheet_name='읽는 법', index=False)
        agree.to_excel(xw, sheet_name='가격 기준 비교', index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = 'A2'
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 16
        xw.book['읽는 법'].column_dimensions['B'].width = 130
    print('채널', cells.channel.nunique(), '셀', len(cells))
    show = res[(res.표본 == '점수 있는 달 전부')][['가격기준', '방향판정', 'h', '전체셀', '보합이라_빠진_셀', '셀', '달', '실제상승', '실제하락', '유튜브_pct', '항상상승_pct', '직전추세_pct',
                                              '항상상승_차이_pp', '항상상승_lo', '항상상승_hi', '항상상승_판정', '직전추세_차이_pp', '직전추세_lo', '직전추세_hi', '직전추세_판정', '점수_실제변화_Spearman']]
    print(show.to_string(index=False))
    print(agree.T.to_string())


if __name__ == '__main__':
    main()
