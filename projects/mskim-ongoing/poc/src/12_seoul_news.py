"""서울 아파트 뉴스 탐색. 프로젝트 루트에서 poc/.venv/bin/python -I poc/src/12_seoul_news.py 로 실행."""
import html
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from kiwipiepy import Kiwi
from sklearn.decomposition import LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from scipy.optimize import linear_sum_assignment

POC = Path(__file__).resolve().parents[1]
RAW = POC / 'data/raw/news'
OUT = POC / 'out/seoul_news'
DISTRICTS = '강남구 강동구 강북구 강서구 관악구 광진구 구로구 금천구 노원구 도봉구 동대문구 동작구 마포구 서대문구 서초구 성동구 성북구 송파구 양천구 영등포구 용산구 은평구 종로구 중구 중랑구'.split()
GU = re.compile(r'(?<![가-힣])(' + '|'.join(DISTRICTS) + r')(?!청장|의회)')
SEOUL = re.compile(r'서울(?!경제|신문|은행|대병원|대학|보증|역에서)')
HOUSING = re.compile(r'아파트|주택시장|주택 시장|주택가격|주택 가격|주택 매매|집값|전셋값|전세가율|재건축|재개발')
PROMO = re.compile(r'견본주택.{0,12}(개관|오픈)|모델하우스.{0,10}(개관|오픈)|선착순.{0,10}(분양|계약)|분양\s*문의')
MARKET = re.compile(r'집값|전셋값|매매|실거래|신고가|거래량|전월세|전세|월세|공급|분양|청약|재건축|재개발|주택\s*(?:시장|가격)|아파트\s*(?:값|가격)|주택담보|대출규제|대출 규제|낙찰가')
OFF_TOPIC = re.compile(r'화재|소방|흉기|살인|투신|추락사|경비원|성추행|층간소음')
PRICE = r'(?:아파트\s*(?:매매\s*)?(?:가격|값)|매매\s*(?:가격|가)|집값|주택\s*(?:매매\s*)?가격)'
UP = r'상승|급등|폭등|반등|오름세|올랐|올라|뛰었|뛰어|치솟|강세'
DOWN = r'하락|급락|폭락|내림세|내렸|떨어|약세'
FLAT = r'보합|제자리|변동\s*없'
# 가격과 방향 사이에 다른 지표가 나오면 그 지표의 방향을 가격에 귀속시키지 않는다.
GAP = r'(?:(?!전세|전셋|월세|거래량|거래건수|금리|분양가|대출|매물|상승률|하락률|상승폭|하락폭|수도권|지방|부산|경기)[^.,!?…。\n]){0,16}?'
DIRECTIONS = {key: re.compile(PRICE + GAP + '(?:' + expr + ')') for key, expr in [('상승', UP), ('하락', DOWN), ('보합', FLAT)]}
OUTLOOK = re.compile(r'전망|예측|예상|내다봤|것으로\s*보|것으로\s*관측')
OTHER_REGION = re.compile(r'경기도?|인천|송도|부산|대구|대전|광주|울산|제주|김포|동탄|세종|지방|전국|수도권')
STOP = set('기자 사진 뉴스 제공 이번 지난 올해 지난해 내년 최근 관련 대한 통해 위해 경우 때문 이후 이상 이하 정도 가운데 이날 현재 한편 예정 진행 기준 대비 서울 아파트 부동산 한국 시장 모습 자료 오전 오후 지난달 조사 발표 지역'.split())


def clean(text):
    return ' '.join(re.sub(r'<[^>]+>', ' ', html.unescape(text or '')).split())


