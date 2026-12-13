"""유튜브 월별 대표 점수로 템플릿 4.1 필수 기법 ①②④⑤⑥을 채운다 (2026-12-12).

사용자 지시(2026-12-12): 교수님 기획안 템플릿 4.1 체크리스트에서 유튜브 자료로 비어 있는 곳을 채운다.
③ 통계적 추론은 95·97번에서 했다. 여기서는 나머지 다섯 영역을 한다. 사후 분석이다.
모델 설정과 판정 규칙은 결과를 보기 전에 정했고 조정하지 않았다(트리 모델의 설정값도 고정).

① 전처리·품질: 점수가 빈 달의 종류와 분포, 빈 달이 시장 상황과 관련 있는지(결측 메커니즘), 이상치(1차·재채점 부호가 정반대인 영상) 처리와 민감도, 파생 변수.
② 탐색적 분석: 목표 변수(3개월 뒤 변화율) 분포, 월 평균 점수와 이후 지수 변화, 채널×월 점수, 채널별 점수 분포(세그먼트 비교).
④ 회귀 기준 모델: 이후 3개월 변화율 ~ 월 평균 점수 + 직전 추세(선형), 상승 여부 ~ 같은 입력(로지스틱). 계수·오즈비, VIF, 잔차 진단.
⑤ 트리·앙상블: 랜덤포레스트와 그래디언트 부스팅으로 3개월 뒤 방향 예측. 입력은 채널별 점수 + 직전 추세. 순차 검증. 순열 중요도.
⑥ 비지도학습: 달×채널 점수 행렬의 PCA, 달의 K-means 군집과 프로파일, 채널의 군집과 프로파일. 시드를 바꾼 안정성(ARI).

입력: reports/youtube_monthly/셀별_가격대조.csv, poc/data/datasets/youtube_monthly/monthly_claims.csv, poc/data/raw/weekly_index/
출력: reports/youtube_monthly/필수기법_유튜브.xlsx, 필수기법_유튜브.html, fig/*.png
실행: poc/.venv/bin/python -I poc/src/98_youtube_required_techniques.py
"""
import base64
import html
import importlib.util
import warnings
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import chi2_contingency, jarque_bera, spearmanr
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import adjusted_rand_score, roc_auc_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.diagnostic import acorr_ljungbox, het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson

warnings.filterwarnings('ignore')
POC = Path(__file__).resolve().parents[1]
YT = POC.parent / 'reports/youtube_monthly'
FIG = YT / 'fig'
DATA = POC / 'data/datasets/youtube_monthly'
_s = importlib.util.spec_from_file_location('m96', POC / 'src/96_youtube_model_validation.py')
m96 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(m96)
m95, m94, m90, m66 = m96.m95, m96.m95.m94, m96.m90, m96.m66
H, SEED = 3, 42
FIRST, LAST = '2020-01', '2026-04'
MIN_CH_MONTHS = 24          # 모델·PCA 입력으로 쓰는 채널의 최소 점수 달 수
MIN_TRAIN = 24              # 순차 검증에서 학습에 필요한 최소 달 수
MEASURES = m95.MEASURES
# 그림 색: dataviz 기준 팔레트(밝은 바탕). 상승은 붉은색, 하락은 푸른색, 보합은 회색.
BLUE, ORANGE, INK, INK2, GRID, AXIS = '#257de0', '#f47230', '#191919', '#666666', '#e7e7e7', '#c2c2c2'
DIV = {-2.0: '#1b64be', -1.0: '#84b9f3', 0.0: '#dcdcdc', 1.0: '#f2a3a3', 2.0: '#dc3c3d'}
plt.rcParams.update({'font.family': 'AppleGothic', 'axes.unicode_minus': False, 'figure.facecolor': 'white', 'axes.facecolor': 'white', 'axes.edgecolor': AXIS,
                     'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2, 'text.color': INK, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6, 'axes.axisbelow': True, 'font.size': 10, 'axes.titlesize': 11, 'axes.titleweight': 'bold',
                     'axes.titlelocation': 'left', 'savefig.dpi': 160, 'savefig.bbox': 'tight'})


def r1(v, k=1):
    return None if v is None or pd.isna(v) else round(float(v), k)


def boot_diff(rows, stat, rng, L=None):
    lo, hi, _ = m66.block_boot(rows, stat, max(H, 3) if L is None else L, rng)
    return (None, None) if pd.isna(lo) else (lo, hi)


# ============================================================ 자료
def load():
    d, cells = m95.all_rows()
    claims = pd.read_csv(DATA / 'monthly_claims.csv', dtype={'ym': str})
    claims['s5'] = claims.score.map(m90.five)
    claims['s5_2'] = claims.score2.map(m90.five)
    months = [str(p) for p in pd.period_range(FIRST, LAST, freq='M')]
    idx = m94.monthly_index()
    order = [c for c in m90.CH_ORDER if c in set(cells.channel)]
    past = {name: pd.Series({ym: m94.change(s, m66.add_months(ym, -4), m66.add_months(ym, -1)) for ym in months}) for name, s in idx.items()}
    fut = d[d.h == H].drop_duplicates(['measure', 'ym']).pivot(index='ym', columns='measure', values='actual')
    futdir = d[d.h == H].drop_duplicates(['measure', 'ym']).pivot(index='ym', columns='measure', values='actual_dir')
    return d, cells, claims, months, order, past, fut, futdir


