"""고정 A.X 월별 임베딩과 기존 TF-IDF의 예측 기여를 같은 시험행에서 비교한다."""
from importlib import import_module
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
spec = import_module('18_news_horizons')
OUT = ROOT/'out/ax'


def main():
    panel = pd.read_parquet(ROOT/'data/datasets/news_price/district_month.parquet')
    monthly = pd.read_parquet(OUT/'monthly.parquet')
    assert monthly.index.is_unique and panel.ym.isin(monthly.index).all()
    parts = []
    for year in range(2019,2026):
        jan = f'{year}-01'
        test = panel[panel.common_test & panel.ym.str.startswith(str(year))]
        for h in spec.HORIZONS:
            y = f'y{h}'
            train = panel[panel[y].notna() & (panel[f'label_available_{h}m'] < jan)]
            prep = make_pipeline(SimpleImputer(strategy='median'), StandardScaler())
            x = csr_matrix(prep.fit_transform(train[spec.STRUCTURED]))
            xv = csr_matrix(prep.transform(test[spec.STRUCTURED]))
            rows = test[['ym','gu',y]].rename(columns={y:'actual'}).copy()
            rows['h'] = h
            train_months = monthly.loc[train.ym.unique()].to_numpy()
            center = train_months.mean(axis=0)
            rms = np.sqrt(((train_months-center)**2).sum(axis=1).mean())
            assert rms > 0
            for name, offset, scale in [('ax', 0., 1.), ('ax_rescaled', center, rms)]:
                text_x = (monthly.loc[train.ym].to_numpy()-offset)/scale
                text_v = (monthly.loc[test.ym].to_numpy()-offset)/scale
                fit = Ridge(alpha=10, solver='lsqr', tol=1e-8).fit(hstack([x,text_x]),train[y])
                rows[name] = fit.predict(hstack([xv,text_v]))
            parts.append(rows)
    ours = pd.concat(parts, ignore_index=True)
    ref = pd.read_csv(ROOT/'out/tfidf/predictions.csv')
    keys = ['ym','gu','h']
    pred = ours.merge(ref,on=keys,validate='one_to_one',suffixes=('','_ref'))
    assert len(pred)==len(ours)==len(ref)
    np.testing.assert_allclose(pred.pop('actual_ref'),pred.actual)
    pred.to_csv(OUT/'predictions.csv', index=False)
    scores = []
    for h, f in pred.groupby('h'):
        for name in ('structured','tfidf','ax','ax_rescaled'):
            err = (f[name]-f.actual).abs().mean()
            for ci in spec.spec.paired_intervals(f.rename(columns={'actual':'ret24'}),f.structured,f[name]):
                scores.append(dict(h=h,model=name,n=len(f),mae=err,**ci))
        for ci in spec.spec.paired_intervals(f.rename(columns={'actual':'ret24'}),f.tfidf,f.ax):
            scores.append(dict(h=h,model='ax_vs_tfidf',n=len(f),mae=(f.ax-f.actual).abs().mean(),**ci))
    pd.DataFrame(scores).to_csv(OUT/'scores.csv',index=False)


if __name__=='__main__':
    main()
