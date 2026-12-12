"""기사 글 정제(50번)가 분류 결과에 준 영향을 정제 전후로 비교한다.

(1) 같은 시험 기사에서 정확도가 얼마나 달라졌는가 (기사 재표집 95% 구간, 달라진 예측 수)
(2) 글만 보고 어느 매체 기사인지 맞힐 수 있는 정도가 얼마나 줄었는가 (바이라인이 매체 정보를 흘리고 있었는지 확인)
(3) 월별 재학습 지수의 κ와 월·매체 상관, 미세조정 점수(두 쪽 모두 있을 때)
45·46번을 ARTICLE_TEXT 없이 한 번, ARTICLE_TEXT=clean으로 한 번 실행한 뒤에 돌린다.
실행: OPENBLAS_NUM_THREADS=1 poc/.venv/bin/python -I poc/src/51_clean_text_effect.py
결과: poc/out/article_clf_2026_clean/effect_scores.csv, effect_outlet_id.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT/'out/article_clf_2026', ROOT/'out/article_clf_2026_clean'
MODELS = ['tfidf_lr', 'ax_mean_lr', 'ax_multi_lr', 'ax_mean_lgbm']
TRAIN_END, SEED = '2026-08', 42


def accuracy_change():
    raw, clean = pd.read_parquet(RAW/'predictions.parquet'), pd.read_parquet(CLEAN/'predictions.parquet')
    both = raw.merge(clean, on=['id', 'task', 'model'], suffixes=('_raw', '_clean'), validate='one_to_one')
    assert (both.truth_raw == both.truth_clean).all()
    rng, rows = np.random.default_rng(SEED), []
    for task in ('rel', 'dir', 'cur', 'fut'):
        for model in MODELS:
            g = both[(both.task == task) & (both.model == model)]
            a, b = (g.pred_raw == g.truth_raw).to_numpy(), (g.pred_clean == g.truth_raw).to_numpy()
            draws = rng.integers(0, len(g), (2000, len(g)))
            lo, hi = np.percentile(b[draws].mean(1) - a[draws].mean(1), [2.5, 97.5])
            rows.append(dict(task=task, model=model, n=len(g), acc_raw=a.mean(), acc_clean=b.mean(), diff=b.mean() - a.mean(),
                             diff_lo=lo, diff_hi=hi, changed=int((g.pred_raw != g.pred_clean).sum())))
    return pd.DataFrame(rows)


def outlet_identification():
    """글에 매체를 알려 주는 단서가 얼마나 남았는지 본다. 2026-01~08로 학습해 09~11 기사의 매체를 맞힌다."""
    news = pd.read_parquet(ROOT/'data/datasets/news_price/articles.parquet', columns=['id', 'ym', 'provider', 'title', 'excerpt'])
    news = news[news.ym >= '2026-01'].sort_values('id').reset_index(drop=True)
    clean = pd.read_parquet(ROOT/'data/datasets/article_clean/clean.parquet').set_index('id').loc[news.id].reset_index()
    text = dict(raw=(news.title + '. ' + news.excerpt).to_numpy(object), clean=(clean.title_clean + '. ' + clean.excerpt_clean).to_numpy(object))
    vec = dict(raw=np.load(RAW/'vectors.npz'), clean=np.load(CLEAN/'vectors.npz'))
    train, test, y = (news.ym <= TRAIN_END).to_numpy(), (news.ym > TRAIN_END).to_numpy(), news.provider.to_numpy()
    rows = [dict(text='(가장 많은 매체만 찍기)', features='-', n_test=int(test.sum()), outlets=len(set(y)),
                 accuracy=(y[test] == pd.Series(y[train]).mode()[0]).mean())]
    for kind in ('raw', 'clean'):
        assert (vec[kind]['id'] == news.id.to_numpy(str)).all()
        tfidf = make_pipeline(TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4), min_df=3, sublinear_tf=True, max_features=60000),
                              LogisticRegression(C=10, max_iter=3000)).fit(text[kind][train], y[train])
        dense = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=3000)).fit(vec[kind]['mean'][train], y[train])
        rows.append(dict(text=kind, features='tfidf', n_test=int(test.sum()), outlets=len(set(y)), accuracy=(tfidf.predict(text[kind][test]) == y[test]).mean()))
        rows.append(dict(text=kind, features='ax_mean', n_test=int(test.sum()), outlets=len(set(y)), accuracy=(dense.predict(vec[kind]['mean'][test]) == y[test]).mean()))
    return pd.DataFrame(rows)


def main():
    pd.set_option('display.width', 220)
    change, outlet = accuracy_change(), outlet_identification()
    change.to_csv(CLEAN/'effect_scores.csv', index=False)
    outlet.to_csv(CLEAN/'effect_outlet_id.csv', index=False)
    print('[정확도: 정제 전(raw) → 후(clean), 차이와 95% 구간, 달라진 예측 수]')
    print(change.round(3).to_string(index=False))
    print(f'구간이 0을 포함하지 않는 비교: {int(((change.diff_lo > 0) | (change.diff_hi < 0)).sum())}개 / {len(change)}개')
    print('\n[글만 보고 매체 맞히기]')
    print(outlet.round(3).to_string(index=False))
    a, b = pd.read_csv(RAW/'pipeline_scores.csv').set_index('model'), pd.read_csv(CLEAN/'pipeline_scores.csv').set_index('model')
    print('\n[월별 재학습: 4분류 κ, 월 지수 상관, 매체 지수 상관]')
    print(pd.DataFrame({f'{c}_{k}': s[c] for c in ('kappa', 'month_r', 'outlet_r') for k, s in (('raw', a), ('clean', b))}).round(3).to_string())
    if (RAW/'finetune_scores.csv').exists() and (CLEAN/'finetune_scores.csv').exists():
        keys, cols = ['task', 'model', 'seed'], ['epochs', 'accuracy', 'f1', 'recall_D']
        a, b = pd.read_csv(RAW/'finetune_scores.csv'), pd.read_csv(CLEAN/'finetune_scores.csv')
        both = a[keys + cols].merge(b[keys + cols], on=keys, suffixes=('_raw', '_clean')).sort_values(keys)
        print('\n[미세조정: 같은 과제·모형·시드. MPS에서는 같은 조건도 실행마다 달라진다]')
        print(both.round(3).to_string(index=False))


if __name__ == '__main__':
    main()