# ============================================================ ① 전처리·품질
def part1(cells, claims, months, order, past, d, rng):
    rows = []
    for ch in order:
        c = claims[claims.channel == ch].set_index('ym')
        first = c.index.min()
        for ym in months:
            if ym < first:
                st = '채널 시작 전'
            elif ym not in c.index:
                st = '후보 영상 없음'
            elif pd.isna(c.loc[ym, 'score']):
                st = '전망 없음(다 읽음)'
            else:
                st = '점수 있음'
            rows.append(dict(channel=ch, ym=ym, year=ym[:4], status=st))
    g = pd.DataFrame(rows)
    stat_tab = g.pivot_table(index='channel', columns='status', values='ym', aggfunc='count', fill_value=0).reindex(order)
    for c in ('점수 있음', '전망 없음(다 읽음)', '후보 영상 없음', '채널 시작 전'):
        if c not in stat_tab.columns:
            stat_tab[c] = 0
    stat_tab = stat_tab[['점수 있음', '전망 없음(다 읽음)', '후보 영상 없음', '채널 시작 전']]
    inr = g[g.status != '채널 시작 전'].assign(miss=lambda x: (x.status != '점수 있음').astype(int))
    stat_tab['시작 후 빈 달 비율(%)'] = (100 * inr.groupby('channel').miss.mean()).round(1).reindex(order)
    stat_tab = stat_tab.reset_index().rename(columns={'channel': '채널'})
    year_tab = (100 * inr.pivot_table(index='channel', columns='year', values='miss', aggfunc='mean')).round(1).reindex(order).reset_index().rename(columns={'channel': '채널'})

    # 결측 메커니즘: 빈 달이 시장 상황(직전 3개월 KB 지수 방향)과 관련 있는가
    inr = inr.assign(past=inr.ym.map(past['KB 지수']))
    inr = inr.dropna(subset=['past']).assign(down=lambda x: (x.past < 0).astype(int))
    mech = []
    for label, sub in [('전 채널', inr)] + [(ch, inr[inr.channel == ch]) for ch in order]:
        dn, up = sub[sub.down == 1], sub[sub.down == 0]
        row = dict(대상=label, 하락추세_달수=len(dn), 하락추세_빈달_pct=r1(100 * dn.miss.mean()) if len(dn) else None, 상승추세_달수=len(up), 상승추세_빈달_pct=r1(100 * up.miss.mean()) if len(up) else None)
        if len(dn) and len(up):
            row['차이_pp'] = r1(100 * (dn.miss.mean() - up.miss.mean()))
            per = sub.assign(a=sub.miss * sub.down, b=sub.down, c=sub.miss * (1 - sub.down), e=1 - sub.down).groupby('ym')[['a', 'b', 'c', 'e']].sum()
            lo, hi = boot_diff({m: per.loc[m].to_numpy(float) for m in per.index}, lambda s: s[0] / s[1] - s[2] / s[3] if s[1] > 0 and s[3] > 0 else np.nan, rng, 3)
            row.update(lo=r1(100 * lo) if lo is not None else None, hi=r1(100 * hi) if hi is not None else None)
            tab = pd.crosstab(sub.down, sub.miss)
            row['카이제곱_p'] = round(chi2_contingency(tab)[1], 4) if tab.shape == (2, 2) and tab.to_numpy().min() >= 1 else None
            row['판정'] = '판단 불가' if lo is None else '하락 추세일 때 더 많이 빔' if lo > 0 else '상승 추세일 때 더 많이 빔' if hi < 0 else '구분 불가'
        mech.append(row)
    mech = pd.DataFrame(mech)

    # 이상치: 1차와 재채점의 부호가 정반대인 영상
    sc = claims[claims.s5.notna()]
    opp = sc[sc.s5_2.notna() & (np.sign(sc.s5) * np.sign(sc.s5_2) < 0)]
    out_tab = pd.DataFrame({'채널': order, '점수 있는 달': [int((sc.channel == ch).sum()) for ch in order],
                            '재채점과 부호가 정반대': [int((opp.channel == ch).sum()) for ch in order],
                            '원점수 절댓값 4 이상': [int(((sc.channel == ch) & (sc.score.abs() >= 4)).sum()) for ch in order]})
    key = set(zip(opp.channel, opp.ym))
    sens = []
    for mname in MEASURES:
        x = d[(d.measure == mname) & (d.h == H) & d.actual_dir.isin(['U', 'D'])]
        for label, sub in (('전부', x), ('부호 정반대 영상 제외', x[[(c, y) not in key for c, y in zip(x.channel, x.ym)]])):
            sens.append(dict(가격기준=mname, 표본=label, 셀=len(sub), 유튜브_적중_pct=r1(100 * (sub.pred == sub.actual_dir).mean()), 항상상승_pct=r1(100 * (sub.actual_dir == 'U').mean())))
    sens = pd.DataFrame(sens)
    derived = pd.DataFrame({'파생 변수': ['점수(-2 ~ +2)', '전망 방향', '월 평균 점수', '의견 갈림', '상승 전망 비율', '직전 추세'],
                            '만드는 법': ['AI가 매긴 -5 ~ +5 원점수를 ±1·±2 → ±1, ±3 ~ ±5 → ±2, 0 → 0으로 묶음', '점수 +1 이상 상승, -1 이하 하락, 0 보합',
                                      '그 달에 점수가 있는 채널들의 점수 평균(채널 3곳 이상인 달)', '그 달 채널 점수의 표준편차', '그 달 채널 중 상승 전망을 낸 비율',
                                      '전망한 달 직전 3개월(t-4월 → t-1월)의 가격 변화율'],
                            '쓰는 곳': ['모든 분석', '적중률(95번)', '②④⑥과 96·97번', '② 변수 관계', '② 변수 관계', '기준선, ④⑤의 입력']})
    return dict(stat=stat_tab, year=year_tab, mech=mech, out=out_tab, sens=sens, derived=derived, grid=g)


# ============================================================ ② EDA와 그림
def month_table(cells, months, past, fut):
    w = cells.pivot(index='ym', columns='channel', values='score').reindex(months)
    m = pd.DataFrame({'ym': months, '채널수': w.notna().sum(axis=1).to_numpy(), '월평균점수': w.mean(axis=1).to_numpy(), '의견갈림': w.std(axis=1).to_numpy(),
                      '상승전망비율': ((w > 0).sum(axis=1) / w.notna().sum(axis=1)).to_numpy()})
    for name in ('부동산원 지수', 'KB 지수'):
        m[f'{name} 직전3개월'] = m.ym.map(past[name])
    for name in MEASURES:
        m[f'{name} 이후변화율'] = m.ym.map(fut[name]) if name in fut.columns else np.nan
    return m, w


