"""법정동×월 표 + 뉴스 변수 → 동네 군집, RQ1 가설검정, 기준·앙상블 모델과 텍스트 추가 전후 비교(RQ2),
동네 유형 상호작용(RQ3), 세그먼트 오차, 라벨 잡음 점검. 결과는 <출력 폴더>에 CSV와 results.txt로 남긴다.
사용: python 06_analysis.py <proc 폴더> <출력 폴더>"""
import sys, pathlib, warnings, numpy as np, pandas as pd
from scipy import stats
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, roc_auc_score, silhouette_score, adjusted_rand_score
import statsmodels.api as sm, statsmodels.formula.api as smf
from statsmodels.stats.outliers_influence import variance_inflation_factor
from xgboost import XGBClassifier
warnings.filterwarnings("ignore")
proc, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
SEED, TRAIN_END = 42, "2016-04"
log = open(out / "results.txt", "w", encoding="utf-8")
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.write(s + "\n")

p = pd.read_parquet(proc / "panel.parquet")
tx = pd.read_csv(proc / "text_monthly.csv")
TOP = [c for c in tx.columns if c.startswith("topic_")]
tx["news_neg_3m"] = tx.news_neg.rolling(3).mean()
p = p.merge(tx[["ym", "news_neg", "news_neg_3m", "news_cnt_chg"] + TOP], on="ym", how="left")
p["log_cnt"] = np.log1p(p.trade_cnt_3m)
po = pd.read_csv(proc / "policy_monthly.csv")
PTOP = [c for c in po.columns if c.startswith("topic_policy_")]
POL = ["policy_tight_3m", "policy_ease_3m", "policy_supply_3m", "policy_net_3m", "policy_tight", "policy_ease"]
p = p.merge(po[["ym", "major_tight", "major_ease"] + POL + PTOP], on="ym", how="left")
LLMV = ["llm_neg", "llm_neg_3m", "llm_dir_share", "llm_pol_net_3m", "llm_share_M", "llm_share_P", "llm_share_L", "llm_share_A"]
HAS_LLM = (proc / "llm_monthly.csv").exists() and "--no-llm" not in sys.argv
if HAS_LLM: lm = pd.read_csv(proc / "llm_monthly.csv"); p = p.merge(lm[["ym"] + LLMV], on="ym", how="left")
else:
    for c in LLMV: p[c] = 0.0
RET = ["ret_lag3", "ret_lag12", "gu_ret_lag3", "gu_ret_lag12", "trade_chg12"]
clip_n = int((p[RET[:4]].abs() > 0.5).any(axis=1).sum())
p[RET[:4]] = p[RET[:4]].clip(-0.5, 0.5); p["trade_chg12"] = p.trade_chg12.clip(-1, 5)   # 구성 변화로 생긴 극단 변동률을 ±50%로 제한

# ── 비지도 (나): 동네 군집 (학습 구간 자료만) ─────────────────────────────
tr = p[(p.ym <= TRAIN_END) & p.p_lag1.notna()]
f = tr.groupby("dong").agg(건축연수=("bldg_age", "mean"), 면적=("area_med", "mean"), 가격분위=("price_rank", "mean"),
                           변동폭=("ret_lag3", "std"), 거래건수=("trade_cnt_3m", "mean"), 달수=("ym", "size"))
f = f[f.달수 >= 24].dropna(); CF = ["건축연수", "면적", "가격분위", "변동폭", "거래건수"]
Z = StandardScaler().fit_transform(f[CF]); rep = []
for k in range(3, 9):
    labs = [KMeans(k, n_init=1, random_state=s).fit(Z).labels_ for s in range(10)]
    km = KMeans(k, n_init=10, random_state=SEED).fit(Z)
    rep.append(dict(K=k, 실루엣=silhouette_score(Z, km.labels_), 관성=km.inertia_,
                    초기값ARI=np.mean([adjusted_rand_score(labs[0], l) for l in labs[1:]])))
rep = pd.DataFrame(rep); rep.to_csv(out / "dong_cluster_k.csv", index=False)
okk = rep[rep.초기값ARI >= 0.7]; KD = int((okk if len(okk) else rep).sort_values("실루엣").K.iloc[-1])
f["cluster"] = KMeans(KD, n_init=10, random_state=SEED).fit(Z).labels_
prof = f.groupby("cluster")[CF].mean().join(f.cluster.value_counts().rename("동 수"))
prof.to_csv(out / "dong_cluster_profile.csv")
P("== 동네 군집 (학습 구간, 동", len(f), "개)"); P(rep.round(3).to_string(index=False)); P("선택 K =", KD); P(prof.round(2).to_string())
p["cluster"] = p.dong.map(f.cluster).fillna(-1).astype(int)

