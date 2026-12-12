"""기사 제목·발췌문 TF-IDF가 정형 릿지 회귀보다 예측을 개선하는지 평가한다."""
from importlib import import_module
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from kiwipiepy import Kiwi
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
dataset = import_module('19_news_price_dataset')
horizons = dataset.horizons
OUT = ROOT/'out/tfidf'


def monthly_text():
    df = pd.read_parquet(dataset.OUT/'articles.parquet').query('rule_relevant').copy()
    kiwi = Kiwi(num_workers=2)
    docs = kiwi.tokenize((df.title+'. '+df.excerpt).tolist())
    df['words'] = [' '.join(t.form for t in doc if t.tag in ('NNG','NNP') and len(t.form)>1
                            and t.form not in dataset.news.STOP) for doc in docs]
    return df.groupby('ym').words.agg(' '.join)


def main():
    panel = pd.read_parquet(dataset.OUT/'district_month.parquet')
    texts = monthly_text()
    rows = []
    for year in range(2019, 2026):
        jan = f'{year}-01'
        test = panel[panel.common_test & panel.ym.str.startswith(str(year))]
        for h in horizons.HORIZONS:
            target = f'y{h}'
            train = panel[panel[target].notna() & (panel[f'label_available_{h}m'] < jan)]
            prep = make_pipeline(SimpleImputer(strategy='median'), StandardScaler())
            x = csr_matrix(prep.fit_transform(train[horizons.STRUCTURED]))
            xv = csr_matrix(prep.transform(test[horizons.STRUCTURED]))
            vocab = TfidfVectorizer(tokenizer=str.split, token_pattern=None, lowercase=False,
                                    sublinear_tf=True, max_features=1000, min_df=2)
            train_months = sorted(train.ym.unique())
            vocab.fit(texts.reindex(train_months, fill_value=''))
            # Encode each month once, then broadcast its vector to its districts.
            text_months = pd.Index(sorted(set(train_months) | set(test.ym)))
            matrix = vocab.transform(texts.reindex(text_months,fill_value=''))
            text = matrix[text_months.get_indexer(train.ym)]
            text_test = matrix[text_months.get_indexer(test.ym)]
            scored = test[['gu','ym',target]].rename(columns={target:'actual'}).copy()
            scored['h'] = h
            for label, a, b in [('structured',x,xv), ('tfidf',hstack([x,text]),hstack([xv,text_test]))]:
                fit = Ridge(alpha=10, solver='lsqr', tol=1e-8).fit(a,train[target])
                scored[label] = fit.predict(b)
            rows.append(scored)
    pred = pd.concat(rows,ignore_index=True)
    scores = []
    for h, frame in pred.groupby('h'):
        base = (frame.structured-frame.actual).abs().mean()
        expanded = (frame.tfidf-frame.actual).abs().mean()
        for ci in horizons.spec.paired_intervals(frame.rename(columns={'actual':'ret24'}),frame.structured,frame.tfidf):
            scores.append(dict(h=h,n=len(frame),structured_mae=base,tfidf_mae=expanded,**ci))
    OUT.mkdir(parents=True, exist_ok=True)
    pred.to_csv(OUT/'predictions.csv',index=False)
    pd.DataFrame(scores).to_csv(OUT/'scores.csv',index=False)


if __name__ == '__main__':
    main()
