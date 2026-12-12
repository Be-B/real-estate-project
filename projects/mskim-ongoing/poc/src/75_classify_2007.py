"""55번과 같은 분류기를 2007-01~2026-11 기사(72번 keep=True)에 적용해 월별 뉴스 지수를 2007-01부터 만든다.

55번의 PIPES·predict()·tone()을 그대로 부른다. 달라지는 것은 대상 기사의 시작 달(2020-01 → 2007-01)과 벡터 파일뿐이다.
  tfidf : 관련성 tfidf_lr, 방향 tfidf_lr   (2020 분석에서 사전에 정한 지수)
  ax    : 관련성 ax_mean_lgbm, 방향 ax_mean_lr
  rule  : 12번 키워드 규칙(72번이 2007년부터 같은 함수로 만든 rule_monthly.csv)
2007~2025 기사: 2026년 LLM 판정 3,271건 전체로 학습한 모형으로 예측한다. 2026 기사: 그달을 뺀 2026년 달로 학습해 예측(월 단위 교차 적합).
분류기는 2026년 기사로 학습했으므로 2007~2019년 기사에는 표현·매체 환경 차이가 있다. 그 검증은 76번이 한다.
재현 확인: 2020-01 이후의 지수 값과 기사 단위 라벨을 기존 poc/out/lag2020/monthly_index.csv, poc/data/datasets/lag2020/predictions.parquet 과 대조한다.
실행: OPENBLAS_NUM_THREADS=1 poc/.venv/bin/python -I poc/src/75_classify_2007.py  (72·73번을 먼저 실행)
결과: poc/data/datasets/lag2007/predictions.parquet (기사 단위)
      poc/out/lag2007/monthly_index.csv, index_replication.csv
"""
import json
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
c55 = import_module('55_classify_2020')
base = c55.base
assert base.TEXT == 'raw'
DATA = ROOT/'data/datasets/lag2007'
OUT = ROOT/'out/lag2007'
OLD_DATA = ROOT/'data/datasets/lag2020'
OLD_OUT = ROOT/'out/lag2020'
START = '2007-01'


