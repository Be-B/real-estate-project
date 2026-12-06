"""Step ① collection: read-only access to the term_project BigKinds re-download (protocol §3).

Each month has a projected CSV (id, date, publisher, title, analysis-exclusion flag, location
entities), a JSON sidecar with row checks, and ``excerpt/<file>.parquet`` with the first 200
body characters. Nothing here writes to the source directory.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from housing_nsi import config
from housing_nsi.preprocess import model_text, normalize_title

CSV_COLUMNS = {
    "뉴스 식별자": "article_id",
    "일자": "date",
    "언론사": "publisher",
    "제목": "title",
    "분석제외 여부": "excluded",
    "위치": "locations",
}


def expected_months(first: str = config.FIRST_MONTH, last: str = config.LAST_MONTH) -> list[str]:
    return [p.strftime("%Y-%m") for p in pd.period_range(first, last, freq="M")]


def _month_of(path: Path) -> str:
    stamp = path.stem.split("_")[1][:6]
    return f"{stamp[:4]}-{stamp[4:]}"


@dataclass
class DownloadStatus:
    complete: bool
    months_done: int
    months_expected: int
    missing: list[str]
    failed_checks: list[str]
    incoming_files: int


def download_status(root: Path = config.WIDE_V2) -> DownloadStatus:
    """The corpus is usable only when every month has a sidecar with matching row counts, an
    excerpt file, and the downloader's ``_incoming`` folder is empty."""
    months = expected_months()
    done, failed = set(), []
    for meta_path in sorted(root.glob("NewsResult_*.json")):
        meta = json.loads(meta_path.read_text())
        month = _month_of(meta_path)
        excerpt = root / meta.get("excerpt", {}).get("file", "")
        ok = bool(meta.get("checks", {}).get("rows_match")) and excerpt.is_file()
        (done.add(month) if ok else failed.append(month))
    incoming = root / "_incoming"
    incoming_files = len(list(incoming.iterdir())) if incoming.is_dir() else 0
    missing = [m for m in months if m not in done]
    return DownloadStatus(
        complete=not missing and not failed and incoming_files == 0,
        months_done=len(done & set(months)),
        months_expected=len(months),
        missing=missing,
        failed_checks=failed,
        incoming_files=incoming_files,
    )


# Duplicate rule. term_project ``news.read_news`` strips each title (``_safe_text``) before
# ``news_sentiment.load_articles`` drops (date, title) duplicates; housing-nsi was frozen with the
# raw title string (protocol §3). The raw rule keeps 4 near-duplicate articles (2014-07,
# 2014-12 ×2, 2015-01) that the v2 loader drops (docs/study-v2-protocol.md §14.10). The frozen
# corpus, scores and index use STRIP_TITLES = False; True gives the term_project key.
STRIP_TITLES = False


def load_corpus(root: Path = config.WIDE_V2, *, strip_titles: bool = STRIP_TITLES) -> pd.DataFrame:
    """All articles with cleaned model text.

    Same filters as term_project ``news.read_news`` / ``load_articles``: provider
    analysis-exclusion rows dropped, then duplicates by id and by (date, title) dropped. The
    (date, title) key uses the raw title unless ``strip_titles`` (see ``STRIP_TITLES``).
    """
    frames = []
    for meta_path in sorted(root.glob("NewsResult_*.json")):
        meta = json.loads(meta_path.read_text())
        csv = pd.read_csv(root / meta["file"], dtype=str, keep_default_na=False,
                          encoding="utf-8-sig").rename(columns=CSV_COLUMNS)  # fmt: skip
        excerpt = pd.read_parquet(root / meta["excerpt"]["file"], columns=["article_id", "excerpt"])
        frame = csv.merge(excerpt.drop_duplicates("article_id"), on="article_id", how="left")
        frames.append(frame)
    if not frames:
        raise FileNotFoundError(f"{root}에 뉴스 파일이 없습니다.")
    articles = pd.concat(frames, ignore_index=True)
    articles = articles.loc[articles.excluded.str.strip().eq("")].drop(columns="excluded")
    articles = articles.loc[articles.title.str.strip().ne("")]
    if strip_titles:
        articles["title"] = articles.title.str.strip()
    articles["excerpt"] = articles.excerpt.fillna("").astype(str)
    articles["date"] = pd.to_datetime(articles.date, format="%Y%m%d")
    articles = articles.drop_duplicates("article_id").drop_duplicates(["date", "title"])
    articles["month"] = articles.date.dt.strftime("%Y-%m")
    articles["title_key"] = articles.title.map(normalize_title)
    articles["text"] = [
        model_text(t, e) for t, e in zip(articles.title, articles.excerpt, strict=True)
    ]
    return articles.sort_values(["date", "article_id"]).reset_index(drop=True)


def earlier_kit_title_keys(paths=config.EARLIER_KITS) -> set[str]:
    """Normalised titles already shown to the human labeller in term_project kits."""
    keys: set[str] = set()
    for path in paths:
        if Path(path).is_file():
            sheet = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
            keys |= set(sheet["title"].map(normalize_title))
    return keys
