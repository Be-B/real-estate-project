"""YouTube 댓글의 고정 공개 감성 모델 추론과 월 집계. 학습·튜닝을 수행하지 않는다.

이 지수는 한국어로 학습되지 않은 다국어 일반 감성 모델을 교차 언어로 적용한
미검증 대리 지표이며 주택가격 낙관·비관의 검증된 측정이 아니다.
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

MODEL_ID = "lxyuan/distilbert-base-multilingual-cased-sentiments-student"
MODEL_REVISION = "2e33845d25b3ed0c8994ed53adb72566a1d39d79"
SAFETENSORS_SHA256 = "0ab095b69033944004bb7a6ffcbfc2d77a240dd0f71c27820aa73efa71f664fe"
LICENSE_NOTE = "Apache-2.0 (모델 카드 표기; 저장소에 별도 LICENSE 파일 없음)"
MEASUREMENT = "unvalidated_crosslingual_sentiment_proxy"
NOTICE = (
    "한국어가 학습 언어에 없는 다국어 일반 감성 모델을 교차 언어로 적용한 미검증 대리 지표입니다. "
    "주택가격 낙관·비관이나 검증된 감정 측정이 아닙니다."
)
MIN_COMMENTS = 5
LABELS = ("positive", "neutral", "negative")
_CORPUS_SOURCE = "housing_workbench.youtube_corpus.v1"
_COMMENT_COLUMNS = ["comment_id", "video_id", "published_at", "updated_at", "text"]


def _aware(value: str, name: str) -> datetime:
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name}의 시각 형식이 유효하지 않습니다.") from None
    if moment.tzinfo is None:
        raise ValueError(f"{name}의 시각에 시간대가 필요합니다.")
    return moment


def load_corpus_comments(corpus_dir: str | Path, *, now: datetime | None = None) -> pd.DataFrame:
    """Read collected top-level comments; refuse incomplete or expired corpora."""
    root = Path(corpus_dir)
    reference = now if now is not None else datetime.now(UTC)
    if reference.tzinfo is None:
        raise ValueError("now에는 시간대가 필요합니다.")
    try:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("YouTube 수집 manifest.json을 읽을 수 없습니다.") from error
    if manifest.get("complete") is not True:
        raise ValueError("YouTube 수집이 완료되지 않았습니다. 수집을 재개한 뒤 점수를 계산하세요.")
    if _aware(manifest.get("delete_or_refresh_by"), "manifest") <= reference:
        raise ValueError("YouTube 원문 보존 기한이 지났습니다. 다시 수집하거나 삭제하세요.")
    rows, files, statuses = [], 0, {"collected": 0, "unavailable": 0, "failed": 0}
    for path in sorted((root / "comments").glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError(f"댓글 파일을 읽을 수 없습니다: {path.name}") from error
        if payload.get("source") != _CORPUS_SOURCE:
            raise ValueError(f"수집기 형식이 아닌 댓글 파일입니다: {path.name}")
        if _aware(payload.get("delete_or_refresh_by"), path.name) <= reference:
            raise ValueError(f"보존 기한이 지난 댓글 파일이 있습니다: {path.name}")
        files += 1
        status = payload.get("status")
        if status not in statuses:
            raise ValueError(f"댓글 파일 상태가 유효하지 않습니다: {path.name}")
        statuses[status] += 1
        if status != "collected":
            continue
        if not isinstance(payload.get("rows"), list):
            raise ValueError(f"댓글 행 목록이 없습니다: {path.name}")
        for row in payload["rows"]:
            if not isinstance(row, dict) or not set(_COMMENT_COLUMNS) <= set(row):
                raise ValueError(f"댓글 행의 필수 필드가 없습니다: {path.name}")
            rows.append({column: row[column] for column in _COMMENT_COLUMNS})
    frame = pd.DataFrame(rows, columns=_COMMENT_COLUMNS)
    raw_rows = len(frame)
    frame = (
        frame.sort_values(["comment_id", "published_at"], kind="stable")
        .drop_duplicates("comment_id")
        .reset_index(drop=True)
    )
    frame["text"] = frame["text"].fillna("").astype(str)
    frame.attrs["load_summary"] = {
        "comment_files": files,
        "files_by_status": statuses,
        "raw_comment_rows": raw_rows,
        "duplicate_comment_rows_removed": raw_rows - len(frame),
        "unique_comments": len(frame),
    }
    return frame


class PinnedSentimentScorer:
    """Pinned checkpoint, loaded lazily so tests and the web app never import torch."""

    def __init__(self) -> None:
        import torch
        import transformers
        from huggingface_hub import hf_hub_download
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        weights = Path(hf_hub_download(MODEL_ID, "model.safetensors", revision=MODEL_REVISION))
        digest = hashlib.sha256(weights.read_bytes()).hexdigest()
        if digest != SAFETENSORS_SHA256:
            raise ValueError("감성 모델 safetensors checksum이 고정값과 다릅니다.")
        self.device = "mps" if torch.backends.mps.is_available() else "cpu"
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
            "max_length": 512,
        }

    def __call__(self, texts: list[str]) -> np.ndarray:
        encoded = self._tokenizer(
            texts, truncation=True, max_length=512, padding=True, return_tensors="pt"
        ).to(self.device)
        with self._torch.inference_mode():
            logits = self._model(**encoded).logits
        return self._torch.softmax(logits.float(), dim=-1).cpu().numpy()


def load_pinned_scorer() -> PinnedSentimentScorer:
    try:
        return PinnedSentimentScorer()
    except ImportError as error:
        raise ValueError(
            "감성 모델 환경이 없습니다. uv sync --extra sentiment를 실행하세요."
        ) from error


def _label_columns(id2label: dict) -> dict[int, str]:
    mapping = {int(key): str(value).lower() for key, value in id2label.items()}
    if sorted(mapping) != list(range(len(LABELS))) or set(mapping.values()) != set(LABELS):
        raise ValueError("감성 모델 라벨은 positive·neutral·negative 세 개여야 합니다.")
    return mapping


def score_comments(frame: pd.DataFrame, *, scorer=None, batch_size: int = 64) -> pd.DataFrame:
    """Add class probabilities in the model config's label order; polarity is P(pos)-P(neg)."""
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError("batch_size는 1 이상의 정수여야 합니다.")
    if "text" not in frame:
        raise ValueError("점수를 계산할 text 열이 없습니다.")
    scorer = scorer if scorer is not None else load_pinned_scorer()
    mapping = _label_columns(scorer.id2label)
    texts = frame["text"].fillna("").astype(str).tolist()
    batches = []
    for start in range(0, len(texts), batch_size):
        chunk = texts[start : start + batch_size]
        probabilities = np.asarray(scorer(chunk), dtype=float)
        if probabilities.shape != (len(chunk), len(LABELS)):
            raise ValueError("감성 모델 출력 크기가 입력 댓글 수와 다릅니다.")
        if (
            not np.isfinite(probabilities).all()
            or (probabilities < 0).any()
            or not np.allclose(probabilities.sum(axis=1), 1, atol=1e-4)
        ):
            raise ValueError("감성 모델 출력이 유효한 확률이 아닙니다.")
        batches.append(probabilities)
    matrix = np.vstack(batches) if batches else np.empty((0, len(LABELS)))
    scored = frame.copy()
    for index, label in mapping.items():
        scored[f"p_{label}"] = matrix[:, index]
    scored["polarity"] = scored.p_positive - scored.p_negative
    order = [mapping[index] for index in sorted(mapping)]
    scored["model_label"] = [order[i] for i in matrix.argmax(axis=1)] if len(matrix) else []
    return scored


