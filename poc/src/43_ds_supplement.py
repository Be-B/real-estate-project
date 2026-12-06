"""연구논문 데이터과학 보강 분석 (분석기법_보강계획_v2.md, Codex 검토 반영).

블록 1 품질·결측·이상치, 2 EDA, 3 로지스틱 진단, 4 부스팅·튜닝·중요도·제외 비교,
5 자치구 군집, 6 블록 부트스트랩 민감도. 기존 33_direction_classification.py의 분할을 재현하고
대표 로지스틱 예측이 저장된 예측기록과 일치하는지 먼저 검사한다.
실행: OPENBLAS_NUM_THREADS=1 poc/.venv/bin/python -I poc/src/43_ds_supplement.py
"""
import importlib.util
import itertools
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (adjusted_rand_score, average_precision_score, balanced_accuracy_score,
                             precision_recall_curve, roc_auc_score, roc_curve, silhouette_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tsa.stattools import acf, adfuller, kpss

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dc', ROOT/'src/33_direction_classification.py')
dc = importlib.util.module_from_spec(spec); spec.loader.exec_module(dc)
OUT = ROOT/'out/ds_supplement'; OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({'font.family': ['AppleGothic', 'DejaVu Sans'], 'axes.unicode_minus': False,
                     'font.size': 9.5, 'figure.facecolor': 'white'})
TEAL, ORANGE, GREY, RED = '#1f6f74', '#d07a2c', '#8a9a9e', '#b23a48'
POLICY_SET, FULL_SET = dc.SETS['policy'], dc.SETS['full']
GROUPS = {'시장(거래·전세)': dc.MARKET, '기준금리': dc.RATE, '뉴스': dc.NEWS, '정책': dc.POLICY, '영상 제목': dc.VIDEO}
YEARS = range(2019, 2026)
DATA = pd.read_parquet(ROOT/'out/direction/panel.parquet')
PRED = pd.read_parquet(ROOT/'out/direction/predictions.parquet')
LOG = {}


def ym_add(ym, k):
    p = pd.Period(ym, 'M') + k
    return str(p)


# ---------------------------------------------------------------- 공통 학습기
def logit():
    return make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True), StandardScaler(),
                         LogisticRegression(C=1, max_iter=1500, random_state=42))


def hgb(**kw):
    return make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True),
                         HistGradientBoostingClassifier(max_iter=200, random_state=42, **kw))


HGB_GRID = [dict(learning_rate=lr, max_leaf_nodes=lf, min_samples_leaf=ms)
            for lr, lf, ms in itertools.product((0.03, 0.1), (7, 15), (20, 60))]


def train_rows(h, before):
    y = f'y{h}'
    return DATA[DATA[y].notna() & DATA[y].ne(0) & (DATA[f'label_available_{h}m'] < before)]


def inner_tune(h, start):
    """외부 시험 시작월 start 전에 정답이 확인된 마지막 12개 달력월을 내부 검증창으로 쓴다."""
    y = f'y{h}'
    eligible = train_rows(h, start)
    months = sorted(eligible.ym.unique())[-12:]
    val = eligible[eligible.ym.isin(months)]
    inner = train_rows(h, months[0])
    assert inner[f'label_available_{h}m'].max() < months[0] and val[f'label_available_{h}m'].max() < start
    best, rows = None, []
    for params in HGB_GRID:
        m = hgb(**params).fit(inner[POLICY_SET], inner[y].gt(0).astype(int))
        ba = balanced_accuracy_score(val[y].gt(0).astype(int), (m.predict_proba(val[POLICY_SET])[:, 1] >= .5).astype(int))
        rows.append(dict(h=h, start=start, val_first=months[0], val_last=months[-1], n_inner=len(inner),
                         n_val=len(val), **params, val_ba=ba))
        if best is None or ba > best[1]:
            best = (params, ba)
    return best[0], rows


def outer_run(h, make, drop=(), tune=False, keep_models=False):
    """33번 스크립트와 동일한 연도별 확장창. 영상 미가용 행은 policy 구성, 가용 행은 full 구성."""
    y = f'y{h}'
    parts, models, tuning = [], {}, []
    pol = [f for f in POLICY_SET if f not in drop]
    full = [f for f in FULL_SET if f not in drop]
    for year in YEARS:
        start = f'{year}-01'
        tr = train_rows(h, start)
        te = DATA[DATA.common_test & DATA.ym.str.startswith(str(year)) & DATA[y].ne(0)]
        assert tr[f'label_available_{h}m'].max() < te.ym.min()
        target = tr[y].gt(0).astype(int)
        params = {}
        if tune:
            params, rows = inner_tune(h, start); tuning += rows
        base = make(**params) if tune else make()
        m_pol = clone(base).fit(tr[pol], target)
        prob = m_pol.predict_proba(te[pol])[:, 1]
        active = (te.yt_n.notna() & (tr.loc[tr.yt_n.notna(), 'ym'].nunique() > 0)).to_numpy()
        m_full = None
        if active.any():
            m_full = clone(base).fit(tr[full], target)
            prob[active] = m_full.predict_proba(te.loc[active, full])[:, 1]
        rows = te[['gu', 'ym', 'yt_n']].assign(h=h, up=te[y].gt(0).astype(int).to_numpy(), prob_up=prob,
                                               yt_active=active, year=year)
        parts.append(rows)
        if keep_models:
            models[year] = (m_pol, m_full, pol, full)
    out = pd.concat(parts, ignore_index=True)
    out['up_hat'] = (out.prob_up >= .5).astype(int)
    return out, models, pd.DataFrame(tuning)


