"""Strict BigKinds-style news import and train-only aggregate text features."""

from __future__ import annotations

import json
import re
import zipfile
from datetime import datetime
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from posixpath import normpath
from xml.etree import ElementTree

import pandas as pd

from housing_workbench.districts import DISTRICTS

ROOT = Path(__file__).resolve().parents[2]
LEXICON_PATH = ROOT / "assets/housing_direction_lexicon.json"
ALIASES = {
    "article_id": ("뉴스식별자", "뉴스 식별자", "article_id", "id"),
    "published_at": ("일자", "날짜", "published_at", "게시일", "작성일"),
    "publisher": ("언론사", "publisher", "매체"),
    "title": ("제목", "title", "뉴스제목"),
    "gu": ("구", "자치구", "gu"),
    "manual_tone": ("manual_tone", "수동논조", "수동 논조"),
}
STOPWORDS = {"서울", "부동산", "아파트", "주택", "관련", "대한", "기자", "뉴스"}


def _normalized_header(value: object) -> str:
    return re.sub(r"\s+", "", str(value).replace("\ufeff", "")).casefold()


def _read_csv(path: Path) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "cp949"):
        try:
            return pd.read_csv(path, dtype=str, keep_default_na=False, encoding=encoding)
        except UnicodeDecodeError as error:
            last_error = error
    raise ValueError("뉴스 CSV는 UTF-8 또는 CP949 인코딩이어야 합니다.") from last_error


