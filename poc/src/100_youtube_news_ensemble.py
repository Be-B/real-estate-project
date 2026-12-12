"""유튜브 점수와 뉴스 지수를 함께 넣은 앙상블 모델 — 시점 규칙을 지킨 설계 (2026-12-13, 2판).

사용자 질문(2026-12-13): "유튜버 그리고 뉴스 기사를 앙상블 모델로 만든다면요?" 결과를 본 뒤 추가한 사후 분석이다.

[2판에서 바꾼 것 — Codex 적대적 검토(reports/codex_audit/검증메모.md)를 확인하고 반영]
  1판은 '전망한 달의 월 평균 가격 → h개월 뒤 월 평균 가격'을 맞혔고 다음 문제가 있었다. 모두 직접 재현해 확인했다.
  (가) 입력 채널을 전 기간의 점수 달 수로 골랐다(평가 시점에는 알 수 없는 정보).          → 평가할 달마다 학습 구간 안에서 24개월 이상 점수가 있는 채널만 쓴다.
  (나) 학습에 '평가하는 달에 끝나는 결과'까지 넣었다.                                    → 결과가 나오고 14일(지수) 또는 한 달(실거래)이 지난 것만 학습에 쓴다.
  (다) 기준 달의 평균 가격에서 출발해, 예측하는 시점에 이미 지나간 움직임이 목표에 섞였다. → 지수는 월말 다음 첫 조사일에서 출발해 4·9·13주 뒤 첫 조사일까지를 맞힌다.
  (라) 2026년 기사로 학습한 ax 뉴스 지수를 과거에 썼다.                                  → 본 분석의 뉴스 입력은 규칙 지수 하나. ax 지수는 '사후 민감도' 묶음에서만 쓴다.
  (마) 실거래 기준에서 ±1% 안의 보합 달을 뺐다(미래 결과로 표본을 고른 것).              → 모든 달을 쓴다. 목표는 '올랐는가(변화율 > 0)'.
  (바) 비교 기준이 '항상 상승'뿐이었다.                                                  → '직전 추세의 부호'(추세가 +면 상승)를 기준선에 더했다.
  (사) 여러 조합 중 좋은 것을 같은 표본의 95% 구간으로 판정했다.                          → 주 비교 6개(지수 2 × 기한 3)를 함께 보는 Bonferroni 구간을 같이 낸다.

[설계 A — 공식 지수, 월말 기준] 예측 시점 = t월 말일.
  입력  추세   : 월말 14일 전까지 조사된 지수의 13주(91일) 변화율. 14일은 공표가 끝났다고 보는 여유(실제 공표일 기록을 대신한 가정)
        뉴스   : t월 규칙 지수(월말에 완성). 2020-07 결측은 앞 달 값
        유튜브 : t월 채널별 대표 점수(-2 ~ +2), 없는 달은 0
  목표  월말 다음 첫 조사일의 지수 → 그날에서 7w일이 지난 뒤 첫 조사일의 지수가 올랐는가. w = 4·9·13(1·2·3개월), 2(보름, 보조)
  학습  목표의 종료 조사일 + 14일 ≤ 예측 시점인 달만
[설계 B — 실거래, 월 단위] 가격이 월 단위라 A처럼 만들 수 없다. 목표 = t월 가격 → t+h월 가격이 올랐는가(h = 1·2·3). 추세 = t-4월 → t-1월.
  학습은 u+h ≤ t-1인 달만. t월 가격에는 예측 시점 전의 거래가 들어 있고, 신고 지연·취소를 반영한 그때의 값이 아니라 수집 시점의 값이다.
[모델] 로지스틱 회귀, 랜덤포레스트(300그루, 잎 최소 3), 그래디언트 부스팅(100그루, 깊이 2, 학습률 0.1), 세 모델 확률의 평균(합의 앙상블). 설정은 조정하지 않았다.
[검증] 순차 검증. 학습 24개월 이상, 두 결과가 모두 있어야 한다.
[구간] 같은 달끼리 짝지은 차이의 원형 블록 붓스트랩(블록 3개월, 10,000회, 시드 42). 95% 구간과 Bonferroni(6개) 구간.
[남은 한계] 대표 영상은 수집 시점의 누적 조회수로 골랐다(나중에 인기를 얻은 영상이 뽑혔을 수 있다). 점수는 2026년에 AI가 매겼다.
  규칙 지수의 단어 규칙도 이 프로젝트에서 만든 것이다. 하락기가 사실상 한 번이다. 상관관계이며 인과가 아니다.

출력: reports/youtube_monthly/앙상블_유튜브_뉴스.xlsx, poc/out/youtube_news_ensemble/{model_scores, input_ablation, group_importance, predictions, run_info}.csv
실행: poc/.venv/bin/python -I poc/src/100_youtube_news_ensemble.py
"""
import hashlib
import importlib.util
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings('ignore')
POC = Path(__file__).resolve().parents[1]
YT = POC.parent / 'reports/youtube_monthly'
OUT = POC / 'out/youtube_news_ensemble'      # 채널명이 없는 집계 표만 둔다(저장소에 올리는 폴더)
SEED, MIN_TRAIN, MIN_CH_MONTHS, R, B, L, N_PRIMARY = 42, 24, 24, 20, 10000, 3, 6
FIRST, LAST = '2020-01', '2026-04'
WEEKS = {0.5: 2, 1: 4, 2: 9, 3: 13}          # [2026-12-13 사용자 지시] 1·2·3개월이 본 분석. 보름(2주)은 보조
EMBARGO = 14                                 # 지수 공표 여유(일)
FULL = '추세+뉴스+유튜브'
SETS = ['추세', '뉴스', '유튜브', '추세+뉴스', '추세+유튜브', '뉴스+유튜브', FULL, '추세+뉴스+유튜브(평균)', '추세+뉴스+ax+유튜브(사후 민감도)']
MODELS = ['로지스틱', '랜덤포레스트', '그래디언트 부스팅', '합의 앙상블']
r1 = lambda v, k=1: None if v is None or pd.isna(v) else round(float(v), k)


