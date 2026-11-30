"""Study v2 §9.4 extensions (secondary, exploratory; docs/study-v2-protocol.md §9.4).

    python -m housing_workbench.study_v2_extensions q2 \
        --index dl=data/processed/direction-dl-v1/district_month_index.csv
    python -m housing_workbench.study_v2_extensions weekly-timing --files-list F --dictionary D
    python -m housing_workbench.study_v2_extensions analyze

``q2`` reruns N − F (h=1) and N+ − F+ (h=1, 3) with alternative news indexes (the DL
classifier, optionally the wide-C TF-IDF) and, as the like-for-like reference, the
direction-v1 TF-IDF index, all with the widened ridge grid ``WIDE_ALPHAS``.
``weekly-timing`` rebuilds the weekly news index from articles published before each KB
week's survey reference date (R2 only; no daily price data exists for an R1 analog).
``analyze`` applies BH-FDR 10% over the §9.5 family. Outputs are new ``dl_*`` files only.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_robustness as rob

LABEL = "보조·탐색적 (§9.4, 재현 결과 계산 전 고정)"
PROTOCOL = "docs/study-v2-protocol.md §9.4"
WIDE_ALPHAS = np.logspace(-3, 6, 19)
NARROW_MAX = float(v2.ALPHAS.max())
REFERENCE = "tfidf_v1"
COMPARISONS = (("N", "F", 1), ("N+", "F+", 1), ("N+", "F+", 3))
GROUPS = {name: rob.GROUPS[name] for name in ("F", "N", "F+", "N+")}
NEWS_GROUPS = ("N", "N+")
NEWS_COLUMNS = ["news_tone", "news_count", "seoul_tone", "used_seoul_fallback"]
WEEKLY_PAIRS = {"Q2": ("N", "F"), "Q2b": ("SN", "S")}
WEEKLY_REFERENCE_DAY = (
    "KB 주간 조사기준일 = 주간 시계열의 주 날짜(대개 월요일, 공휴일 주는 화요일). "
    "20261123-주간시계열.xlsx '요약' 시트의 매매·전세 '조사기준일'이 최신 주 날짜 2026-11-23과 "
    "같고, '작업장' 시트의 '금주' 날짜도 '26.11.23입니다(월간 '조사개요': 조사기준일은 매월 "
    "15일이 포함된 주의 월요일, 조사기간은 기준일로부터 5일)."
)
OUT = v2.OUT


@contextmanager
def alpha_grid(alphas) -> Iterator[None]:
    """Run study_v2 ridge CV over ``alphas`` (``choose_alpha`` is looked up at call time)."""
    original = v2.choose_alpha

    def widened(*args, **kwargs):
        kwargs["alphas"] = alphas
        return original(*args, **kwargs)

    v2.choose_alpha = widened
    try:
        yield
    finally:
        v2.choose_alpha = original


def with_news(base: pd.DataFrame, index: pd.DataFrame) -> pd.DataFrame:
    """Modelling table with the news columns replaced by another gu-month index."""
    table = base.drop(columns=[c for c in [*NEWS_COLUMNS, "news_count_log"] if c in base])
    news = index.astype({"gu_code": str})[["gu_code", "month", *NEWS_COLUMNS]]
    table = table.merge(news, on=["gu_code", "month"], how="left", validate="one_to_one")
    table["news_count_log"] = np.log1p(table.news_count)
    return table


def build_table(base: pd.DataFrame, post: pd.DataFrame, index: pd.DataFrame) -> pd.DataFrame:
    table = with_news(base, index).merge(
        post[["gu_code", "month", "post_survey_ret"]], on=["gu_code", "month"], how="left"
    )
    columns = sorted({c for features in GROUPS.values() for c in features})
    table["complete"] = table.complete & table[columns].notna().all(axis=1)
    return v2.prepare(table)


def predictions_for(table: pd.DataFrame, groups, alphas=WIDE_ALPHAS) -> pd.DataFrame:
    """Expanding-window ridge forecasts for (group, horizon) pairs."""
    with alpha_grid(alphas):
        parts = [
            v2.expanding_predictions(table, group, horizon, "ridge", features=GROUPS[group])
            for group, horizon in groups
        ]
    return pd.concat(parts, ignore_index=True)


def alpha_summary(predictions: pd.DataFrame) -> dict:
    out = {}
    for (group, horizon), part in predictions.groupby(["feature_group", "horizon"]):
        alpha = part.drop_duplicates("month").alpha
        out[f"{group} h={horizon}"] = {
            "min": float(alpha.min()),
            "median": float(alpha.median()),
            "max": float(alpha.max()),
            "share_above_narrow_max": float((alpha > NARROW_MAX).mean()),
            "share_at_wide_max": float((alpha >= WIDE_ALPHAS.max()).mean()),
        }
    return out


def compare_all(shared: pd.DataFrame, news: pd.DataFrame) -> list[dict]:
    predictions = pd.concat([shared, news], ignore_index=True)
    return [v2.compare(predictions, "ridge", b, a, h) for b, a, h in COMPARISONS]


def _parse_indexes(items: list[str]) -> dict[str, Path]:
    out = {REFERENCE: v2.NEWS_INDEX}
    for item in items:
        name, _, path = item.partition("=")
        if not path or name in out:
            raise ValueError(f"--index 이름=경로 형식이 아니거나 중복입니다: {item}")
        out[name] = Path(path)
    return out


def _stage_q2(args) -> None:
    target = OUT / "dl_q2_results.json"
    if target.exists():
        raise ValueError(f"{target}가 이미 있습니다.")
    indexes = _parse_indexes(args.index)
    base = v2._read(OUT / "model_table.csv")
    kb_weekly = pd.read_csv(v2.KB_WEEKLY, dtype={"gu_code": str})
    post = rob.post_survey_returns(kb_weekly, sorted(base.month.unique()))
    tables = {name: build_table(base, post, v2._read(path)) for name, path in indexes.items()}
    masks = {name: table.complete.to_numpy() for name, table in tables.items()}
    if any(not np.array_equal(mask, masks[REFERENCE]) for mask in masks.values()):
        raise ValueError("뉴스 지수마다 모델링 행이 다릅니다.")
    reference = tables[REFERENCE]
    news_pairs = [(b, h) for b, _, h in COMPARISONS]
    shared = predictions_for(reference, [(a, h) for _, a, h in COMPARISONS])
    # Reproduction check: narrow grid + direction-v1 must give the primary Q2 difference.
    narrow = predictions_for(reference, [("F", 1), ("N", 1)], alphas=v2.ALPHAS)
    reproduced = v2.compare(narrow, "ridge", "N", "F", 1)["diff_b_minus_a"]
    primary = json.loads((OUT / "results.json").read_text())["primary"]["Q2"]["diff_b_minus_a"]
    if not np.isclose(reproduced, primary):
        raise ValueError("좁은 α 격자로 다시 계산한 Q2가 주 결과와 다릅니다.")
    results, private = {}, [shared.assign(index=REFERENCE)]
    for name, table in tables.items():
        news = predictions_for(table, news_pairs)
        private.append(news.assign(index=name))
        results[name] = {
            "index_path": str(indexes[name]),
            "index_sha256": v2._sha(indexes[name]),
            "comparisons": compare_all(shared, news),
            "alphas": alpha_summary(pd.concat([shared, news])),
        }
        print(name, [round(r["diff_b_minus_a"], 4) for r in results[name]["comparisons"]])
    pd.concat(private, ignore_index=True).to_csv(OUT / "dl_q2_predictions.csv", index=False)
    v2._write_json(
        target,
        {
            "created_at": v2._now(),
            "label": LABEL,
            "protocol": PROTOCOL,
            "groups": GROUPS,
            "comparisons": [f"{b} − {a} h={h}" for b, a, h in COMPARISONS],
            "alphas_grid": WIDE_ALPHAS.tolist(),
            "complete_rows": int(masks[REFERENCE].sum()),
            "reference_index": REFERENCE,
            "q2_narrow_grid_reproduced_diff": reproduced,
            "q2_primary_diff": primary,
            "indexes": results,
        },
    )


def before_reference_weekly_index(articles: pd.DataFrame, weeks: list[str]) -> pd.DataFrame:
    """Weekly index from articles published strictly before each KB week's reference date.

    ``study_v2.weekly_news_index`` puts an article published on day d into the first KB
    week dated on or after d, so articles from the reference date itself count for that
    week. Moving every publication date one day later puts it into the first week dated
    strictly after d: the same 7-day windows, shifted to end the day before the reference
    date.
    """
    published = pd.to_datetime(articles.published_at) + pd.Timedelta(days=1)
    shifted = articles.assign(published_at=published.dt.strftime("%Y-%m-%d"))
    return v2.weekly_news_index(shifted, weeks)


def weekly_runs(kb_weekly, monthly, index, alphas) -> tuple[pd.DataFrame, list[dict]]:
    table = v2.build_weekly_table(kb_weekly, monthly, index)
    groups = sorted({g for pair in WEEKLY_PAIRS.values() for g in pair})
    with alpha_grid(alphas):
        predictions = pd.concat([v2.weekly_predictions(table, g) for g in groups])
    rows = [
        {"question": q, **v2.weekly_compare(predictions, b, a)}
        for q, (b, a) in WEEKLY_PAIRS.items()
    ]
    return predictions, rows


def _stage_weekly_timing(args) -> None:
    target = OUT / "dl_weekly_timing.json"
    if target.exists():
        raise ValueError(f"{target}가 이미 있습니다.")
    scope = v2.scored_scope(args.files_list, args.dictionary)
    weeks = sorted(v2._read(v2.KB_WEEKLY).week.unique())
    weeks = [w for w in weeks if w <= scope.published_at.max()]
    articles = scope[["published_at", "gu_mentions", "polarity"]]
    full = v2.weekly_news_index(articles, weeks)
    saved = pd.read_csv(OUT / "weekly_news_index.csv", dtype={"gu_code": str})
    merged = saved.merge(full, on=["gu_code", "week"], suffixes=("", "_new"))
    if not (
        len(merged) == len(saved) == len(full)
        and np.allclose(merged.news_tone_w, merged.news_tone_w_new)
        and (merged.news_count_w == merged.news_count_w_new).all()
    ):
        raise ValueError("다시 만든 주간 뉴스 지수가 주 분석과 다릅니다.")
    early = before_reference_weekly_index(articles, weeks)
    reference_day = pd.to_datetime(scope.published_at).dt.strftime("%Y-%m-%d").isin(set(weeks))
    kb_weekly = pd.read_csv(v2.KB_WEEKLY, dtype={"gu_code": str})
    monthly = v2._read(OUT / "model_table.csv")
    variants, private = {}, []
    for news_name, index in (("all_articles", full), ("before_reference", early)):
        for grid_name, alphas in (("narrow", v2.ALPHAS), ("wide", WIDE_ALPHAS)):
            predictions, rows = weekly_runs(kb_weekly, monthly, index, alphas)
            key = f"{news_name}_{grid_name}"
            variants[key] = {
                "comparisons": rows,
                "alpha_max": float(predictions.alpha.max()),
                "alpha_median": float(predictions.alpha.median()),
            }
            private.append(predictions.assign(variant=key))
            print(key, [(r["question"], round(r["diff_b_minus_a"], 4)) for r in rows])
    primary = json.loads((OUT / "results.json").read_text())["weekly"]["comparisons"]
    primary_q2 = next(r for r in primary if r["question"] == "Q2")["diff_b_minus_a"]
    reproduced = variants["all_articles_narrow"]["comparisons"][0]["diff_b_minus_a"]
    if not np.isclose(reproduced, primary_q2):
        raise ValueError("주간 Q2를 다시 계산한 값이 주 분석과 다릅니다.")
    pd.concat(private, ignore_index=True).to_csv(OUT / "dl_weekly_predictions.csv", index=False)
    v2._write_json(
        target,
        {
            "created_at": v2._now(),
            "label": LABEL,
            "protocol": PROTOCOL,
            "reference_day": WEEKLY_REFERENCE_DAY,
            "rule": "주간 지수에 조사기준일(주 날짜) 이전에 나온 기사만 씁니다. 같은 7일 창을 "
            "하루 앞당겨 [이전 기준일, 이번 기준일)로 묶습니다(§8 R2와 같은 규칙).",
            "r1_analog": "적용하지 않음: 주간 조사기준일 이후의 일별 가격 정보가 없습니다.",
            "articles_in_scope": int(len(scope)),
            "articles_on_reference_day_share": float(reference_day.mean()),
            "weekly_index_reproduces_primary": True,
            "q2_reproduced_diff": reproduced,
            "q2_primary_diff": primary_q2,
            "seoul_fallback_share": {
                "all_articles": float(full.used_seoul_fallback_w.mean()),
                "before_reference": float(early.used_seoul_fallback_w.mean()),
            },
            "variants": variants,
        },
    )


def family_rows(q2: dict, weekly: dict) -> list[dict]:
    """§9.5 family: every non-reference Q2 rerun plus the restricted weekly news tests."""
    rows = []
    for name, block in q2["indexes"].items():
        if name == REFERENCE:
            continue
        for row in block["comparisons"]:
            label = f"{name} {row['b']} − {row['a']} h={row['horizon']}"
            rows.append({"test": label, "p_value": row["p_value"]})
    for row in weekly["variants"]["before_reference_wide"]["comparisons"]:
        rows.append(
            {"test": f"weekly before_reference {row['question']}", "p_value": row["p_value"]}
        )
    return rows


def _stage_analyze(args) -> None:
    from housing_workbench.signal_search import benjamini_hochberg

    q2 = json.loads((OUT / "dl_q2_results.json").read_text())
    weekly = json.loads((OUT / "dl_weekly_timing.json").read_text())
    family = [row for row in family_rows(q2, weekly) if row["p_value"] is not None]
    q_values = benjamini_hochberg([row["p_value"] for row in family])
    for row, value in zip(family, q_values, strict=True):
        row["bh_q"] = float(value)
        row["significant_fdr_10pct"] = bool(value < 0.10)
    summary = json.loads(Path("data/processed/direction-dl-v1/summary.json").read_text())
    wide_c_path = Path("data/processed/direction-v1-wideC/summary.json")
    wide_c = json.loads(wide_c_path.read_text()) if wide_c_path.exists() else None
    v2._write_json(
        OUT / "dl_extensions.json",
        {
            "created_at": v2._now(),
            "label": LABEL,
            "protocol": PROTOCOL,
            "classifier": summary,
            "wide_c": wide_c,
            "q2": q2,
            "weekly_timing": weekly,
            "bh_fdr_10pct": family,
            "bh_family_note": "§9.5: §9.4 결과만 묶었습니다(§9.6으로 시도별 결과가 없음). "
            "TF-IDF(direction-v1) 넓은 α 재계산은 비교 기준이라 가족에서 뺐습니다.",
        },
    )
    for row in family:
        print(row["test"], round(row["p_value"], 4), round(row["bh_q"], 4))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_extensions")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("q2")
    p.add_argument("--index", action="append", default=[], help="name=path (repeatable)")
    p = sub.add_parser("weekly-timing")
    p.add_argument("--files-list", type=Path, required=True)
    p.add_argument("--dictionary", type=Path, required=True)
    sub.add_parser("analyze")
    args = parser.parse_args(argv)
    stages = {"q2": _stage_q2, "weekly-timing": _stage_weekly_timing, "analyze": _stage_analyze}
    try:
        stages[args.command](args)
    except (ValueError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