# ---------------------------------------------------------------- 짝지은 블록 부트스트랩
def month_classes(z, a, b):
    months = sorted(z.ym.unique())
    cls = []
    for label in (0, 1):
        q = z[z.up == label]
        d = ((q[a] == label).astype(int) - (q[b] == label).astype(int)).groupby(q.ym).agg(['sum', 'size'])
        cls.append(d.reindex(months, fill_value=0))
    return months, cls


def block_index(n, L, reps, seed=42):
    rng = np.random.default_rng(seed)
    starts = rng.integers(n, size=(reps, (n + L - 1)//L))
    return ((starts[:, :, None] + np.arange(L)) % n).reshape(reps, -1)[:, :n]


def paired_ba(z, a, b, L=12, reps=4000):
    """z: 같은 구·월 행, a·b는 두 판정 열. 반환: ΔBA, 95% 구간, 귀무 중심화 양측 p(탐색적)."""
    months, cls = month_classes(z, a, b)
    idx = block_index(len(months), L, reps)
    obs, draws = 0., 0.
    for c in cls:
        s, n = c['sum'].to_numpy(), c['size'].to_numpy()
        obs += .5*s.sum()/n.sum(); draws = draws + .5*s[idx].sum(1)/n[idx].sum(1)
    lo, hi = np.quantile(draws, [.025, .975])
    p = float(np.mean(np.abs(draws - obs) >= abs(obs)))
    return dict(delta=obs, lo=lo, hi=hi, p_centered=p, months=len(months), block=L)


def month_block_ci(d, stat, L=12, reps=2000, seed=42):
    """같은 달의 모든 구를 함께 뽑는 연속 월 블록 부트스트랩 95% 구간."""
    months = sorted(d.ym.unique()); by = {m: g for m, g in d.groupby('ym')}
    idx = block_index(len(months), L, reps, seed)
    draws = [stat(pd.concat([by[months[i]] for i in row])) for row in idx]
    return float(np.quantile(draws, .025)), float(np.quantile(draws, .975))


def pair(a_rows, b_rows, name_a, name_b):
    z = a_rows[['gu', 'ym', 'up', 'up_hat', 'prob_up']].merge(
        b_rows[['gu', 'ym', 'up_hat', 'prob_up']], on=['gu', 'ym'], suffixes=('_a', '_b'), validate='one_to_one')
    return z.rename(columns={'up_hat_a': name_a, 'up_hat_b': name_b})


def ba(rows):
    return balanced_accuracy_score(rows.up, rows.up_hat)


def stored(model, h):
    return PRED[(PRED.model == model) & (PRED.h == h)].reset_index(drop=True)


# ================================================================ 블록 1
def block1_quality():
    global POLICY_SET, FULL_SET
    feats = FULL_SET
    test = DATA[DATA.common_test]
    miss = pd.DataFrame({'전체 패널': DATA[feats].isna().mean(), '시험 구·월': test[feats].isna().mean()})
    miss['그룹'] = [next(g for g, fs in GROUPS.items() if f in fs) for f in feats]
    by_year = DATA.assign(year=DATA.ym.str[:4])[['year', *feats]].groupby('year').agg(lambda s: s.isna().mean())
    miss.to_csv(OUT/'q_missing.csv'); by_year.to_csv(OUT/'q_missing_by_year.csv')
    # 결측과 관측 변수의 연관: 전망 논조 결측이 연도·정답·전체 논조 기사 수와 관련되는가
    d = DATA[DATA.up_6m.notna()].assign(miss=DATA.outlook_tone_index_feature.isna().astype(int))
    diff = lambda x: x[x.miss == 1].up_6m.mean() - x[x.miss == 0].up_6m.mean()
    diff_ci = month_block_ci(d, diff)
    yr = pd.crosstab(d.ym.str[:4], d.miss, normalize='index')[1]
    LOG['missing'] = dict(outlook_missing_rows=int(DATA.outlook_tone_index_feature.isna().sum()), rows=len(DATA),
                          video_months=int(DATA.loc[DATA.yt_n.notna(), 'ym'].nunique()),
                          up6_diff_missing_minus_observed=float(diff(d)), diff_block_ci=diff_ci,
                          up6_rate_when_missing=float(d[d.miss == 1].up_6m.mean()),
                          up6_rate_when_observed=float(d[d.miss == 0].up_6m.mean()),
                          outlook_missing_by_year={k: round(v, 3) for k, v in yr.items()})
    # 대체 방식 비교: 학습 중앙값 대체 vs 결측지시자 추가 (6개월 로지스틱)
    base, _, _ = outer_run(6, logit)
    POLICY_SET, FULL_SET = POLICY_SET + ['outlook_missing'], FULL_SET + ['outlook_missing']
    DATA['outlook_missing'] = DATA.outlook_tone_index_feature.isna().astype(int)
    ind, _, _ = outer_run(6, logit)
    POLICY_SET, FULL_SET = dc.SETS['policy'], dc.SETS['full']
    r = paired_ba(pair(ind, base, 'ind', 'base'), 'ind', 'base')
    LOG['impute_indicator_6m'] = dict(ba_median=ba(base), ba_indicator=ba(ind), **r)
    # 원거래 이상치: 구 × 면적대 × 연도별 IQR
    t = pd.read_parquet(ROOT/'data/proc/trades_clean.parquet', columns=['ym', 'gu', 'area', 'ppm2', 'age', 'price'])
    t = t[t.ym >= '2014-01']
    t['band'] = pd.cut(t.area, [0, 60, 85, np.inf], labels=['≤60㎡', '60–85㎡', '>85㎡'])
    t['year'] = t.ym.str[:4]
    g = t.groupby(['gu', 'band', 'year'], observed=True).ppm2
    q1, q3 = g.transform(lambda s: s.quantile(.25)), g.transform(lambda s: s.quantile(.75))
    iqr = q3 - q1
    t['out15'] = (t.ppm2 < q1 - 1.5*iqr) | (t.ppm2 > q3 + 1.5*iqr)
    t['out3'] = (t.ppm2 < q1 - 3*iqr) | (t.ppm2 > q3 + 3*iqr)
    out_band = t.groupby('band', observed=True)[['out15', 'out3']].mean()
    out_band['거래 수'] = t.groupby('band', observed=True).size()
    out_band.to_csv(OUT/'q_outliers_by_band.csv')
    # 중위값 vs 평균(이상치 포함) vs 1.5IQR 제거 평균: 6개월 방향 일치율
    agg = t.groupby(['gu', 'ym']).agg(med=('ppm2', 'median'), mean=('ppm2', 'mean'), n=('ppm2', 'size'))
    agg['mean_trim'] = t[~t.out15].groupby(['gu', 'ym']).ppm2.mean()
    agg = agg[agg.n >= 5].reset_index().sort_values(['gu', 'ym'])
    agree = {}
    later = agg.assign(ym=(pd.PeriodIndex(agg.ym, freq='M') - 6).astype(str))  # (구, 기준월+6)의 값을 기준월에 붙인다
    j = agg.merge(later, on=['gu', 'ym'], suffixes=('', '_f'), validate='one_to_one')
    for c in ('mean', 'mean_trim'):
        dm, dc_ = np.sign(j['med_f']/j['med'] - 1), np.sign(j[f'{c}_f']/j[c] - 1)
        ok = dm.notna() & dc_.notna()
        agree[c] = float((dm[ok] == dc_[ok]).mean())
    LOG['outliers'] = dict(rows=len(t), share_out15=float(t.out15.mean()), share_out3=float(t.out3.mean()),
                           direction_agreement_6m_median_vs_mean=agree['mean'],
                           direction_agreement_6m_median_vs_trimmed_mean=agree['mean_trim'])
    # 품질 5차원
    months = pd.period_range('2014-01', DATA.ym.max(), freq='M').astype(str)
    lag_ok = (pd.PeriodIndex(DATA.ym, freq='M') - pd.PeriodIndex(DATA.market_input_month, freq='M')).map(lambda x: x.n) == 2
    lab_ok = np.mean([(pd.PeriodIndex(DATA[f'label_available_{h}m'], freq='M') -
                       pd.PeriodIndex(DATA.ym, freq='M')).map(lambda x: x.n).to_numpy() == h + 2 for h in dc.HORIZONS])
    recompute = DATA.sort_values(['gu', 'ym']).copy()
    recompute['chk'] = 100*(recompute.groupby('gu').price.shift(-6)/recompute.price - 1)
    m = recompute.chk.notna() & recompute.y6.notna()
    consist = float(np.isclose(recompute.loc[m, 'chk'], recompute.loc[m, 'y6'], atol=1e-6).mean())
    tq = pd.read_parquet(ROOT/'data/proc/trades_clean.parquet')
    quality = pd.DataFrame([
        ('완전성', '1 − 시험 구·월 입력 18개(영상 제외)의 결측 셀 비율', 1 - test[POLICY_SET].isna().to_numpy().mean()),
        ('유일성', '1 − (구,월) 중복 비율 및 원거래 완전중복 비율의 최대', 1 - max(DATA.duplicated(['gu', 'ym']).mean(), tq.duplicated().mean())),
        ('유효성', '원거래 중 ㎡당 가격>0, 전용면적 10~300㎡, 건축연수 0~70년 비율',
         float(((t.ppm2 > 0) & t.area.between(10, 300) & t.age.between(0, 70)).mean())),
        ('일관성', '25개 구 × 연속 월 격자 충족률과 6개월 정답 재계산 일치율의 평균',
         .5*(len(DATA)/(25*len(months))) + .5*consist),
        ('적시성', '시장 입력 2개월 시차 준수율과 정답 이용 가능월(t+h+2) 준수율의 평균', .5*float(lag_ok.mean()) + .5*float(lab_ok)),
    ], columns=['차원', '산식', '점수'])
    quality.to_csv(OUT/'q_quality_scores.csv', index=False)
    LOG['quality'] = quality.set_index('차원').점수.round(4).to_dict()


# ================================================================ 블록 2
def regime(x):
    return np.where(x > 0, '인상기', np.where(x < 0, '인하기', '동결기'))


def block2_eda():
    rows = []
    for h in dc.HORIZONS:
        y = DATA[f'y{h}']
        d = DATA[y.notna()].assign(year=DATA.ym.str[:4], dir=np.sign(y))
        r = d.groupby('year').dir.value_counts(normalize=True).unstack(fill_value=0)
        r.columns = r.columns.map({1.0: '상승', -1.0: '하락', 0.0: '보합'})
        rows.append(r.assign(h=h))
    cls = pd.concat(rows).reset_index(); cls.to_csv(OUT/'eda_class_by_year.csv', index=False)
    d6 = DATA[DATA.up_6m.notna()].assign(regime=lambda d: regime(d.rate_change))
    reg = d6.groupby('regime').agg(n=('up_6m', 'size'), up_share=('up_6m', 'mean'))
    reg.to_csv(OUT/'eda_rate_regime.csv')
    LOG['rate_regime_up6'] = reg.round(3).to_dict('index')
    train = DATA[(DATA.label_available_6m < '2019-01') & DATA.up_6m.notna()]
    show = {'jeonse_ratio': '전세가율', 'ret6': '과거 6개월 변동률', 'rate_change': '금리 1년 변화(%p)',
            'tone_index_feature': '뉴스 논조', 'policy_net_3m': '정책 순지수(강화−완화)'}
    dec = []
    for f, lab in show.items():
        s = train[[f, 'up_6m']].dropna()
        q = pd.qcut(s[f], 10, labels=False, duplicates='drop')  # 동점은 같은 구간, 실제 구간 수는 10개 이하
        g = s.groupby(q).agg(x=(f, 'median'), up=('up_6m', 'mean'), n=(f, 'size'))
        rho = stats.spearmanr(s[f], s.up_6m).statistic
        lo, hi = month_block_ci(train[['ym', f, 'up_6m']], lambda x: stats.spearmanr(x[f], x.up_6m, nan_policy='omit').statistic)  # 결측월 포함 달력월을 먼저 재표집
        dec.append(g.assign(feature=lab, rho=rho, rho_lo=lo, rho_hi=hi, bins=len(g)))
    dec = pd.concat(dec); dec.to_csv(OUT/'eda_deciles_train.csv')
    corr = DATA[DATA.common_test][POLICY_SET].corr(method='spearman'); corr.to_csv(OUT/'eda_spearman.csv')
    # 그림 E1: 연도별 하락 비율 + 십분위
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for h, c in zip(dc.HORIZONS, ['#9bc4c6', '#5d9ea2', TEAL, '#0d3c40']):
        s = cls[cls.h == h]; ax[0].plot(s.year.astype(int), s['하락'], marker='o', ms=3, color=c, label=f'{h}개월')
    ax[0].axvspan(2018.5, 2025.5, color='#eef3f3'); ax[0].text(2019, .62, '시험기간', color=GREY, fontsize=8)
    ax[0].set_title('기준연도별 실제 하락 비율(보합 포함 분모)'); ax[0].legend(frameon=False, ncol=4, fontsize=8)
    ax[0].set_ylim(0, .7); ax[0].grid(axis='y', alpha=.2)
    for (lab, g), c in zip(dec.groupby('feature', sort=False), [TEAL, ORANGE, RED, '#5b6ab0', GREY]):
        ax[1].plot(np.linspace(0, 10, len(g)), g.up, marker='o', ms=3, color=c, label=f'{lab} (ρ={g.rho.iloc[0]:+.2f}, {len(g)}구간)')
    ax[1].set_title('학습기간(정답 확인 < 2019-01) 입력 분위별 6개월 상승 비율(동점 병합)')
    ax[1].set_xlabel('입력값 분위 위치(0=최저, 10=최고)'); ax[1].legend(frameon=False, fontsize=7.5); ax[1].grid(alpha=.2)
    fig.tight_layout(); fig.savefig(OUT/'fig_e1_eda.png', dpi=200); plt.close(fig)
    # 그림 E2: 상관 히트맵
    fig, ax = plt.subplots(figsize=(7.2, 6))
    im = ax.imshow(corr, cmap='RdBu_r', vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)), corr.columns, rotation=90, fontsize=7); ax.set_yticks(range(len(corr)), corr.index, fontsize=7)
    fig.colorbar(im, shrink=.7, label='스피어만 ρ'); ax.set_title('시험 구·월 입력 18개의 순위상관')
    fig.tight_layout(); fig.savefig(OUT/'fig_e2_corr.png', dpi=200); plt.close(fig)


