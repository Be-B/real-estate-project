"""유튜브 점수와 뉴스 지수를 함께 넣은 앙상블 모델 (2026-12-13).

사용자 질문(2026-12-13): "유튜버 그리고 뉴스 기사를 앙상블 모델로 만든다면요?" 결과를 본 뒤 추가한 사후 분석이다.
모델 설정과 판정 규칙은 98번과 같게 두고 조정하지 않았다.

[단위] 월(2020-01 ~ 2026-04). [목표] 그 달에서 1·2·3개월 뒤 서울 아파트 가격이 올랐는가(가격 기준 4가지).
[입력 묶음]
  추세   : 전망한 달 직전 3개월(t-4 → t-1)의 가격 변화율 (96번 frame과 같음)
  뉴스   : 월별 뉴스 지수 2개. ax 지수(기사 분류기가 상승·하락으로 본 기사의 비율 차이)와 규칙 지수(단어 규칙). 출처 poc/out/lag2020/monthly_index.csv
  유튜브 : 채널별 월 대표 점수(-2 ~ +2). 점수 있는 달이 24개월 이상인 채널. 점수 없는 달은 0(보합)
  유튜브(평균) : 그 달 채널 점수의 평균 하나
[모델] 로지스틱 회귀, 랜덤포레스트(300그루, 잎 최소 3), 그래디언트 부스팅(100그루, 깊이 2, 학습률 0.1), 그리고 세 모델 확률의 평균(합의 앙상블).
[검증] 순차 검증. 평가할 달 t마다 결과가 확정된 달(ym ≤ t-h)만으로 학습. 학습 달 24개월 이상, 오른 달·내린 달이 모두 있어야 한다.
[비교] 항상 상승, 그리고 같은 모델에서 입력을 줄였을 때(추세만 / 추세+뉴스 / 추세+유튜브)와의 차이. 구간은 월 단위 이동 블록 붓스트랩(블록 max(h, 3), 4000회, 시드 42).
[중요도] 전체 입력(추세+뉴스+유튜브) 합의 앙상블에서, 한 묶음의 값을 다른 달과 섞었을 때 Brier 점수가 얼마나 나빠지는가(20회).
[한계] 뉴스 ax 지수의 분류기는 2026년 기사까지 써서 학습했다(평가 시점에 없던 정보). 규칙 지수는 학습이 없다. 평가 달 수가 적고 하락기가 한 번뿐이다.

출력: reports/youtube_monthly/앙상블_유튜브_뉴스.xlsx, 앙상블_유튜브_뉴스.csv, poc/out/youtube_news_ensemble/{model_scores, input_ablation, group_importance}.csv
실행: poc/.venv/bin/python -I poc/src/100_youtube_news_ensemble.py
"""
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
SEED, MIN_TRAIN, MIN_CH_MONTHS, R = 42, 24, 24, 20
HORIZONS = (1, 2, 3)      # [2026-12-13 사용자 지시] 처음 1·3·6으로 돌린 뒤 1·2·3으로 바꿨다
FIRST, LAST = '2020-01', '2026-04'
SETS = ['추세', '뉴스', '유튜브', '추세+뉴스', '추세+유튜브', '뉴스+유튜브', '추세+뉴스+유튜브', '추세+뉴스+유튜브(평균)']
MODELS = ['로지스틱', '랜덤포레스트', '그래디언트 부스팅', '합의 앙상블']
FULL = '추세+뉴스+유튜브'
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


def work(X, y, cols, groups, trains, tests):
    """한 (기한, 가격 기준)의 순차 검증. 입력 묶음마다 평가 달의 확률, 전체 입력에서의 묶음별 순열 중요도."""
    probs = {s: np.zeros((len(tests), 4)) for s in SETS}
    full_fns = []
    for j, (i, tr) in enumerate(zip(tests, trains)):
        for s in SETS:
            p, fn = fit_predict(X[:, cols[s]], y, tr, i)
            probs[s][j] = p
            if s == FULL:
                full_fns.append(fn)
    Xt, yt = X[tests][:, cols[FULL]], y[tests]
    prng = np.random.default_rng(SEED)
    perms = [prng.permutation(len(Xt)) for _ in range(R)]
    base = (probs[FULL] - yt[:, None]) ** 2                     # 평가 달 x 모델
    imp = {}
    for gname, gcols in groups.items():
        inc = np.zeros((R, 4))
        for j, fn in enumerate(full_fns):
            Z = np.repeat(Xt[[j]], R, axis=0)
            for r in range(R):
                Z[r, gcols] = Xt[perms[r][j], gcols]
            inc += (fn(Z).T - yt[j]) ** 2
        imp[gname] = inc / len(full_fns) - base.mean(axis=0)   # R x 모델
    return probs, imp


