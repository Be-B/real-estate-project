"""빅카인즈 검색에서 부동산 관련 기사(제목 검색, 전국일간지·경제일간지)를 월별로 받는다.
한 달을 상·중·하순으로 나눠 구간마다 최신순 PER건의 제목과 본문 앞부분을 받고, 구간별 전체 건수도 기록한다.
사용: python 03_collect_news.py <저장 폴더> [시작 YYYY-MM] [끝 YYYY-MM]"""
import sys, json, time, calendar, pathlib, requests
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
start = sys.argv[2] if len(sys.argv) > 2 else "2007-01"
end = sys.argv[3] if len(sys.argv) > 3 else "2026-06"
PER = 100
# data/raw/news의 기존 수집분(2007-01~2026-11, 239개월)은 앞의 6개 키워드로 받았다. 뒤의 6개는 2026-12-06에 추가했고, 이 검색식으로는 아직 수집하지 않았다.
KEY = "부동산 OR 아파트 OR 집값 OR 전세 OR 분양 OR 대출 OR 한국부동산원 OR 매물 OR 금리상승 OR 금리하락 OR 재건축 OR 한강벨트"
PROV = ["01100101","01100201","01100301","01100401","01100501","01100611","01100701","01100751","01100801","01100901","01101001","01101101",
        "02100051","02100101","02100201","02100401","02100311","02100801","02100851","04101008","02100351","02100501","02100601","02100701"]
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
H = {"Content-Type": "application/json;charset=UTF-8", "X-Requested-With": "XMLHttpRequest",
     "Referer": "https://www.bigkinds.or.kr/v2/news/index.do", "Origin": "https://www.bigkinds.or.kr",
     "Accept": "application/json, text/javascript, */*; q=0.01"}
def session():
    s = requests.Session(); s.headers.update({"User-Agent": UA})
    s.get("https://www.bigkinds.or.kr/v2/news/index.do", timeout=30); return s
s = session()
def query(a, b):
    global s
    p = {"indexName": "news", "searchKey": KEY, "searchKeys": [{}], "byLine": "", "searchFilterType": "1",
         "searchScopeType": "2", "searchSortType": "date", "sortMethod": "date", "mainTodayPersonYn": "",
         "startDate": a, "endDate": b, "newsIds": [], "categoryCodes": [], "providerCodes": PROV,
         "incidentCodes": [], "networkNodeType": "", "topicOrigin": "", "dateCodes": [], "editorialIs": False,
         "startNo": 1, "resultNumber": PER, "isTmUsable": False, "isNotTmUsable": False}
    for k in range(4):
        try:
            r = s.post("https://www.bigkinds.or.kr/api/news/search.do", data=json.dumps(p), headers=H, timeout=90)
            j = r.json()
            if j.get("success"): return j
        except Exception as e:
            print("  재시도", a, repr(e)[:80], flush=True)
        time.sleep(10 * (k + 1)); s = session()
    return None
y, m = map(int, start.split("-")); ye, me = map(int, end.split("-"))
while (y, m) <= (ye, me):
    f = out / f"news_{y}{m:02d}.jsonl"
    if not f.exists():
        last = calendar.monthrange(y, m)[1]
        rows, tot, ok = [], 0, True
        for a, b in [(1, 10), (11, 20), (21, last)]:
            j = query(f"{y}-{m:02d}-{a:02d}", f"{y}-{m:02d}-{b:02d}")
            if j is None: ok = False; break
            tot += int(j.get("totalCount") or 0)
            for r in j.get("resultList") or []:
                rows.append({"id": r.get("NEWS_ID"), "date": r.get("DATE"), "provider": r.get("PROVIDER"),
                             "title": r.get("TITLE"), "lead": r.get("CONTENT"), "category": r.get("CATEGORY_NAMES"),
                             "win_total": int(j.get("totalCount") or 0)})
            time.sleep(1.5)
        if not ok: print(y, m, "실패, 중단", flush=True); break
        f.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
        with open(out / "_counts.csv", "a", encoding="utf-8") as c: c.write(f"{y}-{m:02d},{tot},{len(rows)}\n")
        print(f"{y}-{m:02d} 전체 {tot} 수집 {len(rows)}", flush=True)
    m += 1
    if m == 13: y, m = y + 1, 1
