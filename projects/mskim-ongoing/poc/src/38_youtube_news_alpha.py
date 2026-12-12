"""뉴스 단독·유튜브 단독·두 매체 조합을 공통 관측월과 같은 실거래 방향에서 비교한다."""
from pathlib import Path
import argparse
import hashlib
import re
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import balanced_accuracy_score, roc_auc_score, brier_score_loss

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'out/media_alpha'
DATA=ROOT/'data/datasets'
HOUSE=re.compile(r'주택|부동산|아파트|집값|전세(?!계)|월세|분양|청약|재건축|재개발|내\s*집')
PRICE=re.compile(r'집\s*값|주택\s*(?:매매\s*)?(?:가격|값)|아파트\s*(?:매매\s*)?(?:가격|값)|매매\s*(?:가격|가)|부동산\s*가격')
UP=re.compile(r'상승|급등|반등|오르|오를|오른|올라|올랐|강세|회복')
DOWN=re.compile(r'하락|급락|떨어|내릴|내린|내렸|약세|폭락')
FWD=re.compile(r'앞으로|향후|내년|하반기|전망(?!대)|예상|예측|가능성|것으로\s*보|것\s*같|거\s*같|것이다|겁니다')
TOPICS={'credit':r'대출|주담대|DSR|LTV|원리금','supply':r'공급|분양|착공|입주',
        'rent':r'전세(?!계)|월세|임대차'}
FEAT=['outlook_net','outlook_any',*TOPICS]
STAMP=re.compile(r'^\[([0-9:.]+)\]\s*(.*)$')


def clean_transcript(text):
    lines=[]
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith('#'): continue
        m=STAMP.match(line)
        if m: line=m[2]
        line=re.sub(r'\[(?:음악|박수|웃음)\]','',line)
        if line.strip(): lines.append(line.strip())
    return ' '.join(lines)


def extract(text):
    up=down=False; evidence=''
    # Price and direction must be in a local passage; forward-looking expressions are required.
    for m in PRICE.finditer(text):
        chunk=text[max(0,m.start()-30):m.end()+60]
        if not FWD.search(chunk): continue
        u,d=bool(UP.search(chunk)),bool(DOWN.search(chunk))
        if (u or d) and not evidence: evidence=chunk
        up |= u; down |= d
    return dict(outlook_net=int(up)-int(down),outlook_any=int(up or down),
                **{k:int(bool(re.search(rx,text,re.I))) for k,rx in TOPICS.items()}, evidence=evidence)


def eligible_subtitle(title, body):
    # Additional videos qualify only with repeated, non-overlapping housing price mentions.
    matches=list(PRICE.finditer(body))
    return bool(HOUSE.search(title)) or bool(matches and matches[-1].start()-matches[0].end()>=90)


def documents(video_root):
    videos=pd.read_parquet(DATA/'youtube_news_price/videos.parquet')
    rows=[]
    for row in videos.dropna(subset=['ym']).itertuples():
        f=video_root/Path(row.source_path).parent/'자막.txt'
        raw=f.read_bytes()
        speech=clean_transcript(raw.decode('utf-8-sig'))
        if not speech or not eligible_subtitle(row.title,speech): continue
        for kind,txt in [('speech',speech),('title',row.title),('summary',row.short_summary)]:
            rows.append(dict(kind=kind,ym=row.ym,doc_id=row.video_id,provider=row.channel,title=row.title,
                             chars=len(txt),sha256=hashlib.sha256(raw).hexdigest(),**extract(txt)))
    yt=pd.DataFrame(rows)
    news=pd.read_parquet(DATA/'news_price/articles.parquet').query('rule_relevant')
    articles=pd.DataFrame([dict(kind='news',ym=r.ym,doc_id=r.id,provider=r.provider,title=r.title,
                                chars=len(r.title)+len(r.excerpt),**extract(r.title+'. '+r.excerpt))
                           for r in news.itertuples()])
    return pd.concat([articles,yt],ignore_index=True)


def aggregate(docs, equal_channel=False):
    groups=['kind','ym']
    if equal_channel:
        source=docs.groupby(groups+['provider'])[FEAT].mean().reset_index()
    else: source=docs
    return source.groupby(groups)[FEAT].mean().unstack('kind').swaplevel(axis=1).sort_index(axis=1)


