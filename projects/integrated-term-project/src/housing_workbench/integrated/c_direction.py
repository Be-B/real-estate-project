"""17: direction classification (보충 8), after the direction and event-study analysis's ``33_direction_classification.py``.

Label: h-month change > 0 (zero excluded), h in {1, 3, 6, 12}, district median price (60-85 m2).
Test years 2019-2025, re-fitted every year. Training rows are those whose label is known before the
test year starts: origin + h + publication lag (1 month; 2 months is the sensitivity) < January of
the test year. Models: majority, previous-month trend, logistic regression (C = 1), random forest
(180 trees, min leaf 15, seed 42). Features: market and rate only (B0), plus the news tone (B1).
Metric: balanced accuracy and its difference from the majority rule, with that analysis's paired 12-month
circular block bootstrap (4,000 draws, seed 42).

Correction (보충 8 정정): step 17 takes the features at month t, and the price-based features share
the month-t district median with the label, so its models learn the reversal of noisy monthly
medians; its numbers come from that timing assumption and are not evidence of predictability. Step
17b shifts the 8 market features and the news tone back by the publication lag within each district
(1 month; 2 months as the sensitivity, the same lag as the label rule). Both steps add the flipped
previous-month trend as a baseline.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from housing_workbench.integrated.c_events import BLOCK, REPS, SEED

HORIZONS = (1, 3, 6, 12)
YEARS = range(2019, 2026)
LAGS = (1, 2)
MARKET = [
    "price_per_m2",
    "jeonse_ratio",
    "past1",
    "past3",
    "ret_6m",
    "ret_12m",
    "log_trades",
    "bldg_age",
]
RATE = ["base_rate", "rate_chg"]
FEATURES = {"B0": MARKET + RATE, "B1": MARKET + RATE + ["news_tone"]}
LAGGED = MARKET + ["news_tone"]
ARTEFACT = "변수 시점 가정 때문에 생긴 값(예측력의 근거가 아님, 보충 8 정정)"


def build_frame(panel: pd.DataFrame) -> pd.DataFrame:
    """Features at origin t (the proposal re-run convention) and labels y{h} = 100 x (P[t+h] / P[t] - 1)."""
    frame = panel.sort_values(["gu_code", "month"]).reset_index(drop=True).copy()
    price = frame.set_index(["gu_code", "month"]).price_per_m2
    periods = pd.PeriodIndex(frame.month, freq="M")

    def at(offset: int) -> np.ndarray:
        index = pd.MultiIndex.from_arrays([frame.gu_code, (periods + offset).astype(str)])
        return price.reindex(index).to_numpy()

    for h in HORIZONS:
        frame[f"y{h}"] = 100 * (at(h) / frame.price_per_m2.to_numpy() - 1)
    frame["past1"] = 100 * (frame.price_per_m2.to_numpy() / at(-1) - 1)
    frame["past3"] = 100 * (frame.price_per_m2.to_numpy() / at(-3) - 1)
    frame["log_trades"] = np.log1p(frame.trade_cnt.astype(float))
    return frame


def lag_features(frame: pd.DataFrame, lag: int) -> pd.DataFrame:
    """17b: market features and news tone known ``lag`` months later (shifted within district)."""
    ordinal = pd.Series(pd.PeriodIndex(frame.month, freq="M").asi8, index=frame.index)
    step = ordinal.groupby(frame.gu_code).diff().dropna()
    if not step.eq(1).all():
        raise ValueError("구별 월이 정렬된 연속 월이 아니어서 행 이동으로 시차를 줄 수 없습니다.")
    out = frame.copy()
    out[LAGGED] = frame.groupby("gu_code")[LAGGED].shift(lag)
    return out


def split(frame: pd.DataFrame, h: int, year: int, lag: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Training rows have their label published before the test year; test rows are that year's."""
    y = frame[f"y{h}"]
    known = (pd.PeriodIndex(frame.month, freq="M") + h + lag).astype(str)
    usable = y.notna() & y.ne(0)
    train = frame[usable & (known < f"{year}-01")]
    test = frame[usable & frame.month.str.startswith(str(year))]
    return train, test


def _model(kind: str):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    impute = SimpleImputer(strategy="median", keep_empty_features=True)
    if kind == "logit":
        return make_pipeline(
            impute, StandardScaler(), LogisticRegression(C=1, max_iter=1500, random_state=SEED)
        )
    return make_pipeline(impute, RandomForestClassifier(n_estimators=180, min_samples_leaf=15, max_features=1.0,
                                                        random_state=SEED, n_jobs=4))  # fmt: skip


