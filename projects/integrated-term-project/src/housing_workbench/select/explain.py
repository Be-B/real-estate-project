"""09s SHAP and 03t STL seasonal decomposition (보충 14, post hoc, exploratory).

09s: TreeSHAP on the frozen stage-10 holdout fit of XGBoost B1 (24 months, test origins
2022-01–2024-10). The refit MAE and the stored stage-09 top-10 |SHAP| are checked first. The
loss-pattern notebook 02 XGBoost (no news variables) is refit from its own data as a secondary.

03t: STL (period 12, robust) on 100·log of the KB Seoul apartment sale index, the monthly median
of the 25 districts' price per m² and the Seoul trade count (2014-01–2026-10); seasonal swing
compared with 1-, 3- and 24-month changes. No KB index level is written out.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.proposal_run import config as frozen
from housing_workbench.select.common import PUBLISHED, ROOT

NEWS = tuple(frozen.NEWS_COLUMNS)
TOP10_TOLERANCE = 1e-6
MAE_TOLERANCE = 1e-6
NB02_MAE = 43.98  # rerun value of notebook 02 (results/notebook02_executed/rerun_summary.json)
NB02_TOLERANCE = 0.01
NB02_FEATURES = ["전세가율", "기준금리", "금리변동_12m", "거래건수", "중위건축연수", "ret_6m",
                 "ret_12m", "계약월", "구_code"]  # fmt: skip
STL_START, STL_END = "2014-01", "2026-10"
HORIZONS = (1, 3, 24)
KB_MONTHLY = ROOT / "data/processed/kb-v1/kb_monthly.csv"
STUDY_V2 = ROOT / "public_artifacts/current/study_v2.json"
MOVING_SEASON = (2, 3, 9, 10)  # 봄·가을 이사철 (shaded in the figure only)
LABELS = {
    "ret_12m": "직전 12개월 변동률",
    "ret_6m": "직전 6개월 변동률",
    "rate_chg": "기준금리 12개월 변화",
    "base_rate": "기준금리",
    "price_per_m2": "㎡당 가격",
    "bldg_age": "건축 연수",
    "jeonse_ratio": "전세가율",
    "trade_cnt": "거래 수",
    "news_tone": "뉴스 논조",
    "news_count": "뉴스 기사 수",
    "policy_gap": "최근 대책 후 개월",
    "cf_flag": "보정 표시",
}


# ---------------------------------------------------------------------------- 09s SHAP


def label(feature: str) -> str:
    return LABELS.get(feature, feature)


def ranking(values: pd.DataFrame, news: tuple[str, ...] = NEWS) -> list[dict]:
    """Every feature by mean |SHAP| (descending), with the signed mean and a news flag."""
    mean_abs = values.abs().mean().sort_values(ascending=False, kind="stable")
    total = float(mean_abs.sum())
    return [{"rank": rank, "feature": feature, "label": label(feature),
             "mean_abs_shap_pp": float(value), "share_of_total": float(value / total) if total else None,
             "mean_shap_pp": float(values[feature].mean()), "news_or_text": feature in news}
            for rank, (feature, value) in enumerate(mean_abs.items(), start=1)]  # fmt: skip


def top10_check(rows: list[dict], stored: list[dict]) -> dict:
    """Stage 09 stored the top 10 only; the refit must reproduce them (order and values)."""
    pairs = list(zip(rows[:10], stored, strict=True))
    same_order = all(a["feature"] == b["feature"] for a, b in pairs)
    gap = max(abs(a["mean_abs_shap_pp"] - b["mean_abs_shap_pp"]) for a, b in pairs)
    if not same_order or gap > TOP10_TOLERANCE:
        raise ValueError(
            f"09단계 저장 SHAP 상위 10개와 다릅니다(순서 같음 {same_order}, 최대 차이 {gap})."
        )
    return {"stored": "artifacts/proposal-run-v1/09_trees/result.json shap.holdout_ranking",
            "same_order": same_order, "max_abs_difference": gap, "tolerance": TOP10_TOLERANCE}  # fmt: skip


def by_origin_year(values: pd.DataFrame, rows: pd.DataFrame, features: list[str]) -> list[dict]:
    year = rows.month.str[:4].to_numpy()
    out = []
    for origin_year in sorted(set(year)):
        mask = year == origin_year
        for feature in features:
            shap_mean = float(values.loc[mask, feature].mean())
            out.append({"origin_year": int(origin_year), "feature": feature, "rows": int(mask.sum()),
                        "mean_shap_pp": shap_mean, "mean_abs_shap_pp": float(values.loc[mask, feature].abs().mean()),
                        "mean_value": float(rows.loc[mask, feature].mean()),
                        "direction": "올림" if shap_mean > 0 else "내림" if shap_mean < 0 else "0"})  # fmt: skip
    return out


def notebook02_xgboost(d: pd.DataFrame) -> tuple[object, pd.DataFrame, pd.DataFrame, float]:
    """Cells 1, 12 and 14 of ``02_분석.ipynb``: features, split and XGBoost exactly as written."""
    from sklearn.metrics import mean_absolute_error
    from sklearn.preprocessing import LabelEncoder
    from xgboost import XGBRegressor

    df = d.sort_values(["구", "계약년월"]).reset_index(drop=True)
    df["ret_6m"] = df.groupby("구")["중위면적당가격"].pct_change(6) * 100
    df["ret_12m"] = df.groupby("구")["중위면적당가격"].pct_change(12) * 100
    df["구_code"] = LabelEncoder().fit_transform(df["구"])
    mdl = df[NB02_FEATURES + ["ret_24m", "계약년월"]].dropna()
    train = mdl[mdl["계약년월"] <= 201912]
    test = mdl[(mdl["계약년월"] >= 202201) & (mdl["계약년월"] <= 202411)]
    model = XGBRegressor(
        n_estimators=300, learning_rate=0.05, max_depth=5, random_state=42, verbosity=0
    )
    model.fit(train[NB02_FEATURES], train["ret_24m"])
    mae = float(mean_absolute_error(test["ret_24m"], model.predict(test[NB02_FEATURES])))
    return model, train, test, mae


def contribs(model, x: pd.DataFrame) -> pd.DataFrame:
    """Exact TreeSHAP from xgboost (pred_contribs=True); the bias column is dropped after a sum check."""
    from xgboost import DMatrix

    booster = model.get_booster()
    matrix = DMatrix(x, feature_names=list(x.columns))
    values = booster.predict(matrix, pred_contribs=True)
    gap = float(np.max(np.abs(values.sum(axis=1) - booster.predict(matrix))))
    if gap > 1e-3:
        raise ValueError(f"기여 합이 예측과 맞지 않습니다(최대 차이 {gap}).")
    return pd.DataFrame(values[:, :-1], columns=list(x.columns), index=x.index)


def beeswarm(values: pd.DataFrame, data: pd.DataFrame, rows: list[dict], path: Path, title: str,
             top: int = 12) -> str:  # fmt: skip
    """Beeswarm by hand (matplotlib): one row per feature, colour = within-feature value rank."""
    import matplotlib.pyplot as plt

    from housing_workbench.proposal_run import figures

    figures.setup()
    names = [r["feature"] for r in rows[:top]]
    names += [r["feature"] for r in rows[top:] if r["news_or_text"]]
    rng = np.random.default_rng(0)
    fig, ax = plt.subplots(figsize=(7.6, 0.42 * len(names) + 1.4))
    for i, feature in enumerate(reversed(names)):
        shap_values = values[feature].to_numpy()
        colour = data[feature].rank(pct=True).to_numpy()
        y = i + rng.uniform(-0.28, 0.28, len(shap_values))
        points = ax.scatter(shap_values, y, c=colour, cmap="coolwarm", s=7, alpha=0.75, vmin=0, vmax=1,
                            linewidths=0)  # fmt: skip
    ax.axvline(0, color="#888888", linewidth=0.8)
    ranks = {r["feature"]: r["rank"] for r in rows}
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels([f"{ranks[f]}. {label(f)}" for f in reversed(names)])
    for tick, feature in zip(ax.get_yticklabels(), reversed(names), strict=True):
        if feature in NEWS:
            tick.set_color("#C44E52")
            tick.set_fontweight("bold")
    ax.set_xlabel("SHAP 값(24개월 변동률 예측에 대한 기여, %p)")
    ax.set_title(title, fontsize=10)
    bar = fig.colorbar(points, ax=ax, pad=0.01, fraction=0.04)
    bar.set_ticks([0, 1])
    bar.set_ticklabels(["낮음", "높음"])
    bar.set_label("변수 값(변수 안 순위)")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", dpi=150)
    plt.close(fig)
    return path.name


def run_09s(ctx: dict, b_dir: Path | None, out_dir: Path) -> tuple[dict, dict]:
    from housing_workbench.proposal_run.prediction import holdout
    from housing_workbench.select import b_own
    from housing_workbench.shap_analysis import tree_shap

    s09 = json.loads((PUBLISHED / "09_trees/result.json").read_text(encoding="utf-8"))
    fit = holdout(ctx)
    groups, test, train = fit["groups"], fit["test"], fit["train"]
    stored_mae = next(
        m["mae_pp"] for m in s09["models"] if m["model"] == "XGBoost" and m["feature_group"] == "B1"
    )
    model = fit["fitted"][("XGBoost", "B1")]
    refit_mae = float(
        np.mean(np.abs(model.predict(test[[*groups["B1"], "gu_code"]]) - test.target))
    )
    if abs(refit_mae - stored_mae) > MAE_TOLERANCE:
        raise ValueError(f"재적합 MAE {refit_mae}가 저장값 {stored_mae}와 다릅니다.")
    values, base = tree_shap(model, test, groups["B1"])
    train_values, _ = tree_shap(model, train, groups["B1"])
    rows = ranking(values)
    check = top10_check(rows, s09["shap"]["holdout_ranking"])
    yearly = by_origin_year(values, test, list(NEWS))
    yearly_train = by_origin_year(train_values, train, list(NEWS))
    out_dir.mkdir(parents=True, exist_ok=True)
    figure = beeswarm(values, test, rows, out_dir / "shap_beeswarm_b1.png",
                      "XGBoost +뉴스(B1), 24개월, 시험 원점 2022-01~2024-10(748행)")  # fmt: skip
    news_rows = [r for r in rows if r["news_or_text"]]
    result = {
        "model": {"analysis": "기획안 재현 분석", "estimator": "XGBoost", "feature_group": "B1(+뉴스)",
                  "horizon_months": frozen.HORIZON, "train_origins": f"{train.month.min()}~{train.month.max()}",
                  "test_origins": f"{test.month.min()}~{test.month.max()}", "n_train": len(train), "n_test": len(test),
                  "features": groups["B1"], "refit_mae_pp": refit_mae, "stored_mae_pp": stored_mae,
                  "selected_csv_rows": "RQ2 기획안 원안 'XGBoost B1' 24개월 시험 MAE 44.49 등"},
        "explainer": "shap.TreeExplainer(tree_path_dependent, 배경 자료 없음), 09단계와 같은 tree_shap; 결측 표시 열은 원 변수에 합산",
        "expected_value_pp": base,
        "stage09_check": check,
        "features_ranked": len(rows),
        "news_ranks": {r["feature"]: {"rank": r["rank"], "mean_abs_shap_pp": r["mean_abs_shap_pp"],
                                      "share_of_total": r["share_of_total"]} for r in news_rows},
        "top5": rows[:5],
        "news_by_test_origin_year": yearly,
        "news_by_train_origin_year": yearly_train,
        "figure": figure,
    }  # fmt: skip
    files = {"shap_ranking_b1_test.csv": pd.DataFrame(rows),
             "shap_news_by_year.csv": pd.DataFrame([{**r, "scope": "test"} for r in yearly]
                                                   + [{**r, "scope": "train"} for r in yearly_train])}  # fmt: skip
    if "B2" in groups:
        b2_values, _ = tree_shap(fit["fitted"][("XGBoost", "B2")], test, groups["B2"])
        text = (*NEWS, *[c for c in groups["B2"] if c not in groups["B1"]])
        b2 = ranking(b2_values, text)
        result["b2_secondary"] = {"features": len(b2), "text_ranks": [
            {k: r[k] for k in ("rank", "feature", "mean_abs_shap_pp", "share_of_total", "mean_shap_pp")}
            for r in b2 if r["news_or_text"]], "top3": [r["feature"] for r in b2[:3]]}  # fmt: skip
        files["shap_ranking_b2_test.csv"] = pd.DataFrame(b2)
    if b_dir is not None and (b_dir / b_own.DATA).exists():
        nb_model, _, nb_test, nb_mae = notebook02_xgboost(b_own.load(b_dir))
        if abs(nb_mae - NB02_MAE) > NB02_TOLERANCE:
            raise ValueError(f"노트북 02 XGBoost MAE {nb_mae}가 재실행값 {NB02_MAE}와 다릅니다.")
        nb_rows = ranking(contribs(nb_model, nb_test[NB02_FEATURES]), ())
        result["notebook02_secondary"] = {
            "analysis": "매수 손해 패턴 분석(노트북 02)", "features": NB02_FEATURES, "n_test": len(nb_test),
            "test_months": "2022-01~2024-11", "refit_mae_pp": nb_mae, "rerun_mae_pp": NB02_MAE,
            "explainer": "xgboost pred_contribs=True(정확한 TreeSHAP)", "news_features": "없음",
            "ranking": [{k: r[k] for k in ("rank", "feature", "mean_abs_shap_pp", "share_of_total", "mean_shap_pp")}
                        for r in nb_rows]}  # fmt: skip
        files["shap_ranking_notebook02_test.csv"] = pd.DataFrame(nb_rows)
    else:
        result["notebook02_secondary"] = {
            "status": "건너뜀: 매수 손해 패턴 분석 폴더(--b-dir)의 모델데이터가 없음"
        }
    result["reading"] = ("SHAP은 학습된 모델이 무엇에 기대는지의 설명입니다. 예측력이나 인과의 증거가 아닙니다. "
                         "이 모델의 시험 MAE는 과거 평균보다 컸습니다(10g 기술 점수 −0.92).")  # fmt: skip
    return result, files


# ---------------------------------------------------------------------------- 03t STL


def kb_seoul(path: Path = KB_MONTHLY) -> pd.Series:
    kb = pd.read_csv(path)
    seoul = kb.loc[kb.level.eq("seoul")].set_index("month").apt_sale_index.astype(float)
    return seoul.loc[STL_START:STL_END]


def decompose(series: pd.Series, period: int = 12) -> pd.DataFrame:
    """STL(period, robust) on 100·log(series); columns y, trend, seasonal, resid (month index)."""
    from statsmodels.tsa.seasonal import STL

    months = pd.period_range(series.index[0], series.index[-1], freq="M").astype(str)
    if list(series.index) != list(months) or series.isna().any() or (series <= 0).any():
        raise ValueError("STL에는 빠진 달 없는 양수 월 계열이 필요합니다.")
    y = 100 * np.log(series.astype(float))
    fit = STL(pd.Series(y.to_numpy(), index=pd.PeriodIndex(months, freq="M").to_timestamp()),
              period=period, robust=True).fit()  # fmt: skip
    return pd.DataFrame({"y": y.to_numpy(), "trend": fit.trend.to_numpy(), "seasonal": fit.seasonal.to_numpy(),
                         "resid": fit.resid.to_numpy()}, index=series.index)  # fmt: skip


def seasonal_summary(parts: pd.DataFrame, horizons=HORIZONS) -> dict:
    """Strengths, calendar-month profile, amplitude and seasonal share of h-month changes."""
    from scipy.stats import kruskal

    var_r = float(np.var(parts.resid, ddof=1))

    def strength(component: pd.Series) -> float:
        return float(max(0.0, 1 - var_r / float(np.var(component + parts.resid, ddof=1))))

    calendar = pd.PeriodIndex(parts.index, freq="M").month
    profile = parts.seasonal.groupby(calendar).mean()
    amplitude = float(profile.max() - profile.min())
    changes = []
    for h in horizons:
        dy = (parts.y.shift(-h) - parts.y).dropna()
        ds = (parts.seasonal.shift(-h) - parts.seasonal).dropna()
        changes.append({"horizon_months": h, "pairs": int(len(dy)), "mean_abs_change_pp": float(dy.abs().mean()),
                        "median_abs_change_pp": float(dy.abs().median()), "mean_abs_seasonal_change_pp": float(ds.abs().mean()),
                        "max_abs_seasonal_change_pp": float(ds.abs().max()),
                        "seasonal_to_actual_mean_abs": float(ds.abs().mean() / dy.abs().mean()),
                        "variance_share": float(np.var(ds, ddof=1) / np.var(dy, ddof=1))})  # fmt: skip
    d1 = (parts.y - parts.y.shift(1)).dropna()
    groups = [d1[pd.PeriodIndex(d1.index, freq="M").month == m] for m in range(1, 13)]
    statistic, p_value = kruskal(*groups)
    median24 = (
        next(c["median_abs_change_pp"] for c in changes if c["horizon_months"] == 24)
        if 24 in horizons
        else None
    )
    return {
        "months": len(parts), "start": str(parts.index[0]), "end": str(parts.index[-1]),
        "trend_strength": strength(parts.trend), "seasonal_strength": strength(parts.seasonal),
        "seasonal_amplitude_pp": amplitude,
        "peak_month": int(profile.idxmax()), "trough_month": int(profile.idxmin()),
        "seasonal_by_calendar_month_pp": [{"calendar_month": int(m), "seasonal_pp": float(v)} for m, v in profile.items()],
        "amplitude_over_median_abs_24m_change": amplitude / median24 if median24 else None,
        "changes": changes,
        "calendar_month_test_1m_change": {"test": "Kruskal–Wallis(달 1~12), 자기상관 무시·보정 없음, 참고용",
                                          "h_statistic": float(statistic), "p_value": float(p_value), "n": int(len(d1))},
    }  # fmt: skip


def stl_figure(summaries: dict, path: Path) -> str:
    import matplotlib.pyplot as plt

    from housing_workbench.proposal_run import figures

    figures.setup()
    fig, axes = plt.subplots(1, len(summaries), figsize=(4.0 * len(summaries), 3.4))
    for (name, s), ax, colour in zip(
        summaries.items(), np.atleast_1d(axes), figures.COLORS, strict=False
    ):
        prof = pd.DataFrame(s["seasonal_by_calendar_month_pp"])
        for m in MOVING_SEASON:
            ax.axvspan(m - 0.5, m + 0.5, color="#EEEEEE", zorder=0)
        ax.bar(prof.calendar_month, prof.seasonal_pp, color=colour, zorder=2)
        ax.axhline(0, color="#888888", linewidth=0.8)
        ax.set_xticks(range(1, 13))
        ax.set_xlabel("달")
        ax.set_title(
            f"{name}\n진폭 {s['seasonal_amplitude_pp']:.2f}%, 계절 강도 {s['seasonal_strength']:.2f}",
            fontsize=9,
        )
    np.atleast_1d(axes)[0].set_ylabel("계절 성분(%, 100×log)")
    fig.suptitle("STL 계절 성분의 달별 평균(2014-01~2026-10, 회색 = 봄·가을 이사철)", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", dpi=150)
    plt.close(fig)
    return path.name


def run_03t(panel: pd.DataFrame, out_dir: Path, kb: pd.Series | None = None) -> tuple[dict, dict]:
    from housing_workbench.seasonality import seoul_monthly

    monthly = seoul_monthly(panel).set_index("month").loc[STL_START:STL_END]
    series = {
        "KB 서울 매매지수": kb_seoul() if kb is None else kb,
        "25개 구 ㎡당 중위가의 중앙값": monthly.price_median,
        "서울 거래 수": monthly.trade_cnt.astype(float),
    }
    summaries = {name: seasonal_summary(decompose(s)) for name, s in series.items()}
    study = json.loads(STUDY_V2.read_text(encoding="utf-8"))
    kb_s = summaries["KB 서울 매매지수"]
    mae = {}
    for c in study["robustness"]["comparisons"]:
        if c.get("check") == "R1" and c["a"] == "F+" and c["b"] == "N+" and c["horizon"] in (1, 3):
            h = int(c["horizon"])
            seasonal = next(
                x["mean_abs_seasonal_change_pp"]
                for x in kb_s["changes"]
                if x["horizon_months"] == h
            )
            mae[str(h)] = {"f_plus_test_mae_pp": c["mae_a_pp"], "kb_seoul_mean_abs_seasonal_change_pp": seasonal,
                           "ratio": seasonal / c["mae_a_pp"]}  # fmt: skip
    out_dir.mkdir(parents=True, exist_ok=True)
    figure = stl_figure(summaries, out_dir / "stl_seasonal_profile.png")
    result = {
        "method": "statsmodels STL(period=12, robust=True), 100×log 값",
        "window": f"{STL_START}~{STL_END}",
        "series_definitions": {
            "KB 서울 매매지수": "KB 월간 아파트 매매가격지수 서울(연구 v2가 구 단위 1·3개월 변동률을 예측하는 지수의 서울 값). 원 지수 값은 저장하지 않음",
            "25개 구 ㎡당 중위가의 중앙값": "동결 패널(기획안 재현 분석)의 월별 25개 구 ㎡당 중위가의 중앙값",
            "서울 거래 수": "동결 패널의 월별 25개 구 거래 수 합계(최근 월은 신고 기한 때문에 덜 집계됐을 수 있음)",
        },
        "summaries": summaries,
        "kb_seasonal_vs_study_v2_mae": mae,
        "figure": figure,
        "reading": "24개월 변화는 같은 달끼리 비교하므로 계절 성분이 거의 상쇄됩니다(h=24의 mean|Δs| 참고). "
                   "1·3개월은 계절 성분 변화를 실제 변화·모형 MAE와 견줘 읽습니다. 사후·탐색적 서술입니다.",
    }  # fmt: skip
    prof = [
        {"series": name, **row}
        for name, s in summaries.items()
        for row in s["seasonal_by_calendar_month_pp"]
    ]
    chg = [{"series": name, **row} for name, s in summaries.items() for row in s["changes"]]
    head = [{"series": name, **{k: s[k] for k in ("months", "trend_strength", "seasonal_strength", "seasonal_amplitude_pp",
             "peak_month", "trough_month", "amplitude_over_median_abs_24m_change")},
             "kw_h": s["calendar_month_test_1m_change"]["h_statistic"], "kw_p": s["calendar_month_test_1m_change"]["p_value"]}
            for name, s in summaries.items()]  # fmt: skip
    files = {"stl_summary.csv": pd.DataFrame(head), "stl_seasonal_by_month.csv": pd.DataFrame(prof),
             "stl_changes_by_horizon.csv": pd.DataFrame(chg)}  # fmt: skip
    return result, files