# ── 분석용 표 ────────────────────────────────────────────────────────────
BASE = ["ret_lag3", "ret_lag12", "gu_ret_lag3", "gu_ret_lag12", "log_cnt", "trade_chg12", "bldg_age", "area_med",
        "price_rank", "base_rate", "rate_chg6"]
TONE = ["news_neg", "news_neg_3m", "news_cnt_chg"]
d = p[p.drop_6m.notna() & p.ret_lag3.notna() & p.news_neg_3m.notna() & p.llm_neg_3m.notna() & (p.ym >= "2007-06")].copy()
for c in sorted(d.cluster.unique())[1:]: d[f"cl_{c}"] = (d.cluster == c).astype(float)
CL = [c for c in d.columns if c.startswith("cl_")]
d["y"] = d.drop_6m.astype(int); d["year"] = d.ym.str[:4].astype(int)
P("\n== 분석 표: 동×월", len(d), "| 동", d.dong.nunique(), "| 달", d.ym.nunique(), "| 기간", d.ym.min(), "~", d.ym.max(), "| 하락 비율", f"{d.y.mean():.3f}")
yr = d.groupby("year").agg(동월=("y", "size"), 하락비율=("y", "mean"), 변동률중앙=("ret_6m", "median"), 순비관=("news_neg", "mean"), 기준금리=("base_rate", "mean"))
yr.to_csv(out / "by_year.csv"); P(yr.round(3).to_string())

# ── 결측 메커니즘: 가격을 못 낸 동·달이 하락기에 몰리는가 ────────────────
mon = p[p.ym.between("2007-06", d.ym.max())].groupby("ym").agg(가격산출비율=("valid", "mean"))
ms = d.groupby("ym").agg(drop_share=("y", "mean"), ret_med=("ret_6m", "median"), news_neg=("news_neg", "first"),
                         news_neg_3m=("news_neg_3m", "first"), llm_neg=("llm_neg", "first"), llm_neg_3m=("llm_neg_3m", "first"), base_rate=("base_rate", "first"), n=("y", "size")).join(mon)
ms.to_csv(out / "monthly.csv")
r, pv = stats.spearmanr(ms.가격산출비율, ms.drop_share)
P(f"\n== 결측 메커니즘: 월별 가격 산출 비율과 이후 하락 비율의 Spearman 상관 {r:.3f} (p={pv:.4f}); 산출 비율 평균 {ms.가격산출비율.mean():.3f}, 최소 {ms.가격산출비율.min():.3f}")

# ── RQ1: 비관 달 vs 낙관 달 이후 하락 동네 비율 ──────────────────────────
P("\n== RQ1")
def rq1(m, tag, col="news_neg"):
    lo, hi = m[col].quantile(.25), m[col].quantile(.75)
    a, b = m[m[col] >= hi].drop_share, m[m[col] <= lo].drop_share
    t, pt = stats.ttest_ind(a, b, equal_var=False); u, pu = stats.mannwhitneyu(a, b)
    sd = np.sqrt((a.var() + b.var()) / 2); dd = (a.mean() - b.mean()) / sd if sd > 0 else np.nan
    P(f"[{tag}] 비관 상위25% 달 n={len(a)} 하락비율 {a.mean():.3f} | 하위25% 달 n={len(b)} {b.mean():.3f} | 차이 {a.mean()-b.mean():+.3f} | Welch t={t:.2f} p={pt:.4f} | Mann-Whitney p={pu:.4f} | Cohen d={dd:.2f} | Shapiro p={stats.shapiro(a).pvalue:.3f},{stats.shapiro(b).pvalue:.3f}")
    return a.mean() - b.mean()
