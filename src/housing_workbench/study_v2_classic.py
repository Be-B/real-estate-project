"""Study v2 §11: classic time-series baselines (RQ4) and DBSCAN typology (supplementary).

    python -m housing_workbench.study_v2_classic arima --jobs 8 [--history full]
    python -m housing_workbench.study_v2_classic prophet --jobs 8
    python -m housing_workbench.study_v2_classic analyze
    python -m housing_workbench.study_v2_classic dbscan

docs/study-v2-protocol.md §11 (fixed before results, 5e885c3). Per gu, the monthly KB
apartment sale index log change (×100) is modelled with ARIMA (order by AIC over
p, q ∈ {0..3}, d ∈ {0, 1}, refit at every origin on data through the origin month) and
Prophet (defaults + yearly seasonality); the h = 1 and h = 3 forecasts are the cumulative
sums of the 1..h step forecasts. Origins are the rows of the §5/§8 comparisons
(2020-01..) and, as an auxiliary window, the §9 C2 rows (2016-01..2019-12).

Every comparison is supplementary/exploratory. No LLM, no external API. KB values stay in
git-ignored data/processed; only derived statistics are packaged.
"""

from __future__ import annotations

import argparse
import logging
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_replication as rp
from housing_workbench import study_v2_robustness as rb

PROTOCOL = "docs/study-v2-protocol.md §11"
HORIZONS = (1, 3)
ORDERS = [(p, d, q) for d in (0, 1) for p in range(4) for q in range(4)]
HISTORY_START = {"sample": v2.SAMPLE_START, "full": None}
OUT = v2.OUT
PREDICTIONS = {
    ("arima", "sample"): OUT / "classic_arima_predictions.csv",
    ("arima", "full"): OUT / "classic_arima_full_predictions.csv",
    ("prophet", "sample"): OUT / "classic_prophet_predictions.csv",
    ("prophet", "full"): OUT / "classic_prophet_full_predictions.csv",
}
AUX_RIDGE = OUT / "classic_aux_ridge_predictions.csv"
RESULTS = OUT / "classic_results.json"
DBSCAN_RESULTS = OUT / "classic_dbscan.json"
MIN_SAMPLES = 3
LABELS = {
    "gu_mean": "구별 과거 평균",
    "zero": "0 변화",
    "G0": "G0 릿지(가격만)",
    "F+": "F+ 릿지",
    "S+": "S+ 릿지(설문)",
    "N+": "N+ 릿지(뉴스)",
    "ARIMA": "ARIMA",
    "Prophet": "Prophet",
}
HYPOTHESES = {
    "H4a": {"b": "S+", "a": "ARIMA", "horizon": 3, "family": "holm"},
    "H4b": {"b": "S+", "a": "Prophet", "horizon": 3, "family": "holm"},
    "H4c_h1": {"b": "G0", "a": "ARIMA", "horizon": 1, "family": "보조"},
    "H4c_h3": {"b": "G0", "a": "ARIMA", "horizon": 3, "family": "보조"},
}
DEVIATIONS = [
    "ARIMA·Prophet 계열은 v2 모델 표본과 같은 2014-01부터의 구별 월 로그 변화율(×100)입니다"
    "(§2 '기간' 규칙, 릿지와 같은 정보 창). KB 구 지수는 2002-12부터 있으므로 전체 이력"
    "(2003-01~)으로 적합한 결과를 계획에 없던 민감도로 함께 보고합니다.",
    "ARIMA는 statsmodels ARIMA 기본값(d=0이면 상수 포함, d=1이면 상수 없음, 정상성·가역성 "
    "강제)입니다. d=0과 d=1의 AIC는 같은 계열의 상태공간 우도로 계산돼 그대로 비교했습니다. "
    "최소 AIC 차수가 수렴하지 않거나(ConvergenceWarning·mle_retvals) AIC가 유한하지 않으면 "
    "다음 AIC 차수를 쓰고 그 횟수를 셉니다.",
    "Prophet은 yearly_seasonality=True 외 기본값이며, 예측 구간 표본(uncertainty_samples)은 "
    "점예측에 영향이 없어 0으로 껐습니다. 월 자료라 주·일 계절성은 기본 규칙(auto)으로 꺼집니다.",
    "S+·F+·N+(원점 2020-01~)는 §8에 저장된 예측(좁은 α 격자 logspace(-3,3,13))을, G0·0 변화·"
    "구별 과거 평균은 §5 저장 예측을 그대로 씁니다. §9.4 넓힌 격자 S+(h=3)는 민감도로 보고합니다.",
    "보조 기간(원점 2016-01~2019-12)은 §9 C2 표와 넓힌 α 격자(logspace(-3,6,19))로 G0·F+·S+를 "
    "h=1·3에서 새로 적합했습니다(h=3 F+·S+는 저장된 C2 예측과 일치하는지 확인). 이 기간에는 "
    "뉴스가 없어 N+가 없습니다. 0 변화·구별 과거 평균도 같은 행에서 계산했습니다.",
    "H4c는 방향을 정하지 않은 보고 항목이라 G0 − ARIMA 차이에 양측 DM-HLN p와 단측(G0 개선 "
    "방향) p를 함께 적고 홀름 가족에는 넣지 않습니다.",
    "DBSCAN eps의 3-최근접 거리는 자기 자신을 뺀 세 번째 이웃까지의 거리이고, 무릎점은 "
    "정렬 곡선을 [0,1]로 정규화했을 때 첫 점–끝 점 현에서 가장 먼 점(최대 곡률 근사)입니다. "
    "잡음 구는 상호작용 회귀에서 뺍니다.",
]


