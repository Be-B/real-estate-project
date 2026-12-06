"""Per-district news effects and district traits (improvement-protocol appendix L).

No LLM and no new model selection: the saved 6-month predictions are split by district.

    python -m housing_workbench.district_effects shuffled --models DIR [DIR ...]
    python -m housing_workbench.district_effects analyze --output JSON
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

PROTOCOL = "docs/improvement-protocol.md 부록 L"
ART = Path("artifacts")
MEASURES = {
    "lexicon": "seoul-horizon-h6-models",
    "classifier_title": "seoul-newsk-h6-models",
    "classifier_location": "seoul-newskl-h6-models",
    "wide_title": "seoul-widet-h6-models",
    "wide_body": "seoul-wideb-h6-models",
}
PRIMARY = "classifier_location"
MODELS = ["선형회귀", "랜덤포레스트", "XGBoost"]
HORIZON = 6
SEED = 42
PERMUTATIONS = 10_000
FIRST_HALF_END = "2024-02"
TEST_START = "2022-01"
TEST_MONTHS = 52  # 2022-01..2026-04 forecast origins
TRAIN = ("2014-01", "2021-12")
TRAITS = {
    "price_level": "평균 ㎡당 가격",
    "price_volatility": "월 가격 변동률 표준편차",
    "trade_volume": "평균 거래 건수",
    "jeonse_ratio": "평균 전세가율",
    "news_volume": "평균 뉴스 기사 수",
    "own_tone_share": "구 자체 논조가 있는 달 비율",
    "building_age": "평균 건물 연식",
}
SHUFFLED = "placebo_seed42_predictions.csv"


def _predictions(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"gu_code": str, "month": str})


def monthly_gain(predictions: pd.DataFrame, model: str) -> pd.DataFrame:
    """Per district-month |error| of B1 minus B0 for one model (negative = news helps)."""
    side = predictions.loc[predictions.model.eq(model)]
    keys = ["gu_code", "gu", "month"]
    b0 = side.loc[side.feature_group.eq("B0"), [*keys, "y_true", "y_pred"]]
    b1 = side.loc[side.feature_group.eq("B1"), [*keys, "y_true", "y_pred"]]
    paired = b0.merge(b1, on=keys, suffixes=("_b0", "_b1"), validate="one_to_one")
    if not np.allclose(paired.y_true_b0, paired.y_true_b1):
        raise ValueError(f"{model}: B0와 B1의 정답 값이 다릅니다.")
    paired["gain"] = (paired.y_true_b1 - paired.y_pred_b1).abs() - (
        paired.y_true_b0 - paired.y_pred_b0
    ).abs()
    return paired[[*keys, "gain"]].sort_values(["gu_code", "month"]).reset_index(drop=True)


def block_ci(values: np.ndarray, block: int = HORIZON, reps: int = 2000, seed: int = SEED):
    """Moving-block bootstrap 95% CI of the mean; None with fewer than 5 blocks."""
    n = len(values)
    if n // block < 5:
        return None
    rng = np.random.default_rng(seed)
    starts = np.arange(n - block + 1)
    need = int(np.ceil(n / block))
    means = np.empty(reps)
    for r in range(reps):
        picks = rng.choice(starts, size=need)
        sample = np.concatenate([values[s : s + block] for s in picks])[:n]
        means[r] = sample.mean()
    return [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


def district_dm_p(values: np.ndarray, horizon: int = HORIZON) -> float | None:
    from housing_workbench.forecast_tests import diebold_mariano

    result = diebold_mariano(values, horizon)
    return result.get("p_value")


def permutation_spearman(x, y, *, reps=PERMUTATIONS, seed=SEED, alternative="two-sided"):
    x, y = np.asarray(x, float), np.asarray(y, float)
    rho = float(spearmanr(x, y).statistic)
    rng = np.random.default_rng(seed)
    null = np.array([spearmanr(x, rng.permutation(y)).statistic for _ in range(reps)])
    if alternative == "greater":
        p = (1 + np.sum(null >= rho)) / (reps + 1)
    else:
        p = (1 + np.sum(np.abs(null) >= abs(rho))) / (reps + 1)
    return rho, float(p)


def traits(panel: pd.DataFrame) -> pd.DataFrame:
    train = panel.loc[panel.month.between(*TRAIN)].sort_values(["gu_code", "month"]).copy()
    train["price_change"] = train.groupby("gu_code").price_per_m2.pct_change() * 100
    grouped = train.groupby("gu_code")
    return pd.DataFrame(
        {
            "price_level": grouped.price_per_m2.mean(),
            "price_volatility": grouped.price_change.std(),
            "trade_volume": grouped.trade_cnt.mean(),
            "jeonse_ratio": grouped.jeonse_ratio.mean(),
            "news_volume": grouped.news_count.mean(),
            "own_tone_share": 1 - grouped.used_seoul_fallback.mean(),
            "building_age": grouped.bldg_age.mean(),
        }
    )


def per_district(gains: pd.DataFrame) -> pd.DataFrame:
    from housing_workbench.signal_search import benjamini_hochberg

    rows = []
    for (code, gu), part in gains.groupby(["gu_code", "gu"]):
        values = part.sort_values("month").gain.to_numpy()
        # Project rule: withhold the CI (and DM) when calendar months are missing.
        complete = len(values) == TEST_MONTHS
        first = part.loc[part.month.le(FIRST_HALF_END)].gain
        second = part.loc[part.month.gt(FIRST_HALF_END)].gain
        rows.append(
            {
                "gu_code": code,
                "gu": gu,
                "months": int(len(values)),
                "diff": float(values.mean()),
                "complete_months": complete,
                "ci_95": block_ci(values) if complete else None,
                "dm_p": district_dm_p(values) if complete else None,
                "diff_first_half": float(first.mean()),
                "diff_second_half": float(second.mean()),
            }
        )
    frame = pd.DataFrame(rows)
    p = frame.dm_p.astype(float)
    frame["fdr_q"] = np.nan
    ok = p.notna()
    frame.loc[ok, "fdr_q"] = benjamini_hochberg(p[ok].to_numpy())
    return frame


def analyze_run(run: str, shuffled: bool = False) -> dict:
    from housing_workbench.signal_search import benjamini_hochberg

    directory = ART / run
    predictions = _predictions(directory / (SHUFFLED if shuffled else "predictions.csv"))
    manifest = json.loads((directory / "manifest.json").read_text())
    panel = pd.read_csv(
        ART / manifest["parent_run_id"] / "district_month.csv", dtype={"gu_code": str}
    )
    trait_frame = traits(panel)
    out = {"run_id": run, "parent_panel": manifest["parent_run_id"], "models": []}
    for model in MODELS:
        districts = per_district(monthly_gain(predictions, model))
        rho, p = permutation_spearman(
            districts.diff_first_half, districts.diff_second_half, alternative="greater"
        )
        merged = districts.set_index("gu_code").join(trait_frame)
        trait_rows = []
        for key in TRAITS:
            r, tp = permutation_spearman(merged["diff"], merged[key])
            trait_rows.append({"trait": key, "label": TRAITS[key], "spearman": r, "perm_p": tp})
        q = benjamini_hochberg([t["perm_p"] for t in trait_rows])
        for row, value in zip(trait_rows, q, strict=True):
            row["fdr_q"] = float(value)
        constant = [k for k in TRAITS if merged[k].nunique() <= 5]
        record = {
            "model": model,
            "stage2_significant": p < 0.05,
            "trait_interpretation": "confirmatory_candidate" if p < 0.05 else "descriptive_only",
            "near_constant_traits": constant,
            "stability": {
                "spearman_first_vs_second_half": rho,
                "perm_p_one_sided": p,
                "first_half": f"{TEST_START}~{FIRST_HALF_END}",
                "second_half": f"{_next(FIRST_HALF_END)}~",
            },
            "districts_fdr_10pct": int((districts.fdr_q < 0.10).sum()),
            "districts_ci_excludes_zero_improving": int(
                sum(ci is not None and ci[1] < 0 for ci in districts.ci_95)
            ),
            "districts_ci_excludes_zero_worsening": int(
                sum(ci is not None and ci[0] > 0 for ci in districts.ci_95)
            ),
            "traits": trait_rows,
        }
        if not shuffled:
            record["districts"] = districts.replace({np.nan: None}).to_dict("records")
        else:
            record["district_diff_sd"] = float(districts["diff"].std())
            record["best_district_diff"] = float(districts["diff"].min())
        out["models"].append(record)
    if not shuffled:
        out["traits_by_district"] = (
            trait_frame.reset_index().replace({np.nan: None}).to_dict("records")
        )
    return out


def _next(month: str) -> str:
    return (pd.Period(month, "M") + 1).strftime("%Y-%m")


def regenerate_shuffled(run: str, seed: int = SEED) -> Path:
    """Seed-42 within-district shuffled B1 predictions (appendix I/J placebo), saved privately."""
    from housing_workbench.artifacts import load_bundle
    from housing_workbench.experiments import run_holdout
    from housing_workbench.signal_search import REPORTING_LAG, identity
    from housing_workbench.wide_news import within_district_shuffle

    directory = ART / run
    target = directory / SHUFFLED
    if target.exists():
        return target
    manifest = json.loads((directory / "manifest.json").read_text())
    bundle = load_bundle(ART / manifest["parent_run_id"])
    as_of = pd.Timestamp(bundle.manifest["data_as_of"]).strftime("%Y-%m")
    kwargs = dict(
        test_start=TEST_START,
        test_end=pd.read_csv(directory / "metrics.csv").test_end.astype(str).iloc[0],
        horizon=HORIZON,
        reporting_lag=REPORTING_LAG,
        as_of_month=as_of,
    )
    _, shuffled, _ = run_holdout(within_district_shuffle(bundle.panel, seed), **kwargs)
    saved = _predictions(directory / "predictions.csv")
    check = identity(shuffled, saved, groups=["baseline", "B0"])
    if not check["identical"]:
        raise ValueError(f"{run}: 섞기 재현에서 B0 예측이 저장본과 다릅니다. {check}")
    shuffled.to_csv(target, index=False)
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.district_effects")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("shuffled")
    p.add_argument("--runs", nargs="+", default=list(MEASURES.values()))
    p = sub.add_parser("analyze")
    p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "shuffled":
            for run in args.runs:
                print(f"{run}: {regenerate_shuffled(run)}", flush=True)
            return 0
        result = {
            "protocol": PROTOCOL,
            "status": "exploratory",
            "horizon_months": HORIZON,
            "primary_measure": PRIMARY,
            "permutations": PERMUTATIONS,
            "seed": SEED,
            "measures": {},
        }
        for measure, run in MEASURES.items():
            entry = analyze_run(run)
            if (ART / run / SHUFFLED).exists():
                entry["placebo_seed42"] = analyze_run(run, shuffled=True)
            result["measures"][measure] = entry
            print(
                measure
                + ": "
                + ", ".join(
                    f"{m['model']} 안정성 ρ={m['stability']['spearman_first_vs_second_half']:+.2f}"
                    f"(p={m['stability']['perm_p_one_sided']:.3f})"
                    for m in entry["models"]
                ),
                flush=True,
            )
        result["created_at"] = datetime.now(UTC).isoformat()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    except (ValueError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
