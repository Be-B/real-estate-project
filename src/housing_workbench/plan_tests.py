"""Pre-registered appendix C items 1-2: RQ3 interaction test and business KPI backtest.

Both analyses are exploratory because the 2022-01+ test period was already seen.
Outputs are aggregates only; no article text or identifiers are read or written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.decision import compare_interest
from housing_workbench.diagnostics import _json_safe, monthly_block_bootstrap
from housing_workbench.validation import holdout_masks, price_labels

PROTOCOL = "docs/improvement-protocol.md#부록-c-기획안-미이행-항목-2026-11-28-결과-계산-전-고정"
RQ3_CONTROLS = ["price_per_m2", "jeonse_ratio", "base_rate", "trade_cnt", "ret_12m"]
KPI_ASSUMPTIONS = {
    "area_m2": 84,
    "equity_share": 0.30,
    "loan_spread_pp": 1.5,
    "months": 24,
    "price_unit_conversion": "만원/㎡ × 84㎡ × 10,000 → 원 (손익분기 %는 단위와 무관)",
}
PRIMARY_MODEL = ("XGBoost", "B1")
CLUSTER_TRAINING_END = "2021-12"
DEVIATIONS = [
    {
        "item": "rq3",
        "protocol": "2014-01 이후 정답이 성숙한 구·월",
        "actual": "통제변수 '직전 12개월 변동률'(ret_12m)에 12개월 이력이 필요해 실제 표본은 2015-01부터 시작합니다.",
        "reason": "패널이 2014-01에 시작하므로 2014년 행은 사전 설정 통제변수가 결측입니다.",
    },
    {
        "item": "rq3",
        "protocol": "결합 Wald 검정·95% CI (분포 미지정)",
        "actual": "Driscoll–Kraay 공분산으로 정규·카이제곱 근사(use_t=False)를 사용했습니다.",
        "reason": "사전 설정에 검정 분포가 없어 statsmodels Wald 기본 형태를 결과 계산 전에 고정했습니다.",
    },
    {
        "item": "kpi",
        "protocol": "반복 검증·holdout 예측 사용 (집계 방식 미지정)",
        "actual": "holdout·반복 검증을 따로 보고하고, 두 예측을 합친 pooled를 주 비교로 둡니다.",
        "reason": "두 예측의 구·월이 겹치지 않아 합쳐도 쌍 비교가 유지됩니다.",
    },
    {
        "item": "kpi",
        "protocol": "통념 규칙: 그 예측의 학습 기간 전세가율 중앙값",
        "actual": "패널 시작~학습 종료 월(holdout_masks로 재계산해 metrics.csv train_end와 일치 확인)의 전 구 전세가율 중앙값입니다. 정답 결측 때문에 모델 학습에서 빠진 구·월도 전세가율은 포함합니다.",
        "reason": "전세가율은 예측 시점에 알려진 값이므로 학습 기간 정의를 기간 기준으로 해석했습니다.",
    },
]


def panel_as_of_month(manifest: dict) -> str:
    """Data as-of month from a panel manifest's ``data_as_of`` timestamp."""
    return str(pd.Timestamp(manifest["data_as_of"]).tz_localize(None).to_period("M"))


def nonoverlap_blocks(months, block_months: int) -> int:
    """Non-overlapping full blocks that fit inside contiguous calendar-month runs."""
    periods = sorted({pd.Period(month, freq="M").ordinal for month in months})
    blocks = run = 0
    for index, ordinal in enumerate(periods):
        run = run + 1 if index and ordinal - periods[index - 1] == 1 else 1
        if index + 1 == len(periods) or periods[index + 1] - ordinal != 1:
            blocks += run // block_months
    return blocks


# --------------------------------------------------------------------------- RQ3