# ---------------------------------------------------------------------------- series and keys


def monthly_series(kb_monthly: pd.DataFrame, start: str | None) -> pd.DataFrame:
    """Gu × month table of 100·Δlog KB apartment sale index (gu-level values only)."""
    gu = kb_monthly.loc[kb_monthly.level.eq("gu") & kb_monthly.apt_sale_index.notna()]
    wide = gu.pivot(index="month", columns="gu_code", values="apt_sale_index").sort_index()
    if not (np.diff(v2.month_index(wide.index)) == 1).all():
        raise ValueError("KB 구 지수에 빠진 달이 있습니다.")
    changes = 100 * np.log(wide).diff().iloc[1:]
    return changes.loc[changes.index >= start] if start else changes


def main_keys() -> pd.DataFrame:
    """§8 comparison rows (2020-01 origins): gu, month, horizon, y_true."""
    stored = pd.read_csv(OUT / "robustness_predictions.csv", dtype={"gu_code": str})
    rows = stored.loc[stored.feature_group.eq("S+")]
    return rows[["gu_code", "gu", "month", "horizon", "y_true"]].reset_index(drop=True)


def aux_keys(table: pd.DataFrame) -> pd.DataFrame:
    """§9 C2 rows (origins 2016-01..2019-12) for h = 1 and 3."""
    parts = []
    for horizon in HORIZONS:
        usable = table.complete & table[f"target_{horizon}"].notna()
        rows = table.loc[usable & table.month.between(rp.C2_START, rp.C2_END)]
        part = rows[["gu_code", "gu", "month"]].copy()
        part["horizon"] = horizon
        part["y_true"] = rows[f"target_{horizon}"].to_numpy()
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def load_keys() -> pd.DataFrame:
    c2 = rp.load_tables()["c2"]
    return pd.concat(
        [main_keys().assign(window="main"), aux_keys(c2).assign(window="aux")], ignore_index=True
    )


# ---------------------------------------------------------------------------- forecasters


