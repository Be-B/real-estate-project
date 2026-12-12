"""PoC 그림. 사용: python 07_figures.py <proc 폴더> <out 폴더>"""
import sys, pathlib, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
proc, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
plt.rcParams.update({"font.family": "AppleGothic", "axes.unicode_minus": False, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#cccccc", "axes.labelcolor": "#666666", "xtick.color": "#666666", "ytick.color": "#666666",
                     "text.color": "#191919", "axes.grid": True, "axes.axisbelow": True, "grid.color": "#eeeeee", "grid.linewidth": .8, "font.size": 10, "figure.dpi": 150})
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#9c9c9c"
ms = pd.read_csv(out / "monthly.csv"); ms["t"] = pd.to_datetime(ms.ym)
# 1. 월별 하락 동네 비율, 순비관 지수, 기준금리 (같은 시간축의 작은 그림 세 개)
fig, ax = plt.subplots(3, 1, figsize=(9, 6.6), sharex=True)
for a, col, c, ttl in [(ax[0], "drop_share", BLUE, "이후 6개월에 3% 이상 내린 동네의 비율"), (ax[1], "news_neg_3m", ORANGE, "뉴스 순비관 지수 (3개월 평균, 높을수록 비관)"), (ax[2], "base_rate", AQUA, "기준금리 (%)")]:
    a.plot(ms.t, ms[col], color=c, lw=2); a.set_title(ttl, loc="left", fontsize=10.5); a.axvline(pd.Timestamp("2017-01-01"), color=GRAY, lw=1, ls=":")
ax[1].axhline(0, color="#cccccc", lw=1); ax[0].text(pd.Timestamp("2017-03-01"), ax[0].get_ylim()[1] * .9, "시험 구간 시작", color="#666666", fontsize=9)
fig.tight_layout(); fig.savefig(out / "fig1_timeseries.png"); plt.close(fig)
# 2. 연도별 하락 비율
by = pd.read_csv(out / "by_year.csv"); fig, a = plt.subplots(figsize=(9, 3.2))
a.bar(by.year, by.하락비율, color=BLUE, width=.7); a.set_xticks(by.year); a.set_xticklabels(by.year, rotation=45)
a.set_title("연도별 하락 동·달 비율 (목표 변수 drop_6m 평균)", loc="left", fontsize=10.5); a.grid(axis="x", visible=False)
fig.tight_layout(); fig.savefig(out / "fig2_drop_by_year.png"); plt.close(fig)
# 3. 모델 비교: 텍스트 추가 전후 PR-AUC
tab = pd.read_csv(out / "model_compare.csv", index_col=0)
names = ["로지스틱", "랜덤포레스트", "XGBoost"]; sets = [x for x in ["가격·금리·동네", "+논조", "+논조·토픽", "+논조·토픽·정책", "+LLM 분류"] if f"로지스틱 | {x}" in tab.index]; cols = [BLUE, ORANGE, AQUA, "#f2a600", "#ee7fac"]
fig, a = plt.subplots(figsize=(9, 3.8)); w = .155
for j, (s, c) in enumerate(zip(sets, cols)):
    v = [tab.PR_AUC[f"{n} | {s}"] for n in names]; x = np.arange(3) + (j - (len(sets) - 1) / 2) * (w + .012)
    a.bar(x, v, w, color=c, label=s)
    for xi, vi in zip(x, v): a.text(xi, vi + .004, f"{vi:.3f}", ha="center", fontsize=6.8, color="#191919")
