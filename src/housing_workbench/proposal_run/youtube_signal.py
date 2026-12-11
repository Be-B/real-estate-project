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


TRANSCRIPT_FILES = ["labels_transcript_private.parquet", "labels_transcript_s400_private.parquet"]
M10_FILE = "labels_transcript_m10_private.parquet"  # plan supplement 3 (§17.14)
LABEL_COLUMNS = ["is_forecast", "direction", "region"]


def corrected_labels(title: pd.DataFrame, transcript: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Plan supplement 2. title: video_id, published + LABEL_COLUMNS; transcript: video_id + LABEL_COLUMNS.

    T1 = transcript labels only (videos with a title row, for the publish date);
    T2 = title labels with transcript labels swapped in where available.
    """
    tr = transcript.drop_duplicates("video_id").set_index("video_id")[LABEL_COLUMNS]
    dates = title.set_index("video_id")["published"]
    t1 = tr[tr.index.isin(dates.index)].assign(published=dates).reset_index()
    t2 = title.set_index("video_id").copy()
    hit = t2.index.isin(tr.index)
    t2.loc[hit, LABEL_COLUMNS] = tr.loc[t2.index[hit], LABEL_COLUMNS].to_numpy()
    return {"T1_transcript_only": t1, "T2_title_corrected": t2.reset_index()}


def run_transcript(
    ctx: dict,
    out: Path,
    title: pd.DataFrame,
    transcript: pd.DataFrame,
    slug: str = "10c_youtube_transcript",
) -> dict:
    variants = corrected_labels(title, transcript)
    result = {"stage": {"slug": slug, "act": "전",
                        "title": "유튜브 예측 신호, 자막 라벨 (보조·탐색적)", "proposal": "§4.4 유튜브 보조, 변수 대체"},
              "note": "y1_vs_b1의 notice 문구는 댓글 논조용으로 고정된 문장이며 이 신호에는 해당하지 않습니다.",
              "variants": []}  # fmt: skip
    for name, labels in variants.items():
        signal = monthly_signal(labels)
        panel = attach(ctx["panel"], signal)
        window = signal[signal["month"].between(config.YOUTUBE_ORIGIN_START, ctx["as_of_month"])]
        entry = {"name": name, "videos": int(len(labels)),
                 "signal": {"months_with_forecasts_from_2020": int(len(window)),
                            "months_available": int(window["yf_available"].sum()),
                            "mean_down_share": _clean(float(window["yf_down_share"].mean()))},
                 "horizons": [{"horizon_months": h,
                               "forecast_signal": _fit(panel, ctx["events"], ctx["as_of_month"], h, COLUMNS, "yf_available")}
                              for h in config.YOUTUBE_HORIZONS]}  # fmt: skip
        result["variants"].append(entry)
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
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--transcript", action="store_true", help="plan supplement 2 (10c)")
    parser.add_argument(
        "--m10", action="store_true", help="plan supplement 3 (10d): adds the §17.14 labels"
    )
    args = parser.parse_args(argv)
    args.transcript = args.transcript or args.m10
    slug = (
        "10d_youtube_transcript_m10"
        if args.m10
        else "10c_youtube_transcript"
        if args.transcript
        else "10b_youtube_forecast"
    )
    if args.out is None:
        args.out = Path("artifacts/proposal-run-v1") / slug
    if (args.out / "result.json").exists():
        raise SystemExit(f"이미 결과가 있습니다: {args.out}")
    ctx: dict = {"results": {}}
    with tempfile.TemporaryDirectory() as tmp:
        stage_data(ctx, Path(tmp))
    labels = yc.dataset()[["video_id", "published", *LABEL_COLUMNS]]
    if args.transcript:
        from housing_workbench import youtube_forecast_labels as yl

        files = [*TRANSCRIPT_FILES, *([M10_FILE] if args.m10 else [])]
        transcript = pd.concat([pd.read_parquet(yl.OUT / f) for f in files], ignore_index=True)
        result = run_transcript(ctx, args.out, labels, transcript, slug)
        print(
            json.dumps(
                [
                    {"name": v["name"], "videos": v["videos"], **v["signal"]}
                    for v in result["variants"]
                ],
                ensure_ascii=False,
            )
        )
        return 0
    result = run(ctx, args.out, labels)
    print(json.dumps(result["signal"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
