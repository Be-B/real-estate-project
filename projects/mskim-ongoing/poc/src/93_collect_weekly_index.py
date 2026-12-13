"""주간 정량 통계 수집: 한국부동산원 주간아파트동향, KB부동산 주간 통계 (2026-12-12).

사용자 지시(2026-12-12): 정량(수치) 데이터로 한국부동산원 주간 통계와 KB부동산 주간 통계를 수집한다.

한국부동산원: 부동산통계정보시스템(R-ONE) '전국주택가격동향조사 > 주간아파트동향'의 통계표 8개 전부, 전 지역, 2012-05 ~ 최신.
  공개 조회 화면이 쓰는 주소를 그대로 부른다(인증키 없음). 한 해씩 나누어 요청한다.
KB부동산: KB통계(data.kbland.kr) 주택가격동향조사의 주간 자료, 2008-04 ~ 최신(시장동향은 2006-12 ~).
  아파트 매매·전세 가격지수와 증감률(전국 단위 지역 + 시도별 하위 지역), 시장동향 4종(매수우위·매매거래활발·전세수급·전세거래활발).
  매매·전세 가격전망지수는 KB가 월간으로만 내므로 주간 수집 대상이 아니다.

출력(모두 git에 올리지 않는 폴더):
  poc/data/raw/weekly_index/reb_<통계표>.csv   출처, 통계표, 지역경로, 지역, 날짜, 항목, 구분, 값
  poc/data/raw/weekly_index/kb_<통계>.csv      출처, 통계, 거래구분, 지역코드, 지역, 날짜, 항목, 값
  poc/data/raw/weekly_index/수집_요약.txt
  reports/weekly_index/주간통계_부동산원_KB.xlsx (서울과 25개 구 중심 정리)
실행: poc/.venv/bin/python -I poc/src/93_collect_weekly_index.py [reb] [kb] [excel]
"""
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qsl

import pandas as pd
import requests

POC = Path(__file__).resolve().parents[1]
OUT = POC / 'data/raw/weekly_index'
REPORT = POC.parent / 'reports/weekly_index'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'
GAP = 1.0

REB = 'https://www.reb.or.kr/r-one'
REB_TABLES = {
    '매매가격지수': 'T244183132827305',
    '규모별_매매가격지수': 'T242143133025413',
    '연령별_매매가격지수': 'T247243133036080',
    '전세가격지수': 'T247713133046872',
    '규모별_전세가격지수': 'T244283133053897',
    '연령별_전세가격지수': 'T247043133061837',
    '매매수급동향': 'T248163133074619',
    '전세수급동향': 'T245423133086632',
}
REB_KINDS = {'OD': '원자료', 'PR': '전기대비증감률'}   # 한 요청에 한 종류만 넣는다(둘을 함께 넣으면 값이 비어 온다)

KB = 'https://data-api.kbland.kr/bfmstat/weekMnthlyHuseTrnd/'
KB_HEAD = {'User-Agent': UA, 'Origin': 'https://data.kbland.kr', 'Referer': 'https://data.kbland.kr/'}
KB_SIDO = ['11', '26', '27', '28', '29', '30', '31', '36', '41', '42', '51', '43', '44', '45', '52', '46', '47', '48', '50']
KB_TRADE = {'01': '매매', '02': '전세'}
KB_TREND = {'01': '매수우위지수', '02': '매매거래활발지수', '03': '전세수급지수', '04': '전세거래활발지수'}
SEOUL_GU = ['종로구', '중구', '용산구', '성동구', '광진구', '동대문구', '중랑구', '성북구', '강북구', '도봉구', '노원구', '은평구', '서대문구', '마포구',
            '양천구', '강서구', '구로구', '금천구', '영등포구', '동작구', '관악구', '서초구', '강남구', '송파구', '강동구']
NOTES = []


def note(*a):
    msg = ' '.join(str(x) for x in a)
    print(msg, flush=True)
    NOTES.append(msg)


def num(v):
    try:
        return float(str(v).replace(',', ''))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 한국부동산원