def part2(cells, months, order, past, fut):
    FIG.mkdir(parents=True, exist_ok=True)
    m, w = month_table(cells, months, past, fut)
    mm = m[m.채널수 >= 3]
    # 목표 변수 분포
    tgt = []
    for name in MEASURES:
        v = m[f'{name} 이후변화율'].dropna()
        tgt.append(dict(가격기준=name, 달=len(v), 평균=r1(v.mean(), 2), 중앙값=r1(v.median(), 2), 표준편차=r1(v.std(), 2), 최소=r1(v.min(), 2), 최대=r1(v.max(), 2),
                        오른달_pct=r1(100 * (v > 0).mean()), 보합_1pct이내_pct=r1(100 * (v.abs() < 1).mean())))
    tgt = pd.DataFrame(tgt)
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.0), sharey=True)
    for ax, name in zip(axes, MEASURES):
        v = m[f'{name} 이후변화율'].dropna()
        ax.hist(v, bins=np.arange(-14, 15, 1), color=BLUE, edgecolor='white', linewidth=1.2)
        ax.axvline(0, color=AXIS, linewidth=1)
        ax.set_title(name)
        ax.set_xlabel('3개월 뒤 변화율(%)')
        ax.text(0.98, 0.95, f'오른 달 {100 * (v > 0).mean():.0f}%\n중앙값 {v.median():+.1f}%', transform=ax.transAxes, ha='right', va='top', color=INK2, fontsize=9)
        ax.grid(axis='x', visible=False)
    axes[0].set_ylabel('달 수')
    fig.suptitle('목표 변수 분포: 서울 아파트 가격의 3개월 뒤 변화율 (2020-01 ~ 2026-04 출발)', x=0.01, ha='left', fontsize=12, fontweight='bold')
    fig.savefig(FIG / '그림1_목표변수_분포.png')
    plt.close(fig)

    # 월 평균 점수와 이후 지수 변화 (축을 겹치지 않고 위아래로 나눔)
    x = pd.PeriodIndex(mm.ym, freq='M').to_timestamp()
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 5.2), sharex=True, gridspec_kw={'height_ratios': [1, 1]})
    a1.plot(x, mm.월평균점수, color=BLUE, linewidth=2)
    a1.axhline(0, color=AXIS, linewidth=1)
    a1.set_ylabel('월 평균 점수 (-2 ~ +2)')
    a1.set_title('유튜브 채널들의 월 평균 점수 (채널 3곳 이상인 달)')
    a2.plot(x, mm['부동산원 지수 이후변화율'], color=BLUE, linewidth=2, label='부동산원 지수')
    a2.plot(x, mm['KB 지수 이후변화율'], color=ORANGE, linewidth=2, label='KB 지수')
    a2.axhline(0, color=AXIS, linewidth=1)
    a2.set_ylabel('이후 3개월 변화율(%)')
    a2.set_title('그 달에서 3개월 뒤까지 서울 아파트 매매지수 변화율')
    a2.legend(frameon=False, loc='upper right', ncol=2)
    for ax in (a1, a2):
        ax.axvspan(pd.Timestamp('2022-02-01'), pd.Timestamp('2023-04-30'), color='#f3f3f3', zorder=0)
        ax.grid(axis='x', visible=False)
    a1.text(pd.Timestamp('2022-02-15'), a1.get_ylim()[1], '급락기', va='top', color=INK2, fontsize=9)
    fig.savefig(FIG / '그림2_월평균점수와_지수.png')
    plt.close(fig)

    # 채널 x 월 점수
    ordm = sorted(order, key=lambda c: -cells[cells.channel == c].score.mean())
    fig, ax = plt.subplots(figsize=(13, 0.42 * len(ordm) + 1.6))
    for i, ch in enumerate(ordm):
        s = w[ch] if ch in w.columns else pd.Series(index=months, dtype=float)
        for j, ym in enumerate(months):
            v = s.get(ym)
            if not pd.isna(v):
                ax.add_patch(plt.Rectangle((j + 0.04, i + 0.06), 0.92, 0.88, color=DIV[float(v)], linewidth=0))
    ax.set_xlim(0, len(months))
    ax.set_ylim(len(ordm), 0)
    ax.set_yticks(np.arange(len(ordm)) + 0.5)
    ax.set_yticklabels(ordm)
    ticks = [j for j, ym in enumerate(months) if ym.endswith('-01')]
    ax.set_xticks([t + 0.5 for t in ticks])
    ax.set_xticklabels([months[t][:4] for t in ticks])
    ax.grid(False)
    ax.tick_params(length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=DIV[k]) for k in (-2.0, -1.0, 0.0, 1.0, 2.0)]
    ax.legend(handles, ['강한 하락 -2', '약한 하락 -1', '보합 0', '약한 상승 +1', '강한 상승 +2'], frameon=False, ncol=5, loc='lower left', bbox_to_anchor=(0, 1.0), handlelength=1.2)
    ax.set_title('채널 × 월 전망 점수 (빈 칸은 점수 없음. 위쪽일수록 평균 점수가 높은 채널)', pad=26)
    fig.savefig(FIG / '그림3_채널별_월별_점수.png')
    plt.close(fig)

    # 채널별 점수 분포(세그먼트 비교)
    dist = cells.pivot_table(index='channel', columns='score', values='ym', aggfunc='count', fill_value=0).reindex(ordm)
    for k in (-2.0, -1.0, 0.0, 1.0, 2.0):
        if k not in dist.columns:
            dist[k] = 0
    dist = dist[[-2.0, -1.0, 0.0, 1.0, 2.0]]
    share = dist.div(dist.sum(axis=1), axis=0) * 100
    fig, ax = plt.subplots(figsize=(10, 0.42 * len(ordm) + 1.4))
    left = np.zeros(len(ordm))
    for k in (-2.0, -1.0, 0.0, 1.0, 2.0):
        ax.barh(np.arange(len(ordm)), share[k].to_numpy(), left=left, color=DIV[k], edgecolor='white', linewidth=2, height=0.62)
        left += share[k].to_numpy()
    ax.set_yticks(np.arange(len(ordm)))
    ax.set_yticklabels([f'{c} ({int(dist.loc[c].sum())}개월)' for c in ordm])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel('점수 있는 달 가운데 비율(%)')
    ax.grid(axis='y', visible=False)
    ax.legend(handles, ['강한 하락 -2', '약한 하락 -1', '보합 0', '약한 상승 +1', '강한 상승 +2'], frameon=False, ncol=5, loc='lower left', bbox_to_anchor=(0, 1.0), handlelength=1.2)
    ax.set_title('채널별 전망 점수 분포', pad=26)
    fig.savefig(FIG / '그림4_채널별_점수분포.png')
    plt.close(fig)
    dist_tab = dist.copy()
    dist_tab.columns = ['강한 하락', '약한 하락', '보합', '약한 상승', '강한 상승']
    dist_tab['평균 점수'] = [round(cells[cells.channel == c].score.mean(), 2) for c in ordm]
    dist_tab = dist_tab.reset_index().rename(columns={'channel': '채널'})

    # 구간별 채널 평균 점수
    ph = cells.assign(phase=cells.ym.map(m90.phase)).pivot_table(index='channel', columns='phase', values='score', aggfunc='mean').round(2).reindex(ordm).reset_index().rename(columns={'channel': '채널'})
    # 주요 변수 관계(순위 상관)
    cols = ['월평균점수', '의견갈림', '상승전망비율', 'KB 지수 직전3개월', '부동산원 지수 이후변화율', 'KB 지수 이후변화율', '같은 단지·면적 짝 이후변화율', '구 중위가 평균 이후변화율']
    corr = mm[cols].corr(method='spearman').round(2).reset_index().rename(columns={'index': '변수'})
    return dict(target=tgt, dist=dist_tab, phase=ph, corr=corr, month=m, wide=w)


