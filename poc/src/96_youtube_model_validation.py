"""유튜브 채널별 예측 모델과 시점 분리 검증 (2026-12-12).

사용자 제안(2026-12-12): 유튜버별로 예측 모델을 만들고 특정 시점 이후 자료(validation)로 평가한다.
보려는 것: 그 시점에 이미 알 수 있던 정보(직전 가격 추세)에 유튜버 점수를 더하면 이후 가격 예측이 나아지는가.
공식 지수는 실거래보다 늦게 움직이므로, 점수만 넣은 모델이 지수를 맞혀도 이미 나온 실거래 흐름을 되풀이한 것일 수 있다.
그래서 '추세만 넣은 모델'과 '추세 + 점수 모델'을 같은 검증 달에서 비교한다.

사후 분석이다. 아래 규칙은 결과를 보기 전에 정했다.
  목표: t월에서 h개월 뒤까지의 서울 아파트 가격 변화율(%). 가격 기준 4가지, h = 1·3·6·12.
  입력(모두 t월에 알 수 있는 값):
    추세 모델(B)      = 직전 추세 3개(t-4월 -> t-1월 변화율): 목표와 같은 가격 기준, 같은 단지·면적 짝, 부동산원 지수 (겹치면 한 번만)
    추세+점수 모델(A) = B + 그 달 대표 영상 점수(-2 ~ +2)
  모델: 최소제곱 선형회귀(조정할 값 없음). 예측 변화율의 부호를 예측 방향으로 쓴다.
  검증 두 가지:
    (1) 시점 분리: 2023-12까지로 학습, 2024-01 이후로 평가. 학습 12개월 이상, 평가 6개월 이상인 채널만.
    (2) 순차 검증: 평가할 달 t마다, 그때까지 결과가 확정된 달(ym <= t-h)만으로 다시 학습해 t를 예측. 학습 18개월 이상부터 시작.
        2022년 하락기를 평가에 넣을 수 있어 (1)보다 평가 달이 많다.
  채널별 모델과, 채널을 합친 모델(전 채널 셀로 학습), 월 평균 점수 모델(그 달 채널 평균 점수, 채널 3곳 이상인 달)을 낸다.
  지표: 평가 달에서의 방향 적중률(A, B, 항상 상승)과 예측 오차(절대오차 평균, A와 B). A-B 차이에 95% 구간(월 단위 블록 부트스트랩, seed 42).
        실거래 기준은 실제 변화가 ±1.0% 안인 달을 방향 평가에서 뺀다(90번과 같음). 지수 기준은 부호만 본다.

입력: reports/youtube_monthly/셀별_가격대조.csv, poc/data/raw/weekly_index/
출력: reports/youtube_monthly/예측모델_검증.xlsx, 예측모델_검증.csv
실행: poc/.venv/bin/python -I poc/src/96_youtube_model_validation.py
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

POC = Path(__file__).resolve().parents[1]
YT = POC.parent / 'reports/youtube_monthly'
_s = importlib.util.spec_from_file_location('m95', POC / 'src/95_youtube_by_channel.py')
m95 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(m95)
m90, m66 = m95.m90, m95.m66
MEASURES = m95.MEASURES
SPLIT = '2024-01'
MIN_TRAIN_SPLIT, MIN_TEST_SPLIT, MIN_TRAIN_WALK = 12, 6, 18
TREND = ['같은 단지·면적 짝', '부동산원 지수']


def fit_predict(Xtr, ytr, Xte):
    A = np.column_stack([np.ones(len(Xtr)), Xtr])
    coef, *_ = np.linalg.lstsq(A, ytr, rcond=None)
    return np.column_stack([np.ones(len(Xte)), Xte]) @ coef


def frame(d, measure, h):
    """한 가격 기준·한 기한의 셀 표: 목표, 점수, 직전 추세 입력."""
    x = d[(d.measure == measure) & (d.h == h)][['channel', 'ym', 'score', 'actual', 'actual_dir', 'mom']].rename(columns={'mom': 'own'})
    mom = d.drop_duplicates(['measure', 'ym']).pivot(index='ym', columns='measure', values='mom')
    feats = ['own']
    for t in TREND:
        if t != measure:
            x[t] = x.ym.map(mom[t])
            feats.append(t)
    return x.dropna(subset=['actual', 'score'] + feats), feats


def split_eval(x, feats):
    tr, te = x[x.ym < SPLIT], x[x.ym >= SPLIT]
    # 학습 목표는 평가 시작 전에 확정된 것만 쓴다
    if len(tr) < MIN_TRAIN_SPLIT or len(te) < MIN_TEST_SPLIT:
        return None
    te = te.copy()
    te['pB'] = fit_predict(tr[feats].to_numpy(float), tr.actual.to_numpy(float), te[feats].to_numpy(float))
    te['pA'] = fit_predict(tr[feats + ['score']].to_numpy(float), tr.actual.to_numpy(float), te[feats + ['score']].to_numpy(float))
    te['n_train'] = len(tr)
    return te


def walk_eval(x, feats, h):
    out = []
    months = sorted(x.ym.unique())
    for t in months:
        tr = x[x.ym <= m66.add_months(t, -h)]
        if len(tr) < MIN_TRAIN_WALK:
            continue
        te = x[x.ym == t].copy()
        te['pB'] = fit_predict(tr[feats].to_numpy(float), tr.actual.to_numpy(float), te[feats].to_numpy(float))
        te['pA'] = fit_predict(tr[feats + ['score']].to_numpy(float), tr.actual.to_numpy(float), te[feats + ['score']].to_numpy(float))
        te['n_train'] = len(tr)
        out.append(te)
    return pd.concat(out, ignore_index=True) if out else None


def score_eval(te, h, rng, band_measure):
    """평가 달에서의 지표와 A-B 차이의 구간."""
    te = te.assign(absA=(te.pA - te.actual).abs(), absB=(te.pB - te.actual).abs())
    dd = te[te.actual_dir.isin(['U', 'D'])]
    sign = lambda v: np.where(v > 0, 'U', 'D')
    dd = dd.assign(hA=(sign(dd.pA) == dd.actual_dir).astype(int), hB=(sign(dd.pB) == dd.actual_dir).astype(int), hU=(dd.actual_dir == 'U').astype(int))
    out = dict(평가_셀=len(te), 평가_달=te.ym.nunique(), 평가_첫달=te.ym.min(), 평가_끝달=te.ym.max(), 학습_셀_최소=int(te.n_train.min()),
               방향평가_셀=len(dd), 오른달=int((dd.actual_dir == 'U').sum()), 내린달=int((dd.actual_dir == 'D').sum()))
    if len(dd):
        out.update(적중_추세점수_pct=round(100 * dd.hA.mean(), 1), 적중_추세만_pct=round(100 * dd.hB.mean(), 1), 적중_항상상승_pct=round(100 * dd.hU.mean(), 1),
                   적중_차이_pp=round(100 * (dd.hA.mean() - dd.hB.mean()), 1))
        per = dd.groupby('ym')[['hA', 'hB']].sum()
        per['n'] = dd.groupby('ym').size()
        rows = {m: per.loc[m].to_numpy(dtype=float) for m in per.index}
        lo, hi, _ = m66.block_boot(rows, lambda s: (s[0] - s[1]) / s[2] if s[2] > 0 else np.nan, max(h, 3), rng)
        out.update(적중_차이_lo=None if pd.isna(lo) else round(100 * lo, 1), 적중_차이_hi=None if pd.isna(hi) else round(100 * hi, 1),
                   적중_판정='판단 불가' if pd.isna(lo) or dd.ym.nunique() < m66.MIN_MONTHS else '점수가 도움 됨' if lo > 0 else '점수가 해가 됨' if hi < 0 else '구분 불가')
    out.update(오차_추세점수=round(te.absA.mean(), 3), 오차_추세만=round(te.absB.mean(), 3), 오차_차이=round(te.absA.mean() - te.absB.mean(), 3))
    per = te.groupby('ym')[['absA', 'absB']].sum()
    per['n'] = te.groupby('ym').size()
    rows = {m: per.loc[m].to_numpy(dtype=float) for m in per.index}
    lo, hi, _ = m66.block_boot(rows, lambda s: (s[0] - s[1]) / s[2] if s[2] > 0 else np.nan, max(h, 3), rng)
    out.update(오차_차이_lo=None if pd.isna(lo) else round(lo, 3), 오차_차이_hi=None if pd.isna(hi) else round(hi, 3),
               오차_판정='판단 불가' if pd.isna(lo) or te.ym.nunique() < m66.MIN_MONTHS else '점수가 도움 됨' if hi < 0 else '점수가 해가 됨' if lo > 0 else '구분 불가')
    return out


def main():
    d, cells = m95.all_rows()
    order = [c for c in m90.CH_ORDER if c in set(cells.channel)]
    res = []
    rng = np.random.default_rng(m66.SEED)
    for measure in MEASURES:
        for h in m66.HORIZONS:
            x, feats = frame(d, measure, h)
            # 월 평균 점수: 채널 3곳 이상인 달
            g = x.groupby('ym').agg(score=('score', 'mean'), n=('score', 'size'), actual=('actual', 'first'), actual_dir=('actual_dir', 'first'),
                                    **{f: (f, 'first') for f in feats}).reset_index()
            g = g[g.n >= 3].assign(channel='(월 평균 점수)')
            units = [(ch, x[x.channel == ch]) for ch in order] + [('(전 채널 합침)', x), ('(월 평균 점수)', g)]
            for name, sub in units:
                for vname, te in (('시점 분리(2024-01 이후)', split_eval(sub, feats)), ('순차 검증', walk_eval(sub, feats, h))):
                    if te is None or te.empty:
                        continue
                    res.append(dict(채널=name, 가격기준=measure, h=h, 검증=vname, **score_eval(te, h, rng, measure)))
    res = pd.DataFrame(res)
    res.to_csv(YT / '예측모델_검증.csv', index=False, encoding='utf-8-sig')
    guide = pd.DataFrame({'항목': ['이 파일', '사후 분석', '두 모델', '시점 분리', '순차 검증', '적중', '오차', '판정', '주의'],
                          '설명': ['유튜브 채널별로 예측 모델을 만들어, 학습에 쓰지 않은 이후 달로 평가한 결과.',
                                 '전체 결과를 본 뒤 추가했다. 모델과 검증 규칙은 결과를 보기 전에 정했고 조정하지 않았다.',
                                 '추세만: 그 달에 이미 알 수 있는 직전 가격 추세만 넣은 모델. 추세+점수: 거기에 그 달 대표 영상 점수를 더한 모델. 둘의 차이가 유튜버 점수가 더해 준 정보다.',
                                 '2023-12까지로 학습하고 2024-01 이후로 평가한다. 평가 구간은 대부분 상승기라 내린 달이 적다.',
                                 '평가할 달마다 그때까지 결과가 확정된 달만으로 다시 학습한다. 2022년 하락기도 평가에 들어간다.',
                                 '예측 변화율의 부호와 실제 방향이 같은 달의 비율. 차이 = 추세+점수 - 추세만.',
                                 '예측 변화율과 실제 변화율의 절대 차이 평균(%p). 차이가 음수면 점수를 넣었을 때 오차가 줄었다는 뜻이다.',
                                 '차이의 95% 구간이 0을 포함하면 "구분 불가". 효과가 없다는 뜻이 아니라 이 자료로는 가를 수 없다는 뜻이다.',
                                 '채널별 학습 자료가 수십 개월뿐이라 구간이 넓다. 채널 여러 곳을 가격 기준 4가지로 비교했으므로 한두 곳은 우연히 좋거나 나쁘게 나올 수 있다. 채점은 AI가 했다. 상관관계이며 인과가 아니다.']})
    with pd.ExcelWriter(YT / '예측모델_검증.xlsx', engine='openpyxl') as xw:
        res[res.h == 3].to_excel(xw, sheet_name='3개월 결과', index=False)
        guide.to_excel(xw, sheet_name='읽는 법', index=False)
        res.to_excel(xw, sheet_name='전체 결과', index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = 'B2'
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 15
        xw.book['읽는 법'].column_dimensions['B'].width = 130
    pd.set_option('display.width', 320)
    cols = ['채널', '가격기준', '검증', '평가_달', '학습_셀_최소', '오른달', '내린달', '적중_추세점수_pct', '적중_추세만_pct', '적중_항상상승_pct', '적중_차이_pp', '적중_차이_lo', '적중_차이_hi', '적중_판정',
            '오차_추세점수', '오차_추세만', '오차_차이', '오차_차이_lo', '오차_차이_hi', '오차_판정']
    print(res[(res.h == 3) & (res.검증 == '순차 검증')][cols].to_string(index=False))
    print(res[(res.h == 3) & (res.검증 != '순차 검증')][cols].to_string(index=False))


if __name__ == '__main__':
    main()
