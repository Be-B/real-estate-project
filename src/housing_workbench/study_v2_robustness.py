"""Study v2 §8 timing robustness (post-hoc, exploratory; docs/study-v2-protocol.md §8).

    python -m housing_workbench.study_v2_robustness news --files-list F --dictionary D
    python -m housing_workbench.study_v2_robustness run

R1 adds the within-month KB weekly price move after the monthly survey reference date
(F+). R2 rebuilds the monthly news index from articles published before the survey
reference date. R3 drops price-report titles (``PRICE_REPORT_PATTERN``, fixed before the
run) and rebuilds the index. Ridge with gu fixed effects only, h = 1 and 3.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import study_v2 as v2

LABEL = "탐색적(주 결과 확인 후 추가)"
PROTOCOL = "docs/study-v2-protocol.md §8"
HORIZONS = (1, 3)
# A KB weekly index dated Monday w is released later that week; we treat it as known only
# from Friday (w + 4 days), so the week must satisfy w + 4 days <= last day of month t.
WEEKLY_RELEASE_LAG_DAYS = 4

# R3 price-report title pattern, fixed before the run (§8). Matches: price-level words
# followed by a percentage, index/statistics vocabulary, "주간", rate words, a percentage
# followed by up/down wording or arrows, and small percentages like 0.05%.
PRICE_REPORT_PATTERN = (
    r"(?:아파트값|아파트\s?가격|집값|매매가|전셋값|전세가)[^%％]{0,30}[%％]"
    r"|매매가격지수|가격지수|주간"
    r"|상승률|하락률|변동률"
    r"|[%％]\s?(?:올|내|상승|하락|↑|↓)"
    r"|0\.\d+\s?[%％]"
)
PRICE_REPORT_REGEX = re.compile(PRICE_REPORT_PATTERN)

NEWS_R2 = ["news_tone_r2", "news_count_log_r2", "seoul_tone_r2"]
NEWS_R3 = ["news_tone_r3", "news_count_log_r3", "seoul_tone_r3"]
POST = ["post_survey_ret"]
F = v2.GROUPS["F"]
GROUPS = {
    "F": F,
    "N": [*F, *v2.NEWS],
    "S": [*F, *v2.SURVEY],
    "F+": [*F, *POST],
    "S+": [*F, *POST, *v2.SURVEY],
    "N+": [*F, *POST, *v2.NEWS],
    "N_r2": [*F, *NEWS_R2],
    "N+_r2": [*F, *POST, *NEWS_R2],
    "N_r3": [*F, *NEWS_R3],
}
ADDED = {
    "F+": POST,
    "S+": v2.SURVEY,
    "N+": v2.NEWS,
    "N_r2": NEWS_R2,
    "N+_r2": NEWS_R2,
    "N_r3": NEWS_R3,
}
CHECKS = [
    ("R1", "F+", "F"),
    ("R1", "S+", "F+"),
    ("R1", "N+", "F+"),
    ("R2", "N_r2", "F"),
    ("R2", "N+_r2", "F+"),
    ("R3", "N_r3", "F"),
]
OUT = v2.OUT


def survey_reference(month: str) -> date:
    """KB monthly survey reference date: Monday of the week containing the 15th."""
    day = date(int(month[:4]), int(month[5:7]), 15)
    return day - timedelta(days=day.weekday())


def _month_end(month: str) -> date:
    return pd.Period(month, "M").end_time.date()


def post_survey_returns(kb_weekly: pd.DataFrame, months) -> pd.DataFrame:
    """Per gu-month 100 log(I_end / I_ref) of the KB weekly sale index.

    I_ref: KB week dated on the survey reference Monday (else the latest week before it).
    I_end: latest KB week released by month end (dated <= month end − 4 days).
    """
    gu = kb_weekly.loc[kb_weekly.level.eq("gu"), ["week", "gu_code", "apt_sale_index"]]
    wide = gu.pivot(index="week", columns="gu_code", values="apt_sale_index").sort_index()
    weeks = pd.to_datetime(wide.index).date
    rows = []
    for month in months:
        reference = survey_reference(month)
        cutoff = _month_end(month) - timedelta(days=WEEKLY_RELEASE_LAG_DAYS)
        ref_pos = int(np.searchsorted(weeks, reference, side="right")) - 1
        end_pos = int(np.searchsorted(weeks, cutoff, side="right")) - 1
        if ref_pos < 0 or end_pos < ref_pos:
            continue
        change = 100 * (np.log(wide.iloc[end_pos]) - np.log(wide.iloc[ref_pos]))
        for code, value in change.items():
            rows.append(
                {
                    "gu_code": code,
                    "month": month,
                    "post_survey_ret": float(value),
                    "ref_week": str(wide.index[ref_pos]),
                    "end_week": str(wide.index[end_pos]),
                    "ref_exact": weeks[ref_pos] == reference,
                }
            )
    return pd.DataFrame(rows)


def before_survey(scope: pd.DataFrame) -> pd.Series:
    """True for articles published before their month's survey reference Monday."""
    reference = scope.month.map(lambda m: survey_reference(m).isoformat())
    return scope.published_at < reference


