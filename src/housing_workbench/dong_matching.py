"""Legal-dong-name district matching for news titles (improvement-protocol appendix D item 2).

A title counts for a district when it contains the district name (existing rule) or a legal
dong name (MOLIT ``umdNm``, 2014-01+) that occurs in exactly one district. Tone keeps the
LLM labels and the existing district-month rule. Titles and article IDs never leave this
process except as aggregate counts; ``review`` prints a sample to the console only.

    python -m housing_workbench.dong_matching dictionary --raw DIR --output CSV
    python -m housing_workbench.dong_matching index --files ... --dictionary CSV \
        --labels CSV [--reference-index CSV] --output DIR
    python -m housing_workbench.dong_matching review --files ... --dictionary CSV --n 30
    python -m housing_workbench.dong_matching panel --bundle DIR --index-dir DIR \
        --run-id ID --output DIR
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_workbench.districts import DISTRICTS
from housing_workbench.llm_tone import END, FULL_MODEL, LABELS, START, _title_id
from housing_workbench.news_sentiment import (
    INDEX_COLUMNS,
    LLM_MEASUREMENT,
    MIN_ARTICLES,
    TONE_COLUMNS,
    _save_new_json,
    _sha256,
    aggregate_monthly,
    load_articles,
)

DICTIONARY_COLUMNS = [
    "dong",
    "gu_code",
    "gu",
    "sale_rows",
    "rent_rows",
    "first_month",
    "last_month",
]
# A dong name must start a word: "면목동" must not also count as "목동".
_LEFT_BOUNDARY = r"(?<![가-힣])"
MATCH_RULE = (
    "title contains a district name, or a legal dong name (MOLIT umdNm, 2014-01+) found in "
    "exactly one district, not preceded by a Hangul syllable; longest name wins at a position"
)
PANEL_NEWS_COLUMNS = ["news_count", "district_count", *TONE_COLUMNS]


def collect_dong_rows(raw_dir: Path, start: str = START) -> pd.DataFrame:
    """Row counts per (dong, gu_code, kind) from raw MOLIT snapshots at or after ``start``."""
    first = start.replace("-", "")
    records: Counter = Counter()
    months: dict[tuple[str, str], list[str]] = {}
    for kind in ("sale", "rent"):
        for path in sorted((Path(raw_dir) / kind).glob("*/*.json")):
            gu_code, month = path.parent.name, path.stem
            if month < first:
                continue
            if gu_code not in DISTRICTS:
                raise ValueError(f"서울 자치구가 아닌 원본 폴더입니다: {gu_code}")
            payload = json.loads(path.read_text(encoding="utf-8"))
            for row in payload["rows"]:
                dong = str(row.get("umdNm", "")).strip()
                if not dong:
                    continue
                if str(row.get("sggCd", "")).strip() != gu_code:
                    raise ValueError(f"원본 행의 시군구 코드가 폴더와 다릅니다: {path}")
                records[(dong, gu_code, kind)] += 1
                span = months.setdefault((dong, gu_code), [month, month])
                span[0], span[1] = min(span[0], month), max(span[1], month)
    if not records:
        raise ValueError("법정동 이름이 있는 원본 행이 없습니다.")
    frame = pd.DataFrame(
        [(d, g, k, n) for (d, g, k), n in records.items()],
        columns=["dong", "gu_code", "kind", "rows"],
    )
    counts = (
        frame.pivot_table(index=["dong", "gu_code"], columns="kind", values="rows", fill_value=0)
        .reindex(columns=["sale", "rent"], fill_value=0)
        .astype(int)
        .rename(columns={"sale": "sale_rows", "rent": "rent_rows"})
        .reset_index()
    )
    counts.columns.name = None
    span = counts.apply(lambda r: months[(r.dong, r.gu_code)], axis=1, result_type="expand")
    counts["first_month"] = span[0].map(lambda m: f"{m[:4]}-{m[4:]}")
    counts["last_month"] = span[1].map(lambda m: f"{m[:4]}-{m[4:]}")
    counts["gu"] = counts.gu_code.map(DISTRICTS)
    return counts[DICTIONARY_COLUMNS].sort_values(["gu_code", "dong"]).reset_index(drop=True)


def build_dictionary(counts: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split dong names into the one-district dictionary and the excluded ambiguous names."""
    districts_per_name = counts.groupby("dong").gu_code.nunique()
    ambiguous = set(districts_per_name.index[districts_per_name > 1])
    dictionary = counts.loc[~counts.dong.isin(ambiguous)].reset_index(drop=True)
    excluded = (
        counts.loc[counts.dong.isin(ambiguous)]
        .groupby("dong")
        .agg(
            gu_codes=("gu_code", lambda s: "|".join(sorted(s))),
            rows=("sale_rows", "sum"),
            rent_rows=("rent_rows", "sum"),
        )
        .reset_index()
    )
    excluded["rows"] = excluded.pop("rows") + excluded.pop("rent_rows")
    return dictionary, excluded


