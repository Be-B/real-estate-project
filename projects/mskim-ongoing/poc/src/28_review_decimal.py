"""고정된 v1 기사에서 숫자 사이 마침표가 월별 서울 가격 논조에 미치는 영향을 재현한다.

실행: poc/.venv/bin/python -B poc/src/28_review_decimal.py
split_only는 문장 경계에서만 숫자 사이 마침표를 보존하고 방향 패턴에는 원문을 넘긴다.
mask_through_direction은 같은 마침표를 방향 패턴에도 한 글자 비구두점으로 넘긴다.
두 비교 모두 기존 v1 기사 선택, 지역·가격·방향 규칙 및 지수 산식을 사용한다.
"""
import json
import re
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd


v1 = import_module('12_seoul_news')
OUT = Path(__file__).resolve().parents[1] / 'out/news_decimal_review'
DECIMAL = re.compile(r'(?<=\d)\.(?=\d)')
V1_SPLIT = re.compile(r'[.!?…\n]|반면|하지만')
DECIMAL_SPLIT = re.compile(r'(?<!\d)\.|\.(?!\d)|[!?…\n]|반면|하지만')
MASK = '\ue000'  # One character, so match offsets point into the original text.
VARIANTS = ('split_only', 'mask_through_direction')
COUNTS = ['up', 'down', 'flat', 'mixed', 'unknown']


def classify(text, districts, variant):
    splitter = V1_SPLIT if variant == 'v1' else DECIMAL_SPLIT
    names = set(districts.split('|'))
    evidence = []
    for number, clause in enumerate(splitter.split(text), 1):
        searchable = DECIMAL.sub(MASK, clause) if variant == 'mask_through_direction' else clause
        for direction, pattern in v1.DIRECTIONS.items():
            for hit in pattern.finditer(searchable):
                prefix = clause[:hit.start()]
                places = [(m.start(), True, m.group()) for m in v1.SEOUL.finditer(prefix)]
                places.extend((m.start(), True, m.group()) for m in v1.GU.finditer(prefix) if m.group(1) in names)
                places.extend((m.start(), False, m.group()) for m in v1.OTHER_REGION.finditer(prefix))
                if places:
                    _, in_seoul, place = max(places)
                    if in_seoul:
                        evidence.append(dict(clause_number=number, clause=clause.strip(), direction=direction,
                                             place=place, matched_text=clause[hit.start():hit.end()],
                                             v1_fragments=json.dumps(V1_SPLIT.split(clause.strip()), ensure_ascii=False)))
    signals = {entry['direction'] for entry in evidence}
    tone = next(iter(signals)) if len(signals) == 1 else ('혼재' if signals else '판단유보')
    return tone, evidence


def article_comparison(docs):
    assert not docs.text.str.contains(MASK, regex=False).any()
    labels, evidence = [], []
    for row in docs.itertuples():
        all_hits = {}
        article = dict(id=row.id, date=row.date, ym=row.ym, provider=row.provider, title=row.title)
        for variant in ('v1', *VARIANTS):
            article[variant], all_hits[variant] = classify(row.text, row.districts, variant)
        assert article['v1'] == row.tone, row.id
        if any(article[variant] != row.tone for variant in VARIANTS):
            assert DECIMAL.search(row.text), row.id
            for variant, hits in all_hits.items():
                evidence.extend(dict(id=row.id, variant=variant, **hit) for hit in hits)
        labels.append(article)
    return pd.DataFrame(labels), pd.DataFrame(evidence)


def month_totals(docs, tone):
    agg = v1.aggregate(docs.assign(tone=tone), 'ym')
    out = agg[COUNTS + ['tone_index', 'tone_coverage']].copy()
    out['numerator'] = out.up - out.down
    out['scored_n'] = out.up + out.down + out.flat
    out['sign'] = np.sign(out.tone_index).map({1: '양', 0: '영', -1: '음'}).fillna('결측')
    return out


def main():
    docs, quality = v1.load_articles()
    assert docs.id.is_unique
    frozen = pd.read_parquet(v1.OUT / 'articles.parquet').set_index('id').sort_index()
    pd.testing.assert_frame_equal(docs.set_index('id')[['ym', 'districts', 'tone', 'outlook']].sort_index(),
                                  frozen[['ym', 'districts', 'tone', 'outlook']])
    labels, evidence = article_comparison(docs)
    baseline = month_totals(docs, labels.v1)
    saved = pd.read_csv(v1.OUT / 'monthly.csv').set_index('ym')
    counts = quality.set_index('ym').join(docs.groupby('ym').size().rename('n'))
    pd.testing.assert_frame_equal(counts, saved[counts.columns], check_dtype=False)
    saved_cols = COUNTS + ['tone_index', 'tone_coverage']
    pd.testing.assert_frame_equal(baseline[saved_cols], saved[saved_cols], check_dtype=False)

    transitions, months = [], []
    for variant in VARIANTS:
        changed = labels[variant].ne(labels.v1)
        flows = labels.groupby(['v1', variant]).size().rename('articles').reset_index()
        transitions.append(flows.rename(columns={variant: 'comparison_label'}).assign(variant=variant))
        panel = counts.rename(columns={'n': 'n_candidates'}).assign(
            changed_articles=changed.groupby(labels.ym).sum()).join(baseline.add_prefix('v1_'))
        panel = panel.join(month_totals(docs, labels[variant]).add_prefix('comparison_'))
        panel['index_delta'] = panel.comparison_tone_index - panel.v1_tone_index
        panel['index_changed'] = ~np.isclose(panel.v1_tone_index, panel.comparison_tone_index, equal_nan=True)
        panel['sign_state_changed'] = panel.v1_sign.ne(panel.comparison_sign)
        panel['strict_sign_flip'] = panel.v1_tone_index.mul(panel.comparison_tone_index).lt(0)
        months.append(panel.reset_index().assign(variant=variant))

    OUT.mkdir(parents=True, exist_ok=True)
    pd.concat(transitions, ignore_index=True).to_csv(OUT / 'label_transitions.csv', index=False)
    pd.concat(months, ignore_index=True).to_csv(OUT / 'monthly.csv', index=False)
    changed_any = labels[list(VARIANTS)].ne(labels.v1, axis=0).any(axis=1)
    labels.loc[changed_any].to_csv(OUT / 'changed_articles.csv', index=False)
    evidence.to_csv(OUT / 'evidence.csv', index=False)


if __name__ == '__main__':
    main()