def arima_forecast(values: np.ndarray, steps: int = max(HORIZONS)) -> dict:
    """Min-AIC ARIMA over ORDERS; fall back down the AIC ranking if the best did not converge."""
    from statsmodels.tools.sm_exceptions import ConvergenceWarning
    from statsmodels.tsa.arima.model import ARIMA

    fits, failed = [], 0
    for order in ORDERS:
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                result = ARIMA(values, order=order).fit()
        except (ValueError, np.linalg.LinAlgError):
            failed += 1
            continue
        converged = bool(result.mle_retvals.get("converged", True)) and not any(
            issubclass(w.category, ConvergenceWarning) for w in caught
        )
        if not np.isfinite(result.aic):
            failed += 1
            continue
        fits.append((float(result.aic), order, converged, result))
    if not fits:
        raise ValueError("모든 ARIMA 차수 적합이 실패했습니다.")
    fits.sort(key=lambda item: (item[0], ORDERS.index(item[1])))
    rank = next((i for i, fit in enumerate(fits) if fit[2]), None)
    chosen = fits[rank if rank is not None else 0]
    path = np.asarray(chosen[3].forecast(steps), float)
    return {
        "path": path,
        "order": chosen[1],
        "aic": chosen[0],
        "fallback_rank": rank if rank is not None else -1,  # -1: none converged, best used
        "nonconverged": sum(not fit[2] for fit in fits),
        "failed": failed,
    }


def prophet_forecast(values: np.ndarray, months, steps: int = max(HORIZONS)) -> dict:
    from prophet import Prophet

    frame = pd.DataFrame({"ds": pd.PeriodIndex(months, freq="M").to_timestamp(), "y": values})
    model = Prophet(yearly_seasonality=True, uncertainty_samples=0).fit(frame)
    future = model.make_future_dataframe(periods=steps, freq="MS", include_history=False)
    return {"path": model.predict(future).yhat.to_numpy(float)}


def _gu_forecasts(method: str, code: str, series: pd.Series, origins: list[str]) -> list[dict]:
    if method == "prophet":
        for name in ("cmdstanpy", "prophet"):
            logging.getLogger(name).setLevel(logging.ERROR)
    series = series.dropna()
    rows = []
    for origin in origins:
        history = series.loc[series.index <= origin]
        if method == "arima":
            out = arima_forecast(history.to_numpy(float))
        else:
            out = prophet_forecast(history.to_numpy(float), history.index)
        row = {"gu_code": code, "month": origin, "n_obs": len(history)}
        for horizon in HORIZONS:
            row[f"pred_{horizon}"] = float(out["path"][:horizon].sum())
        if method == "arima":
            p, d, q = out["order"]
            row.update(p=p, d=d, q=q, aic=out["aic"], fallback_rank=out["fallback_rank"])
            row.update(nonconverged=out["nonconverged"], failed=out["failed"])
        rows.append(row)
    return rows


def run_forecasts(method: str, series: pd.DataFrame, keys: pd.DataFrame, jobs: int):
    from joblib import Parallel, delayed

    origins = keys.groupby("gu_code").month.apply(lambda m: sorted(m.unique()))
    parts = Parallel(n_jobs=jobs)(
        delayed(_gu_forecasts)(method, code, series[code], origins[code]) for code in origins.index
    )
    fitted = pd.DataFrame([row for part in parts for row in part])
    out = keys.merge(fitted, on=["gu_code", "month"], how="left", validate="many_to_one")
    out["y_pred"] = np.where(out.horizon.eq(1), out.pred_1, out.pred_3)
    return out.drop(columns=["pred_1", "pred_3"])


# ---------------------------------------------------------------------------- aux ridge


def aux_ridge(table: pd.DataFrame) -> pd.DataFrame:
    """G0/F+/S+ ridge (wide α grid) plus zero and gu-mean baselines on the C2 rows."""
    groups = {"G0": v2.GROUPS["G0"], "F+": rb.GROUPS["F+"], "S+": rb.GROUPS["S+"]}
    parts = []
    for horizon in HORIZONS:
        spec = {"horizon": horizon, "start": rp.C2_START, "end": rp.C2_END}
        for group, features in groups.items():
            X, y, g, t, usable = rp._arrays(table, features, horizon)
            origins = rp.origins(table, horizon, spec["start"], spec["end"])
            rows, predicted, alpha = rp.expanding_ridge(
                X, y, g, t, usable, origins, horizon, rp.ALPHAS_WIDE
            )
            part = table.iloc[rows][["gu_code", "gu", "month"]].reset_index(drop=True)
            part["y_true"], part["y_pred"], part["alpha"] = y[rows], predicted, alpha
            part["model"], part["feature_group"], part["horizon"] = "ridge", group, horizon
            parts.append(part)
            if group != "G0":
                continue
            means = np.empty(len(rows))
            for origin in np.unique(t[rows]):
                train = usable & (t <= origin - horizon)
                at = t[rows] == origin
                means[at] = v2._group_means(y[train], g[train], len(v2.DISTRICTS))[g[rows][at]]
            for name, values in (("zero", np.zeros(len(rows))), ("gu_mean", means)):
                base = part.assign(y_pred=values, alpha=np.nan, model=name)
                parts.append(base.assign(feature_group="baseline"))
    return pd.concat(parts, ignore_index=True)