def reb_table(s, name, tid):
    page = s.get(f'{REB}/portal/stat/easyStatPage/{tid}.do', timeout=60).text
    time.sleep(GAP)
    m = re.search(r'id="firParam"[^>]*value="([^"]*)"', page)
    if not m:
        note('부동산원', name, '기본 조회조건을 찾지 못함')
        return None
    fir = dict(parse_qsl(m.group(1).replace('&amp;', '&'), keep_blank_values=True))
    y0, y1 = int(fir['wrttimeMinYear']), int(fir['wrttimeMaxYear'])
    head = {'X-Requested-With': 'XMLHttpRequest', 'Referer': f'{REB}/portal/stat/easyStatPage/{tid}.do'}
    rows = []
    for y in range(y0, y1 + 1):
        p = {k: v for k, v in fir.items() if k not in ('dtadvsVal', 'wrttimeLastestVal')}
        p.update(wrttimeType='B', wrttimeStartYear=str(y), wrttimeEndYear=str(y), wrttimeStartQt='01', wrttimeEndQt='53', searchType='')
        n0 = len(rows)
        for kind, kname in REB_KINDS.items():
            data = list(p.items()) + [('dtadvsVal', kind)]
            hd = body = None
            for attempt in range(3):
                try:
                    hd = s.post(f'{REB}/portal/stat/statTargetItmList.do', data=data, headers=head, timeout=180).json()['data']
                    time.sleep(GAP)
                    body = s.post(f'{REB}/portal/stat/sttsDataPreviewList.do', data=data, headers=head, timeout=180).json()['DATA']
                    time.sleep(GAP)
                    break
                except Exception:
                    hd = body = None
                    time.sleep(10)
            if not body:
                note('부동산원', name, y, kname, '받지 못함')
                continue
            cols = [c['SaveName'] for c in hd['Cols']]
            text = hd['Text']
            cates = [c for c in cols if c.startswith('CATE')]
            for r in body:
                path = []
                for c in cates:
                    v = re.sub(r'<[^>]+>', '', str(r.get(c, ''))).strip()
                    if v and (not path or path[-1] != v):
                        path.append(v)
                for i, c in enumerate(cols):
                    if not c.startswith('COL_'):
                        continue
                    v = num(r.get(c))
                    if v is None:
                        continue
                    rows.append(('한국부동산원', name, '>'.join(path), path[-1] if path else '', text[0][i], text[1][i] if len(text) > 1 else '', kname, v))
        print('  부동산원', name, y, len(rows) - n0, flush=True)
    df = pd.DataFrame(rows, columns=['출처', '통계표', '지역경로', '지역', '날짜', '항목', '구분', '값'])
    df.to_csv(OUT / f'reb_{name}.csv', index=False, encoding='utf-8-sig')
    if len(df):
        note(f'부동산원 {name}: {len(df):,}행, 지역 {df.지역경로.nunique()}곳, {df.날짜.min()} ~ {df.날짜.max()}, 주 {df.날짜.nunique()}개, 항목 {sorted(df.항목.unique())[:6]}, 구분 {sorted(df.구분.unique())}')
    return df


def run_reb():
    s = requests.Session()
    s.headers.update({'User-Agent': UA})
    for name, tid in REB_TABLES.items():
        reb_table(s, name, tid)


# ---------------------------------------------------------------- KB부동산
def kb_get(ep, params):
    for attempt in range(3):
        try:
            r = requests.get(KB + ep, params=params, headers=KB_HEAD, timeout=120)
            time.sleep(GAP)
            if r.status_code != 200:
                return None
            return r.json()['dataBody']['data']
        except Exception:
            time.sleep(10)
    return None


def kb_date(d):
    return f'{d[:4]}-{d[4:6]}-{d[6:8]}'