def fit_predict(X, y, tr, i):
    """평가 달 i 하나에 대한 세 모델과 합의 앙상블의 상승 확률. 모델도 돌려준다(중요도 계산용)."""
    sc = StandardScaler().fit(X[tr])
    lr = LogisticRegression(max_iter=1000).fit(sc.transform(X[tr]), y[tr])
    rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=SEED).fit(X[tr], y[tr])
    gb = GradientBoostingClassifier(n_estimators=100, max_depth=2, learning_rate=0.1, random_state=SEED).fit(X[tr], y[tr])

    def prob(Z):
        a, b, c = lr.predict_proba(sc.transform(Z))[:, 1], rf.predict_proba(Z)[:, 1], gb.predict_proba(Z)[:, 1]
        return np.vstack([a, b, c, (a + b + c) / 3])
    return prob(X[[i]])[:, 0], prob


def work(X, y, plan):
    """한 (설계, 가격 기준, 기한)의 순차 검증. plan: 평가 달마다 {i, tr, cols(묶음별 열), groups(전체 입력 안에서의 묶음 위치)}."""
    probs = {s: np.zeros((len(plan), 4)) for s in SETS}
    fns = []
    for j, p in enumerate(plan):
        for s in SETS:
            pr, fn = fit_predict(X[:, p['cols'][s]], y, p['tr'], p['i'])
            probs[s][j] = pr
            if s == FULL:
                fns.append(fn)
    tests = np.array([p['i'] for p in plan])
    yt = y[tests]
    prng = np.random.default_rng(SEED)
    perms = [prng.permutation(len(plan)) for _ in range(R)]
    base = ((probs[FULL] - yt[:, None]) ** 2).mean(axis=0)
    imp = {}
    for g in ('추세', '뉴스', '유튜브'):
        inc = np.zeros((R, 4))
        for j, (p, fn) in enumerate(zip(plan, fns)):
            cols = np.array(p['cols'][FULL])
            pos = p['groups'][g]
            Z = np.repeat(X[[p['i']]][:, cols], R, axis=0)
            for r in range(R):
                Z[r, pos] = X[tests[perms[r][j]], cols[pos]]      # 같은 열을 다른 평가 달의 값으로 바꾼다
            inc += (fn(Z).T - yt[j]) ** 2
        imp[g] = inc / len(plan) - base
    return probs, imp


def boot(diff, idx):
    """짝지은 차이의 평균: 95% 구간과 Bonferroni(N_PRIMARY개) 구간."""
    if np.allclose(diff, diff[0]):
        return (None,) * 4
    m = diff[idx].mean(axis=1)
    a = 100 * 0.05 / N_PRIMARY / 2
    return tuple(np.percentile(m, [2.5, 97.5, a, 100 - a]))


