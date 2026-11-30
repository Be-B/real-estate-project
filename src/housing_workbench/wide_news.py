"""Broadened BigKinds query and body-excerpt tone (improvement-protocol appendix J).

J1 (amended 2026-11-30, no LLM) scores every title of the broadened query with the pinned
local classifier of appendix 2 (64 tokens); J2 scores the 200-character body excerpt with the pinned local classifier (scores are made
at download time by ``scripts/bigkinds_wide_project.py``; no body text is stored). Both use
the appendix-F primary district rule (title district/legal-dong names ∪ location entities)
and the unchanged district-month rule.

    python -m housing_workbench.wide_news new-titles --files ... --labels CSV --output DIR
    python -m housing_workbench.wide_news score-titles --files ... --output CSV
    python -m housing_workbench.wide_news index --files ... --body-dir DIR \
        --dictionary CSV --title-scores CSV --output DIR
    python -m housing_workbench.wide_news panel --bundle DIR --index-dir DIR --measure title \
        --run-id ID --output DIR
    python -m housing_workbench.wide_news placebo --bundle DIR --models DIR --output JSON
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.dong_matching import _months, _read_dictionary, build_panel, expand_mentions
from housing_workbench.llm_tone import LABELS, _title_id, unique_titles
from housing_workbench.location_matching import assign, entity_names
from housing_workbench.news_sentiment import (
    MEASUREMENT,
    MIN_ARTICLES,
    MODEL_ID,
    MODEL_REVISION,
    SAFETENSORS_SHA256,
    _save_new_json,
    _sha256,
    aggregate_monthly,
    load_articles,
)

PROTOCOL = "docs/improvement-protocol.md 부록 J"
NEWS = ["news_tone", "news_count"]
PANEL_LABELS = {
    "title": "실거래·금리·뉴스(넓힌 검색어, 제목 분류기 지수, 위치 개체명 구 배정) 집계 패널 (재학습 필요)",
    "body": "실거래·금리·뉴스(넓힌 검색어, 본문 발췌 감성 지수, 위치 개체명 구 배정) 집계 패널 (재학습 필요)",
    # Appendix K: original query, classifier title tone, alternative district rules.
    "k-title": "실거래·금리·뉴스(분류기 제목 지수, 제목 구 이름 배정) 집계 패널 (재학습 필요)",
    "k-dong": "실거래·금리·뉴스(분류기 제목 지수, 구 이름+법정동 배정) 집계 패널 (재학습 필요)",
    "k-loc": "실거래·금리·뉴스(분류기 제목 지수, 제목+빅카인즈 위치 개체명 배정) 집계 패널 (재학습 필요)",
}
K_PROTOCOL = "docs/improvement-protocol.md 부록 K"
BODY_MODEL = {
    "id": MODEL_ID,
    "revision": MODEL_REVISION,
    "safetensors_sha256": SAFETENSORS_SHA256,
    "license": "Apache-2.0 declared by the uploader (see news_sentiment.LICENSE_NOTE)",
}


def read_wide_locations(files) -> pd.Series:
    """article id → comma-separated location entities from the projected wide exports."""
    frames = [
        pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)[
            ["뉴스 식별자", "위치"]
        ]
        for path in files
    ]
    frame = pd.concat(frames, ignore_index=True).drop_duplicates("뉴스 식별자")
    return frame.set_index("뉴스 식별자")["위치"].str.strip().rename("locations")


def read_body_scores(directory: Path) -> pd.Series:
    """article id → body-excerpt polarity (articles without a body are absent)."""
    frames = [
        pd.read_csv(path, dtype={"article_id": str}) for path in sorted(directory.glob("*.csv"))
    ]
    if not frames:
        raise ValueError("본문 점수 파일이 없습니다.")
    frame = pd.concat(frames, ignore_index=True).drop_duplicates("article_id")
    return frame.dropna(subset=["polarity"]).set_index("article_id").polarity


def tone_index(scope: pd.DataFrame, months) -> tuple[pd.DataFrame, dict]:
    """District-month index from a ``polarity`` column (NaN = unscored, still counted)."""
    scope = scope.loc[scope.month.isin(months)]
    scored = scope.loc[scope.polarity.notna()]
    index = aggregate_monthly(scored, months)
    volume = aggregate_monthly(scope.assign(polarity=0.0), months)
    index["news_count"] = (
        index[["gu_code", "month"]]
        .merge(volume[["gu_code", "month", "news_count"]], on=["gu_code", "month"], how="left")[
            "news_count"
        ]
        .to_numpy()
    )
    stats = {
        "in_coverage_months": int(len(scope)),
        "scored": int(len(scored)),
        "unscored": int(scope.polarity.isna().sum()),
        "seoul_fallback_share": float(index.used_seoul_fallback.mean()),
        "seoul_fallback_rows": int(index.used_seoul_fallback.sum()),
        "district_rows": int((~index.used_seoul_fallback).sum()),
        "missing_rows": int(index.news_missing.sum()),
    }
    return index, stats


def label_polarity(articles: pd.DataFrame, lookup: dict[str, str]) -> pd.Series:
    labels = articles.title.map(lambda t: lookup.get(_title_id(t)))
    return labels.map(LABELS).astype(float)


def read_labels(paths) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for path in paths:
        frame = pd.read_csv(path)
        lookup.update(dict(zip(frame.title_id, frame.label, strict=True)))
    return lookup


def score_titles(articles: pd.DataFrame, scorer, batch_size: int = 128) -> pd.DataFrame:
    """P(positive) - P(negative) per unique title with the pinned local classifier."""
    from housing_workbench.youtube_sentiment import score_comments

    titles = unique_titles(articles)
    frame = pd.DataFrame({"title_id": titles.title_id, "text": titles.title})
    order = np.argsort(frame.text.str.len().to_numpy(), kind="stable")
    scored = score_comments(frame.iloc[order], scorer=scorer, batch_size=batch_size)
    return scored.sort_index()[["title_id", "polarity"]].reset_index(drop=True)


def title_scores_polarity(articles: pd.DataFrame, scores: pd.Series) -> pd.Series:
    return articles.title.map(lambda t: scores.get(_title_id(t))).astype(float)


def new_titles(articles: pd.DataFrame, lookup: dict[str, str]) -> pd.DataFrame:
    titles = unique_titles(articles)
    return titles.loc[~titles.title_id.isin(lookup)].reset_index(drop=True)


def estimate_cost(n_titles: int, usage: dict, n_reference: int, prices: dict) -> dict:
    """Scale the appendix-B run's billed tokens per title; prices are USD per million tokens."""
    tokens = {k: usage[k] / n_reference * n_titles for k in ("input", "output")}
    cost = sum(tokens[k] / 1e6 * prices[k] for k in tokens)
    return {
        "titles": int(n_titles),
        "tokens_per_title": {k: usage[k] / n_reference for k in ("input", "output")},
        "estimated_tokens": {k: int(round(v)) for k, v in tokens.items()},
        "price_usd_per_mtok": prices,
        "estimated_usd": round(cost, 2),
    }


