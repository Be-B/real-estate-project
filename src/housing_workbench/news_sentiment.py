"""뉴스 제목의 고정 공개 한국어 금융뉴스 감성 모델 추론, 구·월 지수, 블라인드 라벨링 도구.

학습·튜닝을 수행하지 않는다. 이 지수는 기업 뉴스의 호재·악재·중립 감성으로 학습된
모델을 주택 뉴스 제목에 적용한 미검증 대리 지표이며 주택가격 방향의 검증된 측정이 아니다.
제목 원문은 비공개 로컬 파일(라벨링 시트)에만 남기고 점수 파일·지수·요약에는 넣지 않는다.
"""

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.districts import DISTRICTS

MODEL_ID = "FISA-conclave/klue-roberta-news-sentiment"
MODEL_REVISION = "b1950b9499e5f24e1e36593c62720cc1b2326c6b"
SAFETENSORS_SHA256 = "0a1f34b9192292b118bcfb660facd9a73cbfa4fee0401303202d4192555ed6b7"
LICENSE_NOTE = (
    "Apache-2.0 declared in model card YAML/README by the uploader; no LICENSE file; "
    "trained on mixed-license data (finance_sentiment_corpus MT of Financial PhraseBank, "
    "korfin-asc CC-BY-SA-4.0, twice_kr_fin); base klue/roberta-base"
)
MEASUREMENT = "unvalidated_korean_finnews_sentiment_proxy"
# LLM title labels (housing_workbench.llm_tone) share the import path below.
LLM_MEASUREMENT = "llm_housing_direction_label_not_human_validated"
# LLM-free SO-PMI auto lexicon (housing_workbench.sopmi_lexicon, appendix G).
SOPMI_MEASUREMENT = "sopmi_auto_lexicon_housing_direction_not_validated"
NOTICE = (
    "기업 뉴스 호재·악재·중립 감성으로 학습된 한국어 모델을 주택 뉴스 제목에 적용한 미검증 대리 "
    "지표입니다. 주택가격 방향의 검증된 측정이 아니며, 사람 라벨 검증 전에는 정확도를 주장하지 않습니다."
)
LIMITATIONS = [
    "모델 가중치는 2025-12-05에 공개되어 시험 시작(2022-01) 이후의 자료로 학습되었을 수 있습니다.",
    "라벨은 기업 뉴스의 호재/악재/중립 감성이며 주택가격 상승/하락 방향이 아닙니다.",
    "학습 자료의 라이선스가 혼합되어 있고 저장소에 별도 LICENSE 파일이 없습니다.",
    "제목만 64 토큰까지 사용하며 본문은 사용하지 않습니다.",
]
MAX_LENGTH = 64
MIN_ARTICLES = 10
SEED = 20261128
LABELS = ("positive", "neutral", "negative")
MONTH_PATTERN = r"\d{4}-(0[1-9]|1[0-2])"
INDEX_COLUMNS = [
    "gu_code",
    "gu",
    "month",
    "news_count",
    "news_tone",
    "tone_source",
    "district_count",
    "seoul_count",
    "used_seoul_fallback",
    "news_missing",
    "scored_articles",
    "tone_article_count",
    "scored_share",
]
# Panel columns describing the direction measurement; replaced together on import.
TONE_COLUMNS = [
    "news_tone",
    "tone_source",
    "used_seoul_fallback",
    "news_missing",
    "scored_articles",
    "tone_article_count",
    "scored_share",
]
VOCABULARY = {"news": ("상승", "하락", "중립"), "youtube": ("긍정", "부정", "중립")}
MODEL_TO_HUMAN = {
    "news": {"positive": "상승", "negative": "하락", "neutral": "중립"},
    "youtube": {"positive": "긍정", "negative": "부정", "neutral": "중립"},
}
SHEET_COLUMNS = ["item_id", "text", "label"]
KEY_COLUMNS = ["item_id", "domain", "source_id", "month", "model_label", "polarity"]


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _finite(value) -> float | None:
    return float(value) if pd.notna(value) else None


def _save_new_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2, allow_nan=False)


def load_articles(files) -> pd.DataFrame:
    """Normalize exports with the same validation and dedupe as ``cli._import_news``.

    ``read_news`` already drops provider analysis-exclusion rows; ``aggregate_news``
    applies no further article filter beyond the requested months.
    """
    from housing_workbench.news import read_news

    paths = [Path(path) for path in files]
    if not paths:
        raise ValueError("뉴스 파일이 필요합니다.")
    frames = [read_news(path) for path in paths]
    for path, frame in zip(paths, frames, strict=True):
        sidecar = path.with_suffix(".json")
        if not sidecar.exists():
            continue
        source = json.loads(sidecar.read_text())
        if source.get("source") == "BigKinds authenticated official UI export":
            first, last = (
                datetime.strptime(source[key], "%Y%m%d").date().isoformat()
                for key in ("start", "end")
            )
            if not frame.published_at.between(first, last).all():
                raise ValueError("뉴스 기사 날짜가 검증된 파일의 조회 기간을 벗어납니다.")
    quality = [frame.attrs.get("quality", {}) for frame in frames]
    articles = pd.concat(frames, ignore_index=True)
    distinct = articles.drop_duplicates(
        subset=["article_id", "published_at", "publisher", "title", "gu_mentions", "manual_tone"]
    )
    if distinct.article_id.duplicated().any():
        raise ValueError("뉴스 파일 간 같은 식별자에 서로 다른 기사가 있습니다.")
    articles = articles.drop_duplicates("article_id").drop_duplicates(["published_at", "title"])
    articles = articles.reset_index(drop=True)
    articles.attrs["quality"] = quality
    return articles


