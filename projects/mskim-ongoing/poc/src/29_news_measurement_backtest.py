"""Compare v1 and decimal-aware news measurement on the fixed short-horizon backtest.

Run from the project root with poc/.venv/bin/python -B poc/src/29_news_measurement_backtest.py.
"""
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

review = import_module('28_review_decimal')
news = review.v1
experiment = import_module('18_news_horizons')
spec = experiment.spec
OUT = Path(__file__).resolve().parents[1] / 'out/measurement_backtest'
REVISED = 'mask_through_direction'
RULES = ('v1', REVISED)
KEY = ['ym', 'gu']
RF = '랜덤포레스트'


def same_values(left, right):
    pd.testing.assert_frame_equal(left, right, check_dtype=False, rtol=0, atol=1e-12)


def classify_candidates():
    docs, quality = news.load_articles()
    assert docs.id.is_unique and len(docs) == 7769
    frozen = pd.read_parquet(news.OUT / 'articles.parquet').set_index('id').sort_index()
    cols = ['date', 'ym', 'districts', 'outlook', 'tone']
    same_values(docs.set_index('id')[cols].sort_index(), frozen[cols])
    assert not docs.text.str.contains(review.MASK, regex=False).any()
    for rule in RULES:
        docs[rule] = [review.classify(row.text, row.districts, rule)[0] for row in docs.itertuples()]
    assert docs.v1.equals(docs.tone)
    changed = docs[REVISED].ne(docs.v1)
    saved = pd.read_csv(review.OUT / 'changed_articles.csv', dtype={'id': str})
    saved = saved.loc[saved[REVISED].ne(saved.v1)].set_index('id').sort_index()
    same_values(docs.loc[changed].set_index('id')[list(RULES)].sort_index(), saved[list(RULES)])
    return docs, quality.set_index('ym')


def measurements(docs, quality):
    saved_city = pd.read_csv(news.OUT / 'monthly.csv').set_index('ym')
    saved_local = pd.read_csv(news.OUT / 'district_monthly.csv').set_index(KEY)
    prior = pd.read_csv(review.OUT / 'monthly.csv').query('variant == @REVISED').set_index('ym')
    monthly = quality.copy()
    monthly['candidates'] = docs.groupby('ym').size()
    monthly['changed_articles'] = docs[REVISED].ne(docs.v1).groupby(docs.ym).sum()
    same_values(quality, saved_city[quality.columns])
    same_values(monthly[['changed_articles']], prior[['changed_articles']])
    features = {}
    for rule, prefix in zip(RULES, ['v1_', 'comparison_']):
        articles = docs.assign(tone=docs[rule])
        city = news.aggregate(articles, 'ym')
        city['scored_n'] = city.up + city.down + city.flat
        city['numerator'] = city.up - city.down
        compare = review.COUNTS + ['tone_index', 'tone_coverage', 'scored_n', 'numerator']
        same_values(city[compare].add_prefix(prefix), prior[[prefix + c for c in compare]])
        keep = compare + ['outlook', 'outlook_tone_index']
        monthly = monthly.join(city[keep].add_prefix(rule + '_'))
        named = articles.loc[articles.districts.ne('')].copy()
        named['gu'] = named.districts.str.split('|', regex=False)
        local = news.aggregate(named.explode('gu'), KEY).reindex(
            pd.MultiIndex.from_product([quality.index, news.DISTRICTS], names=KEY))
        local['n'] = local.n.fillna(0).astype(int)
        local['use_city'] = local.n.lt(10)
        if rule == 'v1':
            shared = review.COUNTS + ['n', 'outlook', 'tone_index', 'outlook_tone_index', 'tone_coverage']
            same_values(city[shared], saved_city[shared])
            same_values(local[shared + ['use_city']], saved_local[shared + ['use_city']])
        for col in ('tone_index', 'outlook_tone_index', 'tone_coverage'):
            city_values = local.index.get_level_values('ym').map(city[col])
            dest = col if col == 'tone_coverage' else col + '_feature'
            local[dest] = local[col].where(~local.use_city, city_values)
        local['tone_missing'] = local.tone_index_feature.isna().astype(int)
        features[rule] = local[['n', 'use_city', *spec.TONE]].copy()
    a, b = (monthly[rule + '_tone_index'] for rule in RULES)
    monthly['index_changed'] = ~np.isclose(a, b, rtol=0, atol=1e-12, equal_nan=True)
    monthly['strict_sign_flip'] = (a * b).lt(0)
    same_values(monthly[['index_changed', 'strict_sign_flip']], prior[['index_changed', 'strict_sign_flip']])
    same_values(features['v1'][['n', 'use_city']], features[REVISED][['n', 'use_city']])
    return monthly, features