def extract(row):
    title = clean(row['title'])
    lead = clean(row['lead'])
    # 일부 발췌문은 사진 설명이나 기자명으로 시작한다. 신문 이름 자체는 지역 근거에서 제외한다.
    text = re.sub(r'서울경제|서울신문|서울\s*=\s*[^ ]+|서울=|서울뉴스통신', ' ', title + '. ' + lead)
    if PROMO.search(text) or not HOUSING.search(text) or not MARKET.search(text):
        return None
    if OFF_TOPIC.search(title) and not re.search(PRICE, title):
        return None
    names = set(GU.findall(text))
    # 다른 광역시와 구 이름이 같은 두 경우에는 '서울 ...구'의 인접 근거를 요구한다.
    for name in ['중구', '강서구']:
        if name in names and not re.search(r'서울(?:특별시|시)?\s*' + name, text):
            names.remove(name)
    if not SEOUL.search(text) and not names:
        return None
    signals = set()
    for clause in re.split(r'[.!?…\n]|반면|하지만', text):
        for key, pattern in DIRECTIONS.items():
            for match in pattern.finditer(clause):
                prefix = clause[:match.start()]
                places = [(g.start(), True) for g in SEOUL.finditer(prefix)]
                places.extend((g.start(), True) for g in GU.finditer(prefix) if g.group(1) in names)
                places.extend((g.start(), False) for g in OTHER_REGION.finditer(prefix))
                if places and max(places)[1]:
                    signals.add(key)
    tone = next(iter(signals)) if len(signals) == 1 else ('혼재' if signals else '판단유보')
    return dict(id=row['id'], date=row['date'], ym=row['date'][:4]+'-'+row['date'][4:6],
                provider=row['provider'], title=title, text=text, districts='|'.join(sorted(names)),
                tone=tone, outlook=bool(OUTLOOK.search(text)))


def load_articles():
    data, seen_ids, seen_titles, counts = [], set(), set(), []
    for path in sorted(RAW.glob('news_*.jsonl')):
        month = path.stem[-6:]
        if month < '201401':
            continue
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        n_unique = 0
        for row in rows:
            assert row['date'].startswith(month) and row['id'] and row['title'], path
            title_key = (month, re.sub(r'[^0-9a-z가-힣]', '', clean(row['title']).lower()))
            if row['id'] in seen_ids or title_key in seen_titles:
                continue
            seen_ids.add(row['id'])
            seen_titles.add(title_key)
            n_unique += 1
            article = extract(row)
            if article:
                data.append(article)
        counts.append(dict(ym=month[:4]+'-'+month[4:], n_raw=len(rows), n_unique=n_unique,
                           sampled_days=len({r['date'] for r in rows})))
    return pd.DataFrame(data), pd.DataFrame(counts)


def fit_topics(d):
    kiwi = Kiwi(num_workers=2)
    tokens = [' '.join(t.form for t in doc if t.tag in ('NNG', 'NNP') and len(t.form)>1 and t.form not in STOP)
              for doc in kiwi.tokenize(d.text.tolist())]
    train = (d.ym <= '2019-12').to_numpy()
    tokens = np.asarray(tokens)
    early = (d.ym < '2019-01').to_numpy()
    valid = train & ~early
    vec = CountVectorizer(min_df=5, max_df=0.65, token_pattern=r'\S+')
    early_x = vec.fit_transform(tokens[early])
    valid_x = vec.transform(tokens[valid])
    valid_x = valid_x[np.asarray(valid_x.sum(axis=1)).ravel() > 0]
    scores = []
    for k in (4, 6, 8):
        models = [LatentDirichletAllocation(n_components=k, max_iter=12, random_state=seed).fit(early_x)
                  for seed in (42, 123)]
        similarity = cosine_similarity(models[0].components_, models[1].components_)
        row, col = linear_sum_assignment(-similarity)
        scores.append(dict(k=k, perplexity=np.mean([model.perplexity(valid_x) for model in models]),
                           stability=similarity[row,col].mean()))
    choices = pd.DataFrame(scores)
    k = int(choices.loc[choices.perplexity.idxmin(),'k'])
    choices['selected'] = choices.k.eq(k)
    choices.to_csv(OUT/'topic_selection.csv',index=False)
    vec.fit(np.asarray(tokens)[train])
    x = vec.transform(tokens)
    usable = np.asarray(x.sum(axis=1)).ravel() > 0
    lda = LatentDirichletAllocation(n_components=k, learning_method='batch', max_iter=15, random_state=42)
    lda.fit(x[train & usable])
    weights = lda.transform(x)
    weights[~usable] = np.nan
    words = vec.get_feature_names_out()
    topics = []
    for i, component in enumerate(lda.components_):
        key = f'topic_{i+1}'
        d[key] = weights[:, i]
        # 높은 토픽 확률과 제목의 대표 단어 겹침을 함께 확인한다.
        candidates = d.loc[train].nlargest(30,key)
        top_words = words[component.argsort()[-10:]]
        overlap = candidates.title.map(lambda title: sum(word in title for word in top_words))
        rep = candidates.loc[overlap.idxmax()]
        topics.append(dict(topic=key, terms=' · '.join(words[component.argsort()[-10:][::-1]]),
                           example_title=rep.title, example_id=rep.id, example_date=rep.date))
    return pd.DataFrame(topics)