def rq3_interaction_test(
    panel: pd.DataFrame,
    assignments: pd.DataFrame,
    *,
    horizon: int,
    as_of_month: str,
    reporting_lag: int = 1,
    alpha: float = 0.05,
    start_month: str = "2014-01",
) -> dict:
    """OLS ``target ~ news_tone × C(type) + controls`` with Driscoll–Kraay SEs.

    Types are treatment-coded against the first (lowest-price) type. The joint
    Wald test covers every ``news_tone × type`` interaction term.
    """
    import statsmodels.api as sm
    from scipy import stats

    frame = price_labels(panel, horizon, reporting_lag)
    column = f"target_ret_{horizon}m"
    if column in frame and not np.allclose(
        frame.target, pd.to_numeric(frame[column]), equal_nan=True
    ):
        raise ValueError(f"패널의 {column} 열이 가격으로 계산한 정답과 다릅니다.")
    as_of = str(pd.Period(as_of_month, freq="M"))
    types = assignments[["gu_code", "cluster_name"]].astype({"gu_code": str})
    frame = frame.merge(types, on="gu_code", how="left", validate="many_to_one")
    mature = frame.label_available_month.le(as_of) & frame.month.ge(start_month)
    variables = ["target", "news_tone", "cluster_name", *RQ3_CONTROLS]
    sample = frame.loc[mature, ["gu_code", "month", "used_seoul_fallback", *variables]]
    sample = sample.loc[sample[variables].notna().all(axis=1)].copy()
    levels = sorted(sample.cluster_name.unique())
    if len(levels) < 2:
        raise ValueError("상호작용 검정에는 표본에 구 유형이 2개 이상 필요합니다.")
    reference, others = levels[0], levels[1:]
    design = pd.DataFrame({"const": 1.0, "news_tone": sample.news_tone.astype(float)})
    for level in others:
        design[f"type[{level}]"] = sample.cluster_name.eq(level).astype(float)
    for level in others:
        design[f"news_tone:type[{level}]"] = design.news_tone * design[f"type[{level}]"]
    for name in RQ3_CONTROLS:
        design[name] = sample[name].astype(float)
    ordinals = pd.PeriodIndex(sample.month, freq="M").asi8
    time = (ordinals - ordinals.min()).astype(int)
    fitted = sm.OLS(sample.target.astype(float).to_numpy(), design.to_numpy()).fit(
        cov_type="hac-groupsum",
        cov_kwds={"time": time, "maxlags": horizon},
        use_t=False,
    )
    names = list(design.columns)
    params = pd.Series(fitted.params, index=names)

    slopes = []
    for level in levels:
        contrast = np.zeros(len(names))
        contrast[names.index("news_tone")] = 1
        if level != reference:
            contrast[names.index(f"news_tone:type[{level}]")] = 1
        test = fitted.t_test(contrast)
        low, high = np.asarray(test.conf_int(alpha=alpha)).ravel()
        rows = sample.cluster_name.eq(level)
        slopes.append(
            {
                "cluster_name": level,
                "districts": int(sample.loc[rows, "gu_code"].nunique()),
                "rows": int(rows.sum()),
                "news_tone_slope": float(np.asarray(test.effect).ravel()[0]),
                "se": float(np.asarray(test.sd).ravel()[0]),
                "ci_95": [float(low), float(high)],
                "p_value": float(np.asarray(test.pvalue).ravel()[0]),
            }
        )
    restriction = np.zeros((len(others), len(names)))
    for row, level in enumerate(others):
        restriction[row, names.index(f"news_tone:type[{level}]")] = 1
    wald = fitted.wald_test(restriction, use_f=False, scalar=True)
    statistic = float(np.asarray(wald.statistic).ravel()[0])
    p_value = float(stats.chi2.sf(statistic, len(others)))
    fallback = sample.used_seoul_fallback.astype(str).str.lower().eq("true")
    return _json_safe(
        {
            "horizon_months": horizon,
            "as_of_month": as_of,
            "reporting_lag_months": reporting_lag,
            "sample": {
                "rows": len(sample),
                "months": int(sample.month.nunique()),
                "districts": int(sample.gu_code.nunique()),
                "first_month": str(sample.month.min()),
                "last_month": str(sample.month.max()),
                "seoul_fallback_share": float(fallback.mean()),
            },
            "reference_type": reference,
            "coefficients": {
                name: {
                    "estimate": float(params[name]),
                    "se": float(fitted.bse[index]),
                    "p_value": float(fitted.pvalues[index]),
                }
                for index, name in enumerate(names)
            },
            "news_tone_slopes": slopes,
            "joint_wald": {
                "terms": [f"news_tone:type[{level}]" for level in others],
                "statistic": statistic,
                "df": len(others),
                "distribution": "chi2",
                "p_value": p_value,
                "alpha": alpha,
                "reject_null": bool(p_value < alpha),
            },
            "r_squared": float(fitted.rsquared),
            "covariance": {
                "type": "Driscoll–Kraay (statsmodels hac-groupsum, Bartlett kernel)",
                "time": "calendar month index",
                "maxlags": horizon,
                "small_sample_correction": "statsmodels default ('cluster': G/(G-1)·(N-1)/(N-K), G = months)",
                "inference": "normal / chi2 (use_t=False)",
            },
        }
    )


