"""유튜브 채널별 분석: 채널마다 전망이 이후 가격 방향과 얼마나 맞았는지 따로 본다 (2026-12-12).

사용자 지시(2026-12-12): 유튜버별로 분리해 분석한다. 누가 시장을 잘 읽고 누가 못 읽는지 보려는 것이다.
사후 분석이다. 전체를 합친 결과(90·94번)를 본 뒤 추가했다.

채널마다 보는 것 (가격 기준 4가지 x 기한 1·3·6·12개월):
  - 적중률, 그리고 같은 달들에서의 '항상 상승'·'직전 추세' 적중률과 그 차이(95% 구간, 월 단위 블록 부트스트랩, seed 42).
    기준선은 그 채널이 영상을 낸 달로만 계산한다. 채널마다 활동 기간이 달라 시장 여건이 다르기 때문이다.
  - 균형 적중률: (오른 달에 상승 전망을 한 비율 + 내린 달에 하락 전망을 한 비율) / 2.
    늘 한쪽만 말하는 채널은 50%가 된다. 시장이 오르기만 한 기간에 '늘 상승'을 말해 얻은 적중률과 실제 구분 능력을 가르려는 지표다.
    50%와의 차이에 95% 구간을 붙인다.
  - 점수와 이후 실제 변화율의 순위 상관(Spearman).
가격 기준: 구 중위가 평균·같은 단지·면적 짝(실거래, 보합 ±1.0% 제외, 90번과 같음), 부동산원 지수·KB 지수(부호만, 94번과 같음).
전망 방향: 점수 +1 이상 상승, -1 이하 하락, 0 보합(보합 전망은 틀린 것으로 센다. 90번과 같음).

입력: reports/youtube_monthly/셀별_가격대조.csv, poc/data/raw/weekly_index/
출력: reports/youtube_monthly/채널별_분석.xlsx, 채널별_분석.csv
실행: poc/.venv/bin/python -I poc/src/95_youtube_by_channel.py
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

POC = Path(__file__).resolve().parents[1]
YT = POC.parent / 'reports/youtube_monthly'

_s = importlib.util.spec_from_file_location('m94', POC / 'src/94_youtube_vs_weekly_index.py')
m94 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(m94)
m90, m66 = m94.m90, m94.m66
MEASURES = ['구 중위가 평균', '같은 단지·면적 짝', '부동산원 지수', 'KB 지수']


def sign_dir(v):
    return '' if pd.isna(v) else 'U' if v > 0 else 'D' if v < 0 else 'N'


def all_rows():
    base = pd.read_csv(YT / '셀별_가격대조.csv', dtype={'ym': str})
    cells = base[['channel', 'ym', 'score', 'pred', 'stance_type']].drop_duplicates(['channel', 'ym'])
    rows = [base[['measure', 'h', 'channel', 'ym', 'score', 'pred', 'stance_type', 'actual', 'actual_dir', 'mom', 'mom_dir']]]
    for name, s in m94.monthly_index().items():
        r = []
        for c in cells.itertuples():
            for h in m66.HORIZONS:
                t2 = m66.add_months(c.ym, h)
                if t2 > m66.FINAL_LAST:
                    continue
                act = m94.change(s, c.ym, t2)
                mom = m94.change(s, m66.add_months(c.ym, -4), m66.add_months(c.ym, -1))
                r.append(dict(measure=name, h=h, channel=c.channel, ym=c.ym, score=c.score, pred=c.pred, stance_type=c.stance_type,
                              actual=act, actual_dir=sign_dir(act), mom=mom, mom_dir=sign_dir(mom)))
        rows.append(pd.DataFrame(r))
    return pd.concat(rows, ignore_index=True), cells


def balanced(d, h, rng):
    """균형 적중률과 50% 대비 차이의 95% 구간."""
    d = d[d.actual_dir.isin(['U', 'D'])]
    up, dn = d[d.actual_dir == 'U'], d[d.actual_dir == 'D']
    if len(up) == 0 or len(dn) == 0:
        return dict(오른달_수=len(up), 내린달_수=len(dn), 오른달에_상승전망_pct=round(100 * (up.pred == 'U').mean(), 1) if len(up) else None,
                    내린달에_하락전망_pct=round(100 * (dn.pred == 'D').mean(), 1) if len(dn) else None, 균형적중률_pct=None, 균형_lo=None, 균형_hi=None, 균형_판정='판단 불가')
    x = d.assign(a=((d.actual_dir == 'U') & (d.pred == 'U')).astype(int), b=(d.actual_dir == 'U').astype(int),
                 c=((d.actual_dir == 'D') & (d.pred == 'D')).astype(int), e=(d.actual_dir == 'D').astype(int))
    per = x.groupby('ym')[['a', 'b', 'c', 'e']].sum()
    rows = {m: per.loc[m].to_numpy(dtype=float) for m in per.index}
    stat = lambda s: 0.5 * (s[0] / s[1] + s[2] / s[3]) - 0.5 if s[1] > 0 and s[3] > 0 else np.nan
    lo, hi, _ = m66.block_boot(rows, stat, max(h, 3), rng)
    ba = 0.5 * ((up.pred == 'U').mean() + (dn.pred == 'D').mean())
    return dict(오른달_수=len(up), 내린달_수=len(dn), 오른달에_상승전망_pct=round(100 * (up.pred == 'U').mean(), 1), 내린달에_하락전망_pct=round(100 * (dn.pred == 'D').mean(), 1),
                균형적중률_pct=round(100 * ba, 1), 균형_lo=None if pd.isna(lo) else round(100 * (lo + 0.5), 1), 균형_hi=None if pd.isna(hi) else round(100 * (hi + 0.5), 1),
                균형_판정='판단 불가' if pd.isna(lo) or min(len(up), len(dn)) < m66.MIN_UNITS else '50%보다 높음' if lo > 0 else '50%보다 낮음' if hi < 0 else '구분 불가')


def main():
    d, cells = all_rows()
    order = [c for c in m90.CH_ORDER if c in set(cells.channel)]
    res = []
    for sample, sub in (('점수 있는 달 전부', d), ('직접 전망만', d[d.stance_type == '직접 전망'])):
        rng = np.random.default_rng(m66.SEED)
        for ch in order:
            for mname in MEASURES:
                for h in m66.HORIZONS:
                    x = sub[(sub.channel == ch) & (sub.measure == mname) & (sub.h == h)]
                    c = m90.compare(x, rng, h)
                    if not c:
                        continue
                    res.append(dict(표본=sample, 채널=ch, 가격기준=mname, h=h, 첫달=x.ym.min(), 끝달=x.ym.max(), **c, **balanced(x, h, rng)))
    res = pd.DataFrame(res)
    res.to_csv(YT / '채널별_분석.csv', index=False, encoding='utf-8-sig')

    main3 = res[(res.표본 == '점수 있는 달 전부') & (res.h == 3)]
    def wide(col):
        return main3.pivot(index='채널', columns='가격기준', values=col).reindex(order)[MEASURES]
    summary = pd.DataFrame({'채널': order}).set_index('채널')
    first = main3[main3.가격기준 == '부동산원 지수'].set_index('채널')
    summary['달'] = first.셀
    summary['상승전망'] = first.상승전망
    summary['하락전망'] = first.하락전망
    for mname in MEASURES:
        g = main3[main3.가격기준 == mname].set_index('채널')
        summary[f'{mname}: 적중률'] = g.유튜브_pct
        summary[f'{mname}: 항상상승'] = g.항상상승_pct
        summary[f'{mname}: 항상상승 대비'] = g.항상상승_판정
        summary[f'{mname}: 직전추세'] = g.직전추세_pct
        summary[f'{mname}: 직전추세 대비'] = g.직전추세_판정
        summary[f'{mname}: 균형적중률'] = g.균형적중률_pct
        summary[f'{mname}: 균형 판정'] = g.균형_판정
        summary[f'{mname}: 순위상관'] = g.점수_실제변화_Spearman
    summary = summary.reset_index()

    guide = pd.DataFrame({'항목': ['이 파일', '사후 분석', '적중률', '항상 상승 / 직전 추세', '균형 적중률', '순위상관', '판정', '여러 번 비교한 점', '활동 기간', '주의'],
                          '설명': ['유튜브 채널마다 전망이 이후 서울 아파트 가격 방향과 얼마나 맞았는지 따로 본 결과. 첫 시트는 3개월 기한 요약이다.',
                                 '전체를 합친 결과를 본 뒤 추가한 분석이다.',
                                 '전망 방향(점수 +1 이상 상승, -1 이하 하락)과 h개월 뒤 실제 방향이 같은 달의 비율. 보합 전망(0점)은 틀린 것으로 센다.',
                                 '같은 달들에서 매번 "오른다"고 했을 때와 "직전 3개월 방향이 이어진다"고 했을 때의 적중률. 채널이 영상을 낸 달로만 계산했다.',
                                 '(오른 달에 상승 전망을 한 비율 + 내린 달에 하락 전망을 한 비율) / 2. 늘 한쪽만 말하면 50%가 된다. 시장을 구분해 말했는지를 보는 지표다.',
                                 '점수(-2 ~ +2)와 이후 실제 변화율의 Spearman 순위 상관. 양수면 점수가 높을 때 더 올랐다는 뜻이다.',
                                 '차이의 95% 구간이 0(균형 적중률은 50%)을 포함하면 "구분 불가". "구분 불가"는 능력이 없다는 뜻이 아니라 이 자료로는 가를 수 없다는 뜻이다. 달이 5개 미만이면 "판단 불가".',
                                 '채널 9~16곳을 가격 기준 4가지로 각각 비교했다. 한두 곳이 우연히 좋거나 나쁘게 나올 수 있다. 네 가격 기준에서 같은 방향인지를 함께 봐야 한다.',
                                 '채널마다 활동 기간이 다르다. 2022년 하락기를 포함하지 않는 채널은 "내린 달"이 적어 균형 적중률을 믿기 어렵다.',
                                 '채점은 AI가 했다(월 1편의 대표 영상). 상관관계이며 인과가 아니다. 한 달에 한 편만 보았으므로 채널의 모든 발언을 대표하지 않는다.']})
    with pd.ExcelWriter(YT / '채널별_분석.xlsx', engine='openpyxl') as xw:
        summary.to_excel(xw, sheet_name='채널별 요약(3개월)', index=False)
        guide.to_excel(xw, sheet_name='읽는 법', index=False)
        res[res.표본 == '점수 있는 달 전부'].to_excel(xw, sheet_name='전체 결과', index=False)
        res[res.표본 == '직접 전망만'].to_excel(xw, sheet_name='직접 전망만', index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = 'B2'
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 15
        xw.book['읽는 법'].column_dimensions['B'].width = 130
    pd.set_option('display.width', 300)
    cols = ['채널', '가격기준', '셀', '상승전망', '하락전망', '실제상승', '실제하락', '유튜브_pct', '항상상승_pct', '항상상승_차이_pp', '항상상승_lo', '항상상승_hi', '항상상승_판정', '직전추세_pct', '직전추세_판정',
            '오른달에_상승전망_pct', '내린달에_하락전망_pct', '균형적중률_pct', '균형_lo', '균형_hi', '균형_판정', '점수_실제변화_Spearman']
    print(main3[cols].to_string(index=False))


if __name__ == '__main__':
    main()
