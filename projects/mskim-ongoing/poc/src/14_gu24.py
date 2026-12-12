"""서울 자치구 24개월 가격·매수위험의 고정 시험. 12·13번 전처리 후 실행한다."""
from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import adjusted_rand_score, mean_absolute_error, mean_squared_error, r2_score, silhouette_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'out/gu24'
PROC = ROOT/'data/proc'
NEWS = ROOT/'out/seoul_news'
BASE = ['price_lag','jeonse_ratio','ret6','ret12','log_trades','age','rate','rate_change']
TONE = ['tone_index_feature','outlook_tone_index_feature','tone_coverage','tone_missing']
TOPICS = [f'topic_{i}_feature' for i in (1,2,3)]
Y = 'ret24'
MODELS = {'선형회귀': LinearRegression, '랜덤포레스트': lambda: RandomForestRegressor(
    n_estimators=180,min_samples_leaf=15,max_features=.85,random_state=42,n_jobs=3),
    '부스팅': lambda: GradientBoostingRegressor(n_estimators=100,max_depth=2,min_samples_leaf=15,learning_rate=.04,random_state=42)}


def panel():
    sales = pd.read_parquet(PROC/'trades_clean.parquet',columns=['gu','ym','ppm2','age'])
    s = sales.groupby(['gu','ym']).agg(price=('ppm2','median'),trades=('ppm2','size'),age_now=('age','mean'))
    idx = pd.MultiIndex.from_product([sorted(sales.gu.unique()),pd.period_range('2011-01','2026-09',freq='M').astype(str)],names=['gu','ym'])
    p = s.reindex(idx).join(pd.read_csv(PROC/'jeonse_gu_month.csv').set_index(['gu','ym'])).reset_index()
    p.loc[p.trades.lt(5),'price'] = np.nan
    p.loc[p.jeonse_n.lt(5),'jeonse_ppm'] = np.nan
    gb = p.groupby('gu')
    p['price_lag'] = gb.price.shift(2)
    p['rent_lag'] = gb.jeonse_ppm.shift(2)
    p['jeonse_ratio'] = 100*p.rent_lag/p.price_lag
    p['age'] = gb.age_now.shift(2)
    p['log_trades'] = np.log1p(gb.trades.shift(2))
    for h in (6,12,24):
        p[f'ret{h}past'] = 100*(p.price_lag/gb.price.shift(h+2)-1)
    p = p.rename(columns={'ret6past':'ret6','ret12past':'ret12'})
    p[Y] = 100*(gb.price.shift(-24)/p.price-1)
    r = pd.read_csv(PROC/'base_rate_monthly.csv').rename(columns={'base_rate':'rate'})
    r['rate_change'] = r.rate.diff(12)
    p = p.merge(r,on='ym',validate='many_to_one')
    city = pd.read_csv(NEWS/'monthly.csv')[['ym','tone_index','tone_coverage']].rename(columns={'tone_coverage':'city_coverage'})
    loc = pd.read_csv(NEWS/'district_monthly.csv')[['gu','ym','use_city','tone_coverage']+TONE[:2]+TOPICS]
    p = p.merge(city,on='ym',validate='many_to_one').merge(loc,on=['gu','ym'],validate='one_to_one')
    p['tone_coverage'] = p.tone_coverage.where(~p.use_city,p.city_coverage)
    p['tone_missing'] = p.tone_index_feature.isna().astype(int)
    p['origin'] = pd.PeriodIndex(p.ym,freq='M')
    p['label_available'] = p.origin+26
    return p.sort_values(['ym','gu']).reset_index(drop=True)