def main():
    _s = importlib.util.spec_from_file_location('m96', POC / 'src/96_youtube_model_validation.py')
    m96 = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(m96)
    m95, m90, m66 = m96.m95, m96.m90, m96.m66
    d, cells = m95.all_rows()
    months = [str(p) for p in pd.period_range(FIRST, LAST, freq='M')]
    scored = cells.groupby('channel').size()
    chans = [c for c in m90.CH_ORDER if scored.get(c, 0) >= MIN_CH_MONTHS]
    wide = cells.pivot(index='ym', columns='channel', values='score').reindex(months)[chans]
    ymean = wide.mean(axis=1).rename('유튜브: 월 평균 점수')
    wide = wide.fillna(0.0)
    wide.columns = [f'유튜브: {c}' for c in chans]
    news = pd.read_csv(POC / 'out/lag2020/monthly_index.csv', index_col='ym')[['tone_ax', 'tone_rule']].ffill()   # 규칙 지수가 빈 달(2020-07)은 앞 달 값
    news.columns = ['뉴스: ax 지수', '뉴스: 규칙 지수']

    jobs, meta = [], []
    for h in HORIZONS:
        for mname in m95.MEASURES:
            x, feats = m96.frame(d, mname, h)
            mt = x.drop_duplicates('ym').set_index('ym')[['actual_dir'] + feats]
            tnames = [f'추세: {mname if f == "own" else f}' for f in feats]
            mt.columns = ['actual_dir'] + tnames
            tab = wide.join(ymean).join(news, how='left').join(mt, how='inner')
            tab = tab[tab.actual_dir.isin(['U', 'D'])].sort_index()
            ycols, ncols = list(wide.columns), list(news.columns)
            names = tnames + ncols + ycols + [ymean.name]
            X = tab[names].to_numpy(float)
            y = (tab.actual_dir == 'U').astype(int).to_numpy()
            ix = {n: k for k, n in enumerate(names)}
            T, N, Y, M = [ix[n] for n in tnames], [ix[n] for n in ncols], [ix[n] for n in ycols], [ix[ymean.name]]
            cols = {'추세': T, '뉴스': N, '유튜브': Y, '추세+뉴스': T + N, '추세+유튜브': T + Y, '뉴스+유튜브': N + Y, FULL: T + N + Y, '추세+뉴스+유튜브(평균)': T + N + M}
            groups = {'추세': list(range(len(T))), '뉴스': list(range(len(T), len(T) + len(N))), '유튜브': list(range(len(T) + len(N), len(T) + len(N) + len(Y)))}
            yms = list(tab.index)
            tests, trains = [], []
            for i, t in enumerate(yms):
                tr = [j for j, u in enumerate(yms) if u <= m66.add_months(t, -h)]
                if len(tr) >= MIN_TRAIN and len(set(y[tr])) == 2:
                    tests.append(i)
                    trains.append(tr)
            if tests:
                jobs.append(delayed(work)(X, y, cols, groups, trains, tests))
                meta.append((h, mname, [yms[i] for i in tests], y[tests]))
    out = Parallel(n_jobs=-1)(jobs)

    rng = np.random.default_rng(SEED)
    res, cmp_rows, imp_rows = [], [], []
    for (h, mname, tm, yt), (probs, imp) in zip(meta, out):
        L = max(h, 3)
        up = yt.astype(float)

        def boot(a, b):
            rows = {m: np.array([a[j], b[j], 1.0]) for j, m in enumerate(tm)}
            lo, hi, _ = m66.block_boot(rows, lambda s: (s[0] - s[1]) / s[2] if s[2] > 0 else np.nan, L, rng)
            return (None, None) if pd.isna(lo) else (lo, hi)
        hits = {s: ((probs[s] > 0.5).astype(int) == yt[:, None]).astype(float) for s in SETS}
        briers = {s: (probs[s] - yt[:, None]) ** 2 for s in SETS}
        base = dict(h=h, 가격기준=mname, 평가_달=len(yt), 평가_첫달=tm[0], 평가_끝달=tm[-1], 오른달=int(yt.sum()), 내린달=int((1 - yt).sum()))
        for s in SETS:
            for k, mod in enumerate(MODELS):
                hit, p = hits[s][:, k], probs[s][:, k]
                lo, hi = boot(hit, up)
                tpr = hit[yt == 1].mean() if yt.sum() else np.nan
                tnr = hit[yt == 0].mean() if (1 - yt).sum() else np.nan
                res.append(dict(**base, 입력=s, 모델=mod, 적중률_pct=r1(100 * hit.mean()), 항상상승_pct=r1(100 * up.mean()), 차이_pp=r1(100 * (hit.mean() - up.mean())),
                                lo=r1(100 * lo) if lo is not None else None, hi=r1(100 * hi) if hi is not None else None,
                                판정='판단 불가' if lo is None else '항상 상승보다 높음' if lo > 0 else '항상 상승보다 낮음' if hi < 0 else '구분 불가',
                                오른달_맞힘_pct=r1(100 * tpr), 내린달_맞힘_pct=r1(100 * tnr), 균형적중률_pct=r1(100 * np.nanmean([tpr, tnr])),
                                AUC=round(roc_auc_score(yt, p), 3) if 0 < yt.sum() < len(yt) else None, Brier=round(float(briers[s][:, k].mean()), 4)))
        # 전체 입력이 줄인 입력보다 나은가 (같은 모델끼리)
        for ref in ('추세', '추세+뉴스', '추세+유튜브', '뉴스+유튜브'):
            for k, mod in enumerate(MODELS):
                a, b = hits[FULL][:, k], hits[ref][:, k]
                lo, hi = boot(a, b)
                blo, bhi = boot(briers[FULL][:, k], briers[ref][:, k])
                cmp_rows.append(dict(**base, 모델=mod, 비교=f'{FULL}  대  {ref}', 적중_전체_pct=r1(100 * a.mean()), 적중_비교_pct=r1(100 * b.mean()), 적중_차이_pp=r1(100 * (a.mean() - b.mean())),
                                     적중_lo=r1(100 * lo) if lo is not None else None, 적중_hi=r1(100 * hi) if hi is not None else None,
                                     적중_판정='판단 불가' if lo is None else '전체가 나음' if lo > 0 else '전체가 못함' if hi < 0 else '구분 불가',
                                     Brier_차이=round(float(briers[FULL][:, k].mean() - briers[ref][:, k].mean()), 4), Brier_lo=round(blo, 4) if blo is not None else None,
                                     Brier_hi=round(bhi, 4) if bhi is not None else None,
                                     Brier_판정='판단 불가' if blo is None else '전체가 나음' if bhi < 0 else '전체가 못함' if blo > 0 else '구분 불가'))
        for gname, inc in imp.items():
            for k, mod in enumerate(MODELS):
                v = inc[:, k]
                imp_rows.append(dict(h=h, 가격기준=mname, 모델=mod, 묶음=gname, 중요도_평균=round(float(v.mean()), 4), 중요도_표준편차=round(float(v.std()), 4),
                                     뚜렷함='예' if v.mean() > 2 * v.std() and v.mean() > 0 else '아니오'))
    res, cmp_, imp = pd.DataFrame(res), pd.DataFrame(cmp_rows), pd.DataFrame(imp_rows)
    guide = pd.DataFrame({'항목': ['무엇을 했나', '입력 묶음', '모델', '검증', '읽는 법', '한계'],
                          '설명': ['월 단위로 유튜브 채널 점수와 뉴스 지수, 직전 가격 추세를 함께 넣어 1·2·3개월 뒤 서울 아파트 가격의 방향(상승·하락)을 맞히는 모델을 만들었다.',
                                 '추세 = 직전 3개월 가격 변화율. 뉴스 = 월별 뉴스 지수 2개(ax 지수, 규칙 지수). 유튜브 = 채널별 월 대표 점수(' + ', '.join(chans) + '). 유튜브(평균) = 그 달 채널 점수 평균.',
                                 '로지스틱 회귀(기준), 랜덤포레스트, 그래디언트 부스팅, 그리고 세 모델이 낸 상승 확률의 평균(합의 앙상블). 설정값은 고정했고 조정하지 않았다.',
                                 '순차 검증: 평가할 달마다 그때까지 결과가 확정된 달만으로 학습한다. 미래 자료가 학습에 섞이지 않는다.',
                                 '"모델 비교" 시트는 항상 상승과의 차이, "입력을 줄였을 때" 시트는 같은 모델에서 뉴스나 유튜브를 뺐을 때와의 차이다. 구간이 0을 포함하면 구분 불가다. Brier는 확률 예측의 오차로 작을수록 좋다.',
                                 '사후 분석. 유튜브 점수는 AI가 매겼다. 뉴스 ax 지수의 분류기는 2026년 기사까지 써서 학습했다. 평가 달이 37 ~ 52개월이고 하락기가 사실상 한 번이다. 상관관계이며 인과가 아니다.']})
    with pd.ExcelWriter(YT / '앙상블_유튜브_뉴스.xlsx', engine='openpyxl') as xw:
        guide.to_excel(xw, sheet_name='설명', index=False)
        res.to_excel(xw, sheet_name='모델 비교', index=False)
        cmp_.to_excel(xw, sheet_name='입력을 줄였을 때', index=False)
        imp.to_excel(xw, sheet_name='묶음별 중요도', index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = 'A2'
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 15
        xw.book['설명'].column_dimensions['B'].width = 140
    res.to_csv(YT / '앙상블_유튜브_뉴스.csv', index=False, encoding='utf-8-sig')
    OUT.mkdir(parents=True, exist_ok=True)
    res.to_csv(OUT / 'model_scores.csv', index=False, encoding='utf-8-sig')
    cmp_.to_csv(OUT / 'input_ablation.csv', index=False, encoding='utf-8-sig')
    imp.to_csv(OUT / 'group_importance.csv', index=False, encoding='utf-8-sig')
    pd.set_option('display.width', 260)
    pd.set_option('display.max_columns', 30)
    pd.set_option('display.max_rows', 500)
    print('입력 채널', len(chans), '곳')
    v = res[res.모델 == '합의 앙상블']
    print('\n== 합의 앙상블: 적중률(%) [입력 묶음별]  (*=항상 상승보다 높음, v=낮음)')
    v = v.assign(s=v.적중률_pct.map(lambda a: f'{a:.0f}') + v.판정.map({'항상 상승보다 높음': '*', '항상 상승보다 낮음': 'v'}).fillna(''))
    t = v.pivot(index=['h', '가격기준'], columns='입력', values='s')[SETS]
    t.insert(0, '항상상승', v.drop_duplicates(['h', '가격기준']).set_index(['h', '가격기준']).항상상승_pct.map(lambda a: f'{a:.0f}'))
    t.insert(0, '평가달(내린달)', v.drop_duplicates(['h', '가격기준']).set_index(['h', '가격기준']).apply(lambda r: f'{r.평가_달}({r.내린달})', axis=1))
    print(t.to_string())
    print('\n== 전체 입력, 모델별')
    print(res[res.입력 == FULL][['h', '가격기준', '모델', '적중률_pct', '항상상승_pct', '차이_pp', 'lo', 'hi', '판정', '오른달_맞힘_pct', '내린달_맞힘_pct', 'AUC', 'Brier']].to_string(index=False))
    print('\n== 입력을 줄였을 때 (합의 앙상블)')
    print(cmp_[cmp_.모델 == '합의 앙상블'][['h', '가격기준', '모델', '비교', '적중_전체_pct', '적중_비교_pct', '적중_차이_pp', '적중_lo', '적중_hi', '적중_판정', 'Brier_차이', 'Brier_lo', 'Brier_hi', 'Brier_판정']].to_string(index=False))
    print('\n== 묶음별 중요도 (합의 앙상블)')
    print(imp[imp.모델 == '합의 앙상블'].to_string(index=False))


if __name__ == '__main__':
    main()