# ============================================================ ④ 회귀 기준 모델
def part4(d):
    coef_rows, diag_rows = [], []
    for mname in MEASURES:
        x, feats = m96.frame(d, mname, H)
        g = x.groupby('ym').agg(score=('score', 'mean'), n=('score', 'size'), actual=('actual', 'first'), actual_dir=('actual_dir', 'first'),
                                **{f: (f, 'first') for f in feats}).reset_index()
        g = g[g.n >= 3].sort_values('ym')
        names = ['월 평균 점수'] + [f'직전 추세: {mname if f == "own" else f}' for f in feats]
        X = g[['score'] + feats].to_numpy(float)
        Xc = sm.add_constant(X)
        fit = sm.OLS(g.actual.to_numpy(float), Xc).fit(cov_type='HAC', cov_kwds={'maxlags': max(H, 3)})
        ci = fit.conf_int()
        for i, nm in enumerate(names, start=1):
            coef_rows.append(dict(가격기준=mname, 모델='선형회귀', 변수=nm, 계수=round(fit.params[i], 3), lo=round(ci[i][0], 3), hi=round(ci[i][1], 3), p=round(fit.pvalues[i], 4),
                                  VIF=round(variance_inflation_factor(Xc, i), 2), 오즈비=None, 오즈비_lo=None, 오즈비_hi=None))
        res = fit.resid
        lb = acorr_ljungbox(res, lags=[3], return_df=True)
        bp = het_breuschpagan(res, Xc)
        diag_rows.append(dict(가격기준=mname, 달=len(g), R2=round(fit.rsquared, 3), 잔차_1개월_자기상관=round(float(pd.Series(res).autocorr(1)), 2), Durbin_Watson=round(durbin_watson(res), 2),
                              LjungBox_p=round(float(lb.lb_pvalue.iloc[0]), 4), 정규성_JarqueBera_p=round(float(jarque_bera(res)[1]), 4), 등분산_BreuschPagan_p=round(float(bp[1]), 4)))
        # 로지스틱: 오른 달(1)과 내린 달(0)
        gl = g[g.actual_dir.isin(['U', 'D'])]
        y = (gl.actual_dir == 'U').astype(float).to_numpy()
        try:
            lf = sm.Logit(y, sm.add_constant(gl[['score'] + feats].to_numpy(float))).fit(disp=0, maxiter=200)
            lci = lf.conf_int()
            ok = bool(lf.mle_retvals.get('converged', False)) and np.all(np.abs(lf.params) < 30)
            for i, nm in enumerate(names, start=1):
                coef_rows.append(dict(가격기준=mname, 모델='로지스틱' if ok else '로지스틱(수렴 불안정)', 변수=nm, 계수=round(lf.params[i], 3), lo=round(lci[i][0], 3), hi=round(lci[i][1], 3),
                                      p=round(lf.pvalues[i], 4), VIF=None, 오즈비=round(float(np.exp(lf.params[i])), 2), 오즈비_lo=round(float(np.exp(lci[i][0])), 2), 오즈비_hi=round(float(np.exp(lci[i][1])), 2)))
        except Exception as e:
            coef_rows.append(dict(가격기준=mname, 모델='로지스틱(추정 실패: 완전 분리)', 변수='월 평균 점수'))
    return dict(coef=pd.DataFrame(coef_rows), diag=pd.DataFrame(diag_rows))


# ============================================================ ⑤ 트리·앙상블
def part5(d, cells, months, rng):
    scored = cells.groupby('channel').size()
    chans = [c for c in m90.CH_ORDER if scored.get(c, 0) >= MIN_CH_MONTHS]
    w = cells.pivot(index='ym', columns='channel', values='score').reindex(months)[chans].fillna(0.0)     # 점수 없는 달은 0(보합)으로 채운다
    res, imp_rows = [], []
    for mname in MEASURES:
        x, feats = m96.frame(d, mname, H)
        mt = x.drop_duplicates('ym').set_index('ym')[['actual', 'actual_dir'] + feats]
        tnames = [f'직전 추세: {mname if f == "own" else f}' for f in feats]
        tab = w.join(mt, how='inner')
        tab = tab[tab.actual_dir.isin(['U', 'D'])].sort_index()
        X = tab[chans + feats].to_numpy(float)
        y = (tab.actual_dir == 'U').astype(int).to_numpy()
        yms = list(tab.index)
        names = [f'점수: {c}' for c in chans] + tnames
        nt = len(feats)
        preds = {k: [] for k in ('로지스틱(추세만)', '로지스틱(추세+점수)', '랜덤포레스트', '그래디언트 부스팅')}
        test_idx, models = [], {'랜덤포레스트': [], '그래디언트 부스팅': []}
        for i, t in enumerate(yms):
            tr = [j for j, u in enumerate(yms) if u <= m66.add_months(t, -H)]
            if len(tr) < MIN_TRAIN or len(set(y[tr])) < 2:
                continue
            test_idx.append(i)
            sc = StandardScaler().fit(X[tr])
            Xs, xs = sc.transform(X[tr]), sc.transform(X[[i]])
            preds['로지스틱(추세만)'].append(LogisticRegression(max_iter=1000).fit(Xs[:, -nt:], y[tr]).predict_proba(xs[:, -nt:])[0, 1])
            preds['로지스틱(추세+점수)'].append(LogisticRegression(max_iter=1000).fit(Xs, y[tr]).predict_proba(xs)[0, 1])
            rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=SEED).fit(X[tr], y[tr])
            gb = GradientBoostingClassifier(n_estimators=100, max_depth=2, learning_rate=0.1, random_state=SEED).fit(X[tr], y[tr])
            preds['랜덤포레스트'].append(rf.predict_proba(X[[i]])[0, 1])
            preds['그래디언트 부스팅'].append(gb.predict_proba(X[[i]])[0, 1])
            models['랜덤포레스트'].append(rf)
            models['그래디언트 부스팅'].append(gb)
        if not test_idx:
            continue
        yt = y[test_idx]
        tm = [yms[i] for i in test_idx]
        base = dict(가격기준=mname, 평가_달=len(yt), 평가_첫달=tm[0], 평가_끝달=tm[-1], 오른달=int(yt.sum()), 내린달=int((1 - yt).sum()), 입력_채널수=len(chans))
        up_acc = yt.mean()
        for k, p in preds.items():
            p = np.array(p)
            hit = ((p > 0.5).astype(int) == yt).astype(float)
            tpr = hit[yt == 1].mean() if yt.sum() else np.nan
            tnr = hit[yt == 0].mean() if (1 - yt).sum() else np.nan
            rows = {m: np.array([hit[j], float(yt[j]), 1.0]) for j, m in enumerate(tm)}
            lo, hi = boot_diff(rows, lambda s: (s[0] - s[1]) / s[2] if s[2] > 0 else np.nan, rng)
            res.append(dict(**base, 모델=k, 적중률_pct=r1(100 * hit.mean()), 항상상승_pct=r1(100 * up_acc), 차이_pp=r1(100 * (hit.mean() - up_acc)), lo=r1(100 * lo) if lo is not None else None,
                            hi=r1(100 * hi) if hi is not None else None, 판정='판단 불가' if lo is None else '항상 상승보다 높음' if lo > 0 else '항상 상승보다 낮음' if hi < 0 else '구분 불가',
                            균형적중률_pct=r1(100 * np.nanmean([tpr, tnr])), AUC=round(roc_auc_score(yt, p), 3) if 0 < yt.sum() < len(yt) else None, Brier=round(float(np.mean((p - yt) ** 2)), 4)))
        # 순열 중요도(평가 달 기준): 한 입력을 다른 달의 값과 섞었을 때 Brier 점수가 얼마나 나빠지는가
        Xt = X[test_idx]
        prng = np.random.default_rng(SEED)
        R = 20
        groups = [(n, [j]) for j, n in enumerate(names)] + [('(채널 점수 전부)', list(range(len(chans)))), ('(직전 추세 전부)', list(range(len(chans), len(names))))]
        for k, mods in models.items():
            base_b = np.mean((np.array(preds[k]) - yt) ** 2)
            for gname, cols in groups:
                inc = np.zeros(R)
                perms = [prng.permutation(len(Xt)) for _ in range(R)]
                for j, mod in enumerate(mods):
                    Z = np.repeat(Xt[[j]], R, axis=0)
                    for r in range(R):
                        Z[r, cols] = Xt[perms[r][j], cols]
                    inc += (mod.predict_proba(Z)[:, 1] - yt[j]) ** 2
                inc = inc / len(mods) - base_b
                imp_rows.append(dict(가격기준=mname, 모델=k, 입력=gname, 중요도_평균=round(float(inc.mean()), 4), 중요도_표준편차=round(float(inc.std()), 4),
                                     뚜렷함='예' if inc.mean() > 2 * inc.std() and inc.mean() > 0 else '아니오'))
    res, imp = pd.DataFrame(res), pd.DataFrame(imp_rows)
    # 중요도 그림: KB 지수, 두 모델
    if len(imp):
        sub = imp[(imp.가격기준 == 'KB 지수') & ~imp.입력.str.startswith('(')]
        order_in = sub[sub.모델 == '랜덤포레스트'].sort_values('중요도_평균', ascending=True).입력.tolist()
        fig, axes = plt.subplots(1, 2, figsize=(11, 0.34 * len(order_in) + 1.6), sharey=True)
        for ax, k in zip(axes, ('랜덤포레스트', '그래디언트 부스팅')):
            s = sub[sub.모델 == k].set_index('입력').reindex(order_in)
            ax.barh(np.arange(len(order_in)), s.중요도_평균, xerr=s.중요도_표준편차, color=BLUE, height=0.6, error_kw=dict(ecolor=INK2, elinewidth=1, capsize=2))
            ax.axvline(0, color=AXIS, linewidth=1)
            ax.set_title(k)
            ax.set_xlabel('섞었을 때 Brier 점수 증가(클수록 중요)')
            ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5))
            ax.grid(axis='y', visible=False)
        axes[0].set_yticks(np.arange(len(order_in)))
        axes[0].set_yticklabels(order_in)
        fig.suptitle('순열 중요도: KB 지수 3개월 뒤 방향 예측 (막대 = 평균, 선 = 표준편차)', x=0.01, ha='left', fontsize=12, fontweight='bold')
        fig.savefig(FIG / '그림5_순열중요도.png')
        plt.close(fig)
    return dict(res=res, imp=imp, chans=chans)