# ---------------------------------------------------------------------------- analysis


def _frame(predictions: pd.DataFrame, name: str) -> pd.DataFrame:
    out = predictions[["gu_code", "gu", "month", "horizon", "y_true", "y_pred"]].copy()
    out["model"], out["feature_group"] = "cmp", name
    return out


def collect(window: str, keys: pd.DataFrame, classic: dict, aux: pd.DataFrame | None):
    """All forecasts of one window on the identical (gu, month, horizon) keys."""
    frames = []
    if window == "main":
        base = pd.read_csv(OUT / "predictions_base.csv", dtype={"gu_code": str})
        robust = pd.read_csv(OUT / "robustness_predictions.csv", dtype={"gu_code": str})
        frames += [
            _frame(base.loc[base.model.eq("gu_mean")], "gu_mean"),
            _frame(base.loc[base.model.eq("zero")], "zero"),
            _frame(base.loc[base.model.eq("ridge") & base.feature_group.eq("G0")], "G0"),
        ]
        frames += [_frame(robust.loc[robust.feature_group.eq(g)], g) for g in ("F+", "S+", "N+")]
        wide = pd.read_csv(rp.REAL, dtype={"gu_code": str})
        wide = wide.loc[wide.comparison.eq("R8_S+") & wide.grid.eq("wide")]
        frames.append(_frame(wide.loc[wide.feature_group.eq("S+")], "S+_wide"))
    else:
        frames += [_frame(aux.loc[aux.model.eq(m)], m) for m in ("gu_mean", "zero")]
        ridge = aux.loc[aux.model.eq("ridge")]
        frames += [_frame(ridge.loc[ridge.feature_group.eq(g)], g) for g in ("G0", "F+", "S+")]
    for name, predictions in classic.items():
        frames.append(_frame(predictions.loc[predictions.window.eq(window)], name))
    frame = pd.concat(frames, ignore_index=True)
    frame = frame.loc[frame.horizon.isin(HORIZONS)]
    own = keys.loc[keys.window.eq(window), ["gu_code", "month", "horizon", "y_true"]]
    check = frame.merge(own, on=["gu_code", "month", "horizon"], suffixes=("", "_key"))
    sizes = check.groupby(["feature_group", "horizon"]).size()
    expected = own.groupby("horizon").size()
    for (name, horizon), size in sizes.items():
        if size != expected[horizon]:
            raise ValueError(f"{window} {name} h={horizon}: 행 {size} ≠ {expected[horizon]}")
    if not np.allclose(check.y_true, check.y_true_key):
        raise ValueError(f"{window}: 모델 사이 정답 값이 다릅니다.")
    return check.drop(columns="y_true_key")


def mae_table(frame: pd.DataFrame) -> list[dict]:
    rows = []
    for (name, horizon), part in frame.groupby(["feature_group", "horizon"]):
        error = part.y_pred - part.y_true
        rows.append(
            {
                "model": name,
                "label": LABELS.get(name, name),
                "horizon": int(horizon),
                "rows": int(len(part)),
                "months": int(part.month.nunique()),
                "mae_pp": float(error.abs().mean()),
                "rmse_pp": float((error**2).mean() ** 0.5),
                "hit_rate": float((np.sign(part.y_pred) == np.sign(part.y_true)).mean()),
            }
        )
    return rows


def hypothesis(frame: pd.DataFrame, b: str, a: str, horizon: int) -> dict:
    result = v2.compare(frame, "cmp", b, a, horizon, nested=False)
    result["dm_one_sided_p"] = rp.one_sided_dm_p(result["dm_absolute"])
    for key in ("model", "clark_west", "direction_a", "direction_b", "dm_squared"):
        result.pop(key, None)
    return result


