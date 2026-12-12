"""서울 아파트 상승/하락을 실제로 학습하고 같은 구·월에서 매체·정책 입력을 비교한다."""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, roc_auc_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'out/direction'
MARKET = ['price_lag','jeonse_ratio','past1','past3','ret6','ret12','log_trades','age']
RATE = ['rate','rate_change']
NEWS = ['tone_index_feature','outlook_tone_index_feature','tone_coverage','tone_missing']
POLICY = ['policy_net_3m','policy_tight_3m','policy_ease_3m','policy_supply_3m']
VIDEO = ['yt_up','yt_down','yt_loan']
HORIZONS = (1,3,6,12)
SETS = {'market':MARKET,'rate':MARKET+RATE,'news':MARKET+RATE+NEWS,
        'policy':MARKET+RATE+NEWS+POLICY,'full':MARKET+RATE+NEWS+POLICY+VIDEO,
        'sources':RATE+NEWS+POLICY, 'sources_full':RATE+NEWS+POLICY+VIDEO}
HOUSING = r'주택|부동산|아파트|집값|전세(?!계)|월세|분양|청약|재건축|재개발|내\s*집|매수|매매'


def input_panel():
    data = pd.read_parquet(ROOT/'data/datasets/news_price/district_month.parquet')
    policies = pd.read_csv(ROOT/'data/proc/policy_monthly.csv', usecols=['ym',*POLICY])
    yt = pd.read_parquet(ROOT/'data/datasets/youtube_news_price/videos.parquet')
    yt = yt[yt.published.notna() & yt.title.str.contains(HOUSING)].copy()
    assert yt.video_id.is_unique
    expressions = {'yt_up':r'상승|급등|오른|올랐|오를|오르|반등|폭등|신고가',
                   'yt_down':r'하락|급락|떨어|내렸|내릴|내림|폭락|약세',
                   'yt_loan':r'대출|주담대|LTV|DSR|원리금'}
    for col, rx in expressions.items():
        yt[col] = yt.title.str.contains(rx, case=False)
    by_month = yt.groupby('ym')[VIDEO].mean().join(yt.groupby('ym').video_id.size().rename('yt_n'))
    data = data.merge(policies, on='ym',how='left',validate='many_to_one')
    data = data.join(by_month,on='ym')
    assert not data.duplicated(['gu','ym']).any()
    assert data.loc[data.common_test,POLICY].notna().all().all()
    for h in HORIZONS:
        change=data[f'y{h}']
        data[f'up_{h}m']=change.gt(0).where(change.notna() & change.ne(0)).astype('Int8')
    return data


def estimate(train,test,features,kind,target,save_as=None):
    if kind=='logit':
        m=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler(),
                        LogisticRegression(C=1,max_iter=1500,random_state=42))
    else:
        m=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),
                        RandomForestClassifier(n_estimators=180,min_samples_leaf=15,max_features=1.0,
                                               random_state=42,n_jobs=4))
    m.fit(train[features],target)
    if save_as:
        dest=OUT/'models'
        dest.mkdir(exist_ok=True)
        joblib.dump(dict(estimator=m, features=features, threshold=.5, train_up=float(target.mean()),
                         train_end=train.ym.max(), fit_year=2025),dest/f'{save_as}.joblib',compress=3)
    return m.predict_proba(test[features])[:,1]


def evaluate(pred):
    metrics = []
    for (h,model),g in pred.groupby(['h','model']):
        for scope, rows in [('all',g),('yt_months',g[g.yt_n.notna()]),('yt_active',g[g.yt_active])]:
            if rows.empty: continue
            y=rows.up; up_hat=rows.up_hat
            tn,fp,fn,tp=confusion_matrix(y,up_hat,labels=[0,1]).ravel()
            metrics.append(dict(h=h,model=model,scope=scope,n=len(rows),months=rows.ym.nunique(),
                     downs=tn+fp,ups=tp+fn,tn=tn,fp=fp,fn=fn,tp=tp,
                     accuracy=accuracy_score(y,up_hat),balanced_accuracy=balanced_accuracy_score(y,up_hat),
                     down_recall=tn/(tn+fp),up_recall=tp/(tp+fn),
                     auc=roc_auc_score(y,rows.prob_up) if y.nunique()==2 else np.nan,
                     brier=brier_score_loss(y,rows.prob_up)))
    return pd.DataFrame(metrics)


