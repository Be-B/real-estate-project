"""정책브리핑(korea.kr) 보도자료 목록에서 국토교통부·금융위원회·재정경제부(옛 이름 포함)의
부동산·주택·대출·가계부채·전세 관련 보도자료의 제목과 앞부분을 월별로 받는다.
사용: python 08_collect_policy.py <저장 폴더> [시작 YYYY-MM] [끝 YYYY-MM]"""
import sys, re, html, json, time, calendar, pathlib, requests
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
start = sys.argv[2] if len(sys.argv) > 2 else "2007-01"; end = sys.argv[3] if len(sys.argv) > 3 else "2026-06"
WORDS = ["부동산", "주택", "대출", "가계부채", "전세"]; DEPT = "A00006,C00003,A00041"
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36"
PAT = re.compile(r'pressReleaseView\.do\?newsId=(\d+)[^"]*">\s*<span class="text">\s*<strong>(.*?)</strong>\s*<span class="lead">(.*?)</span>.*?<span class="source">(.*?)</span>\s*</span>', re.S)
cl = lambda x: html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip()
def page(a, b, w, pg):
    for k in range(4):
        try:
            r = s.get("https://www.korea.kr/briefing/pressReleaseList.do", timeout=60,
                      params=dict(startDate=a, endDate=b, srchWord=w, repCode=DEPT, repCodeType="", pageIndex=pg))
            if r.status_code == 200: return PAT.findall(r.text)
        except Exception as e: print("  재시도", a, w, repr(e)[:60], flush=True)
        time.sleep(8 * (k + 1))
    return None
y, m = map(int, start.split("-")); ye, me = map(int, end.split("-"))
while (y, m) <= (ye, me):
    f = out / f"policy_{y}{m:02d}.jsonl"
    if not f.exists():
        a, b = f"{y}-{m:02d}-01", f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"; rows, ok = {}, True
        for w in WORDS:
            for pg in range(1, 16):
                it = page(a, b, w, pg)
                if it is None: ok = False; break
                for nid, ti, le, so in it:
                    so = cl(so); d = re.search(r"\d{4}-\d{2}-\d{2}", so)
                    r = rows.setdefault(nid, dict(id=nid, date=d.group(0) if d else "", dept=so[d.end():].strip() if d else so, title=re.sub(r"\s+", " ", cl(ti)), lead=cl(le), words=[]))
                    r["words"].append(w)
                time.sleep(0.8)
                if len(it) < 20: break
            if not ok: break
        if not ok: print(y, m, "실패, 중단", flush=True); break
        f.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows.values()), encoding="utf-8")
        print(f"{y}-{m:02d} {len(rows)}", flush=True)
    m += 1
    if m == 13: y, m = y + 1, 1