def verdict(lo, hi, better_high=True):
    if lo is None:
        return '판단 불가'
    if better_high:
        return '높음' if lo > 0 else '낮음' if hi < 0 else '구분 불가'
    return '나음' if hi < 0 else '못함' if lo > 0 else '구분 불가'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def main():
    _s = importlib.util.spec_from_file_location('m99', POC / 'src/99_youtube_horizon_checks.py')
    m99 = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(m99)
    m95, m90, m66 = m99.m95, m99.m90, m99.m66
    d, cells = m95.all_rows()
    per = pd.period_range(FIRST, LAST, freq='M')
    months = [str(p) for p in per]
    ME = per.to_timestamp('M')                                              # 각 달의 말일 = 예측 시점
    raw = cells.pivot(index='ym', columns='channel', values='score').reindex(months)      # 점수 없는 달은 NaN
    news = pd.read_csv(POC / 'out/lag2020/monthly_index.csv', index_col='ym')[['tone_rule', 'tone_ax']].sort_index().ffill().reindex(months)
    assert news.notna().all().all()
    ch = list(raw.columns)
    base_cols = pd.DataFrame({'N': news.tone_rule.values, 'A': news.tone_ax.values, 'M': raw.mean(axis=1).values}, index=months)

    def make_plan(tab, y, ready, asof):
        """tab: 유효한 달의 입력 표(T, N, A, M, 채널들). ready: 그 달의 결과를 알게 되는 날. asof: 예측 시점."""
        cols_ix = {c: k for k, c in enumerate(tab.columns)}
        T, N, A, M = [cols_ix['T']], [cols_ix['N']], [cols_ix['A']], [cols_ix['M']]
        rawv = tab[ch].to_numpy(float)
        plan = []
        for i in range(len(tab)):
            tr = np.flatnonzero(ready <= asof[i])
            if len(tr) < MIN_TRAIN or len(set(y[tr])) < 2:
                continue
            ok = [cols_ix[c] for k, c in enumerate(ch) if np.isfinite(rawv[tr, k]).sum() >= MIN_CH_MONTHS]   # 학습 구간 안에서 고른 채널
            Y = ok if ok else M
            cols = {'추세': T, '뉴스': N, '유튜브': Y, '추세+뉴스': T + N, '추세+유튜브': T + Y, '뉴스+유튜브': N + Y, FULL: T + N + Y,
                    '추세+뉴스+유튜브(평균)': T + N + M, '추세+뉴스+ax+유튜브(사후 민감도)': T + N + A + Y}
            plan.append(dict(i=i, tr=tr, cols=cols, groups={'추세': [0], '뉴스': [1], '유튜브': list(range(2, 2 + len(Y)))}, n_ch=len(ok)))
        return plan

    jobs, meta = [], []
    # ---------- 설계 A: 공식 지수, 월말 기준
    wk = m99.weekly()
    for name, s in wk.items():
        cut = ME - pd.Timedelta(days=EMBARGO)
        trend = (s.asof(cut).values / s.asof(cut - pd.Timedelta(days=91)).values - 1) * 100
        b_ix = s.index.searchsorted(ME, side='right')
        begin = s.index[b_ix]
        for h, w in WEEKS.items():
            e_ix = s.index.searchsorted(begin + pd.Timedelta(days=7 * w), side='left')
            assert e_ix.max() < len(s)
            end = s.index[e_ix]
            y = (s.values[e_ix] > s.values[b_ix]).astype(int)
            tab = pd.concat([pd.DataFrame({'T': trend}, index=months), base_cols, raw], axis=1)
            plan = make_plan(tab, y, (end + pd.Timedelta(days=EMBARGO)).values, ME.values)
            for p in plan:
                assert end[p['tr']].max() < ME[p['i']] < begin[p['i']]            # 학습 결과는 예측 시점 전에 끝나고, 목표는 예측 시점 뒤에 시작한다
            X = tab.fillna(0.0).to_numpy(float)
            jobs.append(delayed(work)(X, y, plan))
            meta.append(dict(설계='A 지수·월말 기준', 가격기준=name, h=h, 주=w, plan=plan, y=y, mom=(trend > 0).astype(float), months=months,
                             begin=[str(x.date()) for x in begin], end=[str(x.date()) for x in end], span=(end - begin).days.values))
    # ---------- 설계 B: 실거래, 월 단위
    pos = {m: k for k, m in enumerate(months)}
    for name in ('구 중위가 평균', '같은 단지·면적 짝'):
        for h in (1, 2, 3):
            x = d[(d.measure == name) & (d.h == h)].drop_duplicates('ym').set_index('ym')[['actual', 'mom']].reindex(months).dropna()
            ms = list(x.index)
            k = np.array([pos[m] for m in ms])
            y = (x.actual.values > 0).astype(int)
            tab = pd.concat([pd.DataFrame({'T': x.mom.values}, index=ms), base_cols.loc[ms], raw.loc[ms]], axis=1)
            plan = make_plan(tab, y, k + h + 1, k)                                # u+h ≤ t-1
            jobs.append(delayed(work)(tab.fillna(0.0).to_numpy(float), y, plan))
            meta.append(dict(설계='B 실거래·월 단위', 가격기준=name, h=h, 주=None, plan=plan, y=y, mom=(x.mom.values > 0).astype(float), months=ms,
                             begin=ms, end=[m66.add_months(m, h) for m in ms], span=np.full(len(ms), np.nan)))
    out = Parallel(n_jobs=-1)(jobs)

    rng = np.random.default_rng(SEED)
    res, cmp_rows, imp_rows, pred_rows = [], [], [], []
    for mt, (probs, imp) in zip(meta, out):
        plan = mt['plan']
        tests = np.array([p['i'] for p in plan])
        yt = mt['y'][tests].astype(float)
        n = len(yt)
        idx = ((rng.integers(n, size=(B, (n + L - 1) // L, 1)) + np.arange(L)) % n).reshape(B, -1)[:, :n]      # 원형 블록
        always, mom = yt.copy(), (mt['mom'][tests] == yt).astype(float)
        base = dict(설계=mt['설계'], 가격기준=mt['가격기준'], h=mt['h'], 주=mt['주'], 평가_달=n, 평가_첫달=mt['months'][tests[0]], 평가_끝달=mt['months'][tests[-1]],
                    오른달=int(yt.sum()), 비상승달=int(n - yt.sum()), 입력_채널수=f"{min(p['n_ch'] for p in plan)}~{max(p['n_ch'] for p in plan)}",
                    학습_달=f"{min(len(p['tr']) for p in plan)}~{max(len(p['tr']) for p in plan)}")
        hits = {s: ((probs[s] > 0.5).astype(float) == yt[:, None]).astype(float) for s in SETS}
        brier = {s: (probs[s] - yt[:, None]) ** 2 for s in SETS}
        for s in SETS:
            for k, mod in enumerate(MODELS):
                hit, p = hits[s][:, k], probs[s][:, k]
                a = boot(hit - always, idx)
                b = boot(hit - mom, idx)
                tpr = hit[yt == 1].mean() if yt.sum() else np.nan
                tnr = hit[yt == 0].mean() if (1 - yt).sum() else np.nan
                res.append(dict(**base, 입력=s, 모델=mod, 적중률_pct=r1(100 * hit.mean()), 오른달_맞힘_pct=r1(100 * tpr), 비상승달_맞힘_pct=r1(100 * tnr), 균형적중률_pct=r1(100 * np.nanmean([tpr, tnr])),
                                AUC=round(roc_auc_score(yt, p), 3) if 0 < yt.sum() < n else None, Brier=round(float(brier[s][:, k].mean()), 4),
                                항상상승_pct=r1(100 * always.mean()), 항상상승_차이_pp=r1(100 * (hit - always).mean()), 항상상승_lo=r1(100 * a[0]) if a[0] is not None else None,
                                항상상승_hi=r1(100 * a[1]) if a[0] is not None else None, 항상상승_판정=verdict(a[0], a[1]),
                                항상상승_Bonf_lo=r1(100 * a[2]) if a[0] is not None else None, 항상상승_Bonf_hi=r1(100 * a[3]) if a[0] is not None else None, 항상상승_Bonf_판정=verdict(a[2], a[3]),
                                직전추세부호_pct=r1(100 * mom.mean()), 직전추세_차이_pp=r1(100 * (hit - mom).mean()), 직전추세_lo=r1(100 * b[0]) if b[0] is not None else None,
                                직전추세_hi=r1(100 * b[1]) if b[0] is not None else None, 직전추세_판정=verdict(b[0], b[1]),
                                직전추세_Bonf_lo=r1(100 * b[2]) if b[0] is not None else None, 직전추세_Bonf_hi=r1(100 * b[3]) if b[0] is not None else None, 직전추세_Bonf_판정=verdict(b[2], b[3])))
        for target, ref in [(FULL, r) for r in SETS if r != FULL] + [('뉴스+유튜브', '뉴스'), ('뉴스+유튜브', '유튜브')]:
            for k, mod in enumerate(MODELS):
                a = boot(hits[target][:, k] - hits[ref][:, k], idx)
                b = boot(brier[target][:, k] - brier[ref][:, k], idx)
                cmp_rows.append(dict(**base, 모델=mod, 비교=f'{target}  대  {ref}', 적중_앞_pct=r1(100 * hits[target][:, k].mean()), 적중_뒤_pct=r1(100 * hits[ref][:, k].mean()),
                                     적중_차이_pp=r1(100 * (hits[target][:, k] - hits[ref][:, k]).mean()), 적중_lo=r1(100 * a[0]) if a[0] is not None else None,
                                     적중_hi=r1(100 * a[1]) if a[0] is not None else None, 적중_판정=verdict(a[0], a[1]),
                                     적중_Bonf_lo=r1(100 * a[2]) if a[0] is not None else None, 적중_Bonf_hi=r1(100 * a[3]) if a[0] is not None else None,
                                     Brier_차이=round(float((brier[target][:, k] - brier[ref][:, k]).mean()), 4), Brier_lo=round(b[0], 4) if b[0] is not None else None,
                                     Brier_hi=round(b[1], 4) if b[0] is not None else None, Brier_판정=verdict(b[0], b[1], better_high=False)))
        for g, inc in imp.items():
            for k, mod in enumerate(MODELS):
                v = inc[:, k]
                imp_rows.append(dict(설계=mt['설계'], 가격기준=mt['가격기준'], h=mt['h'], 모델=mod, 묶음=g, 중요도_평균=round(float(v.mean()), 4), 중요도_표준편차=round(float(v.std()), 4),
                                     뚜렷함='예' if v.mean() > 2 * v.std() and v.mean() > 0 else '아니오'))
        for j, p in enumerate(plan):
            i = p['i']
            pred_rows.append(dict(설계=mt['설계'], 가격기준=mt['가격기준'], h=mt['h'], 예측_달=mt['months'][i], 목표_시작=mt['begin'][i], 목표_종료=mt['end'][i], 경과_일=mt['span'][i],
                                  학습_달=len(p['tr']), 입력_채널수=p['n_ch'], 올랐나=int(yt[j]), 직전추세_부호=int(mt['mom'][i]),
                                  **{f'p_{s}': round(float(probs[s][j, 3]), 4) for s in SETS}))
    res, cmp_, imp, pred = pd.DataFrame(res), pd.DataFrame(cmp_rows), pd.DataFrame(imp_rows), pd.DataFrame(pred_rows)
    files = [YT / '셀별_가격대조.csv', POC / 'out/lag2020/monthly_index.csv', POC / 'data/raw/weekly_index/reb_매매가격지수.csv', POC / 'data/raw/weekly_index/kb_아파트_가격지수.csv']
    info = pd.DataFrame([dict(항목=f'입력 파일 sha256 앞 16자: {f.name}', 값=sha(f)) for f in files]
                        + [dict(항목='유튜브 채널 수(점수 있는 채널 전체)', 값=len(ch)), dict(항목='점수 있는 채널·월', 값=int(raw.notna().sum().sum())),
                           dict(항목='대상 달', 값=f'{FIRST} ~ {LAST} ({len(months)}개월)'), dict(항목='기한(주)', 값=str(WEEKS)), dict(항목='공표 여유(일)', 값=EMBARGO),
                           dict(항목='붓스트랩', 값=f'원형 블록 {L}개월, {B}회, 시드 {SEED}'), dict(항목='Bonferroni 비교 수', 값=N_PRIMARY),
                           dict(항목='실행 시각', 값=pd.Timestamp.now().strftime('%Y-%m-%d %H:%M'))])
    guide = pd.DataFrame({'항목': ['무엇을 했나', '시점 규칙', '입력 묶음', '모델', '읽는 법', '주 비교', '한계'],
                          '설명': ['월말에 그때까지 나온 자료(직전 가격 추세, 그 달 뉴스 지수, 그 달 유튜브 채널 점수)로 이후 1·2·3개월 서울 아파트 가격의 방향을 맞히는 모델을 만들었다.',
                                 '설계 A(공식 지수): 예측 시점은 월말. 추세는 월말 14일 전까지 조사된 값, 목표는 월말 다음 첫 조사일부터, 학습은 결과가 나오고 14일이 지난 달만, 채널은 학습 구간 안에서 고른다. '
                                 '설계 B(실거래): 가격이 월 단위라 기준 달 가격에서 출발한다. 기준 달에는 예측 시점 전의 거래가 들어 있고 값도 수집 시점의 것이다.',
                                 '추세 = 직전 13주(또는 3개월) 변화율. 뉴스 = 규칙 지수. 유튜브 = 채널별 월 대표 점수. (사후 민감도) 묶음만 2026년 기사로 학습한 ax 지수를 더했다.',
                                 '로지스틱 회귀, 랜덤포레스트, 그래디언트 부스팅, 세 모델 확률의 평균(합의 앙상블). 설정값은 조정하지 않았다.',
                                 '기준선은 둘이다. 항상 상승, 그리고 직전 추세의 부호(추세가 +면 상승). 구간이 0을 포함하면 구분 불가다. Brier는 확률 예측의 오차로 작을수록 좋다.',
                                 f'전체 입력(추세+뉴스+유튜브) 합의 앙상블을 지수 2개 × 기한 3개에서 기준선과 비교하는 {N_PRIMARY}개가 주 비교다. 여러 개를 함께 보므로 Bonferroni 구간도 같이 냈다.',
                                 '사후 분석. 대표 영상은 수집 시점의 누적 조회수로 골랐다. 유튜브 점수는 2026년에 AI가 매겼다. 규칙 지수의 단어 규칙은 이 프로젝트에서 만들었다. 하락기가 사실상 한 번이다. 상관관계이며 인과가 아니다.']})
    OUT.mkdir(parents=True, exist_ok=True)
    for name, df in (('model_scores', res), ('input_ablation', cmp_), ('group_importance', imp), ('predictions', pred), ('run_info', info)):
        df.to_csv(OUT / f'{name}.csv', index=False, encoding='utf-8-sig')
    with pd.ExcelWriter(YT / '앙상블_유튜브_뉴스.xlsx', engine='openpyxl') as xw:
        guide.to_excel(xw, sheet_name='설명', index=False)
        for name, df in (('모델 비교', res), ('입력을 줄였을 때', cmp_), ('묶음별 중요도', imp), ('월별 예측', pred), ('실행 정보', info)):
            df.to_excel(xw, sheet_name=name, index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = 'A2'
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 15
        xw.book['설명'].column_dimensions['B'].width = 150
    pd.set_option('display.width', 280)
    pd.set_option('display.max_columns', 40)
    pd.set_option('display.max_rows', 500)
    v = res[res.모델 == '합의 앙상블']
    print('== 합의 앙상블 적중률(%) [입력 묶음별]')
    t = v.pivot(index=['설계', '가격기준', 'h'], columns='입력', values='적중률_pct')[SETS]
    k = v.drop_duplicates(['설계', '가격기준', 'h']).set_index(['설계', '가격기준', 'h'])
    t.insert(0, '직전추세부호', k.직전추세부호_pct)
    t.insert(0, '항상상승', k.항상상승_pct)
    t.insert(0, '평가달(비상승)', k.apply(lambda r: f'{r.평가_달}({r.비상승달})', axis=1))
    print(t.to_string())
    print('\n== 전체 입력 합의 앙상블 대 기준선')
    f = v[v.입력 == FULL]
    print(f[['설계', '가격기준', 'h', '평가_달', '적중률_pct', '균형적중률_pct', 'AUC', 'Brier', '항상상승_차이_pp', '항상상승_lo', '항상상승_hi', '항상상승_판정', '항상상승_Bonf_판정',
             '직전추세_차이_pp', '직전추세_lo', '직전추세_hi', '직전추세_판정', '직전추세_Bonf_판정']].to_string(index=False))
    print('\n== 입력을 줄였을 때 (합의 앙상블)')
    c = cmp_[cmp_.모델 == '합의 앙상블']
    print(c[['설계', '가격기준', 'h', '비교', '적중_앞_pct', '적중_뒤_pct', '적중_차이_pp', '적중_lo', '적중_hi', '적중_판정', 'Brier_차이', 'Brier_lo', 'Brier_hi', 'Brier_판정']].to_string(index=False))
    print('\n== 묶음별 중요도 (합의 앙상블)')
    print(imp[imp.모델 == '합의 앙상블'].to_string(index=False))


if __name__ == '__main__':
    main()