def assign_months(frame: pd.DataFrame) -> pd.DataFrame:
    """Asia/Seoul calendar month; flag comments edited in a later month than posted."""
    result = frame.copy()
    try:
        published = pd.to_datetime(result["published_at"], utc=True, format="ISO8601")
        updated = pd.to_datetime(result["updated_at"], utc=True, format="ISO8601")
    except (KeyError, ValueError, TypeError) as error:
        raise ValueError("댓글 게시·수정 시각을 확인할 수 없습니다.") from error
    if published.isna().any():
        raise ValueError("게시 시각이 없는 댓글이 있습니다.")
    published_month = published.dt.tz_convert("Asia/Seoul").dt.strftime("%Y-%m")
    updated_month = updated.dt.tz_convert("Asia/Seoul").dt.strftime("%Y-%m")
    result["month"] = published_month
    result["edited_after_month"] = updated_month.notna() & updated_month.gt(published_month)
    return result


def monthly_index(
    scored: pd.DataFrame, months, *, min_comments: int = MIN_COMMENTS
) -> pd.DataFrame:
    """One row per requested month; yt_tone is withheld below the comment minimum."""
    calendar = [str(pd.Period(month, freq="M")) for month in months]
    if len(set(calendar)) != len(calendar):
        raise ValueError("월 목록에 중복이 있습니다.")
    placed = assign_months(scored)
    in_range = placed.month.isin(calendar)
    usable = placed.loc[in_range & ~placed.edited_after_month]
    grouped = usable.groupby("month").polarity
    counts = grouped.size().reindex(calendar, fill_value=0).astype(int)
    means = grouped.mean().reindex(calendar)
    available = counts.ge(min_comments)
    index = pd.DataFrame(
        {
            "month": calendar,
            "yt_tone": means.where(available).to_numpy(float),
            "yt_comment_count": counts.to_numpy(),
            "yt_available": available.astype(int).to_numpy(),
        }
    )
    index.attrs["summary"] = {
        "scored_comments": len(placed),
        "outside_requested_months": int((~in_range).sum()),
        "excluded_edited_after_month": int((in_range & placed.edited_after_month).sum()),
        "usable_comments": len(usable),
        "min_comments": min_comments,
        "months_total": len(calendar),
        "months_available": int(available.sum()),
        "available_months": [m for m, ok in zip(calendar, available, strict=True) if ok],
    }
    return index


