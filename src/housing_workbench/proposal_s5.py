"""Study v2 §16: the proposal §5 items never run on the v1 holdout (exploratory, late).

1. Segment errors by base-rate regime at the forecast origin (Δ6 sign: 인상기/동결기/인하기).
2. The proposal's 1.5× rule: segment MAE / the same model-group's overall MAE > 1.5.
3. The elbow for the district K-means, after reproducing the published clustering.

Public aggregates only (``public_artifacts/current``); nothing here reads private data.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import pandas as pd

from .clustering import FEATURES, _canonical_labels

LABEL = "기획안 §5에 사전 명시됐으나 늦게 수행, 결과를 모두 본 뒤라 탐색적 (계획서 §16)"
REGIME_LOOKBACK = 6
MIN_MONTHS = 3
RATIO_LIMIT = 1.5
EXISTING_DIMENSIONS = ("cluster_name", "origin_year", "realized_regime")


def rate_regimes(base_rate: pd.Series, months: list[str], lookback: int = REGIME_LOOKBACK) -> dict:
    """Regime of each origin month from the sign of base_rate(t) − base_rate(t − lookback)."""
    rates = base_rate.copy()
    rates.index = pd.PeriodIndex(rates.index, freq="M")
    out = {}
    for month in months:
        t = pd.Period(month, freq="M")
        if t not in rates.index or t - lookback not in rates.index:
            raise ValueError(f"기준금리가 없는 달입니다: {t} 또는 {t - lookback}")
        delta = float(rates[t] - rates[t - lookback])
        out[str(t)] = "인상기" if delta > 1e-12 else ("인하기" if delta < -1e-12 else "동결기")
    return out


def _segment_rows(samples: pd.DataFrame, dimension: str) -> list[dict]:
    rows = []
    for (model, group, segment), part in samples.groupby(["model", "feature_group", dimension]):
        error = part.y_pred - part.y_true
        rows.append(
            {
                "dimension": dimension,
                "segment": str(segment),
                "model": model,
                "feature_group": group,
                "rows": int(len(part)),
                "months": int(part.month.nunique()),
                "mae_pp": float(error.abs().mean()),
                "rmse_pp": float(error.pow(2).mean() ** 0.5),
            }
        )
    return rows


def build_samples(
    predictions: pd.DataFrame, assignments: list[dict], regimes: dict
) -> pd.DataFrame:
    samples = predictions.copy()
    samples["gu_code"] = samples.gu_code.astype(str)
    clusters = pd.DataFrame(assignments)[["gu_code", "cluster_name"]].astype({"gu_code": str})
    samples = samples.merge(clusters, on="gu_code", how="left", validate="many_to_one")
    samples["origin_year"] = samples.month.str[:4]
    samples["realized_regime"] = samples.y_true.lt(0).map({True: "실현 하락", False: "실현 비하락"})
    samples["rate_regime"] = samples.month.map(regimes)
    if samples.rate_regime.isna().any():
        raise ValueError("금리 국면이 정해지지 않은 원점 월이 있습니다.")
    return samples


def existing_check(samples: pd.DataFrame, published: list[dict], tol: float = 1e-9) -> dict:
    """Recompute the three published dimensions and compare MAE row by row."""
    mine = {
        (r["dimension"], r["segment"], r["model"], r["feature_group"]): r
        for d in EXISTING_DIMENSIONS
        for r in _segment_rows(samples, d)
    }
    diffs, missing = [], 0
    for r in published:
        key = (r["dimension"], str(r["segment"]), r["model"], r["feature_group"])
        if key not in mine or mine[key]["rows"] != r["rows"]:
            missing += 1
            continue
        diffs.append(abs(mine[key]["mae_pp"] - r["mae_pp"]))
    return {
        "published_rows": len(published),
        "unmatched": missing,
        "max_abs_mae_diff": float(max(diffs)) if diffs else None,
        "reproduced": missing == 0 and bool(diffs) and max(diffs) <= tol,
    }


def ratio_table(
    samples: pd.DataFrame, dimensions=(*EXISTING_DIMENSIONS, "rate_regime")
) -> list[dict]:
    overall = {
        (m, g): float((part.y_pred - part.y_true).abs().mean())
        for (m, g), part in samples.groupby(["model", "feature_group"])
    }
    out = []
    for dimension in dimensions:
        for r in _segment_rows(samples, dimension):
            base = overall[(r["model"], r["feature_group"])]
            ratio = r["mae_pp"] / base
            if r["months"] < MIN_MONTHS:
                verdict = "판정 보류(원점 3개월 미만)"
            elif ratio > RATIO_LIMIT:
                verdict = "1.5배 초과: 범위로만 제시"
            else:
                verdict = "기준 이내"
            out.append({**r, "overall_mae_pp": base, "ratio": ratio, "verdict": verdict})
    return out


def knee(sse: dict[int, float], ks=range(3, 7)) -> tuple[int, dict[int, float]]:
    """Largest second difference D(K) = [SSE(K−1) − SSE(K)] − [SSE(K) − SSE(K+1)]; ties → smaller K."""
    second = {k: (sse[k - 1] - sse[k]) - (sse[k] - sse[k + 1]) for k in ks}
    best = max(second, key=lambda k: (second[k], -k))
    return best, second


def elbow(clustering: dict, seed: int = 42) -> dict:
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    from sklearn.preprocessing import StandardScaler

    rows = pd.DataFrame(clustering["feature_rows"]).astype({"gu_code": str})
    rows = rows.sort_values("gu_code").reset_index(drop=True)
    scaled = StandardScaler().fit_transform(rows[FEATURES].astype(float))
    fits = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for k in range(2, 9):
            fits[k] = KMeans(n_clusters=k, random_state=seed, n_init=10).fit(scaled)
    sil_diff = []
    for cand in clustering.get("candidates", []):
        if cand.get("valid"):
            mine = float(silhouette_score(scaled, fits[cand["k"]].labels_))
            sil_diff.append(abs(mine - cand["silhouette"]))
    chosen = int(clustering["selected_k"])
    labels, _ = _canonical_labels(fits[chosen].labels_, fits[chosen].cluster_centers_)
    published = (
        pd.DataFrame(clustering["assignments"])
        .astype({"gu_code": str})
        .set_index("gu_code")
        .cluster
    )
    same_assign = bool(
        (
            pd.Series(labels, index=rows.gu_code).astype(int)
            == published.loc[rows.gu_code].astype(int)
        ).all()
    )
    reproduced = bool(sil_diff) and max(sil_diff) <= 1e-9 and same_assign
    sse = {k: float(f.inertia_) for k, f in fits.items()}
    k_elbow, second = knee(sse)
    return {
        "reproduced": reproduced,
        "max_abs_silhouette_diff": float(max(sil_diff)) if sil_diff else None,
        "assignments_match": same_assign,
        "sse_by_k": {str(k): v for k, v in sse.items()},
        "second_difference_k3_6": {str(k): v for k, v in second.items()},
        "elbow_k": int(k_elbow),
        "selected_k": chosen,
        "elbow_agrees": int(k_elbow) == chosen,
        "status": "재현됨" if reproduced else "근사(재현 실패)",
    }


def compute(public_dir: Path) -> dict:
    predictions = pd.read_csv(public_dir / "predictions.csv", dtype={"gu_code": str})
    panel = pd.read_csv(public_dir / "district_month.csv", dtype={"gu_code": str})
    research = json.loads((public_dir / "research.json").read_text(encoding="utf-8"))
    base_rate = panel.groupby("month").base_rate.first()
    months = sorted(predictions.month.unique())
    regimes = rate_regimes(base_rate, months)
    samples = build_samples(predictions, research["clustering"]["assignments"], regimes)
    sizes = pd.Series(regimes).value_counts().to_dict()
    return {
        "label": LABEL,
        "protocol": "docs/study-v2-protocol.md §16",
        "rate_regime_rule": f"원점 월 t의 기준금리 Δ{REGIME_LOOKBACK} = base_rate(t) − base_rate(t−{REGIME_LOOKBACK}) 부호",
        "rate_regime_months": regimes,
        "rate_regime_month_counts": {k: int(v) for k, v in sizes.items()},
        "rate_regime_errors": _segment_rows(samples, "rate_regime"),
        "existing_segment_check": existing_check(samples, research["segment_errors"]),
        "ratio_rule": {
            "limit": RATIO_LIMIT,
            "min_months": MIN_MONTHS,
            "rows": ratio_table(samples),
        },
        "district_elbow": elbow(research["clustering"]),
    }


# --------------------------------------------------------------------------- §16.6 B1–B5

V1_PANEL = Path("artifacts/seoul-full-news-v1-panel")
V1_RUN = Path("artifacts/seoul-full-news-v1-models")
B0P_RUN = Path("artifacts/seoul-featp-h6-models")
SHAP_JSON = Path("artifacts/seoul-eda-extras-v1/shap.json")
KPI_GRID = {
    "equity_share": [0.20, 0.30, 0.40, 0.50],
    "loan_spread_pp": [1.0, 1.5, 2.0],
    "margin_pp": [0.0, 2.0],
}
NO_DISCRIMINATION = {"buy_share_at_least": 0.95, "precision_gap_below": 0.05}


def _quantiles(values: pd.Series) -> dict:
    v = values.dropna().astype(float)
    q = v.quantile([0, 0.25, 0.5, 0.75, 1.0]).to_list()
    return {"n": int(len(v)), "min": q[0], "q1": q[1], "median": q[2], "q3": q[3], "max": q[4]}


def rq1_check(panel: pd.DataFrame, published: dict, as_of_month: str = "2026-11") -> dict:
    """B1: rerun the v1 RQ1 test and quote the published assumption checks if it matches."""
    from .news_inference import news_direction_test

    mine = news_direction_test(panel, horizon=24, reporting_lag=1, as_of_month=as_of_month)
    keys = ("positive_months", "negative_months", "difference_pp", "cohens_d", "welch_p_naive",
            "levene_p_naive", "mann_whitney_p_naive", "shapiro_positive_p_naive", "shapiro_negative_p_naive")  # fmt: skip
    diffs = {k: abs(float(mine[k]) - float(published[k])) for k in keys}
    ci_diff = max(
        abs(a - b) for a, b in zip(mine["block_ci_95"], published["block_ci_95"], strict=True)
    )
    reproduced = max(diffs.values()) <= 1e-9 and ci_diff <= 1e-9
    return {
        "reproduced": bool(reproduced),
        "max_abs_diff": float(max(*diffs.values(), ci_diff)),
        "values": {
            k: published[k]
            for k in (
                *keys,
                "welch_ci_95_naive",
                "block_ci_95",
                "positive_mean_pct",
                "negative_mean_pct",
            )
        },  # fmt: skip
        "qq_points_available": bool(published.get("qq_points")),
    }


def box_stats(panel: pd.DataFrame, assignments: list[dict]) -> tuple[dict, pd.DataFrame]:
    """B2: 24-month target quantiles by district type and by rate regime (descriptive)."""
    from .validation import price_labels

    frame = price_labels(panel, 24, 1)
    frame = frame.loc[frame.target.notna(), ["gu_code", "month", "target"]].copy()
    frame["gu_code"] = frame.gu_code.astype(str)
    clusters = pd.DataFrame(assignments)[["gu_code", "cluster_name"]].astype({"gu_code": str})
    frame = frame.merge(clusters, on="gu_code", how="left", validate="many_to_one")
    rates = panel.groupby("month").base_rate.first()
    months = [m for m in sorted(frame.month.unique())
              if str(pd.Period(m, freq="M") - REGIME_LOOKBACK) in set(rates.index)]  # fmt: skip
    regimes = rate_regimes(rates, months)
    frame["rate_regime"] = frame.month.map(regimes)
    out = {
        "target": "24개월 뒤 면적당 매매가격 변동률(%), price_labels(panel, 24, 1)",
        "months": [str(frame.month.min()), str(frame.month.max())],
        "by_cluster": {k: _quantiles(g.target) for k, g in frame.groupby("cluster_name")},
        "by_rate_regime": {
            k: _quantiles(g.target)
            for k, g in frame.dropna(subset=["rate_regime"]).groupby("rate_regime")
        },  # fmt: skip
        "rate_regime_month_counts": {
            k: int(v) for k, v in pd.Series(regimes).value_counts().items()
        },
    }
    return out, frame


def _reproduce(new: pd.DataFrame, stored: pd.DataFrame, group: str = "B0") -> float:
    keys = ["gu_code", "month", "model", "feature_group"] + (["fold"] if "fold" in stored else [])
    a = new.loc[new.feature_group.eq(group)].merge(
        stored.loc[stored.feature_group.eq(group)],
        on=keys,
        suffixes=("", "_s"),
        validate="one_to_one",
    )
    if len(a) != int(stored.feature_group.eq(group).sum()):
        return float("inf")
    return float((a.y_pred - a.y_pred_s).abs().max())


def leakage_check(panel: pd.DataFrame) -> dict:
    """Regime features at month t recomputed from rates truncated at t must be identical."""
    from .experiments import rate_regime_features

    frame = panel.copy()
    full = rate_regime_features(frame)
    mismatches = 0
    for month in sorted(frame.month.unique()):
        cut = frame.loc[frame.month.le(month)]
        part = rate_regime_features(cut).loc[cut.month.eq(month)]
        if not part.fillna(-9).equals(full.loc[part.index].fillna(-9)):
            mismatches += 1
    return {"months_checked": int(frame.month.nunique()), "mismatching_months": mismatches,
            "inputs": "base_rate(t), base_rate(t−6), jeonse_ratio(t)", "passed": mismatches == 0}  # fmt: skip


def b0r_run(panel: pd.DataFrame, run_dir: Path) -> dict:
    """B3: B0 + rate-regime × jeonse interaction in a stored run's exact setup."""
    from .experiments import run_holdout, run_rolling_validation
    from .news_sentiment import compare_runs

    manifest = json.loads((run_dir / "manifest.json").read_text())
    exp = manifest["experiment"]
    h, lag, as_of = exp["horizon_months"], exp["reporting_lag_months_assumed"], exp["as_of_month"]
    cov, roll = exp["evaluation_coverage"], exp["rolling_validation"]
    metrics, pred, _ = run_holdout(panel, test_start=cov["requested_start"], test_end=cov["requested_end"],
                                   horizon=h, reporting_lag=lag, as_of_month=as_of, feature_ablation=True,
                                   rate_regime_interaction=True)  # fmt: skip
    stored = pd.read_csv(run_dir / "predictions.csv", dtype={"gu_code": str})
    rep_hold = _reproduce(pred, stored)
    rmetrics, rpred, _ = run_rolling_validation(
        panel, reserved_test_start=roll["reserved_test_start"], as_of_month=as_of, horizon=h,
        reporting_lag=lag, requested_folds=roll["requested_folds"], validation_months=roll["validation_months"],
        feature_ablation=True, rate_regime_interaction=True)  # fmt: skip
    rstored = pd.read_csv(run_dir / "rolling_audit/predictions.csv", dtype={"gu_code": str})
    rep_roll = _reproduce(rpred, rstored)
    ok = rep_hold <= 1e-6 and rep_roll <= 1e-6
    out = {"run_id": manifest["run_id"], "horizon_months": h, "test": [cov["requested_start"], cov["requested_end"]],
           "b0_reproduction_max_abs_diff": {"holdout": rep_hold, "rolling": rep_roll}, "reproduced": bool(ok)}  # fmt: skip
    if not ok:
        out["status"] = "B0 재현 실패: B0r 보고하지 않음"
        return out
    keep = ["model", "feature_group", "mae_pp", "n_test"]
    out["holdout_mae"] = metrics.loc[metrics.feature_group.isin(["B0", "B0r"]), keep].to_dict(
        orient="records"
    )
    out["holdout_vs_b0"] = compare_runs(
        pred, pred, group_a="B0", group_b="B0r", block_months=h, seed=42
    )
    out["rolling_vs_b0"] = compare_runs(
        rpred, rpred, group_a="B0", group_b="B0r", block_months=h, seed=42
    )
    out["status"] = "computed"
    return out


