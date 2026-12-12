"""논문 그림 2. 동일한 구·월의 두 가격 정의를 정제 실거래로 대조한다."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MONTHS = ['2025-06', '2025-12']


def main():
    trades = pd.read_parquet(ROOT/'data/proc/trades_clean.parquet',
                             columns=['ym', 'gu', 'dong', '단지명', 'area', 'ppm2'])
    local = trades[trades.gu.eq('강남구') & trades.ym.isin(MONTHS)]
    district = local.groupby('ym').ppm2.agg(['size','median']).loc[MONTHS]
    units = local.groupby(['dong','단지명','area','ym']).ppm2.median().unstack()
    matched = units[MONTHS].dropna()
    changes = (100*(matched[MONTHS[1]]/matched[MONTHS[0]]-1)).sort_values()
    district_return = 100*(district['median'].iloc[1]/district['median'].iloc[0]-1)
    audit = pd.read_csv(ROOT/'out/horizons/matched_predictions.csv')
    ref = audit.query("gu=='강남구' and ym=='2025-06' and h==6").set_index('price').actual
    np.testing.assert_allclose([district_return, changes.median()],ref[['district','matched']])
    plt.rcParams.update({'font.family':['AppleGothic','DejaVu Sans'],
                         'font.size':10,'axes.unicode_minus':False})
    fig, (a,b) = plt.subplots(1,2,figsize=(9.4,3.6),gridspec_kw={'width_ratios':[1,1.45]},layout='constrained')
    a.set_title('구 전체 거래의 중위가격',loc='left',fontweight='bold')
    a.plot([0,1],district['median'],color='#98512b',marker='o',lw=2)
    for i, amount in enumerate(district['median']):
        a.annotate(f'{amount:,.0f}',(i,amount),xytext=(0,9),textcoords='offset points',ha='center')
    a.set(xticks=[0,1],xticklabels=[f'{m[5:]}월 ({n}건)' for m,n in zip(MONTHS,district['size'])],
          ylabel='만원/㎡',xlim=(-.25,1.25),ylim=(2900,3370))
    a.text(.04,.08,f'6개월 변동률  {district_return:+.2f}%',transform=a.transAxes,color='#874323')
    b.set_title('두 달에 모두 거래된 단지·면적별 변동률',loc='left',fontweight='bold')
    b.axhline(0,color='#778990',lw=.7)
    b.bar(np.arange(len(changes)),changes,color=['#b56640' if x<0 else '#24766e' for x in changes],width=.8)
    b.axhline(changes.median(),ls='--',color='#293c47',lw=1.2,label=f'변동률의 중위값  {changes.median():+.2f}%')
    b.legend(frameon=False,loc='upper left',fontsize=9)
    b.set(xticks=[],xlabel=f'공통 {len(changes)}개 묶음 (변동률이 낮은 순서)',ylabel='6개월 변동률 (%)')
    for ax in (a,b):
        ax.spines[['top','right']].set_visible(False)
        ax.grid(axis='y',alpha=.18)
        ax.set_axisbelow(True)
    fig.savefig(ROOT/'out/direction/illustrations/price_label_comparison.png',dpi=220)
    plt.close(fig)


if __name__=='__main__':
    main()
