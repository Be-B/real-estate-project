"""매년 1월에 재학습하는 24개월 예측의 사후 시간순 점검."""
from importlib import import_module
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
spec = import_module('14_gu24')
OUT = ROOT / 'out/gu24'


def main():
    panel = pd.read_parquet(OUT / 'panel.parquet').dropna(subset=[spec.Y])
    years = []
    for year in range(2019, 2025):
        start = pd.Period(f'{year}-01', freq='M')
        train = panel[panel.label_available < start]
        test = panel[(panel.origin >= start) & (panel.origin < start + 12)]
        assert train.label_available.max() < test.origin.min()
        rows = test[['ym', 'gu', spec.Y]].copy()
        rows['year'] = year
        rows['train_n'] = len(train)
        rows['last_train_origin'] = str(train.origin.max())
        rows['무변동'] = 0.
        for model_name in ('선형회귀', '랜덤포레스트'):
            for label, cols in [('정형', spec.BASE), ('논조', spec.BASE + spec.TONE)]:
                model = make_pipeline(SimpleImputer(strategy='median'), spec.MODELS[model_name]())
                rows[f'{model_name}_{label}'] = model.fit(train[cols], train[spec.Y]).predict(test[cols])
        years.append(rows)
    predictions = pd.concat(years, ignore_index=True)
    assert not predictions.duplicated(['ym', 'gu']).any()
    predictions.to_csv(OUT / 'annual_predictions.csv', index=False)
    metrics = []
    for label, test in [*predictions.groupby('year'), ('전체', predictions)]:
        actual = test[spec.Y]
        for name in ['무변동', '선형회귀_정형', '선형회귀_논조', '랜덤포레스트_정형', '랜덤포레스트_논조']:
            pred = test[name]
            metrics.append(dict(period=label, model=name, n=len(test), months=test.ym.nunique(),
                                mean_return=actual.mean(), declines=(actual < 0).sum(),
                                mae=np.abs(pred - actual).mean(), bias=(pred - actual).mean(),
                                flags=(pred < 0).sum(), hits=((pred < 0) & (actual < 0)).sum()))
    pd.DataFrame(metrics).to_csv(OUT / 'annual_scores.csv', index=False)
    intervals = []
    for name in ('선형회귀', '랜덤포레스트'):
        for ref, expanded in [('무변동', f'{name}_정형'), (f'{name}_정형', f'{name}_논조')]:
            results = spec.paired_intervals(predictions, predictions[ref], predictions[expanded])
            intervals.extend(dict(reference=ref, model=expanded, **r) for r in results)
    pd.DataFrame(intervals).to_csv(OUT / 'annual_intervals.csv', index=False)


if __name__ == '__main__':
    main()