def within_district_shuffle(panel: pd.DataFrame, seed: int, columns=NEWS) -> pd.DataFrame:
    """Placebo: permute the news columns across months inside each district (appendix I)."""
    out = panel.copy()
    rng = np.random.default_rng(seed)
    for _, idx in out.groupby("gu_code").groups.items():
        values = out.loc[idx, columns].to_numpy()
        out.loc[idx, columns] = values[rng.permutation(len(values))]
    return out


def _summary(measure, index, stats, title_stats, match, args, extra) -> dict:
    tone = index.news_tone.dropna()
    return {
        "measurement": MEASUREMENT,
        "protocol": PROTOCOL,
        "rule": "primary",
        "tone_method": (
            f"{MODEL_ID}@{MODEL_REVISION[:7]} on the "
            + (
                "title (64 tokens)"
                if measure == "title"
                else "first 200 body characters (256 tokens)"
            )
            + "; P(positive) - P(negative), local inference, no LLM"
        ),
        "matching_rule": (
            "title: district name or unique legal dong (appendix D); location entities: exact "
            "full district name or unique legal dong (appendix F primary)"
        ),
        "dictionary": {"path": str(args.dictionary), "sha256": _sha256(args.dictionary)},
        "inputs": [{"name": path.name, "sha256": _sha256(path)} for path in args.files],
        "match": match,
        "index_before": title_stats,
        "index_after": stats,
        "tone_definition": (
            f"mean of the article score over articles assigned to the district when at least "
            f"{MIN_ARTICLES} are scored, else the marked Seoul monthly mean"
        ),
        "count_definition": "articles assigned to the district (title or location entities)",
        "coverage": {"start": _months()[0], "end": _months()[-1], **index.attrs["summary"]},
        "index_stats": {
            "news_tone_mean": float(tone.mean()),
            "news_tone_std": float(tone.std()),
        },
        **extra,
        "original_text_public": False,
        "created_at": datetime.now(UTC).isoformat(),
    }