base, rule = tab.PR_AUC["항상 하락 없음"], tab.PR_AUC["단순 규칙(직전 3개월 하락)"]
a.axhline(base, color=GRAY, lw=1, ls="--"); a.text(2.47, base + .004, f"하락 비율 {base:.3f}", ha="right", fontsize=8.5, color="#666666")
a.axhline(rule, color=GRAY, lw=1, ls=":"); a.text(2.47, rule - .016, f"단순 규칙 {rule:.3f}", ha="right", fontsize=8.5, color="#666666")
a.set_xticks(range(3)); a.set_xticklabels(names); a.grid(axis="x", visible=False); a.legend(frameon=False, ncol=5, loc="upper left", fontsize=8)
a.set_ylim(0, max(tab.PR_AUC.max() * 1.25, .3)); a.set_title("시험 구간(2017~2025) PR-AUC: 텍스트 변수 추가 전후", loc="left", fontsize=10.5)
fig.tight_layout(); fig.savefig(out / "fig3_model_compare.png"); plt.close(fig)
# 4. 토픽 비중 추이
tx = pd.read_csv(proc / "text_monthly.csv"); tx["t"] = pd.to_datetime(tx.ym); tp = pd.read_csv(proc / "lda_topics.csv", index_col=0)
T = [c for c in tx.columns if c.startswith("topic_")]; fig, ax = plt.subplots(len(T) // 2, 2, figsize=(9, 7), sharex=True, sharey=True)
for a, c in zip(ax.ravel(), T):
    a.plot(tx.t, tx[c].rolling(3).mean(), color=BLUE, lw=1.6); a.set_title(c.replace("topic_", "토픽 ") + ": " + " ".join(tp.iloc[int(c[-1]) - 1, 0].split()[:5]), loc="left", fontsize=9)
fig.suptitle("뉴스 토픽 비중 (월별, 3개월 평균)", x=.01, ha="left", fontsize=10.5); fig.tight_layout(); fig.savefig(out / "fig4_topics.png"); plt.close(fig)
# 5. ④ 보정 곡선과 구간별 잔차
cal = pd.read_csv(out / "logit_calibration.csv"); fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))
ax[0].plot([0, .6], [0, .6], color=GRAY, lw=1, ls="--"); ax[0].plot(cal.예측확률, cal.실제하락비율, color=BLUE, lw=2, marker="o", ms=6)
ax[0].set_xlabel("예측 확률 (10개 구간 평균)"); ax[0].set_ylabel("실제 하락 비율"); ax[0].set_title("보정 곡선: 점선에 가까울수록 확률이 맞다", loc="left", fontsize=10.5)
rmn = pd.read_csv(out / "logit_resid_by_month.csv"); rmn["t"] = pd.to_datetime(rmn.ym)
ax[1].axhline(0, color="#cccccc", lw=1); ax[1].plot(rmn.t, rmn.잔차평균, color=BLUE, lw=1.6); ax[1].set_title("월별 평균 잔차 (실제 - 예측)", loc="left", fontsize=10.5); import matplotlib.dates as mdates; ax[1].xaxis.set_major_locator(mdates.YearLocator(4)); ax[1].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
fig.tight_layout(); fig.savefig(out / "fig5_logit_diag.png"); plt.close(fig)
# 6. ⑤ 변수 중요도
NM = {"ret_lag3": "동네 직전 3개월 변동률", "ret_lag12": "동네 직전 12개월 변동률", "gu_ret_lag3": "구 직전 3개월 변동률", "gu_ret_lag12": "구 직전 12개월 변동률", "log_cnt": "거래 건수", "trade_chg12": "거래 건수 1년 증감", "bldg_age": "건축 연수", "area_med": "면적", "price_rank": "가격 분위", "base_rate": "기준금리", "rate_chg6": "기준금리 6개월 변동", "news_neg": "뉴스 순비관 지수", "news_neg_3m": "뉴스 순비관 지수(3개월)", "news_cnt_chg": "기사 수 증감", "policy_tight_3m": "규제 강화 발표 수", "policy_ease_3m": "규제 완화 발표 수", "policy_supply_3m": "공급 발표 수", "policy_net_3m": "강화 우세 지수", "policy_tight": "주요 강화 대책 여부", "policy_ease": "주요 완화 대책 여부"}
vi = pd.read_csv(out / "var_importance.csv", index_col=0).iloc[:, 0]; top = vi.head(12)[::-1]
lab = [NM.get(k, k.replace("topic_policy_", "정책 토픽 ").replace("topic_", "뉴스 토픽 ").replace("cl_", "동네 유형 ")) for k in top.index]
fig, a = plt.subplots(figsize=(9, 4)); a.barh(lab, top.values, color=BLUE, height=.6); a.grid(axis="y", visible=False)
for y_, v_ in enumerate(top.values): a.text(v_ + .0006, y_, f"{v_:.3f}", va="center", fontsize=8.5)
a.set_title("변수별 순열 중요도 상위 12 (XGBoost, 섞었을 때 PR-AUC 감소)", loc="left", fontsize=10.5); fig.tight_layout(); fig.savefig(out / "fig6_importance.png"); plt.close(fig)
# 7. ⑥ 동네 PCA 산점도
pc = pd.read_csv(out / "dong_pca.csv"); PAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
fig, a = plt.subplots(figsize=(7.5, 4.6))
for c, g in pc.groupby("cluster"): a.scatter(g.PC1, g.PC2, s=34, color=PAL[int(c) % 8], edgecolor="white", linewidth=.8, label=f"유형 {int(c)} ({len(g)}개 동)")
a.legend(frameon=False, fontsize=8.5, ncol=2, scatterpoints=1)
a.set_xlabel("주성분 1"); a.set_ylabel("주성분 2"); a.legend(frameon=False, fontsize=8.5, ncol=2); a.set_title("동네 특성의 주성분 2개와 K-means 군집", loc="left", fontsize=10.5)
fig.tight_layout(); fig.savefig(out / "fig7_dong_pca.png"); plt.close(fig)
print("그림 7개 저장")