def compile_matcher(dictionary: pd.DataFrame, ambiguous: list[str] | tuple[str, ...] = ()):
    """Regex over every name, longest first, so a longer (even ambiguous) name blocks a shorter one."""
    names = sorted({*dictionary.dong, *ambiguous}, key=lambda n: (-len(n), n))
    if not names:
        raise ValueError("법정동 사전이 비어 있습니다.")
    pattern = re.compile(_LEFT_BOUNDARY + "(?:" + "|".join(map(re.escape, names)) + ")")
    lookup = dict(zip(dictionary.dong, dictionary.gu, strict=True))
    return pattern, lookup


def match_dongs(title: str, pattern, lookup: dict[str, str]) -> tuple[str, ...]:
    """Dictionary dong names found in ``title`` (ambiguous names are matched, then dropped)."""
    return tuple(sorted({m.group(0) for m in pattern.finditer(title)} & set(lookup)))


def expand_mentions(articles: pd.DataFrame, dictionary: pd.DataFrame, ambiguous=()) -> pd.DataFrame:
    """Add ``dong_mentions`` and union their districts into ``gu_mentions``."""
    if dictionary.dong.duplicated().any():
        raise ValueError("법정동 사전에 같은 이름이 두 번 있습니다.")
    if not set(dictionary.gu) <= set(DISTRICTS.values()):
        raise ValueError("법정동 사전의 구 이름이 유효하지 않습니다.")
    pattern, lookup = compile_matcher(dictionary, ambiguous)
    out = articles.copy()
    out["gu_mentions_name"] = out.gu_mentions
    out["dong_mentions"] = out.title.map(lambda t: match_dongs(t, pattern, lookup))
    out["gu_mentions"] = [
        tuple(sorted(set(names) | {lookup[d] for d in dongs}))
        for names, dongs in zip(out.gu_mentions_name, out.dong_mentions, strict=True)
    ]
    return out


def llm_index(articles: pd.DataFrame, lookup: dict[str, str], months) -> tuple[pd.DataFrame, dict]:
    """``llm_tone._index`` aggregation on the supplied ``gu_mentions``.

    Tone uses labeled titles only; ``news_count`` is the district volume of every article.
    """
    scope = articles.loc[articles.month.isin(months)].copy()
    scope["model_label"] = scope.title.map(lambda t: lookup.get(_title_id(t)))
    scored = scope.loc[scope.model_label.notna()].copy()
    scored["polarity"] = scored.model_label.map(LABELS).astype(float)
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
        "labeled": int(len(scored)),
        "unlabeled": int(scope.model_label.isna().sum()),
        "seoul_fallback_share": float(index.used_seoul_fallback.mean()),
        "seoul_fallback_rows": int(index.used_seoul_fallback.sum()),
        "district_rows": int((~index.used_seoul_fallback).sum()),
        "missing_rows": int(index.news_missing.sum()),
    }
    return index, stats


def match_stats(expanded: pd.DataFrame, top: int = 20) -> dict:
    before = expanded.gu_mentions_name.map(len).gt(0)
    after = expanded.gu_mentions.map(len).gt(0)
    added = [
        len(set(new) - set(old))
        for old, new in zip(expanded.gu_mentions_name, expanded.gu_mentions, strict=True)
    ]
    dongs = Counter(d for names in expanded.dong_mentions for d in names)
    gained = expanded.loc[after & ~before]
    gained_dongs = Counter(d for names in gained.dong_mentions for d in names)
    mentions_before = Counter(g for names in expanded.gu_mentions_name for g in names)
    mentions_after = Counter(g for names in expanded.gu_mentions for g in names)
    return {
        "articles": int(len(expanded)),
        "with_district_before": int(before.sum()),
        "with_district_after": int(after.sum()),
        "gained_district": int((after & ~before).sum()),
        "with_dong_match": int(expanded.dong_mentions.map(len).gt(0).sum()),
        "with_new_district_label": int(sum(a > 0 for a in added)),
        "district_mentions_before": int(sum(mentions_before.values())),
        "district_mentions_after": int(sum(mentions_after.values())),
        "top_dongs": [{"dong": d, "articles": int(n)} for d, n in dongs.most_common(top)],
        "top_dongs_gained_articles": [
            {"dong": d, "articles": int(n)} for d, n in gained_dongs.most_common(top)
        ],
        "mentions_by_district": [
            {
                "gu": gu,
                "before": int(mentions_before.get(gu, 0)),
                "after": int(mentions_after.get(gu, 0)),
            }
            for gu in DISTRICTS.values()
        ],
    }