def targets():
    news = pd.read_parquet(DATA/'articles.parquet',
                           columns=['id', 'ym', 'provider', 'title', 'excerpt', 'rule_relevant', 'rule_direction'])
    keep = pd.read_parquet(DATA/'prefilter.parquet', columns=['id', 'keep'])
    news = news.merge(keep, on='id', validate='one_to_one')
    news = news[(news.ym >= START) & news.keep].sort_values('id').reset_index(drop=True)
    parts = [np.load(DATA/'vectors_2007_2019.npz'), np.load(OLD_DATA/'vectors_2020_2025.npz'), np.load(base.OUT/'vectors.npz')]
    ids = np.concatenate([p['id'] for p in parts])
    pos = pd.Series(np.arange(len(ids)), index=ids)
    assert pos.index.is_unique
    mean = np.vstack([p['mean'] for p in parts])[pos.loc[news.id.astype(str)].to_numpy()]
    return news, dict(text=base.article_texts(news), mean=mean)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data, feats = base.load()                       # 2026년 LLM 판정 3,271건
    news, nfeats = targets()
    is26 = news.ym.ge('2026-01').to_numpy()
    for pipe in c55.PIPES:
        prob, direc = np.full(len(news), np.nan), np.full(len(news), '', dtype=object)
        sub = {k: v[~is26] for k, v in nfeats.items()}
        p, d = c55.predict(pipe, feats, data, sub)
        prob[~is26], direc[~is26] = p, d
        for month in sorted(news.ym[is26].unique()):
            tr = data.ym.ne(month).to_numpy()
            te = (news.ym == month).to_numpy()
            p, d = c55.predict(pipe, {k: v[tr] for k, v in feats.items()}, data[tr].reset_index(drop=True),
                               {k: v[te] for k, v in nfeats.items()})
            prob[te], direc[te] = p, d
        news[f'{pipe}_prob_rel'] = prob
        news[f'{pipe}_dir'] = direc
        news[f'{pipe}_label'] = np.where(prob >= 0.5, direc, 'X')
        print(f'{pipe}: 관련 예측 {(prob >= .5).mean():.3f}', flush=True)
    news['rule_label'] = np.where(news.rule_relevant, news.rule_direction.map({'상승': 'U', '하락': 'D'}).fillna('N'), 'X')
    news['cross_fit_2026'] = is26
    news.drop(columns=['title', 'excerpt']).to_parquet(DATA/'predictions.parquet', index=False)

    # --- 월별 지수 (55번과 같은 식)
    months = pd.period_range(START, '2026-11', freq='M').astype(str)
    idx = pd.DataFrame(index=pd.Index(months, name='ym'))
    idx['n_keep'] = news.groupby('ym').size()
    for pipe in c55.PIPES:
        lab = news[f'{pipe}_label']
        for k in 'UDN':
            idx[f'{pipe}_{k}'] = lab.eq(k).groupby(news.ym).sum()
        idx[f'{pipe}_n_relevant'] = idx[[f'{pipe}_{k}' for k in 'UDN']].sum(axis=1)
        idx[f'tone_{pipe}'] = (idx[f'{pipe}_U'] - idx[f'{pipe}_D']) / idx[f'{pipe}_n_relevant']
    rule = pd.read_csv(OUT/'rule_monthly.csv', index_col='ym')
    idx['tone_rule'] = rule.tone_index
    idx['rule_n_directional'] = rule.rule_n_directional
    lab26 = pd.DataFrame([json.loads(l) for l in (base.JUDGE/'labels_sonnet.jsonl').open(encoding='utf-8')])
    lab26 = lab26.merge(news[['id', 'ym']].assign(id=lambda d: d.id.astype(str)), left_on=lab26.id.astype(str), right_on='id')
    j4 = pd.Series(np.where(lab26.rel.eq('Y'), lab26.dir, 'X'), index=lab26.index)
    idx['tone_llm_2026'] = j4.groupby(lab26.ym).agg(lambda s: c55.tone(s[s != 'X'].to_numpy(str)))
    idx['cross_fit_2026'] = idx.index >= '2026-01'
    idx.to_csv(OUT/'monthly_index.csv')

    # --- 재현 확인: 2020-01 이후가 기존 결과와 같은가
    ref = pd.read_csv(OLD_OUT/'monthly_index.csv', index_col='ym')
    mine = idx.loc[ref.index]
    rows = []
    for col in ref.columns:
        a, b = mine[col], ref[col]
        if a.dtype == bool or b.dtype == bool:
            rows.append(dict(level='month', column=col, n=len(ref), max_abs_diff=float((a.astype(bool) != b.astype(bool)).sum()),
                             same_missing=True, months_differ=int((a.astype(bool) != b.astype(bool)).sum())))
            continue
        d = (a - b).abs()
        rows.append(dict(level='month', column=col, n=len(ref), max_abs_diff=float(d.max()), same_missing=bool((a.isna() == b.isna()).all()),
                         months_differ=int((d > 1e-12).sum())))
    oldp = pd.read_parquet(OLD_DATA/'predictions.parquet')
    both = news.merge(oldp, on='id', suffixes=('', '_old'), validate='one_to_one')
    assert len(both) == len(oldp) == int((news.ym >= '2020-01').sum())
    for col in ('tfidf_label', 'ax_label', 'rule_label'):
        rows.append(dict(level='article', column=col, n=len(both), max_abs_diff=np.nan, same_missing=True,
                         months_differ=np.nan, articles_differ=int((both[col] != both[col + '_old']).sum())))
    for col in ('tfidf_prob_rel', 'ax_prob_rel'):
        rows.append(dict(level='article', column=col, n=len(both), max_abs_diff=float((both[col] - both[col + '_old']).abs().max()),
                         same_missing=True, months_differ=np.nan,
                         articles_differ=int(((both[col] >= .5) != (both[col + '_old'] >= .5)).sum())))
    rep = pd.DataFrame(rows)
    rep.to_csv(OUT/'index_replication.csv', index=False)
    pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_rows', 300)
    print(rep.to_string(index=False))
    print(idx[['n_keep', 'tfidf_n_relevant', 'tone_tfidf', 'ax_n_relevant', 'tone_ax', 'tone_rule', 'rule_n_directional']].round(3).to_string())
    print(idx[['tone_tfidf', 'tone_ax', 'tone_rule']].corr().round(3))
    for name, col in (('tfidf', 'tone_tfidf'), ('ax', 'tone_ax'), ('rule', 'tone_rule')):
        for a, b in (('2007-01', '2013-12'), ('2014-01', '2019-12'), ('2020-01', '2025-09'), ('2007-01', '2025-09')):
            t = idx.loc[a:b, col]
            print(f'{name} {a}~{b}: 상승 우세 {int((t > 0).sum())} | 하락 우세 {int((t < 0).sum())} | 0 {int((t == 0).sum())} | 결측 {int(t.isna().sum())}')


if __name__ == '__main__':
    main()