# --------------------------------------------------------------------------- KPI


def break_even_pct(price_per_m2: float, jeonse_per_m2: float, base_rate: float) -> float:
    """Break-even 24-month price change (%) under the appendix C assumptions."""
    price = price_per_m2 * KPI_ASSUMPTIONS["area_m2"] * 10_000
    rate = base_rate + KPI_ASSUMPTIONS["loan_spread_pp"]
    return compare_interest(
        purchase_price=price,
        deposit=jeonse_per_m2 * KPI_ASSUMPTIONS["area_m2"] * 10_000,
        equity=price * KPI_ASSUMPTIONS["equity_share"],
        purchase_rate=rate,
        rent_rate=rate,
        months=KPI_ASSUMPTIONS["months"],
    ).break_even_pct


def decision_metrics(actual_buy: pd.Series, signal: pd.Series, advantage: pd.Series) -> dict:
    """Buy-signal precision/recall/accuracy and mean realized advantage (pp).

    ``advantage`` is actual change minus break-even; following a jeonse signal earns 0.
    """
    actual_buy, signal = actual_buy.astype(bool), signal.astype(bool)
    hits = int((actual_buy & signal).sum())
    realized = advantage.where(signal, 0.0)
    return {
        "n": len(signal),
        "buy_signals": int(signal.sum()),
        "actual_buy": int(actual_buy.sum()),
        "true_positive": hits,
        "precision": hits / int(signal.sum()) if signal.any() else None,
        "recall": hits / int(actual_buy.sum()) if actual_buy.any() else None,
        "accuracy": float((actual_buy == signal).mean()),
        "mean_realized_advantage_pp": float(realized.mean()),
    }


def conventional_threshold(train_panel: pd.DataFrame, train_end: str) -> dict:
    """Median jeonse ratio over all panel months up to the prediction's train end."""
    values = train_panel.loc[train_panel.month.le(train_end), "jeonse_ratio"].dropna()
    return {"train_end": train_end, "rows": len(values), "threshold": float(values.median())}