def _read_dictionary(path: Path) -> tuple[pd.DataFrame, list[str]]:
    dictionary = pd.read_csv(path, dtype={"gu_code": str})
    if list(dictionary.columns) != DICTIONARY_COLUMNS:
        raise ValueError("법정동 사전 열이 유효하지 않습니다.")
    ambiguous_path = path.with_name(path.stem.replace("_to_gu", "_ambiguous") + ".csv")
    ambiguous = pd.read_csv(ambiguous_path).dong.tolist() if ambiguous_path.exists() else []
    return dictionary, ambiguous


def _dictionary(args) -> None:
    counts = collect_dong_rows(args.raw)
    dictionary, excluded = build_dictionary(counts)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    dictionary.to_csv(args.output, index=False)
    ambiguous_path = args.output.with_name(
        args.output.stem.replace("_to_gu", "_ambiguous") + ".csv"
    )
    excluded.to_csv(ambiguous_path, index=False)
    print(
        f"법정동 이름 {counts.dong.nunique()}개 중 사전 {len(dictionary)}개, "
        f"두 개 이상 구 이름 제외 {len(excluded)}개: {args.output}"
    )


def _months() -> list[str]:
    return pd.period_range(START, END, freq="M").astype(str).tolist()


def _index(args) -> None:
    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    dictionary, ambiguous = _read_dictionary(args.dictionary)
    articles = load_articles(args.files)
    months = _months()
    expanded = expand_mentions(articles, dictionary, ambiguous)
    labels = pd.read_csv(args.labels)
    lookup = dict(zip(labels.title_id, labels.label, strict=True))
    old_index, old_stats = llm_index(articles, lookup, months)
    if args.reference_index is not None:
        reference = pd.read_csv(args.reference_index, dtype={"gu_code": str, "month": str})
        pd.testing.assert_frame_equal(
            old_index.reset_index(drop=True), reference, check_dtype=False, check_exact=False
        )
    index, stats = llm_index(expanded, lookup, months)
    old_counts = old_index.set_index(["gu_code", "month"]).news_count
    new_counts = index.set_index(["gu_code", "month"]).news_count
    if not new_counts.ge(old_counts).all():
        raise ValueError("확장 매칭의 구 기사 수가 기존보다 작은 구·월이 있습니다.")
    in_scope = expanded.loc[expanded.month.isin(months)]
    diagnostic = None
    if args.diagnostic_drop:
        # Post-hoc, descriptive only: names judged to carry a non-place meaning in review.
        kept = dictionary.loc[~dictionary.dong.isin(args.diagnostic_drop)]
        blocked = [*ambiguous, *args.diagnostic_drop]
        dropped = in_scope.dong_mentions.map(lambda d: bool(set(d) & set(args.diagnostic_drop)))
        _, drop_stats = llm_index(expand_mentions(articles, kept, blocked), lookup, months)
        diagnostic = {
            "status": "post_hoc_descriptive",
            "dropped_names": list(args.diagnostic_drop),
            "articles_matching_dropped_names": int(dropped.sum()),
            "index_without_dropped_names": drop_stats,
        }
    args.output.mkdir(parents=True)
    index.to_csv(args.output / "district_month_index.csv", index=False)
    tone = index.news_tone.dropna()
    summary = {
        "measurement": LLM_MEASUREMENT,
        "protocol": "docs/improvement-protocol.md 부록 D-2",
        "tone_method": f"{FULL_MODEL} title labels via Message Batches; 낙관 +1, 중립 0, 비관 -1",
        "matching_rule": MATCH_RULE,
        "dictionary": {
            "path": str(args.dictionary),
            "sha256": _sha256(args.dictionary),
            "names": int(len(dictionary)),
            "ambiguous_excluded": len(ambiguous),
        },
        "labels_sha256": _sha256(args.labels),
        "inputs": [{"name": path.name, "sha256": _sha256(path)} for path in args.files],
        "match": match_stats(in_scope),
        # Diagnostic for the word-start rule: articles a plain substring test would match.
        "match_plain_substring_articles": int(
            in_scope.title.map(lambda t: any(name in t for name in dictionary.dong)).sum()
        ),
        "index_before": old_stats,
        "index_after": stats,
        "reference_index_reproduced": args.reference_index is not None,
        "post_hoc_diagnostic": diagnostic,
        "tone_definition": (
            "mean of title label (+1/0/-1) over titles mentioning the district (name or "
            f"unique legal dong) when at least {MIN_ARTICLES}, else the marked Seoul monthly "
            "mean over all labeled titles"
        ),
        "count_definition": (
            "titles mentioning the district name or a unique legal dong name; never replaced "
            "by Seoul volume"
        ),
        "coverage": {"start": START, "end": END, **index.attrs["summary"]},
        "index_stats": {
            "news_tone_mean": float(tone.mean()),
            "news_tone_std": float(tone.std()),
            "news_tone_min": float(tone.min()),
            "news_tone_max": float(tone.max()),
        },
        "files": {
            "district_month_index.csv": {
                "public": True,
                "sha256": _sha256(args.output / "district_month_index.csv"),
            }
        },
        "original_text_public": False,
        "created_at": datetime.now(UTC).isoformat(),
    }
    _save_new_json(args.output / "summary.json", summary)
    print(
        f"기사 {stats['in_coverage_months']}건 중 구 매칭 "
        f"{summary['match']['with_district_before']}→{summary['match']['with_district_after']}, "
        f"서울 대체 비율 {old_stats['seoul_fallback_share']:.3f}→{stats['seoul_fallback_share']:.3f}"
    )


