"""정책 보도자료 → 관련 문서 선별 → 규제 강화·완화 분류, 월별 정책 변수, 뉴스 LDA로 본 정책 토픽 비중.
사용: python 09_policy_features.py <정책 폴더> <proc 폴더>"""
import warnings; warnings.filterwarnings("ignore")
import sys, glob, json, re, pathlib, numpy as np, pandas as pd, joblib
from kiwipiepy import Kiwi
raw, proc = sys.argv[1], pathlib.Path(sys.argv[2])
rows = [json.loads(l) for f in sorted(glob.glob(raw + "/policy_*.jsonl")) for l in open(f, encoding="utf-8") if l.strip()]
d = pd.DataFrame(rows).drop_duplicates("id"); n0 = len(d)
d["ym"] = d.date.str[:7]
d["tkey"] = d.title.str.replace(r"\[[^\]]*\]|[^0-9A-Za-z가-힣]", "", regex=True)
d = d.sort_values("date").drop_duplicates(["ym", "tkey"])            # 부처 공동 발표는 한 건으로
REL = r"부동산|주택|아파트|집값|전세|전월세|임대차|분양|청약|재건축|재개발|대출|가계부채|가계대출|주담대|LTV|DTI|DSR|투기|토지거래허가|조정대상지역|양도세|양도소득세|종부세|종합부동산세|취득세|임대사업|미분양|공급"
d = d[d.title.str.contains(REL)].copy(); n1 = len(d)
# 해명·설명·동정 자료는 정책 발표가 아니므로 사건 분류에서 뺀다
d["notice"] = d.title.str.contains(r"해명|설명|반박|관련 기사|기사 ?관련|제하|동정|사실과|사실이 아|통계|동향|실적|현황|FAQ")
TIGHT = r"규제.{0,6}강화|관리.{0,4}강화|강화.{0,4}방안|안정화|시장 ?안정|관리 ?방안|투기.{0,8}(차단|억제|근절|방지|대응|단속)|과열|토지거래허가.{0,10}(지정|확대)|조정대상지역.{0,6}지정|투기과열지구.{0,6}지정|투기지역.{0,4}지정|대출.{0,8}(제한|축소|억제|규제|관리)|한도.{0,6}(축소|제한)|LTV.{0,8}(강화|하향|축소)|DTI.{0,8}(강화|확대 적용|적용 확대)|DSR|가계부채.{0,12}(관리|대책|억제|점검)|가계대출.{0,10}(관리|억제)|중과|세부담.{0,4}강화|불법.{0,6}(거래|행위).{0,6}(단속|조사)|실거래.{0,6}조사|이상거래"
EASE = r"규제.{0,6}(완화|개선|합리화|폐지)|완화|활성화|정상화|해제|유동성 ?지원|미분양.{0,10}(해소|매입|지원)|부양|감면|면제|비과세|인하|한도.{0,6}(확대|상향)|LTV.{0,8}(완화|상향|확대)|DTI.{0,8}(완화|자율)|지원.{0,4}확대|규제.{0,4}유예|거래.{0,6}(촉진|회복)"
SUPPLY = r"공급.{0,8}(확대|방안|계획|대책)|신도시|공공택지|택지.{0,6}(지정|공급)|보금자리|행복주택|공공주택.{0,8}(공급|지구)|[0-9]+만 ?호"
d["tight"] = d.title.str.contains(TIGHT) & ~d.notice; d["ease"] = d.title.str.contains(EASE) & ~d.notice & ~d.tight
d["supply"] = d.title.str.contains(SUPPLY) & ~d.notice
d["major"] = d.title.str.contains(r"대책|방안|종합") & d.title.str.contains(r"주택|부동산|가계부채|가계대출|전월세|전세|집값") & ~d.notice
print(f"보도자료 {n0} → 공동 발표 정리·관련 제목 선별 {n1} | 강화 {int(d.tight.sum())}, 완화 {int(d.ease.sum())}, 공급 {int(d.supply.sum())}, 주요 대책 {int(d.major.sum())}, 해명·통계 등 {int(d.notice.sum())}")
print(d.dept.value_counts().head(8).to_dict())
months = pd.period_range("2007-01", d.ym.max(), freq="M").astype(str)
m = d.groupby("ym").agg(policy_cnt=("id", "size"), n_tight=("tight", "sum"), n_ease=("ease", "sum"), n_supply=("supply", "sum"),
                        major_tight=("id", lambda s: int((d.loc[s.index, "major"] & d.loc[s.index, "tight"]).sum())),
                        major_ease=("id", lambda s: int((d.loc[s.index, "major"] & d.loc[s.index, "ease"]).sum()))).reindex(months).fillna(0)
m.index.name = "ym"
r3 = lambda c: m[c].rolling(3, min_periods=1).sum()
m["policy_tight_3m"], m["policy_ease_3m"], m["policy_supply_3m"] = r3("n_tight"), r3("n_ease"), r3("n_supply")
m["policy_net_3m"] = (m.policy_tight_3m - m.policy_ease_3m) / (m.policy_tight_3m + m.policy_ease_3m + 1)   # 양수면 강화 우세
m["policy_tight"] = (r3("major_tight") > 0).astype(int); m["policy_ease"] = (r3("major_ease") > 0).astype(int)  # 최근 3개월 주요 대책 여부
# 뉴스로 학습한 LDA를 그대로 적용한 정책 토픽 비중
mdl = joblib.load(proc / "lda_model.joblib"); kiwi = Kiwi(); STOP = mdl["stop"]
tok = [" ".join(t.form for t in r if t.tag in ("NNG", "NNP") and len(t.form) > 1 and t.form not in STOP) for r in kiwi.tokenize((d.title + ". " + d.lead).tolist())]
T = mdl["lda"].transform(mdl["cv"].transform(tok)); K = T.shape[1]
for k in range(K): d[f"ptopic_{k+1}"] = T[:, k]
pt = d.groupby("ym")[[f"ptopic_{k+1}" for k in range(K)]].mean().reindex(months).rolling(3, min_periods=1).mean()
pt.columns = [f"topic_policy_{k+1}" for k in range(K)]
m = m.join(pt); m.to_csv(proc / "policy_monthly.csv")
d[["id", "date", "ym", "dept", "title", "tight", "ease", "supply", "major", "notice"]].to_parquet(proc / "policy_docs.parquet")
ev = d[d.major & (d.tight | d.ease)][["date", "dept", "title", "tight"]].assign(구분=lambda x: np.where(x.tight, "강화", "완화")).drop(columns="tight")
ev.to_csv(proc / "policy_events.csv", index=False)
print("\n주요 대책으로 잡힌 발표 수:", len(ev), "| 달 수: 강화", int((m.major_tight > 0).sum()), "완화", int((m.major_ease > 0).sum()))
for ym in ["2017-08", "2018-09", "2019-12", "2020-06", "2025-06", "2025-10"]:
    print(ym, "|", " / ".join((ev[ev.date.str[:7] == ym].구분 + ":" + ev[ev.date.str[:7] == ym].title.str[:38]).tolist()[:4]) or "(없음)")
print("\n연도별:"); print(m.assign(y=m.index.str[:4]).groupby("y")[["policy_cnt", "n_tight", "n_ease", "n_supply", "major_tight", "major_ease"]].sum().astype(int).to_string())