# ============================================================ ⑥ 비지도학습
def part6(cells, months, order, past, fut, futdir):
    scored = cells.groupby('channel').size()
    chans = [c for c in m90.CH_ORDER if scored.get(c, 0) >= MIN_CH_MONTHS]
    w = cells.pivot(index='ym', columns='channel', values='score').reindex(months)[chans]
    w = w[w.notna().sum(axis=1) >= 3]
    Z = (w - w.mean()).fillna(0.0)                       # 채널마다 자기 평균을 빼고(늘 상승·늘 하락 성향 제거), 빈 달은 그 채널 평균으로 둔다
    pca = PCA(n_components=min(5, len(chans)), random_state=SEED).fit(Z)
    pcs = pca.transform(Z)
    if np.corrcoef(pcs[:, 0], w.mean(axis=1))[0, 1] < 0:   # 1축의 부호를 '점수가 높을수록 +'로 맞춘다
        pcs[:, 0] *= -1
        pca.components_[0] *= -1
    var = pd.DataFrame({'주성분': [f'{i + 1}축' for i in range(pca.n_components_)], '설명한 변동 비율(%)': (100 * pca.explained_variance_ratio_).round(1),
                        '누적(%)': (100 * pca.explained_variance_ratio_.cumsum()).round(1)})
    load = pd.DataFrame({'채널': chans, '1축 적재값': pca.components_[0].round(2), '2축 적재값': pca.components_[1].round(2)})
    # [결과를 본 뒤 추가] 처음 PCA의 1축이 점수 변동이 큰 채널 하나에 쏠렸다. 채널마다 표준편차로 나눈 PCA와 채널끼리의 순위 상관을 함께 낸다.
    Zs = ((w - w.mean()) / w.std()).fillna(0.0)
    pca_s = PCA(n_components=min(5, len(chans)), random_state=SEED).fit(Zs)
    if np.corrcoef(pca_s.transform(Zs)[:, 0], w.mean(axis=1))[0, 1] < 0:
        pca_s.components_[0] *= -1
    var['표준화: 설명한 변동 비율(%)'] = (100 * pca_s.explained_variance_ratio_).round(1)
    load['표준화: 1축 적재값'] = pca_s.components_[0].round(2)
    load['표준화: 2축 적재값'] = pca_s.components_[1].round(2)
    chcorr = w.corr(method='spearman', min_periods=12).round(2).reset_index().rename(columns={'channel': '채널'})
    pc1 = pd.Series(pcs[:, 0], index=w.index)
    rel = [dict(비교='1축 점수 대 월 평균 점수', 순위상관=round(spearmanr(pc1, w.mean(axis=1))[0], 2), 달=len(pc1))]
    for name in ('부동산원 지수', 'KB 지수', '같은 단지·면적 짝', '구 중위가 평균'):
        f = fut[name].reindex(w.index) if name in fut.columns else pd.Series(index=w.index, dtype=float)
        k = f.notna()
        rel.append(dict(비교=f'1축 점수 대 {name} 이후 변화율', 순위상관=round(spearmanr(pc1[k], f[k])[0], 2), 달=int(k.sum())))
    rel = pd.DataFrame(rel)

    # 달의 군집
    sil = []
    for k in range(2, 6):
        lab = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit_predict(Z)
        ari = np.mean([adjusted_rand_score(lab, KMeans(n_clusters=k, n_init=1, random_state=s).fit_predict(Z)) for s in range(20)])
        sil.append(dict(K=k, 실루엣=round(silhouette_score(Z, lab), 3), 시드간_ARI=round(float(ari), 3)))
    sil = pd.DataFrame(sil)
    K = int(sil.sort_values('실루엣', ascending=False).K.iloc[0])
    lab = KMeans(n_clusters=K, n_init=20, random_state=SEED).fit_predict(Z)
    prof = []
    raw_mean = w.mean(axis=1)
    for c in sorted(set(lab), key=lambda c: raw_mean[lab == c].mean()):
        ms = w.index[lab == c]
        row = dict(군집=None, 달=len(ms), 월평균점수=round(raw_mean[lab == c].mean(), 2), 직전3개월_KB=round(past['KB 지수'].reindex(ms).mean(), 2))
        for name in ('부동산원 지수', 'KB 지수'):
            f = fut[name].reindex(ms).dropna()
            row[f'{name}_이후변화율_평균'] = round(f.mean(), 2) if len(f) else None
            row[f'{name}_이후_오른달_pct'] = r1(100 * (f > 0).mean()) if len(f) else None
        ph = pd.Series([m90.phase(m) for m in ms]).value_counts()
        row['많이 속한 구간'] = ', '.join(f'{k} {v}개월' for k, v in ph.head(2).items())
        row['기간'] = f'{ms.min()} ~ {ms.max()}'
        prof.append(row)
    prof = pd.DataFrame(prof)
    nm = ['하락 쪽으로 기운 달', '중간', '상승 쪽으로 기운 달'] if K == 3 else ['하락 쪽으로 기운 달', '상승 쪽으로 기운 달'] if K == 2 else [f'군집 {i + 1}(점수 낮은 순)' for i in range(K)]
    prof['군집'] = nm

    # 채널의 군집
    feat = []
    kb_past = past['KB 지수']
    for ch in chans:
        c = cells[cells.channel == ch]
        p = c.ym.map(kb_past)
        feat.append(dict(채널=ch, 평균점수=c.score.mean(), 하락전망_비율=(c.score < 0).mean(), 점수_표준편차=c.score.std(), 직접전망_비율=(c.stance_type == '직접 전망').mean(),
                         직전추세와_순위상관=spearmanr(c.score[p.notna()], p[p.notna()])[0] if c.score.nunique() > 1 else 0.0))
    feat = pd.DataFrame(feat)
    Fz = StandardScaler().fit_transform(feat.drop(columns='채널').fillna(0.0))
    csil = []
    for k in range(2, min(5, len(chans))):
        l2 = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit_predict(Fz)
        ari = np.mean([adjusted_rand_score(l2, KMeans(n_clusters=k, n_init=1, random_state=s).fit_predict(Fz)) for s in range(20)])
        csil.append(dict(K=k, 실루엣=round(silhouette_score(Fz, l2), 3), 시드간_ARI=round(float(ari), 3)))
    csil = pd.DataFrame(csil)
    ctab = feat.round(2)
    if len(csil):
        Kc = int(csil.sort_values('실루엣', ascending=False).K.iloc[0])
        cl = KMeans(n_clusters=Kc, n_init=20, random_state=SEED).fit_predict(Fz)
        rank = {c: i + 1 for i, c in enumerate(sorted(set(cl), key=lambda c: feat.평균점수[cl == c].mean()))}
        ctab.insert(1, '군집', [rank[c] for c in cl])
        cprof = ctab.groupby('군집').agg(채널수=('채널', 'size'), 채널=('채널', lambda s: ', '.join(s)), 평균점수=('평균점수', 'mean'), 하락전망_비율=('하락전망_비율', 'mean'),
                                       점수_표준편차=('점수_표준편차', 'mean'), 직전추세와_순위상관=('직전추세와_순위상관', 'mean')).round(2).reset_index()
        # 그림: 채널 위치(평균 점수 x 직전 추세와의 상관), 이름을 직접 붙임
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.scatter(ctab.평균점수, ctab.직전추세와_순위상관, s=70, color=BLUE, edgecolor='white', linewidth=2, zorder=3)
        for r in ctab.itertuples():
            ax.annotate(f'{r.채널} (군집 {r.군집})', (r.평균점수, r.직전추세와_순위상관), xytext=(7, 5), textcoords='offset points', fontsize=9, color=INK)
        ax.axvline(0, color=AXIS, linewidth=1)
        ax.axhline(0, color=AXIS, linewidth=1)
        ax.set_xlabel('평균 점수 (왼쪽 = 하락 전망이 많음, 오른쪽 = 상승 전망이 많음)')
        ax.set_ylabel('점수와 직전 3개월 KB 지수 변화의 순위상관')
        ax.set_title('채널의 위치: 평균 성향과, 직전 시장 흐름을 따라 말한 정도')
        fig.savefig(FIG / '그림6_채널_군집.png')
        plt.close(fig)
    else:
        cprof = pd.DataFrame()
    return dict(var=var, load=load, chcorr=chcorr, rel=rel, sil=sil, K=K, prof=prof, csil=csil, ctab=ctab, cprof=cprof, chans=chans)


