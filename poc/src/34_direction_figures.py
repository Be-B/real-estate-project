"""방향 분류의 채점 결과와 실제 랜덤포레스트 분기 예시를 시각화한다."""
from pathlib import Path
import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT=Path(__file__).resolve().parents[1]/'out/direction'
plt.rcParams.update({'font.family':['AppleGothic','DejaVu Sans'],'axes.unicode_minus':False,'font.size':10})


def main():
    s=pd.read_csv(OUT/'scores.csv').query("scope=='all'")
    fig,(left,right)=plt.subplots(1,2,figsize=(9,3.6),layout='constrained')
    for name,marker,color,label in [('logit_full','o','#17635e','로지스틱'),('forest_full','s','#b26033','랜덤포레스트')]:
        g=s[s.model==name]
        left.plot(np.arange(4),100*g.balanced_accuracy,marker=marker,color=color,label=label)
    left.axhline(50,ls='--',color='#666',label='다수 방향')
    left.set(xticks=np.arange(4),xticklabels=['1개월','3개월','6개월','12개월'],
             ylabel='균형정확도 (%)',ylim=(45,62),title='기간별로 두 방향을 얼마나 잘 구별했는가')
    left.legend(frameon=False,fontsize=8);left.grid(axis='y',alpha=.2)
    r=s[(s.model=='logit_full') & s.h.eq(6)].iloc[0]
    mat=np.array([[r.tp,r.fn],[r.fp,r.tn]],dtype=int)
    right.imshow(mat/mat.sum(axis=1)[:,None],vmin=0,vmax=1,cmap='Blues',aspect='auto')
    for (i,j),v in np.ndenumerate(mat):
        frac=v/mat[i].sum()
        right.text(j,i,f'{v:,}건\n({frac:.1%})',ha='center',va='center',
                   fontsize=12,color='white' if frac>.55 else '#23393d')
    right.set(xticks=[0,1],xticklabels=['상승 예측','하락 예측'],yticks=[0,1],yticklabels=['실제 상승','실제 하락'],
              title='6개월 로지스틱의 실제값과 예측값')
    for ax in (left,right): ax.spines[['top','right']].set_visible(False)
    fig.savefig(OUT/'direction_results.png',dpi=200)
    plt.close(fig)

    package=joblib.load(OUT/'models/forest_full_6m.joblib')
    x=pd.read_parquet(OUT/'panel.parquet').query("gu=='강남구' and ym=='2025-06'")
    pipe=package['estimator'];features=package['features']
    v=pipe[0].transform(x[features]);tree=pipe[1].estimators_[0]
    nodes=tree.decision_path(v).indices
    preds=[e.predict_proba(v)[0,1] for e in pipe[1].estimators_]
    sample=pd.read_parquet(OUT/'predictions.parquet').query("h==6 and gu=='강남구' and ym=='2025-06' and model=='forest_full'").iloc[0]
    assert sample.yt_active
    np.testing.assert_allclose(np.mean(preds),sample.prob_up)
    print('example',sample.realized_pct,sample.prob_up,'first3',preds[:3],'first split',features[tree.tree_.feature[0]],tree.tree_.threshold[0],'input',v[0,tree.tree_.feature[0]],'path length',len(nodes),'leaf unique',tree.tree_.n_node_samples[nodes[-1]])


if __name__=='__main__':
    main()