def run_kb():
    for ep, label in (('priceIndex', '아파트_가격지수'), ('prcIndxInxrdcRt', '아파트_가격지수_증감률')):
        rows, seen = [], set()
        for trade, tname in KB_TRADE.items():
            for code in [None] + KB_SIDO:
                p = {'월간주간구분코드': '02', '매물종별구분': '01', '매매전세코드': trade, '기간': '20'}
                if code:
                    p['지역코드'] = code
                d = kb_get(ep, p)
                if not isinstance(d, dict) or not d.get('데이터리스트'):
                    continue
                dates = [kb_date(x) for x in d['날짜리스트']]
                for reg in d['데이터리스트']:
                    key = (trade, reg['지역코드'])
                    if key in seen:
                        continue
                    seen.add(key)
                    for dt, v in zip(dates, reg['dataList']):
                        if v is not None:
                            rows.append(('KB부동산', label, tname, reg['지역코드'], reg['지역명'], dt, '증감률' if 'Rt' in ep else '지수', v))
                print('  KB', label, tname, code or '전국 단위', len(rows), flush=True)
        df = pd.DataFrame(rows, columns=['출처', '통계', '거래구분', '지역코드', '지역', '날짜', '항목', '값'])
        df.to_csv(OUT / f'kb_{label}.csv', index=False, encoding='utf-8-sig')
        if len(df):
            note(f'KB {label}: {len(df):,}행, 지역 {df.지역코드.nunique()}곳, {df.날짜.min()} ~ {df.날짜.max()}, 주 {df.날짜.nunique()}개')
    rows, seen = [], set()
    for menu, mname in KB_TREND.items():
        for code in [None, '11']:
            p = {'메뉴코드': menu, '월간주간구분코드': '02', '기간': '20'}
            if code:
                p['지역코드'] = code
            d = kb_get('maktTrnd', p)
            if not isinstance(d, dict) or not d.get('데이터리스트'):
                continue
            for reg in d['데이터리스트']:
                key = (menu, reg['지역코드'])
                if key in seen:
                    continue
                seen.add(key)
                for item in reg['dataList']:
                    if not isinstance(item, dict) or not item.get('기준날짜'):
                        continue
                    for k, v in item.items():
                        if k != '기준날짜' and v is not None:
                            rows.append(('KB부동산', mname, '', reg['지역코드'], reg['지역명'], kb_date(item['기준날짜']), k, v))
            print('  KB', mname, code or '전국 단위', len(rows), flush=True)
    df = pd.DataFrame(rows, columns=['출처', '통계', '거래구분', '지역코드', '지역', '날짜', '항목', '값'])
    df.to_csv(OUT / 'kb_시장동향.csv', index=False, encoding='utf-8-sig')
    if len(df):
        for mname, g in df.groupby('통계'):
            note(f'KB {mname}: {len(g):,}행, 지역 {g.지역코드.nunique()}곳, {g.날짜.min()} ~ {g.날짜.max()}, 주 {g.날짜.nunique()}개')


# ---------------------------------------------------------------- Excel
def wide(df, regions):
    w = df.pivot_table(index='날짜', columns='지역', values='값', aggfunc='first')
    return w[[c for c in regions if c in w.columns]].reset_index()


