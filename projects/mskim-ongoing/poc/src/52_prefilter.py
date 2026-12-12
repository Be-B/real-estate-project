"""분류기 앞에 두는 1단계 거르기: 30일 중복 제거와 제목 규칙 필터.

한국은행 방법을 이렇게 옮겼다.
- 30일 중복 제거는 원조 NSI(서범석 외 2022)를 따른다. 새 기사의 원문이 직전 30일 안에 이미 나왔으면 뺀다.
  우리 원문은 제목과 발췌문(약 200자)뿐이라, 다음 둘 중 하나면 같은 기사로 본다.
    (1) 정제한 제목이 같다 (19번은 같은 달 안에서만 지웠으므로 달이 바뀌는 경계의 중복이 남아 있다)
    (2) 정제한 발췌문 전체가 같고 제목도 비슷하다 (글자 2-gram 자카드 0.3 이상)
  (2)에서 제목 조건을 두는 까닭: 'AI 프리즘'처럼 발췌문 전체가 연재 머리말로 채워진 서로 다른 기사가 있다.
  확실하지 않으면 지우지 않는다(50번과 같은 원칙). 먼저 나온 기사(날짜, 같으면 id 순)를 남긴다.
- 제목 규칙 필터는 한국은행 방법에 없는, 우리가 더한 단계다. 신NSI <Box 1>의 '제외' 기준 가운데
  제목만 보고도 판정이 확실한 유형만 규칙으로 뺀다. 나머지는 분류기(46·47번)에 맡긴다.
    showroom : 제목에 견본주택·모델하우스·홍보관 (분양 홍보)
    overseas : 제목에 외국 지명이 있고 국내를 가리키는 말이 없다 (국내와 연관이 약한 해외 기사)
    promo_tag: 분양 홍보 코너 말머리 ([화제의 분양현장] 등). 분양 일정·캘린더는 공급 정보라 남긴다.
  2026년 LLM 판정으로 확인했을 때 오답이 많던 규칙(포토·영상 말머리, '분양 돌입'·'1순위 청약')은 넣지 않았다.

실행: poc/.venv/bin/python -I poc/src/52_prefilter.py [--show 10]
결과: poc/data/datasets/article_prefilter/prefilter.parquet (기사 단위: id, dup30, dup_of, rule, keep)
      poc/out/article_prefilter/summary.csv (단계별·연도별 건수), eval_2026.csv (2026년 LLM 판정과 대조)
"""
import argparse
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ARTICLES = ROOT/'data/datasets/news_price/articles.parquet'
CLEAN = ROOT/'data/datasets/article_clean/clean.parquet'        # 50번 결과
JUDGE = ROOT/'data/datasets/article_judge_2026/labels_sonnet.jsonl'   # 44번 결과
OUT_DATA = ROOT/'data/datasets/article_prefilter'
OUT_SUMMARY = ROOT/'out/article_prefilter'

WINDOW_DAYS = 30
MIN_KEY = 40            # 이보다 짧은 발췌문은 중복 판정에 쓰지 않는다
MIN_TITLE_KEY = 8
TITLE_JACCARD = 0.3

SHOWROOM = re.compile(r'견본주택|모델하우스|홍보관|그랜드\s?오픈')
FOREIGN = re.compile(r'(?:美|中(?!企|小)|日|英|獨|佛|EU|미국|중국|일본|홍콩|베트남|두바이|싱가포르|호주|캐나다|영국|독일|프랑스|'
                     r'뉴욕|런던|도쿄|베이징|상하이)(?!인|계|산|풍|발\s?리스크)')
DOMESTIC = re.compile(r'서울|강남|국내|한국|韓|수도권|우리')
PROMO_TAG = re.compile(r'^\s*[\[【<]([^\]】>]{1,20})[\]】>]')
PROMO_WORDS = re.compile(r'분양|Home&Dream|살기좋은')
PROMO_KEEP = re.compile(r'캘린더|일정')


def norm(text):
    return re.sub(r'[^0-9a-z가-힣]', '', (text or '').lower())


def bigrams(text):
    return {text[i:i+2] for i in range(len(text) - 1)}


def jaccard(a, b):
    a, b = bigrams(a), bigrams(b)
    return len(a & b) / len(a | b) if a and b else 0.0


def dedup(news):
    """먼저 나온 기사와 WINDOW_DAYS일 안에 겹치는 기사를 찾아 그 id를 돌려준다."""
    by_title, by_excerpt, dup_of = {}, {}, {}
    for r in news.itertuples():
        hit = None
        if len(r.tk) >= MIN_TITLE_KEY and r.tk in by_title and (r.day - by_title[r.tk][0]).days <= WINDOW_DAYS:
            hit = by_title[r.tk][1]
        elif len(r.ek) >= MIN_KEY and r.ek in by_excerpt:
            first_day, first_id, first_tk = by_excerpt[r.ek]
            if (r.day - first_day).days <= WINDOW_DAYS and jaccard(r.tk, first_tk) >= TITLE_JACCARD:
                hit = first_id
        if hit is not None:
            dup_of[r.id] = hit
            continue
        # 남는 기사만 기준으로 둔다. 30일이 지나면 같은 글도 새 기사로 본다.
        by_title[r.tk] = (r.day, r.id)
        by_excerpt[r.ek] = (r.day, r.id, r.tk)
    return news.id.map(dup_of)