def _correlations(title: pd.DataFrame, body: pd.DataFrame, article: pd.DataFrame) -> dict:
    keys = ["gu_code", "month"]
    pair = title[[*keys, "news_tone", "used_seoul_fallback"]].merge(
        body[[*keys, "news_tone", "used_seoul_fallback"]], on=keys, suffixes=("_title", "_body")
    )
    pair = pair.dropna(subset=["news_tone_title", "news_tone_body"])
    both = pair.loc[~pair.used_seoul_fallback_title & ~pair.used_seoul_fallback_body]
    seoul = article.dropna(subset=["title", "body"]).groupby("month")[["title", "body"]].mean()

    def corr(a, b, method):
        return float(a.corr(b, method=method)) if len(a) > 2 else None

    return {
        "district_month": {
            "rows": int(len(pair)),
            "pearson": corr(pair.news_tone_title, pair.news_tone_body, "pearson"),
            "spearman": corr(pair.news_tone_title, pair.news_tone_body, "spearman"),
        },
        "district_month_both_district_values": {
            "rows": int(len(both)),
            "pearson": corr(both.news_tone_title, both.news_tone_body, "pearson"),
            "spearman": corr(both.news_tone_title, both.news_tone_body, "spearman"),
        },
        "seoul_month_mean": {
            "months": int(len(seoul)),
            "pearson": corr(seoul.title, seoul.body, "pearson"),
        },
        "article": {
            "rows": int(article.dropna(subset=["title", "body"]).shape[0]),
            "pearson": corr(article.title, article.body, "pearson"),
            "spearman": corr(article.title, article.body, "spearman"),
        },
    }


def _index(args) -> None:
    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    dictionary, ambiguous = _read_dictionary(args.dictionary)
    months = _months()
    articles = expand_mentions(load_articles(args.files), dictionary, ambiguous)
    assigned = assign(
        articles, read_wide_locations(args.files), entity_names(dictionary, "primary")
    )
    scope = assigned.loc[assigned.month.isin(months)].copy()
    scores = pd.read_csv(args.title_scores, dtype={"title_id": str})
    scope["title_polarity"] = title_scores_polarity(
        scope, scores.set_index("title_id").polarity
    ).to_numpy()
    scope["body_polarity"] = scope.article_id.map(read_body_scores(args.body_dir)).to_numpy()
    match = {
        "articles": int(len(scope)),
        "with_location_field": int(scope.has_location_field.sum()),
        "with_district_title_only": int(scope.gu_mentions_title.map(bool).sum()),
        "with_district_after": int(scope.gu_mentions.map(bool).sum()),
        "district_mentions_after": int(scope.gu_mentions.map(len).sum()),
    }
    args.output.mkdir(parents=True)
    indexes = {}
    for measure, column in (("title", "title_polarity"), ("body", "body_polarity")):
        title_only = scope.assign(polarity=scope[column], gu_mentions=scope.gu_mentions_title)
        _, title_stats = tone_index(title_only, months)
        index, stats = tone_index(scope.assign(polarity=scope[column]), months)
        indexes[measure] = index
        directory = args.output / measure
        directory.mkdir()
        index.to_csv(directory / "district_month_index.csv", index=False)
        extra = {
            "title_scores_sha256": _sha256(args.title_scores) if measure == "title" else None,
            "body_scores_files": len(list(args.body_dir.glob("*.csv")))
            if measure == "body"
            else None,
            "files": {
                "district_month_index.csv": {
                    "public": True,
                    "sha256": _sha256(directory / "district_month_index.csv"),
                }
            },
        }
        summary = _summary(measure, index, stats, title_stats, match, args, extra)
        _save_new_json(directory / "summary.json", summary)
        print(
            f"{measure}: 점수 {stats['scored']}/{stats['in_coverage_months']}, 서울 대체 "
            f"{title_stats['seoul_fallback_share']:.3f}→{stats['seoul_fallback_share']:.3f}"
        )
    article = pd.DataFrame(
        {"month": scope.month, "title": scope.title_polarity, "body": scope.body_polarity}
    )
    _save_new_json(
        args.output / "correlation.json",
        {"protocol": PROTOCOL, **_correlations(indexes["title"], indexes["body"], article)},
    )


