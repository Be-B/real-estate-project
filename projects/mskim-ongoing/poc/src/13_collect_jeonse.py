"""국토교통부 서울 아파트 전월세 분기별 원본을 보관하고 순수 전세를 구·월별로 집계한다."""
import gzip
import io
import subprocess
import tempfile
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT/'data/raw/rent'
URL = 'https://rt.molit.go.kr/pt/xls/'
RAW.mkdir(parents=True,exist_ok=True)
tables = []
for quarter in pd.period_range('2013Q1','2026Q3',freq='Q'):
    start, end = str(quarter.start_time.date()), str(quarter.end_time.date())
    path = RAW/f'seoul_rent_{quarter}.csv.gz'
    if path.exists():
        blob = gzip.decompress(path.read_bytes())
    else:
        data = 'srhThingNo=A&srhDelngSecd=2&srhAddrGbn=1&srhLfstsSecd=1&sidoNm=서울특별시&sggNm=전체&emdNm=전체&areaNm=전체&hsmpNm=전체&srhSidoCd=11000'
        data += f'&srhFromDt={start}&srhToDt={end}'
        for attempt in range(4):
            blob = subprocess.check_output(['curl','-fsSL','--retry','4','--max-time','150','-A','Mozilla/5.0',
                                            '-e', URL+'xls.do?mobileAt=', '-d',data,URL+'ptXlsCSVDown.do'])
            header = blob[:3000].decode('cp949',errors='replace').split('"NO","시군구"')[0]
            if '서울특별시' in header and start in header and end in header:
                break
            time.sleep(attempt+1)
    content = blob.decode('cp949')
    offset = content.index('"NO","시군구"')
    assert '서울특별시' in content[:offset] and start in content[:offset] and end in content[:offset]
    frame = pd.read_csv(io.StringIO(content[offset:]),dtype=str)
    assert frame['시군구'].str.startswith('서울특별시 ').all()
    month = pd.to_datetime(frame['계약년월'],format='%Y%m')
    assert month.dt.to_period('Q').eq(quarter).all() and month.nunique()==3
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=RAW,delete=False) as f:
            f.write(gzip.compress(blob,compresslevel=3))
        Path(f.name).replace(path)
        time.sleep(.5)
    rent = pd.to_numeric(frame['월세금(만원)'].str.replace(',',''),errors='coerce')
    deposit = pd.to_numeric(frame['보증금(만원)'].str.replace(',',''),errors='coerce')
    area = pd.to_numeric(frame['전용면적(㎡)'],errors='coerce')
    frame['ym'] = month.dt.strftime('%Y-%m')
    frame['gu'] = frame['시군구'].str.split().str[1]
    frame['rent_ppm'] = (deposit/area).where(frame['전월세구분'].eq('전세') & rent.eq(0) & deposit.gt(0) & area.gt(0))
    tables.append(frame.groupby(['gu','ym']).agg(rent_total=('ym','size'),jeonse_n=('rent_ppm','count'),jeonse_ppm=('rent_ppm','median')).reset_index())
    print(quarter,len(frame),flush=True)
out = pd.concat(tables,ignore_index=True)
assert not out.duplicated(['gu','ym']).any()
out.to_csv(ROOT/'data/proc/jeonse_gu_month.csv',index=False)