def predict(features, monthly):
    panel = experiment.origin_panel().set_index(KEY, drop=False)
    assert panel.index.is_unique
    fits = {}
    for rule in RULES:
        assert panel.index.isin(features[rule].index).all()
        tone = features[rule].loc[panel.index]
        fits[rule] = panel[experiment.STRUCTURED].join(tone[spec.TONE], validate='one_to_one')
    same_values(panel[['use_city', *spec.TONE]], features['v1'].loc[panel.index, ['use_city', *spec.TONE]])
    np.testing.assert_allclose(panel.tone_index, panel.ym.map(monthly.v1_tone_index), atol=1e-12, rtol=0)
    saved = pd.read_csv(experiment.OUT / 'predictions.csv')
    assert set(saved.h.unique()) == set(experiment.HORIZONS)
    assert not saved.duplicated(['h', *KEY]).any()
    common = panel[[f'y{h}' for h in experiment.HORIZONS]].notna().all(axis=1)
    rows, audit = [], []
    for year in range(2019, 2026):
        start = pd.Period(f'{year}-01', freq='M')
        test = panel[common & (panel.origin >= start) & (panel.origin < start + 12) & (panel.ym <= '2025-09')]
        for h in experiment.HORIZONS:
            target = f'y{h}'
            train = panel[(panel.origin + h + 2 < start) & panel[target].notna()]
            last = train.origin.max()
            assert last + h + 2 < test.origin.min()
            archive = saved.loc[(saved.h == h) & saved.ym.str.startswith(str(year))].set_index(KEY)
            pd.testing.assert_index_equal(archive.index, test.index)
            np.testing.assert_allclose(archive.actual, test[target], atol=1e-12, rtol=0)
            np.testing.assert_allclose(archive.tone_index, test.tone_index, atol=1e-12, rtol=0)
            assert archive.train_n.eq(len(train)).all() and archive.last_train_origin.eq(str(last)).all()
            out = archive[['actual', 'h', 'train_n', 'last_train_origin', RF + '_정형', RF + '_뉴스']].rename(
                columns={RF + '_정형': 'structured', RF + '_뉴스': 'v1'}).copy()
            for rule in RULES:
                x = fits[rule]
                model = make_pipeline(SimpleImputer(strategy='median'), spec.MODELS[RF]())
                model.fit(x.loc[train.index], train[target])
                pred = model.predict(x.loc[test.index])
                if rule == 'v1':
                    residual = np.abs(pred - out.v1)
                    max_diff = float(residual.max())
                    np.testing.assert_allclose(pred, out.v1, atol=1e-10, rtol=0)
                else:
                    out[rule] = pred
            rows.append(out.reset_index())
            audit.append(dict(year=year, h=h, n_train=len(train), last_train_origin=str(last),
                              last_label_available=str(last + h + 2), first_test=test.ym.min(),
                              last_test=test.ym.max(), n_test=len(test), v1_prediction_max_abs_diff=max_diff))
        print(f'{year} completed', flush=True)
    results = pd.concat(rows, ignore_index=True)
    assert len(results) == len(saved)
    assert results.groupby(KEY).h.nunique().eq(len(experiment.HORIZONS)).all()
    return results, pd.DataFrame(audit)


def summarize(predictions):
    scores, intervals = [], []
    for h, sample in predictions.groupby('h'):
        data = sample.rename(columns={'actual': spec.Y}).assign(zero=0.)
        scores.append(dict(h=h, n=len(data), months=data.ym.nunique(),
                           **{c: (data[c] - data[spec.Y]).abs().mean()
                              for c in ('zero', 'structured', *RULES)}))
        comparisons = [(r, base) for r in RULES for base in ('structured', 'zero')]
        for rule, base in comparisons + [(REVISED, 'v1')]:
            for ci in spec.paired_intervals(data, data[base], data[rule]):
                np.testing.assert_allclose(ci['delta'], scores[-1][rule] - scores[-1][base], atol=1e-12, rtol=0)
                intervals.append(dict(h=h, predictor=rule, reference=base, **ci))
    scores = pd.DataFrame(scores).set_index('h')
    archived = pd.read_csv(experiment.OUT / 'scores.csv').query('model == @RF').set_index('h')
    mapped = scores[['n', 'zero', 'structured', 'v1']].rename(
        columns={'zero': 'zero_mae', 'structured': 'base_mae', 'v1': 'news_mae'})
    same_values(mapped, archived[mapped.columns])
    intervals = pd.DataFrame(intervals)
    checks = pd.read_csv(experiment.OUT / 'intervals.csv')
    for reference, name in [('structured', RF), ('zero', RF + ' 대 무변동')]:
        idx = ['h', 'block']
        columns = ['delta', 'lo', 'hi']
        before = checks[checks.comparison.eq(name)].rename(columns={'estimate': 'delta'}).set_index(idx)
        after = intervals.query("predictor == 'v1' and reference == @reference").set_index(idx)
        same_values(after[columns].sort_index(), before[columns].sort_index())
    return scores, intervals


def main():
    docs, quality = classify_candidates()
    monthly, features = measurements(docs, quality)
    preds, audit = predict(features, monthly)
    scores, intervals = summarize(preds)
    OUT.mkdir(parents=True, exist_ok=True)
    monthly.to_csv(OUT / 'monthly.csv')
    district = features['v1'][['n', 'use_city']].copy()
    for rule in RULES:
        district = district.join(features[rule][spec.TONE].add_prefix(rule + '_'))
    district.to_csv(OUT / 'district_inputs.csv')
    preds.to_csv(OUT / 'predictions.csv', index=False)
    audit.to_csv(OUT / 'fold_checks.csv', index=False)
    scores.to_csv(OUT / 'scores.csv')
    intervals.to_csv(OUT / 'paired_intervals.csv', index=False)
    print(scores.to_string())


if __name__ == '__main__':
    main()