def aggregate(frame, keys):
    values = frame.assign(up=frame.tone.eq('상승'), down=frame.tone.eq('하락'),
                          flat=frame.tone.eq('보합'), mixed=frame.tone.eq('혼재'),
                          unknown=frame.tone.eq('판단유보'))
    grouped = values.groupby(keys)
    out = grouped[['up','down','flat','mixed','unknown','outlook']].sum()
    out['n'] = grouped.size()
    scored = out.up + out.down + out.flat
    out['tone_index'] = (out.up-out.down) / scored.replace(0,np.nan)
    out['tone_coverage'] = scored/out.n
    future = values[values.outlook].groupby(keys)[['up','down','flat']].sum()
    out['outlook_tone_index'] = (future.up-future.down) / future.sum(axis=1).replace(0,np.nan)
    return out.join(grouped[[k for k in frame if k.startswith('topic_')]].mean())


def plot_months(monthly):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = ['AppleGothic', 'DejaVu Sans']
    dates = pd.to_datetime(monthly.index)
    fig, axes = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True, layout='constrained')
    axes[0].plot(dates, monthly.n, color='#426579', label='서울 주택시장 후보 기사')
    axes[0].plot(dates, monthly.up+monthly.down+monthly.flat, color='#b3632d', label='가격 방향 판정 가능')
    axes[0].set_ylabel('월별 건수')
    axes[0].legend(frameon=False, ncol=2)
    axes[1].plot(dates, monthly.up, color='#b3632d', label='상승 표현')
    axes[1].plot(dates, monthly.down, color='#297a80', label='하락 표현')
    axes[1].set_ylabel('월별 건수')
    axes[1].legend(frameon=False, ncol=2)
    for ax in axes:
        ax.set_ylim(bottom=0)
        ax.grid(axis='y', alpha=.2)
        ax.spines[['top','right']].set_visible(False)
    fig.suptitle('서울 주택시장 뉴스 표본과 매매가격 방향 표현')
    fig.savefig(OUT/'monthly.png',dpi=160)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    docs, quality = load_articles()
    topics = fit_topics(docs)
    city = aggregate(docs, 'ym')
    monthly = quality.set_index('ym').join(city)
    docs.drop(columns='text').to_parquet(OUT/'articles.parquet',index=False)
    review = docs.sample(min(300,len(docs)), random_state=42)[['id','date','provider','title','text']].copy()
    for column in ['검수자1_서울관련성','검수자1_가격방향','검수자2_서울관련성','검수자2_가격방향']:
        review[column] = ''
    if not (OUT/'review_sample.csv').exists():
        review.to_csv(OUT/'review_sample.csv',index=False,encoding='utf-8-sig')
    monthly.to_csv(OUT/'monthly.csv')
    plot_months(monthly)
    topics.to_csv(OUT/'topics.csv',index=False)
    local = docs[docs.districts.ne('')].assign(gu=lambda d:d.districts.str.split('|',regex=False)).explode('gu')
    index = pd.MultiIndex.from_product([monthly.index,DISTRICTS],names=['ym','gu'])
    panel = aggregate(local,['ym','gu']).reindex(index)
    panel['n'] = panel.n.fillna(0).astype(int)
    panel['use_city'] = panel.n.lt(10)
    for key in ['tone_index','outlook_tone_index'] + topics.topic.tolist():
        city_value = panel.index.get_level_values('ym').map(city[key])
        panel[key+'_feature'] = panel[key].where(~panel.use_city,city_value)
    panel.to_csv(OUT/'district_monthly.csv')
    print(monthly[['n_raw','n_unique','n','up','down','flat','mixed','unknown']].sum().to_string())
    print(monthly.tail(5)[['n','up','down','flat','tone_index','tone_coverage']].round(3))
    print(topics.to_string(index=False))
    print('district months',len(panel),'local >=10',int((~panel.use_city).sum()))


if __name__ == '__main__':
    main()
