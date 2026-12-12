"""2026년 LLM 판정 전체로 관련성·방향 분류기를 학습해 2020-01~2026-11 기사(52번 keep=True)에 적용하고 월별 지수를 만든다.

모형 (46번의 make·fit 그대로, 글은 수집 원문 raw):
  주 모형  tfidf : 관련성 tfidf_lr, 방향 tfidf_lr
  비교 모형 ax    : 관련성 ax_mean_lgbm, 방향 ax_mean_lr
관련성은 클래스 가중 없이, 방향은 LLM이 관련(Y)으로 판정한 기사만으로 클래스 가중(balanced)으로 학습한다 (46번 월별 재학습과 같다).
2020~2025 기사: 2026년 판정 3,271건 전체로 학습한 모형으로 예측한다.
2026 기사: 같은 기사로 학습한 모형의 예측은 표본 안 예측이라, 그달을 뺀 나머지 2026년 달로 학습해 예측한다(월 단위 교차 적합).
과거 검증: 54번 300건(학습에 쓰지 않음)의 LLM 판정과 연도별로 비교한다.
지수: 관련으로 예측된 기사로 tone = (오름 − 내림)/(오름 + 내림 + 중립), 월별 관련 기사 수도 저장.
실행: OPENBLAS_NUM_THREADS=1 poc/.venv/bin/python -I poc/src/55_classify_2020.py  (53·54번을 먼저 실행)
결과: poc/data/datasets/lag2020/predictions.parquet (기사 단위)
      poc/out/lag2020/past_validation.csv, past_validation_shares.csv, monthly_index.csv
"""
import json
import os
import sys
from importlib import import_module
from pathlib import Path

os.environ['ARTICLE_TEXT'] = 'raw'
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score, precision_score, recall_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
base = import_module('46_article_classifiers_2026')
assert base.TEXT == 'raw'
DATA = ROOT/'data/datasets/lag2020'
OUT = ROOT/'out/lag2020'
PIPES = {'tfidf': (('tfidf_lr', 'text'), ('tfidf_lr', 'text')),
         'ax': (('ax_mean_lgbm', 'mean'), ('ax_mean_lr', 'mean'))}
SEED = 42


def targets_2020():
    """예측 대상 기사(2020-01 이후, keep=True)와 그 특징."""
    news = pd.read_parquet(ROOT/'data/datasets/news_price/articles.parquet',
                           columns=['id', 'ym', 'provider', 'title', 'excerpt', 'rule_relevant', 'rule_direction'])
    keep = pd.read_parquet(ROOT/'data/datasets/article_prefilter/prefilter.parquet', columns=['id', 'keep'])
    news = news.merge(keep, on='id', validate='one_to_one')
    news = news[(news.ym >= '2020-01') & news.keep].sort_values('id').reset_index(drop=True)
    old = np.load(DATA/'vectors_2020_2025.npz')
    new = np.load(base.OUT/'vectors.npz')
    ids = np.concatenate([old['id'], new['id']])
    pos = pd.Series(np.arange(len(ids)), index=ids)
    assert pos.index.is_unique
    mean = np.vstack([old['mean'], new['mean']])[pos.loc[news.id.astype(str)].to_numpy()]
    return news, dict(text=base.article_texts(news), mean=mean)


def train(kind, x, y, months, balanced):
    model, c = base.fit(kind, x, y, months, balanced)
    return model


def predict(pipe, feats_train, data, feats_test):
    """관련성 모형과 방향 모형을 학습해 대상 기사의 관련 확률과 4분류(X·U·D·N)를 돌려준다."""
    (rk, rf), (dk, df) = PIPES[pipe]
    ym = data.ym.to_numpy(str)
    rel = data.rel.eq('Y').to_numpy()
    m_rel = train(rk, feats_train[rf], rel.astype(int), ym, False)
    m_dir = train(dk, feats_train[df][rel], data.dir.to_numpy(str)[rel], ym[rel], True)
    p_rel = m_rel.predict_proba(feats_test[rf])[:, 1]
    p_dir = m_dir.classes_[m_dir.predict_proba(feats_test[df]).argmax(1)]
    return p_rel, p_dir


