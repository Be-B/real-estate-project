"""요약.md를 영상 ID별로 정리하고 뉴스·가격 패널과 게시월로 연결한다."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/datasets/news_price'
TOPICS = {
    'housing': r'부동산|아파트|주택|집값|전세(?!계)|월세|재건축|재개발|청약|분양|내\s*집',
    'loan': r'대출|주담대|주택담보|DSR|LTV|원리금',
    'interest': r'금리|이자율',
    'rent': r'전세(?!계)|월세|임대차',
    'supply': r'입주|착공|분양|주택\s*공급|재건축|재개발',
    'tax': r'양도세|취득세|보유세|종부세|양도소득세|재산세|종합부동산세',
}


def section(text, heading):
    match = re.search(r'^##[ \t]+'+heading+r'[ \t]*\n(.*?)(?=^##[ \t]+|\Z)', text, re.M|re.S)
    return match.group(1).strip() if match else ''


def extract(path, root):
    text = path.read_text(encoding='utf-8-sig')
    meta = json.loads((path.parent/'meta.json').read_text())
    date = meta.get('upload_date')
    date_source = 'meta' if date else 'missing'
    if not date:
        m = re.search(r'^(?:[-* ]*)\**(?:업로드(?:\s*날짜|일|\s*일자)?|게시일)\**\s*[:：]\s*\**(\d{4}-\d{2}-\d{2})',text[:2500],re.M)
        if m:
            date, date_source = m[1], 'summary_header'
    day = pd.to_datetime(date, errors='coerce')
    short = section(text, '한 줄 요약')
    assert short and meta['id'] and meta['title'], path
    result = dict(video_id=meta['id'],channel=meta.get('uploader') or path.parent.parent.name,title=meta['title'],
                  published=day,ym=day.strftime('%Y-%m') if pd.notna(day) else None,date_source=date_source,
                  url=meta.get('url'),start_seconds=meta.get('start'),end_seconds=meta.get('end'),
                  source_path=str(path.relative_to(root)),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  short_summary=short,section_summary=section(text, '섹션별 내용'),summary_markdown=text)
    return result


def annotate(df, text):
    for name, pattern in TOPICS.items():
        df[name] = text.str.contains(pattern,case=False,regex=True,na=False)
    return df


def main(root, out):
    root = root.resolve()
    files = sorted((p for p in root.rglob('*.md') if unicodedata.normalize('NFC',p.name)=='요약.md'),
                   key=lambda p:(len(p.relative_to(root).parts),str(p)))
    if not files:
        raise ValueError(f'요약.md 파일 없음: {root}')
    raw = pd.DataFrame([extract(p,root) for p in files])
    raw['used'] = ~raw.video_id.duplicated()
    out.mkdir(parents=True,exist_ok=True)
    raw[['video_id','source_path','sha256','used']].to_csv(out/'manifest.csv',index=False)
    raw[['video_id','source_path','sha256','used','summary_markdown']].to_parquet(out/'source_summaries.parquet',index=False)
    videos = raw[raw.used].drop(columns='used').copy()
    videos = annotate(videos,videos.title+' '+videos.short_summary)
    details = annotate(pd.DataFrame(index=videos.index),videos.title+' '+videos.short_summary+' '+videos.section_summary)
    for key in TOPICS:
        videos['detail_'+key] = details[key]
    videos.to_parquet(out/'videos.parquet',index=False)
    videos.drop(columns=['summary_markdown','section_summary']).to_csv(out/'videos.csv',index=False,encoding='utf-8-sig')
    dated = videos.dropna(subset=['ym'])
    grouped = dated.groupby('ym')
    monthly = grouped.agg(yt_videos=('video_id','size'),yt_channels=('channel','nunique'),
                          yt_housing=('housing','sum'))
    # Both streams use one vote per document and the same keyword rules.
    articles = pd.read_parquet(DATA/'articles.parquet').query('rule_relevant').copy()
    articles = annotate(articles,articles.title+' '+articles.excerpt)
    combined = pd.read_csv(DATA/'monthly_news.csv',usecols=['ym','n','tone_index','tone_coverage']).set_index('ym')
    combined = combined.rename(columns={'n':'news_candidates','tone_index':'news_tone','tone_coverage':'news_tone_coverage'})
    combined = combined.join(monthly,how='outer')
    for key in TOPICS:
        if key=='housing':
            continue
        yt = dated[dated.housing].groupby('ym')[key].sum()
        combined[f'yt_{key}_share'] = yt.div(monthly.yt_housing.where(monthly.yt_housing.gt(0)))
        combined[f'news_{key}_share'] = articles.groupby('ym')[key].mean()
    combined['yt_observed'] = combined.yt_videos.notna()
    panel = pd.read_parquet(DATA/'district_month.parquet')
    joined = panel.merge(combined,how='left',on='ym',validate='many_to_one')
    assert len(joined)==len(panel) and not joined.duplicated(['gu','ym']).any()
    joined.to_parquet(out/'news_video_price_panel.parquet',index=False)

    # Unit of comparison is a calendar month, not a duplicated district signal.
    targets = [f'y{h}' for h in (1,3,6,12)]
    equal_rows = joined[joined[targets].notna().all(axis=1)]
    prices = equal_rows.groupby('ym')[targets].mean().add_prefix('avg_')
    months = combined.join(prices)
    months.to_csv(out/'news_video_month.csv')
    associations = []
    for minimum in (1,3):
        subset = months.loc[(months.yt_housing >= minimum)].dropna(subset=['avg_'+y for y in targets])
        for y in targets:
            for source in ('yt','news'):
                share = subset[source+'_loan_share']
                rho = share.corr(subset['avg_'+y], method='spearman') if len(share)>1 and share.nunique()>1 else None
                associations.append(dict(min_videos=minimum,h=int(y[1:]),source=source,n_months=len(subset),rho=rho))
    pd.DataFrame(associations).to_csv(out/'loan_price_descriptive.csv',index=False)

    print('files',len(raw),'videos',len(videos),'dated',len(dated),'months',len(monthly),'channels',videos.channel.nunique())
    print('housing',int(videos.housing.sum()),'months in price panel',joined.loc[joined.yt_observed.eq(True),'ym'].nunique())
    print('date sources',videos.date_source.value_counts().to_dict())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    main(args.root,args.out)