def run_excel():
    REPORT.mkdir(parents=True, exist_ok=True)
    reg = ['서울'] + SEOUL_GU
    sheets = {}
    seoul = {}
    for name, short in (('매매가격지수', '매매'), ('전세가격지수', '전세')):
        f = OUT / f'reb_{name}.csv'
        if not f.exists():
            continue
        d = pd.read_csv(f)
        d = d[d.지역경로.str.startswith('서울')]
        for kind, kshort in (('원자료', '지수'), ('전기대비증감률', '변동률')):
            k = d[d.구분 == kind]
            if len(k):
                sheets[f'부동산원 {short}{kshort}'] = wide(k, reg)
                seoul[f'부동산원_{short}{kshort}'] = k[k.지역경로 == '서울'].set_index('날짜').값
    for name in ('매매수급동향', '전세수급동향'):
        f = OUT / f'reb_{name}.csv'
        if f.exists():
            d = pd.read_csv(f)
            d = d[d.지역경로.str.startswith('서울') & (d.구분 == '원자료')]
            if len(d):
                paths = list(dict.fromkeys(d.지역경로))
                w = d.pivot_table(index='날짜', columns='지역경로', values='값', aggfunc='first')[paths].reset_index()
                sheets[f'부동산원 {name}'] = w
                seoul[f'부동산원_{name[:4]}지수'] = d[d.지역경로 == '서울'].set_index('날짜').값
    for label, kshort in (('아파트_가격지수', '지수'), ('아파트_가격지수_증감률', '변동률')):
        f = OUT / f'kb_{label}.csv'
        if not f.exists():
            continue
        d = pd.read_csv(f, dtype={'지역코드': str})
        d = d[d.지역코드.str.startswith('11')]
        for tname in ('매매', '전세'):
            k = d[d.거래구분 == tname]
            if len(k):
                sheets[f'KB {tname}{kshort}'] = wide(k, reg)
                seoul[f'KB_{tname}{kshort}'] = k[k.지역 == '서울'].set_index('날짜').값
    f = OUT / 'kb_시장동향.csv'
    if f.exists():
        d = pd.read_csv(f, dtype={'지역코드': str})
        main = d[d.항목.isin(['매수우위지수', '매매거래지수', '전세수급지수', '전세거래지수'])]
        for mname, g in main.groupby('통계'):
            sheets[f'KB {mname}'] = g.pivot_table(index='날짜', columns='지역', values='값', aggfunc='first').reset_index()
            sg = g[g.지역 == '서울']
            if len(sg):
                seoul[f'KB_{mname}'] = sg.set_index('날짜').값
    summary = pd.DataFrame(seoul).sort_index().reset_index().rename(columns={'index': '날짜'}) if seoul else pd.DataFrame()
    guide = pd.DataFrame({'항목': ['이 파일', '한국부동산원', 'KB부동산', '날짜', '지수', '변동률', '수급·시장동향', '두 기관의 차이', '전체 자료', '수집 방법', '수집일'],
                          '설명': ['한국부동산원과 KB부동산의 주간 아파트 통계를 서울과 25개 구 중심으로 정리한 것. 첫 시트 "서울 주별 요약"에 두 기관의 서울 값을 나란히 놓았다.',
                                 '전국주택가격동향조사 주간아파트동향. 2012년 5월부터. 매주 월요일 기준으로 조사해 목요일에 발표한다.',
                                 'KB 주택가격동향조사 주간 자료. 가격지수는 2008년 4월부터, 매수우위지수 등 시장동향은 2006년 12월부터. 매주 월요일 기준.',
                                 '조사 기준일(월요일). 발표일이 아니다.',
                                 '기준시점을 100으로 둔 가격지수. 기준시점은 기관마다 다르므로 두 기관의 지수 수준을 직접 비교하면 안 된다.',
                                 '직전 주 대비 변동률(%). 기관이 발표한 값 그대로다(부동산원: 전기대비증감률, KB: 증감률).',
                                 '부동산원 매매·전세수급동향과 KB 매수우위·매매거래활발·전세수급·전세거래활발지수. 100을 넘으면 수요(또는 활발함)가 우세하다는 뜻이다.',
                                 '부동산원은 조사원이 산정한 가격, KB는 중개업소가 입력한 가격을 쓴다. 표본과 산식이 달라 같은 주에도 값이 다르다.',
                                 'poc/data/raw/weekly_index/ 의 CSV에 전 지역, 부동산원 통계표 8개(규모별·연령별 포함), KB 시장동향 응답 비율까지 들어 있다.',
                                 '각 기관의 공개 통계 조회 화면이 쓰는 주소를 호출했다(인증키·로그인 없음). 스크립트: poc/src/93_collect_weekly_index.py',
                                 time.strftime('%Y-%m-%d %H:%M')]})
    with pd.ExcelWriter(REPORT / '주간통계_부동산원_KB.xlsx', engine='openpyxl') as xw:
        if len(summary):
            summary.to_excel(xw, sheet_name='서울 주별 요약', index=False)
        guide.to_excel(xw, sheet_name='읽는 법', index=False)
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name[:31], index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = 'B2'
            ws.column_dimensions['A'].width = 13
            if ws.title == '읽는 법':
                ws.column_dimensions['B'].width = 130
    note(f'Excel: {REPORT / "주간통계_부동산원_KB.xlsx"} 시트 {len(sheets) + 2}개, 서울 주별 요약 {len(summary)}주')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    steps = sys.argv[1:] or ['reb', 'kb', 'excel']
    if 'kb' in steps:
        run_kb()
    if 'reb' in steps:
        run_reb()
    if 'excel' in steps:
        run_excel()
    with (OUT / '수집_요약.txt').open('a', encoding='utf-8') as f:
        f.write(time.strftime('%Y-%m-%d %H:%M ') + ' '.join(steps) + '\n' + '\n'.join(NOTES) + '\n\n')


if __name__ == '__main__':
    main()