# ================================================================ 블록 3
def brier_decomp(y, p, bins=10):
    q = pd.qcut(pd.Series(p).rank(method='first'), bins, labels=False)
    d = pd.DataFrame(dict(y=y, p=p, b=q)).groupby('b').agg(n=('y', 'size'), o=('y', 'mean'), f=('p', 'mean'))
    base = np.mean(y); N = len(y)
    rel = (d.n*(d.f - d.o)**2).sum()/N; res = (d.n*(d.o - base)**2).sum()/N
    ece = (d.n*(d.f - d.o).abs()).sum()/N
    return d, dict(reliability=rel, resolution=res, uncertainty=base*(1 - base), ece=ece,
                   binned_sum=rel - res + base*(1 - base), first_bin_n=int(d.n.iloc[0]),
                   first_bin_pred=float(d.f.iloc[0]), first_bin_obs=float(d.o.iloc[0]),
                   brier=float(np.mean((np.asarray(p) - np.asarray(y))**2)))


def block3_logit(stored_check):
    h = 6
    tr = train_rows(h, '2025-01'); target = tr.y6.gt(0).astype(int)
    X = SimpleImputer(strategy='median', keep_empty_features=True).fit_transform(tr[POLICY_SET])
    Z = StandardScaler().fit_transform(X)
    Zc = np.column_stack([np.ones(len(Z)), Z])
    vif = pd.Series([variance_inflation_factor(Zc, i + 1) for i in range(Z.shape[1])], index=POLICY_SET)
    cond = float(np.linalg.cond(Z))
    m = logit().fit(tr[POLICY_SET], target)
    coef = m[-1].coef_[0]
    # 학습 월 12개월 원형 블록 재표본 → 같은 L2 모형 재적합
    months = sorted(tr.ym.unique()); by = {k: g for k, g in tr.groupby('ym')}
    idx = block_index(len(months), 12, 300, seed=7)
    boots = []
    for row in idx:
        b = pd.concat([by[months[i]] for i in row])
        boots.append(logit().fit(b[POLICY_SET], b.y6.gt(0).astype(int))[-1].coef_[0])
    boots = np.array(boots)
    tab = pd.DataFrame(dict(coef=coef, odds_ratio_per_sd=np.exp(coef),
                            or_lo=np.exp(np.quantile(boots, .025, 0)), or_hi=np.exp(np.quantile(boots, .975, 0)),
                            sign_stability=(np.sign(boots) == np.sign(coef)).mean(0), vif=vif.values), index=POLICY_SET)
    tab.to_csv(OUT/'logit_or_vif_2025_6m.csv')
    LOG['vif'] = dict(max=float(vif.max()), max_var=vif.idxmax(), n_over10=int((vif > 10).sum()),
                      over10=vif[vif > 10].round(1).to_dict(), condition_number=cond, train_rows=len(tr),
                      train_months=len(months))
    # 보정·Brier 분해·연도별 하락 진단 (저장된 대표 예측)
    p = stored('logit_full', h)
    cal, dec = brier_decomp(p.up.to_numpy(), p.prob_up.to_numpy()); cal.to_csv(OUT/'logit_calibration_6m.csv')
    LOG['brier_decomp_logit6'] = {k: round(v, 4) for k, v in dec.items()}
    p['year'] = p.ym.str[:4]
    yr = p.groupby('year').apply(lambda g: pd.Series(dict(
        n=len(g), actual_down=int((g.up == 0).sum()), alarms=int((g.up_hat == 0).sum()),
        hits=int(((g.up == 0) & (g.up_hat == 0)).sum()),
        down_recall=((g.up == 0) & (g.up_hat == 0)).sum()/max((g.up == 0).sum(), 1),
        false_alarm_share=((g.up == 1) & (g.up_hat == 0)).sum()/max((g.up_hat == 0).sum(), 1),
        mean_prob=g.prob_up.mean(), up_share=g.up.mean())), include_groups=False)
    yr.to_csv(OUT/'logit_downside_by_year_6m.csv')
    # 월별 잔차 자기상관
    mres = p.groupby('ym').apply(lambda g: g.up.mean() - g.prob_up.mean(), include_groups=False)
    ac = acf(mres, nlags=12, fft=False)
    lb = acorr_ljungbox(mres, lags=[6, 12], return_df=True)
    pd.DataFrame(dict(lag=range(13), acf=ac)).to_csv(OUT/'logit_resid_acf_6m.csv', index=False)
    LOG['resid_acf_6m'] = dict(months=len(mres), acf1=ac[1], acf6=ac[6], acf12=ac[12],
                               ljungbox_p6=float(lb.lb_pvalue.iloc[0]), ljungbox_p12=float(lb.lb_pvalue.iloc[1]),
                               band=1.96/np.sqrt(len(mres)))
    # 그레인저 전제: 서울 월별 계열의 정상성
    g = pd.read_csv(ROOT/'out/granger/monthly.csv')
    ref = pd.read_csv(ROOT/'out/granger/stationarity.csv').set_index('series')
    st = {}
    for c in ('tone', 'price_return'):
        r = ref.loc[c]; x = g[(g.ym >= r.start) & (g.ym <= r.end)][c]
        assert x.notna().all() and len(x) == r.months  # 4.4절과 같은 연속 구간
        st[c] = dict(months=int(len(x)), start=r.start, end=r.end, adf_p=float(adfuller(x, autolag='AIC')[1]),
                     adf_p_granger_file=float(r.p), kpss_p=float(kpss(x, regression='c', nlags='auto')[1]))
    LOG['stationarity'] = st
    # 그림 D1: 보정곡선 + 잔차 ACF
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.6))
    ax[0].plot([0, 1], [0, 1], ls='--', color=GREY, lw=.8)
    ax[0].plot(cal.f, cal.o, marker='o', color=TEAL); ax[0].set_xlim(0, 1); ax[0].set_ylim(0, 1)
    ax[0].set_xlabel('평균 예측 상승확률(10분위)'); ax[0].set_ylabel('실제 상승 비율')
    ax[0].set_title(f"6개월 로지스틱 보정곡선 (ECE {dec['ece']:.3f})")
    ax[1].bar(yr.index, yr.down_recall, color=TEAL, label='하락 재현율')
    ax[1].plot(yr.index, 1 - yr.up_share, color=RED, marker='o', ms=3, label='실제 하락 비율')
    ax[1].set_title('기준연도별 하락 재현율'); ax[1].legend(frameon=False, fontsize=8); ax[1].set_ylim(0, 1)
    ax[2].bar(range(1, 13), ac[1:], color=TEAL); ax[2].axhline(LOG['resid_acf_6m']['band'], ls='--', color=GREY, lw=.8)
    ax[2].axhline(-LOG['resid_acf_6m']['band'], ls='--', color=GREY, lw=.8)
    ax[2].set_title('월별 잔차(실제−예측)의 자기상관'); ax[2].set_xlabel('시차(개월)')
    fig.tight_layout(); fig.savefig(OUT/'fig_d1_logit_diag.png', dpi=200); plt.close(fig)


