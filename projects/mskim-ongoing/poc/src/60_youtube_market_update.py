"""유튜브 주장 검증용 시장 자료를 갱신한다 (기존 산출물은 건드리지 않는다).

1) 2026-12-06에 01_collect_trades.py로 새 폴더(poc/data/raw/trades_update_20261206/)에 받은 2026년 매매 원본을
   04_build_panel.py와 같은 거르기(해제·직거래·중복키·금액/면적 결측 제외, 이상치는 지우지 않음)로 정제한다.
   04의 LAST_FULL(2026-09) 자르기만 빼서 2026-10·11을 남기고, 계약 월마다 '잠정' 여부를 붙인다.
2) 기존 trades_clean.parquet(2026-11-29 수집본)과 2026-01~09의 월 거래 수·구별 중앙값을 비교해
   같은 정제인지, 그리고 2026-08·09 신고가 그사이 얼마나 늘었는지(신고 지연의 증거)를 남긴다.
3) 전월세 2026-10-01~2026-12-06 원본을 새 폴더(poc/data/raw/rent_update_20261206/)에 받는다.
   13_collect_jeonse.py는 data/proc/jeonse_gu_month.csv를 덮어쓰므로 실행하지 않고, 같은 순수 전세 정의만 옮겨 쓴다.
실행: poc/.venv/bin/python -I poc/src/60_youtube_market_update.py
"""
import gzip
import io
import subprocess
import time
from pathlib import Path

import pandas as pd

POC = Path(__file__).resolve().parents[1]
RAW_TRADES = POC / 'data/raw/trades_update_20261206/seoul_apt_2026.csv'
RAW_RENT_OLD = POC / 'data/raw/rent'
RAW_RENT_NEW = POC / 'data/raw/rent_update_20261206'
DATA = POC / 'data/datasets/youtube_claims'
OUT = POC / 'out/youtube_claims'
DOWNLOADED = '2026-12-06'
URL = 'https://rt.molit.go.kr/pt/xls/'


def read_molit(blob):
    text = blob.decode('cp949', 'replace')
    return pd.read_csv(io.StringIO(text[text.index('"NO","시군구"'):]), dtype=str)


def clean_trades(d):
    """04_build_panel.py의 거르기를 그대로 옮김 (LAST_FULL 자르기만 뺌)."""
    d = d.copy()
    d['price'] = pd.to_numeric(d['거래금액(만원)'].str.replace(',', ''), errors='coerce')
    d['area'] = pd.to_numeric(d['전용면적(㎡)'], errors='coerce')
    d['built'] = pd.to_numeric(d['건축년도'], errors='coerce')
    d['ym'] = d['계약년월'].str[:4] + '-' + d['계약년월'].str[4:6]
    sp = d['시군구'].str.split()
    d['gu'], d['dong'] = sp.str[1], sp.str[1] + ' ' + sp.str[2]
    d['cancel'] = d['해제사유발생일'].fillna('-').str.strip().ne('-')
    d['direct'] = d['거래유형'].fillna('-').str.contains('직거래')
    key = ['시군구', '번지', '단지명', '전용면적(㎡)', '계약년월', '계약일', '거래금액(만원)', '층']
    d['dup'] = d.duplicated(key, keep='first') & ~d['cancel']
    d = d[~d.cancel & ~d.direct & ~d.dup & d.price.notna() & d.area.notna()].copy()
    d['ppm2'] = d.price / d.area
    d['age'] = d.ym.str[:4].astype(int) - d.built
    return d[['ym', 'gu', 'dong', '단지명', 'area', 'price', 'ppm2', 'age', '층']]


