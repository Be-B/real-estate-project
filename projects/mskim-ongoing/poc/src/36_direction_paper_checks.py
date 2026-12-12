"""동일한 시험행의 추가 정보 효과와 6개월 하락 적중의 연도 집중도를 재계산한다."""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / 'out/direction'


def main():
    pred = pd.read_parquet(OUT/'predictions.parquet')
    years = []
    for year, g in pred[(pred.h == 6) & (pred.model == 'logit_full')].groupby(pred.ym.str[:4]):
        down = g.up.eq(0)
        alarm = g.up_hat.eq(0)
        years.append(dict(year=year, n=len(g), actual_down=down.sum(), alarms=alarm.sum(),
                          caught=(down & alarm).sum(), missed=(down & ~alarm).sum(),
                          false_alarm=(~down & alarm).sum()))
    pd.DataFrame(years).to_csv(OUT/'paper_downside_by_year.csv', index=False)

    estimates, replicates, keys = [], [], []
    months = sorted(pred.ym.unique())
    n = len(months)
    starts = np.random.default_rng(42).integers(n,size=(4000,(n+11)//12))
    index = ((starts[:,:,None]+np.arange(12)) % n).reshape(4000,-1)[:,:n]
    for h in (1,3,6,12):
        for kind in ('logit','forest'):
            rows = pred[(pred.h==h) & pred.model.isin([kind+'_market',kind+'_full'])]
            pairs = rows.pivot(index=['ym','gu','up'],columns='model',values='up_hat').reset_index()
            assert pairs.notna().all().all()
            pairs['gain'] = (pairs[kind+'_full']==pairs.up).astype(int)-(pairs[kind+'_market']==pairs.up).astype(int)
            est, boot = 0., np.zeros(len(index))
            for _, g in pairs.groupby('up'):
                m = g.groupby('ym').gain.agg(['sum','count']).reindex(months,fill_value=0)
                counts = m['count'].to_numpy()[index].sum(axis=1)
                assert (counts>0).all()
                boot += .5*m['sum'].to_numpy()[index].sum(axis=1)/counts
                est += .5*g.gain.mean()
            keys.append((h,kind))
            estimates.append(est)
            replicates.append(boot)
    draws = np.column_stack(replicates); estimates = np.array(estimates)
    se = draws.std(axis=0,ddof=1)
    radius = np.quantile(np.max(np.abs((draws-estimates)/se),axis=1),.95)*se
    result = pd.DataFrame(keys,columns=['h','classifier']).assign(delta=estimates,
                    lo=np.quantile(draws,.025,axis=0),hi=np.quantile(draws,.975,axis=0),
                    sim_lo=estimates-radius,sim_hi=estimates+radius)
    result.to_csv(OUT/'paper_information_gain.csv',index=False)


if __name__=='__main__':
    main()
