"""Project a broadened-query BigKinds UI export (improvement-protocol appendix J).

Kept (private, git-ignored ``data/raw/bigkinds-wide``): article id, date, publisher, title,
the provider analysis-exclusion flag and the location entities, plus a per-article
body-excerpt polarity. The 200-character body excerpt is scored in memory with the pinned
local classifier (appendix 2) and never written to disk; the original export is deleted
after the checks pass.

Study v2 §13 re-download (``keep``): the same projection is written to the git-ignored
``data/raw/bigkinds-wide-v2`` and, this time, the 200-character body excerpt is KEPT locally
(``excerpt/<stem>.parquet``: article id, date, publisher, title, excerpt) so a title+excerpt
classifier can be trained. Reporter names, URLs, keywords and other entity lists are never
written; no scoring happens at download time. Excerpts are never committed or published.

    python scripts/bigkinds_wide_project.py project FILE N [FILE N ...]   # N = UI count
    python scripts/bigkinds_wide_project.py keep FILE N [FILE N ...]
    python scripts/bigkinds_wide_project.py overlap
"""

import argparse
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_workbench.news import _xlsx_cells

OUT = Path("data/raw/bigkinds-wide")
OUT_V2 = Path("data/raw/bigkinds-wide-v2")
ORIGINAL = Path("data/raw/bigkinds")
SOURCE = "BigKinds authenticated official UI export"
QUERY = (
    "서울 AND (아파트 OR 주택 OR 부동산) AND (집값 OR 가격 OR 매매 OR 전세 OR 재건축 OR 분양 "
    "OR 대출 OR 규제 OR 공급 OR 청약)"
)
KEEP = ["뉴스 식별자", "일자", "언론사", "제목", "분석제외 여부", "위치"]
BODY = "본문"
BODY_CHARS = 200
# The pinned title scorer truncates at 64 tokens; 200 Korean characters need more.
BODY_MAX_TOKENS = 256
STEM = re.compile(r"NewsResult_(\d{8})-(\d{8})")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def project_frame(
    frame: pd.DataFrame, expected: int, scorer, batch_size: int = 64
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Return (kept columns, per-article body polarity, checks); body text stays in memory."""
    from housing_workbench.youtube_sentiment import score_comments

    missing = [c for c in [*KEEP, BODY] if c not in frame.columns]
    if missing:
        raise ValueError(f"열 없음 {missing}; 열 목록 {list(frame.columns)}")
    ids = frame["뉴스 식별자"].astype(str).str.strip()
    checks = {
        "rows": len(frame),
        "expected_rows": int(expected),
        "rows_match": len(frame) == int(expected),
        "ids_unique": bool(ids.is_unique),
    }
    if not checks["rows_match"] or not checks["ids_unique"]:
        raise ValueError(f"화면 건수·식별자 검사 실패 {checks}")
    kept = frame[KEEP].fillna("").copy()
    kept["뉴스 식별자"] = ids
    body = frame[BODY].fillna("").astype(str).str.strip().str[:BODY_CHARS]
    has_body = body.ne("")
    work = pd.DataFrame({"text": body[has_body].tolist()})
    order = work.text.str.len().sort_values(kind="stable").index
    scored = score_comments(work.loc[order], scorer=scorer, batch_size=batch_size).sort_index()
    scores = pd.DataFrame({"article_id": ids, "has_body": has_body})
    for column in ("p_negative", "p_neutral", "p_positive", "polarity"):
        scores[column] = float("nan")
        scores.loc[has_body, column] = scored[column].to_numpy()
    checks["rows_with_body"] = int(has_body.sum())
    checks["rows_with_locations"] = int(kept["위치"].str.strip().ne("").sum())
    return kept, scores, checks


def project(incoming: Path, expected: int, scorer, out: Path = OUT) -> dict:
    match = STEM.fullmatch(incoming.stem)
    if match is None:
        raise ValueError(f"파일 이름이 NewsResult_YYYYMMDD-YYYYMMDD 형식이 아닙니다: {incoming}")
    raw = incoming.read_bytes()
    frame = _xlsx_cells(incoming)
    kept, scores, checks = project_frame(frame, expected, scorer)
    out.mkdir(parents=True, exist_ok=True)
    (out / "body").mkdir(exist_ok=True)
    target = out / f"{incoming.stem}.csv"
    kept.to_csv(target, index=False, encoding="utf-8-sig")
    body_target = out / "body" / f"{incoming.stem}.csv"
    scores.to_csv(body_target, index=False)
    meta = {
        "source": SOURCE,
        "protocol": "docs/improvement-protocol.md 부록 J",
        "query": QUERY,
        "search_scope": "provider default all-field search; all providers; no analysis-exclusion filter",
        "start": match.group(1),
        "end": match.group(2),
        "expected": int(expected),
        "rows": checks["rows"],
        "checks": checks,
        "original_sha256": _sha(raw),
        "original_bytes": len(raw),
        "original_columns": list(frame.columns),
        "projection": "ID, date, publisher, title, exclusion flag, location entities; original deleted",
        "file": target.name,
        "sha256": _sha(target.read_bytes()),
        "body_scores": {
            "file": f"body/{body_target.name}",
            "sha256": _sha(body_target.read_bytes()),
            "excerpt_chars": BODY_CHARS,
            "max_tokens": getattr(scorer, "max_length", None),
            "scorer": getattr(scorer, "metadata", {"note": "test scorer"}),
            "body_text_written": False,
        },
        "projected_at": datetime.now(UTC).isoformat(),
    }
    (out / f"{incoming.stem}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    incoming.unlink()
    return meta


EXCERPT_COLUMNS = ["article_id", "date", "publisher", "title", "excerpt"]


def keep_frame(frame: pd.DataFrame, expected: int) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Return (kept columns, excerpt table, checks) for the §13 re-download; no scoring."""
    missing = [c for c in [*KEEP, BODY] if c not in frame.columns]
    if missing:
        raise ValueError(f"열 없음 {missing}; 열 목록 {list(frame.columns)}")
    ids = frame["뉴스 식별자"].fillna("").astype(str).str.strip()
    # A row whose every cell is blank (seen once, 2017-09) is counted by the UI.
    blank = frame.fillna("").astype(str).apply(lambda c: c.str.strip()).eq("").all(axis=1)
    checks = {
        "rows": len(frame),
        "expected_rows": int(expected),
        "rows_match": len(frame) == int(expected),
        "blank_rows": int(blank.sum()),
        "ids_unique": bool(ids[~blank].is_unique),
    }
    if not checks["rows_match"] or not checks["ids_unique"]:
        raise ValueError(f"화면 건수·식별자 검사 실패 {checks}")
    kept = frame[KEEP].fillna("").copy()
    kept["뉴스 식별자"] = ids
    excerpt = frame[BODY].fillna("").astype(str).str.strip().str[:BODY_CHARS]
    table = pd.DataFrame(
        {
            "article_id": ids,
            "date": kept["일자"].astype(str).str.strip(),
            "publisher": kept["언론사"].astype(str).str.strip(),
            "title": kept["제목"].astype(str).str.strip(),
            "excerpt": excerpt,
        }
    )[~blank.to_numpy()]
    checks["rows_with_body"] = int(table.excerpt.ne("").sum())
    checks["rows_with_locations"] = int(kept["위치"].astype(str).str.strip().ne("").sum())
    checks["max_excerpt_chars"] = int(table.excerpt.str.len().max() or 0)
    return kept, table.reset_index(drop=True), checks


def keep(incoming: Path, expected: int, out: Path = OUT_V2) -> dict:
    """Project one export for §13: v1 columns as CSV plus the excerpt table as parquet."""
    match = STEM.fullmatch(incoming.stem)
    if match is None:
        raise ValueError(f"파일 이름이 NewsResult_YYYYMMDD-YYYYMMDD 형식이 아닙니다: {incoming}")
    raw = incoming.read_bytes()
    frame = _xlsx_cells(incoming)
    kept, table, checks = keep_frame(frame, expected)
    out.mkdir(parents=True, exist_ok=True)
    (out / "excerpt").mkdir(exist_ok=True)
    target = out / f"{incoming.stem}.csv"
    kept.to_csv(target, index=False, encoding="utf-8-sig")
    excerpt_target = out / "excerpt" / f"{incoming.stem}.parquet"
    table.to_parquet(excerpt_target, index=False)
    meta = {
        "source": SOURCE,
        "protocol": "docs/study-v2-protocol.md §13 (query of improvement-protocol 부록 J)",
        "query": QUERY,
        "search_scope": "provider default all-field search; all providers; no analysis-exclusion filter",
        "start": match.group(1),
        "end": match.group(2),
        "expected": int(expected),
        "rows": checks["rows"],
        "checks": checks,
        "original_sha256": _sha(raw),
        "original_bytes": len(raw),
        "original_columns": list(frame.columns),
        "projection": "ID, date, publisher, title, exclusion flag, location entities; original deleted",
        "file": target.name,
        "sha256": _sha(target.read_bytes()),
        "excerpt": {
            "file": f"excerpt/{excerpt_target.name}",
            "sha256": _sha(excerpt_target.read_bytes()),
            "columns": EXCERPT_COLUMNS,
            "excerpt_chars": BODY_CHARS,
            "body_text_written": True,
            "not_written": "reporter names, URLs, keywords, feature words, person/organization entities",
        },
        "projected_at": datetime.now(UTC).isoformat(),
    }
    (out / f"{incoming.stem}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    incoming.unlink()
    return meta


def _ids(path: Path) -> set[str]:
    if path.suffix == ".csv":
        frame = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    else:
        frame = _xlsx_cells(path).fillna("")
    keep = frame["분석제외 여부"].str.strip().eq("") if "분석제외 여부" in frame else True
    return set(frame.loc[keep, "뉴스 식별자"].str.strip())


def overlap(original: Path = ORIGINAL, wide: Path = OUT) -> dict:
    """Original-query article ids (analysis-exclusion rows dropped) missing from the wide set."""
    files = lambda d: [  # noqa: E731
        d / json.loads(p.read_text())["file"] for p in sorted(d.glob("NewsResult_*.json"))
    ]
    old = set().union(*map(_ids, files(original)))
    new = set().union(*map(_ids, files(wide)))
    return {
        "original_articles": len(old),
        "wide_articles": len(new),
        "original_in_wide": len(old & new),
        "original_missing_from_wide": len(old - new),
        "wide_only": len(new - old),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("project")
    p.add_argument("pairs", nargs="+", help="FILE N [FILE N ...] (UI 건수)")
    k = sub.add_parser("keep")
    k.add_argument("pairs", nargs="+", help="FILE N [FILE N ...] (UI 건수)")
    sub.add_parser("overlap")
    args = parser.parse_args()
    if args.command == "overlap":
        print(json.dumps(overlap(), ensure_ascii=False))
        return
    if len(args.pairs) % 2:
        raise SystemExit("FILE N 쌍으로 지정하세요.")
    if args.command == "keep":
        for path, n in zip(args.pairs[::2], args.pairs[1::2], strict=True):
            c = keep(Path(path), int(n))["checks"]
            print(f"{Path(path).name}: {c['rows']}행, 발췌 {c['rows_with_body']}")
        return
    from housing_workbench.news_sentiment import load_pinned_scorer

    scorer = load_pinned_scorer()
    scorer.max_length = BODY_MAX_TOKENS
    for path, n in zip(args.pairs[::2], args.pairs[1::2], strict=True):
        meta = project(Path(path), int(n), scorer)
        c = meta["checks"]
        print(
            f"{Path(path).name}: {c['rows']}행, 본문 {c['rows_with_body']}, 위치 {c['rows_with_locations']}"
        )


if __name__ == "__main__":
    main()
