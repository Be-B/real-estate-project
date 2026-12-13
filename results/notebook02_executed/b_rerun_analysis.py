import json, math, re
import numpy as np, pandas as pd
from scipy import stats
from sklearn.metrics import balanced_accuracy_score, mean_absolute_error, r2_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
import statsmodels.api as sm
from xgboost import XGBRegressor

nb = json.load(open("02_분석_재실행.ipynb"))
src = "".join(nb["cells"][1]["source"])
src = "\n".join(l for l in src.splitlines() if not l.startswith("print(") and 'rcParams' not in l)
g = {}
exec(src, g)
df = g["df"]
FEATURES = ["전세가율","기준금리","금리변동_12m","거래건수","중위건축연수","ret_6m","ret_12m","계약월","구_code"]

# ---- (a) re-computed numbers (same formulas as cells 9, 10, 12, 14, 15)
sub = df.dropna(subset=["ret_24m","전세가율"]); med = sub["전세가율"].median()
high = sub[sub["전세가율"]>=med]["ret_24m"]; low = sub[sub["전세가율"]<med]["ret_24m"]
t1,p1 = stats.ttest_ind(high,low,equal_var=False)
d1 = (high.mean()-low.mean())/np.sqrt((high.std()**2+low.std()**2)/2)
se = np.sqrt(high.var()/len(high)+low.var()/len(low)); diff1 = high.mean()-low.mean()
sub2 = df.dropna(subset=["ret_12m_fwd","금리국면"])
up = sub2[sub2["금리국면"]=="인상기"]["ret_12m_fwd"]; fl = sub2[sub2["금리국면"]=="동결기"]["ret_12m_fwd"]
t2,p2 = stats.ttest_ind(up,fl,equal_var=False)
d2 = (fl.mean()-up.mean())/np.sqrt((up.std()**2+fl.std()**2)/2); diff2 = up.mean()-fl.mean()

d_m = df[FEATURES+["ret_24m","계약년월"]].dropna()
tr = d_m[d_m["계약년월"]<=201912]; te = d_m[(d_m["계약년월"]>=202201)&(d_m["계약년월"]<=202411)]
ols = sm.OLS(tr["ret_24m"], sm.add_constant(tr[FEATURES])).fit(); yo = ols.predict(sm.add_constant(te[FEATURES]))
rf = RandomForestRegressor(n_estimators=300, random_state=42, n_jobs=-1).fit(tr[FEATURES], tr["ret_24m"])
xg = XGBRegressor(n_estimators=300, learning_rate=0.05, max_depth=5, random_state=42, verbosity=0).fit(tr[FEATURES], tr["ret_24m"])
models = {"선형회귀": yo, "랜덤포레스트": rf.predict(te[FEATURES]), "XGBoost": xg.predict(te[FEATURES])}
perf = {k: (mean_absolute_error(te["ret_24m"], v), r2_score(te["ret_24m"], v)) for k, v in models.items()}

def balanced(frame):
    c = frame[FEATURES+["dir_6m","계약년월"]].dropna()
    a = c[c["계약년월"]<=201912]; b = c[(c["계약년월"]>=202201)&(c["계약년월"]<=202411)]
    lr = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42).fit(a[FEATURES], a["dir_6m"])
    rfc = RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42, n_jobs=-1).fit(a[FEATURES], a["dir_6m"])
    return {"logistic": balanced_accuracy_score(b["dir_6m"], lr.predict(b[FEATURES])),
            "random_forest": balanced_accuracy_score(b["dir_6m"], rfc.predict(b[FEATURES])),
            "n_train": len(a), "n_test": len(b), "test_share_up": float(b["dir_6m"].mean())}
orig = balanced(df)
fixed = df.copy()
fixed["dir_6m"] = (fixed["ret_6m_fwd"] > 0).astype(float).where(fixed["ret_6m_fwd"].notna())
fix = balanced(fixed)
n_missing_label = int(df["ret_6m_fwd"].isna().sum())
n_missing_in_test = int(df.loc[(df["계약년월"]>=202201)&(df["계약년월"]<=202411),"ret_6m_fwd"].isna().sum())