def analyze_window(frame: pd.DataFrame, extra: dict[str, str] | None = None) -> dict:
    tests = {}
    for name, spec in HYPOTHESES.items():
        if spec["a"] in set(frame.feature_group):
            tests[name] = {**hypothesis(frame, spec["b"], spec["a"], spec["horizon"]), **spec}
    holm = [n for n in tests if tests[n]["family"] == "holm"]
    for n, value in zip(holm, v2.holm([tests[n]["dm_one_sided_p"] for n in holm]), strict=True):
        tests[n]["holm_p"] = float(value)
        tests[n]["reject_5pct_holm"] = bool(value < 0.05)
    sensitivity = {}
    for name, (b, a, horizon) in (extra or {}).items():
        if {b, a} <= set(frame.feature_group):
            sensitivity[name] = hypothesis(frame, b, a, horizon)
    return {"mae": mae_table(frame), "tests": tests, "sensitivity": sensitivity}


def arima_summary(predictions: pd.DataFrame) -> dict:
    fits = predictions.drop_duplicates(["window", "gu_code", "month"])
    out = {}
    for window, part in fits.groupby("window"):
        orders = (
            part.assign(
                order=[f"({p},{d},{q})" for p, d, q in zip(part.p, part.d, part.q, strict=True)]
            )
            .order.value_counts()
            .head(8)
        )
        out[window] = {
            "fits": int(len(part)),
            "share_d1": float(part.d.eq(1).mean()),
            "mean_p": float(part.p.mean()),
            "mean_q": float(part.q.mean()),
            "share_white_noise_000": float((part.p.eq(0) & part.d.eq(0) & part.q.eq(0)).mean()),
            "top_orders": {k: int(v) for k, v in orders.items()},
            "fallbacks": int(part.fallback_rank.gt(0).sum()),
            "none_converged": int(part.fallback_rank.lt(0).sum()),
            "fallback_rank_max": int(part.fallback_rank.max()),
            "nonconverged_order_fits": int(part.nonconverged.sum()),
            "failed_order_fits": int(part.failed.sum()),
            "n_obs_range": [int(part.n_obs.min()), int(part.n_obs.max())],
        }
    return out


# ---------------------------------------------------------------------------- DBSCAN


def knee_index(sorted_distances: np.ndarray) -> int:
    """Point of the ascending k-distance curve farthest below the first–last chord."""
    d = np.asarray(sorted_distances, float)
    if len(d) < 3 or d[-1] == d[0]:
        return len(d) - 1
    x = np.linspace(0, 1, len(d))
    y = (d - d[0]) / (d[-1] - d[0])
    return int(np.argmax(x - y))


def dbscan_types(scaled: np.ndarray, min_samples: int = MIN_SAMPLES) -> dict:
    from sklearn.cluster import DBSCAN
    from sklearn.neighbors import NearestNeighbors

    distances, _ = NearestNeighbors(n_neighbors=min_samples + 1).fit(scaled).kneighbors(scaled)
    curve = np.sort(distances[:, min_samples])  # column 0 is the point itself
    knee = knee_index(curve)
    eps = float(curve[knee])
    labels = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(scaled)
    values, counts = np.unique(labels[labels >= 0], return_counts=True)
    sizes = {int(k): int(v) for k, v in zip(values, counts, strict=True)}
    usable = len(sizes) >= 2 and all(v >= 3 for v in sizes.values())
    return {
        "eps": eps,
        "knee_rank": knee,
        "k_distance_curve": curve.tolist(),
        "labels": labels.tolist(),
        "cluster_sizes": sizes,
        "clusters": len(sizes),
        "noise": int((labels < 0).sum()),
        "usable": bool(usable),
    }