def clustering(train):
    g = train.groupby('gu').agg(price=('price_lag','mean'),ratio=('jeonse_ratio','mean'),
                               volatility=('ret6','std'),activity=('log_trades','mean'))
    z = StandardScaler().fit_transform(g)
    scores = []
    for k in range(3,7):
        labs = [KMeans(k,n_init=1,random_state=i).fit_predict(z) for i in range(10)]
        fitted = KMeans(k,n_init=30,random_state=42).fit(z)
        scores.append(dict(k=k,silhouette=silhouette_score(z,fitted.labels_),inertia=fitted.inertia_,
                           ari=np.mean([adjusted_rand_score(a,b) for a,b in combinations(labs,2)])))
    scores = pd.DataFrame(scores)
    stable = scores[scores.ari>=.7]
    candidate = stable if len(stable) else scores
    k = int(candidate.loc[candidate.silhouette.idxmax(),'k'])
    g['cluster'] = KMeans(k,n_init=30,random_state=42).fit_predict(z)
    scores['selected'] = scores.k.eq(k)
    return g,scores,bool(len(stable))


def design(rows, cols, groups, use_cluster):
    x = rows[cols].copy()
    if use_cluster:
        labels = rows.gu.map(groups.cluster)
        for value in sorted(groups.cluster.unique())[1:]:
            x[f'cluster_{value}'] = labels.eq(value).astype(int)
    return x


def metrics(y, pred):
    return dict(mae=mean_absolute_error(y,pred),rmse=np.sqrt(mean_squared_error(y,pred)),r2=r2_score(y,pred))


def crossvalidate(d):
    rows = []
    errors = []
    for fold,start in enumerate(['2017-07','2018-01','2018-07','2019-01','2019-07'],1):
        v = pd.Period(start,'M')
        train = d[d.label_available<v]
        valid = d[(d.origin>=v)&(d.origin<v+6)]
        groups,_,stable = clustering(train)
        x = design(train,BASE,groups,stable)
        xv = design(valid,BASE,groups,stable)
        for name,constructor in MODELS.items():
            model = make_pipeline(SimpleImputer(strategy='median'),constructor()).fit(x,train[Y])
            pred = model.predict(xv)
            errors.append(pd.DataFrame({'model':name,'error':valid[Y].to_numpy()-pred}))
            rows.append(dict(fold=fold,model=name,train_months=train.ym.nunique(),train_end=train.ym.max(),
                             start=start,end=valid.ym.max(),n=len(valid),mae=mean_absolute_error(valid[Y],pred)))
    scores = pd.DataFrame(rows)
    scores['sae'] = scores.mae*scores.n
    rank = scores.groupby('model').sae.sum()/scores.groupby('model').n.sum()
    best = rank.idxmin()
    residuals = pd.concat(errors)
    return scores,best,residuals.loc[residuals.model==best,'error'].quantile([.1,.9]).to_numpy()


def blocks(n,length,rng):
    starts = rng.integers(n,size=(4000,int(np.ceil(n/length))))
    return ((starts[:,:,None]+np.arange(length))%n).reshape(4000,-1)[:,:n]


def paired_intervals(test, ref, pred):
    monthly = pd.DataFrame({'ym':test.ym,'delta':abs(test[Y]-pred)-abs(test[Y]-ref)}).groupby('ym').delta.agg(['sum','size'])
    out = []
    for length in (6,12,24):
        idx = blocks(len(monthly),length,np.random.default_rng(42))
        replicates = monthly['sum'].to_numpy()[idx].sum(axis=1)/monthly['size'].to_numpy()[idx].sum(axis=1)
        lo,hi = np.quantile(replicates,[.025,.975])
        out.append(dict(block=length,delta=monthly['sum'].sum()/monthly['size'].sum(),lo=lo,hi=hi))
    return out