def _break_even(price: float, jeonse: float, rate: float, equity: float, spread: float) -> float:
    from .decision import compare_interest
    from .plan_tests import KPI_ASSUMPTIONS

    area = KPI_ASSUMPTIONS["area_m2"]
    p = price * area * 10_000
    r = rate + spread
    return compare_interest(purchase_price=p, deposit=jeonse * area * 10_000, equity=p * equity,
                            purchase_rate=r, rent_rate=r, months=KPI_ASSUMPTIONS["months"]).break_even_pct  # fmt: skip


def _kpi_scope(preds: pd.DataFrame, panel: pd.DataFrame, thresholds: dict, equity: float, spread: float, margin: float) -> dict:  # fmt: skip
    from .plan_tests import decision_metrics

    keys = ["gu_code", "month"]
    cols = ["price_per_m2", "jeonse_per_m2", "jeonse_ratio", "base_rate"]
    f = preds.astype({"gu_code": str}).merge(panel.astype({"gu_code": str})[[*keys, *cols]], on=keys, how="left", validate="many_to_one")  # fmt: skip
    f = f.loc[f[cols].notna().all(axis=1) & f.jeonse_per_m2.gt(0)].copy()
    cache = {}

    def be(row):
        key = (row.price_per_m2, row.jeonse_per_m2, row.base_rate)
        if key not in cache:
            cache[key] = _break_even(*key, equity, spread)
        return cache[key]

    f["break_even_pct"] = [
        be(r) for r in f[["price_per_m2", "jeonse_per_m2", "base_rate"]].itertuples(index=False)
    ]
    fold = f["fold"] if "fold" in f else pd.Series(None, index=f.index)
    f["threshold"] = [thresholds[None if pd.isna(v) else int(v)] for v in fold]
    f["advantage"] = f.y_true - f.break_even_pct
    f["actual_buy"] = f.y_true.ge(f.break_even_pct)
    f["model_buy"] = f.y_pred.ge(f.break_even_pct + margin)
    f["conventional_buy"] = f.jeonse_ratio.ge(f.threshold)
    models = [{"model": m, "feature_group": g, **decision_metrics(r.actual_buy, r.model_buy, r.advantage)}
              for (m, g), r in f.groupby(["model", "feature_group"], sort=False)]  # fmt: skip
    common = f.drop_duplicates(keys)
    return {"actual_buy_share": float(common.actual_buy.mean()), "models": models,
            "conventional": decision_metrics(common.actual_buy, common.conventional_buy, common.advantage)}  # fmt: skip