diff_all = rq1(ms, "전체 달")
for off in range(6): rq1(ms.iloc[off::6], f"6개월 간격 표본, 시작 {off}")
ac = [ms.drop_share.autocorr(k) for k in (1, 6, 12)]
P("월별 하락 비율의 자기상관 (1, 6, 12개월):", np.round(ac, 2))
rng = np.random.default_rng(SEED); B, L, n = 2000, 12, len(ms); bs = []
for _ in range(B):                                             # 이동 블록 부트스트랩(블록 12개월)
    idx = np.concatenate([np.arange(s, s + L) % n for s in rng.integers(0, n, n // L + 1)])[:n]
    m2 = ms.iloc[idx]; lo, hi = m2.news_neg.quantile(.25), m2.news_neg.quantile(.75)
    bs.append(m2[m2.news_neg >= hi].drop_share.mean() - m2[m2.news_neg <= lo].drop_share.mean())
P(f"차이의 블록 부트스트랩 95% 구간: [{np.nanpercentile(bs,2.5):+.3f}, {np.nanpercentile(bs,97.5):+.3f}]")
P("-- LLM 판정 지수(내림 기사 우세)로 같은 검정" if HAS_LLM else "-- LLM 판정 없음")
if HAS_LLM:
    rq1(ms, "LLM, 전체 달", "llm_neg")
    for off in range(6): rq1(ms.iloc[off::6], f"LLM, 6개월 간격 표본, 시작 {off}", "llm_neg")
bs = []
for _ in range(B if HAS_LLM else 0):
    idx = np.concatenate([np.arange(s, s + L) % n for s in rng.integers(0, n, n // L + 1)])[:n]
    m2 = ms.iloc[idx]; lo, hi = m2.llm_neg.quantile(.25), m2.llm_neg.quantile(.75)
    bs.append(m2[m2.llm_neg >= hi].drop_share.mean() - m2[m2.llm_neg <= lo].drop_share.mean())
if HAS_LLM: P(f"LLM 지수: 차이의 블록 부트스트랩 95% 구간: [{np.nanpercentile(bs,2.5):+.3f}, {np.nanpercentile(bs,97.5):+.3f}] | 이후 하락 비율과의 상관 {ms.llm_neg.corr(ms.drop_share):.3f} (사전 지수 {ms.news_neg.corr(ms.drop_share):.3f})")
P("순비관 지수와 이후 하락 비율 상관:", round(ms.news_neg.corr(ms.drop_share), 3), "| 3개월 평균:", round(ms.news_neg_3m.corr(ms.drop_share), 3))

# ── 시계열: 주요 대책 발표 전후 6개월 (하락 동네 비율, 변동률 중앙값) ──
P("\n== 주요 대책 발표 달 전후 비교 (이전 6개월 = 6개월 전 시점의 값, 이후 6개월 = 발표 달의 값)")
pm = po.set_index("ym"); ev = []
for kind, col in [("강화", "major_tight"), ("완화", "major_ease")]:
    for ym in pm.index[pm[col] > 0]:
        if ym in ms.index:
            i = list(ms.index).index(ym)
            if i >= 6: ev.append(dict(구분=kind, ym=ym, 이전하락비율=ms.drop_share.iloc[i-6], 이후하락비율=ms.drop_share.iloc[i], 이전변동률=ms.ret_med.iloc[i-6], 이후변동률=ms.ret_med.iloc[i]))
ev = pd.DataFrame(ev); ev.to_csv(out / "policy_event_study.csv", index=False)
for kind, g in ev.groupby("구분"):
    df_ = g.이후하락비율 - g.이전하락비율; w_ = stats.wilcoxon(df_) if len(g) > 5 else None
    P(f"[{kind}] 발표 달 {len(g)}개 | 하락 비율 이전 {g.이전하락비율.mean():.3f} → 이후 {g.이후하락비율.mean():.3f} (차이 평균 {df_.mean():+.3f}, Wilcoxon p={w_.pvalue if w_ else float('nan'):.3f}) | 변동률 중앙값 이전 {g.이전변동률.mean():+.3f} → 이후 {g.이후변동률.mean():+.3f}")
allm = ms.drop_share.mean(); P(f"참고: 전체 달 평균 하락 비율 {allm:.3f}; 발표 달이 서로 가까워 구간이 겹친다")

# ── RQ2: 시간 순서 확장 분할, 텍스트 추가 전후 ──────────────────────────
SETS = {"가격·금리·동네": BASE + CL, "+논조": BASE + CL + TONE, "+논조·토픽": BASE + CL + TONE + TOP[:-1],
        "+논조·토픽·정책": BASE + CL + TONE + TOP[:-1] + POL + PTOP[:-1],
        "+LLM 분류": BASE + CL + LLMV}
if not HAS_LLM: SETS.pop("+LLM 분류")
def mk(kind):
    if kind == "logit": return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced"))
    if kind == "rf": return make_pipeline(SimpleImputer(strategy="median"), RandomForestClassifier(300, min_samples_leaf=20, max_features="sqrt", class_weight="balanced_subsample", n_jobs=-1, random_state=SEED))
    return XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, min_child_weight=10, reg_lambda=1.0, n_jobs=-1, random_state=SEED, eval_metric="logloss")
preds, fitted = [], {}
for Y in range(2017, 2026):
    trn, tst = d[d.ym <= f"{Y-1}-04"], d[d.year == Y]          # 학습과 시험 사이 8개월을 비운다
    if not len(tst): continue
    o = tst[["dong", "ym", "year", "y", "ret_6m", "ret_lag3", "cluster", "price_rank", "trade_cnt_3m"]].copy()
    o["항상 하락 없음"] = 0.0; o["단순 규칙(직전 3개월 하락)"] = (tst.ret_lag3 < 0).astype(float)
    for kind, nm in [("logit", "로지스틱"), ("rf", "랜덤포레스트"), ("xgb", "XGBoost")]:
        for sname, cols in SETS.items():
            mdl = mk(kind).fit(trn[cols], trn.y); o[f"{nm} | {sname}"] = mdl.predict_proba(tst[cols])[:, 1]
            fitted[(Y, kind, sname)] = mdl
            if kind in ("logit", "xgb") and sname != "+논조":       # 임계값: 학습 구간에서 미탐 2 : 오탐 1 기대 비용 최소
                ptr = mdl.predict_proba(trn[cols])[:, 1]; ths = np.quantile(ptr, np.linspace(.02, .98, 49))
                for ratio in (1, 2, 3):
                    cost = [ratio * ((ptr < th) & (trn.y == 1)).sum() + ((ptr >= th) & (trn.y == 0)).sum() for th in ths]
                    o[f"th{ratio} | {nm} | {sname}"] = ths[int(np.argmin(cost))]
    preds.append(o); P(f"시험 {Y}: 학습 {len(trn)} (하락 {trn.y.mean():.3f}) → 시험 {len(tst)} (하락 {tst.y.mean():.3f})")
R = pd.concat(preds, ignore_index=True); R.to_parquet(out / "test_predictions.parquet")
MODELS = [c for c in R.columns if c in ("항상 하락 없음", "단순 규칙(직전 3개월 하락)") or " | " in c and not c.startswith("th")]
def top20(g, c):
    k = max(1, int(round(len(g) * .2))); return g.nlargest(k, c).y
def metrics(df, c):
    if df.y.nunique() < 2: return dict(PR_AUC=np.nan, ROC_AUC=np.nan, 상위20정밀도=np.nan, 상위20재현율=np.nan)
    t = pd.concat([top20(g, c) for _, g in df.groupby("ym")]) if df[c].nunique() > 2 else pd.Series(dtype=float)
    return dict(PR_AUC=average_precision_score(df.y, df[c]), ROC_AUC=roc_auc_score(df.y, df[c]) if df[c].nunique() > 1 else .5,
                상위20정밀도=t.mean() if len(t) else np.nan, 상위20재현율=t.sum() / df.y.sum() if len(t) else np.nan)
tab = pd.DataFrame({c: metrics(R, c) for c in MODELS}).T; tab.to_csv(out / "model_compare.csv")
P("\n== RQ2 시험 구간 2017~2025 합산 (동×월", len(R), ", 하락 비율", f"{R.y.mean():.3f})"); P(tab.round(3).to_string())
by = pd.DataFrame({c: {Y: average_precision_score(g.y, g[c]) if g.y.nunique() > 1 else np.nan for Y, g in R.groupby("year")} for c in MODELS}).T
by.loc["(하락 비율)"] = R.groupby("year").y.mean(); by.to_csv(out / "model_by_year.csv"); P("\n연도별 PR-AUC"); P(by.round(3).to_string())
months = R.ym.unique(); gm = {m: g for m, g in R.groupby("ym")}; rng = np.random.default_rng(SEED)
pairs = [(f"{nm} | +논조·토픽", f"{nm} | 가격·금리·동네") for nm in ("로지스틱", "랜덤포레스트", "XGBoost")] + \
        ([(f"{nm} | +LLM 분류", f"{nm} | 가격·금리·동네") for nm in ("로지스틱", "랜덤포레스트", "XGBoost")] if HAS_LLM else []) + \
        ([(f"{nm} | +LLM 분류", f"{nm} | +논조") for nm in ("로지스틱", "랜덤포레스트", "XGBoost")] if HAS_LLM else []) + \
        [(f"{nm} | +논조·토픽·정책", f"{nm} | +논조·토픽") for nm in ("로지스틱", "랜덤포레스트", "XGBoost")] + \
        [(f"{nm} | +논조·토픽·정책", f"{nm} | 가격·금리·동네") for nm in ("로지스틱", "랜덤포레스트", "XGBoost")] + \
        [(f"{nm} | +논조", f"{nm} | 가격·금리·동네") for nm in ("로지스틱", "XGBoost")] + \
        [("XGBoost | 가격·금리·동네", "로지스틱 | 가격·금리·동네"), ("로지스틱 | 가격·금리·동네", "단순 규칙(직전 3개월 하락)")]
bsd = {pr: [] for pr in pairs}
for _ in range(1000):                                          # 월 블록 부트스트랩
    s = pd.concat([gm[m] for m in rng.choice(months, len(months))])
    ap = {c: average_precision_score(s.y, s[c]) for c in set(sum(pairs, ()))}
    for a, b in pairs: bsd[(a, b)].append(ap[a] - ap[b])
P("\nPR-AUC 차이 (월 블록 부트스트랩 1,000회, 95% 구간)"); rows = []
for a, b in pairs:
    dlt = tab.PR_AUC[a] - tab.PR_AUC[b]; lo, hi = np.percentile(bsd[(a, b)], [2.5, 97.5])
    rows.append(dict(비교=f"{a}  −  {b}", 차이=dlt, 하한=lo, 상한=hi)); P(f"{a}  −  {b}: {dlt:+.3f} [{lo:+.3f}, {hi:+.3f}]")
pd.DataFrame(rows).to_csv(out / "rq2_delta.csv", index=False)
# 2022년 하락기를 뺀 시험 구간
R2 = R[~R.year.isin([2021, 2022])]
P("\n2021·2022년을 뺀 시험 구간 PR-AUC:", {c: round(average_precision_score(R2.y, R2[c]), 3) for c in MODELS if "로지스틱" in c or "XGBoost" in c})

# 임계값(미탐:오탐 = 2:1)과 위험 등급
P("\n== 임계값과 비용 (학습 구간에서 정한 임계값을 시험 구간에 적용)")
for c in ["로지스틱 | 가격·금리·동네", "XGBoost | 가격·금리·동네"] + (["로지스틱 | +LLM 분류", "XGBoost | +LLM 분류"] if HAS_LLM else []):
    for ratio in (1, 2, 3):
        hit = R[c] >= R[f"th{ratio} | {c}"]; fn, fp = ((~hit) & (R.y == 1)).sum(), (hit & (R.y == 0)).sum()
        P(f"{c} | 미탐 {ratio}배: 경고 비율 {hit.mean():.3f}, 정밀도 {R.y[hit].mean() if hit.any() else float('nan'):.3f}, 재현율 {(hit & (R.y==1)).sum()/R.y.sum():.3f}, 비용 {ratio*fn+fp} (항상 하락 없음 {ratio*R.y.sum()})")
best = "XGBoost | 가격·금리·동네"
R["grade"] = R.groupby("ym")[best].transform(lambda s: pd.cut(s.rank(pct=True), [0, .5, .8, 1], labels=["낮음", "보통", "높음"]))
g = R.groupby("grade", observed=True).agg(동월=("y", "size"), 실제하락비율=("y", "mean"), 평균변동률=("ret_6m", "mean"))
P(f"\n위험 등급({best}, 달마다 상위 20%=높음): 전체 하락 비율 {R.y.mean():.3f}"); P(g.round(3).to_string()); g.to_csv(out / "grade.csv")

# 묶음별 순열 중요도 (XGBoost, +논조·토픽)
GR = {"가격 이력": ["ret_lag3", "ret_lag12", "gu_ret_lag3", "gu_ret_lag12"], "거래·동네 특성": ["log_cnt", "trade_chg12", "bldg_age", "area_med", "price_rank"] + CL,
      "금리": ["base_rate", "rate_chg6"], "뉴스 논조": TONE, "뉴스 토픽": TOP[:-1], "정책 발표": POL, "정책 토픽": PTOP[:-1]}
cols = SETS["+논조·토픽·정책"]; base_ap = tab.PR_AUC["XGBoost | +논조·토픽·정책"]; imp = {}
for gname, gc in GR.items():
    v = []
    for rep_i in range(5):
        r2 = np.random.default_rng(rep_i); sc = []
        for Y in sorted(R.year.unique()):
            tst = d[d.year == Y].copy(); perm = r2.permutation(len(tst)); tst[gc] = tst[gc].values[perm]
            sc.append(pd.DataFrame({"y": tst.y.values, "s": fitted[(Y, "xgb", "+논조·토픽·정책")].predict_proba(tst[cols])[:, 1]}))
        s = pd.concat(sc); v.append(base_ap - average_precision_score(s.y, s.s))
    imp[gname] = (np.mean(v), np.std(v))
imp = pd.DataFrame(imp, index=["PR_AUC 감소", "표준편차"]).T.sort_values("PR_AUC 감소", ascending=False); imp.to_csv(out / "perm_importance.csv")
P("\n묶음별 순열 중요도 (XGBoost +논조·토픽·정책; 시험 연도 안에서 섞음)"); P(imp.round(4).to_string())

# ── 회귀 기준 모델 진단: VIF, 오즈비 ────────────────────────────────────
P("\n== 로지스틱 진단 (전체 기간, 표준화 변수, 월 군집 표준오차)")
X = d[BASE + TONE + TOP[:-1] + POL].copy(); X = X.fillna(X.median()); Xs = (X - X.mean()) / X.std()
vif = pd.Series([variance_inflation_factor(Xs.values, i) for i in range(Xs.shape[1])], index=Xs.columns).sort_values(ascending=False)
vif.to_csv(out / "vif.csv", header=["VIF"]); P("VIF 상위:", vif.head(8).round(1).to_dict())
Xm = sm.add_constant(Xs[BASE + ["news_neg_3m", "news_cnt_chg", "policy_net_3m", "policy_supply_3m", "policy_tight", "policy_ease"]].join(d[CL]))
if HAS_LLM:
  Xl = d[BASE + ["llm_neg_3m", "llm_dir_share", "llm_pol_net_3m"]].copy(); Xl = Xl.fillna(Xl.median()); Xl = sm.add_constant(((Xl - Xl.mean()) / Xl.std()).join(d[CL]))
  fl = sm.Logit(d.y, Xl).fit(disp=0, cov_type="cluster", cov_kwds={"groups": pd.factorize(d.ym)[0]})
  P("LLM 변수 로지스틱 오즈비:", {k: f"{np.exp(fl.params[k]):.2f} ({np.exp(fl.conf_int().loc[k,0]):.2f}~{np.exp(fl.conf_int().loc[k,1]):.2f})" for k in ["llm_neg_3m", "llm_dir_share", "llm_pol_net_3m"]})
fit = sm.Logit(d.y, Xm).fit(disp=0, cov_type="cluster", cov_kwds={"groups": pd.factorize(d.ym)[0]})
orr = pd.DataFrame({"오즈비": np.exp(fit.params), "하한": np.exp(fit.conf_int()[0]), "상한": np.exp(fit.conf_int()[1]), "p": fit.pvalues}).drop("const")
orr.to_csv(out / "logit_or.csv"); P(orr.round(3).to_string())

# ④ 잔차 진단과 보정: 가격·금리·동네 로지스틱(가중치 없음, 전체 기간 적합)
Xb = sm.add_constant(Xs[BASE].join(d[CL])); fb = sm.Logit(d.y, Xb).fit(disp=0)
ph = fb.predict(Xb); dev = np.sign(d.y - ph) * np.sqrt(-2 * (d.y * np.log(ph) + (1 - d.y) * np.log(1 - ph)))
dg = pd.DataFrame({"y": d.y, "p": ph, "dev": dev, "ym": d.ym}); dg["bin"] = pd.qcut(dg.p, 10, labels=False) + 1
cal = dg.groupby("bin").agg(동월=("y", "size"), 예측확률=("p", "mean"), 실제하락비율=("y", "mean"), 평균잔차=("dev", "mean")); cal["차이"] = cal.실제하락비율 - cal.예측확률
cal.to_csv(out / "logit_calibration.csv"); dg.groupby("ym").apply(lambda g: pd.Series({"잔차평균": (g.y - g.p).mean(), "n": len(g)})).to_csv(out / "logit_resid_by_month.csv")
hl = (cal.동월 * (cal.실제하락비율 - cal.예측확률) ** 2 / (cal.예측확률 * (1 - cal.예측확률))).sum()
rm = dg.assign(r=dg.y - dg.p).groupby("ym").r.mean()
P("\n④ 잔차 진단 (가격·금리·동네 로지스틱, 전체 기간 적합)"); P(cal.round(3).to_string())
P(f"Hosmer-Lemeshow 통계량 {hl:.1f} (자유도 8, p={1 - stats.chi2.cdf(hl, 8):.4f}) | 이탈도 잔차 |값|>2 비율 {(dev.abs() > 2).mean():.3f} | McFadden R2 {fb.prsquared:.3f}")
P(f"월별 평균 잔차(실제−예측): 표준편차 {rm.std():.3f}, 최소 {rm.min():+.3f} ({rm.idxmin()}), 최대 {rm.max():+.3f} ({rm.idxmax()}), 1개월 자기상관 {rm.autocorr(1):.2f}")
# 시험 구간 보정: 클래스 가중치를 쓴 모델의 예측 확률과 실제
tc = R.assign(bin=pd.qcut(R["로지스틱 | 가격·금리·동네"], 10, labels=False, duplicates="drop") + 1).groupby("bin").agg(예측=("로지스틱 | 가격·금리·동네", "mean"), 실제=("y", "mean"))
tc.to_csv(out / "logit_calibration_test.csv"); P("시험 구간 보정(클래스 가중 로지스틱; 예측 → 실제):", {int(k): f"{a:.2f}→{b:.2f}" for k, (a, b) in zip(tc.index, tc.values)})

# ⑤ 개별 변수 순열 중요도 (XGBoost, 전체 변수)
vi = {}
for v in cols:
    sc = []
    for rep_i in range(3):
        r2 = np.random.default_rng(100 + rep_i); parts = []
        for Y in sorted(R.year.unique()):
            tst = d[d.year == Y].copy(); tst[v] = tst[v].values[r2.permutation(len(tst))]
            parts.append(pd.DataFrame({"y": tst.y.values, "s": fitted[(Y, "xgb", "+논조·토픽·정책")].predict_proba(tst[cols])[:, 1]}))
        s = pd.concat(parts); sc.append(base_ap - average_precision_score(s.y, s.s))
    vi[v] = np.mean(sc)
vi = pd.Series(vi).sort_values(ascending=False); vi.to_csv(out / "var_importance.csv", header=["PR_AUC 감소"])
rfm = fitted[(2025, "rf", "+논조·토픽·정책")].steps[-1][1]; rfi = pd.Series(rfm.feature_importances_, index=cols).sort_values(ascending=False); rfi.to_csv(out / "rf_importance.csv", header=["불순도 중요도"])
P("\n⑤ 개별 변수 순열 중요도 상위 12 (XGBoost 전체 변수):", vi.head(12).round(4).to_dict()); P("랜덤포레스트 불순도 중요도 상위 8 (2025년 시험용 모델):", rfi.head(8).round(3).to_dict())

# ⑥ 동네 특성 PCA
from sklearn.decomposition import PCA
pca = PCA(5).fit(Z); pc = pca.transform(Z)
load = pd.DataFrame(pca.components_[:2].T, index=CF, columns=["PC1", "PC2"])
pd.DataFrame({"dong": f.index, "PC1": pc[:, 0], "PC2": pc[:, 1], "cluster": f.cluster.values}).to_csv(out / "dong_pca.csv", index=False); load.to_csv(out / "dong_pca_loadings.csv")
P("\n⑥ 동네 특성 PCA: 설명 분산 비율", np.round(pca.explained_variance_ratio_, 3), "| 누적 2개", round(pca.explained_variance_ratio_[:2].sum(), 3)); P(load.round(2).to_string())
P("군집별 하락 비율(전체 기간):", d[d.cluster >= 0].groupby("cluster").y.mean().round(3).to_dict())

# ── RQ3: 동네 유형 × 뉴스 지수 상호작용 ─────────────────────────────────
P("\n== RQ3")
e = d[d.cluster >= 0].copy()
for c in BASE + ["news_neg_3m"]: e[c + "_z"] = (e[c].fillna(e[c].median()) - e[c].mean()) / e[c].std()
rhs = " + ".join(c + "_z" for c in BASE)
grp = pd.factorize(e.ym)[0]
m0 = smf.logit(f"y ~ {rhs} + news_neg_3m_z + C(cluster)", e).fit(disp=0, cov_type="cluster", cov_kwds={"groups": grp})
m1 = smf.logit(f"y ~ {rhs} + news_neg_3m_z * C(cluster)", e).fit(disp=0, cov_type="cluster", cov_kwds={"groups": grp})
it = [n for n in m1.params.index if ":" in n]
w = m1.wald_test(np.eye(len(m1.params))[[list(m1.params.index).index(n) for n in it]], scalar=True)
P(f"상호작용항 {len(it)}개 결합 Wald 검정: 통계량 {float(w.statistic):.2f}, p={float(w.pvalue):.4f}")
rows = []
for c in sorted(e.cluster.unique()):
    L = np.zeros(len(m1.params)); L[list(m1.params.index).index("news_neg_3m_z")] = 1
    nm = f"news_neg_3m_z:C(cluster)[T.{c}]"
    if nm in m1.params.index: L[list(m1.params.index).index(nm)] = 1
    t = m1.t_test(L); b, se = float(t.effect[0]), float(t.sd[0][0])
    rows.append(dict(유형=c, 동월=int((e.cluster == c).sum()), 하락비율=e.y[e.cluster == c].mean(), 오즈비=np.exp(b), 하한=np.exp(b - 1.96 * se), 상한=np.exp(b + 1.96 * se)))
rq3 = pd.DataFrame(rows); rq3.to_csv(out / "rq3_or.csv", index=False); P("순비관 지수(3개월 평균) 1표준편차당 오즈비, 유형별"); P(rq3.round(3).to_string(index=False))

# ── 세그먼트별 오차 ─────────────────────────────────────────────────────
P("\n== 세그먼트별 (", best, ")")
R["국면"] = np.where(R.year.isin([2022, 2023]), "하락기(2022~23)", np.where(R.year.isin([2018, 2019]), "혼조(2018~19)", "상승기(그 외)"))
R["가격대"] = pd.cut(R.price_rank, [0, 1/3, 2/3, 1], labels=["하", "중", "상"]); R["거래빈도"] = pd.cut(R.trade_cnt_3m, [0, 20, 50, 1e6], labels=["10~20건", "21~50건", "51건~"])
seg = []
for col in ["국면", "cluster", "가격대", "거래빈도"]:
    for k, g in R.groupby(col, observed=True):
        mm = metrics(g, best); seg.append(dict(구분=col, 값=k, 동월=len(g), 하락비율=g.y.mean(), **mm))
seg = pd.DataFrame(seg); seg.to_csv(out / "segments.csv", index=False); P(seg.round(3).to_string(index=False))

# ── 라벨 잡음 점검: 같은 단지·면적끼리 비교한 변동률과 대조 ─────────────
P("\n== 라벨 잡음 점검 (같은 단지·면적 셀의 6개월 변동률과 비교)")
t = pd.read_parquet(proc / "trades_clean.parquet"); t["cell"] = t.dong + "|" + t["단지명"] + "|" + t.area.round(0).astype(int).astype(str)
cm = t.groupby(["cell", "ym"]).ppm2.median().unstack("ym").reindex(columns=sorted(p.ym.unique()))
W = cm.T.rolling(3, min_periods=1).mean().T                    # 셀별 직전 3개월 평균(있는 달만)
ret = (W.shift(-6, axis=1) / W - 1).stack().rename("r").reset_index()
ret["dong"] = ret.cell.str.split("|").str[0]
mr = ret.groupby(["dong", "ym"]).r.agg(ret_matched="median", n_cell="size").reset_index()
c = d.merge(mr, on=["dong", "ym"], how="left"); c5 = c[c.n_cell >= 5].copy(); c5["y_m"] = (c5.ret_matched <= -0.03).astype(int)
P(f"짝지은 셀 5개 이상인 동×월 {len(c5)} / {len(c)} | 변동률 상관 {c5.ret_6m.corr(c5.ret_matched):.3f} | 중위가격 라벨 하락 {c5.y.mean():.3f}, 짝지은 라벨 하락 {c5.y_m.mean():.3f}")
ct = pd.crosstab(c5.y, c5.y_m); P(ct.to_string()); P(f"라벨 일치율 {(c5.y==c5.y_m).mean():.3f} | 중위가격 라벨 '하락' 중 짝지은 기준으로도 하락인 비율 {c5.y_m[c5.y==1].mean():.3f}")
df_ = (c5.ret_6m - c5.ret_matched).abs()
P(f"Spearman 상관 {c5.ret_6m.corr(c5.ret_matched, method='spearman'):.3f} | 두 변동률 차이의 절댓값: 중앙값 {df_.median():.3f}, 75% 분위 {df_.quantile(.75):.3f} (하락 기준 0.03과 비교) | 예측 변수에서 ±50%로 제한한 동×월 {clip_n}")
c5[["dong", "ym", "y", "y_m", "ret_6m", "ret_matched", "n_cell"]].to_parquet(out / "label_check.parquet")
log.close()