def _score_titles(args) -> None:
    from housing_workbench.news_sentiment import load_pinned_scorer

    if args.output.exists():
        raise ValueError("산출물 파일이 이미 있습니다. 새로운 경로를 지정하세요.")
    scorer = load_pinned_scorer()
    scored = score_titles(load_articles(args.files), scorer)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    scored.to_csv(args.output, index=False)
    meta = {
        "protocol": PROTOCOL + " (J1 변경, 2026-11-30)",
        "titles": int(len(scored)),
        "scored": int(scored.polarity.notna().sum()),
        "max_tokens": scorer.max_length,
        "scorer": scorer.metadata,
        "sha256": _sha256(args.output),
        "public": False,
        "created_at": datetime.now(UTC).isoformat(),
    }
    _save_new_json(args.output.with_suffix(".json"), meta)
    print(json.dumps({k: meta[k] for k in ("titles", "scored", "max_tokens")}))


def _reindex(args) -> None:
    """Appendix K: original-query indexes with the classifier title score (no LLM)."""
    from housing_workbench.location_matching import read_locations

    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    dictionary, ambiguous = _read_dictionary(args.dictionary)
    months = _months()
    base = load_articles(args.files)
    expanded = expand_mentions(base, dictionary, ambiguous)
    located = assign(expanded, read_locations(args.locations), entity_names(dictionary, "primary"))
    scores = pd.read_csv(args.title_scores, dtype={"title_id": str}).set_index("title_id").polarity
    rules = {
        "k-title": (base, "title: full district name"),
        "k-dong": (expanded, "title: district name or unique legal dong (appendix D)"),
        "k-loc": (
            located,
            "title (district or legal dong) ∪ location entities (appendix F primary)",
        ),
    }
    args.output.mkdir(parents=True)
    title_stats = None
    for measure, (frame, rule) in rules.items():
        scope = frame.loc[frame.month.isin(months)].copy()
        scope["polarity"] = title_scores_polarity(scope, scores).to_numpy()
        index, stats = tone_index(scope, months)
        title_stats = title_stats or stats  # k-title runs first: district-name-only baseline
        directory = args.output / measure
        directory.mkdir()
        index.to_csv(directory / "district_month_index.csv", index=False)
        tone = index.news_tone.dropna()
        summary = {
            "measurement": MEASUREMENT,
            "protocol": K_PROTOCOL,
            "tone_method": f"{MODEL_ID}@{MODEL_REVISION[:7]} on the title (64 tokens); "
            "P(positive) - P(negative), local inference, no LLM",
            "matching_rule": rule,
            "dictionary": {"path": str(args.dictionary), "sha256": _sha256(args.dictionary)},
            "title_scores_sha256": _sha256(args.title_scores),
            "inputs": [{"name": path.name, "sha256": _sha256(path)} for path in args.files],
            "index_before": title_stats,
            "index_after": stats,
            "tone_definition": (
                "mean of the title score over articles assigned to the district when at least "
                f"{MIN_ARTICLES} are scored, else the marked Seoul monthly mean"
            ),
            "count_definition": "articles assigned to the district under the matching rule",
            "coverage": {"start": months[0], "end": months[-1], **index.attrs["summary"]},
            "index_stats": {
                "news_tone_mean": float(tone.mean()),
                "news_tone_std": float(tone.std()),
            },
            "files": {
                "district_month_index.csv": {
                    "public": True,
                    "sha256": _sha256(directory / "district_month_index.csv"),
                }
            },
            "original_text_public": False,
            "created_at": datetime.now(UTC).isoformat(),
        }
        _save_new_json(directory / "summary.json", summary)
        print(
            f"{measure}: 점수 {stats['scored']}/{stats['in_coverage_months']}, "
            f"서울 대체 {stats['seoul_fallback_share']:.3f}"
        )