# ---- (c) dependence-robust H1/H2
def block_boot(values, labels, block, label_a, label_b, draws=2000, seed=42):
    """values: monthly means in calendar order; labels: group label per month (or array of group labels)."""
    n = len(values); rng = np.random.default_rng(seed)
    starts = np.arange(n-block+1); need = math.ceil(n/block); out=[]
    for _ in range(draws):
        sel = rng.choice(starts, size=need, replace=True)
        idx = np.concatenate([np.arange(s, s+block) for s in sel])[:n]
        v, l = values[idx], labels[idx]
        a, b = v[l==label_a], v[l==label_b]
        if len(a) and len(b): out.append(a.mean()-b.mean())
    return out

def summarize(a, b, boot, block, ga, gb, total_months):
    t,p = stats.ttest_ind(a, b, equal_var=False)
    ci = [float(x) for x in np.quantile(boot, [0.025, 0.975])]
    return {"months_group_a": len(a), "months_group_b": len(b), "months_total": total_months,
            "nonoverlap_blocks_total": total_months//block, "block_months": block,
            "mean_a": float(a.mean()), "mean_b": float(b.mean()), "difference_a_minus_b": float(a.mean()-b.mean()),
            "welch_t": float(t), "welch_p": float(p), "bootstrap_ci_95": ci, "bootstrap_draws_used": len(boot),
            "ci_contains_zero": bool(ci[0] <= 0 <= ci[1])}

# H1: group by row-level full-period median (unchanged). Months = 계약년월 of rows with ret_24m.
sub = sub.assign(grp=np.where(sub["전세가율"]>=med, "high", "low"))
mm = sub.groupby(["계약년월","grp"])["ret_24m"].mean().unstack()
cal = pd.PeriodIndex(pd.to_datetime(mm.index.astype(str), format="%Y%m"), freq="M")
gaps = int(len(pd.period_range(cal.min(), cal.max(), freq="M")) - len(cal))
vals, labs = [], []
for ym, r in mm.iterrows():
    pass
# stack: one value per (month, group); bootstrap resamples months (both group values move together)
months = mm.index.to_numpy(); n = len(months); rng = np.random.default_rng(42)
starts = np.arange(n-24+1); need = math.ceil(n/24); boot1=[]
H = mm["high"].to_numpy(); L = mm["low"].to_numpy()
for _ in range(2000):
    sel = rng.choice(starts, size=need, replace=True)
    idx = np.concatenate([np.arange(s,s+24) for s in sel])[:n]
    h, l = H[idx], L[idx]
    h, l = h[~np.isnan(h)], l[~np.isnan(l)]
    boot1.append(h.mean()-l.mean())
r1 = summarize(mm["high"].dropna().to_numpy(), mm["low"].dropna().to_numpy(), boot1, 24, "high","low", n)
r1["calendar_gaps"] = gaps

# H2: regime is a property of the month (same rate for all districts) -> one monthly mean per month.
s2 = sub2.groupby("계약년월").agg(m=("ret_12m_fwd","mean"), reg=("금리국면","first"), nreg=("금리국면","nunique"))
assert (s2.nreg==1).all()
cal2 = pd.PeriodIndex(pd.to_datetime(s2.index.astype(str), format="%Y%m"), freq="M")
gaps2 = int(len(pd.period_range(cal2.min(), cal2.max(), freq="M")) - len(cal2))
v2 = s2["m"].to_numpy(); l2 = s2["reg"].astype(str).to_numpy()
boot2 = block_boot(v2, l2, 12, "인상기", "동결기")
r2 = summarize(v2[l2=="인상기"], v2[l2=="동결기"], boot2, 12, "인상기","동결기", len(v2))
r2["calendar_gaps"] = gaps2
r2["months_by_regime"] = {k:int((l2==k).sum()) for k in ("인상기","동결기","인하기")}
r2["regime_runs"] = int((pd.Series(l2) != pd.Series(l2).shift()).sum())

out = {"rowlevel": {"H1": {"diff": diff1, "ci": [diff1-1.96*se, diff1+1.96*se], "p": float(p1), "d": float(d1), "median": float(med), "n_high": len(high), "n_low": len(low)},
                    "H2": {"diff": diff2, "p": float(p2), "d": float(d2), "n_up": len(up), "n_flat": len(fl)}},
       "perf": perf, "ba_orig": orig, "ba_fixed": fix, "n_missing_label": n_missing_label, "n_missing_in_test": n_missing_in_test,
       "robust_H1": r1, "robust_H2": r2}
json.dump(out, open("_numbers.json","w"), ensure_ascii=False, indent=1, default=float)
print(json.dumps(out, ensure_ascii=False, indent=1, default=float))