def _xlsx_cells(path: Path) -> pd.DataFrame:
    """Read the first plain-value XLSX sheet without formulas or external engines."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
            relationships = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
            first = workbook.find(".//{*}sheet")
            relationship_id = (
                next((value for key, value in first.attrib.items() if key.endswith("}id")), None)
                if first is not None
                else None
            )
            targets = {
                relationship.attrib.get("Id"): relationship.attrib.get("Target", "")
                for relationship in relationships
            }
            target = targets.get(relationship_id, "")
            sheet = normpath(target.lstrip("/") if target.startswith("/xl/") else f"xl/{target}")
            if sheet not in names:
                raise ValueError("첫 번째 XLSX 시트를 찾을 수 없습니다.")
            shared: list[str] = []
            if "xl/sharedStrings.xml" in names:
                root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
                shared = ["".join(node.itertext()) for node in root]
            root = ElementTree.fromstring(archive.read(sheet))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as error:
        raise ValueError("뉴스 XLSX 파일을 해석할 수 없습니다.") from error
    rows: list[dict[int, str]] = []
    for row in root.findall(".//{*}row"):
        values: dict[int, str] = {}
        for cell in row.findall("{*}c"):
            if cell.find("{*}f") is not None:
                raise ValueError("수식이 포함된 XLSX는 가져올 수 없습니다.")
            reference = cell.attrib.get("r", "")
            match = re.match(r"([A-Z]+)", reference)
            if not match:
                raise ValueError("XLSX 셀 주소가 유효하지 않습니다.")
            column = 0
            for letter in match.group(1):
                column = column * 26 + ord(letter) - 64
            kind = cell.attrib.get("t")
            value_node = cell.find("{*}v")
            if kind == "inlineStr":
                value = (
                    "".join(cell.find("{*}is").itertext()) if cell.find("{*}is") is not None else ""
                )
            else:
                value = (
                    value_node.text
                    if value_node is not None and value_node.text is not None
                    else ""
                )
                if kind == "s" and value:
                    try:
                        value = shared[int(value)]
                    except (ValueError, IndexError) as error:
                        raise ValueError("XLSX 공유 문자열 참조가 유효하지 않습니다.") from error
            values[column - 1] = value
        rows.append(values)
    if not rows:
        raise ValueError("뉴스 XLSX에 행이 없습니다.")
    width = max((max(row, default=-1) for row in rows), default=-1) + 1
    matrix = [[row.get(index, "") for index in range(width)] for row in rows]
    return pd.DataFrame(matrix[1:], columns=matrix[0], dtype=str)


def _parse_date(value: str) -> str:
    clean = value.strip()
    for pattern in ("%Y%m%d", "%Y-%m-%d", "%Y.%m.%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(clean, pattern).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"뉴스 일자가 유효하지 않습니다: {clean[:20]}")


def _safe_text(value: object, field: str) -> str:
    text = str(value).strip()
    # Plain strings are never evaluated. Formula-like title text is escaped only
    # at spreadsheet export; legitimate provider titles may begin with '='.
    if not text or "\x00" in text:
        raise ValueError(f"뉴스 {field} 값이 비어 있거나 안전하지 않습니다.")
    return text


def read_news(path: str | Path) -> pd.DataFrame:
    """Normalize an official CSV/XLSX export without retaining article bodies or authors."""
    source = Path(path)
    if source.suffix.casefold() == ".csv":
        raw = _read_csv(source)
    elif source.suffix.casefold() == ".xlsx":
        raw = _xlsx_cells(source)
    else:
        raise ValueError("뉴스 파일은 .csv 또는 .xlsx 형식이어야 합니다.")
    columns = {_normalized_header(column): column for column in raw.columns}
    original_count = len(raw)
    exclusion = columns.get(_normalized_header("분석제외 여부"))
    if exclusion is not None:
        raw = raw.loc[raw[exclusion].astype(str).str.strip().eq("")].copy()
    # Provider exports occasionally contain a fully blank row (counted in the UI total).
    blank = raw.astype(str).apply(lambda column: column.str.strip()).eq("").all(axis=1)
    if blank.any():
        raw = raw.loc[~blank].copy()
    selected: dict[str, str] = {}
    for canonical, aliases in ALIASES.items():
        found = next(
            (
                columns[_normalized_header(alias)]
                for alias in aliases
                if _normalized_header(alias) in columns
            ),
            None,
        )
        if found is not None:
            selected[canonical] = found
    missing = {"article_id", "published_at", "publisher", "title"} - set(selected)
    if missing:
        raise ValueError("뉴스 필수 열 누락: " + ", ".join(sorted(missing)))
    rows = []
    district_names = set(DISTRICTS.values())
    for _, item in raw.iterrows():
        article_id = _safe_text(item[selected["article_id"]], "식별자")
        title = _safe_text(item[selected["title"]], "제목")
        publisher = _safe_text(item[selected["publisher"]], "언론사")
        published = _parse_date(str(item[selected["published_at"]]))
        explicit = str(item[selected["gu"]]).strip() if "gu" in selected else ""
        if explicit and explicit not in district_names:
            raise ValueError(f"서울 자치구가 아닌 뉴스 구 값입니다: {explicit[:20]}")
        mentions = [name for name in district_names if name in title]
        if explicit and explicit not in mentions:
            mentions.append(explicit)
        manual = None
        if "manual_tone" in selected and str(item[selected["manual_tone"]]).strip():
            try:
                manual = float(str(item[selected["manual_tone"]]).strip())
            except ValueError as error:
                raise ValueError("수동 뉴스 논조는 -1..1 숫자여야 합니다.") from error
            if not -1 <= manual <= 1:
                raise ValueError("수동 뉴스 논조는 -1..1 숫자여야 합니다.")
        rows.append(
            {
                "article_id": article_id,
                "published_at": published,
                "month": published[:7],
                "publisher": publisher,
                "title": title,
                "gu_mentions": tuple(sorted(mentions)),
                "manual_tone": manual,
            }
        )
    frame = pd.DataFrame(rows)
    if frame.empty:
        raise ValueError("뉴스 파일에 기사 행이 없습니다.")
    distinct = frame.drop_duplicates(
        subset=["article_id", "published_at", "publisher", "title", "gu_mentions", "manual_tone"]
    )
    if distinct.article_id.duplicated().any():
        raise ValueError("같은 뉴스 식별자에 서로 다른 기사 정보가 있습니다.")
    frame = frame.drop_duplicates("article_id", keep="first")
    frame = frame.drop_duplicates(["published_at", "title"], keep="first")
    frame = frame.sort_values(["published_at", "article_id"]).reset_index(drop=True)
    frame.attrs["quality"] = {
        "export_rows": original_count,
        "after_provider_exclusions": len(raw) + int(blank.sum()),
        "blank_rows_dropped": int(blank.sum()),
        "normalized_articles": len(frame),
    }
    return frame


def _direction_score(title: str, lexicon: dict) -> float | None:
    positive = sum(term in title for term in lexicon["positive"])
    negative = sum(term in title for term in lexicon["negative"])
    return (positive - negative) / (positive + negative) if positive + negative else None


def aggregate_news(
    articles: pd.DataFrame,
    coverage_months: list[str],
    *,
    accept_unvalidated: bool = False,
    min_articles: int = 10,
) -> dict:
    """Return district-month aggregates only for months explicitly queried."""
    if isinstance(min_articles, bool) or not isinstance(min_articles, int) or min_articles < 1:
        raise ValueError("최소 기사 수는 1 이상의 정수여야 합니다.")
    if not isinstance(coverage_months, list) or not coverage_months:
        raise ValueError("명시적인 조회 월 목록이 필요합니다.")
    months = []
    for value in coverage_months:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", value):
            raise ValueError("조회 월은 YYYY-MM 형식이어야 합니다.")
        if value in months:
            raise ValueError("조회 월이 중복되었습니다.")
        months.append(value)
    required = {"article_id", "month", "title", "gu_mentions", "manual_tone"}
    if not required <= set(articles):
        raise ValueError("정규화한 뉴스 기사 열이 필요합니다.")
    if not articles.month.astype(str).str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
        raise ValueError("기사 월이 유효하지 않습니다.")
    tones = pd.to_numeric(articles.manual_tone, errors="coerce")
    invalid_tones = articles.manual_tone.notna() & tones.isna()
    if invalid_tones.any() or not tones.dropna().between(-1, 1).all():
        raise ValueError("수동 뉴스 논조는 -1..1 숫자 또는 결측이어야 합니다.")
    if not articles.gu_mentions.map(
        lambda values: isinstance(values, (tuple, list)) and set(values) <= set(DISTRICTS.values())
    ).all():
        raise ValueError("뉴스의 서울 자치구 목록이 유효하지 않습니다.")
    work = articles.loc[articles.month.isin(months)].copy()
    lexicon = json.loads(LEXICON_PATH.read_text(encoding="utf-8")) if accept_unvalidated else None
    if accept_unvalidated:
        work["direction_tone"] = work.apply(
            lambda row: (
                row.manual_tone
                if pd.notna(row.manual_tone)
                else _direction_score(row.title, lexicon)
            ),
            axis=1,
        )
    else:
        work["direction_tone"] = work.manual_tone
    rows = []
    for month in months:
        city = work.loc[work.month.eq(month)]
        for code, gu in DISTRICTS.items():
            district = city.loc[
                city.gu_mentions.map(lambda values, district=gu: district in values)
            ]
            selected = district if len(district) >= min_articles else city
            scope = "district" if len(district) >= min_articles else "seoul_fallback"
            values = pd.to_numeric(selected.direction_tone, errors="coerce").dropna()
            if values.empty:
                tone, tone_source = None, "missing"
            else:
                tone = float(values.mean())
                all_manual = selected.manual_tone.notna().all()
                method = (
                    "manual"
                    if not accept_unvalidated or all_manual
                    else "manual_or_unvalidated_direction"
                )
                tone_source = f"{scope}_{method}"
            rows.append(
                {
                    "gu_code": code,
                    "gu": gu,
                    "month": month,
                    # Volume always counts district mentions, even when tone
                    # uses the city fallback. Never mix city and district units.
                    "news_count": int(len(district)),
                    "news_tone": tone,
                    "tone_source": tone_source,
                    "district_count": int(len(district)),
                    "seoul_count": int(len(city)),
                    "used_seoul_fallback": scope == "seoul_fallback",
                    "news_missing": tone is None,
                    "scored_articles": int(len(values)),
                    "tone_article_count": int(len(selected)),
                    "scored_share": float(len(values) / len(selected)) if len(selected) else None,
                }
            )
    return {
        "status": "ok",
        "rows": rows,
        "coverage_months": months,
        "article_count": int(len(work)),
        "scored_article_count": int(work.direction_tone.notna().sum()),
        "scored_article_share": float(work.direction_tone.notna().mean()) if len(work) else None,
        "count_definition": "district-title mentions only; never replaced by Seoul volume",
        "direction_definition": "mean score among scored titles only; district or marked Seoul fallback",
        "tone_method": "manual annotation; unvalidated direction fallback allowed"
        if accept_unvalidated
        else "manual annotation only",
        "notice": "미검증 가격 방향 점수는 감정·정서나 검증된 RQ1 논조가 아닙니다.",
    }


def _tokens(text: str) -> list[str]:
    return [token for token in re.findall(r"[가-힣]{2,}", text) if token not in STOPWORDS]


@lru_cache(maxsize=1)
def _kiwi_engine():
    try:
        from kiwipiepy import Kiwi
    except ImportError as error:
        raise ValueError(
            "Kiwi 형태소 분석에는 uv sync --extra analysis --extra text가 필요합니다."
        ) from error
    return Kiwi(num_workers=4)


def _morpheme_documents(texts):
    for tokens in _kiwi_engine().tokenize(texts):
        yield [
            token.form
            for token in tokens
            if (token.tag.startswith("NN") or token.tag in ("VA", "VV"))
            and len(token.form) >= 2
            and token.form not in STOPWORDS
        ]


def fit_news_topics(
    articles: pd.DataFrame,
    training_end: str,
    *,
    seed: int = 42,
    n_topics: int = 3,
    max_training_articles: int = 20000,
    tokenizer: str = "regex",
    return_article_topics: bool = False,
) -> dict:
    """Fit TF-IDF keywords and count-based LDA on training titles only.

    With ``return_article_topics`` the result also holds ``article_topics``, the argmax
    topic number (1-based) of every input title in input order.
    """
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(training_end)):
        raise ValueError("토픽 학습 종료 월은 YYYY-MM 형식이어야 합니다.")
    if tokenizer not in ("regex", "kiwi"):
        raise ValueError("토픽 토큰화는 regex 또는 kiwi여야 합니다.")
    if tokenizer == "kiwi":
        _kiwi_engine()
    if isinstance(n_topics, bool) or not isinstance(n_topics, int) or not 2 <= n_topics <= 10:
        raise ValueError("토픽 수는 2~10의 정수여야 합니다.")
    required = {"article_id", "month", "title"}
    if not required <= set(articles):
        raise ValueError("정규화한 뉴스 기사 열이 필요합니다.")
    if not articles.month.astype(str).str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
        raise ValueError("기사 월이 유효하지 않습니다.")
    training = (
        articles.loc[articles.month.le(training_end)]
        .sort_values(["month", "article_id"])
        .reset_index(drop=True)
    )
    eligible_training_articles = len(training)
    if (
        isinstance(max_training_articles, bool)
        or not isinstance(max_training_articles, int)
        or max_training_articles < 10
    ):
        raise ValueError("토픽 학습 기사 상한은 10 이상의 정수여야 합니다.")
    if len(training) > max_training_articles:
        per_month = max_training_articles // training.month.nunique()
        selected = [
            rows.sample(n=min(len(rows), per_month), random_state=seed).index
            for _, rows in training.groupby("month")
        ]
        index = [int(value) for group in selected for value in group]
        remaining = training.loc[~training.index.isin(index)]
        if len(index) < max_training_articles:
            index.extend(
                remaining.sample(
                    n=max_training_articles - len(index), random_state=seed
                ).index.tolist()
            )
        training = training.loc[index].sort_values(["month", "article_id"])
    if len(training) < max(10, n_topics * 2):
        return {
            "status": "insufficient_articles",
            "training_end": training_end,
            "training_articles": int(len(training)),
            "notice": "토픽 모델을 적합하지 않았습니다.",
        }
    try:
        from sklearn.decomposition import LatentDirichletAllocation
        from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
    except ImportError as error:
        raise ValueError("뉴스 토픽 분석에는 analysis 환경이 필요합니다.") from error
    vectorizer = (
        CountVectorizer(analyzer=lambda values: values, lowercase=False, min_df=2)
        if tokenizer == "kiwi"
        else CountVectorizer(tokenizer=_tokens, token_pattern=None, lowercase=False, min_df=2)
    )
    try:
        counts = vectorizer.fit_transform(
            _morpheme_documents(training.title.tolist()) if tokenizer == "kiwi" else training.title
        )
    except ValueError:
        return {
            "status": "insufficient_vocabulary",
            "training_end": training_end,
            "training_articles": len(training),
            "notice": "학습 제목에서 충분한 반복 단어를 찾지 못했습니다.",
        }
    terms = vectorizer.get_feature_names_out()
    if counts.shape[1] < n_topics:
        return {
            "status": "insufficient_vocabulary",
            "training_end": training_end,
            "training_articles": int(len(training)),
            "vocabulary_size": int(counts.shape[1]),
            "notice": "토픽 모델을 적합하지 않았습니다.",
        }
    tfidf = TfidfTransformer().fit_transform(counts)
    average = tfidf.mean(axis=0).A1
    keyword_order = average.argsort()[::-1][:15]
    model = LatentDirichletAllocation(
        n_components=n_topics,
        random_state=seed,
        learning_method="batch",
        max_iter=15,
        max_doc_update_iter=20,
    ).fit(counts)
    topic_terms = []
    for number, weights in enumerate(model.components_, start=1):
        order = weights.argsort()[::-1][:10]
        topic_terms.append({"topic": number, "terms": terms[order].tolist()})
    all_counts = vectorizer.transform(
        _morpheme_documents(articles.title.tolist()) if tokenizer == "kiwi" else articles.title
    )
    shares = model.transform(all_counts)
    monthly = pd.DataFrame(shares, columns=[f"topic_{i}_share" for i in range(1, n_topics + 1)])
    monthly["month"] = articles.month.to_numpy()
    monthly_rows = monthly.groupby("month", as_index=False).mean().to_dict(orient="records")
    extra = (
        {"article_topics": (shares.argmax(axis=1) + 1).tolist()} if return_article_topics else {}
    )
    return {
        "status": "ok",
        "training_end": training_end,
        "training_articles": int(len(training)),
        "eligible_training_articles": eligible_training_articles,
        "sampling": "month-stratified, fixed seed; capped at 20,000 by default",
        "max_training_articles": max_training_articles,
        "lda_settings": {"max_iter": 15, "max_doc_update_iter": 20},
        "training_start_actual": str(training.month.min()),
        "training_end_actual": str(training.month.max()),
        "vocabulary_size": int(len(terms)),
        "total_articles_transformed": int(len(articles)),
        "seed": seed,
        "n_topics": n_topics,
        "text_processor": f"Kiwi {version('kiwipiepy')}: nouns, verbs, adjectives"
        if tokenizer == "kiwi"
        else "Korean regex tokens; morphology not implemented",
        "tfidf_terms": [
            {"term": str(terms[index]), "weight": float(average[index])} for index in keyword_order
        ],
        "topics": topic_terms,
        "monthly_topic_shares": monthly_rows,
        "notice": "제목 원문은 결과에 포함하지 않으며 토픽은 학습 종료 월까지의 제목으로만 적합했습니다.",
        **extra,
    }
