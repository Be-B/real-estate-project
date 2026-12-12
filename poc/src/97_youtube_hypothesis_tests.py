"""유튜브 채널별 가설검정 (2026-12-12).

사용자 질문(2026-12-12): 가설검정으로도 풀 수 있는가. 95번(구간 추정)과 같은 물음을 p값으로 다시 본다.
사후 분석이다. 아래 검정과 보정 규칙은 결과를 보기 전에 정했다. 기한은 본 분석과 같은 3개월 하나만 본다.

채널마다, 가격 기준 4가지 각각에 대해:
  검정 1 (방향): 귀무가설 "전망 방향과 이후 실제 방향은 관련이 없다".
      실제 상승 여부(1/0)를 상승 전망 여부(1/0)에 회귀한 기울기의 검정(Pesaran-Timmermann 방향 예측 검정의 회귀형).
      기울기 = (상승 전망 뒤 오른 비율) - (하락 전망 뒤 오른 비율). 보합 전망(0점)과 보합 결과는 뺀다.
  검정 2 (추세 이상의 정보): 귀무가설 "직전 추세를 알고 나면 점수는 이후 변화율과 관련이 없다".
      이후 3개월 변화율 = a + b*점수 + c*직전 추세(96번과 같은 입력) 회귀에서 b의 검정.
  두 검정 모두 표준오차는 Newey-West(HAC, 시차 3)를 쓴다. 3개월 변화율은 이웃한 달끼리 기간이 겹쳐 오차가 이어지기 때문이다.
  양측 검정. 채널이 빠진 달이 있어도 줄을 이웃한 것으로 보고 계산한다(근사).
여러 번 비교한 것의 보정: 가격 기준마다 채널 묶음 안에서 Holm 보정. '월 평균 점수'와 '전 채널 합침'은 따로 본다.
  전 채널 합침은 같은 달에 여러 채널이 들어가므로 달 단위 군집 표준오차를 쓴다.

출력: reports/youtube_monthly/가설검정.xlsx, 가설검정.csv
실행: poc/.venv/bin/python -I poc/src/97_youtube_hypothesis_tests.py
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests

POC = Path(__file__).resolve().parents[1]
YT = POC.parent / 'reports/youtube_monthly'
_s = importlib.util.spec_from_file_location('m96', POC / 'src/96_youtube_model_validation.py')
m96 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(m96)
m95, m90, m66 = m96.m95, m96.m90, m96.m66
HORIZONS, MIN_N, MIN_DIR = (1, 2, 3), 20, 5      # [2026-12-13 사용자 지시] 1·2·3개월을 본다(처음 1·3·6에서 바꿈. 6개월은 전망하기 어렵다는 판단). HAC 시차는 max(h, 3)


def ols(y, X, groups=None, lags=3):
    X = sm.add_constant(X, has_constant='add')
    model = sm.OLS(y, X)
    if groups is not None:
        return model.fit(cov_type='cluster', cov_kwds={'groups': groups})
    return model.fit(cov_type='HAC', cov_kwds={'maxlags': lags})


def tests(x, feats, pooled=False, lags=3):
    x = x.sort_values('ym')
    out = dict(달=x.ym.nunique(), 셀=len(x))
    g = pd.factorize(x.ym)[0] if pooled else None
    # 검정 1: 방향
    d = x[x.actual_dir.isin(['U', 'D']) & (x.score != 0)]
    up = (d.score > 0).astype(float)
    y = (d.actual_dir == 'U').astype(float)
    out.update(방향_셀=len(d), 상승전망=int(up.sum()), 하락전망=int((1 - up).sum()),
               상승전망뒤_오른비율=round(100 * y[up == 1].mean(), 1) if up.sum() else None, 하락전망뒤_오른비율=round(100 * y[up == 0].mean(), 1) if (1 - up).sum() else None)
    # [2026-12-13 Codex 검토 반영] 한쪽 전망(또는 한쪽 결과)이 MIN_DIR건 미만이면 검정을 보류한다.
    # 고치기 전에는 상승 전망이 1~2건뿐인 채널도 회귀를 돌려, Holm 보정 뒤 유의한 33개 중 8개가 이런 경우였다.
    small = min(up.sum(), (1 - up).sum(), y.sum(), (1 - y).sum()) if len(d) else 0
    if len(d) >= MIN_N and up.nunique() == 2 and y.nunique() == 2 and small < MIN_DIR:
        out['방향_보류'] = f'전망 또는 결과의 한쪽이 {MIN_DIR}건 미만'
    elif len(d) >= MIN_N and up.nunique() == 2 and y.nunique() == 2:
        r = ols(y.to_numpy(), up.to_numpy(), pd.factorize(d.ym)[0] if pooled else None, lags)
        out.update(방향_차이_pp=round(100 * r.params[1], 1), 방향_p=float(r.pvalues[1]))
    # 검정 2: 추세 이상의 정보
    if len(x) >= MIN_N and x.score.nunique() > 1:
        r = ols(x.actual.to_numpy(float), x[['score'] + feats].to_numpy(float), g, lags)
        out.update(점수계수=round(float(r.params[1]), 3), 점수_p=float(r.pvalues[1]))
    return out


def main():
    d, cells = m95.all_rows()
    order = [c for c in m90.CH_ORDER if c in set(cells.channel)]
    res = []
    for H in HORIZONS:
        lags = max(H, 3)
        for measure in m95.MEASURES:
            x, feats = m96.frame(d, measure, H)
            g = x.groupby('ym').agg(score=('score', 'mean'), n=('score', 'size'), actual=('actual', 'first'), actual_dir=('actual_dir', 'first'),
                                    **{f: (f, 'first') for f in feats}).reset_index()
            g = g[g.n >= 3]
            for ch in order:
                res.append(dict(h=H, 가격기준=measure, 대상=ch, 묶음='채널', **tests(x[x.channel == ch], feats, lags=lags)))
            res.append(dict(h=H, 가격기준=measure, 대상='(월 평균 점수)', 묶음='합산', **tests(g, feats, lags=lags)))
            res.append(dict(h=H, 가격기준=measure, 대상='(전 채널 합침)', 묶음='합산', **tests(x, feats, pooled=True, lags=lags)))
    res = pd.DataFrame(res)
    for col in ('방향_p', '점수_p'):
        res[col.replace('_p', '_p_Holm')] = np.nan
        for H, measure in [(h, m) for h in HORIZONS for m in m95.MEASURES]:
            k = (res.h == H) & (res.가격기준 == measure) & (res.묶음 == '채널') & res[col].notna()
            if k.sum():
                res.loc[k, col.replace('_p', '_p_Holm')] = multipletests(res.loc[k, col], method='holm')[1]
    for col in ('방향_p', '점수_p', '방향_p_Holm', '점수_p_Holm'):
        res[col] = res[col].round(4)
    res.to_csv(YT / '가설검정.csv', index=False, encoding='utf-8-sig')
    guide = pd.DataFrame({'항목': ['이 파일', '검정 1 (방향)', '검정 2 (추세 이상의 정보)', '표준오차', 'Holm 보정', '읽는 법', '주의'],
                          '설명': ['유튜브 채널별로 전망이 이후 3개월 서울 아파트 가격과 관련이 있는지를 가설검정으로 본 결과. 사후 분석이다.',
                                 '귀무가설: 전망 방향과 이후 실제 방향은 관련이 없다. 방향_차이 = 상승 전망 뒤 오른 비율 - 하락 전망 뒤 오른 비율. 양수면 전망이 맞는 방향이다.',
                                 '귀무가설: 직전 가격 추세를 알고 나면 점수는 이후 변화율과 관련이 없다. 점수계수는 점수가 1 높을 때 이후 3개월 변화율이 몇 %p 높았는지다.',
                                 'Newey-West(HAC, 시차 3). 3개월 변화율은 이웃한 달끼리 기간이 겹치기 때문이다. 전 채널 합침은 달 단위 군집 표준오차.',
                                 '채널 여러 곳을 한꺼번에 검정했으므로, 가격 기준마다 채널 묶음 안에서 Holm 방식으로 p값을 보정했다. 보정한 p가 0.05보다 작아야 우연이 아니라고 볼 수 있다.',
                                 'p가 작으면 "관련이 없다"는 가설을 버린다는 뜻이다. p가 크다고 "관련이 없다"가 증명되는 것은 아니다.',
                                 '채널당 수십 개월뿐이고 내린 달이 적다. 20셀 미만이거나 전망이 한쪽뿐이면 검정하지 않았다. 채점은 AI가 했다. 상관관계이며 인과가 아니다.']})
    with pd.ExcelWriter(YT / '가설검정.xlsx', engine='openpyxl') as xw:
        res.to_excel(xw, sheet_name='가설검정(1·2·3개월)', index=False)
        guide.to_excel(xw, sheet_name='읽는 법', index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = 'C2'
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 15
        xw.book['읽는 법'].column_dimensions['B'].width = 130
    pd.set_option('display.width', 300)
    print(res.drop(columns=['묶음', '셀']).to_string(index=False))


if __name__ == '__main__':
    main()