def rule(title):
    tag = PROMO_TAG.match(title)
    if SHOWROOM.search(title):
        return 'showroom'
    if FOREIGN.search(title) and not DOMESTIC.search(title):
        return 'overseas'
    if tag and PROMO_WORDS.search(tag.group(1)) and not PROMO_KEEP.search(tag.group(1)):
        return 'promo_tag'
    return ''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--show', type=int, default=0, help='규칙·중복으로 뺀 예시를 종류마다 이만큼 보여 준다')
    args = parser.parse_args()

    news = pd.read_parquet(ARTICLES, columns=['id', 'date', 'ym', 'provider', 'title'])
    clean = pd.read_parquet(CLEAN, columns=['id', 'title_clean', 'excerpt_clean'])
    news = news.merge(clean, on='id', how='left', validate='one_to_one')
    assert news.title_clean.notna().all(), '50번을 먼저 실행한다'
    news['day'] = pd.to_datetime(news.date.str[:8], format='%Y%m%d')
    news['tk'], news['ek'] = news.title_clean.map(norm), news.excerpt_clean.map(norm)
    news = news.sort_values(['day', 'id'], kind='stable').reset_index(drop=True)

    news['dup_of'] = dedup(news)
    news['dup30'] = news.dup_of.notna()
    news['rule'] = news.title.fillna('').map(rule)
    news['keep'] = ~news.dup30 & news.rule.eq('')

    OUT_DATA.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.mkdir(parents=True, exist_ok=True)
    news[['id', 'ym', 'dup30', 'dup_of', 'rule', 'keep']].to_parquet(OUT_DATA/'prefilter.parquet', index=False)

    # 단계별·연도별 건수. 중복이면서 규칙에도 걸린 기사는 중복으로 센다.
    news['year'] = news.ym.str[:4]
    news['stage'] = news.rule.where(~news.dup30, 'dup30').replace('', 'keep')
    summary = pd.crosstab(news.year, news.stage, margins=True, margins_name='합계')
    summary.to_csv(OUT_SUMMARY/'summary.csv')
    print('[단계별 건수: 연도 × 결과]')
    print(summary.to_string())
    total = len(news)
    print(f'\n전체 {total}건 중 남김 {int(news.keep.sum())}건 ({news.keep.mean():.1%}), '
          f'뺌 {int((~news.keep).sum())}건 = 30일 중복 {int(news.dup30.sum())} + 규칙 {int((~news.dup30 & news.rule.ne("")).sum())}')

    # 2026년 LLM 판정과 대조: 뺀 기사 가운데 실제로 관련 없음(N)이던 비율과, 잘못 뺀 관련 기사(Y)
    judge = pd.read_json(JUDGE, lines=True, dtype={'id': str}).drop_duplicates('id')[['id', 'rel']]
    news['id'] = news.id.astype(str)
    labeled = news.merge(judge, on='id')
    rows = []
    for stage in ['dup30', 'showroom', 'overseas', 'promo_tag', 'keep']:
        g = labeled[labeled.stage == stage]
        rows.append(dict(stage=stage, n_2026=len(g), n_N=int((g.rel == 'N').sum()), n_Y=int((g.rel == 'Y').sum()),
                         share_N=round((g.rel == 'N').mean(), 3) if len(g) else None))
    evaluation = pd.DataFrame(rows)
    evaluation.to_csv(OUT_SUMMARY/'eval_2026.csv', index=False)
    removed = labeled[labeled.stage.isin(['showroom', 'overseas', 'promo_tag'])]
    print(f'\n[2026년 LLM 판정 {len(labeled)}건과 대조]')
    print(evaluation.to_string(index=False))
    print(f'규칙이 잡은 노이즈: 2026년 N {int((labeled.rel == "N").sum())}건 중 {int((removed.rel == "N").sum())}건 '
          f'| 잘못 뺀 Y {int((removed.rel == "Y").sum())}건 (전체 Y {int((labeled.rel == "Y").sum())}건 중)')
    print('30일 중복의 Y는 같은 내용이 한 번 더 실린 것이라 빼도 정보가 줄지 않는다(먼저 나온 기사는 남아 있다).')

    if args.show:
        first = news.set_index('id')
        for stage in ['showroom', 'overseas', 'promo_tag']:
            g = news[news.stage == stage]
            print(f'\n--- {stage} 예시 ({len(g)}건 중 {min(args.show, len(g))}건)')
            for r in g.sample(min(args.show, len(g)), random_state=7).itertuples():
                print(f'  {r.date[:8]} {r.provider} | {r.title}')
        g = news[news.dup30]
        print(f'\n--- dup30 예시 ({len(g)}건 중 {min(args.show, len(g))}건): 뒤에 나온 기사 ← 먼저 나온 기사')
        for r in g.sample(min(args.show, len(g)), random_state=7).itertuples():
            o = first.loc[str(r.dup_of)] if str(r.dup_of) in first.index else first.loc[r.dup_of]
            print(f'  {r.date[:8]} {r.provider} | {r.title_clean[:40]}\n    ← {o.date[:8]} {o.provider} | {o.title_clean[:40]}')


if __name__ == '__main__':
    main()