def paired_intervals(pred):
    # Resample the same contiguous 12-month blocks for both competing classifiers.
    result=[]
    primary_draws=[]
    primary_indices=[]
    for h,g in pred.groupby('h'):
        compare=[('majority',f'{k}_{s}') for k in ('logit','forest') for s in ('full','sources_full')]
        compare += [('majority',f'{k}_full_prior') for k in ('logit','forest')]
        compare += [(f'{k}_{a}',f'{k}_{b}') for k in ('logit','forest')
                    for a,b in [('market','rate'),('rate','news'),('news','policy'),('policy','full')]]
        for ref,model in compare:
            z=g[g.model==model].merge(g.loc[g.model==ref,['gu','ym','up_hat']],on=['gu','ym'],
                                      suffixes=('','_ref'),validate='one_to_one')
            classes=[]
            for label in (0,1):
                q=z[z.up==label].copy()
                q['correct_diff']=(q.up_hat==label).astype(int)-(q.up_hat_ref==label).astype(int)
                classes.append(q.groupby('ym').correct_diff.agg(['sum','size']).reindex(sorted(z.ym.unique()),fill_value=0))
            n=len(classes[0]); rng=np.random.default_rng(42)
            starts=rng.integers(n,size=(4000,(n+11)//12))
            idx=((starts[:,:,None]+np.arange(12))%n).reshape(4000,-1)[:,:n]
            observed=0.; draws=0.
            for c in classes:
                a=c['sum'].to_numpy();b=c['size'].to_numpy()
                observed+=.5*a.sum()/b.sum()
                draws+=.5*a[idx].sum(axis=1)/b[idx].sum(axis=1)
            lo,hi=np.quantile(draws,[.025,.975])
            result.append(dict(h=h,reference=ref,model=model,delta=observed,lo=lo,hi=hi))
            if ref=='majority' and model in ('logit_full','forest_full'):
                primary_draws.append(draws)
                primary_indices.append(len(result)-1)
    # Same calendar samples for 4 horizons x 2 augmented models (one constant contrast).
    table=pd.DataFrame(result)
    samples=np.column_stack(primary_draws)
    estimates=table.loc[primary_indices,'delta'].to_numpy()
    se=samples.std(axis=0,ddof=1)
    varying=se>1e-12
    factor=np.quantile(np.max(np.abs((samples[:,varying]-estimates[varying])/se[varying]),axis=1),.95)
    table.loc[primary_indices,'sim_lo']=estimates-factor*se
    table.loc[primary_indices,'sim_hi']=estimates+factor*se
    return table


def summarize_predictions(pred, folds):
    # For balanced accuracy, compare the estimated posterior with the training prior.
    # This sensitivity threshold is set before each test year, without its labels.
    alt = pred[pred.model.isin(['logit_full','forest_full','logit_sources_full','forest_sources_full'])].copy()
    alt['year'] = alt.ym.str[:4].astype(int)
    alt = alt.merge(folds[['h','year','train_up']],on=['year','h'],validate='many_to_one')
    alt['model'] += '_prior'
    alt['up_hat'] = alt.prob_up.ge(alt.train_up).astype(int)
    pred = pd.concat([pred,alt[pred.columns]],ignore_index=True)
    assert not pred.duplicated(['gu','ym','model','h']).any()
    pred.to_parquet(OUT/'predictions.parquet',index=False)
    folds.to_csv(OUT/'splits.csv',index=False)
    evaluate(pred).to_csv(OUT/'scores.csv',index=False)
    paired_intervals(pred).to_csv(OUT/'intervals.csv',index=False)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=input_panel()
    data.to_parquet(OUT/'panel.parquet',index=False)
    parts=[];splits=[]
    for h in HORIZONS:
        y=f'y{h}'
        for year in range(2019,2026):
            start=f'{year}-01'
            tr=data[data[y].notna() & data[y].ne(0) & (data[f'label_available_{h}m']<start)].copy()
            te=data[data.common_test & data.ym.str.startswith(str(year)) & data[y].ne(0)].copy()
            assert tr[f'label_available_{h}m'].max() < te.ym.min()
            train_up=tr[y].gt(0).astype(int)
            known_video=tr.loc[tr.yt_n.notna(),'ym'].nunique()
            rows=te[['gu','ym','yt_n',y]].rename(columns={y:'realized_pct'}).copy()
            rows['up']=te[y].gt(0).astype(int);rows['h']=h
            rows['yt_active']=rows.yt_n.notna() & (known_video>0)
            probs={'majority':np.repeat(train_up.mean(),len(te)),
                   'momentum':te.past1.gt(0).where(te.past1.notna(),train_up.mean()>=.5).astype(float).to_numpy()}
            for kind in ('logit','forest'):
                for label,features in SETS.items():
                    name=kind+'_'+label
                    save_as = f'{name}_{h}m' if year==2025 and label in ('sources','sources_full','full','policy') else None
                    if label in ('full','sources_full'):
                        base=kind+('_policy' if label=='full' else '_sources')
                        probs[name]=probs[base].copy()
                        active=rows.yt_active
                        if active.any():
                            probs[name][active]=estimate(tr,te[active],features,kind,train_up,save_as)
                    else:
                        probs[name]=estimate(tr,te,features,kind,train_up,save_as)
            for name,prob in probs.items():
                parts.append(rows.assign(model=name,prob_up=prob,up_hat=(prob>=.5).astype(int)))
            splits.append(dict(h=h,year=year,n_train=len(tr),n_test=len(te),last_label=tr[f'label_available_{h}m'].max(),
                               first_test=te.ym.min(),train_up=train_up.mean(),train_video_months=known_video,
                               test_video_months=te.loc[te.yt_n.notna(),'ym'].nunique()))
    pred=pd.concat(parts,ignore_index=True)
    summarize_predictions(pred,pd.DataFrame(splits))


if __name__=='__main__':
    main()
