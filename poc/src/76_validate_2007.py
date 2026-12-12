"""2026년 기사로 학습한 분류기가 과거 기사에 맞는지: LLM 판정 표본과의 'AI 기준 일치도'를 기간별로 낸다.

정답은 사람 라벨이 아니라 LLM(sonnet, 44번 GUIDE) 판정이다. 그래서 수치는 정확도가 아니라 AI 기준 일치도다.
표본: 2007~2019년은 74번 650건(연도별 50건), 2020~2025년은 54번 300건(연도별 50건). 둘 다 학습에 쓰지 않았다.
분류기 예측은 75번 predictions.parquet 에서 읽는다(2020~2025 예측은 55번과 같은 값인지 75번이 대조했다).
지표는 55번 과거 검증과 같다: 관련성(정확도·정밀도·재현율·F1, 표본 전체), 방향(LLM이 관련으로 본 기사만, 정확도·macro F1),
4분류(X·U·D·N) 정확도·κ, LLM 판정 지수와 예측 지수. 덧붙여 4분류 기준 내림(D)·오름(U) 기사의 재현율·정밀도를 낸다.
기간: 2007-2013, 2014-2019, 2020-2025, 그리고 연도별. 기간 합산 행에는 기사 재표집 95% 구간(2,000회, 시드 42)을 붙인다.
실행: poc/.venv/bin/python -I poc/src/76_validate_2007.py  (74·75번을 먼저 실행)
결과: poc/out/lag2007/past_validation.csv, past_validation_shares.csv
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score, precision_score, recall_score

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/datasets/lag2007'
OLD = ROOT/'data/datasets/lag2020'
OUT = ROOT/'out/lag2007'
SEED = 42
PERIODS = {'2007-2013': ('2007', '2013'), '2014-2019': ('2014', '2019'), '2020-2025': ('2020', '2025'), '2007-2019': ('2007', '2019')}


def tone(labels):
    u, d, n = (labels == 'U').sum(), (labels == 'D').sum(), (labels == 'N').sum()
    return (u - d)/(u + d + n) if u + d + n else np.nan


def load_judge(folder):
    j = pd.DataFrame([json.loads(l) for l in (folder/'judge_past_sonnet.jsonl').open(encoding='utf-8')])
    j['id'] = j.id.astype(str)
    j = j.drop_duplicates('id')
    s = pd.read_csv(folder/'judge_past_sample.csv', dtype={'id': str})
    return s[['id']].merge(j, on='id', how='left', validate='one_to_one'), len(s)


def main():
    pred = pd.read_parquet(DATA/'predictions.parquet')
    pred['id'] = pred.id.astype(str)
    j07, n07 = load_judge(DATA)
    j20, n20 = load_judge(OLD)
    judge = pd.concat([j07, j20], ignore_index=True)
    missing = int(judge.rel.isna().sum())
    print(f'표본 {n07} + {n20} | 판정 누락 {missing}')
    val = judge.dropna(subset=['rel']).merge(pred, on='id', validate='one_to_one')
    assert len(val) == len(judge) - missing, '표본 기사가 예측 표에 없다'
    val['year'] = val.ym.str[:4]
    val['judge4'] = np.where(val.rel.eq('Y'), val.dir, 'X')
    rng = np.random.default_rng(SEED)
    groups = [(p, val[val.year.between(a, b)]) for p, (a, b) in PERIODS.items()] + [(y, g) for y, g in val.groupby('year')]
    rows = []
    for model in ('tfidf', 'ax', 'rule'):
        for name, g in groups:
            y_rel = g.rel.eq('Y').to_numpy().astype(int)
            p_rel = (g[f'{model}_prob_rel'] >= .5).to_numpy().astype(int) if model != 'rule' else g.rule_relevant.to_numpy().astype(int)
            rel_y = g.rel.eq('Y').to_numpy()
            y_dir = g.dir.to_numpy(str)[rel_y]
            if model == 'rule':   # 규칙은 관련성 판정과 관계없이 방향을 낸다 (55번과 같다)
                p_dir = g.rule_direction.map({'상승': 'U', '하락': 'D'}).fillna('N').to_numpy(str)[rel_y]
            else:
                p_dir = g[f'{model}_dir'].to_numpy(str)[rel_y]
            y4, p4 = g.judge4.to_numpy(str), g[f'{model}_label'].to_numpy(str)
            row = dict(model=model, period=name, n=len(g), n_rel_judge=int(y_rel.sum()), n_rel_pred=int(p_rel.sum()),
                       rel_agreement=accuracy_score(y_rel, p_rel), rel_precision=precision_score(y_rel, p_rel, zero_division=0),
                       rel_recall=recall_score(y_rel, p_rel, zero_division=0), rel_f1=f1_score(y_rel, p_rel, zero_division=0),
                       n_U=int((y_dir == 'U').sum()), n_D=int((y_dir == 'D').sum()), n_N=int((y_dir == 'N').sum()),
                       dir_agreement=accuracy_score(y_dir, p_dir),
                       dir_macro_f1=f1_score(y_dir, p_dir, labels=['U', 'D', 'N'], average='macro', zero_division=0),
                       four_agreement=accuracy_score(y4, p4), four_kappa=cohen_kappa_score(y4, p4),
                       pred_D=int((p4 == 'D').sum()), pred_U=int((p4 == 'U').sum()),
                       recall_D=((p4 == 'D') & (y4 == 'D')).sum()/max((y4 == 'D').sum(), 1),
                       precision_D=((p4 == 'D') & (y4 == 'D')).sum()/max((p4 == 'D').sum(), 1),
                       recall_U=((p4 == 'U') & (y4 == 'U')).sum()/max((y4 == 'U').sum(), 1),
                       precision_U=((p4 == 'U') & (y4 == 'U')).sum()/max((p4 == 'U').sum(), 1),
                       tone_judge=tone(y4[y4 != 'X']), tone_pred=tone(p4[p4 != 'X']))
            if name in PERIODS:
                draws = rng.integers(0, len(g), (2000, len(g)))
                f1s = [f1_score(y_rel[i], p_rel[i], zero_division=0) for i in draws]
                accs = [accuracy_score(y_rel[i], p_rel[i]) for i in draws]
                kap = [cohen_kappa_score(y4[i], p4[i]) for i in draws]
                dd = rng.integers(0, len(y_dir), (2000, len(y_dir)))
                mf1 = [f1_score(y_dir[i], p_dir[i], labels=['U', 'D', 'N'], average='macro', zero_division=0) for i in dd]
                row.update(rel_agreement_lo=np.percentile(accs, 2.5), rel_agreement_hi=np.percentile(accs, 97.5),
                           rel_f1_lo=np.percentile(f1s, 2.5), rel_f1_hi=np.percentile(f1s, 97.5),
                           dir_macro_f1_lo=np.percentile(mf1, 2.5), dir_macro_f1_hi=np.percentile(mf1, 97.5),
                           four_kappa_lo=np.nanpercentile(kap, 2.5), four_kappa_hi=np.nanpercentile(kap, 97.5))
            rows.append(row)
    pv = pd.DataFrame(rows)
    pv.insert(2, 'reference', 'LLM 판정(sonnet) — 사람 라벨 아님')
    pv.to_csv(OUT/'past_validation.csv', index=False)
    shares = []
    for who, col in [('judge', 'judge4'), ('tfidf', 'tfidf_label'), ('ax', 'ax_label'), ('rule', 'rule_label')]:
        for name, g in groups:
            c = g[col].value_counts()
            shares.append(dict(source=who, period=name, n=len(g), **{k: int(c.get(k, 0)) for k in 'XUDN'}))
    pd.DataFrame(shares).to_csv(OUT/'past_validation_shares.csv', index=False)
    pd.set_option('display.width', 280, 'display.max_columns', 50, 'display.max_rows', 300)
    print(pv.drop(columns='reference').round(3).to_string(index=False))
    print(pd.DataFrame(shares).to_string(index=False))


if __name__ == '__main__':
    main()
