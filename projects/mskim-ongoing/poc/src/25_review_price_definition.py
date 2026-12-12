"""동일 구·월의 가격 정의별 뉴스 효과를 기존 예측에서 짝지어 비교한다.

tone_gap은 서울 논조 양수 월과 음수 월의 평균 수익률 차이(월 균등)다.
news_mae는 랜덤포레스트의 뉴스 추가 MAE − 정형 MAE(구·월 균등)다.
모든 차이는 공통 단지·면적(matched) − 구 전체(district), 단위는 %p다.
개별 구간은 백분위, 동시 구간은 4기간 × 2지표의 최대 표준화 편차를 쓴다.
"""
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd


OUT = Path(__file__).resolve().parents[1] / 'out/horizons'
KEYS = ['h', 'ym', 'gu']
PRICES = ('district', 'matched')
blocks = import_module('14_gu24').blocks


def paired_predictions():
    original = pd.read_csv(OUT / 'predictions.csv').set_index(KEYS)
    assert original.index.is_unique
    matched = pd.read_csv(OUT / 'matched_predictions.csv')
    wide = matched.pivot(index=KEYS, columns='price', values=['actual', 'base', 'news'])
    assert set(matched.price) == set(PRICES) and np.isfinite(wide).all().all()
    reference = original.loc[wide.index]
    np.testing.assert_allclose(wide['actual', 'district'], reference.actual)
    # Every horizon is evaluated on exactly the same district/month pairs.
    assert set(wide.index.get_level_values('h')) == {1, 3, 6, 12}
    assert wide.groupby(level=['ym', 'gu']).size().eq(4).all()
    month = original.index.get_level_values('ym')
    assert original.tone_index.groupby(month).nunique(dropna=False).eq(1).all()
    calendar = pd.period_range(month.min(), month.max(), freq='M').astype(str)
    tone = original.tone_index.groupby(month).first().reindex(calendar)
    return wide, calendar, tone


def ratio(sums, counts, sample):
    total = counts[sample].sum(axis=1)
    return np.divide(sums[sample].sum(axis=1), total, where=total > 0,
                     out=np.full(len(sample), np.nan))


def contrasts(rows, calendar, tone, sample):
    counts = rows.groupby(level='ym').size().reindex(calendar, fill_value=0).to_numpy()
    up = tone.gt(0).to_numpy() & (counts > 0)
    down = tone.lt(0).to_numpy() & (counts > 0)
    result = {'tone_gap': {}, 'news_mae': {}}
    for price in PRICES:
        actual = rows['actual', price]
        monthly_return = actual.groupby(level='ym').mean().reindex(calendar, fill_value=0).to_numpy()
        result['tone_gap'][price] = (ratio(monthly_return * up, up, sample) -
                                     ratio(monthly_return * down, down, sample))
        delta = (rows['news', price] - actual).abs() - (rows['base', price] - actual).abs()
        loss_sums = delta.groupby(level='ym').sum().reindex(calendar, fill_value=0).to_numpy()
        result['news_mae'][price] = ratio(loss_sums, counts, sample)
    return result


def main():
    wide, calendar, tone = paired_predictions()
    n = len(calendar)
    result = []
    for length in (6, 12, 24):
        # Absent months remain in the calendar with zero observations. The first
        # row gives the observed estimate, the rest share one draw across all contrasts.
        sample = np.vstack([np.arange(n), blocks(n, length, np.random.default_rng(42))])
        records, differences = [], []
        for h, group in wide.groupby(level='h', sort=True):
            values = contrasts(group, calendar, tone, sample)
            observed_months = group.index.get_level_values('ym').unique()
            for metric, estimates in values.items():
                district, matched = (estimates[price] for price in PRICES)
                difference = matched - district
                lo, hi = np.nanquantile(difference[1:], [.025, .975])
                district_lo, district_hi = np.nanquantile(district[1:], [.025, .975])
                matched_lo, matched_hi = np.nanquantile(matched[1:], [.025, .975])
                records.append(dict(h=h, metric=metric, block=length, n_pairs=len(group),
                                    calendar_months=n, observed_months=len(observed_months),
                                    up_months=int(tone.loc[observed_months].gt(0).sum()),
                                    down_months=int(tone.loc[observed_months].lt(0).sum()),
                                    district=district[0], district_lo=district_lo, district_hi=district_hi,
                                    matched=matched[0], matched_lo=matched_lo, matched_hi=matched_hi,
                                    matched_minus_district=difference[0],
                                    lo=lo, hi=hi, valid_draws=np.isfinite(difference[1:]).sum()))
                differences.append(difference)
        contrasts_by_draw = np.column_stack(differences)
        point, draws = contrasts_by_draw[0], contrasts_by_draw[1:]
        complete = draws[np.isfinite(draws).all(axis=1)]
        sd = complete.std(axis=0, ddof=1)
        critical = np.quantile(np.max(abs((complete - point) / sd), axis=1), .95)
        for record, center, radius in zip(records, point, critical * sd):
            result.append(dict(**record, simultaneous_lo=center - radius, simultaneous_hi=center + radius,
                               simultaneous_valid_draws=len(complete)))
    pd.DataFrame(result).to_csv(OUT / 'review_price_definition.csv', index=False)


if __name__ == '__main__':
    main()
