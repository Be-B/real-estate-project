"""10b: YouTube forecast signal (§17 AI labels) in the stage-10 YouTube auxiliary slot.

Plan: docs/proposal-run-plan.md, supplement "유튜브 예측 신호로 RQ2 보조 분석" (exploratory).
Seoul-wide monthly variables from directional forecasts in the §17.4 scored regions:
yf_down_share, yf_log_count, yf_available (>= 5 forecasts). Month t is known at the end of t.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.news_inference import paired_news_gain
from housing_workbench.proposal_run import config
from housing_workbench.proposal_run.modeling import run_split
from housing_workbench.proposal_run.preparation import build_feature_frame
from housing_workbench.youtube_sentiment import y1_vs_b1_differences

REGIONS = {"서울", "서울_구", "수도권", "전국_불명"}
MIN_FORECASTS = 5
COLUMNS = ["yf_down_share", "yf_log_count", "yf_available"]


def monthly_signal(labels: pd.DataFrame) -> pd.DataFrame:
    """labels: published (YYYY-MM-DD), is_forecast, direction, region (one row per video)."""
    f = labels[labels["is_forecast"].astype(bool) & labels["direction"].isin(["상승", "하락"])
               & labels["region"].isin(REGIONS)]  # fmt: skip
    g = f.assign(month=f["published"].str[:7], down=f["direction"].eq("하락")).groupby("month")
    out = pd.DataFrame({"n": g.size(), "down": g["down"].mean()}).reset_index()
    out["yf_available"] = (out["n"] >= MIN_FORECASTS).astype(int)
    out["yf_down_share"] = out["down"].where(out["yf_available"].eq(1))
    out["yf_log_count"] = np.log1p(out["n"])
    return out[["month", *COLUMNS]]


def attach(panel: pd.DataFrame, signal: pd.DataFrame) -> pd.DataFrame:
    merged = panel.drop(columns=[c for c in COLUMNS if c in panel], errors="ignore").merge(
        signal, on="month", how="left"
    )
    merged["yf_available"] = merged["yf_available"].fillna(0).astype(int)
    merged["yf_log_count"] = merged["yf_log_count"].fillna(0.0)
    return merged


def _clean(value):
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _fit(
    panel: pd.DataFrame,
    events,
    as_of_month: str,
    horizon: int,
    columns: list[str] | None,
    flag: str,
) -> dict:
    as_of = pd.Period(as_of_month, freq="M")
    test_end = str(as_of - horizon - config.REPORTING_LAG)
    frame = build_feature_frame(panel, events, horizon)
    fit = run_split(frame, panel, test_start=config.YOUTUBE_TEST_START, test_end=test_end, as_of_month=as_of_month,
                    horizon=horizon, origin_start=config.YOUTUBE_ORIGIN_START, youtube=True,
                    youtube_columns=columns, youtube_flag=flag)  # fmt: skip
    pred = fit["predictions"]
    metrics = [{k: _clean(v) for k, v in r.items()} for r in fit["metrics"].to_dict("records")]
    return {"split": fit["context"], "metrics": metrics,
            "y1_vs_b1": y1_vs_b1_differences(pred, block_months=horizon, seed=config.SEED)
            if pred.feature_group.eq("Y1").any() else {"status": "Y1 not included"},
            "b1_vs_b0": paired_news_gain(pred, horizon=horizon, seed=config.SEED)}  # fmt: skip


def run(ctx: dict, out: Path, labels: pd.DataFrame) -> dict:
    signal = monthly_signal(labels)
    panel = attach(ctx["panel"], signal)
    window = signal[signal["month"].between(config.YOUTUBE_ORIGIN_START, ctx["as_of_month"])]
    result = {"stage": {"slug": "10b_youtube_forecast", "act": "전", "title": "유튜브 예측 신호 (보조·탐색적)",
                        "proposal": "§4.4 유튜브 보조, 변수 대체"},
              "signal": {"months_from_2020": int(len(window)), "months_available": int(window["yf_available"].sum()),
                         "mean_down_share": _clean(float(window["yf_down_share"].mean()))},
              "horizons": []}  # fmt: skip
    for h in config.YOUTUBE_HORIZONS:
        result["horizons"].append({"horizon_months": h,
                                   "forecast_signal": _fit(panel, ctx["events"], ctx["as_of_month"], h, COLUMNS, "yf_available"),
                                   "comment_tone": _fit(panel, ctx["events"], ctx["as_of_month"], h, None, "yt_available")})  # fmt: skip
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    import argparse
    import tempfile

    from housing_workbench import youtube_classifier as yc
    from housing_workbench.proposal_run.data import stage_data

    parser = argparse.ArgumentParser(prog="python -m housing_workbench.proposal_run.youtube_signal")
    parser.add_argument(
        "--out", type=Path, default=Path("artifacts/proposal-run-v1/10b_youtube_forecast")
    )
    args = parser.parse_args(argv)
    if (args.out / "result.json").exists():
        raise SystemExit(f"이미 결과가 있습니다: {args.out}")
    ctx: dict = {"results": {}}
    with tempfile.TemporaryDirectory() as tmp:
        stage_data(ctx, Path(tmp))
    labels = yc.dataset()[["published", "is_forecast", "direction", "region"]]
    result = run(ctx, args.out, labels)
    print(json.dumps(result["signal"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