class PinnedNewsScorer:
    """Pinned checkpoint, loaded lazily so tests and the web app never import torch."""

    def __init__(self) -> None:
        import torch
        import transformers
        from huggingface_hub import hf_hub_download
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        weights = Path(hf_hub_download(MODEL_ID, "model.safetensors", revision=MODEL_REVISION))
        digest = _sha256(weights)
        if digest != SAFETENSORS_SHA256:
            raise ValueError("뉴스 감성 모델 safetensors checksum이 고정값과 다릅니다.")
        self.device = "mps" if torch.backends.mps.is_available() else "cpu"
        self.max_length = MAX_LENGTH
        self._torch = torch
        self._tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
        self._model = AutoModelForSequenceClassification.from_pretrained(
            MODEL_ID, revision=MODEL_REVISION, use_safetensors=True, dtype=torch.float32
        )
        self._model.to(self.device).eval()
        self.id2label = {int(key): str(value) for key, value in self._model.config.id2label.items()}
        self.metadata = {
            "device": self.device,
            "dtype": "float32",
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "safetensors_sha256_verified": digest,
            "max_length": MAX_LENGTH,
        }

    def __call__(self, texts: list[str]) -> np.ndarray:
        encoded = self._tokenizer(
            texts, truncation=True, max_length=self.max_length, padding=True, return_tensors="pt"
        ).to(self.device)
        with self._torch.inference_mode():
            logits = self._model(**encoded).logits
        return self._torch.softmax(logits.float(), dim=-1).cpu().numpy()


def load_pinned_scorer() -> PinnedNewsScorer:
    try:
        return PinnedNewsScorer()
    except ImportError as error:
        raise ValueError(
            "감성 모델 환경이 없습니다. uv sync --extra sentiment를 실행하세요."
        ) from error


def score_headlines(articles: pd.DataFrame, scorer=None, batch_size: int = 128) -> pd.DataFrame:
    """Probabilities in the model config's label order; polarity is P(positive) - P(negative)."""
    from housing_workbench.youtube_sentiment import score_comments

    required = {"article_id", "month", "gu_mentions", "title"}
    if not required <= set(articles):
        raise ValueError("정규화한 뉴스 기사 열이 필요합니다.")
    scorer = scorer if scorer is not None else load_pinned_scorer()
    frame = articles[["article_id", "month", "gu_mentions"]].copy()
    frame["text"] = articles["title"].fillna("").astype(str)
    # Length-sorted batches minimize padding; the original row order is restored after.
    order = np.argsort(frame.text.str.len().to_numpy(), kind="stable")
    scored = score_comments(frame.iloc[order], scorer=scorer, batch_size=batch_size)
    scored = scored.sort_index().drop(columns="text")
    columns = ["article_id", "month", "gu_mentions"]
    columns += [f"p_{label}" for label in sorted(LABELS)] + ["polarity", "model_label"]
    return scored[columns].reset_index(drop=True)


def _months(months) -> list[str]:
    calendar = [str(month) for month in months]
    if not calendar:
        raise ValueError("명시적인 조회 월 목록이 필요합니다.")
    if not pd.Series(calendar).str.fullmatch(MONTH_PATTERN).all():
        raise ValueError("조회 월은 YYYY-MM 형식이어야 합니다.")
    if len(set(calendar)) != len(calendar):
        raise ValueError("조회 월이 중복되었습니다.")
    return calendar


