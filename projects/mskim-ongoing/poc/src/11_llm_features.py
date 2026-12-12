"""LLM 판정 결과 → 월별 변수, 단어 사전 방식과의 비교.
사용: python 11_llm_features.py <proc 폴더>"""
import sys, json, pathlib, numpy as np, pandas as pd
proc = pathlib.Path(sys.argv[1])
l = pd.DataFrame([json.loads(x) for x in open(proc / "llm_labels" / "labels.jsonl") if x.strip()]).drop_duplicates("id")
d = pd.read_parquet(proc / "news_docs.parquet").merge(l, on="id", how="inner")
KN = {"M": "시세·거래", "P": "정책·규제", "L": "대출·금리", "A": "분양·홍보", "E": "기타 부동산", "X": "무관"}
print(f"판정된 기사 {len(d)} / {len(pd.read_parquet(proc / 'news_docs.parquet'))}")
print("종류:", {KN[k]: f"{v:.1%}" for k, v in d.kind.value_counts(normalize=True).items()})
print("방향(전체):", d.dir.value_counts().to_dict(), "| 정책 성격:", d[d.kind == "P"].pol.value_counts().to_dict())
# 단어 사전 판정과 대조
d["dict"] = d.tone.map({-1: "사전: 비관", 0: "사전: 중립", 1: "사전: 낙관"})
print("\n단어 사전 판정별 LLM 종류 (행 합 100%)"); print((pd.crosstab(d["dict"], d.kind.map(KN), normalize="index") * 100).round(1).to_string())
print("\n단어 사전 판정별 LLM 방향 (행 합 100%)"); print((pd.crosstab(d["dict"], d.dir.map({"U": "오름", "D": "내림", "B": "혼재", "N": "해당 없음"}), normalize="index") * 100).round(1).to_string())
dd = d[d.dir.isin(["U", "D"]) & (d.tone != 0)]
print(f"\n둘 다 방향을 준 기사 {len(dd)}건 중 방향이 같은 비율 {((dd.dir == 'D') == (dd.tone < 0)).mean():.1%}")
g = d.groupby("ym")
m = pd.DataFrame({"n": g.size(), "n_up": g.dir.apply(lambda s: (s == "U").sum()), "n_down": g.dir.apply(lambda s: (s == "D").sum()),
                  "n_tight": g.pol.apply(lambda s: (s == "T").sum()), "n_relax": g.pol.apply(lambda s: (s == "R").sum()), "n_supply": g.pol.apply(lambda s: (s == "S").sum())})
for k in KN: m[f"llm_share_{k}"] = g.kind.apply(lambda s, k=k: (s == k).mean())
m["llm_neg"] = (m.n_down - m.n_up) / (m.n_down + m.n_up)             # 내림 기사 우세 지수(-1~1)
m["llm_dir_share"] = (m.n_down + m.n_up) / m.n                       # 방향이 있는 기사의 비율
m["llm_pol_net"] = (m.n_tight - m.n_relax) / (m.n_tight + m.n_relax + 1)
m["llm_neg_3m"] = m.llm_neg.rolling(3).mean(); m["llm_pol_net_3m"] = m.llm_pol_net.rolling(3).mean()
t = pd.read_csv(proc / "text_monthly.csv").set_index("ym")
m.to_csv(proc / "llm_monthly.csv")
print(f"\n월별: 방향 있는 기사 평균 {(m.n_up+m.n_down).mean():.0f}건/월 (최소 {(m.n_up+m.n_down).min()}) | 사전 지수와의 상관 {m.llm_neg.corr(t.news_neg):.3f}")
print(m[["llm_neg", "llm_dir_share", "llm_pol_net", "llm_share_M", "llm_share_A", "llm_share_X"]].describe().round(3).to_string())
print("\n연도별 내림 우세 지수:", m.llm_neg.groupby(m.index.str[:4]).mean().round(2).to_dict())
