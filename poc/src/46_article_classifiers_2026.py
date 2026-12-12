"""LLM 판정을 임시 정답으로 두고 2026년 기사 한 건 단위 분류기를 시간순으로 평가한다.

과제는 한국은행 Box 2의 세 가지를 옮긴 것이다: 관련성(포함·제외), 방향(오름·내림·중립), 시점(현재, 미래).
비교 모형: 기존 규칙, 글자 TF-IDF + 로지스틱, 고정 A.X 벡터 + 로지스틱(평균 / CLS·평균·최댓값 결합), 고정 A.X 벡터 + LightGBM.
(1) 단일 분할: 2026-01~08 학습, 09~11 시험.  (2) 월별 재학습: 2026-04~11을 그 전달까지의 기사로 학습해 차례로 예측.
실행: OPENBLAS_NUM_THREADS=1 poc/.venv/bin/python -I poc/src/46_article_classifiers_2026.py
결과: poc/out/article_clf_2026/ (scores.csv, predictions.parquet, pipeline_scores.csv, pipeline_predictions.parquet, monthly_index.csv, outlet_index.csv)
ARTICLE_TEXT=clean을 앞에 붙이면 50번이 바이라인·출처·제목 말머리를 떼어 낸 글을 쓰고 결과는 poc/out/article_clf_2026_clean/에 둔다
(45·47번도 같다). 정답(LLM 판정)과 규칙 기준선은 그대로다.
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, cohen_kappa_score, f1_score, log_loss,
                             precision_score, recall_score, roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
TEXT = os.environ.get('ARTICLE_TEXT', 'raw')          # raw: 수집한 그대로, clean: 50번이 정제한 글
assert TEXT in ('raw', 'clean'), TEXT
OUT = ROOT/('out/article_clf_2026_clean' if TEXT == 'clean' else 'out/article_clf_2026')
JUDGE = ROOT/'data/datasets/article_judge_2026'
TRAIN_END, FIRST_ROLLING = '2026-08', '2026-04'
GRID = (0.001, 0.01, 0.1, 1.0, 10.0, 100.0)
MODELS = {'tfidf_lr': 'text', 'ax_mean_lr': 'mean', 'ax_multi_lr': 'multi', 'ax_mean_lgbm': 'mean'}
SEED = 42


def article_texts(news):
    """모형에 넣는 글 '제목. 발췌문'을 news의 행 순서대로 돌려준다."""
    if TEXT == 'raw':
        return (news.title + '. ' + news.excerpt).to_numpy(object)
    clean = pd.read_parquet(ROOT/'data/datasets/article_clean/clean.parquet', columns=['id', 'title_clean', 'excerpt_clean'])
    clean = clean.set_index('id').loc[news.id]
    return (clean.title_clean + '. ' + clean.excerpt_clean).to_numpy(object)


def load():
    news = pd.read_parquet(ROOT/'data/datasets/news_price/articles.parquet',
                           columns=['id', 'ym', 'provider', 'title', 'excerpt', 'rule_relevant', 'rule_direction', 'rule_outlook'])
    labels = pd.DataFrame([json.loads(l) for l in (JUDGE/'labels_sonnet.jsonl').open(encoding='utf-8')])
    data = news.merge(labels, on='id', validate='one_to_one').sort_values('id').reset_index(drop=True)
    vec = np.load(OUT/'vectors.npz')
    assert (vec['id'] == data.id.to_numpy(str)).all() and len(data) == 3271
    feats = dict(text=article_texts(data), mean=vec['mean'],
                 multi=np.hstack([vec['cls'], vec['mean'], vec['max']]))
    return data, feats


def make(kind, c, balanced):
    weight = 'balanced' if balanced else None
    if kind == 'tfidf_lr':
        return make_pipeline(TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4), min_df=3, sublinear_tf=True, max_features=60000),
                             LogisticRegression(C=c, max_iter=3000, class_weight=weight))
    if kind.endswith('_lr'):
        return make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=3000, class_weight=weight))
    from lightgbm import LGBMClassifier  # 47번이 이 모듈을 torch와 함께 불러올 때 OpenMP가 겹치지 않도록 여기서 불러온다
    return LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=15, min_child_samples=20, subsample=0.8,
                          subsample_freq=1, colsample_bytree=0.5, reg_lambda=1.0, class_weight=weight,
                          random_state=SEED, n_jobs=4, verbose=-1)


def fit(kind, x, y, months, balanced):
    """로지스틱의 규제 강도 C는 학습 구간의 마지막 두 달을 검증으로 떼어 고른 뒤 전체 학습 구간으로 다시 맞춘다."""
    c = 0.1
    if kind.endswith('_lr'):
        late = np.isin(months, sorted(set(months))[-2:])
        if len(set(months)) >= 3 and set(y[~late]) == set(y):
            losses = {}
            for cand in GRID:
                m = make(kind, cand, balanced).fit(x[~late], y[~late])
                losses[cand] = log_loss(y[late], m.predict_proba(x[late]), labels=m.classes_)
            c = min(losses, key=losses.get)
    return make(kind, c, balanced).fit(x, y), c


def interval(y, pred, metric, reps=2000):
    rng = np.random.default_rng(SEED)
    draws = rng.integers(0, len(y), (reps, len(y)))
    return np.percentile([metric(y[i], pred[i]) for i in draws], [2.5, 97.5])


def score(task, y, pred, proba=None):
    if task == 'dir':
        row = dict(accuracy=accuracy_score(y, pred), macro_recall=balanced_accuracy_score(y, pred),
                   macro_precision=precision_score(y, pred, average='macro', zero_division=0),
                   macro_f1=f1_score(y, pred, average='macro'))
        row.update({f'recall_{k}': recall_score(y, pred, labels=[k], average='macro', zero_division=0) for k in 'UDN'})
        main = lambda a, b: f1_score(a, b, average='macro')
    else:
        row = dict(accuracy=accuracy_score(y, pred), recall=recall_score(y, pred, zero_division=0),
                   precision=precision_score(y, pred, zero_division=0), f1=f1_score(y, pred, zero_division=0))
        if proba is not None:
            row['auc'] = roc_auc_score(y, proba)
        main = lambda a, b: f1_score(a, b, zero_division=0)
    row['acc_lo'], row['acc_hi'] = interval(y, pred, accuracy_score)
    row['f1_lo'], row['f1_hi'] = interval(y, pred, main)
    return row


def targets(data):
    rel = data.rel.eq('Y').to_numpy()
    return {'rel': (np.ones(len(data), bool), rel.astype(int), False),
            'dir': (rel, data.dir.to_numpy(str), True),
            'cur': (rel, data.cur.eq('Y').to_numpy().astype(int), False),
            'fut': (rel, data.fut.eq('Y').to_numpy().astype(int), False)}


def rule_prediction(task, data):
    if task == 'rel':
        return data.rule_relevant.to_numpy().astype(int)
    if task == 'dir':
        return data.rule_direction.map({'상승': 'U', '하락': 'D'}).fillna('N').to_numpy(str)
    if task == 'fut':
        return data.rule_outlook.fillna(False).astype(bool).to_numpy().astype(int)
    return None


def single_split(data, feats):
    ym = data.ym.to_numpy(str)
    rows, kept = [], []
    keep = lambda task, name, test, y, pred: kept.append(pd.DataFrame(dict(
        id=data.id.to_numpy()[test], task=task, model=name, truth=y[test].astype(str), pred=np.asarray(pred).astype(str))))
    for task, (use, y, balanced) in targets(data).items():
        train, test = use & (ym <= TRAIN_END), use & (ym > TRAIN_END)
        base = dict(task=task, n_train=int(train.sum()), n_test=int(test.sum()))
        top = pd.Series(y[train]).mode()[0]
        rows.append({**base, 'model': 'majority', **score(task, y[test], np.full(test.sum(), top, dtype=y.dtype))})
        rule = rule_prediction(task, data)
        if rule is not None:
            rows.append({**base, 'model': 'rule', **score(task, y[test], rule[test])})
            keep(task, 'rule', test, y, rule[test])
        for kind, feat in MODELS.items():
            x = feats[feat]
            model, c = fit(kind, x[train], y[train], ym[train], balanced)
            proba = model.predict_proba(x[test])
            pred = model.classes_[proba.argmax(1)]
            rows.append({**base, 'model': kind, 'C': c if kind.endswith('_lr') else np.nan,
                         **score(task, y[test], pred, None if task == 'dir' else proba[:, 1])})
            keep(task, kind, test, y, pred)
            print(f"  {task:3s} {kind:13s} acc {rows[-1]['accuracy']:.4f}", flush=True)
    pd.concat(kept, ignore_index=True).to_parquet(OUT/'predictions.parquet', index=False)
    return pd.DataFrame(rows)


def tone(labels):
    """BOK 산식과 같은 꼴: (오름 − 내림) / (오름 + 내림 + 중립). 관련 기사가 없으면 결측."""
    u, d, n = (labels == 'U').sum(), (labels == 'D').sum(), (labels == 'N').sum()
    return (u-d)/(u+d+n) if u+d+n else np.nan


def rolling(data, feats):
    """매달 그 전달까지의 판정만으로 관련성·방향 모형을 다시 학습해 그달 기사를 예측한다 (운영 상황 모사)."""
    ym = data.ym.to_numpy(str)
    rel, direction = data.rel.eq('Y').to_numpy(), data.dir.to_numpy(str)
    truth = np.where(rel, direction, 'X')
    pred = pd.DataFrame({'id': data.id, 'ym': ym, 'provider': data.provider, 'judge': truth})
    pred['rule'] = np.where(data.rule_relevant, rule_prediction('dir', data), 'X')
    months = [m for m in sorted(set(ym)) if m >= FIRST_ROLLING]
    for kind, feat in MODELS.items():
        x, out = feats[feat], np.full(len(data), '', dtype=object)
        for month in months:
            past, now = ym < month, ym == month
            first, _ = fit(kind, x[past], rel[past].astype(int), ym[past], False)
            second, _ = fit(kind, x[past & rel], direction[past & rel], ym[past & rel], True)
            keep = first.predict(x[now]).astype(bool)
            out[now] = np.where(keep, second.classes_[second.predict_proba(x[now]).argmax(1)], 'X')
        pred[kind] = out
        print(f'  월별 재학습 {kind} 완료', flush=True)
    pred = pred[pred.ym >= FIRST_ROLLING].reset_index(drop=True)
    names = ['rule', *MODELS]
    scores = []
    for name in names:
        y, p = pred.judge.to_numpy(str), pred[name].to_numpy(str)
        lo, hi = interval(y, p, cohen_kappa_score, reps=1000)
        scores.append(dict(model=name, n=len(pred), accuracy=accuracy_score(y, p), kappa=cohen_kappa_score(y, p),
                           kappa_lo=lo, kappa_hi=hi, relevant_pred=int((p != 'X').sum()), relevant_judge=int((y != 'X').sum()),
                           recall_U=((p == 'U') & (y == 'U')).sum()/(y == 'U').sum(),
                           recall_D=((p == 'D') & (y == 'D')).sum()/(y == 'D').sum(),
                           precision_U=((p == 'U') & (y == 'U')).sum()/max((p == 'U').sum(), 1),
                           precision_D=((p == 'D') & (y == 'D')).sum()/max((p == 'D').sum(), 1)))
    monthly = pred.groupby('ym')[['judge', *names]].agg(lambda s: tone(s.to_numpy(str)))
    monthly.insert(0, 'n_relevant_judge', pred.groupby('ym').judge.agg(lambda s: (s != 'X').sum()))
    outlet = pred.groupby('provider')[['judge', *names]].agg(lambda s: tone(s.to_numpy(str)))
    outlet.insert(0, 'n_relevant_judge', pred.groupby('provider').judge.agg(lambda s: (s != 'X').sum()))
    outlet.insert(0, 'n', pred.groupby('provider').size())
    big = outlet[outlet.n_relevant_judge >= 30]
    for row in scores:
        name = row['model']
        row.update(month_r=monthly.judge.corr(monthly[name]), month_mae=(monthly.judge-monthly[name]).abs().mean(),
                   outlet_n=len(big), outlet_r=big.judge.corr(big[name]), outlet_mae=(big.judge-big[name]).abs().mean())
    return pred, pd.DataFrame(scores), monthly, outlet.sort_values('n_relevant_judge', ascending=False)


def main():
    data, feats = load()
    print('단일 분할 (학습 2026-01~08, 시험 09~11)', flush=True)
    scores = single_split(data, feats)
    scores.to_csv(OUT/'scores.csv', index=False)
    print('월별 재학습 (2026-04~11)', flush=True)
    pred, pipe, monthly, outlet = rolling(data, feats)
    pred.to_parquet(OUT/'pipeline_predictions.parquet', index=False)
    pipe.to_csv(OUT/'pipeline_scores.csv', index=False)
    monthly.to_csv(OUT/'monthly_index.csv')
    outlet.to_csv(OUT/'outlet_index.csv')
    pd.set_option('display.width', 250, 'display.max_columns', 40)
    for task, part in scores.groupby('task', sort=False):
        print(f'\n[{task}] 학습 {part.n_train.iat[0]} · 시험 {part.n_test.iat[0]}')
        print(part.drop(columns=['task', 'n_train', 'n_test']).dropna(axis=1, how='all').round(4).to_string(index=False))
    print('\n[월별 재학습: 제외·오름·내림·중립 4분류]'); print(pipe.round(4).to_string(index=False))
    print('\n[월별 논조 지수]'); print(monthly.round(3).to_string())
    print('\n[매체별 논조 지수, 2026-04~11]'); print(outlet.round(3).to_string())


if __name__ == '__main__':
    main()