def aggregate_monthly(
    scored: pd.DataFrame, months, min_articles: int = MIN_ARTICLES
) -> pd.DataFrame:
    """District-month tone with the exact ``aggregate_news`` fallback rule and units.

    Every relevant title is scored, so the denominator is all articles in the selected
    scope: district-mention articles when there are at least ``min_articles``, otherwise
    all Seoul articles of the month (flagged). ``news_count`` is always the district count.
    """
    if isinstance(min_articles, bool) or not isinstance(min_articles, int) or min_articles < 1:
        raise ValueError("최소 기사 수는 1 이상의 정수여야 합니다.")
    calendar = _months(months)
    required = {"article_id", "month", "gu_mentions", "polarity"}
    if not required <= set(scored):
        raise ValueError("점수를 매긴 뉴스 기사 열이 필요합니다.")
    names = set(DISTRICTS.values())
    if not scored.gu_mentions.map(
        lambda values: isinstance(values, (tuple, list)) and set(values) <= names
    ).all():
        raise ValueError("뉴스의 서울 자치구 목록이 유효하지 않습니다.")
    polarity = pd.to_numeric(scored.polarity, errors="coerce")
    if polarity.isna().any() or not polarity.between(-1, 1).all():
        raise ValueError("제목 점수는 -1..1 숫자여야 합니다.")
    work = scored.loc[scored.month.isin(calendar), ["month", "gu_mentions"]].copy()
    work["polarity"] = polarity.loc[work.index]
    city = work.groupby("month").polarity.agg(["size", "mean"])
    exploded = work.explode("gu_mentions").dropna(subset=["gu_mentions"])
    district = exploded.groupby(["month", "gu_mentions"]).polarity.agg(["size", "mean"])
    rows = []
    for month in calendar:
        seoul_count = int(city["size"].get(month, 0))
        for code, gu in DISTRICTS.items():
            count = int(district["size"].get((month, gu), 0))
            use_district = count >= min_articles
            selected = count if use_district else seoul_count
            if selected == 0:
                tone, source = None, "missing"
            else:
                tone = float(district["mean"][(month, gu)] if use_district else city["mean"][month])
                source = f"{'district' if use_district else 'seoul_fallback'}_model"
            rows.append(
                {
                    "gu_code": code,
                    "gu": gu,
                    "month": month,
                    "news_count": count,
                    "news_tone": tone,
                    "tone_source": source,
                    "district_count": count,
                    "seoul_count": seoul_count,
                    "used_seoul_fallback": not use_district,
                    "news_missing": tone is None,
                    "scored_articles": selected,
                    "tone_article_count": selected,
                    "scored_share": 1.0 if selected else None,
                }
            )
    index = pd.DataFrame(rows, columns=INDEX_COLUMNS)
    index.attrs["summary"] = {
        "months_total": len(calendar),
        "district_month_rows": len(index),
        "articles_in_months": len(work),
        "articles_outside_months": int(len(scored) - len(work)),
        "articles_with_district_mention": int(work.gu_mentions.map(len).gt(0).sum()),
        "min_articles": min_articles,
        "seoul_fallback_rows": int(index.used_seoul_fallback.sum()),
        "seoul_fallback_share": float(index.used_seoul_fallback.mean()),
        "missing_rows": int(index.news_missing.sum()),
    }
    return index


def _spreadsheet_safe(text: str) -> str:
    # Spreadsheet apps evaluate cells beginning with these characters.
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _stratified_sample(
    pool: pd.DataFrame, strata: list[str], n: int, rng: np.random.Generator
) -> pd.DataFrame:
    """Allocate as evenly as possible across strata; undersized strata pass on quota."""
    groups = {key: rows for key, rows in pool.groupby(strata, sort=True)}
    quotas = dict.fromkeys(groups, 0)
    # One item at a time to the open stratum with the smallest quota (ties: sorted order).
    for _ in range(min(n, len(pool))):
        key = min((key for key in groups if quotas[key] < len(groups[key])), key=quotas.__getitem__)
        quotas[key] += 1
    parts = [
        rows.iloc[np.sort(rng.choice(len(rows), size=quotas[key], replace=False))]
        for key, rows in groups.items()
        if quotas[key]
    ]
    return pd.concat(parts) if parts else pool.iloc[:0]


README_NEWS = """# 뉴스 제목 라벨링 안내

이 폴더의 `sheet_annotator_A.csv`와 `sheet_annotator_B.csv`는 같은 제목을 서로 다른 순서로 담은
블라인드 시트입니다. `key.csv`에는 모델 결과가 있으므로 라벨링이 끝날 때까지 열지 마세요.

## 진행 방법

1. 자기 시트 하나만 엽니다. 다른 사람의 시트·`key.csv`는 보지 않고, 라벨을 서로 상의하지 않습니다.
2. `label` 열에 `상승`, `하락`, `중립` 중 하나를 정확히 입력합니다. 모든 행을 채웁니다.
3. 제목만 보고 판단합니다. 기사 본문을 검색하거나 열지 않습니다.
4. 다른 열과 행 순서를 바꾸지 말고 같은 이름의 CSV(UTF-8)로 저장합니다.

## 판단 기준: 서울 주택가격 방향에 대한 함의

- **상승**: 제목이 서울 주택(아파트) 가격의 오름, 반등, 강세, 상승 압력을 직접 말할 때.
- **하락**: 제목이 가격의 내림, 약세, 급매 증가, 하락 압력을 직접 말할 때.
- **중립**: 방향이 없거나 섞여 있을 때, 정책·금리·공급 사실만 전하고 가격 방향을 말하지 않을 때,
  판단에 추측이 필요할 때. 애매하면 중립입니다.
- 매수자에게 좋은지 나쁜지가 아니라 **가격이 오르는 쪽인지 내리는 쪽인지**를 봅니다.
- 전세·월세 가격만 다루는 제목도 그 가격의 방향으로 판단합니다.

## 예시 (설명용으로 만든 문장이며 실제 기사가 아닙니다)

| 예시 제목 | 라벨 |
|---|---|
| 서남권 아파트값 5주째 오름폭 확대 | 상승 |
| 재건축 단지 신고가 잇따라 | 상승 |
| 외곽 단지 호가 일제히 낮춰… 거래 절벽 | 하락 |
| 매매가 넉 달 연속 내림세 | 하락 |
| 정부, 다음 달 주택 공급 대책 발표 예정 | 중립 |
| 기준금리 동결… 시장 반응 엇갈려 | 중립 |
| 강북은 오르고 강남은 주춤 | 중립 |
"""