def inference(train,test,groups):
    q = train.groupby('ym').tone_index.first().quantile([.25,.75])
    m = test.groupby('ym').agg(y=(Y,'mean'),tone=('tone_index','first'))
    low = m.tone.le(q.iloc[0])
    high = m.tone.ge(q.iloc[1])
    assert q.iloc[1]>q.iloc[0]
    a,b = m.loc[high,'y'],m.loc[low,'y']
    w = stats.ttest_ind(a,b,equal_var=False)
    pooled = np.sqrt(((len(a)-1)*a.var()+(len(b)-1)*b.var())/(len(a)+len(b)-2))
    result = dict(low_cut=q.iloc[0],high_cut=q.iloc[1],low_n=len(b),high_n=len(a),low_mean=b.mean(),
                  high_mean=a.mean(),diff=a.mean()-b.mean(),p=w.pvalue,d=(a.mean()-b.mean())/pooled,
                  welch_lo=w.confidence_interval().low,welch_hi=w.confidence_interval().high,
                  mann_whitney_p=stats.mannwhitneyu(a,b,alternative='two-sided').pvalue,
                  levene_p=stats.levene(a,b).pvalue,shapiro_high=stats.shapiro(a).pvalue if len(a)>=3 else np.nan,
                  shapiro_low=stats.shapiro(b).pvalue if len(b)>=3 else np.nan,
                  month_acf=m.y.autocorr())
    for length in (6,12,24):
        idx = blocks(len(m),length,np.random.default_rng(42))
        vals = m.y.to_numpy()[idx]
        hi,lo = high.to_numpy()[idx],low.to_numpy()[idx]
        valid = (hi.sum(axis=1)>0)&(lo.sum(axis=1)>0)
        diff = ((vals*hi).sum(axis=1)[valid]/hi.sum(axis=1)[valid] -
                (vals*lo).sum(axis=1)[valid]/lo.sum(axis=1)[valid])
        result[f'ci{length}_lo'],result[f'ci{length}_hi'] = np.quantile(diff,[.025,.975])
        result[f'valid_{length}'] = len(diff)
    pd.DataFrame([result]).to_csv(OUT/'rq1.csv',index=False)
    # 서울 공통 논조가 각 유형의 평균 수익률 격차와 함께 변하는지, 월 단위 공분산으로 공동 검정한다.
    z = test.assign(cluster=test.gu.map(groups.cluster)).groupby(['ym','cluster']).agg(y=(Y,'mean'),tone=('tone_index','first')).dropna().reset_index()
    z['time'] = pd.factorize(z.ym,sort=True)[0]
    rows = []
    for lag in (6,12,24):
        model = smf.ols('y ~ C(cluster) * tone',z).fit(cov_type='hac-groupsum',
                cov_kwds={'time':z.time.to_numpy(),'maxlags':lag,'use_correction':'cluster'})
        ids = [i for i,key in enumerate(model.params.index) if ':tone' in key]
        joint = model.wald_test(np.eye(len(model.params))[ids],scalar=True)
        for term in model.params.index:
            rows.append(dict(lag=lag,term=term,coef=model.params[term],p=model.pvalues[term],
                             joint_p=joint.pvalue,n_month=z.ym.nunique()))
    pd.DataFrame(rows).to_csv(OUT/'rq3_interaction.csv',index=False)


def breakeven(price,deposit,rate,equity):
    # 금액 단위 만원. 두 경로 모두 2년 안에 한 번 매수한다고 가정한다.
    p,j = price*59,deposit*59
    e = equity*p
    numerator = (2*(rate+2)/100*(p-e)+2*rate/100*(e-np.minimum(e,j))+.004*p
                 -2*(rate+1.5)/100*np.maximum(j-e,0)-.003*j-150)
    return 100*numerator/(p*1.015)