# ================================================================ 블록 4
def permute_group(rows, models, group, h):
    """같은 시험연도 안에서 달력월을 원형으로 k칸 이동해 변수군 값을 옮긴다(모든 구 동일 대응)."""
    feats = GROUPS[group]; y = f'y{h}'
    panel = DATA.set_index(['gu', 'ym'])
    out = []
    for year, g in rows.groupby('year'):
        m_pol, m_full, pol, full = models[year]
        te = DATA[DATA.common_test & DATA.ym.str.startswith(str(year)) & DATA[y].ne(0)].reset_index(drop=True)
        act = g.yt_active.to_numpy()
        pool = sorted(te.ym.unique()) if group != '영상 제목' else sorted(te.loc[act, 'ym'].unique())
        if len(pool) < 2:
            continue
        base_ba = balanced_accuracy_score(g.up, g.up_hat)
        for k in range(1, len(pool)):
            src = {m: pool[(i + k) % len(pool)] for i, m in enumerate(pool)}
            x = te.copy()
            mask = x.ym.isin(src) & (act if group == '영상 제목' else True)
            keys = list(zip(x.loc[mask, 'gu'], x.loc[mask, 'ym'].map(src)))
            x.loc[mask, feats] = panel.reindex(keys)[feats].to_numpy()
            prob = m_pol.predict_proba(x[[f for f in pol]])[:, 1]
            if act.any():
                prob[act] = m_full.predict_proba(x.loc[act, full])[:, 1]
            hat = (prob >= .5).astype(int)
            out.append(dict(group=group, year=year, shift=k, changed=int((hat != g.up_hat.to_numpy()).sum()),
                            drop=base_ba - balanced_accuracy_score(g.up, hat)))
    return out


