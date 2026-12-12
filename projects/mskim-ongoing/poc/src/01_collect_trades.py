"""국토교통부 실거래가 공개시스템에서 서울 아파트 매매 실거래를 연 단위 CSV로 받는다.
사용: python 01_collect_trades.py <저장 폴더> [시작연도] [끝연도]"""
import sys, time, datetime, pathlib, requests
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
y0 = int(sys.argv[2]) if len(sys.argv) > 2 else 2006
y1 = int(sys.argv[3]) if len(sys.argv) > 3 else datetime.date.today().year
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
BASE = "https://rt.molit.go.kr/pt/xls/"
s = requests.Session(); s.headers.update({"User-Agent": UA})
s.get(BASE + "xls.do?mobileAt=", timeout=30)
h = {"Referer": BASE + "xls.do?mobileAt=", "Origin": "https://rt.molit.go.kr"}
for y in range(y0, y1 + 1):
    f = out / f"seoul_apt_{y}.csv"
    if f.exists() and f.stat().st_size > 10000:
        print(y, "있음"); continue
    end = min(datetime.date(y, 12, 31), datetime.date.today())
    d = dict(srhThingNo="A", srhDelngSecd="1", srhAddrGbn="1", srhLfstsSecd="1", sidoNm="서울특별시",
             sggNm="전체", emdNm="전체", loadNm="전체", areaNm="전체", hsmpNm="전체", mobileAt="",
             srhFromDt=f"{y}-01-01", srhToDt=end.isoformat(), srhNewRonSecd="", srhSidoCd="11000",
             srhSggCd="", srhEmdCd="", srhRoadNm="", srhLoadCd="", srhHsmpCd="", srhArea="", srhLrArea="",
             srhFromAmount="", srhToAmount="")
    cnt = s.post(BASE + "ptXlsDownDataCheck.do", data=d, headers=h, timeout=60).text
    r = s.post(BASE + "ptXlsCSVDown.do", data=d, headers=h, timeout=600)
    ok = r.status_code == 200 and "attachment" in (r.headers.get("content-disposition") or "")
    print(y, cnt.strip()[:40], r.status_code, len(r.content), "저장" if ok else "실패", flush=True)
    if ok: f.write_bytes(r.content)
    time.sleep(4)