def trades():
    new = clean_trades(read_molit(RAW_TRADES.read_bytes()))
    new = new[new.ym <= '2026-11']  # 12월은 6일치라 버린다
    old = pd.read_parquet(POC / 'data/proc/trades_clean.parquet')
    old26 = old[old.ym >= '2026-01']
    rows = []
    for ym in sorted(set(new.ym)):
        o, n = old26[old26.ym == ym], new[new.ym == ym]
        go, gn = o.groupby('gu').ppm2.median(), n.groupby('gu').ppm2.median()
        both = go.index.intersection(gn.index)
        rows.append(dict(ym=ym, n_old_20261129=len(o), n_new_20261206=len(n),
                         growth_pct=round(100 * (len(n) / len(o) - 1), 2) if len(o) else None,
                         gu_median_max_abs_diff_pct=round(100 * ((gn[both] / go[both] - 1).abs().max()), 3) if len(both) else None))
    check = pd.DataFrame(rows)
    check.to_csv(OUT / 'trades_update_check.csv', index=False)
    print(check.to_string(index=False))
    new.to_parquet(DATA / 'trades_2026_update.parquet')
    return check


def fetch_rent(start, end, path):
    if path.exists():
        return gzip.decompress(path.read_bytes())
    data = ('srhThingNo=A&srhDelngSecd=2&srhAddrGbn=1&srhLfstsSecd=1&sidoNm=서울특별시&sggNm=전체&emdNm=전체'
            '&areaNm=전체&hsmpNm=전체&srhSidoCd=11000' + f'&srhFromDt={start}&srhToDt={end}')
    for attempt in range(4):
        blob = subprocess.check_output(['curl', '-fsSL', '--retry', '4', '--max-time', '300', '-A', 'Mozilla/5.0',
                                        '-e', URL + 'xls.do?mobileAt=', '-d', data, URL + 'ptXlsCSVDown.do'])
        head = blob[:3000].decode('cp949', errors='replace')
        if '서울특별시' in head and start in head and end in head:
            path.write_bytes(gzip.compress(blob, compresslevel=3))
            return blob
        time.sleep(attempt + 1)
    raise RuntimeError(f'전월세 받기 실패 {start}~{end}')


def jeonse_table(frame):
    """13_collect_jeonse.py의 순수 전세 정의: 전세 & 월세 0 & 보증금>0 & 면적>0, ㎡당 보증금 중앙값."""
    rent = pd.to_numeric(frame['월세금(만원)'].str.replace(',', ''), errors='coerce')
    deposit = pd.to_numeric(frame['보증금(만원)'].str.replace(',', ''), errors='coerce')
    area = pd.to_numeric(frame['전용면적(㎡)'], errors='coerce')
    frame = frame.assign(ym=pd.to_datetime(frame['계약년월'], format='%Y%m').dt.strftime('%Y-%m'),
                         gu=frame['시군구'].str.split().str[1])
    frame['rent_ppm'] = (deposit / area).where(frame['전월세구분'].eq('전세') & rent.eq(0) & deposit.gt(0) & area.gt(0))
    return frame.groupby(['gu', 'ym']).agg(rent_total=('ym', 'size'), jeonse_n=('rent_ppm', 'count'),
                                           jeonse_ppm=('rent_ppm', 'median')).reset_index()


def rent():
    RAW_RENT_NEW.mkdir(parents=True, exist_ok=True)
    tables = []
    for q in pd.period_range('2021Q1', '2026Q3', freq='Q'):
        tables.append(jeonse_table(read_molit(gzip.decompress((RAW_RENT_OLD / f'seoul_rent_{q}.csv.gz').read_bytes()))))
    note = ''
    try:
        blob = fetch_rent('2026-10-01', DOWNLOADED, RAW_RENT_NEW / f'seoul_rent_2026-10-01_{DOWNLOADED}.csv.gz')
        frame = read_molit(blob)
        frame = frame[frame['계약년월'] <= '202611']
        tables.append(jeonse_table(frame))
        note = f'2026-10~11 전월세 {len(frame)}건 추가'
    except Exception as e:  # 실패하면 사실만 적고 넘어간다
        note = f'2026Q4 전월세 받기 실패: {e}'
    print(note)
    table = pd.concat(tables, ignore_index=True)
    assert not table.duplicated(['gu', 'ym']).any()
    table.to_csv(DATA / 'jeonse_gu_month_2021_2026.csv', index=False)
    (OUT / 'rent_update_note.txt').write_text(note + '\n', encoding='utf-8')


if __name__ == '__main__':
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    trades()
    rent()