README_YOUTUBE = """# YouTube 댓글 라벨링 안내

이 폴더의 `sheet_annotator_A.csv`와 `sheet_annotator_B.csv`는 같은 댓글을 서로 다른 순서로 담은
블라인드 시트입니다. `key.csv`에는 모델 결과가 있으므로 라벨링이 끝날 때까지 열지 마세요.

## 진행 방법

1. 자기 시트 하나만 엽니다. 다른 사람의 시트·`key.csv`는 보지 않고, 라벨을 서로 상의하지 않습니다.
2. `label` 열에 `긍정`, `부정`, `중립` 중 하나를 정확히 입력합니다. 모든 행을 채웁니다.
3. 댓글 문장만 보고 판단합니다. 영상이나 작성자를 찾아보지 않습니다.
4. 다른 열과 행 순서를 바꾸지 말고 같은 이름의 CSV(UTF-8)로 저장합니다.

## 판단 기준: 댓글 작성자의 전반적 감정·태도

- **긍정**: 기대, 만족, 감사, 낙관, 칭찬이 중심일 때.
- **부정**: 불안, 분노, 비난, 실망, 비관이 중심일 때.
- **중립**: 질문, 정보 전달, 사실 나열, 감정이 섞여 어느 쪽도 우세하지 않을 때. 애매하면 중립입니다.
- 반어·비꼼은 문자 그대로가 아니라 작성자가 뜻한 감정으로 판단합니다.
- 주택가격이 오를지 내릴지가 아니라 **작성자의 감정 방향**을 봅니다.

## 예시 (설명용으로 만든 문장이며 실제 댓글이 아닙니다)

| 예시 댓글 | 라벨 |
|---|---|
| 설명이 정말 알기 쉬워요. 덕분에 정리가 됐습니다 | 긍정 |
| 내년엔 내 집 마련할 수 있을 것 같아 기대돼요 | 긍정 |
| 또 이런 대책이라니 정말 답답하네요 | 부정 |
| 대출 이자 때문에 잠이 안 옵니다 | 부정 |
| 이 지역 학군 정보도 다뤄 주실 수 있나요? | 중립 |
| 지난달 거래량이 3천 건이었다고 하네요 | 중립 |
| 와 대단하다, 집값이 또 올라서 정말 행복하네요^^ | 부정 |
"""


def _write_sheet_set(
    items: pd.DataFrame, folder: Path, domain: str, prefix: str, readme: str, seed: int
) -> dict:
    """items: source_id, month, text, model_label, polarity (one row per item)."""
    rng = np.random.default_rng(seed)
    items = items.iloc[rng.permutation(len(items))].reset_index(drop=True)
    width = max(3, len(str(len(items))))
    items.insert(0, "item_id", [f"{prefix}{i + 1:0{width}d}" for i in range(len(items))])
    items["domain"] = domain
    items["text"] = items.text.fillna("").astype(str).map(_spreadsheet_safe)
    folder.mkdir(parents=True)
    for annotator in ("A", "B"):
        order = rng.permutation(len(items))
        sheet = items.iloc[order][["item_id", "text"]].assign(label="")
        sheet[SHEET_COLUMNS].to_csv(
            folder / f"sheet_annotator_{annotator}.csv", index=False, encoding="utf-8-sig"
        )
    items[KEY_COLUMNS].to_csv(folder / "key.csv", index=False, encoding="utf-8-sig")
    (folder / "README_라벨링.md").write_text(readme, encoding="utf-8")
    return {
        "items": len(items),
        "model_label_counts": {k: int(v) for k, v in items.model_label.value_counts().items()},
        "vocabulary": list(VOCABULARY[domain]),
    }