def kpi_grid(root: Path, published_kpi: dict) -> dict:
    """B4: KPI over equity × spread × safety margin; base cell must equal plan_tests.json."""
    from .plan_tests import PRIMARY_MODEL

    panel = pd.read_csv(root / V1_PANEL / "district_month.csv", dtype={"gu_code": str})
    hold = pd.read_csv(root / V1_RUN / "predictions.csv", dtype={"gu_code": str})
    roll = pd.read_csv(root / V1_RUN / "rolling_audit/predictions.csv", dtype={"gu_code": str})
    th = published_kpi["conventional_thresholds"]
    hold_t = {None: th["holdout"]["threshold"]}
    roll_t = {int(x["fold"]): x["threshold"] for x in th["rolling"]}
    pooled = pd.concat([hold.assign(fold=0), roll], ignore_index=True)
    pooled_t = {0: th["holdout"]["threshold"], **roll_t}
    cells = []
    for eq in KPI_GRID["equity_share"]:
        for sp in KPI_GRID["loan_spread_pp"]:
            for mg in KPI_GRID["margin_pp"]:
                scopes = {"holdout": _kpi_scope(hold, panel, hold_t, eq, sp, mg),
                          "pooled": _kpi_scope(pooled, panel, pooled_t, eq, sp, mg)}  # fmt: skip
                cell = {"equity_share": eq, "loan_spread_pp": sp, "margin_pp": mg, "scopes": {}}
                for name, s in scopes.items():
                    prim = next(
                        m for m in s["models"] if (m["model"], m["feature_group"]) == PRIMARY_MODEL
                    )
                    share = prim["buy_signals"] / prim["n"]
                    gap = (
                        abs((prim["precision"] or 0) - s["actual_buy_share"])
                        if prim["precision"] is not None
                        else None
                    )
                    no_disc = share >= NO_DISCRIMINATION["buy_share_at_least"] or (gap is not None and gap < NO_DISCRIMINATION["precision_gap_below"])  # fmt: skip
                    cell["scopes"][name] = {"actual_buy_share": s["actual_buy_share"], "primary": prim,
                                            "primary_buy_share": share, "primary_precision_gap": gap,
                                            "no_discrimination": bool(no_disc), "conventional": s["conventional"],
                                            "models": s["models"]}  # fmt: skip
                cells.append(cell)
    base = next(
        c
        for c in cells
        if c["equity_share"] == 0.30 and c["loan_spread_pp"] == 1.5 and c["margin_pp"] == 0.0
    )
    pub = {
        (m["model"], m["feature_group"]): m for m in published_kpi["scopes"]["holdout"]["models"]
    }
    diffs = [abs(m["precision"] - pub[(m["model"], m["feature_group"])]["precision"])
             for m in base["scopes"]["holdout"]["models"] if m["precision"] is not None]  # fmt: skip
    conv = base["scopes"]["holdout"]["conventional"]
    reproduced = (
        max(diffs) <= 1e-12
        and conv["buy_signals"] == published_kpi["scopes"]["holdout"]["conventional"]["buy_signals"]
    )
    held = {
        s: all(c["scopes"][s]["no_discrimination"] for c in cells) for s in ("holdout", "pooled")
    }
    return {"grid": KPI_GRID, "rule": NO_DISCRIMINATION, "base_cell_reproduced": bool(reproduced),
            "no_discrimination_holds_everywhere": held, "cells": cells}  # fmt: skip