def kpi_evaluation(
    predictions: pd.DataFrame,
    panel: pd.DataFrame,
    thresholds: dict,
    *,
    seed: int = 42,
    block_months: int = 24,
) -> dict:
    """Score model and conventional buy rules on the same district-months.

    ``thresholds`` maps a fold id (``None`` for a single holdout) to the
    conventional jeonse-ratio threshold of that prediction's training period.
    """
    keys = ["gu_code", "month"]
    columns = ["price_per_m2", "jeonse_per_m2", "jeonse_ratio", "base_rate"]
    frame = predictions.astype({"gu_code": str}).merge(
        panel.astype({"gu_code": str})[[*keys, *columns]],
        on=keys,
        how="left",
        validate="many_to_one",
    )
    usable = frame[columns].notna().all(axis=1) & frame.jeonse_per_m2.gt(0)
    dropped = int((~usable).sum())
    frame = frame.loc[usable].copy()
    frame["break_even_pct"] = [
        break_even_pct(price, jeonse, rate)
        for price, jeonse, rate in zip(
            frame.price_per_m2, frame.jeonse_per_m2, frame.base_rate, strict=True
        )
    ]
    fold = frame["fold"] if "fold" in frame else pd.Series(None, index=frame.index)
    frame["threshold"] = [thresholds[None if pd.isna(value) else int(value)] for value in fold]
    frame["advantage"] = frame.y_true - frame.break_even_pct
    frame["actual_buy"] = frame.y_true.ge(frame.break_even_pct)
    frame["model_buy"] = frame.y_pred.ge(frame.break_even_pct)
    frame["conventional_buy"] = frame.jeonse_ratio.ge(frame.threshold)

    models = [
        {
            "model": model,
            "feature_group": group,
            **decision_metrics(rows.actual_buy, rows.model_buy, rows.advantage),
        }
        for (model, group), rows in frame.groupby(["model", "feature_group"], sort=False)
    ]
    common = frame.drop_duplicates(keys)
    conventional = decision_metrics(common.actual_buy, common.conventional_buy, common.advantage)

    primary = frame.loc[
        frame.model.eq(PRIMARY_MODEL[0]) & frame.feature_group.eq(PRIMARY_MODEL[1])
    ].copy()
    comparison = None
    if not primary.empty:
        if primary.duplicated(keys).any():
            raise ValueError("주 모델 예측에 중복 구·월이 있습니다.")
        primary["difference"] = primary.advantage.where(
            primary.model_buy, 0.0
        ) - primary.advantage.where(primary.conventional_buy, 0.0)
        monthly = primary.groupby("month", sort=True).difference.mean()
        blocks = nonoverlap_blocks(monthly.index, block_months)
        comparison = {
            "model": PRIMARY_MODEL[0],
            "feature_group": PRIMARY_MODEL[1],
            "reference": "conventional_jeonse_ratio_rule",
            "paired_rows": len(primary),
            "months": int(monthly.size),
            "mean_advantage_difference_pp": float(primary.difference.mean()),
            "block_months": block_months,
            "effective_nonoverlap_blocks": blocks,
            "ci_95": None,
            "status": "insufficient_blocks",
        }
        if blocks >= 5:
            boot = monthly_block_bootstrap(monthly, block_months=block_months, seed=seed)
            comparison.update(ci_95=boot["ci_95"], status=boot["status"])
            comparison["ci_basis"] = "month-mean differences, moving blocks"
    return _json_safe(
        {
            "rows_dropped_missing_panel_values": dropped,
            "district_months": len(common),
            "months": int(common.month.nunique()),
            "first_month": str(common.month.min()) if len(common) else None,
            "last_month": str(common.month.max()) if len(common) else None,
            "actual_buy_share": float(common.actual_buy.mean()) if len(common) else None,
            "mean_break_even_pct": float(common.break_even_pct.mean()) if len(common) else None,
            "models": models,
            "conventional": conventional,
            "primary_comparison": comparison,
        }
    )


# --------------------------------------------------------------------------- runner


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_panel(directory: Path) -> tuple[pd.DataFrame, dict]:
    panel = pd.read_csv(directory / "district_month.csv", dtype={"gu_code": str})
    manifest = json.loads((directory / "manifest.json").read_text())
    return panel, manifest