def predict(frame: pd.DataFrame, lag: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    parts, folds = [], []
    for h in HORIZONS:
        for year in YEARS:
            train, test = split(frame, h, year, lag)
            if test.empty:
                continue
            last_known = (pd.PeriodIndex(train.month, freq="M") + h + lag).max()
            if str(last_known) >= test.month.min():
                raise AssertionError(f"학습 정답이 시험 시작 뒤에 공표됩니다: h={h} {year}")
            target = train[f"y{h}"].gt(0).astype(int)
            rows = test[["gu_code", "month"]].assign(
                h=h, up=test[f"y{h}"].gt(0).astype(int).to_numpy()
            )
            majority = int(target.mean() >= 0.5)
            momentum = (
                test.past1.gt(0).where(test.past1.notna(), bool(majority)).astype(int).to_numpy()
            )
            flipped = (
                (1 - test.past1.gt(0).astype(int))
                .where(test.past1.notna(), majority)
                .astype(int)
                .to_numpy()
            )
            hats = {
                "majority": np.repeat(majority, len(test)),
                "momentum": momentum,
                "momentum_flip": flipped,
            }
            for kind in ("logit", "forest"):
                for group, cols in FEATURES.items():
                    model = _model(kind).fit(train[cols], target)
                    hats[f"{kind}_{group}"] = (model.predict_proba(test[cols])[:, 1] >= 0.5).astype(
                        int
                    )
            parts += [rows.assign(model=name, up_hat=hat) for name, hat in hats.items()]
            folds.append({"h": h, "year": year, "lag": lag, "n_train": len(train), "n_test": len(test),
                          "train_last_label_known": str(last_known), "train_up_share": float(target.mean()),
                          "test_up_share": float(rows.up.mean())})  # fmt: skip
    return pd.concat(parts, ignore_index=True), pd.DataFrame(folds)


def balanced_accuracy(rows: pd.DataFrame) -> float:
    rates = [(rows.up_hat[rows.up.eq(c)] == c).mean() for c in (0, 1) if rows.up.eq(c).any()]
    return float(np.mean(rates))


def paired_vs_majority(pred: pd.DataFrame, h: int, model: str) -> dict:
    """The direction analysis's ``paired_intervals``: per class and month, correct-count differences; same blocks."""
    g = pred[pred.h.eq(h)]
    z = g[g.model.eq(model)].merge(g.loc[g.model.eq("majority"), ["gu_code", "month", "up_hat"]],
                                   on=["gu_code", "month"], suffixes=("", "_ref"), validate="one_to_one")  # fmt: skip
    months = sorted(z.month.unique())
    n = len(months)
    rng = np.random.default_rng(SEED)
    starts = rng.integers(n, size=(REPS, (n + BLOCK - 1) // BLOCK))
    idx = ((starts[:, :, None] + np.arange(BLOCK)) % n).reshape(REPS, -1)[:, :n]
    observed, draws = 0.0, 0.0
    for label in (0, 1):
        q = z[z.up.eq(label)]
        diff = (q.up_hat.eq(label)).astype(int) - (q.up_hat_ref.eq(label)).astype(int)
        c = diff.groupby(q.month).agg(["sum", "size"]).reindex(months, fill_value=0)
        a, b = c["sum"].to_numpy(), c["size"].to_numpy()
        observed += 0.5 * a.sum() / b.sum()
        with np.errstate(all="ignore"):
            draws = draws + 0.5 * a[idx].sum(axis=1) / b[idx].sum(axis=1)
    lo, hi = np.nanquantile(draws, [0.025, 0.975])
    reading = "다수 기준보다 나음" if lo > 0 else "다수 기준보다 나쁨" if hi < 0 else "구분 불가"
    return {
        "delta_vs_majority": float(observed),
        "lo": float(lo),
        "hi": float(hi),
        "months": n,
        "reading": reading,
    }


def run(panel: pd.DataFrame, lagged: bool = False) -> tuple[dict, dict]:
    """``lagged`` False = step 17 (features at t, artefact); True = step 17b (features lagged)."""
    frame = build_frame(panel)
    scores, folds = [], []
    for lag in LAGS:
        pred, fold = predict(lag_features(frame, lag) if lagged else frame, lag)
        folds.append(fold)
        for (h, model), rows in pred.groupby(["h", "model"], sort=False):
            entry = {"lag": lag, "h": h, "model": model, "n": len(rows), "months": rows.month.nunique(),
                     "up_share": float(rows.up.mean()), "balanced_accuracy": balanced_accuracy(rows)}  # fmt: skip
            if model != "majority":
                entry.update(paired_vs_majority(pred, h, model))
            if not lagged:
                entry["note"] = ARTEFACT
            scores.append(entry)
    table = pd.DataFrame(scores)
    result = {
        "definitions": {
            "label": "h개월 뒤 구 중위가 변동률 > 0이면 상승(0은 제외), h = 1, 3, 6, 12",
            "test_years": "2019~2025년, 해마다 다시 학습",
            "training_rows": "기준월 + h + 공표 지연(주 1개월, 민감도 2개월)이 시험 연도 1월보다 이른 행만",
            "models": "다수 기준, 직전 추세(직전 1개월 변동률 > 0), 직전 추세의 반대, 로지스틱(C = 1, 중위값 대체·표준화), 랜덤포레스트(180그루, 잎 최소 15, seed 42)",
            "features": {"B0": FEATURES["B0"], "B1": FEATURES["B1"]},
            "metric": "균형정확도, 다수 기준 대비 차이의 12개월 순환 블록 부트스트랩 4,000회(seed 42, 방향·사건연구 분석의 짝 구간 방식)",
            "feature_timing": (
                "17b: 시장 변수 8개와 뉴스 논조를 구별로 공표 지연(정답과 같은 1개월, 민감도 2개월)만큼 늦춤. 금리 변수는 늦추지 않음"
                if lagged
                else "기준월 t의 값. 가격 변수와 정답이 같은 달의 구 중위가를 함께 써서 월 중위가의 되돌림을 배움: "
                + ARTEFACT
            ),
        },
        "status": "정정한 결과(보충 8 정정)" if lagged else ARTEFACT,
        "scores": scores,
        "folds": pd.concat(folds, ignore_index=True).to_dict("records"),
    }
    return result, {"direction_scores.csv": table, "folds.csv": pd.concat(folds, ignore_index=True)}
