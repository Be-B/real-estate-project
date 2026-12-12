"""6개월 랜덤포레스트의 개선이 집중된 연도와 뉴스 변수 묶음을 사후 점검한다."""
from importlib import import_module
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
short = import_module('18_news_horizons')


def main():
    panel = pd.read_parquet(ROOT / 'data/datasets/news_price/district_month.parquet')
    saved = pd.read_csv(short.OUT / 'predictions.csv').query('h == 6')
    groups = {
        '정형': [],
        '전체·전망 논조': ['tone_index_feature', 'outlook_tone_index_feature'],
        '판정률·결측': ['tone_coverage', 'tone_missing'],
        '뉴스 4개 전체': short.spec.TONE,
    }
    yearly = []
    for year in range(2019, 2026):
        train = panel[panel.y6.notna() & (panel.label_available_6m < f'{year}-01')]
        test = panel[panel.common_test & panel.ym.str.startswith(str(year))]
        order = pd.MultiIndex.from_frame(test[['ym', 'gu']])
        ref = saved.set_index(['ym', 'gu']).loc[order]
        np.testing.assert_allclose(test.y6, ref.actual)
        for label, extra in groups.items():
            features = short.STRUCTURED + extra
            model = make_pipeline(SimpleImputer(strategy='median'), short.spec.MODELS['랜덤포레스트']())
            pred = model.fit(train[features], train.y6).predict(test[features])
            if label in ('정형', '뉴스 4개 전체'):
                key = '랜덤포레스트_정형' if not extra else '랜덤포레스트_뉴스'
                np.testing.assert_allclose(pred, ref[key])
            yearly.append(dict(year=year, inputs=label, n=len(test), mae=np.mean(abs(test.y6-pred))))
    table = pd.DataFrame(yearly)
    baseline = table[table.inputs.eq('정형')].set_index('year').mae
    table['delta'] = table.mae - table.year.map(baseline)
    table.to_csv(short.OUT / 'review_6m.csv', index=False)
    for label, g in table.groupby('inputs'):
        print(label, round(np.average(g.mae, weights=g.n), 4), round(np.average(g.delta, weights=g.n), 4))


if __name__ == '__main__':
    main()