def tone(labels):
    return base.tone(np.asarray(labels, dtype=str))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data, feats = base.load()                       # 2026년 LLM 판정 3,271건
    news, nfeats = targets_2020()
    is26 = news.ym.ge('2026-01').to_numpy()
    for pipe in PIPES:
        prob, direc = np.full(len(news), np.nan), np.full(len(news), '', dtype=object)
        # 2020~2025: 2026년 전체로 학습
        sub = {k: v[~is26] for k, v in nfeats.items()}
        p, d = predict(pipe, feats, data, sub)
        prob[~is26], direc[~is26] = p, d
        # 2026: 그달을 뺀 2026년 달로 학습 (월 단위 교차 적합)
        for month in sorted(news.ym[is26].unique()):
            tr = data.ym.ne(month).to_numpy()
            te = (news.ym == month).to_numpy()
            p, d = predict(pipe, {k: v[tr] for k, v in feats.items()}, data[tr].reset_index(drop=True),
                           {k: v[te] for k, v in nfeats.items()})
            prob[te], direc[te] = p, d
        news[f'{pipe}_prob_rel'] = prob
        news[f'{pipe}_dir'] = direc                                  # 방향 모형의 출력 (관련성과 무관하게)
        news[f'{pipe}_label'] = np.where(prob >= 0.5, direc, 'X')     # 관련 예측일 때만 방향, 아니면 X
        print(f'{pipe}: 관련 예측 {(prob >= .5).mean():.3f}', flush=True)
    news['rule_label'] = np.where(news.rule_relevant, news.rule_direction.map({'상승': 'U', '하락': 'D'}).fillna('N'), 'X')
    news['cross_fit_2026'] = is26
    news.drop(columns=['title', 'excerpt']).to_parquet(DATA/'predictions.parquet', index=False)

    # --- 과거 기간 검증 (54번 300건)
    judge = pd.DataFrame([json.loads(l) for l in (DATA/'judge_past_sonnet.jsonl').open(encoding='utf-8')])
    judge = judge.drop_duplicates('id')
    sample = pd.read_csv(DATA/'judge_past_sample.csv', dtype={'id': str})
    news['id'] = news.id.astype(str)
    judge['id'] = judge.id.astype(str)
    val = sample[['id']].merge(judge, on='id', validate='one_to_one').merge(news, on='id', validate='one_to_one')
    print(f'과거 검증 표본 {len(sample)} | 판정 {len(judge)} | 결합 {len(val)}', flush=True)
    val['year'] = val.ym.str[:4]
    val['judge4'] = np.where(val.rel.eq('Y'), val.dir, 'X')
    rng = np.random.default_rng(SEED)
    rows = []
    groups = [(y, g) for y, g in val.groupby('year')] + [('2020-2025', val)]
    for model in ('tfidf', 'ax', 'rule'):
        for year, g in groups:
            y_rel = g.rel.eq('Y').to_numpy().astype(int)
            p_rel = (g[f'{model}_prob_rel'] >= .5).to_numpy().astype(int) if model != 'rule' else g.rule_relevant.to_numpy().astype(int)
            rel_y = g.rel.eq('Y').to_numpy()
            y_dir = g.dir.to_numpy(str)[rel_y]
            p_dir = (g[f'{model}_dir'] if model != 'rule' else g.rule_label.replace('X', 'N')).to_numpy(str)[rel_y]
            if model == 'rule':   # 규칙은 관련성 판정과 관계없이 방향을 낸다
                p_dir = g.rule_direction.map({'상승': 'U', '하락': 'D'}).fillna('N').to_numpy(str)[rel_y]
            y4, p4 = g.judge4.to_numpy(str), g[f'{model}_label'].to_numpy(str)
            row = dict(model=model, year=year, n=len(g), n_rel_judge=int(y_rel.sum()), n_rel_pred=int(p_rel.sum()),
                       rel_accuracy=accuracy_score(y_rel, p_rel), rel_precision=precision_score(y_rel, p_rel, zero_division=0),
                       rel_recall=recall_score(y_rel, p_rel, zero_division=0), rel_f1=f1_score(y_rel, p_rel, zero_division=0),
                       n_U=int((y_dir == 'U').sum()), n_D=int((y_dir == 'D').sum()), n_N=int((y_dir == 'N').sum()),
                       dir_accuracy=accuracy_score(y_dir, p_dir),
                       dir_macro_f1=f1_score(y_dir, p_dir, labels=['U', 'D', 'N'], average='macro', zero_division=0),
                       four_accuracy=accuracy_score(y4, p4), four_kappa=cohen_kappa_score(y4, p4),
                       tone_judge=tone(y4[y4 != 'X']), tone_pred=tone(p4[p4 != 'X']))
            if year == '2020-2025':   # 기사 재표집 95% 구간 (합산만)
                draws = rng.integers(0, len(g), (2000, len(g)))
                f1s = [f1_score(y_rel[i], p_rel[i], zero_division=0) for i in draws]
                accs = [accuracy_score(y_rel[i], p_rel[i]) for i in draws]
                dd = rng.integers(0, len(y_dir), (2000, len(y_dir)))
                mf1 = [f1_score(y_dir[i], p_dir[i], labels=['U', 'D', 'N'], average='macro', zero_division=0) for i in dd]
                row.update(rel_accuracy_lo=np.percentile(accs, 2.5), rel_accuracy_hi=np.percentile(accs, 97.5),
                           rel_f1_lo=np.percentile(f1s, 2.5), rel_f1_hi=np.percentile(f1s, 97.5),
                           dir_macro_f1_lo=np.percentile(mf1, 2.5), dir_macro_f1_hi=np.percentile(mf1, 97.5))
            rows.append(row)
    pv = pd.DataFrame(rows)
    ref = pd.read_csv(base.OUT/'scores.csv')
    for model, (rk, dk) in {'tfidf': ('tfidf_lr', 'tfidf_lr'), 'ax': ('ax_mean_lgbm', 'ax_mean_lr'), 'rule': ('rule', 'rule')}.items():
        r = ref[(ref.task == 'rel') & (ref.model == rk)].iloc[0]
        d = ref[(ref.task == 'dir') & (ref.model == dk)].iloc[0]
        pv.loc[len(pv)] = dict(model=model, year='2026 시험(46번 참고)', n=int(r.n_test), rel_accuracy=r.accuracy,
                               rel_f1=r.f1, rel_precision=r.precision, rel_recall=r.recall,
                               dir_accuracy=d.accuracy, dir_macro_f1=d.macro_f1)
    pv.to_csv(OUT/'past_validation.csv', index=False)
    # 예측 분포 대 LLM 분포 (지수 편향 확인)
    shares = []
    for who, col in [('judge', 'judge4'), ('tfidf', 'tfidf_label'), ('ax', 'ax_label'), ('rule', 'rule_label')]:
        for year, g in groups:
            c = g[col].value_counts()
            shares.append(dict(source=who, year=year, n=len(g), **{k: int(c.get(k, 0)) for k in 'XUDN'}))
    pd.DataFrame(shares).to_csv(OUT/'past_validation_shares.csv', index=False)

    # --- 월별 지수
    months = pd.period_range('2020-01', '2026-11', freq='M').astype(str)
    idx = pd.DataFrame(index=pd.Index(months, name='ym'))
    idx['n_keep'] = news.groupby('ym').size()
    for pipe in PIPES:
        lab = news[f'{pipe}_label']
        for k in 'UDN':
            idx[f'{pipe}_{k}'] = lab.eq(k).groupby(news.ym).sum()
        idx[f'{pipe}_n_relevant'] = idx[[f'{pipe}_{k}' for k in 'UDN']].sum(axis=1)
        idx[f'tone_{pipe}'] = (idx[f'{pipe}_U'] - idx[f'{pipe}_D']) / idx[f'{pipe}_n_relevant']
    rule = pd.read_csv(ROOT/'out/seoul_news/monthly.csv', index_col='ym')
    idx['tone_rule'] = rule.tone_index
    idx['rule_n_directional'] = rule[['up', 'flat', 'down']].sum(axis=1)
    lab26 = pd.DataFrame([json.loads(l) for l in (base.JUDGE/'labels_sonnet.jsonl').open(encoding='utf-8')])
    lab26 = lab26.merge(news[['id', 'ym']].assign(id=lambda d: d.id.astype(str)), left_on=lab26.id.astype(str), right_on='id')
    j4 = pd.Series(np.where(lab26.rel.eq('Y'), lab26.dir, 'X'), index=lab26.index)
    idx['tone_llm_2026'] = j4.groupby(lab26.ym).agg(lambda s: tone(s[s != 'X'].to_numpy(str)))
    idx['cross_fit_2026'] = idx.index >= '2026-01'
    idx.to_csv(OUT/'monthly_index.csv')
    pd.set_option('display.width', 250, 'display.max_columns', 40)
    print(pv.round(3).to_string(index=False))
    print(pd.DataFrame(shares).to_string(index=False))
    print(idx[['n_keep', 'tfidf_n_relevant', 'tone_tfidf', 'tone_ax', 'tone_rule', 'tone_llm_2026']].round(3).to_string())
    print(idx[['tone_tfidf', 'tone_ax', 'tone_rule']].corr().round(3))


if __name__ == '__main__':
    main()