def decisions(train,test,predictions):
    rows = []
    cutoff = train.jeonse_ratio.median()
    for equity in (.2,.3,.5):
        threshold = breakeven(test.price_lag,test.rent_lag,test.rate,equity)
        realized_threshold = breakeven(test.price,test.jeonse_ppm,test.rate,equity)
        gain = test.price*59*1.015*(test[Y]-realized_threshold)/100
        ok = threshold.notna() & gain.notna()
        actions = {'전세가율규칙':test.jeonse_ratio>=cutoff,'항상전세':np.zeros(len(test),bool),'항상매수':np.ones(len(test),bool)}
        actions.update({name:pred>threshold+1 for name,pred in predictions.items()})
        if equity==.3:
            audit = test[['ym','gu',Y]].copy()
            audit['decision_threshold_pct'] = threshold+1
            audit['realized_breakeven_pct'] = realized_threshold
            audit['buy_vs_wait_manwon'] = gain
            audit['valid'] = ok
            for name,action in actions.items():
                audit[name] = np.where(ok,action,np.nan)
            audit.to_csv(OUT/'decision_by_origin.csv',index=False)
        reference = np.asarray(actions['전세가율규칙'])[ok]*gain[ok]
        for name,action in actions.items():
            buy = np.asarray(action)[ok]
            profit = buy*gain[ok]
            positive = gain[ok]>0
            rows.append(dict(equity=equity,strategy=name,n=ok.sum(),buy_n=buy.sum(),false_buy=np.sum(buy & ~positive),
                             missed=np.sum(~buy & positive),precision=positive[buy].mean() if buy.any() else np.nan,
                             recall=buy[positive].mean(),mean_gain_manwon=profit.mean(),
                             vs_rule_manwon=(profit-reference).mean(),false_loss_manwon=-gain[ok][buy & ~positive].sum(),
                             ratio_cut=cutoff))
    pd.DataFrame(rows).to_csv(OUT/'decision.csv',index=False)


def diagnostics(train,xtrain,test,xout,pred):
    med = xtrain.median()
    x = sm.add_constant(xtrain.fillna(med))
    fitted = sm.OLS(train[Y],x).fit()
    col = pd.DataFrame({'term':x.columns,'coef':fitted.params.to_numpy(),
                       'vif':[variance_inflation_factor(x.to_numpy(),i) for i in range(x.shape[1])]})
    col.to_csv(OUT/'linear_diagnostics.csv',index=False)
    e = fitted.resid
    monthly = pd.DataFrame({'ym':train.ym,'e':e}).groupby('ym').e.mean()
    pd.DataFrame([dict(bp_p=het_breuschpagan(e,x)[1],jarque_bera_p=stats.jarque_bera(e).pvalue,
                       monthly_dw=durbin_watson(monthly),test_bias=(pred-test[Y]).mean())]).to_csv(OUT/'residuals.csv',index=False)