def block4_boosting(log6):
    res, imp, abl, tunes, curves = [], [], [], [], {}
    for h in dc.HORIZONS:
        hg, hg_models, tune = outer_run(h, hgb, tune=True, keep_models=(h == 6)); tunes.append(tune)
        lg, lg_models, _ = (outer_run(h, logit, keep_models=True) if h != 6 else log6)
        maj, rf, sl = stored('majority', h), stored('forest_full', h), stored('logit_full', h)
        for name, r in (('부스팅(HGB, 내부 튜닝)', hg), ('L2 로지스틱', sl), ('랜덤포레스트', rf)):
            z = pair(r, maj, 'a', 'b')
            res.append(dict(h=h, model=name, ba=ba(r), auc=roc_auc_score(r.up, r.prob_up),
                            ap_down=average_precision_score(1 - r.up, 1 - r.prob_up),
                            down_recall=((r.up == 0) & (r.up_hat == 0)).sum()/(r.up == 0).sum(),
                            **{f'vs_majority_{k}': v for k, v in paired_ba(z, 'a', 'b').items() if k in ('delta', 'lo', 'hi')}))
        z = pair(hg, sl, 'a', 'b'); r = paired_ba(z, 'a', 'b')
        res.append(dict(h=h, model='부스팅 − 로지스틱', ba=r['delta'], vs_majority_lo=r['lo'], vs_majority_hi=r['hi']))
        if h == 6:
            curves = dict(logit=sl, forest=rf, hgb=hg)
            for grp in GROUPS:
                imp += [dict(model='L2 로지스틱', **d) for d in permute_group(sl.assign(year=sl.ym.str[:4].astype(int)).reset_index(drop=True), lg_models, grp, h)]
                imp += [dict(model='부스팅', **d) for d in permute_group(hg.reset_index(drop=True), hg_models, grp, h)]
        # 제외(drop-one-group) 비교: 뉴스, 정책, 파생변수
        for label, drop in (('뉴스 제외', dc.NEWS), ('정책 제외', dc.POLICY),
                            ('파생변수 제외(전세가율·과거 변동률)', ['jeonse_ratio', 'past1', 'past3', 'ret6', 'ret12'])):
            for mname, make, full_rows in (('L2 로지스틱', logit, sl),):
                d, _, _ = outer_run(h, make, drop=drop)
                r = paired_ba(pair(d, full_rows, 'a', 'b'), 'a', 'b')
                abl.append(dict(h=h, model=mname, variant=label, ba_variant=ba(d), ba_full=ba(full_rows), **r))
    res = pd.DataFrame(res); res.to_csv(OUT/'boost_compare.csv', index=False)
    pd.concat(tunes).to_csv(OUT/'boost_inner_tuning.csv', index=False)
    imp = pd.DataFrame(imp); imp.to_csv(OUT/'perm_importance_6m_raw.csv', index=False)
    impg = imp.groupby(['model', 'group']).drop.agg(['mean', 'std', 'size']).reset_index()
    impg.to_csv(OUT/'perm_importance_6m.csv', index=False)
    abl = pd.DataFrame(abl); abl.to_csv(OUT/'ablation_drop_group.csv', index=False)
    tn = pd.concat(tunes, ignore_index=True)
    chosen = tn.loc[tn.groupby(['h', 'start']).val_ba.idxmax()]
    LOG['boost'] = dict(chosen_params=chosen[['h', 'start', 'learning_rate', 'max_leaf_nodes', 'min_samples_leaf', 'val_ba']]
                        .assign(start=lambda d: d.start).to_dict('records'))
    # 그림 B1: 6개월 ROC·PR(하락)·변수군 중요도
    fig, ax = plt.subplots(1, 3, figsize=(12.5, 3.8))
    for (k, r), c, lab in zip(curves.items(), [TEAL, ORANGE, '#5b6ab0'], ['L2 로지스틱', '랜덤포레스트', '부스팅']):
        fpr, tpr, _ = roc_curve(r.up, r.prob_up); ax[0].plot(fpr, tpr, color=c, label=f'{lab} AUC {roc_auc_score(r.up, r.prob_up):.3f}')
        pr, rc, _ = precision_recall_curve(1 - r.up, 1 - r.prob_up)
        ax[1].plot(rc, pr, color=c, label=f'{lab} AP {average_precision_score(1 - r.up, 1 - r.prob_up):.3f}')
    ax[0].plot([0, 1], [0, 1], ls='--', color=GREY, lw=.8); ax[0].set_title('6개월 ROC'); ax[0].legend(frameon=False, fontsize=8)
    ax[0].set_xlabel('거짓 양성률'); ax[0].set_ylabel('참 양성률(상승)')
    base = 1 - curves['logit'].up.mean(); ax[1].axhline(base, ls='--', color=GREY, lw=.8)
    ax[1].set_title(f'6개월 하락 정밀도–재현율 (기준선 {base:.2f})'); ax[1].set_xlabel('하락 재현율'); ax[1].set_ylabel('하락 정밀도')
    ax[1].legend(frameon=False, fontsize=8)
    w = impg[impg.model == 'L2 로지스틱'].set_index('group').reindex(list(GROUPS))
    w2 = impg[impg.model == '부스팅'].set_index('group').reindex(list(GROUPS))
    yy = np.arange(len(GROUPS))
    ax[2].barh(yy + .2, w['mean']*100, .38, xerr=w['std']*100, color=TEAL, label='L2 로지스틱')
    ax[2].barh(yy - .2, w2['mean']*100, .38, xerr=w2['std']*100, color='#5b6ab0', label='부스팅')
    ax[2].set_yticks(yy, list(GROUPS)); ax[2].invert_yaxis(); ax[2].axvline(0, color='k', lw=.6)
    ax[2].set_title('변수군 순열 중요도(월 원형 이동, ΔBA %p)'); ax[2].legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(OUT/'fig_b1_roc_pr_importance.png', dpi=200); plt.close(fig)