def blind_labeling_sheets(
    news: pd.DataFrame,
    youtube_sample: pd.DataFrame | None,
    output: str | Path,
    *,
    n: int = 300,
    seed: int = SEED,
) -> dict:
    """Write blind A/B sheets and a private key per domain; annotator sheets hold no model output.

    news: article_id, month, title, model_label, polarity.
    youtube_sample: rows of ``youtube-sentiment-v1/labeling_sample.csv``.
    """
    root = Path(output)
    if root.exists():
        raise ValueError("라벨링 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("표본 크기는 1 이상의 정수여야 합니다.")
    required = {"article_id", "month", "title", "model_label", "polarity"}
    if not required <= set(news):
        raise ValueError("뉴스 라벨링 표본에 필요한 열이 없습니다.")
    pool = news.loc[:, sorted(required)].sort_values("article_id", kind="stable")
    pool = pool.assign(year=pool.month.astype(str).str[:4])
    rng = np.random.default_rng(seed)
    sample = _stratified_sample(pool, ["year", "model_label"], n, rng)
    news_items = sample.rename(columns={"article_id": "source_id", "title": "text"})[
        ["source_id", "month", "text", "model_label", "polarity"]
    ]
    summary = {
        "seed": seed,
        "news": {
            **_write_sheet_set(news_items, root / "news", "news", "N", README_NEWS, seed + 1),
            "strata": "year x model_label, allocated as evenly as possible",
            "year_counts": {k: int(v) for k, v in sample.year.value_counts().sort_index().items()},
        },
    }
    if youtube_sample is not None:
        required = {"comment_id", "month", "text", "model_label", "polarity"}
        if not required <= set(youtube_sample):
            raise ValueError("YouTube 라벨링 표본에 필요한 열이 없습니다.")
        if youtube_sample.comment_id.duplicated().any():
            raise ValueError("YouTube 라벨링 표본에 중복 댓글이 있습니다.")
        youtube_items = youtube_sample.rename(columns={"comment_id": "source_id"})[
            ["source_id", "month", "text", "model_label", "polarity"]
        ].reset_index(drop=True)
        summary["youtube"] = _write_sheet_set(
            youtube_items, root / "youtube", "youtube", "Y", README_YOUTUBE, seed + 2
        )
    _save_new_json(root / "sampling_summary.json", summary)
    return summary


def _read_labels(path, vocabulary) -> pd.Series:
    sheet = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if not set(SHEET_COLUMNS) <= set(sheet):
        raise ValueError("라벨링 시트 열은 item_id, text, label이어야 합니다.")
    if sheet.item_id.duplicated().any():
        raise ValueError("라벨링 시트에 중복 item_id가 있습니다.")
    labels = sheet.set_index("item_id").label.str.strip()
    invalid = labels.ne("") & ~labels.isin(vocabulary)
    if invalid.any():
        raise ValueError(
            f"허용하지 않는 라벨이 {int(invalid.sum())}건 있습니다: " + "/".join(vocabulary)
        )
    return labels


def _cohen_kappa(a: pd.Series, b: pd.Series, labels) -> float | None:
    observed = float((a.to_numpy() == b.to_numpy()).mean())
    expected = sum(float((a == label).mean()) * float((b == label).mean()) for label in labels)
    return None if np.isclose(expected, 1) else (observed - expected) / (1 - expected)


def labeling_agreement(sheet_a, sheet_b, key) -> dict:
    """Cohen's kappa between annotators; model accuracy/macro-F1 on items where A == B."""
    key_frame = pd.read_csv(key, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if not set(KEY_COLUMNS) <= set(key_frame) or key_frame.item_id.duplicated().any():
        raise ValueError("key.csv 형식이 유효하지 않습니다.")
    domains = key_frame.domain.unique().tolist()
    if len(domains) != 1 or domains[0] not in VOCABULARY:
        raise ValueError("key.csv의 domain은 news 또는 youtube 하나여야 합니다.")
    domain = domains[0]
    vocabulary = VOCABULARY[domain]
    a = _read_labels(sheet_a, vocabulary)
    b = _read_labels(sheet_b, vocabulary)
    ids = set(key_frame.item_id)
    if set(a.index) != ids or set(b.index) != ids:
        raise ValueError("두 시트와 key의 item_id 집합이 다릅니다.")
    order = key_frame.item_id.tolist()
    a, b = a.reindex(order), b.reindex(order)
    labeled = a.ne("") & b.ne("")
    if not labeled.any():
        raise ValueError("두 사람이 모두 라벨링한 항목이 없습니다.")
    a_l, b_l = a[labeled], b[labeled]
    agree = a_l.eq(b_l)
    mapping = MODEL_TO_HUMAN[domain]
    model = key_frame.set_index("item_id").model_label.str.lower().reindex(order)
    if not model.isin(mapping).all():
        raise ValueError("key.csv의 model_label은 positive·neutral·negative여야 합니다.")
    truth = a_l[agree]
    predicted = model[labeled][agree].map(mapping)
    present = [label for label in vocabulary if label in set(truth) | set(predicted)]
    per_class = {}
    for label in present:
        tp = int(((predicted == label) & (truth == label)).sum())
        fp = int(((predicted == label) & (truth != label)).sum())
        fn = int(((predicted != label) & (truth == label)).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": int((truth == label).sum()),
        }
    confusion = {
        human: {label: int(((truth == human) & (predicted == label)).sum()) for label in vocabulary}
        for human in vocabulary
    }
    return {
        "domain": domain,
        "items": len(order),
        "items_labeled_by_both": int(labeled.sum()),
        "items_unlabeled_excluded": int((~labeled).sum()),
        "annotator_agreement": {
            "cohen_kappa": _cohen_kappa(a_l, b_l, vocabulary),
            "raw_agreement": float(agree.mean()),
        },
        "adjudication": "items where annotator A label equals annotator B label",
        "adjudicated_items": int(agree.sum()),
        "disagreements_excluded": int((~agree).sum()),
        "model_label_mapping": mapping,
        "mapping_note": (
            "모델 positive→상승, negative→하락, neutral→중립 대응은 가정입니다. "
            "모델 라벨은 기업 뉴스 호재·악재 감성이며 주택가격 방향이 아닙니다."
            if domain == "news"
            else "모델 positive→긍정, negative→부정, neutral→중립."
        ),
        "model_vs_adjudicated": {
            "accuracy": float((predicted == truth).mean()) if len(truth) else None,
            "macro_f1": float(np.mean([v["f1"] for v in per_class.values()]))
            if per_class
            else None,
            "macro_f1_labels": present,
            "per_class": per_class,
            "confusion_matrix": {"rows": "adjudicated human", "columns": "model", **confusion},
        },
        "original_text_included": False,
    }


def compare_runs(
    pred_a: pd.DataFrame,
    pred_b: pd.DataFrame,
    *,
    group_a: str,
    group_b: str,
    block_months: int,
    seed: int,
) -> dict:
    """Same-model paired |error| difference B minus A on identical keys; negative favors B."""
    from housing_workbench.diagnostics import monthly_block_bootstrap

    required = {"gu_code", "month", "model", "feature_group", "y_true", "y_pred"}
    for name, frame in (("a", pred_a), ("b", pred_b)):
        if not required <= set(frame):
            raise ValueError(f"{name} 예측 파일의 열이 부족합니다.")
    side_a = pred_a.loc[pred_a.feature_group.eq(group_a)].copy()
    side_b = pred_b.loc[pred_b.feature_group.eq(group_b)].copy()
    if side_a.empty or side_b.empty:
        raise ValueError("비교할 변수군의 예측이 없습니다.")
    if set(side_a.model) != set(side_b.model):
        raise ValueError("두 실행의 모델 목록이 다릅니다.")
    keys = ["gu_code", "month"]
    output = []
    for model in sorted(set(side_a.model)):
        a = side_a.loc[side_a.model.eq(model)].astype({"gu_code": str, "month": str})
        b = side_b.loc[side_b.model.eq(model)].astype({"gu_code": str, "month": str})
        if a.duplicated(keys).any() or b.duplicated(keys).any():
            raise ValueError(f"{model}의 구·월 키가 중복되었습니다.")
        if "horizon_months" in a and "horizon_months" in b:
            if set(a.horizon_months) != set(b.horizon_months):
                raise ValueError(f"{model}의 두 실행 예측 기간이 다릅니다.")
        paired = a.merge(b, on=keys, how="inner", suffixes=("_a", "_b"))
        if (
            len(paired) != len(a)
            or len(paired) != len(b)
            or not np.allclose(paired.y_true_a, paired.y_true_b)
        ):
            raise ValueError(f"{model}의 두 실행이 같은 구·월·정답 표본을 사용하지 않습니다.")
        error_a = paired.y_pred_a - paired.y_true_a
        error_b = paired.y_pred_b - paired.y_true_b
        paired["difference"] = error_b.abs() - error_a.abs()
        monthly = paired.groupby("month", sort=True).difference.mean()
        result = monthly_block_bootstrap(monthly, block_months=block_months, seed=seed)
        point = result["mean_error_difference_pp"]
        result["interpretation"] = (
            "tie"
            if abs(point) <= 1e-12
            else "negative_favors_b"
            if point < 0
            else "positive_favors_a"
        )
        output.append(
            {
                "model": model,
                "paired_rows": len(paired),
                "mae_pp": {"a": float(error_a.abs().mean()), "b": float(error_b.abs().mean())},
                "rmse_pp": {
                    "a": float((error_a**2).mean() ** 0.5),
                    "b": float((error_b**2).mean() ** 0.5),
                },
                **result,
            }
        )
    return {
        "group_a": group_a,
        "group_b": group_b,
        "loss": "absolute error percentage points",
        "difference": "b absolute error minus a absolute error for the same model",
        "month_cluster_rule": "average all districts within month before resampling",
        "models": output,
    }


def _write_scores(scored: pd.DataFrame, path: Path) -> None:
    private = scored.copy()
    private["gu_mentions"] = private.gu_mentions.map("|".join)
    private.to_csv(path, index=False)


def _score(args: argparse.Namespace) -> None:
    from importlib.metadata import version

    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    months = pd.period_range(args.start, args.end, freq="M").astype(str).tolist()
    if not months:
        raise ValueError("점수 집계 기간이 비어 있습니다.")
    started = time.perf_counter()
    articles = load_articles(args.files)
    loaded = time.perf_counter()
    scorer = load_pinned_scorer()
    print(f"기사 {len(articles)}건, 장치 {getattr(scorer, 'device', 'unknown')}", file=sys.stderr)
    scored = score_headlines(articles, scorer=scorer, batch_size=args.batch_size)
    inferred = time.perf_counter()
    index = aggregate_monthly(scored, months)
    args.output.mkdir(parents=True)
    _write_scores(scored, args.output / "headline_scores.csv")
    index.to_csv(args.output / "district_month_index.csv", index=False)
    in_range = scored.loc[scored.month.isin(months)]
    tone = index.news_tone.dropna()
    summary = {
        "measurement": MEASUREMENT,
        "notice": NOTICE,
        "limitations": LIMITATIONS,
        "validated_direction_measure": False,
        "model": {
            "id": MODEL_ID,
            "revision": MODEL_REVISION,
            "safetensors_sha256": SAFETENSORS_SHA256,
            "license": LICENSE_NOTE,
            "label_map": {str(key): value for key, value in sorted(scorer.id2label.items())},
            "weights_published": "2025-12-05 (after the 2022-01 test start)",
            "inference_only": True,
        },
        "runtime": {
            "batch_size": args.batch_size,
            "max_length": MAX_LENGTH,
            "pandas": version("pandas"),
            **getattr(scorer, "metadata", {}),
            "seconds": {
                "load_articles": round(loaded - started, 1),
                "inference": round(inferred - loaded, 1),
            },
        },
        "inputs": [{"name": path.name, "sha256": _sha256(path)} for path in args.files],
        "articles": {
            "normalized_after_dedupe": len(articles),
            "quality_by_file": articles.attrs.get("quality", []),
            "in_coverage_months": len(in_range),
            "manual_tone_rows_ignored": int(articles.manual_tone.notna().sum()),
            "model_label_counts": {
                k: int(v) for k, v in in_range.model_label.value_counts().items()
            },
            "polarity_mean": _finite(in_range.polarity.mean()),
            "polarity_std": _finite(in_range.polarity.std()),
        },
        "coverage": {"start": months[0], "end": months[-1], **index.attrs["summary"]},
        "tone_definition": (
            "mean of P(positive) - P(negative) over all titles mentioning the district when at "
            f"least {MIN_ARTICLES}, else the marked Seoul monthly mean over all titles"
        ),
        "count_definition": "district-title mentions only; never replaced by Seoul volume",
        "index_stats": {
            "news_tone_mean": _finite(tone.mean()),
            "news_tone_std": _finite(tone.std()),
            "news_tone_min": _finite(tone.min()),
            "news_tone_max": _finite(tone.max()),
        },
        "files": {
            "district_month_index.csv": {
                "public": True,
                "sha256": _sha256(args.output / "district_month_index.csv"),
            },
            "headline_scores.csv": {"public": False, "contains_original_text": False},
        },
        "created_at": datetime.now(UTC).isoformat(),
    }
    _save_new_json(args.output / "summary.json", summary)
    print(
        f"제목 {len(scored)}건 점수, 서울 대체 비율 {index.attrs['summary']['seoul_fallback_share']:.3f}, "
        f"추론 {inferred - loaded:.0f}초: {args.output}"
    )
    print(NOTICE)


def _import(args: argparse.Namespace) -> None:
    from housing_workbench.artifacts import load_bundle, validate_panel

    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    bundle = load_bundle(args.bundle)
    if bundle.manifest["is_demo"]:
        raise ValueError("실제 패널에만 뉴스 지수를 연결할 수 있습니다.")
    previous = bundle.manifest.get("news")
    if not isinstance(previous, dict) or not previous.get("inputs"):
        raise ValueError("기존 뉴스 집계(news.inputs)가 있는 패널이 필요합니다.")
    try:
        summary = json.loads(args.summary.read_text(encoding="utf-8"))
        expected = summary["files"]["district_month_index.csv"]["sha256"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise ValueError("뉴스 점수 summary.json 형식이 유효하지 않습니다.") from error
    if _sha256(args.index) != expected:
        raise ValueError("구·월 지수 파일 checksum이 summary와 다릅니다.")
    if summary.get("measurement") not in (MEASUREMENT, LLM_MEASUREMENT, SOPMI_MEASUREMENT):
        raise ValueError("뉴스 측정 이름이 사전 설정과 다릅니다.")
    supplied = {item["name"]: item["sha256"] for item in summary.get("inputs", [])}
    if supplied != {item["name"]: item["sha256"] for item in previous["inputs"]}:
        raise ValueError("점수에 사용한 뉴스 파일이 기존 패널의 뉴스 입력과 다릅니다.")
    index = pd.read_csv(args.index, dtype={"gu_code": str, "month": str})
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
    if not merged.news_count_panel[observed].eq(merged.news_count[observed]).all():
        raise ValueError("구 언급 기사 수가 기존 패널과 다릅니다. 같은 기사 집합인지 확인하세요.")
    result = panel.copy()
    for column in TONE_COLUMNS:
        if column in result:
            result[column] = merged[column].to_numpy()
    result = validate_panel(result[panel.columns])
    args.output.mkdir(parents=True)
    result.to_csv(args.output / "district_month.csv", index=False)
    coverage = summary.get("coverage", {})
    manifest = {
        key: value
        for key, value in bundle.manifest.items()
        if key not in {"experiment", "files_sha256", "analysis_runtime"}
    }
    lexicon_previous = {
        key: value
        for key, value in previous.items()
        if key not in {"inputs", "acquisition", "quality_by_file", "coverage_months"}
    }
    news = {
        **previous,
        "measurement": summary["measurement"],
        "tone_method": summary.get(
            "tone_method", "pinned local Korean finance-news sentiment model; every title scored"
        ),
        "direction_definition": summary.get("tone_definition"),
        "scored_articles": summary.get("articles", {}).get("in_coverage_months"),
        "scored_article_share": 1.0,
        "seoul_fallback_share": coverage.get("seoul_fallback_share"),
        "min_articles": coverage.get("min_articles", MIN_ARTICLES),
        "validated_direction_measure": False,
        "model": {
            key: summary.get("model", {}).get(key)
            for key in ("id", "revision", "safetensors_sha256", "license")
        },
        "device": summary.get("runtime", {}).get("device"),
        "index_sha256": expected,
        "summary_sha256": _sha256(args.summary),
        "limitations": summary.get("limitations", LIMITATIONS),
        "notice": summary.get("notice", NOTICE),
    }
    manifest.update(
        {
            "run_id": args.run_id,
            "parent_run_id": bundle.manifest["run_id"],
            "label": "실거래·금리·뉴스(모델 감성 지수) 집계 패널 (재학습 필요)",
            "created_at": datetime.now(UTC).isoformat(),
            "panel_sha256": _sha256(args.output / "district_month.csv"),
            "news": news,
            "news_lexicon_previous": lexicon_previous,
        }
    )
    _save_new_json(args.output / "manifest.json", manifest)
    load_bundle(args.output)
    print(f"뉴스 감성 지수 {len(result)}개 구·월 행 연결: {args.output}")
    print("기존 모델 결과는 복사하지 않았습니다. train 명령으로 같은 표본을 다시 비교하세요.")


def _sheets(args: argparse.Namespace) -> None:
    articles = load_articles(args.files)
    scores = pd.read_csv(args.news_scores, dtype={"article_id": str, "month": str})
    news = scores.merge(
        articles[["article_id", "title"]], on="article_id", how="left", validate="one_to_one"
    )
    if news.title.isna().any():
        raise ValueError("점수 파일의 기사 일부를 뉴스 파일에서 찾을 수 없습니다.")
    youtube = None
    if args.youtube_sample is not None:
        youtube = pd.read_csv(
            args.youtube_sample, dtype={"comment_id": str, "month": str}, keep_default_na=False
        )
    summary = blind_labeling_sheets(news, youtube, args.output, n=args.n, seed=args.seed)
    counts = ", ".join(
        f"{key} {value['items']}건" for key, value in summary.items() if key != "seed"
    )
    print(f"블라인드 라벨링 시트 작성({counts}): {args.output}")
    print("시트와 key.csv에는 원문이 있으므로 비공개 로컬 파일로만 보관하세요.")


def _agreement(args: argparse.Namespace) -> None:
    result = labeling_agreement(args.sheet_a, args.sheet_b, args.key)
    _save_new_json(args.output, result)
    kappa = result["annotator_agreement"]["cohen_kappa"]
    print(
        f"κ={kappa if kappa is None else round(kappa, 3)}, 판정 {result['adjudicated_items']}건: {args.output}"
    )


def _read_predictions(run: Path) -> tuple[pd.DataFrame, str]:
    path = run / "predictions.csv"
    digest = _sha256(path)
    try:
        hashes = json.loads((run / "manifest.json").read_text()).get("files_sha256", {})
    except (OSError, json.JSONDecodeError):
        hashes = {}
    if "predictions.csv" in hashes and hashes["predictions.csv"] != digest:
        raise ValueError(f"{run.name}의 predictions.csv checksum이 manifest와 다릅니다.")
    return pd.read_csv(path, dtype={"gu_code": str, "month": str}), digest


def _compare(args: argparse.Namespace) -> None:
    pred_a, sha_a = _read_predictions(args.a)
    pred_b, sha_b = _read_predictions(args.b)
    result = compare_runs(
        pred_a,
        pred_b,
        group_a=args.group_a,
        group_b=args.group_b,
        block_months=args.block_months,
        seed=args.seed,
    )
    result["runs"] = {
        "a": {"path": str(args.a), "predictions_sha256": sha_a},
        "b": {"path": str(args.b), "predictions_sha256": sha_b},
    }
    _save_new_json(args.output, result)
    print(f"{len(result['models'])}개 모델 비교: {args.output}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.news_sentiment")
    commands = parser.add_subparsers(dest="command", required=True)
    score = commands.add_parser("score")
    score.add_argument("--files", nargs="+", type=Path, required=True)
    score.add_argument("--start", required=True)
    score.add_argument("--end", required=True)
    score.add_argument("--output", type=Path, required=True)
    score.add_argument("--batch-size", type=int, default=128)
    imported = commands.add_parser("import")
    imported.add_argument("--bundle", type=Path, required=True)
    imported.add_argument("--index", type=Path, required=True)
    imported.add_argument("--summary", type=Path, required=True)
    imported.add_argument("--run-id", required=True)
    imported.add_argument("--output", type=Path, required=True)
    sheets = commands.add_parser("sheets")
    sheets.add_argument("--files", nargs="+", type=Path, required=True)
    sheets.add_argument("--news-scores", type=Path, required=True)
    sheets.add_argument("--youtube-sample", type=Path)
    sheets.add_argument("--output", type=Path, required=True)
    sheets.add_argument("--n", type=int, default=300)
    sheets.add_argument("--seed", type=int, default=SEED)
    agreement = commands.add_parser("agreement")
    agreement.add_argument("--sheet-a", type=Path, required=True)
    agreement.add_argument("--sheet-b", type=Path, required=True)
    agreement.add_argument("--key", type=Path, required=True)
    agreement.add_argument("--output", type=Path, required=True)
    compare = commands.add_parser("compare")
    compare.add_argument("--a", type=Path, required=True)
    compare.add_argument("--b", type=Path, required=True)
    compare.add_argument("--group-a", default="B1")
    compare.add_argument("--group-b", default="B1")
    compare.add_argument("--block-months", type=int, required=True)
    compare.add_argument("--seed", type=int, default=42)
    compare.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    handlers = {
        "score": _score,
        "import": _import,
        "sheets": _sheets,
        "agreement": _agreement,
        "compare": _compare,
    }
    try:
        handlers[args.command](args)
    except (ValueError, FileExistsError, FileNotFoundError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
