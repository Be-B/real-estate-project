"""Study v2 §10 YouTube supplementary analysis Q4 (exploratory; fixed before any result).

    python -m housing_workbench.study_v2_youtube index               # Seoul monthly indexes
    python -m housing_workbench.study_v2_youtube real                # ridge fits
    python -m housing_workbench.study_v2_youtube placebo --jobs 8    # §9.2, 200 draws
    python -m housing_workbench.study_v2_youtube analyze             # tests, BH-FDR

Measurement: the saved §3 TF-IDF direction classifier (``direction-v1/model_private.joblib``,
not retrained) scores video titles and top-level comments as P(낙관) − P(비관). The title
index is the unweighted mean per publish month (Asia/Seoul) plus log(1 + video count); the
comment index uses the comment rules of ``youtube_sentiment`` (Asia/Seoul publish month,
comments edited in a later month excluded). A month without videos (comments) gets 0 and
a missing flag, never the previous value.

Models: ridge with gu fixed effects, α from logspace(-3, 6, 19), origins monthly from
2022-01, training rows from 2020-01 only, identical rows for every compared group.
Comparisons: Y4a Y+ − F+ (h=3, main), Y4b SY+ − S+ (h=3), Y4c Y+ − F+ (h=1); the
comment-index versions are secondary. Tests: moving-block bootstrap CI (block = h,
seed 42), one-sided DM-HLN, §9.2 strong AR(1) placebo on the Seoul series (200 draws),
BH-FDR 10% within Q4.

No LLM, no external API, no new collection. Titles, comments and IDs stay in git-ignored
``data/raw`` and ``data/processed``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_replication as rep
from housing_workbench import study_v2_robustness as rb

LABEL = "탐색적(§10 유튜브 보조 분석 Q4, 결과 계산 전 고정)"
PROTOCOL = "docs/study-v2-protocol.md §10"
CORPUS = Path("data/raw/youtube-study-v2")
CLASSIFIER = Path("data/processed/direction-v1/model_private.joblib")
CLASSIFIER_SUMMARY = Path("data/processed/direction-v1/summary.json")
INDEX_START, INDEX_END = "2020-01", "2026-10"
TRAIN_START = "2020-01"
ORIGIN_START = "2022-01"
ALPHAS = rep.ALPHAS_WIDE
PLACEBO_SEEDS = rep.PLACEBO_SEEDS
SOURCE = "housing_workbench.youtube_corpus.v1"

YT_TITLE = ["yt_title_tone", "yt_video_count_log", "yt_title_missing"]
YT_COMMENT = ["yt_comment_tone", "yt_comment_count_log", "yt_comment_missing"]
YT_DESC = ["yt_desc_tone", "yt_desc_count_log", "yt_desc_missing"]
GROUPS = {
    "F+": rb.GROUPS["F+"],
    "S+": rb.GROUPS["S+"],
    "Y+": [*rb.GROUPS["F+"], *YT_TITLE],
    "SY+": [*rb.GROUPS["S+"], *YT_TITLE],
    "Yc+": [*rb.GROUPS["F+"], *YT_COMMENT],
    "SYc+": [*rb.GROUPS["S+"], *YT_COMMENT],
    "Yd+": [*rb.GROUPS["F+"], *YT_DESC],
}
COMPARISONS = {
    "Y4a": {"b": "Y+", "a": "F+", "horizon": 3, "index": "title", "role": "main"},
    "Y4b": {"b": "SY+", "a": "S+", "horizon": 3, "index": "title", "role": "secondary"},
    "Y4c": {"b": "Y+", "a": "F+", "horizon": 1, "index": "title", "role": "secondary"},
    "Y4a_c": {"b": "Yc+", "a": "F+", "horizon": 3, "index": "comment", "role": "comment"},
    "Y4b_c": {"b": "SYc+", "a": "S+", "horizon": 3, "index": "comment", "role": "comment"},
    "Y4c_c": {"b": "Yc+", "a": "F+", "horizon": 1, "index": "comment", "role": "comment"},
    "Y4a_d": {"b": "Yd+", "a": "F+", "horizon": 3, "index": "description", "role": "§10.1"},
    "Y4c_d": {"b": "Yd+", "a": "F+", "horizon": 1, "index": "description", "role": "§10.1"},
}
NOT_RUN = {
    "Y4a_t": "자막 Y+_자막 − F+ (h=3): 실행하지 못함(수집 차단, 29/294)",
    "Y4c_t": "자막 Y+_자막 − F+ (h=1): 실행하지 못함(수집 차단, 29/294)",
}
DEVIATIONS = [
    "결측 표시 변수: §10의 '영상·댓글이 모두 없는 달'을 지수별로 적용했습니다. 제목 지수는 "
    "그 달 영상이 없으면, 댓글 지수는 그 달 사용 가능한 댓글이 없으면 점수 0과 결측 표시 1을 "
    "넣습니다. Y+·SY+(댓글은 Yc+·SYc+)에는 점수·log(1+개수)와 함께 이 결측 표시 변수도 "
    "넣었습니다(§10 측정 항목).",
    "댓글 최소 개수: youtube_sentiment의 MIN_COMMENTS=5(5개 미만이면 지수 보류) 규칙은 쓰지 "
    "않았습니다. §10이 결측을 '댓글이 없는 달'로 정했으므로 1개 이상이면 평균을 씁니다. 월 "
    "배정(Asia/Seoul 게시 월)과 게시 다음 달 이후 수정 댓글 제외 규칙은 그대로 따릅니다.",
    "영상 게시 월도 댓글과 같이 Asia/Seoul 기준으로 정했습니다(UTC 기준과 다른 영상이 있음).",
    "영상 목록은 수집기 규칙대로 검색 결과 중 manifest의 선택 채널 20개 영상(중복 제거)이며, "
    "댓글 파일의 영상 목록과 같음을 확인했습니다.",
    "학습 행: 2020-01 이후이면서 F+·S+와 유튜브 두 지수의 모든 특성이 있는 행만 씁니다. 같은 "
    "시차에서는 비교하는 모든 모델이 같은 행으로 학습·예측합니다(목표 유무만 h에 따라 다름).",
    "BH-FDR 10% 가족은 실행한 Q4 비교 여덟 개(제목 Y4a·Y4b·Y4c, 댓글 보조 세 개, §10.1 설명란 "
    "Y4a_d·Y4c_d)이고 DM-HLN 단측 p(t(T−1) 아래쪽 꼬리)를 씁니다.",
    "§10.1 설명란: 영상마다 설명란 전체를 한 텍스트로 §3 분류기에 넣었습니다(길이 제한·조각 "
    "나누기 없음, 길이 통계는 index 요약에 기록). 월 지수는 제목 지수와 같은 규칙(Asia/Seoul "
    "게시 월, 비어 있지 않은 설명란 영상의 단순 평균, log(1+영상 수), 없는 달은 0과 결측 "
    "표시)입니다. 294개 모두 비어 있지 않았습니다. §10.1 비교는 Q4 제목·댓글 결과 산출 후·열람 "
    "전 등록(7180272 정정)입니다.",
    "§10.1 자막: YouTube가 IP를 차단해 294개 중 29개(정렬한 ID 앞쪽 29개)만 받았으므로 자막 "
    "비교(Y4a·Y4c의 Y+_자막)는 실행하지 않았고 BH 가족에서 뺐습니다. 받은 29개 자막은 쓰지 "
    "않았습니다.",
    "강한 가짜 변수 검사: 추가한 유튜브 변수 세 개(점수, log(1+개수), 결측 표시) 각각에 비교의 "
    "모델링 행(2020-01 이후)에서 서울 단일 월 계열의 AR(1)(절편 포함 OLS, 혁신 분산 = "
    "잔차제곱합/(n−2))을 맞추고 같은 seed의 rng로 변수 순서대로 가짜 계열을 뽑아 모든 구에 같은 "
    "값을 넣었습니다. 결측 표시 변수도 연속값 가짜 계열로 바뀝니다. 작은 모델은 실제 예측을 "
    "그대로 씁니다(§9.2와 같음).",
    "부트스트랩·DM의 월 평균은 원점 2022-01 이후만 쓰므로 v2 compare의 2020–2021 하위 구간 "
    "값은 비어 있습니다.",
]
OUT = v2.OUT
TITLE_SCORES = OUT / "youtube_video_scores_private.csv"
COMMENT_SCORES = OUT / "youtube_comment_scores_private.csv"
INDEX = OUT / "youtube_monthly_index.csv"
INDEX_SUMMARY = OUT / "youtube_index_summary.json"
REAL = OUT / "youtube_predictions.csv"
PLACEBO = OUT / "youtube_placebo.csv"
AR1 = OUT / "youtube_ar1_private.json"
RESULTS = OUT / "youtube_results.json"


def months_between(start: str, end: str) -> list[str]:
    return pd.period_range(start, end, freq="M").astype(str).tolist()


# ---------------------------------------------------------------------------- corpus


def _aware(value, name: str) -> datetime:
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name}의 시각 형식이 유효하지 않습니다.") from None
    if moment.tzinfo is None:
        raise ValueError(f"{name}의 시각에 시간대가 필요합니다.")
    return moment


def load_videos(corpus_dir: Path, *, now: datetime | None = None) -> pd.DataFrame:
    """Videos of the manifest's selected channels (collector rule), deduplicated by ID."""
    root = Path(corpus_dir)
    reference = now if now is not None else datetime.now(UTC)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("complete") is not True:
        raise ValueError("YouTube 수집이 완료되지 않았습니다.")
    if _aware(manifest.get("delete_or_refresh_by"), "manifest") <= reference:
        raise ValueError("YouTube 원문 보존 기한이 지났습니다. 다시 수집하거나 삭제하세요.")
    selected = set(manifest["selected_channel_ids"])
    rows = []
    for path in sorted((root / "search").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("source") != SOURCE:
            raise ValueError(f"수집기 형식이 아닌 검색 파일입니다: {path.name}")
        if _aware(payload.get("delete_or_refresh_by"), path.name) <= reference:
            raise ValueError(f"보존 기한이 지난 검색 파일이 있습니다: {path.name}")
        for row in payload["rows"]:
            if row["channel_id"] in selected:
                rows.append({k: row[k] for k in ("video_id", "published_at", "title")})
    frame = pd.DataFrame(rows, columns=["video_id", "published_at", "title"])
    frame = frame.drop_duplicates("video_id").reset_index(drop=True)
    if len(frame) != manifest.get("videos"):
        raise ValueError("선택 채널 영상 수가 manifest와 다릅니다.")
    published = pd.to_datetime(frame.published_at, utc=True, format="ISO8601")
    frame["month"] = published.dt.tz_convert("Asia/Seoul").dt.strftime("%Y-%m")
    frame["title"] = frame.title.fillna("").astype(str)
    return frame


def load_classifier(path: Path = CLASSIFIER, summary: Path = CLASSIFIER_SUMMARY):
    """The saved §3 model, refused unless its sha256 matches the direction-v1 summary."""
    import joblib

    expected = json.loads(summary.read_text())["sha256"]["outputs"]["model_private.joblib"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected:
        raise ValueError("저장된 분류기의 sha256이 direction-v1 요약과 다릅니다.")
    bundle = joblib.load(path)
    return bundle["vectorizer"], bundle["model"], digest


def title_index(videos: pd.DataFrame, months: list[str]) -> pd.DataFrame:
    """Unweighted mean polarity per month, log(1 + count), missing flag; 0 when no video."""
    grouped = videos.loc[videos.month.isin(months)].groupby("month").polarity
    count = grouped.size().reindex(months, fill_value=0).astype(int)
    mean = grouped.mean().reindex(months)
    return pd.DataFrame(
        {
            "month": months,
            "yt_title_tone": mean.fillna(0.0).to_numpy(float),
            "yt_video_count": count.to_numpy(),
            "yt_video_count_log": np.log1p(count.to_numpy()),
            "yt_title_missing": count.eq(0).astype(int).to_numpy(),
        }
    )


def load_descriptions(corpus_dir: Path, video_ids, *, now: datetime | None = None) -> pd.DataFrame:
    """§10.1 description text per study video (``descriptions/<video_id>.json``)."""
    root = Path(corpus_dir) / "descriptions"
    reference = now if now is not None else datetime.now(UTC)
    rows = []
    for video_id in video_ids:
        path = root / f"{video_id}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("video_id") != video_id:
            raise ValueError(f"설명란 파일의 영상 ID가 다릅니다: {path.name}")
        if _aware(payload.get("delete_or_refresh_by"), path.name) <= reference:
            raise ValueError(f"보존 기한이 지난 설명란 파일이 있습니다: {path.name}")
        text = payload.get("description")
        rows.append({"video_id": video_id, "description": text if isinstance(text, str) else ""})
    return pd.DataFrame(rows, columns=["video_id", "description"])


def description_index(videos: pd.DataFrame, months: list[str]) -> pd.DataFrame:
    """Title-index rules over videos with a non-empty description (empty = no text)."""
    has_text = videos.description.fillna("").str.strip().ne("")
    index = title_index(videos.loc[has_text], months)
    return index.rename(
        columns={
            "yt_title_tone": "yt_desc_tone",
            "yt_video_count": "yt_desc_count",
            "yt_video_count_log": "yt_desc_count_log",
            "yt_title_missing": "yt_desc_missing",
        }
    )


def length_stats(texts: pd.Series) -> dict:
    lengths = texts.fillna("").str.len()
    return {
        "texts": int(len(lengths)),
        "empty": int(texts.fillna("").str.strip().eq("").sum()),
        "chars_mean": float(lengths.mean()),
        "chars_median": float(lengths.median()),
        "chars_p90": float(lengths.quantile(0.9)),
        "chars_max": int(lengths.max()),
        "over_1000_chars": int(lengths.gt(1000).sum()),
    }


def comment_index(scored: pd.DataFrame, months: list[str]) -> tuple[pd.DataFrame, dict]:
    """youtube_sentiment month/edit rules; a month with no usable comment gets 0 + flag."""
    from housing_workbench.youtube_sentiment import monthly_index

    index = monthly_index(scored, months, min_comments=1)
    out = pd.DataFrame(
        {
            "month": months,
            "yt_comment_tone": index.yt_tone.fillna(0.0).to_numpy(float),
            "yt_comment_count": index.yt_comment_count.to_numpy(int),
            "yt_comment_count_log": np.log1p(index.yt_comment_count.to_numpy(float)),
            "yt_comment_missing": (1 - index.yt_available).to_numpy(int),
        }
    )
    summary = {k: v for k, v in index.attrs["summary"].items() if k != "available_months"}
    return out, summary


def transcript_status(corpus_dir: Path) -> dict:
    """Counts only; transcripts are not used (collection blocked, §10.1)."""
    manifest = json.loads((Path(corpus_dir) / "content_manifest.json").read_text())
    block = manifest["transcripts"]
    return {
        "videos": manifest["videos"],
        "ok": block["ok"],
        "by_status": block["by_status"],
        "used": False,
        "reason": "수집 차단(29/294, 정렬한 ID 앞쪽만)으로 사용하지 않음",
    }


def coverage(index: pd.DataFrame, count: str, missing: str, start: str | None = None) -> dict:
    part = index if start is None else index.loc[index.month >= start]
    with_items = part.loc[part[missing].eq(0), count]
    return {
        "from": part.month.min(),
        "to": part.month.max(),
        "months": int(len(part)),
        "months_with_items": int(len(with_items)),
        "items": int(part[count].sum()),
        "per_month_mean": float(part[count].mean()),
        "per_month_median": float(part[count].median()),
        "per_covered_month_mean": float(with_items.mean()) if len(with_items) else None,
        "max_per_month": int(part[count].max()),
    }


def _stage_index(args) -> None:
    from housing_workbench.direction_classifier import score
    from housing_workbench.youtube_sentiment import assign_months, load_corpus_comments

    months = months_between(INDEX_START, INDEX_END)
    vectorizer, model, digest = load_classifier()
    videos = load_videos(CORPUS)
    videos["polarity"] = score(vectorizer, model, videos.title)
    comments = load_corpus_comments(CORPUS)
    comments["polarity"] = score(vectorizer, model, comments.text)
    descriptions = load_descriptions(CORPUS, videos.video_id)
    videos = videos.merge(descriptions, on="video_id", validate="one_to_one")
    videos["desc_polarity"] = score(vectorizer, model, videos.description)  # whole text
    titles = title_index(videos, months)
    remarks, comment_summary = comment_index(comments, months)
    described = description_index(
        videos.drop(columns="polarity").rename(columns={"desc_polarity": "polarity"}), months
    )
    index = titles.merge(remarks, on="month", validate="one_to_one").merge(
        described, on="month", validate="one_to_one"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    videos[["video_id", "month", "polarity", "desc_polarity"]].to_csv(TITLE_SCORES, index=False)
    placed = assign_months(comments)
    placed[["comment_id", "video_id", "month", "edited_after_month", "polarity"]].to_csv(
        COMMENT_SCORES, index=False
    )
    index.to_csv(INDEX, index=False)
    small = index.yt_comment_count.between(1, 4)
    summary = {
        "created_at": v2._now(),
        "label": LABEL,
        "protocol": PROTOCOL,
        "classifier_sha256": digest,
        "classifier": "direction-v1 TF-IDF(char_wb 2-4gram) + LR, 다시 학습하지 않음",
        "months": f"{INDEX_START}~{INDEX_END}",
        "videos": int(len(videos)),
        "videos_in_range": int(videos.month.isin(months).sum()),
        "comments_loaded": comments.attrs["load_summary"],
        "comment_month_rules": comment_summary,
        "comment_months_with_1_to_4": int(small.sum()),
        "title_coverage": coverage(index, "yt_video_count", "yt_title_missing"),
        "title_coverage_from_origins": coverage(
            index, "yt_video_count", "yt_title_missing", ORIGIN_START
        ),
        "comment_coverage": coverage(index, "yt_comment_count", "yt_comment_missing"),
        "comment_coverage_from_origins": coverage(
            index, "yt_comment_count", "yt_comment_missing", ORIGIN_START
        ),
        "description_lengths": length_stats(videos.description),
        "description_coverage": coverage(index, "yt_desc_count", "yt_desc_missing"),
        "description_coverage_from_origins": coverage(
            index, "yt_desc_count", "yt_desc_missing", ORIGIN_START
        ),
        "description_polarity_mean": float(videos.desc_polarity.mean()),
        "corr_title_description_video": float(
            videos[["polarity", "desc_polarity"]].corr().iloc[0, 1]
        ),
        "transcripts": transcript_status(CORPUS),
        "title_polarity_mean": float(videos.polarity.mean()),
        "comment_polarity_mean": float(comments.polarity.mean()),
        "corr_title_comment_tone_both_present": float(
            index.loc[
                index.yt_title_missing.eq(0) & index.yt_comment_missing.eq(0),
                ["yt_title_tone", "yt_comment_tone"],
            ]
            .corr()
            .iloc[0, 1]
        ),
    }
    v2._write_json(INDEX_SUMMARY, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------- table/fits


def build_table(base: pd.DataFrame, post: pd.DataFrame, index: pd.DataFrame) -> pd.DataFrame:
    """Gu-month rows with F+/S+ (§8 definitions) and both Seoul YouTube indexes.

    ``complete`` marks rows from 2020-01 where every feature of every Q4 group exists, so
    all compared models train and test on the same rows.
    """
    table = base.drop(columns="complete").merge(
        post[["gu_code", "month", "post_survey_ret"]],
        on=["gu_code", "month"],
        how="left",
        validate="one_to_one",
    )
    table = table.merge(index[["month", *YT_TITLE, *YT_COMMENT, *YT_DESC]], on="month", how="left")
    columns = sorted({c for features in GROUPS.values() for c in features})
    table["complete"] = table[columns].notna().all(axis=1) & table.month.ge(TRAIN_START)
    return table


def load_table() -> pd.DataFrame:
    base = v2._read(OUT / "model_table.csv")
    kb_weekly = pd.read_csv(v2.KB_WEEKLY, dtype={"gu_code": str})
    post = rb.post_survey_returns(kb_weekly, sorted(base.month.unique()))
    index = pd.read_csv(INDEX, dtype={"month": str})
    return v2.prepare(build_table(base, post, index))


def fits() -> list[tuple[str, int]]:
    """Unique (group, horizon) pairs the comparisons need."""
    seen = []
    for spec in COMPARISONS.values():
        for group in (spec["a"], spec["b"]):
            if (group, spec["horizon"]) not in seen:
                seen.append((group, spec["horizon"]))
    return seen


def real_predictions(table: pd.DataFrame, group: str, horizon: int, groups=GROUPS) -> pd.DataFrame:
    X, y, g, t, usable = rep._arrays(table, groups[group], horizon)
    origin_list = rep.origins(table, horizon, ORIGIN_START, None)
    rows, predicted, alpha = rep.expanding_ridge(X, y, g, t, usable, origin_list, horizon, ALPHAS)
    out = table.iloc[rows][["gu_code", "gu", "month"]].reset_index(drop=True)
    out["y_true"] = y[rows]
    out["y_pred"] = predicted
    out["alpha"] = alpha
    out["model"], out["feature_group"], out["horizon"] = "ridge", group, horizon
    return out


def added(spec: dict, groups=GROUPS) -> list[str]:
    small = groups[spec["a"]]
    return [c for c in groups[spec["b"]] if c not in small]


def seoul_layout(table: pd.DataFrame, columns: list[str], usable: np.ndarray) -> list[dict]:
    """AR(1) per added column on its single Seoul monthly series over the modelling rows."""
    layout = []
    rows_used = table.loc[usable]
    t = table.t.to_numpy()
    index = np.flatnonzero(usable)
    for column in columns:
        series = rows_used.groupby("t")[column].agg(["first", "nunique"])
        if (series["nunique"] > 1).any():
            raise ValueError(f"{column}: 서울 값이 한 달에 여럿입니다.")
        params = rep.fit_ar1(series["first"].to_numpy(), series.index.to_numpy())
        layout.append(
            {
                "column": column,
                "series": "서울",
                "params": params,
                "rows": index,
                "offset": t[index] - params["first_month"],
            }
        )
    return layout


def run_placebo(
    table, spec, seeds, jobs, log=None, groups=GROUPS
) -> tuple[list[float], list[dict]]:
    from joblib import Parallel, delayed

    horizon = spec["horizon"]
    big, small = groups[spec["b"]], groups[spec["a"]]
    X, y, g, t, usable = rep._arrays(table, big, horizon)
    Xa, *_ = rep._arrays(table, small, horizon)
    origin_list = rep.origins(table, horizon, ORIGIN_START, None)
    ref_rows, ref_pred, _ = rep.expanding_ridge(Xa, y, g, t, usable, origin_list, horizon, ALPHAS)
    columns = added(spec, groups)
    slots = {c: big.index(c) for c in columns}
    layout = seoul_layout(table, columns, usable)
    diffs = []
    batch = max(jobs * 4, 1)
    for start in range(0, len(seeds), batch):
        chunk = seeds[start : start + batch]
        diffs += Parallel(n_jobs=jobs)(
            delayed(rep.placebo_draw)(
                seed, X, y, g, t, usable, origin_list, horizon, ALPHAS, slots, layout,
                (ref_rows, ref_pred),
            )
            for seed in chunk
        )  # fmt: skip
        if log:
            log(f"{len(diffs)}/{len(seeds)} draws")
    return diffs, [{"column": i["column"], "series": i["series"], **i["params"]} for i in layout]


# ---------------------------------------------------------------------------- tests


def analyze(
    predictions: pd.DataFrame,
    placebo: pd.DataFrame,
    ar: dict,
    comparisons=COMPARISONS,
    groups=GROUPS,
) -> dict:
    from housing_workbench.signal_search import benjamini_hochberg

    rows = {}
    for name, spec in comparisons.items():
        result = v2.compare(predictions, "ridge", spec["b"], spec["a"], spec["horizon"])
        result["name"], result["index"], result["role"] = name, spec["index"], spec["role"]
        result["added"] = added(spec, groups)
        result["dm_one_sided_p"] = rep.one_sided_dm_p(result["dm_absolute"])
        draws = placebo.loc[placebo.comparison.eq(name)]
        if len(draws):
            strong = v2.placebo_p(result["diff_b_minus_a"], draws.sort_values("seed")["diff"])
            strong["draws"] = strong.pop("shuffles")
            strong["placebo_median"] = float(np.median(strong["placebo_diffs"]))
            strong["placebo_q05"] = float(np.quantile(strong["placebo_diffs"], 0.05))
            strong["ar1_phi"] = [{"column": p["column"], "phi": p["phi"]} for p in ar.get(name, [])]
            result["strong_placebo"] = strong
        rows[name] = result
    tested = [n for n, r in rows.items() if r["dm_one_sided_p"] is not None]
    q = benjamini_hochberg([rows[n]["dm_one_sided_p"] for n in tested]) if tested else []
    for name in rows:
        rows[name]["bh_q"], rows[name]["significant_fdr_10pct"] = None, None
    for name, value in zip(tested, q, strict=True):
        rows[name]["bh_q"] = float(value)
        rows[name]["significant_fdr_10pct"] = bool(value < 0.10)
    alphas = []
    for (group, horizon), part in predictions.groupby(["feature_group", "horizon"]):
        per_origin = part.drop_duplicates("month").alpha
        alphas.append(
            {
                "group": group,
                "horizon": int(horizon),
                "origins": int(len(per_origin)),
                "median": float(per_origin.median()),
                "share_at_upper_bound": float(np.isclose(per_origin, ALPHAS[-1]).mean()),
                "share_at_lower_bound": float(np.isclose(per_origin, ALPHAS[0]).mean()),
            }
        )
    return {"comparisons": rows, "bh_family": tested, "alphas": alphas}


# ---------------------------------------------------------------------------- stages


def _logger(name: str):
    rep.LOGS.mkdir(parents=True, exist_ok=True)
    path = rep.LOGS / f"youtube_{name}.log"

    def log(message: str) -> None:
        line = f"{v2._now()} {message}"
        with path.open("a") as handle:
            handle.write(line + "\n")
        print(line, flush=True)

    return log


def _stage_real(args) -> None:
    log = _logger("real")
    table = load_table()
    parts = []
    for group, horizon in fits():
        parts.append(real_predictions(table, group, horizon))
        log(f"{group} h={horizon} fitted")
    pd.concat(parts, ignore_index=True).to_csv(REAL, index=False)
    log(f"wrote {REAL}")


def _stage_placebo(args) -> None:
    log = _logger("placebo")
    table = load_table()
    seeds = PLACEBO_SEEDS[: args.draws]
    rows, ar = [], {}
    for name, spec in COMPARISONS.items():
        started = time.time()
        log(f"{name}: start ({len(seeds)} draws, jobs={args.jobs})")
        diffs, params = run_placebo(
            table, spec, seeds, args.jobs, log=lambda m, n=name: log(f"{n}: {m}")
        )
        rows += [
            {"comparison": name, "seed": s, "diff": d} for s, d in zip(seeds, diffs, strict=True)
        ]
        ar[name] = params
        log(f"{name}: done in {time.time() - started:.0f}s")
    pd.DataFrame(rows).to_csv(PLACEBO, index=False)
    v2._write_json(AR1, ar)
    log(f"wrote {PLACEBO}")


def _stage_analyze(args) -> None:
    predictions = pd.read_csv(REAL, dtype={"gu_code": str, "month": str})
    placebo = (
        pd.read_csv(PLACEBO)
        if PLACEBO.exists()
        else pd.DataFrame(columns=["comparison", "seed", "diff"])
    )
    ar = json.loads(AR1.read_text()) if AR1.exists() else {}
    results = analyze(predictions, placebo, ar)
    table = load_table()
    used = table.loc[table.complete]
    payload = {
        "created_at": v2._now(),
        "label": LABEL,
        "protocol": PROTOCOL,
        "alphas": "logspace(-3,6,19)",
        "placebo_seeds": [PLACEBO_SEEDS[0], PLACEBO_SEEDS[-1]],
        "block_seed": v2.SEED,
        "sample": {
            "train_from": used.month.min(),
            "rows_to": used.month.max(),
            "rows": int(len(used)),
            "origins_from": ORIGIN_START,
        },
        "groups": GROUPS,
        "index": json.loads(INDEX_SUMMARY.read_text()),
        "deviations": DEVIATIONS,
        "not_run": NOT_RUN,
        **results,
    }
    v2._write_json(RESULTS, payload)
    for name, row in results["comparisons"].items():
        strong = row.get("strong_placebo", {})
        print(
            name, row["b"], "-", row["a"], f"h={row['horizon']}",
            round(row["diff_b_minus_a"], 4), row["ci_95"], row["dm_one_sided_p"],
            strong.get("empirical_p"), row["bh_q"],
        )  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_youtube")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("index")
    sub.add_parser("real")
    p = sub.add_parser("placebo")
    p.add_argument("--jobs", type=int, default=8)
    p.add_argument("--draws", type=int, default=len(PLACEBO_SEEDS))
    sub.add_parser("analyze")
    args = parser.parse_args(argv)
    stages = {
        "index": _stage_index,
        "real": _stage_real,
        "placebo": _stage_placebo,
        "analyze": _stage_analyze,
    }
    try:
        stages[args.command](args)
    except (ValueError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
