"""원기사·규칙 라벨과 실거래 정답을 연결한 수업용 데이터셋을 생성한다."""
from importlib import import_module
from pathlib import Path
import json
import re
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
news = import_module('12_seoul_news')
horizons = import_module('18_news_horizons')
OUT = ROOT/'data/datasets/news_price'


def articles():
    seen_ids, seen_titles, records = set(), set(), []
    for file in sorted(news.RAW.glob('news_*.jsonl')):
        if file.stem[-6:] < '201401':
            continue
        for line in file.read_text().splitlines():
            row = json.loads(line)
            title = news.clean(row['title'])
            ym = row['date'][:4] + '-' + row['date'][4:6]
            title_key = ym, re.sub(r'[^0-9a-z가-힣]', '', title.lower())
            if row['id'] in seen_ids or title_key in seen_titles:
                continue
            seen_ids.add(row['id'])
            seen_titles.add(title_key)
            records.append(dict(id=row['id'], date=row['date'], ym=ym, provider=row['provider'],
                                title=title, excerpt=news.clean(row['lead'])))
    corpus = pd.DataFrame(records)
    labels = pd.read_parquet(news.OUT/'articles.parquet')
    corpus = corpus.merge(labels.drop(columns=['date','provider','title']), on=['id','ym'], how='left',
                          indicator='joined', validate='one_to_one')
    corpus['rule_relevant'] = corpus.pop('joined').eq('both')
    assert corpus.rule_relevant.sum() == len(labels)
    return corpus.rename(columns={'tone':'rule_direction','outlook':'rule_outlook'})


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    corpus = articles()
    corpus.to_parquet(OUT/'articles.parquet', index=False)
    city = pd.read_csv(news.OUT/'monthly.csv')
    counts = corpus.groupby('ym').agg(unique_count=('id','size'), selected=('rule_relevant','sum'))
    np.testing.assert_array_equal(counts.to_numpy(), city.set_index('ym').loc[counts.index,['n_unique','n']])
    city.to_csv(OUT/'monthly_news.csv', index=False)
    panel = horizons.origin_panel()
    targets = [f'y{h}' for h in horizons.HORIZONS]
    panel['market_input_month'] = (panel.origin-2).astype(str)
    panel['common_test'] = panel.ym.between('2019-01','2025-09') & panel[targets].notna().all(axis=1)
    for h in horizons.HORIZONS:
        panel[f'label_available_{h}m'] = (panel.origin+h+2).astype(str)
    keep = ['gu','ym','market_input_month','use_city','tone_index','price','common_test',
            *horizons.STRUCTURED,*horizons.spec.TONE,*targets,
            *[f'label_available_{h}m' for h in horizons.HORIZONS]]
    panel[keep].to_parquet(OUT/'district_month.parquet', index=False)
    previous = pd.read_csv(horizons.OUT/'predictions.csv').set_index(['ym','gu','h']).actual.sort_index()
    observed = panel.loc[panel.common_test,['ym','gu',*targets]].melt(id_vars=['ym','gu'],var_name='h',value_name='actual')
    observed['h'] = observed.h.str[1:].astype(int)
    actual = observed.set_index(['ym','gu','h']).actual.sort_index()
    assert actual.index.equals(previous.index)
    np.testing.assert_allclose(actual,previous)
    print(len(corpus), int(corpus.rule_relevant.sum()), len(panel), int(panel.common_test.sum()))


if __name__ == '__main__':
    main()