def _new_titles(args) -> None:
    articles = load_articles(args.files)
    lookup = read_labels(args.labels)
    titles = new_titles(articles, lookup)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "new_title_ids.txt").write_text("\n".join(titles.title_id) + "\n")
    reference = json.loads(args.reference_log.read_text())[0]
    estimate = estimate_cost(
        len(titles),
        reference["usage_tokens"],
        reference["titles"],
        {"input": args.price_input, "output": args.price_output},
    )
    all_titles = unique_titles(articles)
    report = {
        "protocol": PROTOCOL,
        "wide_unique_titles": int(len(all_titles)),
        "already_labeled": int(all_titles.title_id.isin(lookup).sum()),
        **estimate,
        "budget_usd": 40.0,
        "within_budget": estimate["estimated_usd"] <= 40.0,
    }
    (args.output / "estimate.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report, ensure_ascii=False))


def _panel(args) -> None:
    directory = args.index_dir / args.measure
    result = build_panel(
        args.bundle,
        directory,
        args.run_id,
        args.output,
        PANEL_LABELS[args.measure],
        measurement=MEASUREMENT,
        model=BODY_MODEL,
        new_inputs=True,
    )
    print(f"{args.measure} 지수 {len(result)}개 구·월 행 연결: {args.output}")


def _placebo(args) -> None:
    """Within-district shuffled news for the 6-month B1 comparison, plus a B0/B1 replay check."""
    from housing_workbench.artifacts import load_bundle
    from housing_workbench.experiments import run_holdout
    from housing_workbench.signal_search import REPORTING_LAG, TEST_START, compare, identity

    bundle = load_bundle(args.bundle)
    as_of = pd.Timestamp(bundle.manifest["data_as_of"]).strftime("%Y-%m")
    reference = pd.read_csv(args.models / "predictions.csv", dtype={"gu_code": str, "month": str})
    test_end = str(reference.month.max())
    kwargs = dict(
        test_start=TEST_START,
        test_end=pd.read_csv(args.models / "metrics.csv").test_end.astype(str).iloc[0],
        horizon=args.horizon,
        reporting_lag=REPORTING_LAG,
        as_of_month=as_of,
    )
    _, replay, _ = run_holdout(bundle.panel.copy(), **kwargs)
    result = {
        "protocol": PROTOCOL,
        "bundle": str(args.bundle),
        "horizon_months": args.horizon,
        "last_prediction_month": test_end,
        "placebo": "news_tone and news_count permuted across months within each district",
        "replay_identity": identity(replay, reference, groups=["B0", "B1"]),
        "original": compare(
            replay, group="B1", reference="B0", horizon=args.horizon, block=args.horizon
        ),
        "shuffled": [],
    }
    for seed in args.seeds:
        _, shuffled, _ = run_holdout(within_district_shuffle(bundle.panel, seed), **kwargs)
        rows = compare(
            shuffled, group="B1", reference="B0", horizon=args.horizon, block=args.horizon
        )
        result["shuffled"].append({"seed": seed, "comparisons": rows})
        print(
            f"seed {seed}: " + ", ".join(f"{r['model']} {r['diff']:+.3f}" for r in rows), flush=True
        )
    result["created_at"] = datetime.now(UTC).isoformat()
    _save_new_json(args.output, result)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.wide_news")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("new-titles")
    p.add_argument("--files", nargs="+", type=Path, required=True)
    p.add_argument("--labels", nargs="+", type=Path, required=True)
    p.add_argument(
        "--reference-log", type=Path, default=Path("data/processed/llm-tone-v1/collect_log.json")
    )
    p.add_argument("--price-input", type=float, required=True, help="USD / MTok (batch)")
    p.add_argument("--price-output", type=float, required=True, help="USD / MTok (batch)")
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("score-titles")
    p.add_argument("--files", nargs="+", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("index")
    p.add_argument("--files", nargs="+", type=Path, required=True)
    p.add_argument("--body-dir", type=Path, required=True)
    p.add_argument("--dictionary", type=Path, required=True)
    p.add_argument("--title-scores", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("reindex")
    p.add_argument("--files", nargs="+", type=Path, required=True)
    p.add_argument("--locations", type=Path, required=True)
    p.add_argument("--dictionary", type=Path, required=True)
    p.add_argument("--title-scores", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("panel")
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--index-dir", type=Path, required=True)
    p.add_argument("--measure", choices=list(PANEL_LABELS), required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("placebo")
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--horizon", type=int, default=6)
    p.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    handler = {
        "new-titles": _new_titles,
        "score-titles": _score_titles,
        "reindex": _reindex,
        "index": _index,
        "panel": _panel,
        "placebo": _placebo,
    }
    try:
        handler[args.command](args)
    except (ValueError, FileExistsError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