# ============================================================ HTML
CONCEPT = {
    1: ('① 전처리와 품질 관리', '분석에 들어가기 전에 자료의 빈 곳과 이상한 값을 점검하는 단계다. 빈 곳(결측)이 아무 규칙 없이 생겼는지, 특정 상황에 몰려 있는지에 따라 결과를 믿을 수 있는 정도가 달라진다. '
        '예를 들어 시장이 나쁠 때만 전망을 안 냈다면, 남은 자료는 좋을 때의 전망만 모은 셈이 된다. 이상치는 다른 값과 동떨어진 값이고, 지울지 남길지를 근거와 함께 정해야 한다. 파생 변수는 원래 값을 가공해 새로 만든 변수다.'),
    2: ('② 탐색적 분석과 시각화', '모델을 만들기 전에 자료가 어떻게 생겼는지 그림과 요약표로 훑어보는 단계다. 맞히려는 값(목표 변수)이 어떻게 퍼져 있는지, 변수끼리 같이 움직이는지, 집단(여기서는 채널)마다 어떻게 다른지를 본다.'),
    4: ('④ 회귀 기준 모델', '회귀는 "입력이 1 늘 때 결과가 얼마나 달라지는가"를 숫자(계수)로 추정하는 방법이다. 선형회귀는 변화율 같은 연속된 값을, 로지스틱 회귀는 오른다/내린다 같은 둘 중 하나를 다룬다. '
        '오즈비는 로지스틱 회귀의 계수를 읽기 쉽게 바꾼 것으로, 1보다 크면 입력이 클수록 오를 가능성이 높다는 뜻이다. VIF는 입력끼리 너무 닮았는지 보는 값이고(보통 5~10을 넘으면 문제), '
        '잔차 진단은 모델이 못 맞힌 부분에 규칙이 남아 있는지 보는 점검이다. 가장 단순한 모델이라 "기준 모델"이라고 부르며, 더 복잡한 모델은 이것보다 나아야 쓸 이유가 있다.'),
    5: ('⑤ 트리·앙상블 모델', '트리 모델은 "A 채널 점수가 0보다 큰가? → 직전 추세가 상승인가?"처럼 질문을 이어 가며 답을 내는 모델이다. 한 그루는 불안정해서 여러 그루를 묶어 쓰는데 이것을 앙상블이라고 한다. '
        '랜덤포레스트는 서로 다른 나무 수백 그루의 다수결이고, 부스팅은 앞 나무가 틀린 곳을 다음 나무가 고쳐 가는 방식이다. 회귀와 달리 입력 사이의 복잡한 관계를 스스로 찾는다. '
        '변수 중요도는 어떤 입력이 예측에 많이 쓰였는지를 보여 준다. 여기서는 한 입력의 값을 뒤섞었을 때 예측이 얼마나 나빠지는지로 쟀다(순열 중요도).'),
    6: ('⑥ 비지도학습', '정답(오른다/내린다)을 주지 않고 자료 안의 구조만 찾는 방법이다. 군집화(K-means)는 비슷한 것끼리 묶고, PCA(주성분 분석)는 여러 변수의 공통된 움직임을 한두 개의 축으로 줄인다. '
        '묶은 뒤에는 각 묶음이 어떤 특징을 갖는지 요약하는데 이것을 프로파일링이라고 한다. 실루엣은 묶음이 서로 잘 갈렸는지(1에 가까울수록 좋음), ARI는 시작값을 바꿔도 같은 묶음이 나오는지(1이면 완전히 같음)를 보는 값이다.'),
}
READ = {
    1: '빈 달 비율이 시장 상황에 따라 다르면 "아무 규칙 없는 결측"이 아니다. 판정이 "구분 불가"면 이 자료로는 그렇다고도 아니라고도 말할 수 없다. 재채점과 부호가 정반대인 영상은 지우지 않고 표시만 했고, 빼고 계산해도 결과가 달라지는지 확인했다.',
    2: '그림 1은 맞히려는 값의 분포다. 오른 달이 훨씬 많으면 "항상 상승"만 해도 많이 맞는다. 그림 2는 채널 평균 점수와 이후 지수 변화를 위아래로 놓은 것이다. 그림 3·4는 채널마다 전망 성향이 얼마나 다른지 보여 준다.',
    4: '계수의 95% 구간이 0을 포함하지 않으면(p가 0.05보다 작으면) 그 입력이 결과와 관련이 있다고 본다. 표준오차는 Newey-West(시차 3)다. 잔차의 자기상관이 크면 이웃한 달의 오차가 이어진다는 뜻이고, 그래서 일반 표준오차 대신 이 방법을 썼다. 한 달에 한 줄(월 평균 점수)로 추정했다.',
    5: '평가는 순차 검증이다. 평가할 달마다 그때까지 결과가 확정된 달만으로 학습한다. 적중률이 "항상 상승"보다 높아야 쓸모가 있다. 중요도는 평균이 표준편차의 2배보다 커야 "뚜렷함"으로 표시했다. 점수가 없는 달은 0(보합)으로 채워 넣었다. 설정값은 조정하지 않았다(랜덤포레스트 300그루·잎 최소 3, 부스팅 100그루·깊이 2·학습률 0.1). 주의: 이 표는 입력 채널을 전 기간의 점수 달 수로 골랐고 실거래 기준에서 보합 달을 뺐다(Codex 검토에서 지적). 예측 시점에 알 수 있는 자료만 쓰도록 고친 결과는 앙상블_유튜브_뉴스.xlsx(100번)에 있고, 거기서는 어느 모델도 "직전 추세의 부호"보다 뚜렷이 높지 않았다.',
    6: 'PCA는 채널마다 자기 평균을 뺀 뒤 계산했다. "늘 상승", "늘 하락" 같은 고정된 성향을 빼고 달마다의 변화만 보려는 것이다. 1축이 전체 변동의 큰 부분을 설명하면 채널들이 같은 방향으로 함께 움직였다는 뜻이다. 처음 계산에서 1축이 점수 변동이 큰 채널 하나에 쏠려서, 채널마다 표준편차로 나눈 계산과 채널끼리의 상관표를 결과를 본 뒤에 덧붙였다. 군집은 ARI가 0.7보다 낮으면 불안정하므로 탐색 결과로만 읽는다.',
}