def labeling_sample(scored: pd.DataFrame, n: int = 300, seed: int = 20261127) -> pd.DataFrame:
    """Private human-validation draft, stratified as evenly as possible by model label."""
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("표본 크기는 1 이상의 정수여야 합니다.")
    placed = assign_months(scored) if "edited_after_month" not in scored else scored
    pool = placed.loc[~placed.edited_after_month].sort_values("comment_id", kind="stable")
    groups = {label: rows for label, rows in pool.groupby("model_label", sort=True)}
    quotas = dict.fromkeys(groups, 0)
    remaining = min(n, len(pool))
    # Water-filling: an undersized label passes its unused quota to the others.
    while remaining:
        open_labels = [label for label in groups if quotas[label] < len(groups[label])]
        share, extra = divmod(remaining, len(open_labels))
        for position, label in enumerate(open_labels):
            room = len(groups[label]) - quotas[label]
            take = min(room, share + (1 if position < extra else 0))
            quotas[label] += take
            remaining -= take
    rng = np.random.default_rng(seed)
    parts = [
        rows.iloc[np.sort(rng.choice(len(rows), size=quotas[label], replace=False))]
        for label, rows in groups.items()
        if quotas[label]
    ]
    sample = pd.concat(parts) if parts else pool.iloc[:0]
    sample = sample.iloc[rng.permutation(len(sample))]
    output = sample[["comment_id", "month", "text", "model_label", "polarity"]].copy()
    output["human_label"] = ""
    return output.reset_index(drop=True)


def y1_vs_b1_differences(predictions: pd.DataFrame, *, block_months: int, seed: int) -> dict:
    """Same-model paired |error| difference Y1 minus B1; negative favors Y1."""
    from housing_workbench.diagnostics import monthly_block_bootstrap

    required = {"gu_code", "month", "model", "feature_group", "y_true", "y_pred"}
    if not required <= set(predictions):
        raise ValueError("Y1·B1 비교 예측 열이 부족합니다.")
    output = []
    for model, rows in predictions.groupby("model", sort=False):
        b1 = rows.loc[rows.feature_group.eq("B1")]
        y1 = rows.loc[rows.feature_group.eq("Y1")]
        if b1.empty or y1.empty:
            continue
        keys = ["gu_code", "month"]
        if b1.duplicated(keys).any() or y1.duplicated(keys).any():
            raise ValueError(f"{model}의 B1·Y1 구·월 키가 중복되었습니다.")
        paired = y1.merge(b1, on=keys, how="inner", suffixes=("_y1", "_b1"))
        if (
            len(paired) != len(y1)
            or len(paired) != len(b1)
            or not np.allclose(paired.y_true_y1, paired.y_true_b1)
        ):
            raise ValueError(f"{model}의 Y1과 B1이 같은 구·월·정답 표본을 사용하지 않습니다.")
        error_y1 = paired.y_pred_y1 - paired.y_true_y1
        error_b1 = paired.y_pred_b1 - paired.y_true_b1
        paired["difference"] = error_y1.abs() - error_b1.abs()
        monthly = paired.groupby("month", sort=True).difference.mean()
        result = monthly_block_bootstrap(monthly, block_months=block_months, seed=seed)
        point = result["mean_error_difference_pp"]
        result["interpretation"] = (
            "tie"
            if abs(point) <= 1e-12
            else "negative_favors_Y1"
            if point < 0
            else "positive_favors_B1"
        )
        output.append(
            {
                "model": model,
                "paired_rows": len(paired),
                "mae_pp": {"B1": float(error_b1.abs().mean()), "Y1": float(error_y1.abs().mean())},
                "rmse_pp": {
                    "B1": float((error_b1**2).mean() ** 0.5),
                    "Y1": float((error_y1**2).mean() ** 0.5),
                },
                **result,
            }
        )
    return {
        "loss": "absolute error percentage points",
        "difference": "Y1 absolute error minus B1 absolute error for the same model",
        "month_cluster_rule": "average all districts within month before resampling",
        "measurement": MEASUREMENT,
        "notice": NOTICE,
        "models": output,
    }
