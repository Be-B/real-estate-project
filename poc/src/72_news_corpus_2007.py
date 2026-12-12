"""뉴스 분석을 2007-01 이후로 넓히기 위한 기사 표: 2007-01~2013-12 구간을 기존과 같은 규칙으로 만들어 2014년 이후 표에 붙인다.

기존 표(poc/data/datasets/news_price/articles.parquet, article_clean, article_prefilter)는 2014-01부터다
(19번·12번이 201401 이전 파일을 건너뛴다). 원자료 poc/data/raw/news/news_YYYYMM.jsonl 은 2007-01부터 있다. 새로 수집하지 않는다.
기존 파일은 고치지 않고 새 폴더에만 쓴다.

같은 규칙:
  기사 표   19번 articles(): id 또는 (같은 달, 정규화 제목)이 겹치면 먼저 나온 기사만 남긴다. 제목·발췌문은 12번 clean().
  규칙 라벨 12번 extract(): 후보(rule_relevant), 방향(rule_direction), 전망 표현(rule_outlook). 월 지수는 12번 aggregate()와 같은
            (상승 − 하락)/(상승 + 하락 + 보합), 분모 0이면 결측.
  정제      50번 clean_title()·clean_excerpt(). 코너 말머리·출처 이름 목록은 2007~2026 전체 기사로 다시 센다.
            2014년 이후 기사는 기존 clean.parquet 값을 그대로 쓴다(2020 분석 재현을 지키기 위해). 다시 정제했을 때 달라지는 건수는 기록만 한다.
  거르기    52번 dedup()·rule()을 2007~2026 전체에 날짜순으로 한 번 돌린다. 2014-01 초의 기사는 2013-12 기사와 30일 중복일 수 있어
            기존 값과 달라질 수 있다. 2020-01 이후가 기존 prefilter.parquet 과 완전히 같은지 검사하고, 다르면 멈춘다.
재현 검사: 같은 함수로 2014년 이후를 다시 만들어 기존 articles.parquet(id·제목·발췌문·규칙 라벨)과 seoul_news/monthly.csv(tone_index)와 대조한다.

실행: poc/.venv/bin/python -I poc/src/72_news_corpus_2007.py
결과: poc/data/datasets/lag2007/articles.parquet (id, date, ym, provider, title, excerpt, rule_relevant, rule_direction, rule_outlook),
      clean.parquet (id, title_clean, excerpt_clean), prefilter.parquet (id, ym, dup30, dup_of, rule, keep)  — 기사 글이 있어 git에 올리지 않는다
      poc/out/lag2007/corpus_by_year.csv, corpus_by_month.csv, corpus_checks.csv, rule_monthly.csv
"""
import json
import re
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
news12 = import_module('12_seoul_news')
c50 = import_module('50_clean_article_text')
p52 = import_module('52_prefilter')
DATA = ROOT/'data/datasets/lag2007'
OUT = ROOT/'out/lag2007'
OLD = ROOT/'data/datasets/news_price/articles.parquet'
SPLIT = '2014-01'


def articles(first='200701'):
    """19번 articles()와 같은 중복 제거 + 12번 extract()의 규칙 라벨. 시작 파일만 다르다."""
    seen_ids, seen_titles, records = set(), set(), []
    for file in sorted(news12.RAW.glob('news_*.jsonl')):
        if file.stem[-6:] < first:
            continue
        for line in file.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            title = news12.clean(row['title'])
            ym = row['date'][:4] + '-' + row['date'][4:6]
            title_key = ym, re.sub(r'[^0-9a-z가-힣]', '', title.lower())
            if row['id'] in seen_ids or title_key in seen_titles:
                continue
            seen_ids.add(row['id'])
            seen_titles.add(title_key)
            found = news12.extract(row)
            records.append(dict(id=row['id'], date=row['date'], ym=ym, provider=row['provider'], title=title,
                                excerpt=news12.clean(row['lead']), rule_relevant=found is not None,
                                rule_direction=found['tone'] if found else None,
                                rule_outlook=found['outlook'] if found else None))
    return pd.DataFrame(records)


