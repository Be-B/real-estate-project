"""18: out-of-sample check of the news tone (보충 8), after the direction and event-study analysis's ``63_news_oos_2020.py``.

For each evaluation origin t from 2023-01, change_k(s) (Seoul mean of district t->t+k changes,
district median price) is regressed on the tone with OLS over training origins s from 2020-01 with
s + k + 1 <= t (the outcome must be published, one month after it ends: 보충 8 adds this lag to the
reference's s + k <= t). The prediction a + b * tone_t is compared with the training mean (naive). Loss difference
d_t = |actual - naive| - |actual - model| (positive favours the model); mean d with a 12-month
circular block bootstrap (4,000, seed 42); Diebold-Mariano (HAC, maxlags = k); Holm over all rows.
Verdict (that analysis's rule): lower > 0 통했다, upper < 0 나빠졌다, otherwise 구분 불가. k = 4 is post hoc.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from housing_workbench.integrated.c_events import BLOCK, SEED, blocks
from housing_workbench.integrated.prices import district_change, seoul

TRAIN_START = pd.Period("2020-01", freq="M")
EVAL_START = pd.Period("2023-01", freq="M")
LAG = 1
KS = {1: "사전", 3: "사전", 6: "사전", 12: "사전", 4: "사후 지정"}


def change_series(price: pd.DataFrame, k: int) -> pd.Series:
    origins = pd.period_range(TRAIN_START, price.index.max() - k, freq="M")
    return pd.Series(seoul(district_change(price, origins, k))[0], index=origins)


def expanding(
    tone: pd.Series, change: pd.Series, k: int, last: pd.Period, lag: int = LAG
) -> pd.DataFrame:
    import statsmodels.api as sm

    rows = []
    for t in pd.period_range(EVAL_START, last - k, freq="M"):
        if pd.isna(tone.get(t)) or pd.isna(change.get(t)):
            continue
        s = pd.period_range(TRAIN_START, t - k - lag, freq="M")
        train = pd.DataFrame({"tone": tone.reindex(s), "y": change.reindex(s)}).dropna()
        fit = sm.OLS(train.y, sm.add_constant(train.tone)).fit()
        a, b = fit.params["const"], fit.params["tone"]
        last_known = train.index.max() + k + lag
        if last_known > t:
            raise AssertionError(f"학습 정답이 평가 시점 뒤에 공표됩니다: {t} {last_known}")
        rows.append({"t": str(t), "n_train": len(train), "train_last_origin": str(train.index.max()),
                     "train_last_known": str(last_known), "tone": float(tone[t]), "a": a, "b": b,
                     "pred": a + b * tone[t], "naive": float(train.y.mean()), "actual": float(change[t])})  # fmt: skip
    return pd.DataFrame(rows)


def score(p: pd.DataFrame, k: int) -> dict:
    import statsmodels.api as sm
    from scipy import stats

    e_m, e_n = (p.actual - p.pred).abs(), (p.actual - p.naive).abs()
    d = (e_n - e_m).to_numpy()
    idx = blocks(len(d), BLOCK, np.random.default_rng(SEED))
    lo, hi = np.quantile(d[idx].mean(1), [0.025, 0.975])
    dm = sm.OLS(d, np.ones(len(d))).fit(cov_type="HAC", cov_kwds={"maxlags": k})
    verdict = "통했다" if lo > 0 else "나빠졌다" if hi < 0 else "구분 불가"
    agree = ((np.sign(p.pred - p.naive) == np.sign(p.actual - p.naive))
             & (p.pred != p.naive) & (p.actual != p.naive))  # fmt: skip
    return {
        "n_eval": len(p),
        "eval_start": p.t.iloc[0],
        "eval_end": p.t.iloc[-1],
        "mae_model": float(e_m.mean()),
        "mae_naive": float(e_n.mean()),
        "mae_ratio": float(e_m.mean() / e_n.mean()),
        "mean_d": float(d.mean()),
        "d_lo": float(lo),
        "d_hi": float(hi),
        "dm_p": float(dm.pvalues[0]),
        "dm_p_t": float(2 * stats.t.sf(abs(dm.tvalues[0]), len(d) - 1)),
        "sign_agree": float(agree.mean()),
        "b_neg_share": float((p.b < 0).mean()),
        "b_first": float(p.b.iloc[0]),
        "b_last": float(p.b.iloc[-1]),
        "verdict": verdict,
    }


def verdict_reading(row: dict) -> str:
    """Verdict with the Holm-adjusted DM p; a bootstrap-only verdict is said to be one (보충 8 정정)."""
    text = f"{row['verdict']} (Holm DM p {row['dm_p_holm']:.2f}, 평가 {row['n_eval']}개월)"
    if row["verdict"] != "구분 불가" and row["dm_p_holm"] >= 0.05:
        text = f"{row['verdict']}: 부트스트랩 구간만 0 밖 (Holm DM p {row['dm_p_holm']:.2f}, 평가 {row['n_eval']}개월)"
    return text


def run(price: pd.DataFrame, tone: pd.Series) -> tuple[dict, dict]:
    from statsmodels.stats.multitest import multipletests

    last = price.index.max()
    preds, scores = [], []
    for k, role in KS.items():
        p = expanding(tone, change_series(price, k), k, last)
        preds.append(p.assign(k=k, k_role=role))
        scores.append({"k": k, "k_role": role, **score(p, k)})
    table = pd.DataFrame(scores)
    table["dm_p_holm"] = multipletests(table.dm_p, method="holm")[1]
    table["verdict_reading"] = [verdict_reading(r) for r in table.to_dict("records")]
    result = {
        "definitions": {
            "signal": "기획안 재현 분석의 월별 뉴스 논조(06단계와 같은 월 평균)",
            "price": "구 중위가(60~85㎡, 14단계 A), 서울 = 구별 t→t+k 변동률의 구 평균",
            "training": f"기준월 s ≥ {TRAIN_START}, s + k + {LAG} ≤ t (정답 공표 지연 1개월, 보충 8)",
            "evaluation": f"t = {EVAL_START} ~ 마지막 가격 월 − k",
            "loss_difference": "d = |실제 − 학습 평균| − |실제 − 모형| (양수면 모형이 나음)",
            "interval": "평균 d의 12개월 순환 블록 부트스트랩 4,000회, seed 42",
            "verdict": "구간 하한 > 0 통했다, 상한 < 0 나빠졌다, 그 밖 구분 불가(방향·사건연구 분석의 규칙)",
            "holm": "행 전체(k = 1, 3, 6, 12, 4)의 DM p값에 Holm 보정",
            "verdict_reading": "판정 옆에 Holm 보정 DM p와 평가 월 수를 적음. 부트스트랩 구간만 0 밖이면 그렇다고 적음(보충 8 정정)",
            "k4": "k = 4는 앞선 분석이 표본 전체를 보고 고른 값이므로 사후 지정",
        },
        "scores": table.to_dict("records"),
    }
    files = {
        "news_oos_scores.csv": table,
        "news_oos_predictions.csv": pd.concat(preds, ignore_index=True),
    }
    return result, files
