"""한국은행 기준금리 변동 이력을 받아 월별 기준금리(월말 기준)로 만든다.
사용: python 02_collect_rate.py <원본 저장 폴더> <월별 CSV 경로>"""
import sys, re, pathlib, requests, pandas as pd
raw = pathlib.Path(sys.argv[1]); raw.mkdir(parents=True, exist_ok=True)
URL = "https://www.bok.or.kr/portal/singl/baseRate/list.do?dataSeCd=01&menuNo=200643"
t = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30).text
(raw / "bok_base_rate.html").write_text(t, encoding="utf-8")
rows = re.findall(r'<td[^>]*>\s*(\d{4})\s*</td>\s*<td>\s*(\d{1,2})월\s*(\d{1,2})일\s*</td>\s*<td>\s*([\d.]+)\s*</td>', t)
ch = pd.DataFrame([(pd.Timestamp(int(y), int(m), int(d)), float(r)) for y, m, d, r in rows], columns=["date", "base_rate"]).sort_values("date")
ch.to_csv(raw / "bok_base_rate_changes.csv", index=False)
months = pd.period_range("2005-01", pd.Timestamp.today().to_period("M"), freq="M")
me = pd.DataFrame({"ym": months, "date": months.to_timestamp(how="end").normalize()})
m = pd.merge_asof(me, ch, on="date")           # 그 달 말일까지 발표된 가장 최근 금리
m["ym"] = m["ym"].astype(str)
m[["ym", "base_rate"]].to_csv(sys.argv[2], index=False)
print("변경 이력", len(ch), ch.date.min().date(), "~", ch.date.max().date(), "| 월별", len(m), "결측", m.base_rate.isna().sum())
print(m.tail(6).to_string(index=False))