def run(panel, monthly, setting):
    monthly=monthly.dropna(subset=[('speech','credit'),('news','credit')])
    months=monthly.index
    data=panel[panel.ym.isin(months)].copy()
    variants={'news':['news'],'video':['speech'],'both':['news','speech'],
              'video_title':['title'],'video_summary':['summary'],'both_summary':['news','summary']}
    results=[]
    for h in (1,3,6,12):
        target=f'up_{h}m'
        available=f'label_available_{h}m'
        for origin in sorted(data.loc[data.ym.ge('2019-01') & data[target].notna(),'ym'].unique()):
            tr=data[data[target].notna() & data[available].lt(origin)]
            te=data[data.ym.eq(origin) & data[target].notna()]
            train_months=sorted(tr.ym.unique())
            if len(train_months)<6 or tr[target].nunique()<2: continue
            assert tr[available].max()<origin and set(train_months).isdisjoint(te.ym)
            # One total training weight per month. A shared text signal is not 25 independent texts.
            weights=1/tr.groupby('ym')[target].transform('size')
            prior=np.average(tr[target],weights=weights)
            scores={'prior':prior}
            for model,streams in variants.items():
                cols=[(stream,k) for stream in streams for k in FEAT]
                history=monthly.loc[train_months,cols]
                scaler=StandardScaler().fit(history)
                fit=LogisticRegression(C=1,max_iter=1500,random_state=42).fit(
                    scaler.transform(monthly.loc[tr.ym,cols]),tr[target].astype(int),sample_weight=weights)
                scores[model]=fit.predict_proba(scaler.transform(monthly.loc[[origin],cols]))[0,1]
            for model,prob in scores.items():
                results.append(te[['gu','ym','common_test',target]].rename(columns={target:'up'}).assign(
                    h=h,aggregation=setting,model=model,prob=float(prob),pred=int(prob>=.5),
                    train_up=prior,train_months=len(train_months),last_label_available=tr[available].max()))
    return pd.concat(results,ignore_index=True)


def metrics(part):
    y=part.up.astype(int);p=part.pred
    return dict(n=len(part),months=part.ym.nunique(),ups=int(y.sum()),downs=int((1-y).sum()),
                acc=(y==p).mean(),ba=balanced_accuracy_score(y,p),
                down_recall=p[y==0].eq(0).mean(),up_recall=p[y==1].eq(1).mean(),
                auc=roc_auc_score(y,part.prob),brier=brier_score_loss(y,part.prob))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--video-root',type=Path,default=Path.home()/'playground/youtube')
    args=parser.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    docs=documents(args.video_root)
    assert not docs.duplicated(['kind','doc_id']).any()
    docs.to_parquet(OUT/'text_features.parquet',index=False)
    panel=pd.read_parquet(ROOT/'out/direction/panel.parquet')
    frames=[]
    for name,equal in [('document',False),('provider',True)]:
        monthly=aggregate(docs,equal)
        monthly.to_parquet(OUT/f'monthly_{name}.parquet')
        frames.append(run(panel,monthly,name))
    predictions=pd.concat(frames,ignore_index=True)
    assert not predictions.duplicated(['gu','ym','h','aggregation','model']).any()
    predictions.to_parquet(OUT/'predictions.parquet',index=False)
    scores=[]
    for (agg,h,model),part in predictions.groupby(['aggregation','h','model']):
        for scope, sample in [('matured',part),('original_window',part[part.common_test])]:
            scores.append(dict(aggregation=agg,h=h,model=model,scope=scope,**metrics(sample)))
            if model in ('news','video','both'):
                alternative=sample.assign(pred=sample.prob.ge(sample.train_up).astype(int))
                scores.append(dict(aggregation=agg,h=h,model=model+'_prior_cut',scope=scope,**metrics(alternative)))
    pd.DataFrame(scores).to_csv(OUT/'scores.csv',index=False)
    contrasts=[]
    for (agg,h),g in predictions.groupby(['aggregation','h']):
        for scope, sample in [('matured',g),('original_window',g[g.common_test])]:
            wide=sample.pivot(index=['ym','gu','up'],columns='model',values='pred').reset_index()
            assert wide[['news','video','both','prior']].notna().all().all()
            for a,b in [('both','news'),('video','news'),('video','prior')]:
                def diff(rows):
                    return balanced_accuracy_score(rows.up.astype(int),rows[a])-balanced_accuracy_score(rows.up.astype(int),rows[b])
                loo=[diff(wide[wide.ym!=m]) for m in wide.ym.unique() if wide[wide.ym!=m].up.nunique()==2]
                contrasts.append(dict(aggregation=agg,h=h,scope=scope,model=a,reference=b,delta=diff(wide),
                                      changed_calls=int((wide[a]!=wide[b]).sum()),changed_months=wide.loc[wide[a]!=wide[b],'ym'].nunique(),
                                      leave_one_month_min=min(loo),leave_one_month_max=max(loo)))
    pd.DataFrame(contrasts).to_csv(OUT/'contrasts.csv',index=False)
    return predictions


if __name__=='__main__': main()
