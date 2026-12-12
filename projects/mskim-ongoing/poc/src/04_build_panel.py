"""실거래 원본 → 정제 → 법정동×월 표와 목표 변수(drop_6m, ret_6m), 가격·거래·금리 변수.
사용: python 04_build_panel.py <실거래 폴더> <월별 금리 CSV> <출력 폴더>"""
import sys, glob, io, pathlib, numpy as np, pandas as pd
raw, rate_csv, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
MIN_N, DROP, H = 10, -0.03, 6          # 3개월 거래 10건 이상, 3% 하락, 6개월 뒤
LAST_FULL = "2026-09"                   # 신고 기한(30일)을 감안해 계약 월 기준 여기까지만 사용

fr = []
for f in sorted(glob.glob(raw + "/seoul_apt_*.csv")):
    t = open(f, "rb").read().decode("cp949", "replace")
    i = t.find('"NO","시군구"')
    fr.append(pd.read_csv(io.StringIO(t[i:]), dtype=str))
d = pd.concat(fr, ignore_index=True)
n_raw = len(d)
d["price"] = pd.to_numeric(d["거래금액(만원)"].str.replace(",", ""), errors="coerce")
d["area"] = pd.to_numeric(d["전용면적(㎡)"], errors="coerce")
d["built"] = pd.to_numeric(d["건축년도"], errors="coerce")
d["ym"] = d["계약년월"].str[:4] + "-" + d["계약년월"].str[4:6]
sp = d["시군구"].str.split()
d["gu"], d["dong"] = sp.str[1], sp.str[1] + " " + sp.str[2]
d["cancel"] = d["해제사유발생일"].fillna("-").str.strip().ne("-")
d["direct"] = d["거래유형"].fillna("-").str.contains("직거래")
key = ["시군구", "번지", "단지명", "전용면적(㎡)", "계약년월", "계약일", "거래금액(만원)", "층"]
d["dup"] = d.duplicated(key, keep="first") & ~d["cancel"]
q = {"원본 건수": n_raw, "해제 거래": int(d.cancel.sum()), "직거래": int(d.direct.sum()),
     "지번·면적·층·계약일·금액 중복": int(d.dup.sum()),
     "금액·면적 결측": int((d.price.isna() | d.area.isna()).sum()), "건축년도 결측": int(d.built.isna().sum()),
     "거래유형 기록 없음(-)": int(d["거래유형"].fillna("-").str.strip().eq("-").sum())}
d = d[~d.cancel & ~d.direct & ~d.dup & d.price.notna() & d.area.notna() & (d.ym <= LAST_FULL)].copy()
d["ppm2"] = d.price / d.area
d["age"] = d.ym.str[:4].astype(int) - d.built
# 그룹 IQR(구·연도·면적대) 밖 거래 비율: 지우지 않고 중위값으로 영향만 줄인다
d["area_bin"] = pd.cut(d.area, [0, 60, 85, 135, 1e4], labels=["~60", "60~85", "85~135", "135~"])
g = d.groupby(["gu", d.ym.str[:4], "area_bin"], observed=True).ppm2
q1, q3 = g.transform(lambda s: s.quantile(.25)), g.transform(lambda s: s.quantile(.75))
d["outlier"] = (d.ppm2 < q1 - 1.5 * (q3 - q1)) | (d.ppm2 > q3 + 1.5 * (q3 - q1))
q["가격 계산에 쓴 건수"] = len(d); q["그룹 IQR 밖 거래"] = int(d.outlier.sum())
pd.Series(q).to_csv(out / "quality_trades.csv", header=["값"])
d[["ym", "gu", "dong", "단지명", "area", "price", "ppm2", "age", "층"]].to_parquet(out / "trades_clean.parquet")

months = pd.period_range("2006-01", LAST_FULL, freq="M").astype(str)
def roll(level):
    """level(동 또는 구)×월: 직전 3개월(t-2..t) 계약의 ㎡당 중위가격, 건수, 구성 변수"""
    rows = []
    idx = {m: i for i, m in enumerate(months)}
    d["mi"] = d.ym.map(idx)
    for i, m in enumerate(months):
        w = d[(d.mi <= i) & (d.mi >= i - 2)]
        a = w.groupby(level).agg(p=("ppm2", "median"), n=("ppm2", "size"), bldg_age=("age", "mean"),
                                 area_med=("area", "median"), n_cx=("단지명", "nunique"))
        a["ym"] = m; rows.append(a.reset_index())
    return pd.concat(rows, ignore_index=True)
dong = roll("dong"); gu = roll("gu")
full = pd.MultiIndex.from_product([sorted(d.dong.unique()), months], names=["dong", "ym"]).to_frame(index=False)
p = full.merge(dong, how="left", on=["dong", "ym"]); p["n"] = p.n.fillna(0)
p["gu"] = p.dong.str.split().str[0]
p["valid"] = p.n >= MIN_N
p.loc[~p.valid, "p"] = np.nan
p = p.sort_values(["dong", "ym"]).reset_index(drop=True)
gb = p.groupby("dong")
sh = lambda col, k: gb[col].shift(k)
p["ret_6m"] = sh("p", -H) / p.p - 1                      # P(t+6)/P(t)-1, 창이 겹치지 않는다
p["drop_6m"] = np.where(p.ret_6m.notna(), (p.ret_6m <= DROP).astype(float), np.nan)
# 예측 변수는 한 달 전 계약분까지만 쓴다(t-1 기준)
p["p_lag1"] = sh("p", 1)
p["ret_lag3"] = sh("p", 1) / sh("p", 4) - 1
p["ret_lag12"] = sh("p", 1) / sh("p", 13) - 1
p["trade_cnt_3m"] = sh("n", 1)
p["trade_chg12"] = sh("n", 1) / sh("n", 13).replace(0, np.nan) - 1
for c in ["bldg_age", "area_med", "n_cx"]: p[c] = sh(c, 1)
gu = gu.sort_values(["gu", "ym"]); gg = gu.groupby("gu")
gu["gu_ret_lag3"] = gg.p.shift(1) / gg.p.shift(4) - 1
gu["gu_ret_lag12"] = gg.p.shift(1) / gg.p.shift(13) - 1
p = p.merge(gu[["gu", "ym", "gu_ret_lag3", "gu_ret_lag12"]], on=["gu", "ym"], how="left")
p["price_rank"] = p.groupby("ym").p_lag1.rank(pct=True)   # 그 달 서울 동네 중 가격 분위
r = pd.read_csv(rate_csv); r["rate_chg6"] = r.base_rate - r.base_rate.shift(6)
p = p.merge(r, on="ym", how="left")
p.to_parquet(out / "panel.parquet")
ok = p[p.drop_6m.notna()]
print(pd.Series(q).to_string()); print()
print("법정동", p.dong.nunique(), "| 동×월", len(p), "| 가격 산출(10건 이상)", int(p.valid.sum()), f"({p.valid.mean():.1%})", "| 목표 변수 있음", len(ok))
print("기간", ok.ym.min(), "~", ok.ym.max(), "| 전체 하락 비율", f"{ok.drop_6m.mean():.1%}")
y = ok.assign(y=ok.ym.str[:4]).groupby("y").agg(동월=("drop_6m", "size"), 하락비율=("drop_6m", "mean"), 변동률중앙=("ret_6m", "median"))
print(y.round(3).to_string())