def run_rq3(root: Path) -> dict:
    from housing_workbench.clustering import cluster_districts

    panels = {
        "lexicon": root / "artifacts/seoul-full-news-v1-panel",
        "classifier": root / "artifacts/seoul-newsk-v1-panel",
        # Appendix K: the LLM-label panel is replaced by the classifier location panel.
        "classifier_location": root / "artifacts/seoul-newskl-v1-panel",
    }
    lexicon, _ = _load_panel(panels["lexicon"])
    clustering = cluster_districts(lexicon, training_end=CLUSTER_TRAINING_END, seed=42)
    assignments = pd.DataFrame(clustering["assignments"])
    runs = []
    for measure, directory in panels.items():
        panel, manifest = _load_panel(directory)
        for horizon in (24, 6):
            runs.append(
                {
                    "measure": measure,
                    "panel_run_id": manifest["run_id"],
                    "panel_sha256": _sha256(directory / "district_month.csv"),
                    "role": "primary" if (measure, horizon) == ("lexicon", 24) else "sensitivity",
                    **rq3_interaction_test(
                        panel,
                        assignments,
                        horizon=horizon,
                        as_of_month=panel_as_of_month(manifest),
                    ),
                }
            )
    counts = assignments.cluster_name.value_counts().sort_index()
    return {
        "model": "target ~ news_tone × C(type) + price_per_m2 + jeonse_ratio + base_rate + trade_cnt + ret_12m",
        "clustering": {
            "training_end": clustering["training_end_actual"],
            "seed": clustering["seed"],
            "selected_k": clustering["selected_k"],
            "status": clustering["status"],
            "feature_digest_sha256": clustering["feature_digest_sha256"],
            "districts_per_type": {str(name): int(count) for name, count in counts.items()},
            "source_panel": "seoul-full-news-v1-panel (price features identical in all three panels)",
        },
        "runs": runs,
        "limitation": (
            "구·월의 약 96%가 서울 월 값으로 대체된 뉴스 지수라 구별 변동이 거의 없습니다. "
            "상호작용은 같은 서울 지수에 대한 유형별 반응 차이로만 식별되며 인과 효과가 아닙니다."
        ),
    }


