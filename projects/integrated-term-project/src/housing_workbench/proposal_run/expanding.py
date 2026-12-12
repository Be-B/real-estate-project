"""10e: re-fit at every test origin month with an expanding window (plan supplement 6, post hoc).

For each test origin month t (2022-01..2024-10) ``modeling.run_split`` is called once; training
uses every origin whose label was published before t. Groups B0 and B1 only. Aggregates only.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.news_inference import paired_news_gain
from housing_workbench.plan_tests import PRIMARY_MODEL, break_even_pct, decision_metrics
from housing_workbench.proposal_run import config
from housing_workbench.proposal_run.modeling import run_split
from housing_workbench.validation import holdout_masks

MODELS = ("선형회귀", "랜덤포레스트", "XGBoost")
BASELINES = ("과거 평균", "직전 변동률 지속")
GROUPS = ("B0", "B1")
TOL = 5e-4
EQUIVALENCE_TOL = 1e-6


def origin_months() -> list[str]:
    return [str(p) for p in pd.period_range(config.TEST_START, config.TEST_END, freq="M")]


def expected_train_end(month: str) -> str:
    """Last origin whose label is published before ``month`` (label month + reporting lag)."""
    return str(pd.Period(month, freq="M") - config.HORIZON - config.REPORTING_LAG - 1)


def single_month_frame(frame: pd.DataFrame, month: str) -> pd.DataFrame:
    """Feature frame whose test window [month, month + 1] holds only ``month``'s real rows.

    ``holdout_masks`` rejects a test window with fewer than two months, so month + 1 carries a
    copy of month's rows (ignored afterwards). Training depends on the window start only.
    """
    nxt = str(pd.Period(month, freq="M") + 1)
    keep = frame.loc[frame.month.le(month)]
    copy = frame.loc[frame.month.eq(month)].assign(month=nxt)
    return pd.concat([keep, copy], ignore_index=True)


def fit_month(ctx: dict, month: str) -> dict:
    nxt = str(pd.Period(month, freq="M") + 1)
    fit = run_split(
        single_month_frame(ctx["features"], month),
        ctx["panel"],
        test_start=month,
        test_end=nxt,
        as_of_month=ctx["as_of_month"],
        horizon=config.HORIZON,
    )
    preds = fit["predictions"]
    fit["predictions"] = preds.loc[preds.month.eq(month)].reset_index(drop=True)
    return fit


def training_rows(frame: pd.DataFrame, month: str, as_of_month: str) -> pd.DataFrame:
    """Origins used for training when ``month`` is the single test month."""
    window = single_month_frame(frame, month)
    mask, _ = holdout_masks(
        window, month, str(pd.Period(month, freq="M") + 1), as_of_month=as_of_month
    )
    return window.loc[mask]


def mae_table(predictions: pd.DataFrame) -> dict:
    out = {}
    for (model, group), part in predictions.groupby(["model", "feature_group"], sort=False):
        out[f"{model}|{group}"] = float((part.y_pred - part.y_true).abs().mean())
    return out


def by_origin_year(predictions: pd.DataFrame) -> list[dict]:
    rows = []
    for year, part in predictions.groupby(predictions.month.str[:4]):
        for (model, group), sub in part.groupby(["model", "feature_group"], sort=False):
            rows.append(
                {
                    "origin_year": year,
                    "model": model,
                    "feature_group": group,
                    "rows": len(sub),
                    "mae_pp": float((sub.y_pred - sub.y_true).abs().mean()),
                    "mean_prediction_pp": float(sub.y_pred.mean()),
                    "mean_actual_pp": float(sub.y_true.mean()),
                }
            )
    return rows


def buy_signals(predictions: pd.DataFrame, panel: pd.DataFrame) -> dict:
    """Stage-12 buy signal (prediction >= break-even) for XGBoost + news; same merge and drop."""
    rows = predictions.loc[
        predictions.model.eq(PRIMARY_MODEL[0]) & predictions.feature_group.eq(PRIMARY_MODEL[1])
    ].merge(
        panel[["gu_code", "gu", "month", "price_per_m2", "jeonse_per_m2", "base_rate"]],
        on=["gu_code", "gu", "month"],
        how="left",
    )
    rows = rows.dropna(subset=["price_per_m2", "jeonse_per_m2", "base_rate"])
    rows["break_even"] = [
        break_even_pct(p, j, r)
        for p, j, r in zip(rows.price_per_m2, rows.jeonse_per_m2, rows.base_rate, strict=True)
    ]
    buy = rows.y_pred.ge(rows.break_even)
    actual = rows.y_true.ge(rows.break_even)
    metrics = decision_metrics(actual, buy, rows.y_true - rows.break_even)
    metrics["buy_share"] = float(buy.mean())
    metrics["actual_buy_share"] = float(actual.mean())
    metrics["by_origin_year"] = [
        {
            "origin_year": year,
            "rows": len(part),
            "buy_share": float(buy.loc[part.index].mean()),
            "actual_buy_share": float(actual.loc[part.index].mean()),
        }
        for year, part in rows.groupby(rows.month.str[:4])
    ]
    return metrics


def main(argv: list[str] | None = None) -> int:
    import argparse
    import tempfile

    from housing_workbench.proposal_run.data import stage_data
    from housing_workbench.proposal_run.prediction import holdout
    from housing_workbench.proposal_run.preparation import stage_features, stage_text

    parser = argparse.ArgumentParser(prog="python -m housing_workbench.proposal_run.expanding")
    parser.add_argument("--out", type=Path, default=Path("artifacts/proposal-run-v1/10e_expanding"))
    args = parser.parse_args(argv)
    if (args.out / "result.json").exists():
        raise SystemExit(f"이미 결과가 있습니다: {args.out}")
    ctx: dict = {"results": {}}
    with tempfile.TemporaryDirectory() as tmp:
        stage_data(ctx, Path(tmp))
        stage_features(ctx, Path(tmp))
        stage_text(ctx, Path(tmp))

    # Reproduction check: the fixed-split path must give the stage-10 numbers.
    fixed = holdout(ctx)
    published = json.loads(
        (config.ROOT / "artifacts/proposal-run-v1/10_rq2/result.json").read_text(encoding="utf-8")
    )["holdout"]["metrics"]
    fixed_mae = {f"{r['model']}|{r['feature_group']}": float(r["mae_pp"]) for r in published}
    got = mae_table(fixed["predictions"])
    diffs = {k: got[k] - v for k, v in fixed_mae.items() if k in got}
    repro = {
        "rows": int(fixed["context"]["n_test"]),
        "xgboost_b1_mae_pp": got["XGBoost|B1"],
        "historical_mean_mae_pp": got["과거 평균|baseline"],
        "max_abs_difference_vs_stage10_pp": max(abs(v) for v in diffs.values()),
        "models_compared": len(diffs),
    }
    repro["passed"] = bool(
        repro["rows"] == 748
        and abs(got["XGBoost|B1"] - 44.489) < TOL
        and abs(got["과거 평균|baseline"] - 23.193) < TOL
        and repro["max_abs_difference_vs_stage10_pp"] < TOL
        and len(diffs) == len(fixed_mae)
    )
    if not repro["passed"]:
        raise SystemExit(f"재현 검사 실패: {json.dumps(repro, ensure_ascii=False)}")
    print(json.dumps(repro, ensure_ascii=False), flush=True)

    started = time.time()
    parts, contexts = [], []
    for i, month in enumerate(origin_months(), start=1):
        fit = fit_month(ctx, month)
        context = fit["context"]
        if context["train_end"] != expected_train_end(month):
            raise SystemExit(f"학습 끝 월이 규칙과 다릅니다: {month} {context['train_end']}")
        if set(fit["groups"]) != set(GROUPS):
            raise SystemExit(f"변수군이 B0·B1이 아닙니다: {month} {sorted(fit['groups'])}")
        parts.append(fit["predictions"])
        contexts.append(
            {
                "test_month": month,
                "train_end": context["train_end"],
                "n_train": context["n_train"],
                "train_months": context["train_months"],
            }
        )
        print(f"{i}/34 {month} train_end={context['train_end']} n_train={context['n_train']} "
              f"elapsed={time.time() - started:.0f}s", flush=True)  # fmt: skip
    predictions = pd.concat(parts, ignore_index=True)

    # Equivalence check: the first month has the same training rows as the fixed split.
    first = origin_months()[0]
    a = predictions.loc[predictions.month.eq(first)].sort_values(
        ["model", "feature_group", "gu_code"]
    )
    b = fixed["predictions"]
    b = b.loc[b.month.eq(first)].sort_values(["model", "feature_group", "gu_code"])
    b = b.loc[b.feature_group.isin([*GROUPS, "baseline"])]
    equivalence = float(np.abs(a.y_pred.to_numpy() - b.y_pred.to_numpy()).max())
    if len(a) != len(b) or equivalence > EQUIVALENCE_TOL:
        raise SystemExit(f"첫 달 확장 창과 고정 분할 예측이 다릅니다: {equivalence}")

    gain = paired_news_gain(predictions, horizon=config.HORIZON, seed=config.SEED)
    expanding_mae = mae_table(predictions)
    mae_rows = [
        {
            "model": k.split("|")[0],
            "feature_group": k.split("|")[1],
            "fixed_split_mae_pp": fixed_mae[k],
            "expanding_mae_pp": v,
            "expanding_minus_fixed_pp": v - fixed_mae[k],
        }
        for k, v in expanding_mae.items()
        if k in fixed_mae
    ]
    result = {
        "stage": {
            "slug": "10e_expanding",
            "title": "시험 시점마다 다시 학습 (보충 6, 사후·탐색적)",
        },
        "design": {
            "test_months": [origin_months()[0], origin_months()[-1], len(origin_months())],
            "training_rule": "정답 공표 월(원점 + 24개월 + 지연 1개월)이 시험 월보다 이른 모든 원점",
            "feature_groups": list(GROUPS),
            "single_month_window": "holdout_masks는 시험 월이 2개 미만이면 거부하므로 시험 창 [t, t+1]을 쓰고 t+1에는 t의 행 사본을 둡니다. 학습은 창 시작 월만으로 정해지므로 t의 예측은 단일 월 시험과 같고, t+1 행은 버립니다.",
            "last_training_origin": {
                "first_test_month": contexts[0],
                "last_test_month": contexts[-1],
            },
            "per_month": contexts,
            "seed": config.SEED,
        },
        "reproduction_checks": {
            **repro,
            "first_month_expanding_equals_fixed_max_abs_pp": equivalence,
        },
        "mae_fixed_vs_expanding": mae_rows,
        "baselines_expanding": [r for r in mae_rows if r["feature_group"] == "baseline"],
        "by_origin_year": by_origin_year(predictions),
        "paired_b1_minus_b0": gain,
        "xgboost_b1_buy_signal": {
            "expanding": buy_signals(predictions, ctx["panel"]),
            "fixed_split": buy_signals(fixed["predictions"], ctx["panel"]),
        },
        "notes": [
            "사후·탐색적 분석이며 10단계 판정을 대체하지 않습니다.",
            "토픽(B2)은 매월 LDA 재적합이 필요해 제외했습니다.",
            "2022년 초 원점은 학습 자료가 고정 분할과 거의 같아 차이는 주로 2023~2024년 원점에서 납니다.",
            "구간이 없으면(블록 5개 미만) '개선됐다'고 쓰지 않고 수치만 적습니다.",
        ],
        "runtime_seconds": time.time() - started,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1, default=str, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
