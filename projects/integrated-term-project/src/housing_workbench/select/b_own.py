"""b_own_data: the 12b rules on the loss-pattern analysis's own district-month table (보충 9 item 2),
and the two README values of that analysis that have no code (보충 9 추가).

Rules (``04_매수손해패턴분석.ipynb``): always buy, always wait, conventional (jeonse ratio at or
above that analysis's threshold 0.69), and its three-warning rule (jeonse ratio below the previous
36-month mean with at least 6 months, base rate above 6 months earlier, 6-month price rise above
10%; wait if 2 or more). Costs: that notebook's own formula (2 x (rate + 1.5) x (1 - jeonse ratio)
+ acquisition tax on the buy side only + 0.4 + 0.3) and the common C1. Signal timing L = 0 and 1.
README values (``02_분석.ipynb`` definitions): H2 interval and H3 (high-price vs other clusters),
row-level as the README did and month-level with a block bootstrap. This does not replace that
analysis's own results.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.integrated.b_groups import (
    labelled_month_bootstrap,
    paired_month_bootstrap,
    row_level,
    summarize,
)
from housing_workbench.proposal_run.rule_comparison import add_costs, evaluate
from housing_workbench.select.rules_lagged import flatten

DATA = "data/모델데이터.csv"
RULES_CSV = "outputs/loss_pattern/rule_comparison.csv"
SPREAD = 1.5
LAGS = (0, 1)
README = {
    "H2": {"difference": -5.1, "ci_95": [-7.1, -3.1], "p": "p<0.001", "d": 0.32},
    "H3": {"difference": 2.5, "ci_95": [0.7, 4.3], "p": 0.007, "d": 0.13},
}


def load(b_dir: Path) -> pd.DataFrame:
    d = pd.read_csv(b_dir / DATA, encoding="utf-8-sig")
    d["month"] = pd.PeriodIndex(d["계약년월"].astype(str), freq="M").astype(str)
    d = d.sort_values(["구", "month"]).reset_index(drop=True)
    step = (
        pd.Series(pd.PeriodIndex(d.month, freq="M").asi8)
        .groupby(d["구"].to_numpy())
        .diff()
        .dropna()
    )
    if not step.eq(1).all():
        raise ValueError("구별 월이 연속되지 않습니다.")
    return d


def threshold_from_outputs(b_dir: Path) -> float:
    """The conventional threshold as that analysis recorded it (rule label '통념: 전세가율≥0.69')."""
    table = pd.read_csv(b_dir / RULES_CSV, encoding="utf-8-sig")
    found = {
        float(m.group(1)) for r in table["규칙"] if (m := re.search(r"전세가율≥([0-9.]+)", str(r)))
    }
    if len(found) != 1:
        raise ValueError(f"통념 임계를 하나로 찾지 못했습니다: {found}")
    return found.pop()


def own_cost(price, rate, ratio, spread: float = SPREAD) -> np.ndarray:
    """``cost_pct`` of notebook 04 (cell 5): interest + buy-side acquisition tax + 0.4 + 0.3."""
    price84 = np.asarray(price, float) * 84
    acq = np.where(price84 <= 60000, 1.1, np.where(price84 <= 90000, 2.2, 3.3))
    return 2 * (np.asarray(rate, float) + spread) * (1 - np.asarray(ratio, float)) + acq + 0.4 + 0.3


def signals(d: pd.DataFrame) -> pd.DataFrame:
    """Notebook-04 warning inputs per district-month (computed within each district)."""
    g = d.groupby("구")
    out = pd.DataFrame(index=d.index)
    out["J36"] = g["전세가율"].transform(lambda x: x.shift(1).rolling(36, min_periods=6).mean())
    out["rate6"] = d["기준금리"] - g["기준금리"].shift(6)
    out["mom6"] = (d["중위면적당가격"] / g["중위면적당가격"].shift(6) - 1) * 100
    return out


def frame(d: pd.DataFrame, lag: int) -> tuple[pd.DataFrame, dict]:
    """Rows with a 24-month change and every signal; price-based signals taken at t - lag."""
    s = signals(d)

    def lagged(x: pd.Series) -> pd.Series:
        return x.groupby(d["구"]).shift(lag) if lag else x

    ratio_sig, j36, mom6 = lagged(d["전세가율"]), lagged(s["J36"]), lagged(s["mom6"])
    f = pd.DataFrame({
        "gu_code": d["구"], "month": d["month"], "y_true": d["ret_24m"],
        "price_per_m2": d["중위면적당가격"], "jeonse_per_m2": d["중위면적당전세가"],
        "base_rate": d["기준금리"], "jeonse_ratio_t": d["전세가율"], "jeonse_ratio": ratio_sig,
        "J36": j36, "mom6": mom6, "rate6": s["rate6"],
    })  # fmt: skip
    need = [
        "y_true",
        "price_per_m2",
        "jeonse_per_m2",
        "base_rate",
        "jeonse_ratio_t",
        "jeonse_ratio",
        "J36",
        "mom6",
        "rate6",
    ]
    keep = f[need].notna().all(axis=1) & f.jeonse_per_m2.gt(0)
    f = f.loc[keep].copy()
    f["warnings"] = (
        (f.jeonse_ratio < f.J36).astype(int) + (f.rate6 > 0).astype(int) + (f.mom6 > 10).astype(int)
    )
    f = add_costs(f)
    f["B_own"] = own_cost(f.price_per_m2, f.base_rate, f.jeonse_ratio_t)
    info = {"lag": lag, "rows": int(len(f)), "rows_dropped": int((~keep).sum()),
            "first_month": f.month.min(), "last_month": f.month.max(), "months": int(f.month.nunique())}  # fmt: skip
    return f.reset_index(drop=True), info


def find_2011_table(b_dir: Path) -> dict:
    """Any district-month CSV in that folder whose months start in 2011."""
    checked = []
    for path in sorted(b_dir.rglob("*.csv")):
        try:
            head = pd.read_csv(path, nrows=0, encoding="utf-8-sig")
        except (UnicodeDecodeError, pd.errors.ParserError):
            continue
        cols = set(head.columns)
        if {"구", "계약년월"} <= cols:
            months = pd.read_csv(path, usecols=["계약년월"], encoding="utf-8-sig")["계약년월"]
            checked.append(
                {
                    "file": str(path.relative_to(b_dir)),
                    "first": int(months.min()),
                    "last": int(months.max()),
                }
            )
    hit = [c for c in checked if c["first"] <= 201112]
    return {"district_month_tables": checked, "starting_2011": hit,
            "status": "있음" if hit else "없음: 2011년부터의 구×월 표가 그 폴더에 없어 2014-01 이후 표만 씁니다(04 노트북의 원자료 xlsx·정제 csv가 폴더에 없음)."}  # fmt: skip


def notebook02(d: pd.DataFrame) -> pd.DataFrame:
    """Cell 1 of ``02_분석.ipynb``: forward 12-month change and rate regime (pd.cut, right-closed)."""
    df = d.copy()
    later = (pd.PeriodIndex(df.month, freq="M") + 12).astype(str)
    price = df.set_index(["구", "month"])["중위면적당가격"]
    future = price.reindex(pd.MultiIndex.from_arrays([df["구"], later])).to_numpy()
    df["ret_12m_fwd"] = (future - df["중위면적당가격"]) / df["중위면적당가격"] * 100
    df["금리국면"] = pd.cut(
        df["금리변동_12m"], bins=[-99, -0.01, 0.01, 99], labels=["인하기", "동결기", "인상기"]
    )
    return df


def clusters(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Cell 6: district profile (mean price, mean jeonse ratio, SD of ret_24m, mean trades),
    standardised, K = 2..6 by silhouette, KMeans(random_state=42, n_init=10)."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    from sklearn.preprocessing import StandardScaler

    prof = df.groupby("구").agg(평균가격=("중위면적당가격", "mean"), 평균전세가율=("전세가율", "mean"),
                               평균변동폭=("ret_24m", "std"), 평균거래건수=("거래건수", "mean")).reset_index()  # fmt: skip
    x = StandardScaler().fit_transform(
        prof[["평균가격", "평균전세가율", "평균변동폭", "평균거래건수"]]
    )
    sil = {k: round(silhouette_score(x, KMeans(n_clusters=k, random_state=42, n_init=10).fit_predict(x)), 3)
           for k in range(2, 7)}  # fmt: skip
    best = max(sil, key=sil.get)
    prof["군집"] = KMeans(n_clusters=best, random_state=42, n_init=10).fit_predict(x)
    top = prof.groupby("군집")["평균가격"].mean().idxmax()
    info = {"silhouette": sil, "best_k": best, "high_price_cluster": int(top),
            "high_price_districts": sorted(prof.loc[prof["군집"].eq(top), "구"]),
            "other_districts": int(prof["군집"].ne(top).sum()),
            "target_information": "군집 특성 '평균변동폭'은 전 기간 ret_24m(목표 변수)의 표준편차입니다(셀 6). 목표 변수의 정보가 군집에 들어갑니다."}  # fmt: skip
    return prof[["구", "군집"]].assign(high=lambda p: p["군집"].eq(top)), info


def readme_values(d: pd.DataFrame) -> dict:
    df = notebook02(d)
    sub2 = df.dropna(subset=["ret_12m_fwd", "금리국면"])
    up, flat = (
        sub2.loc[sub2["금리국면"].eq("인상기"), "ret_12m_fwd"],
        sub2.loc[sub2["금리국면"].eq("동결기"), "ret_12m_fwd"],
    )
    h2_row = row_level(up, flat)
    h2_row["cohens_d_notebook_sign"] = -h2_row["cohens_d"]  # notebook: (flat - rising) / pooled SD
    m = sub2.groupby("month").agg(
        v=("ret_12m_fwd", "mean"), reg=("금리국면", "first"), n=("금리국면", "nunique")
    )
    if not m.n.eq(1).all():
        raise ValueError("같은 달에 금리 국면이 둘 이상입니다.")
    labels = m.reg.astype(str).to_numpy()
    boot, skipped = labelled_month_bootstrap(m.v.to_numpy(), labels, 12, "인상기", "동결기")
    h2_month = summarize(
        m.v.to_numpy()[labels == "인상기"], m.v.to_numpy()[labels == "동결기"], boot, 12, len(m)
    )
    h2_month["bootstrap_draws_skipped"] = skipped
    h2_month["months_by_regime"] = {
        r: int((labels == r).sum()) for r in ("인상기", "동결기", "인하기")
    }

    prof, cinfo = clusters(df)
    df3 = df.merge(prof[["구", "high"]], on="구").dropna(subset=["ret_24m"])
    hi, lo = df3.loc[df3.high, "ret_24m"], df3.loc[~df3.high, "ret_24m"]
    h3_row = row_level(hi, lo)
    mm = df3.groupby(["month", "high"]).ret_24m.mean().unstack().reindex(columns=[True, False])
    boot3, skipped3 = paired_month_bootstrap(mm[True].to_numpy(), mm[False].to_numpy(), 24)
    h3_month = summarize(
        mm[True].dropna().to_numpy(), mm[False].dropna().to_numpy(), boot3, 24, len(mm)
    )
    h3_month["bootstrap_draws_skipped"] = skipped3
    return {
        "H2": {"groups": "인상기(12개월 금리 변화 > 0.01) − 동결기(−0.01 초과 0.01 이하), 12개월 뒤 변동률. 노트북 셀 1·10의 정의(pd.cut 오른쪽 닫힘)",
               "readme": README["H2"], "row_level_as_readme": h2_row, "month_level": h2_month},
        "H3": {"groups": "고가 군집 − 나머지 군집, 24개월 뒤 변동률(ret_24m). 노트북 셀 6의 군집 그대로",
               "clustering": cinfo, "readme": README["H3"], "row_level_as_readme": h3_row,
               "month_level": h3_month},
        "row_level_note": "행 단위 구간은 README와 같은 정규 근사(차이 ± 1.96 × 표준오차)이고 같은 달 25개 구를 독립으로 봅니다.",
        "month_level_note": "같은 달의 구를 집단별 월 평균 하나로 모은 뒤 Welch와 이동 블록 부트스트랩(H3 24개월, H2 12개월, 2,000회, seed 42).",
    }  # fmt: skip


def cross_check(values: dict, numbers_json: Path | None) -> dict | None:
    """Row-level H2 against the executed copy of notebook 02 (``_numbers.json``), if given."""
    if numbers_json is None or not numbers_json.exists():
        return None
    ref = json.loads(numbers_json.read_text(encoding="utf-8"))["rowlevel"]["H2"]
    mine = values["H2"]["row_level_as_readme"]
    return {"source": "보충 7 실행본의 _numbers.json(공개 전 사본)", "H2_difference": [ref["diff"], mine["difference"]],
            "H2_p": [ref["p"], mine["welch_p"]], "H2_d": [ref["d"], mine["cohens_d_notebook_sign"]],
            "match": bool(math.isclose(ref["diff"], mine["difference"], abs_tol=1e-9)
                          and math.isclose(ref["d"], mine["cohens_d_notebook_sign"], abs_tol=1e-9))}  # fmt: skip


def run(b_dir: Path, numbers_json: Path | None = None) -> tuple[dict, dict]:
    d = load(b_dir)
    threshold = threshold_from_outputs(b_dir)
    rows, infos, results = [], [], {}
    for lag in LAGS:
        f, info = frame(d, lag)
        infos.append(info)
        res = {"costs": {c: evaluate(f, c, threshold, False) for c in ("B_own", "C1")}}
        results[str(lag)] = res
        rows += flatten(res, lag=lag)
    values = readme_values(d)
    table = pd.DataFrame(rows)
    result = {
        "not_a_replacement": "이 계산은 매수 손해 패턴 분석의 원래 결과를 대체하지 않습니다. 그 분석의 자료에서도 같은 읽기가 나오는지 보는 용도입니다.",
        "data": {"file": DATA, "first_month": d.month.min(), "last_month": d.month.max(), "districts": int(d["구"].nunique()),
                 "columns": list(d.columns[:15])},
        "table_2011": find_2011_table(b_dir),
        "conventional_threshold": {"value": threshold, "source": f"{RULES_CSV}의 규칙 이름('통념: 전세가율≥…')",
                                   "notebook": "04 노트북 셀 15: j_med = 학습 구간(2011.07~2017.12) 전세가율 중앙값. 그 학습 표가 폴더에 없어 기록된 반올림 값 0.69를 씀"},
        "costs": {"B_own": "04 노트북 셀 5 cost_pct: 2 × (기준금리 + 1.5) × (1 − 전세가율) + 취득세(매수 쪽에만, 84㎡ 가격 6억 이하 1.1, 9억 이하 2.2, 초과 3.3) + 보유세 0.4 + 중개 0.3",
                  "C1": "12b의 C1(손익분기 + 0.4 + 0.3, 취득세는 양쪽이 내므로 제외)"},
        "rules": {"R0": "항상 매수", "R1": "항상 대기", "R2": f"전세가율[t−L] ≥ {threshold}", "R3": "모델 없음",
                  "R4": "경고 2개 이상이면 대기: 전세가율[t−L] < 그 앞 36개월 평균(6개월 이상), 기준금리[t] − 기준금리[t−6] > 0, 가격[t−L]/가격[t−L−6] − 1 > 10%"},
        "sample": infos,
        "interval": "규칙 − 항상 매수의 월 평균 차이, 24개월 이동 블록 부트스트랩 2000회 seed 42(12b와 같은 함수)",
        "results": results,
        "readme_values_without_code": values,
        "cross_check_executed_notebook": cross_check(values, numbers_json),
    }  # fmt: skip
    return result, {"rules.csv": table}
