"""District assignment from BigKinds location entities (improvement-protocol appendix F).

Primary rule: an article belongs to a district when its location-entity list contains the
district's full name (e.g. "송파구") or a unique legal-dong name from the appendix-D
dictionary, united with the title-based matching (district name or legal dong).
Secondary rule (exploratory): also accept 2+ character short district names ("송파"),
except 중구 and 강서구 whose names exist in other cities.

    python -m housing_workbench.location_matching index --files ... --locations DIR \
        --dictionary data/reference/seoul_dong_to_gu.csv --labels LABELS --rule primary --output DIR
    python -m housing_workbench.location_matching panel --bundle DIR --index-dir DIR \
        --run-id ID --output DIR
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_workbench.districts import DISTRICTS
from housing_workbench.dong_matching import (
    _months,
    _read_dictionary,
    build_panel,
    expand_mentions,
    llm_index,
)
from housing_workbench.news_sentiment import LLM_MEASUREMENT, MIN_ARTICLES, _sha256, load_articles

AMBIGUOUS_SHORT = {"중구", "강서구"}
PANEL_LABEL = (
    "실거래·금리·뉴스(LLM 지수, 제목+빅카인즈 위치 개체명 구 배정) 집계 패널 (재학습 필요)"
)


def entity_names(dictionary: pd.DataFrame, rule: str) -> dict[str, str]:
    """Exact location-entity string → district name."""
    names = {gu: gu for gu in DISTRICTS.values()}
    names.update(dict(zip(dictionary.dong, dictionary.gu, strict=True)))
    if rule == "secondary":
        for gu in DISTRICTS.values():
            short = gu.removesuffix("구")
            if gu not in AMBIGUOUS_SHORT and len(short) >= 2:
                names.setdefault(short, gu)
    elif rule != "primary":
        raise ValueError("rule은 primary 또는 secondary입니다.")
    return names


def read_locations(directory: Path) -> pd.Series:
    frames = []
    for meta_path in sorted(directory.glob("NewsResult_*.json")):
        meta = json.loads(meta_path.read_text())
        checks = meta["checks"]
        # Re-downloads may add a few new articles (dropped at projection); none may be missing.
        if checks["ids_only_earlier"] != 0 or not checks["ids_unique"]:
            raise ValueError(f"{meta_path.name}: 기존 기사 식별자와 다른 파일입니다.")
        frames.append(pd.read_csv(directory / meta["file"], dtype=str, keep_default_na=False))
    if not frames:
        raise ValueError("위치 개체명 파일이 없습니다.")
    frame = pd.concat(frames, ignore_index=True)
    if frame.article_id.duplicated().any():
        frame = frame.drop_duplicates("article_id")
    return frame.set_index("article_id").locations


def assign(articles: pd.DataFrame, locations: pd.Series, names: dict[str, str]) -> pd.DataFrame:
    out = articles.copy()
    entities = out.article_id.map(locations).fillna("")
    out["location_mentions"] = [
        tuple(sorted({names[e.strip()] for e in text.split(",") if e.strip() in names}))
        for text in entities
    ]
    out["has_location_field"] = out.article_id.isin(locations.index)
    out["gu_mentions_title"] = out.gu_mentions
    out["gu_mentions"] = [
        tuple(sorted(set(a) | set(b)))
        for a, b in zip(out.gu_mentions_title, out.location_mentions, strict=True)
    ]
    return out


def _index(args) -> None:
    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    dictionary, ambiguous = _read_dictionary(args.dictionary)
    months = _months()
    articles = expand_mentions(load_articles(args.files), dictionary, ambiguous)
    locations = read_locations(args.locations)
    labels = pd.read_csv(args.labels)
    lookup = dict(zip(labels.title_id, labels.label, strict=True))
    title_index, title_stats = llm_index(articles, lookup, months)
    assigned = assign(articles, locations, entity_names(dictionary, args.rule))
    index, stats = llm_index(assigned, lookup, months)
    scope = assigned.loc[assigned.month.isin(months)]
    if (
        not index.set_index(["gu_code", "month"])
        .news_count.ge(title_index.set_index(["gu_code", "month"]).news_count)
        .all()
    ):
        raise ValueError("위치 개체명 배정의 구 기사 수가 제목 매칭보다 작은 구·월이 있습니다.")
    args.output.mkdir(parents=True)
    index.to_csv(args.output / "district_month_index.csv", index=False)
    tone = index.news_tone.dropna()
    summary = {
        "measurement": LLM_MEASUREMENT,
        "protocol": "docs/improvement-protocol.md 부록 F",
        "rule": args.rule,
        "tone_method": "claude-sonnet-5-5 title labels; 낙관 +1, 중립 0, 비관 -1",
        "matching_rule": (
            "title: district name or unique legal dong (appendix D); location entities: exact "
            "full district name or unique legal dong"
            + (
                " or 2+ char short district name except 중구·강서구"
                if args.rule == "secondary"
                else ""
            )
        ),
        "dictionary": {
            "path": str(args.dictionary),
            "sha256": _sha256(args.dictionary),
            "names": int(len(dictionary)),
            "ambiguous_excluded": len(ambiguous),
        },
        "labels_sha256": _sha256(args.labels),
        "inputs": [{"name": path.name, "sha256": _sha256(path)} for path in args.files],
        "location_files": len(list(args.locations.glob("NewsResult_*.json"))),
        "match": {
            "articles": int(len(scope)),
            "with_location_field": int(scope.has_location_field.sum()),
            "with_district_title_only": int(scope.gu_mentions_title.map(bool).sum()),
            "with_district_location_only": int(
                (scope.location_mentions.map(bool) & ~scope.gu_mentions_title.map(bool)).sum()
            ),
            "with_district_after": int(scope.gu_mentions.map(bool).sum()),
            "district_mentions_after": int(scope.gu_mentions.map(len).sum()),
        },
        # Title matching (district name or legal dong, appendix D) before location entities.
        "index_before": title_stats,
        "index_after": stats,
        "tone_definition": (
            "mean of title label over titles assigned to the district when at least "
            f"{MIN_ARTICLES}, else the marked Seoul monthly mean"
        ),
        "count_definition": "articles assigned to the district (title or location entities)",
        "coverage": {"start": months[0], "end": months[-1], **index.attrs["summary"]},
        "index_stats": {
            "news_tone_mean": float(tone.mean()),
            "news_tone_std": float(tone.std()),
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
    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(
        f"구 배정 기사 {summary['match']['with_district_title_only']}→"
        f"{summary['match']['with_district_after']}, 서울 대체 비율 "
        f"{title_stats['seoul_fallback_share']:.3f}→{stats['seoul_fallback_share']:.3f}"
    )


def _panel(args) -> None:
    result = build_panel(args.bundle, args.index_dir, args.run_id, args.output, PANEL_LABEL)
    print(f"위치 개체명 뉴스 지수 {len(result)}개 구·월 행 연결: {args.output}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    index = sub.add_parser("index")
    index.add_argument("--files", type=Path, nargs="+", required=True)
    index.add_argument("--locations", type=Path, required=True)
    index.add_argument("--dictionary", type=Path, required=True)
    index.add_argument("--labels", type=Path, required=True)
    index.add_argument("--rule", choices=["primary", "secondary"], default="primary")
    index.add_argument("--output", type=Path, required=True)
    panel = sub.add_parser("panel")
    panel.add_argument("--bundle", type=Path, required=True)
    panel.add_argument("--index-dir", type=Path, required=True)
    panel.add_argument("--run-id", required=True)
    panel.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        {"index": _index, "panel": _panel}[args.command](args)
    except (ValueError, FileExistsError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