def table_html(df, maxrows=60):
    df = df.head(maxrows)
    out = ['<table><thead><tr>' + ''.join(f'<th>{html.escape(str(c))}</th>' for c in df.columns) + '</tr></thead><tbody>']
    for row in df.itertuples(index=False):
        out.append('<tr>' + ''.join(f'<td>{"" if (v is None or (isinstance(v, float) and np.isnan(v))) else html.escape(str(v))}</td>' for v in row) + '</tr>')
    return ''.join(out) + '</tbody></table>'


def img(name, alt):
    p = FIG / name
    if not p.exists():
        return ''
    return f'<figure><img alt="{html.escape(alt)}" src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}"><figcaption>{html.escape(alt)}</figcaption></figure>'


def write_html(P, n_ch, n_cell):
    sec = []
    def block(k, body):
        title, concept = CONCEPT[k]
        sec.append(f'<section><h2>{title}</h2><div class="concept"><b>개념</b> {html.escape(concept)}</div><div class="read"><b>읽는 법</b> {html.escape(READ[k])}</div>{body}</section>')
    p1, p2, p4, p5, p6 = P[1], P[2], P[4], P[5], P[6]
    block(1, '<h3>점수가 빈 달의 종류</h3>' + table_html(p1['stat']) + '<h3>연도별 빈 달 비율(%) (채널 시작 뒤)</h3>' + table_html(p1['year'])
          + '<h3>빈 달은 시장 상황과 관련이 있는가 (직전 3개월 KB 지수 방향)</h3>' + table_html(p1['mech'])
          + '<h3>이상치: 재채점과 부호가 정반대인 영상</h3>' + table_html(p1['out']) + '<h3>이상치를 빼도 결과가 같은가 (3개월)</h3>' + table_html(p1['sens'])
          + '<h3>파생 변수</h3>' + table_html(p1['derived']))
    block(2, '<h3>목표 변수 요약</h3>' + table_html(p2['target']) + img('그림1_목표변수_분포.png', '그림 1. 3개월 뒤 변화율의 분포(가격 기준 4가지)')
          + img('그림2_월평균점수와_지수.png', '그림 2. 월 평균 점수(위)와 이후 3개월 지수 변화율(아래)') + img('그림3_채널별_월별_점수.png', '그림 3. 채널 × 월 전망 점수')
          + img('그림4_채널별_점수분포.png', '그림 4. 채널별 전망 점수 분포') + '<h3>채널별 점수 분포(달 수)</h3>' + table_html(p2['dist'])
          + '<h3>시장 구간별 채널 평균 점수</h3>' + table_html(p2['phase']) + '<h3>주요 변수의 순위 상관(월 단위)</h3>' + table_html(p2['corr']))
    block(4, '<h3>계수와 오즈비</h3>' + table_html(p4['coef'], 200) + '<h3>잔차 진단(선형회귀)</h3>' + table_html(p4['diag']))
    block(5, f'<p>입력으로 쓴 채널({len(p5["chans"])}곳, 점수 있는 달 {MIN_CH_MONTHS}개월 이상): {html.escape(", ".join(p5["chans"]))}</p><h3>모델 비교(순차 검증, 3개월 뒤 방향)</h3>' + table_html(p5['res'])
          + img('그림5_순열중요도.png', '그림 5. 순열 중요도(KB 지수 기준)') + '<h3>순열 중요도</h3>' + table_html(p5['imp'], 400))
    block(6, '<h3>PCA: 축마다 설명한 변동</h3>' + table_html(p6['var']) + '<h3>채널별 적재값(그 축에 얼마나 실렸는가)</h3>' + table_html(p6['load'])
          + '<h3>채널끼리의 순위 상관(겹치는 달 12개월 이상)</h3>' + table_html(p6['chcorr']) + '<h3>1축 점수와 다른 값의 관계</h3>' + table_html(p6['rel']) + '<h3>달의 군집: 군집 수 고르기</h3>' + table_html(p6['sil'])
          + f'<h3>달의 군집 프로파일 (K = {p6["K"]})</h3>' + table_html(p6['prof']) + '<h3>채널의 군집: 군집 수 고르기</h3>' + table_html(p6['csil'])
          + '<h3>채널별 특징과 군집</h3>' + table_html(p6['ctab']) + '<h3>채널 군집 프로파일</h3>' + table_html(p6['cprof']) + img('그림6_채널_군집.png', '그림 6. 채널의 위치'))
    page = f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="color-scheme" content="light"><title>유튜브 자료로 본 필수 기법 ①②④⑤⑥</title>