def _review(args) -> None:
    """Print a random sample of newly matched titles to the console only (never to a file)."""
    dictionary, ambiguous = _read_dictionary(args.dictionary)
    articles = load_articles(args.files)
    expanded = expand_mentions(articles.loc[articles.month.isin(_months())], dictionary, ambiguous)
    gained = expanded.loc[
        expanded.gu_mentions_name.map(len).eq(0) & expanded.gu_mentions.map(len).gt(0)
    ]
    sample = gained.sample(n=min(args.n, len(gained)), random_state=args.seed)
    for k, row in enumerate(sample.itertuples(), start=1):
        print(f"{k:02d}\t{'|'.join(row.dong_mentions)}\t{'|'.join(row.gu_mentions)}\t{row.title}")


PANEL_LABEL = "실거래·금리·뉴스(LLM 지수, 구·법정동 이름 매칭) 집계 패널 (재학습 필요)"


def build_panel(
    bundle_dir: Path,
    index_dir: Path,
    run_id: str,
    output: Path,
    label: str = PANEL_LABEL,
    *,
    measurement: str = LLM_MEASUREMENT,
    model: dict | None = None,
    new_inputs: bool = False,
) -> pd.DataFrame:
    """Replace the panel news columns with the dong-expanded index; record provenance.

    ``new_inputs`` (appendix J) accepts an index built from a different article set: the
    panel's ``news.inputs`` become the index inputs and the count floor check is skipped.
    """
    from housing_workbench.artifacts import load_bundle, validate_panel

    if output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    bundle = load_bundle(bundle_dir)
    if bundle.manifest["is_demo"]:
        raise ValueError("실제 패널에만 뉴스 지수를 연결할 수 있습니다.")
    previous = bundle.manifest.get("news")
    if not isinstance(previous, dict) or not previous.get("inputs"):
        raise ValueError("기존 뉴스 집계(news.inputs)가 있는 패널이 필요합니다.")
    summary_path, index_path = index_dir / "summary.json", index_dir / "district_month_index.csv"
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        expected = summary["files"]["district_month_index.csv"]["sha256"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise ValueError("동 매칭 summary.json 형식이 유효하지 않습니다.") from error
    if _sha256(index_path) != expected:
        raise ValueError("구·월 지수 파일 checksum이 summary와 다릅니다.")
    if summary.get("measurement") != measurement or "matching_rule" not in summary:
        raise ValueError("동 매칭 LLM 지수 summary가 아닙니다.")
    supplied = {item["name"]: item["sha256"] for item in summary.get("inputs", [])}
    if not new_inputs and supplied != {i["name"]: i["sha256"] for i in previous["inputs"]}:
        raise ValueError("지수에 사용한 뉴스 파일이 기존 패널의 뉴스 입력과 다릅니다.")
    index = pd.read_csv(index_path, dtype={"gu_code": str, "month": str})
    if list(index.columns) != INDEX_COLUMNS or index.duplicated(["gu_code", "month"]).any():
        raise ValueError("구·월 지수 열 또는 키가 유효하지 않습니다.")
    panel = bundle.panel
    merged = panel[["gu_code", "month", "news_count"]].merge(
        index, on=["gu_code", "month"], how="left", suffixes=("_panel", ""), validate="one_to_one"
    )
    if merged.tone_source.isna().any():
        raise ValueError("지수에 없는 패널 구·월이 있습니다.")
    if merged.news_tone.isna().ne(merged.news_missing.astype(str).str.lower().eq("true")).any():
        raise ValueError("지수 결측 표시가 일치하지 않습니다.")
    observed = merged.news_count_panel.notna()
    if (
        not new_inputs
        and not merged.news_count[observed].ge(merged.news_count_panel[observed]).all()
    ):
        raise ValueError(
            "확장 매칭 구 기사 수가 기존 패널보다 작습니다. 같은 기사 집합인지 확인하세요."
        )
    result = panel.copy()
    for column in PANEL_NEWS_COLUMNS:
        if column in result:
            source = "news_count" if column == "district_count" else column
            result[column] = merged[source].to_numpy()
    result = validate_panel(result[panel.columns])
    output.mkdir(parents=True)
    result.to_csv(output / "district_month.csv", index=False)
    manifest = {
        key: value
        for key, value in bundle.manifest.items()
        if key not in {"experiment", "files_sha256", "analysis_runtime"}
    }
    news = {
        **previous,
        "measurement": summary["measurement"],
        "tone_method": summary["tone_method"],
        "direction_definition": summary["tone_definition"],
        "count_definition": summary["count_definition"],
        "scored_articles": summary["index_after"]["in_coverage_months"],
        "scored_article_share": 1.0,
        "seoul_fallback_share": summary["index_after"]["seoul_fallback_share"],
        "min_articles": summary["coverage"].get("min_articles", MIN_ARTICLES),
        "validated_direction_measure": False,
        "model": model
        or {
            "id": FULL_MODEL,
            "revision": "API alias at run time",
            "safetensors_sha256": None,
            "license": "Anthropic API terms",
        },
        "device": None,
        "index_sha256": expected,
        "summary_sha256": _sha256(summary_path),
        "district_matching": {
            "rule": summary["matching_rule"],
            "dictionary": summary["dictionary"],
            "replaced_columns": PANEL_NEWS_COLUMNS,
            "kept_columns": ["seoul_count"],
            "seoul_fallback_share_before": summary["index_before"]["seoul_fallback_share"],
        },
    }
    if new_inputs:
        news["inputs"] = summary["inputs"]
        # acquisition/quality_by_file still describe the parent panel's original exports.
        news["inputs_replaced_from_parent"] = True
    manifest.update(
        {
            "run_id": run_id,
            "parent_run_id": bundle.manifest["run_id"],
            "label": label,
            "created_at": datetime.now(UTC).isoformat(),
            "panel_sha256": _sha256(output / "district_month.csv"),
            "news": news,
            "news_previous": {
                k: v
                for k, v in previous.items()
                if k not in {"inputs", "acquisition", "quality_by_file", "coverage_months"}
            },
        }
    )
    _save_new_json(output / "manifest.json", manifest)
    load_bundle(output)
    return result


def _panel(args) -> None:
    result = build_panel(args.bundle, args.index_dir, args.run_id, args.output)
    print(f"동 매칭 뉴스 지수 {len(result)}개 구·월 행 연결: {args.output}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.dong_matching")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("dictionary")
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("index")
    p.add_argument("--files", nargs="+", type=Path, required=True)
    p.add_argument("--dictionary", type=Path, required=True)
    p.add_argument("--labels", type=Path, required=True)
    p.add_argument("--reference-index", type=Path, help="재현을 확인할 기존 LLM 지수")
    p.add_argument("--diagnostic-drop", nargs="*", default=[], help="사후 서술용 제외 이름")
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("review")
    p.add_argument("--files", nargs="+", type=Path, required=True)
    p.add_argument("--dictionary", type=Path, required=True)
    p.add_argument("--n", type=int, default=30)
    p.add_argument("--seed", type=int, default=42)
    p = sub.add_parser("panel")
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--index-dir", type=Path, required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    handler = {"dictionary": _dictionary, "index": _index, "review": _review, "panel": _panel}
    try:
        handler[args.command](args)
    except (ValueError, FileExistsError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