def run_dbscan(root: Path = Path(".")) -> dict:
    from sklearn.decomposition import PCA
    from sklearn.metrics import adjusted_rand_score
    from sklearn.preprocessing import StandardScaler

    from housing_workbench import clustering, plan_tests
    from housing_workbench.artifacts import validate_panel

    panel, _ = plan_tests._load_panel(root / "artifacts/seoul-full-news-v1-panel")
    kmeans = clustering.cluster_districts(
        panel, training_end=plan_tests.CLUSTER_TRAINING_END, seed=42
    )
    frame = validate_panel(panel)
    frame = frame.loc[frame.month.le(plan_tests.CLUSTER_TRAINING_END)]
    features, excluded = clustering._district_features(frame)
    features = features.sort_values("gu_code").reset_index(drop=True)
    scaled = StandardScaler().fit_transform(features[clustering.FEATURES].astype(float))
    result = dbscan_types(scaled)
    km = pd.DataFrame(kmeans["assignments"]).set_index("gu_code").loc[features.gu_code]
    labels = np.asarray(result["labels"])
    core = labels >= 0
    pca = PCA(n_components=2, random_state=42).fit(scaled)
    coords = pca.transform(scaled)
    assignments = pd.DataFrame(
        {
            "gu_code": features.gu_code,
            "gu": features.gu,
            "dbscan_label": labels,
            "kmeans_type": km.cluster_name.to_numpy(),
            "pc1": coords[:, 0],
            "pc2": coords[:, 1],
        }
    )
    out = {
        "created_at": v2._now(),
        "protocol": PROTOCOL,
        "features": clustering.FEATURES,
        "training_end": plan_tests.CLUSTER_TRAINING_END,
        "districts": int(len(features)),
        "excluded_districts": excluded,
        "min_samples": MIN_SAMPLES,
        "eps_rule": "3번째 최근접(자기 제외) 거리 정렬 곡선에서 첫·끝 점 현과 가장 먼 점",
        **result,
        "kmeans_k": kmeans["selected_k"],
        "ari_vs_kmeans_all": float(adjusted_rand_score(km.cluster.to_numpy(), labels)),
        "ari_vs_kmeans_non_noise": (
            float(adjusted_rand_score(km.cluster.to_numpy()[core], labels[core]))
            if core.sum() >= 2
            else None
        ),
        "pca_explained_variance_ratio": pca.explained_variance_ratio_.tolist(),
        "assignments": assignments.to_dict(orient="records"),
    }
    if not result["usable"]:
        out["verdict"] = "25개 구에서 DBSCAN은 쓸 만한 유형을 만들지 못함"
        out["rq3_rerun"] = None
        return v2._json_safe(out)
    types = assignments.loc[core, ["gu_code"]].assign(
        cluster_name=[f"D{label}" for label in labels[core]]
    )
    runs = []
    for measure, directory in {
        "lexicon": "artifacts/seoul-full-news-v1-panel",
        "classifier": "artifacts/seoul-newsk-v1-panel",
        "classifier_location": "artifacts/seoul-newskl-v1-panel",
    }.items():
        data, manifest = plan_tests._load_panel(root / directory)
        for horizon in (24, 6):
            test = plan_tests.rq3_interaction_test(
                data, types, horizon=horizon, as_of_month=plan_tests.panel_as_of_month(manifest)
            )
            role = "primary" if (measure, horizon) == ("lexicon", 24) else "sensitivity"
            runs.append({"measure": measure, "role": role, **test})
    out["verdict"] = "잡음이 아닌 군집 2개 이상·각 3개 구 이상: RQ3 상호작용 회귀를 다시 함"
    out["rq3_rerun"] = {"noise_excluded": int((~core).sum()), "runs": runs}
    return v2._json_safe(out)


# ---------------------------------------------------------------------------- stages


def _stage_forecast(args) -> None:
    kb = pd.read_csv(v2.KB_MONTHLY, dtype={"gu_code": str})
    series = monthly_series(kb, HISTORY_START[args.history])
    sample = pd.read_csv(OUT / "model_table.csv", dtype={"gu_code": str}).pivot(
        index="month", columns="gu_code", values="ret_1m"
    )
    common = sample.index.intersection(series.index)
    if not np.allclose(sample.loc[common, series.columns], series.loc[common], equal_nan=True):
        raise ValueError("KB 월 변화율이 v2 모델 표의 ret_1m과 다릅니다.")
    keys = load_keys()
    started = v2._now()
    out = run_forecasts(args.command, series, keys, args.jobs)
    out.to_csv(PREDICTIONS[(args.command, args.history)], index=False)
    print(f"{args.command} {args.history}: {started} → {v2._now()}, {len(out)} rows")


