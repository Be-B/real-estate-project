"""2019년 1월 강남구의 실제 6개월 예측을 첫 나무의 경로와 전체 숲으로 설명한다."""
from importlib import import_module
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
short = import_module('18_news_horizons')


def main():
    panel = pd.read_parquet(ROOT/'data/datasets/news_price/district_month.parquet')
    train = panel[panel.label_available_6m.lt('2019-01') & panel.y6.notna()]
    row = panel[panel.ym.eq('2019-01') & panel.gu.eq('강남구')]
    features = short.STRUCTURED + short.spec.TONE
    imputer = SimpleImputer(strategy='median')
    x = imputer.fit_transform(train[features])
    v = imputer.transform(row[features])
    forest = short.spec.MODELS['랜덤포레스트']().fit(x, train.y6)
    votes = np.array([tree.predict(v).item() for tree in forest.estimators_])
    saved = pd.read_csv(short.OUT/'predictions.csv').query("ym=='2019-01' and gu=='강남구' and h==6").iloc[0]
    np.testing.assert_allclose(votes.mean(),saved['랜덤포레스트_뉴스'])
    tree = forest.estimators_[0]
    nodes = tree.decision_path(v).indices
    labels = {'price_lag': ('매매가격', '만원/㎡', 0), 'tone_coverage': ('방향 판정률', '%', 1),
              'ret12': ('직전 12개월 변동률', '%', 2), 'jeonse_ratio': ('전세가율', '%', 2),
              'tone_index_feature': ('뉴스 논조', '', 2)}
    plt.rcParams.update({'font.family':['AppleGothic','DejaVu Sans'],'axes.unicode_minus':False,
                         'font.size':10})
    fig, (path, dist) = plt.subplots(1,2,figsize=(9,3.8), gridspec_kw={'width_ratios':[1.05,1]},layout='constrained')
    path.set(xlim=(0,1),ylim=(-.55,len(nodes)+.2))
    path.axis('off')
    path.set_title('첫 번째 나무가 강남구를 찾은 경로',loc='left',fontweight='bold')
    for step, (node,child) in enumerate(zip(nodes,nodes[1:])):
        f = tree.tree_.feature[node]
        key = features[f]
        name, unit, precision = labels[key]
        scale = 100 if key=='tone_coverage' else 1
        val, cutoff = v[0,f]*scale, tree.tree_.threshold[node]*scale
        sign = '≤' if child == tree.tree_.children_left[node] else '>'
        y = len(nodes)-1-step
        path.plot([.04,.04],[y-1,y],color='#a1bdbb',lw=1.8)
        path.plot(.04,y,'o',color='#236969',ms=5)
        path.text(.09,y+.05,name,va='center',fontsize=10)
        path.text(.09,y-.28,f'{val:,.{precision}f} {sign} {cutoff:,.{precision}f} {unit}',va='center',fontsize=9,color='#526572')
    leaf=nodes[-1]
    path.text(.04,-.07,f'마지막 집단의 평균   {votes[0]:+.2f}%',color='#174d50',fontweight='bold',
              bbox=dict(boxstyle='round,pad=.4',facecolor='#e2eeee',edgecolor='none'))
    dist.set_title('같은 구·월을 예측한 나무 180개',loc='left',fontweight='bold')
    dist.hist(votes,bins=15,color='#8eb7b4',edgecolor='white')
    dist.axvline(votes.mean(),color='#155959',lw=2,label=f'숲 평균  {votes.mean():+.2f}%')
    dist.axvline(saved.actual,color='#a94e24',lw=2,linestyle='--',label=f'실제  {saved.actual:+.2f}%')
    dist.set(xlabel='각 나무가 예측한 6개월 가격변동률 (%)',ylabel='나무 수')
    dist.legend(frameon=False,fontsize=9)
    dist.spines[['top','right']].set_visible(False)
    fig.savefig(short.OUT/'forest_walkthrough.png',dpi=200)
    plt.close(fig)
    print(f'train={len(train)}, leaf_unique={tree.tree_.n_node_samples[leaf]}, '
          f'leaf_draws={tree.tree_.weighted_n_node_samples[leaf]:.0f}, first_three={votes[:3]}, '
          f'forest={votes.mean():.6f}, actual={saved.actual:.6f}')


if __name__ == '__main__':
    main()