def price_report(titles: pd.Series) -> pd.Series:
    return titles.fillna("").str.contains(PRICE_REPORT_REGEX)


def rebuild_index(scope: pd.DataFrame, suffix: str) -> pd.DataFrame:
    """direction-v1 index rules (same district rule, fallback and Seoul mean) on a subset."""
    from housing_workbench.direction_classifier import build_index
    from housing_workbench.dong_matching import _months

    index, _ = build_index(scope, _months())
    out = index[["gu_code", "month", "news_tone", "news_count", "seoul_tone"]].copy()
    out["news_count_log"] = np.log1p(out.news_count)
    out["used_seoul_fallback"] = index.used_seoul_fallback
    return out.rename(
        columns={c: f"{c}_{suffix}" for c in out.columns if c not in ("gu_code", "month")}
    )


def _stage_news(args) -> None:
    from housing_workbench.direction_classifier import build_index
    from housing_workbench.dong_matching import _months

    scope = v2.scored_scope(args.files_list, args.dictionary)
    # The full rebuild must reproduce direction-v1 before any subset is trusted.
    full, _ = build_index(scope, _months())
    saved = v2._read(v2.NEWS_INDEX)
    merged = saved.merge(full, on=["gu_code", "month"], suffixes=("", "_new"))
    reproduced = bool(
        len(merged) == len(saved)
        and np.allclose(merged.news_tone, merged.news_tone_new)
        and (merged.news_count == merged.news_count_new).all()
        and np.allclose(merged.seoul_tone, merged.seoul_tone_new)
    )
    if not reproduced:
        raise ValueError("전체 기사로 다시 만든 지수가 direction-v1과 다릅니다.")
    early = before_survey(scope)
    report = price_report(scope.title)
    r2 = rebuild_index(scope.loc[early], "r2")
    r3 = rebuild_index(scope.loc[~report], "r3")
    r2.merge(r3, on=["gu_code", "month"]).to_csv(OUT / "robustness_news.csv", index=False)
    summary = {
        "created_at": v2._now(),
        "label": LABEL,
        "reproduces_direction_v1": reproduced,
        "articles": int(len(scope)),
        "r2_kept_share": float(early.mean()),
        "r2_fallback_rows": int(r2.used_seoul_fallback_r2.sum()),
        "r3_pattern": PRICE_REPORT_PATTERN,
        "r3_dropped_share": float(report.mean()),
        "r3_dropped_articles": int(report.sum()),
        "r3_fallback_rows": int(r3.used_seoul_fallback_r3.sum()),
    }
    v2._write_json(OUT / "robustness_news_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def build_table(base: pd.DataFrame, post: pd.DataFrame, news: pd.DataFrame) -> pd.DataFrame:
    table = base.merge(
        post[["gu_code", "month", "post_survey_ret"]], on=["gu_code", "month"], how="left"
    )
    table = table.merge(news, on=["gu_code", "month"], how="left")
    columns = sorted({c for features in GROUPS.values() for c in features})
    table["complete"] = table.complete & table[columns].notna().all(axis=1)
    return table


def run_predictions(table: pd.DataFrame, seeds=v2.PLACEBO_SEEDS) -> tuple[pd.DataFrame, ...]:
    table = v2.prepare(table)
    real, placebo = [], []
    for horizon in HORIZONS:
        for group, features in GROUPS.items():
            real.append(v2.expanding_predictions(table, group, horizon, "ridge", features=features))
        for seed in seeds:
            for group, columns in ADDED.items():
                shuffled = v2.shuffle_within_gu(table, columns, seed)
                part = v2.expanding_predictions(
                    shuffled, group, horizon, "ridge", features=GROUPS[group]
                )
                part["seed"] = seed
                placebo.append(part)
        print(f"  horizon {horizon} done", flush=True)
    return pd.concat(real, ignore_index=True), pd.concat(placebo, ignore_index=True)


def placebo_diffs(predictions, placebo, group_b, group_a, horizon) -> list[float]:
    ref = v2._pair(predictions, "ridge", group_a, horizon)
    out = []
    for _, part in placebo.loc[
        placebo.feature_group.eq(group_b) & placebo.horizon.eq(horizon)
    ].groupby("seed"):
        paired = ref.merge(part, on=["gu_code", "month"], suffixes=("_a", "_b"))
        d = (paired.y_pred_b - paired.y_true_b).abs() - (paired.y_pred_a - paired.y_true_a).abs()
        out.append(float(d.groupby(paired.month).mean().mean()))
    return out


def analyze(predictions: pd.DataFrame, placebo: pd.DataFrame) -> list[dict]:
    from housing_workbench.signal_search import benjamini_hochberg

    rows = []
    for check, b, a in CHECKS:
        for horizon in HORIZONS:
            result = v2.compare(predictions, "ridge", b, a, horizon)
            result["check"] = check
            result["placebo"] = v2.placebo_p(
                result["diff_b_minus_a"], placebo_diffs(predictions, placebo, b, a, horizon)
            )
            rows.append(result)
    tested = [row for row in rows if row["p_value"] is not None]
    q = benjamini_hochberg([row["p_value"] for row in tested])
    for row in rows:
        row["bh_q"], row["significant_fdr_10pct"] = None, None
    for row, value in zip(tested, q, strict=True):
        row["bh_q"] = float(value)
        row["significant_fdr_10pct"] = bool(value < 0.10)
    return rows


def _stage_run(args) -> None:
    news_summary = json.loads((OUT / "robustness_news_summary.json").read_text())
    base = v2._read(OUT / "model_table.csv")
    kb_weekly = pd.read_csv(v2.KB_WEEKLY, dtype={"gu_code": str})
    post = post_survey_returns(kb_weekly, sorted(base.month.unique()))
    news = pd.read_csv(OUT / "robustness_news.csv", dtype={"gu_code": str})
    news = news.drop(columns=[c for c in news.columns if c.startswith("used_seoul")])
    table = build_table(base, post, news)
    predictions, placebo = run_predictions(table)
    predictions.to_csv(OUT / "robustness_predictions.csv", index=False)
    placebo.to_csv(OUT / "robustness_placebo.csv", index=False)
    comparisons = analyze(predictions, placebo)
    # Reproduction check: N − F on the robustness sample must equal the primary Q2.
    primary = json.loads((OUT / "results.json").read_text())["primary"]
    reproduced_q2 = v2.compare(predictions, "ridge", "N", "F", 1)["diff_b_minus_a"]
    used = table.loc[table.complete]
    post_used = post.merge(used[["gu_code", "month"]], on=["gu_code", "month"])
    results = {
        "created_at": v2._now(),
        "label": LABEL,
        "protocol": PROTOCOL,
        "groups": GROUPS,
        "horizons": list(HORIZONS),
        "complete_rows": int(table.complete.sum()),
        "q2_reproduced_diff": reproduced_q2,
        "q2_primary_diff": primary["Q2"]["diff_b_minus_a"],
        "r1_definition": {
            "survey_reference": "Monday of the week containing the 15th",
            "end_week": f"latest KB week dated <= month end − {WEEKLY_RELEASE_LAG_DAYS} days",
            "ref_week_exact_share": float(post_used.ref_exact.mean()),
            "zero_length_share": float((post_used.ref_week == post_used.end_week).mean()),
            "corr_post_survey_ret_target_1": float(
                used[["post_survey_ret", "target_1"]].corr().iloc[0, 1]
            ),
            "corr_post_survey_ret_news_tone": float(
                used[["post_survey_ret", "news_tone"]].corr().iloc[0, 1]
            ),
        },
        "news": news_summary,
        "comparisons": comparisons,
    }
    v2._write_json(OUT / "robustness_results.json", results)
    full = json.loads((OUT / "results.json").read_text())
    full["robustness"] = results
    v2._write_json(OUT / "results.json", full)
    for row in comparisons:
        print(
            row["check"], row["b"], "-", row["a"], f"h={row['horizon']}",
            round(row["diff_b_minus_a"], 4), row["ci_95"], row["p_value"],
            row["placebo"]["empirical_p"], row["bh_q"],
        )  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_robustness")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("news")
    p.add_argument("--files-list", type=Path, required=True)
    p.add_argument("--dictionary", type=Path, required=True)
    sub.add_parser("run")
    args = parser.parse_args(argv)
    try:
        {"news": _stage_news, "run": _stage_run}[args.command](args)
    except (ValueError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