def figures(test,summary,history,selected,pred):
    plt.rcParams['font.family'] = ['AppleGothic','DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    fig,ax = plt.subplots(2,2,figsize=(11,7.7),layout='constrained')
    a,b,c,d = ax.ravel()
    a.hist(history[Y],bins=30,color='#41728c',alpha=.8,density=True,label='학습')
    a.hist(test[Y],bins=30,color='#d39b5d',alpha=.55,density=True,label='시험')
    a.set(xlabel='24개월 뒤 변동률 (%)',ylabel='밀도',title='학습·시험 기간의 가격 변동률'); a.legend()
    m = test.assign(pred=pred).groupby('ym')[[Y,'pred','tone_index']].mean()
    b.plot(pd.to_datetime(m.index),m[Y],label='실제',color='#214f6a')
    b.plot(pd.to_datetime(m.index),m.pred,label='정형+뉴스',color='#b56436')
    b.tick_params(axis='x',rotation=25)
    b.set(ylabel='구별 변동률 평균 (%)',title=selected+'의 월별 예측'); b.legend()
    s = summary[summary.model.isin(MODELS)].pivot(index='model',columns='features',values='mae')
    s[['정형','논조','논조+토픽']].plot.bar(ax=c,color=['#456c7d','#82a6a2','#ca8358'],rot=0)
    c.set(title='같은 시험 표본에서의 모델 비교',xlabel='',ylabel='MAE (%p)'); c.legend(fontsize=8)
    d.scatter(m.tone_index,m[Y],s=24,alpha=.7,color='#327875')
    d.set(title='시험월별 뉴스 논조와 이후 가격',xlabel='서울 공통 논조 지수',ylabel='구별 24개월 변동률 평균 (%)')
    fig.savefig(OUT/'backtest.png',dpi=155)
    plt.close(fig)


def plot_segments(groups,test,pred):
    z = StandardScaler().fit_transform(groups.drop(columns='cluster'))
    pca = PCA(n_components=2).fit(z)
    points = pca.transform(z)
    fig,axes = plt.subplots(1,2,figsize=(11,4.8),layout='constrained')
    left,right = axes
    for label in sorted(groups.cluster.unique()):
        mask = groups.cluster.eq(label)
        left.scatter(points[mask,0],points[mask,1],label=f'유형 {label} ({mask.sum()}개 구)')
    for gu in ['강남구','서초구','양천구','노원구']:
        i = groups.index.get_loc(gu)
        left.annotate(gu, points[i],xytext=(2,5),textcoords='offset points',fontsize=8)
    left.set(title='학습 기간 자치구 특성',xlabel=f'주성분 1 ({pca.explained_variance_ratio_[0]:.0%})',
             ylabel=f'주성분 2 ({pca.explained_variance_ratio_[1]:.0%})')
    left.legend(fontsize=8)
    error = test.assign(error=np.abs(pred-test[Y]))
    for i,(label,g) in enumerate(error.groupby('rate_regime')):
        right.boxplot(g.error,positions=[i],widths=.5,showfliers=False)
        right.text(i,.97,label+' ('+str(len(g))+'건)',transform=right.get_xaxis_transform(),ha='center')
    right.set(title='논조·토픽 선형회귀의 금리 국면별 절대오차',ylabel='절대오차 (%p)',xticks=[])
    fig.savefig(OUT/'segments.png',dpi=150)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    p = panel()
    p.to_parquet(OUT/'panel.parquet',index=False)
    origin = p[p.ym<='2024-09'].copy()
    lead_price = p.set_index(['gu','origin']).price
    future_key = pd.MultiIndex.from_arrays([origin.gu,origin.origin+24],names=['gu','origin'])
    check_y = 100*(lead_price.reindex(future_key).to_numpy()/origin.price-1)
    np.testing.assert_allclose(check_y,origin[Y],equal_nan=True)
    observed = origin.dropna(subset=[Y])
    qa = [
        ('완전성','평가 가능한 기간에서 24개월 목표가 관측된 구·월',len(observed),len(origin)),
        ('유일성','구·월 키 중복이 없는 행',int((~origin.duplicated(['gu','ym'],keep=False)).sum()),len(origin)),
        ('유효성','매매 가격이 있는 행 중 양수인 행',int(origin.price.gt(0).sum()),origin.price.count()),
        ('일관성','독립 달력 키 결합으로 목표를 재현한 유효 행',int(np.isclose(check_y,origin[Y]).sum()),len(observed)),
        ('적시성','신고일·최초 공표 스냅샷 부재로 실제 점수 산출 불가',np.nan,np.nan)]
    quality = pd.DataFrame(qa,columns=['dimension','definition','numerator','denominator'])
    quality['percent'] = 100*quality.numerator/quality.denominator
    quality.to_csv(OUT/'quality.csv',index=False)
    labeled = p.dropna(subset=[Y])
    start = pd.Period('2022-01','M')
    train = labeled[(labeled.origin<=pd.Period('2019-12','M'))&(labeled.label_available<start)]
    test = labeled[(labeled.origin>=start)&(labeled.ym<='2024-09')].copy()
    assert train.label_available.max()<test.origin.min()
    assert not test.duplicated(['gu','ym']).any() and len(test)==823
    cv,selected,interval = crossvalidate(train)
    cv.to_csv(OUT/'cv.csv',index=False)
    groups,ks,stable = clustering(train)
    groups.to_csv(OUT/'gu_clusters.csv')
    ks.to_csv(OUT/'cluster_k.csv',index=False)
    test['cluster'] = test.gu.map(groups.cluster)
    test['rate_regime'] = np.sign(test.rate_change).map({-1:'인하',0:'동결',1:'인상'})
    test['market_regime'] = np.where(test.ret6.isna(),'미상',np.where(test.ret6>=0,'직전상승','직전하락'))
    summary,ci,importance,segments = [],[],[],[]
    selected_preds = {}
    allpred = test[['gu','ym',Y,'cluster','rate_regime','market_regime']].copy()
    naive = {'과거평균':np.full(len(test),train[Y].mean()),'직전24개월지속':test.ret24past.fillna(train.ret24past.median()).to_numpy(),
             '무변동':np.zeros(len(test))}
    for name,pred in naive.items():
        summary.append(dict(model=name,features='규칙',**metrics(test[Y],pred)))
        allpred[name]=pred
    for name,constructor in MODELS.items():
        for label,cols in [('정형',BASE),('논조',BASE+TONE),('논조+토픽',BASE+TONE+TOPICS)]:
            xt = design(train,cols,groups,stable)
            xv = design(test,cols,groups,stable)
            model = make_pipeline(SimpleImputer(strategy='median'),constructor()).fit(xt,train[Y])
            pred = model.predict(xv)
            allpred[name+'_'+label] = pred
            if label=='정형':
                reference = pred
            else:
                ci.extend(dict(model=name,features=label,**v) for v in paired_intervals(test,reference,pred))
            if name==selected:
                selected_preds[label]=pred
            if name=='선형회귀' and label=='논조+토픽':
                diagnostics(train,xt,test,xv,pred)
            if name!='선형회귀' and label=='논조+토픽':
                imp = permutation_importance(model,xv,test[Y],scoring='neg_mean_absolute_error',n_repeats=8,random_state=42)
                importance.extend(dict(model=name,feature=f,mae_increase=w) for f,w in zip(xt.columns,imp.importances_mean))
            summary.append(dict(model=name,features=label,**metrics(test[Y],pred)))
    allpred['lower80_base'] = selected_preds['정형']+interval[0]
    allpred['upper80_base'] = selected_preds['정형']+interval[1]
    allpred['in80'] = allpred[Y].between(allpred.lower80_base,allpred.upper80_base)
    risk = []
    for label,arr in selected_preds.items():
        flag = arr < 0
        event = test[Y].to_numpy()<0
        tp = np.count_nonzero(flag & event)
        risk.append(dict(features=label,n=len(flag),declines=event.sum(),flagged=flag.sum(),hits=tp,
                         false_alarm=np.count_nonzero(flag & ~event),missed=np.count_nonzero(~flag & event),
                         precision=tp/flag.sum() if flag.any() else np.nan,recall=tp/event.sum()))
    pd.DataFrame(risk).to_csv(OUT/'downside.csv',index=False)
    for field in ['cluster','rate_regime','market_regime','gu']:
        for val,subset in test.groupby(field):
            ix = test.index.get_indexer(subset.index)
            row = dict(segment=field,value=val,n=len(ix),covered80_base=allpred.loc[subset.index,'in80'].mean())
            for label,arr in selected_preds.items():
                row[label] = mean_absolute_error(subset[Y],arr[ix])
            segments.append(row)
    for f,data in [('scores',summary),('rq2_block_ci',ci),('permutation',importance),('segments',segments)]:
        pd.DataFrame(data).to_csv(OUT/(f+'.csv'),index=False)
    allpred.to_csv(OUT/'predictions.csv',index=False)
    inference(train,test,groups)
    decisions(train,test,selected_preds)
    figures(test,pd.DataFrame(summary),train,selected,selected_preds['논조+토픽'])
    plot_segments(groups,test,selected_preds['논조+토픽'])
    for part,frame in [('train',train),('test',test)]:
        frame[BASE+TONE+TOPICS+[Y]].describe().T.assign(missing=frame[BASE+TONE+TOPICS+[Y]].isna().sum()).to_csv(OUT/(part+'_quality.csv'))
    pd.DataFrame([dict(selected=selected,train_start=train.ym.min(),train_end=train.ym.max(),n_train=len(train),
                       test_start=test.ym.min(),test_end=test.ym.max(),n_test=len(test),stable=stable,
                       covered80=allpred.in80.mean(),q10=interval[0],q90=interval[1])]).to_csv(OUT/'run.csv',index=False)
    print(selected,train.ym.min(),train.ym.max(),len(train),len(test))
    print(pd.DataFrame(summary).round(3).to_string(index=False))


if __name__=='__main__':
    main()