# ================================================================ 블록 5
def gu_features(d):
    return d.groupby('gu').agg(로그가격=('price_lag', lambda s: np.log(s).mean()), 변동성=('past1', 'std'),
                               전세가율=('jeonse_ratio', 'mean'), 로그거래량=('log_trades', 'mean'),
                               건축연수=('age', 'mean'), 자체뉴스비율=('use_city', lambda s: 1 - s.mean()))


def kmeans_labels(X, k, seed):
    return KMeans(k, n_init=1, random_state=seed).fit_predict(X)


def block5_clusters():
    pre = DATA[DATA.ym < '2019-01']
    F = gu_features(pre); X = StandardScaler().fit_transform(F)
    rows = []
    for k in range(3, 7):
        labs = [kmeans_labels(X, k, s) for s in range(10)]
        aris = [adjusted_rand_score(a, b) for a, b in itertools.combinations(labs, 2)]
        best = KMeans(k, n_init=10, random_state=0).fit(X)
        a = StandardScaler().fit_transform(gu_features(DATA[DATA.ym < '2017-01']))
        b = StandardScaler().fit_transform(gu_features(DATA[(DATA.ym >= '2017-01') & (DATA.ym < '2019-01')]))
        per = adjusted_rand_score(KMeans(k, n_init=10, random_state=0).fit_predict(a),
                                  KMeans(k, n_init=10, random_state=0).fit_predict(b))
        rows.append(dict(k=k, inertia=best.inertia_, silhouette=silhouette_score(X, best.labels_),
                         seed_ari_mean=np.mean(aris), seed_ari_min=np.min(aris), period_ari=per))
    ks = pd.DataFrame(rows); ks.to_csv(OUT/'cluster_k_selection.csv', index=False)
    ok = ks[ks.seed_ari_mean >= .7]
    k = int((ok if len(ok) else ks).sort_values('silhouette', ascending=False).k.iloc[0])
    km = KMeans(k, n_init=10, random_state=0).fit(X)
    F['cluster'] = km.labels_
    prof = F.groupby('cluster').mean().round(3)
    prof['구'] = F.groupby('cluster').apply(lambda g: ', '.join(g.index), include_groups=False)
    prof.to_csv(OUT/'cluster_profile.csv')
    pca = PCA(2).fit(X); P = pca.transform(X)
    load = pd.DataFrame(pca.components_.T, index=F.columns[:-1], columns=['PC1', 'PC2']); load.to_csv(OUT/'cluster_pca_loadings.csv')
    # 군집별 6개월 성능
    p = stored('logit_full', 6).merge(F.cluster.rename('cluster'), left_on='gu', right_index=True)
    seg = p.groupby('cluster').apply(lambda g: pd.Series(dict(
        n=len(g), ba=ba(g), down_recall=((g.up == 0) & (g.up_hat == 0)).sum()/max((g.up == 0).sum(), 1),
        down_share=(g.up == 0).mean())), include_groups=False)
    overall_err = 1 - ba(p); seg['err_ratio'] = (1 - seg.ba)/overall_err
    seg.to_csv(OUT/'cluster_segment_6m.csv')
    LOG['cluster'] = dict(k=k, criterion_met=bool(len(ok)), table=ks.round(3).to_dict('records'),
                          pca_var=pca.explained_variance_ratio_.round(3).tolist(),
                          segment=seg.round(3).reset_index().to_dict('records'))
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    ax[0].plot(ks.k, ks.silhouette, marker='o', color=TEAL, label='실루엣')
    ax[0].plot(ks.k, ks.seed_ari_mean, marker='s', color=ORANGE, label='초기값 ARI(평균)')
    ax[0].plot(ks.k, ks.period_ari, marker='^', color=RED, label='기간 ARI(2014–16 vs 2017–18)')
    ax[0].axhline(.7, ls='--', color=GREY, lw=.8); ax[0].set_xticks(ks.k); ax[0].set_xlabel('K')
    a2 = ax[0].twinx(); a2.plot(ks.k, ks.inertia, ls=':', color='k', label='관성(엘보)'); a2.set_ylabel('관성')
    ax[0].legend(frameon=False, fontsize=8, loc='lower left'); ax[0].set_title('K 선택 기준')
    cols = plt.cm.tab10(np.arange(k))
    for i, g in enumerate(F.index):
        ax[1].scatter(P[i, 0], P[i, 1], color=cols[F.cluster.iloc[i]], s=30)
        ax[1].annotate(g, P[i], fontsize=7.5, xytext=(3, 2), textcoords='offset points')
    ax[1].set_xlabel(f'PC1 ({pca.explained_variance_ratio_[0]:.0%})'); ax[1].set_ylabel(f'PC2 ({pca.explained_variance_ratio_[1]:.0%})')
    ax[1].set_title(f'2019년 이전 구별 특성의 PCA와 K={k} 군집')
    fig.tight_layout(); fig.savefig(OUT/'fig_c1_clusters.png', dpi=200); plt.close(fig)


