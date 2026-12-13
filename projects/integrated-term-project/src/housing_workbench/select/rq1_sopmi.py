"""06s: RQ1 24-month comparison with the SO-PMI auto-lexicon index, plus a tercile sensitivity (보충 15-1).

Same path as 06x: the 2011 panel, purchase months 2014-01..2024-10, stage 06's own function
(``news_inference.news_direction_test``, unchanged) via ``from_2011.rq1``. The SO-PMI index
(``data/processed/sopmi-v1``, LLM-free, v1 appendix G) is averaged over the 25 districts per month as
stage 06 does. The stage-06 dictionary index through the same path must reproduce stage 06.
Pre-fixed sensitivity (가): keep only the bottom and top thirds of months by index value (window
2014-01..2024-10; cut points from the index alone), middle third dropped; for both indices.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from housing_workbench.select.common import ROOT
from housing_workbench.select.from_2011 import NARROW, agreement, reproduces_stage06, rq1

SOPMI_INDEX = ROOT / "data/processed/sopmi-v1/district_month_index.csv"
KLUE_INDEX = ROOT / "data/processed/news-sentiment-v1/district_month_index.csv"  # 보충 15 추가 (06k)


def sopmi_monthly(path=SOPMI_INDEX) -> pd.Series:
    d = pd.read_csv(path, dtype={"gu_code": str, "month": str})
    return d.groupby("month").news_tone.mean()


def tercile(tone: pd.Series, months) -> tuple[pd.Series, dict]:
    """+1 top third, −1 bottom third, 0 middle (dropped by the sign rule); cut points from the window."""
    window = tone.reindex(months).dropna()
    lo, hi = window.quantile(1 / 3), window.quantile(2 / 3)
    out = pd.Series(np.where(tone >= hi, 1.0, np.where(tone <= lo, -1.0, 0.0)), index=tone.index)
    out[tone.isna()] = np.nan
    return out, {"cut_low": float(lo), "cut_high": float(hi), "window_months": int(len(window)),
                 "top_months": int((window >= hi).sum()), "bottom_months": int((window <= lo).sum())}  # fmt: skip


def run_06s(panel: pd.DataFrame, panel_long: pd.DataFrame, as_of: str, index_path=SOPMI_INDEX,
            name: str = "sopmi") -> tuple[dict, dict]:
    from housing_workbench.integrated.c_events import monthly_tone

    dictionary = monthly_tone(panel)
    dictionary.index = dictionary.index.astype(str)
    sopmi = sopmi_monthly(index_path)
    months = pd.period_range(*NARROW, freq="M").astype(str)
    results, rows = {}, []

    def record(name, r, **extra):
        results[name] = {**r, **extra}
        ci = r.get("block_ci_95") or [None, None]
        rows.append({"analysis": name, "status": r.get("status"), "available_months": r.get("available_months"),
                     "optimistic_months": r.get("positive_months"), "pessimistic_months": r.get("negative_months"),
                     "optimistic_mean_pct": r.get("positive_mean_pct"), "pessimistic_mean_pct": r.get("negative_mean_pct"),
                     "difference_pp": r.get("difference_pp"), "ci_lo": ci[0], "ci_hi": ci[1],
                     "welch_p": r.get("welch_p_naive"), "cohens_d": r.get("cohens_d"),
                     "mann_whitney_p": r.get("mann_whitney_p_naive"),
                     "nonoverlap_blocks": r.get("effective_nonoverlap_blocks"),
                     "reject_h0": r.get("decision", {}).get("reject_h0")})  # fmt: skip

    check = rq1(panel_long, dictionary, as_of, start=NARROW[0])
    record("stage06_dictionary_2014_check", check, reproduces_stage06=reproduces_stage06(check))
    record(f"{name}_2014", rq1(panel_long, sopmi, as_of, start=NARROW[0]),
           agreement_with_stage06_dictionary_index=agreement(sopmi, dictionary, months))  # fmt: skip
    for label, tone in (("dictionary", dictionary), (name, sopmi)):
        t, cuts = tercile(tone, months)
        record(f"{label}_tercile_2014", rq1(panel_long, t, as_of, start=NARROW[0]), cuts=cuts)
    result = {
        "definitions": {
            "outcome": "매수월 t의 서울 월 평균 24개월 뒤 ㎡당 중위가 변동률(06단계와 같음), 2011-01 패널, 매수월 2014-01~2024-10",
            "sentiment": "SO-PMI 자동 사전 지수(data/processed/sopmi-v1, LLM 미사용)의 구·월 값을 달마다 25개 구 평균(06단계와 같은 월 집계). 부호 규칙 > 0 낙관, < 0 비관",
            "tercile": "민감도 (가): 2014-01~2024-10 월 지수 값의 하위·상위 1/3 달만 비교, 가운데 1/3 제외(경계는 지수 값만으로)",
            "test": "06단계 함수(news_inference.news_direction_test)를 바꾸지 않고 호출(from_2011.rq1)",
            "reading": "06단계 결과와 기획안 판정을 바꾸지 않고 나란히 둠. 사후·탐색적. SO-PMI는 사람 검증 없음, 사전 구축 기간(2014~2021)이 RQ1 기간과 겹침",
        },
        "results": results,
    }
    result["definitions"]["index_file"] = str(index_path.relative_to(ROOT))
    return result, {f"rq1_{name}.csv": pd.DataFrame(rows)}