def shap_by_year(path: Path) -> dict:
    """B5: the stored by-origin-year news SHAP (computed earlier, not newly)."""
    s = json.loads(path.read_text())
    return {"source": "artifacts/seoul-eda-extras-v1/shap.json (2026-11 산출, 새로 계산하지 않음)",
            "model": s["model"], "feature_group": s["feature_group"],
            "holdout": s["holdout"]["news_by_origin_year"], "train": s["train"]["news_by_origin_year"]}  # fmt: skip


def compute_extra(root: Path, public_dir: Path) -> tuple[dict, pd.DataFrame]:
    from .artifacts import load_bundle

    research = json.loads((public_dir / "research.json").read_text(encoding="utf-8"))
    plan = json.loads((public_dir / "plan_tests.json").read_text(encoding="utf-8"))
    panel = load_bundle(root / V1_PANEL).panel
    box, box_frame = box_stats(panel, research["clustering"]["assignments"])
    extra = {
        "b1_rq1_assumptions": rq1_check(panel, research["news_hypothesis"]),
        "b2_boxplots": box,
        "b3_rate_regime_interaction": {
            "policy_gap_existing": "B0p(policy_gap) 결과는 research-results 부록 C와 feature_groups.json에 있음(인용)",
            "leakage": leakage_check(panel),
            "runs": [b0r_run(panel, root / V1_RUN), b0r_run(panel, root / B0P_RUN)],
        },
        "b4_kpi_sensitivity": kpi_grid(root, plan["kpi"]),
        "b5_shap_by_year": shap_by_year(root / SHAP_JSON),
        "not_done": [
            "제목 300개 팀원 두 명 라벨링·코헨 카파: 사람 라벨 두 명분이 필요해 수행하지 않음(AI 라벨로 대신하지 않음)"
        ],
    }
    return extra, box_frame


def main(argv: list[str] | None = None) -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Study v2 §16 (proposal §5 leftovers)")
    parser.add_argument("--public", type=Path, default=Path("public_artifacts/current"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = compute(args.public)
    extra, _ = compute_extra(Path("."), args.public)
    result.update(extra)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    elbow_result = result["district_elbow"]
    print(json.dumps({"counts": result["rate_regime_month_counts"], "check": result["existing_segment_check"],
                      "elbow": {k: elbow_result[k] for k in ("status", "elbow_k", "selected_k")}},
                     ensure_ascii=False))  # fmt: skip


if __name__ == "__main__":
    main()