<style>
:root{{color-scheme:light}} body{{margin:0;background:#f9f9f9;color:#191919;font-family:-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;line-height:1.65}}
main{{max-width:1180px;margin:0 auto;padding:28px 24px 60px}} h1{{font-size:24px;margin:0 0 6px}} h2{{font-size:19px;margin:34px 0 10px;padding-top:18px;border-top:1px solid #dcdcdc}}
h3{{font-size:14px;margin:20px 0 6px;color:#333}} p,.note{{font-size:14px;color:#444}} section{{background:#fff;border:1px solid #e7e7e7;border-radius:8px;padding:4px 20px 20px;margin-top:18px}}
section h2{{border-top:none;margin-top:14px;padding-top:0}} .concept,.read{{font-size:14px;padding:10px 14px;border-radius:6px;margin:8px 0}} .concept{{background:#eef5fe}} .read{{background:#f5f5f5}}
table{{border-collapse:collapse;font-size:12.5px;margin:6px 0 4px;display:block;overflow-x:auto;max-width:100%}} th,td{{border:1px solid #e3e3e3;padding:4px 8px;text-align:right;white-space:nowrap}}
th{{background:#f3f3f3;color:#333}} td:first-child,th:first-child{{text-align:left}} figure{{margin:14px 0}} img{{max-width:100%;height:auto}} figcaption{{font-size:12.5px;color:#666}}
</style></head><body><main>
<h1>유튜브 월별 대표 점수로 본 필수 기법 ①②④⑤⑥</h1>
<p>채널 {n_ch}곳, 점수 있는 채널·월 {n_cell}칸 기준. 작성 {pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")}. 기한(h)은 1·2·3개월이고 그림은 3개월 기준이다.</p>
<p class="note">결과를 본 뒤 추가한 사후 분석이다. 점수는 AI가 매겼다(월 1편의 대표 영상). 모든 결과는 상관관계이며 인과가 아니다. ③ 통계적 추론은 채널별_분석.xlsx와 가설검정.xlsx에 있다.</p>
{"".join(sec)}
</main></body></html>'''
    (YT / '필수기법_유튜브.html').write_text(page, encoding='utf-8')


HDEP = {1: ['sens'], 2: ['target', 'corr'], 4: ['coef', 'diag'], 5: ['res', 'imp'], 6: ['rel', 'prof']}     # 기한에 따라 달라지는 표


def run_all(h):
    global H
    H = h
    rng = np.random.default_rng(SEED)
    d, cells, claims, months, order, past, fut, futdir = load()
    P = {1: part1(cells, claims, months, order, past, d, rng), 2: part2(cells, months, order, past, fut), 4: part4(d),
         5: part5(d, cells, months, rng), 6: part6(cells, months, order, past, fut, futdir)}
    return P, cells


def main():
    # [2026-12-13 사용자 지시] 1·2·3개월을 본다(처음 1·3·6에서 바꿈). 그림은 3개월 기준으로 남긴다(3개월을 마지막에 돌린다).
    runs = {h: run_all(h) for h in (1, 2, 3)}
    P, cells = runs[3]
    for k, names in HDEP.items():
        for n in names:
            P[k][n] = pd.concat([runs[h][0][k][n].assign(h=h) for h in (1, 2, 3)], ignore_index=True)
            P[k][n] = P[k][n][['h'] + [c for c in P[k][n].columns if c != 'h']]
    sheets = [('①빈 달 종류', P[1]['stat']), ('①연도별 빈 달', P[1]['year']), ('①결측과 시장', P[1]['mech']), ('①이상치', P[1]['out']), ('①이상치 민감도', P[1]['sens']), ('①파생 변수', P[1]['derived']),
              ('②목표 변수', P[2]['target']), ('②채널별 분포', P[2]['dist']), ('②구간별 점수', P[2]['phase']), ('②변수 상관', P[2]['corr']), ('②월별 표', P[2]['month']),
              ('④계수·오즈비', P[4]['coef']), ('④잔차 진단', P[4]['diag']), ('⑤모델 비교', P[5]['res']), ('⑤순열 중요도', P[5]['imp']),
              ('⑥PCA 변동', P[6]['var']), ('⑥PCA 적재값', P[6]['load']), ('⑥채널끼리 상관', P[6]['chcorr']), ('⑥1축 관계', P[6]['rel']), ('⑥달 군집 수', P[6]['sil']), ('⑥달 군집 프로파일', P[6]['prof']),
              ('⑥채널 군집 수', P[6]['csil']), ('⑥채널 특징', P[6]['ctab']), ('⑥채널 군집 프로파일', P[6]['cprof'])]
    guide = pd.DataFrame({'영역': [CONCEPT[k][0] for k in (1, 2, 4, 5, 6)], '개념': [CONCEPT[k][1] for k in (1, 2, 4, 5, 6)], '읽는 법': [READ[k] for k in (1, 2, 4, 5, 6)]})
    with pd.ExcelWriter(YT / '필수기법_유튜브.xlsx', engine='openpyxl') as xw:
        guide.to_excel(xw, sheet_name='개념과 읽는 법', index=False)
        for name, df in sheets:
            if df is not None and len(df):
                df.to_excel(xw, sheet_name=name[:31], index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = 'B2'
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 16
        g = xw.book['개념과 읽는 법']
        g.column_dimensions['B'].width = 110
        g.column_dimensions['C'].width = 110
    write_html(P, cells.channel.nunique(), len(cells))
    pd.set_option('display.width', 260)
    pd.set_option('display.max_columns', 30)
    print('채널', cells.channel.nunique(), '셀', len(cells))
    for title, df in (('① 빈 달 종류', P[1]['stat']), ('① 결측과 시장', P[1]['mech']), ('① 이상치', P[1]['out']), ('① 민감도', P[1]['sens']), ('② 목표 변수', P[2]['target']),
                      ('② 변수 상관', P[2]['corr']), ('④ 계수', P[4]['coef']), ('④ 잔차', P[4]['diag']), ('⑤ 모델 비교', P[5]['res']),
                      ('⑤ 중요도(묶음·뚜렷)', P[5]['imp'][P[5]['imp'].입력.str.startswith('(') | (P[5]['imp'].뚜렷함 == '예')]),
                      ('⑥ PCA 변동', P[6]['var']), ('⑥ 적재값', P[6]['load']), ('⑥ 채널끼리 상관', P[6]['chcorr']), ('⑥ 1축 관계', P[6]['rel']), ('⑥ 달 군집 수', P[6]['sil']), ('⑥ 달 군집', P[6]['prof']),
                      ('⑥ 채널 군집 수', P[6]['csil']), ('⑥ 채널 특징', P[6]['ctab']), ('⑥ 채널 군집', P[6]['cprof'])):
        print(f'\n== {title}')
        print(df.to_string(index=False))


if __name__ == '__main__':
    main()