def _load_classic(history: str) -> dict[str, pd.DataFrame]:
    classic = {}
    for method, name in (("arima", "ARIMA"), ("prophet", "Prophet")):
        path = PREDICTIONS[(method, history)]
        if path.exists():
            classic[name] = pd.read_csv(path, dtype={"gu_code": str})
    return classic


def _stage_analyze(args) -> None:
    tables = rp.load_tables()
    keys = load_keys()
    aux = aux_ridge(tables["c2"])
    aux.to_csv(AUX_RIDGE, index=False)
    stored = pd.read_csv(rp.REAL, dtype={"gu_code": str})
    stored = stored.loc[stored.comparison.eq("C2")]
    check = aux.loc[aux.model.eq("ridge") & aux.horizon.eq(3)].merge(
        stored, on=["gu_code", "month", "feature_group"], suffixes=("", "_c2")
    )
    c2_reproduced = bool(len(check) == len(stored) and np.allclose(check.y_pred, check.y_pred_c2))
    classic = _load_classic("sample")
    windows = {}
    for window in ("main", "aux"):
        frame = collect(window, keys, classic, aux)
        extra = {"H4a_wide": ("S+_wide", "ARIMA", 3), "H4b_wide": ("S+_wide", "Prophet", 3)}
        windows[window] = analyze_window(frame, extra if window == "main" else None)
    full = _load_classic("full")
    sensitivity_full = {}
    for window in ("main", "aux"):
        if not full:
            break
        frame = collect(window, keys, {k: v for k, v in full.items()}, aux)
        if window == "main":
            frame = frame.loc[~frame.feature_group.eq("S+_wide")]
        sensitivity_full[window] = analyze_window(frame)
    payload = {
        "created_at": v2._now(),
        "protocol": PROTOCOL,
        "label": "보조·탐색적 (RQ4, 2022 이후는 이미 본 기간)",
        "orders": {"p": [0, 1, 2, 3], "d": [0, 1], "q": [0, 1, 2, 3]},
        "series": "구별 KB 아파트 매매지수 월 로그 변화율 ×100, 2014-01~원점",
        "windows": {
            "main": "원점 2020-01~ (§5·§8 비교와 같은 행)",
            "aux": f"원점 {rp.C2_START}~{rp.C2_END} (§9 C2와 같은 행)",
        },
        "block_seed": v2.SEED,
        "c2_reproduced": c2_reproduced,
        "prophet_status": "실행함" if "Prophet" in classic else "실행하지 못함",
        "arima": arima_summary(classic["ARIMA"]) if "ARIMA" in classic else None,
        "results": windows,
        "sensitivity_full_history": sensitivity_full or None,
        "arima_full_history": arima_summary(full["ARIMA"]) if "ARIMA" in full else None,
        "deviations": DEVIATIONS,
    }
    v2._write_json(RESULTS, payload)
    for window, block in windows.items():
        for name, row in block["tests"].items():
            print(
                window, name, round(row["diff_b_minus_a"], 4), row["ci_95"],
                row["dm_one_sided_p"], row["p_value"], row.get("holm_p"),
            )  # fmt: skip


def _stage_dbscan(args) -> None:
    result = run_dbscan()
    v2._write_json(DBSCAN_RESULTS, result)
    print(result["eps"], result["cluster_sizes"], result["noise"], result["verdict"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_classic")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("arima", "prophet"):
        p = sub.add_parser(name)
        p.add_argument("--jobs", type=int, default=8)
        p.add_argument("--history", choices=sorted(HISTORY_START), default="sample")
    sub.add_parser("analyze")
    sub.add_parser("dbscan")
    args = parser.parse_args(argv)
    stages = {
        "arima": _stage_forecast,
        "prophet": _stage_forecast,
        "analyze": _stage_analyze,
        "dbscan": _stage_dbscan,
    }
    if args.command in ("arima", "prophet") and not 1 <= args.jobs <= 8:
        parser.error("--jobs는 1~8입니다.")
    try:
        stages[args.command](args)
    except (ValueError, FileNotFoundError, ImportError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