# ================================================================ 블록 6
def block6_blocks():
    rows = []
    for h in dc.HORIZONS:
        sl, maj, rf = stored('logit_full', h), stored('majority', h), stored('forest_full', h)
        for L in (6, 12, 18):
            for ref, rr in (('항상 상승(다수 방향)', maj), ('랜덤포레스트', rf)):
                rows.append(dict(h=h, comparison=f'로지스틱 − {ref}', **paired_ba(pair(sl, rr, 'a', 'b'), 'a', 'b', L=L)))
    t = pd.DataFrame(rows); t.to_csv(OUT/'block_length_sensitivity.csv', index=False)
    # 6개월 ΔAUC (로지스틱 − 랜덤포레스트), 같은 월 블록
    z = pair(stored('logit_full', 6), stored('forest_full', 6), 'a', 'b')
    months = sorted(z.ym.unique()); by = {m: g for m, g in z.groupby('ym')}
    idx = block_index(len(months), 12, 2000)
    obs = roc_auc_score(z.up, z.prob_up_a) - roc_auc_score(z.up, z.prob_up_b)
    d = []
    for row in idx:
        b = pd.concat([by[months[i]] for i in row]); d.append(roc_auc_score(b.up, b.prob_up_a) - roc_auc_score(b.up, b.prob_up_b))
    LOG['delta_auc_6m_logit_minus_forest'] = dict(delta=obs, lo=float(np.quantile(d, .025)), hi=float(np.quantile(d, .975)))


def main():
    # 0. 재현 검사: 본 스크립트의 확장창이 저장된 대표 예측을 그대로 재현하는가
    log6 = outer_run(6, logit, keep_models=True)
    s = stored('logit_full', 6)
    z = log6[0].merge(s[['gu', 'ym', 'prob_up']], on=['gu', 'ym'], validate='one_to_one')
    assert len(z) == len(s) and np.allclose(z.prob_up_x, z.prob_up_y, atol=1e-9), 'stored predictions not reproduced'
    LOG['reproduction'] = dict(rows=len(z), max_abs_diff=float((z.prob_up_x - z.prob_up_y).abs().max()), ba=ba(log6[0]))
    block1_quality(); block2_eda(); block3_logit(log6); block4_boosting(log6); block5_clusters(); block6_blocks()
    (OUT/'summary.json').write_text(json.dumps(LOG, ensure_ascii=False, indent=1, default=float))
    print(json.dumps(LOG, ensure_ascii=False, indent=1, default=float)[:6000])


if __name__ == '__main__':
    main()