def rule_monthly(a):
    """12번 aggregate()의 도시 월 지수와 같은 식."""
    cand = a[a.rule_relevant]
    g = pd.DataFrame({'up': cand.rule_direction.eq('상승'), 'down': cand.rule_direction.eq('하락'),
                      'flat': cand.rule_direction.eq('보합')}).groupby(cand.ym).sum()
    g['n'] = cand.groupby('ym').size()
    scored = g.up + g.down + g.flat
    g['tone_index'] = (g.up - g.down)/scored.replace(0, np.nan)
    g['rule_n_directional'] = scored
    return g


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    checks = []
    full = articles()
    assert full.id.is_unique
    old = pd.read_parquet(OLD)

    # --- 재현 검사 1: 2014년 이후가 기존 기사 표와 같은가
    new14 = full[full.ym >= SPLIT].reset_index(drop=True)
    same_ids = new14.id.tolist() == old.id.tolist()
    m = new14.merge(old, on='id', suffixes=('', '_old'))
    checks.append(dict(check='articles_2014plus_same_ids_and_order', value=same_ids, n=len(new14), ref_n=len(old)))
    for col in ('title', 'excerpt', 'ym', 'provider'):
        checks.append(dict(check=f'articles_2014plus_{col}_equal', value=bool((m[col] == m[col + '_old']).all()), n=len(m)))
    checks.append(dict(check='articles_2014plus_rule_relevant_equal', value=bool((m.rule_relevant == m.rule_relevant_old).all()), n=len(m)))
    d_new, d_old = m.rule_direction.fillna(''), m.rule_direction_old.fillna('')
    checks.append(dict(check='articles_2014plus_rule_direction_equal', value=bool((d_new == d_old).all()), n=len(m),
                       note=f'다른 건수 {int((d_new != d_old).sum())}'))
    assert same_ids and (d_new == d_old).all() and (m.rule_relevant == m.rule_relevant_old).all(), '2014년 이후 기사 표가 재현되지 않는다'

    # --- 재현 검사 2: 규칙 월 지수
    rm = rule_monthly(full)
    months = pd.period_range('2007-01', '2026-11', freq='M').astype(str)
    rm = rm.reindex(months)
    rm[['up', 'down', 'flat', 'n', 'rule_n_directional']] = rm[['up', 'down', 'flat', 'n', 'rule_n_directional']].fillna(0).astype(int)
    rm.index.name = 'ym'
    ref = pd.read_csv(ROOT/'out/seoul_news/monthly.csv', index_col='ym')
    both = rm.loc[ref.index]
    same_na = bool((both.tone_index.isna() == ref.tone_index.isna()).all())
    mad = float((both.tone_index - ref.tone_index).abs().max())
    checks.append(dict(check='rule_tone_index_2014plus_vs_seoul_news_monthly', value=same_na and mad < 1e-12, n=len(ref),
                       note=f'최대 절대차 {mad:.2e}, 결측 달 일치 {same_na}'))
    assert same_na and mad < 1e-12
    rm.to_csv(OUT/'rule_monthly.csv')

    # --- 정제(50번): 코너·출처 목록은 전체 기사로 센다. 2014년 이후는 기존 값을 쓴다.
    corners, sources = c50.corner_tags(full), c50.credit_sources(full)
    rows = []
    for r in full.itertuples():
        t, e = c50.clean_title(r.title, corners), c50.clean_excerpt(r.excerpt, sources)
        assert c50.deleted_only(r.title, t.text) and c50.deleted_only(r.excerpt, e.text), f'삭제 이외의 변경: {r.id}'
        assert t.text, f'제목이 비었다: {r.id}'
        rows.append((r.id, t.text, e.text))
    clean_new = pd.DataFrame(rows, columns=['id', 'title_clean', 'excerpt_clean'])
    clean_old = pd.read_parquet(ROOT/'data/datasets/article_clean/clean.parquet', columns=['id', 'title_clean', 'excerpt_clean'])
    cmp_ = clean_new.merge(clean_old, on='id', suffixes=('', '_old'))
    assert len(cmp_) == len(clean_old)
    dt, de = int((cmp_.title_clean != cmp_.title_clean_old).sum()), int((cmp_.excerpt_clean != cmp_.excerpt_clean_old).sum())
    checks.append(dict(check='clean_2014plus_recleaned_with_full_corpus_lists', value=dt + de == 0, n=len(cmp_),
                       note=f'제목 {dt}건, 발췌문 {de}건이 달라진다(전체 기사로 코너·출처 목록을 다시 세어서). 2014년 이후는 기존 값을 쓴다'))
    is_old = full.ym.lt(SPLIT).to_numpy()
    clean = pd.concat([clean_new[is_old], clean_old.set_index('id').loc[full.id[~is_old]].reset_index()], ignore_index=True)
    assert clean.id.tolist() == full.id.tolist()

    # --- 거르기(52번): 전체를 날짜순으로 한 번
    news = full[['id', 'date', 'ym', 'provider', 'title']].merge(clean, on='id', validate='one_to_one')
    news['day'] = pd.to_datetime(news.date.str[:8], format='%Y%m%d')
    news['tk'], news['ek'] = news.title_clean.map(p52.norm), news.excerpt_clean.map(p52.norm)
    news = news.sort_values(['day', 'id'], kind='stable').reset_index(drop=True)
    news['dup_of'] = p52.dedup(news)
    news['dup30'] = news.dup_of.notna()
    news['rule'] = news.title.fillna('').map(p52.rule)
    news['keep'] = ~news.dup30 & news.rule.eq('')
    pre_old = pd.read_parquet(ROOT/'data/datasets/article_prefilter/prefilter.parquet')
    c = news.merge(pre_old, on='id', suffixes=('', '_old'))
    assert len(c) == len(pre_old)
    diff = c[(c.keep != c.keep_old) | (c.dup30 != c.dup30_old) | (c.rule != c.rule_old)]
    after2020 = diff[diff.ym >= '2020-01']
    checks.append(dict(check='prefilter_2020plus_identical', value=len(after2020) == 0, n=int((c.ym >= '2020-01').sum()),
                       note=f'2020-01 이후 다른 건수 {len(after2020)}'))
    checks.append(dict(check='prefilter_2014_2019_identical', value=len(diff) == 0, n=int((c.ym < '2020-01').sum()),
                       note=f'2014~2019 다른 건수 {len(diff)} (달: {sorted(diff.ym.unique().tolist())}). 2013-12 기사와의 30일 중복이 새로 잡힌 것'))
    assert len(after2020) == 0, '2020년 이후 거르기 결과가 기존과 다르다'

    full.to_parquet(DATA/'articles.parquet', index=False)
    clean.to_parquet(DATA/'clean.parquet', index=False)
    news[['id', 'ym', 'dup30', 'dup_of', 'rule', 'keep']].to_parquet(DATA/'prefilter.parquet', index=False)

    # --- 건수 표
    raw_counts = {}
    for file in sorted(news12.RAW.glob('news_*.jsonl')):
        s = file.stem[-6:]
        raw_counts[s[:4] + '-' + s[4:]] = sum(1 for line in file.read_text().splitlines() if line.strip())
    news['stage'] = news.rule.where(~news.dup30, 'dup30').replace('', 'keep')
    by_month = pd.DataFrame({'n_raw': pd.Series(raw_counts)}).reindex(months)
    by_month['n_unique'] = news.groupby('ym').size()
    by_month['n_keep'] = news.groupby('ym').keep.sum()
    by_month = by_month.join(pd.crosstab(news.ym, news.stage).drop(columns='keep'))
    by_month['rule_candidates'] = full.groupby('ym').rule_relevant.sum()
    by_month.index.name = 'ym'
    by_month.to_csv(OUT/'corpus_by_month.csv')
    by_year = by_month.groupby(by_month.index.str[:4]).sum()
    by_year.insert(0, 'months', by_month.groupby(by_month.index.str[:4]).size())
    by_year['keep_min_month'] = by_month.n_keep.groupby(by_month.index.str[:4]).min()
    by_year.index.name = 'year'
    by_year.to_csv(OUT/'corpus_by_year.csv')
    checks.append(dict(check='months_2007_01_to_2026_11_all_present', value=bool(by_month.n_keep.notna().all() and (by_month.n_raw > 0).all()),
                       n=len(by_month)))
    pd.DataFrame(checks).to_csv(OUT/'corpus_checks.csv', index=False)
    pd.set_option('display.width', 250, 'display.max_columns', 40)
    print(pd.DataFrame(checks).to_string(index=False))
    print(by_year.to_string())
    print(f'전체 {len(full)}건 | 2007~2013 {int(is_old.sum())}건 | keep {int(news.keep.sum())}건 | 2007~2019 keep {int(news.keep[news.ym < "2020-01"].sum())}건')
    print(f'규칙 지수 결측 달(2007-01~2026-11): {rm.index[rm.tone_index.isna()].tolist()}')


if __name__ == '__main__':
    main()