def run_kpi(root: Path) -> dict:
    run = root / "artifacts/seoul-full-news-v1-models"
    manifest = json.loads((run / "manifest.json").read_text())
    experiment = manifest["experiment"]
    horizon, lag = experiment["horizon_months"], experiment["reporting_lag_months_assumed"]
    if horizon != KPI_ASSUMPTIONS["months"]:
        raise ValueError("KPI 사후 검증은 24개월 주 실행 예측만 사용합니다.")
    panel = pd.read_csv(
        root / "artifacts/seoul-full-news-v1-panel/district_month.csv", dtype={"gu_code": str}
    )
    frame = price_labels(panel, horizon, lag)
    holdout_metrics = pd.read_csv(run / "metrics.csv")
    rolling_metrics = pd.read_csv(run / "rolling_audit/metrics.csv")

    def derived_train_end(start: str, end: str, as_of: str) -> str:
        train, _ = holdout_masks(frame, start, end, as_of_month=as_of)
        return str(frame.loc[train, "month"].max())

    coverage = experiment["evaluation_coverage"]
    holdout_end = derived_train_end(
        coverage["requested_start"], coverage["requested_end"], experiment["as_of_month"]
    )
    if set(holdout_metrics.train_end.astype(str)) != {holdout_end}:
        raise ValueError("holdout 학습 종료 월이 metrics.csv와 다릅니다.")
    holdout_thresholds = {None: conventional_threshold(frame, holdout_end)}

    rolling = experiment["rolling_validation"]
    rolling_thresholds = {}
    for window in rolling["folds"]:
        end = derived_train_end(window["start"], window["end"], rolling["label_cutoff"])
        recorded = set(
            rolling_metrics.loc[rolling_metrics.fold.eq(window["fold"]), "train_end"].astype(str)
        )
        if recorded != {end}:
            raise ValueError(
                f"반복 검증 {window['fold']}회차 학습 종료 월이 metrics.csv와 다릅니다."
            )
        rolling_thresholds[int(window["fold"])] = {
            **conventional_threshold(frame, end),
            "fold": int(window["fold"]),
            "test_start": window["start"],
            "test_end": window["end"],
        }

    holdout_predictions = pd.read_csv(run / "predictions.csv", dtype={"gu_code": str})
    rolling_predictions = pd.read_csv(run / "rolling_audit/predictions.csv", dtype={"gu_code": str})
    pooled_predictions = pd.concat(
        [holdout_predictions.assign(fold=0), rolling_predictions], ignore_index=True
    )
    pooled_thresholds = {
        0: holdout_thresholds[None]["threshold"],
        **{fold: item["threshold"] for fold, item in rolling_thresholds.items()},
    }
    scopes = {
        "holdout": kpi_evaluation(
            holdout_predictions, panel, {None: holdout_thresholds[None]["threshold"]}
        ),
        "rolling": kpi_evaluation(
            rolling_predictions,
            panel,
            {fold: item["threshold"] for fold, item in rolling_thresholds.items()},
        ),
        "pooled": kpi_evaluation(pooled_predictions, panel, pooled_thresholds),
    }
    return {
        "run_id": manifest["run_id"],
        "predictions_sha256": {
            "holdout": _sha256(run / "predictions.csv"),
            "rolling": _sha256(run / "rolling_audit/predictions.csv"),
        },
        "assumptions": KPI_ASSUMPTIONS,
        "rules": {
            "truth": "실제 24개월 변동률 ≥ 손익분기 변동률이면 매수 유리",
            "model": "예측 24개월 변동률 ≥ 손익분기 변동률이면 매수",
            "conventional": "전세가율 ≥ 그 예측의 학습 기간(패널 시작~학습 종료 월, 전 구) 전세가율 중앙값이면 매수",
            "realized_advantage": "매수 신호면 실제 변동률 − 손익분기(%p), 전세 신호면 0",
        },
        "conventional_thresholds": {
            "holdout": holdout_thresholds[None],
            "rolling": list(rolling_thresholds.values()),
        },
        "primary": "pooled XGBoost B1 vs conventional; holdout and rolling reported separately",
        "scopes": scopes,
    }


def run_plan_tests(root: Path) -> dict:
    return {"rq3": run_rq3(root), "kpi": run_kpi(root), "deviations": DEVIATIONS}


def _summary(result: dict) -> str:
    lines = []
    for item in result["rq3"]["runs"]:
        wald = item["joint_wald"]
        slopes = ", ".join(
            f"{s['cluster_name']} {s['news_tone_slope']:.2f} [{s['ci_95'][0]:.2f}, {s['ci_95'][1]:.2f}]"
            for s in item["news_tone_slopes"]
        )
        lines.append(
            f"RQ3 {item['measure']} h{item['horizon_months']} n={item['sample']['rows']} "
            f"months={item['sample']['months']} Wald χ²({wald['df']})={wald['statistic']:.2f} "
            f"p={wald['p_value']:.4f} | {slopes}"
        )
    for scope, item in result["kpi"]["scopes"].items():
        primary, conventional = item["primary_comparison"], item["conventional"]
        lines.append(
            f"KPI {scope}: n={item['district_months']} conventional precision="
            f"{conventional['precision']} adv={conventional['mean_realized_advantage_pp']:.2f} | "
            f"XGB-B1 − conv = {primary['mean_advantage_difference_pp']:.2f}pp "
            f"blocks={primary['effective_nonoverlap_blocks']} ({primary['status']})"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, default=Path("artifacts/plan-tests-v1/results.json"))
    args = parser.parse_args(argv)
    result = run_plan_tests(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=1, allow_nan=False) + "\n")
    print(_summary(result))
    print(f"저장: {args.output}")


if __name__ == "__main__":
    main()
