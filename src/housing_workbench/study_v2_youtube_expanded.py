"""Study v2 §10.2 expanded YouTube sample (exploratory; registered before collection).

    python -m housing_workbench.study_v2_youtube_expanded index
    python -m housing_workbench.study_v2_youtube_expanded real
    python -m housing_workbench.study_v2_youtube_expanded placebo --jobs 8
    python -m housing_workbench.study_v2_youtube_expanded analyze

Corpus: ``data/raw/youtube-study-v3`` from ``youtube_expand`` (monthly date-ordered
search "부동산 전망", ≤ 2 pages per Asia/Seoul month, news publishers excluded, no channel
cap, IDs deduplicated across months; descriptions from videos.list). Runs only on a
complete collection (all 82 months and every videos.list batch).

Measurement and models are §10's (``study_v2_youtube``): the saved §3 TF-IDF classifier
(sha256-checked, not retrained) scores titles and whole descriptions; the Seoul monthly
index is the unweighted mean polarity per Asia/Seoul publish month, log(1 + count) and a
missing flag with 0. Ridge with gu FE, α logspace(-3, 6, 19), origins from 2022-01,
training rows from 2020-01, and the same rows as §10 Q4 for every compared model.
Comparisons Y4a_x/Y4c_x (titles, h=3/1), Y4a_xd/Y4c_xd (descriptions, h=3/1); block CI
(block = h, seed 42), one-sided DM-HLN, AR(1) strong placebo (200 draws), BH-FDR 10%
over these four only.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_robustness as rb
from housing_workbench import study_v2_youtube as yt
from housing_workbench import youtube_expand as ye

LABEL = "탐색적(§10.2 유튜브 표본 확대, 확대 표본 결과 계산 전 고정)"
PROTOCOL = "docs/study-v2-protocol.md §10.2"
CORPUS = ye.DEFAULT_DIR
YX_TITLE = ["ytx_title_tone", "ytx_video_count_log", "ytx_title_missing"]
YX_DESC = ["ytx_desc_tone", "ytx_desc_count_log", "ytx_desc_missing"]
GROUPS = {
    "F+": rb.GROUPS["F+"],
    "Yx+": [*rb.GROUPS["F+"], *YX_TITLE],
    "Yxd+": [*rb.GROUPS["F+"], *YX_DESC],
}
COMPARISONS = {
    "Y4a_x": {"b": "Yx+", "a": "F+", "horizon": 3, "index": "title_expanded", "role": "§10.2"},
    "Y4c_x": {"b": "Yx+", "a": "F+", "horizon": 1, "index": "title_expanded", "role": "§10.2"},
    "Y4a_xd": {"b": "Yxd+", "a": "F+", "horizon": 3, "index": "desc_expanded", "role": "§10.2"},
    "Y4c_xd": {"b": "Yxd+", "a": "F+", "horizon": 1, "index": "desc_expanded", "role": "§10.2"},
}
DEVIATIONS = [
    "제목 점수는 §10과 같게 search.list 응답의 제목(snippet.title)에 매겼습니다. 게시 월은 "
    "videos.list의 publishedAt(없으면 검색 응답 값)을 Asia/Seoul로 바꿔 정했습니다.",
    "설명란은 영상마다 전체를 한 텍스트로 분류기에 넣었습니다(§10.1과 같음). videos.list가 "
    "돌려주지 않은 영상(삭제·비공개)과 빈 설명란은 설명란 지수에서 빠집니다(개수는 index "
    "요약에 기록).",
    "학습 행: §10 Q4와 같은 행(2020-01 이후이면서 F+·S+와 §10 유튜브 지수의 모든 특성이 있는 "
    "행)에 확대 지수 특성이 모두 있는 조건을 더했습니다. 확대 지수는 모든 달에 값이 있으므로 "
    "행은 §10과 같습니다.",
    "강한 가짜 변수 검사와 BH-FDR은 §10의 study_v2_youtube 코드를 그대로 썼습니다(추가 변수 세 "
    "개 각각 서울 단일 월 계열 AR(1), 200번; BH 가족은 이 네 비교).",
    "게시일순 검색은 월마다 최신 100개까지만 받으므로 영상이 많은 달은 월말 쪽 영상만 "
    "들어갑니다(counts_per_month의 more_available 참고).",
    "부트스트랩·DM의 월 평균은 원점 2022-01 이후만 씁니다.",
]
OUT = v2.OUT
SCORES = OUT / "youtube_x_video_scores_private.csv"
INDEX = OUT / "youtube_x_monthly_index.csv"
INDEX_SUMMARY = OUT / "youtube_x_index_summary.json"
REAL = OUT / "youtube_x_predictions.csv"
PLACEBO = OUT / "youtube_x_placebo.csv"
AR1 = OUT / "youtube_x_ar1_private.json"
RESULTS = OUT / "youtube_x_results.json"


def load_videos(corpus_dir: Path = CORPUS, *, now: datetime | None = None) -> pd.DataFrame:
    """Selected videos (exclusion + dedupe) with title, Seoul month and description."""
    root = Path(corpus_dir)
    reference = now if now is not None else datetime.now(UTC)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("complete") is not True:
        raise ValueError("확대 유튜브 수집이 완료되지 않았습니다(82개월·videos.list 전체).")
    for path in [root / "manifest.json", *sorted(root.glob("*/*.json"))]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if yt._aware(payload.get("delete_or_refresh_by"), path.name) <= reference:
            raise ValueError(f"보존 기한이 지난 파일이 있습니다: {path.name}")
    month_list = ye.months(manifest["months"]["start"], manifest["months"]["end"])
    selected = ye.select_videos(root, month_list)["videos"]
    if len(selected) != manifest["videos"]:
        raise ValueError("선택 영상 수가 manifest와 다릅니다.")
    details = ye.load_details(root)
    rows = []
    for row in selected:
        detail = details.get(row["video_id"], {})
        published = detail.get("published_at") or row["published_at"]
        description = detail.get("description")
        rows.append(
            {
                "video_id": row["video_id"],
                "published_at": published,
                "title": row["title"] or "",
                "description": description if isinstance(description, str) else "",
                "has_details": bool(detail),
            }
        )
    frame = pd.DataFrame(rows, columns=["video_id", "published_at", "title", "description",
                                        "has_details"])  # fmt: skip
    stamp = pd.to_datetime(frame.published_at, utc=True, format="ISO8601")
    frame["month"] = stamp.dt.tz_convert("Asia/Seoul").dt.strftime("%Y-%m")
    return frame


def build_index(videos: pd.DataFrame, months: list[str]) -> pd.DataFrame:
    """§10 title rules for titles and non-empty descriptions, renamed to ``ytx_*``."""
    titles = yt.title_index(videos, months).rename(
        columns={
            "yt_title_tone": "ytx_title_tone",
            "yt_video_count": "ytx_video_count",
            "yt_video_count_log": "ytx_video_count_log",
            "yt_title_missing": "ytx_title_missing",
        }
    )
    described = yt.description_index(
        videos.drop(columns="polarity").rename(columns={"desc_polarity": "polarity"}), months
    ).rename(columns=lambda c: c.replace("yt_desc", "ytx_desc"))
    return titles.merge(described, on="month", validate="one_to_one")


def distribution(index: pd.DataFrame, count: str, start: str | None = None) -> dict:
    part = index if start is None else index.loc[index.month >= start]
    values = part[count].to_numpy(float)
    return {
        "from": part.month.min(),
        "to": part.month.max(),
        "months": int(len(part)),
        "videos": int(values.sum()),
        "zero_months": int((values == 0).sum()),
        "min": int(values.min()),
        "p25": float(np.quantile(values, 0.25)),
        "median": float(np.median(values)),
        "mean": float(values.mean()),
        "p75": float(np.quantile(values, 0.75)),
        "max": int(values.max()),
    }


def _stage_index(args) -> None:
    from housing_workbench.direction_classifier import score

    months = yt.months_between(yt.INDEX_START, yt.INDEX_END)
    vectorizer, model, digest = yt.load_classifier()
    videos = load_videos(CORPUS)
    videos["polarity"] = score(vectorizer, model, videos.title)
    videos["desc_polarity"] = score(vectorizer, model, videos.description)
    index = build_index(videos, months)
    manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    videos[["video_id", "month", "polarity", "desc_polarity"]].to_csv(SCORES, index=False)
    index.to_csv(INDEX, index=False)
    summary = {
        "created_at": v2._now(),
        "label": LABEL,
        "protocol": PROTOCOL,
        "classifier_sha256": digest,
        "classifier": "direction-v1 TF-IDF(char_wb 2-4gram) + LR, 다시 학습하지 않음",
        "months": f"{yt.INDEX_START}~{yt.INDEX_END}",
        "collection": {
            "query": manifest["query"],
            "order": manifest["order"],
            "months": manifest["months"]["count"],
            "pages_fetched": manifest["pages"]["fetched"],
            "months_more_available": sum(
                m["more_available"] for m in manifest["counts_per_month"].values()
            ),
            "excluded_channels": manifest["excluded_channels"],
            "excluded_videos": manifest["excluded_videos"],
            "videos_selected": manifest["videos"],
            "details_missing": manifest["details"]["missing"],
            "collected_at": manifest["collected_at"],
            "method": manifest["method"],
        },
        "videos": int(len(videos)),
        "videos_in_range": int(videos.month.isin(months).sum()),
        "per_month_counts": dict(
            zip(index.month, index.ytx_video_count.astype(int).tolist(), strict=True)
        ),
        "count_distribution": distribution(index, "ytx_video_count"),
        "count_distribution_from_origins": distribution(index, "ytx_video_count", "2022-01"),
        "title_coverage": yt.coverage(index, "ytx_video_count", "ytx_title_missing"),
        "title_coverage_from_origins": yt.coverage(
            index, "ytx_video_count", "ytx_title_missing", yt.ORIGIN_START
        ),
        "description_lengths": yt.length_stats(videos.description),
        "description_coverage": yt.coverage(index, "ytx_desc_count", "ytx_desc_missing"),
        "description_coverage_from_origins": yt.coverage(
            index, "ytx_desc_count", "ytx_desc_missing", yt.ORIGIN_START
        ),
        "title_polarity_mean": float(videos.polarity.mean()),
        "description_polarity_mean": float(videos.desc_polarity.mean()),
        "corr_title_description_video": float(
            videos[["polarity", "desc_polarity"]].corr().iloc[0, 1]
        ),
    }
    v2._write_json(INDEX_SUMMARY, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def build_table(q4_table: pd.DataFrame, index: pd.DataFrame) -> pd.DataFrame:
    """§10 Q4 table and rows, plus the expanded index; ``complete`` also needs ytx_*."""
    table = q4_table.merge(index[["month", *YX_TITLE, *YX_DESC]], on="month", how="left")
    table["complete"] = table.complete & table[[*YX_TITLE, *YX_DESC]].notna().all(axis=1)
    return table


def load_table() -> pd.DataFrame:
    base = v2._read(OUT / "model_table.csv")
    kb_weekly = pd.read_csv(v2.KB_WEEKLY, dtype={"gu_code": str})
    post = rb.post_survey_returns(kb_weekly, sorted(base.month.unique()))
    q4_index = pd.read_csv(yt.INDEX, dtype={"month": str})
    index = pd.read_csv(INDEX, dtype={"month": str})
    return v2.prepare(build_table(yt.build_table(base, post, q4_index), index))


def fits() -> list[tuple[str, int]]:
    seen = []
    for spec in COMPARISONS.values():
        for group in (spec["a"], spec["b"]):
            if (group, spec["horizon"]) not in seen:
                seen.append((group, spec["horizon"]))
    return seen


def _stage_real(args) -> None:
    log = yt._logger("x_real")
    table = load_table()
    parts = []
    for group, horizon in fits():
        parts.append(yt.real_predictions(table, group, horizon, GROUPS))
        log(f"{group} h={horizon} fitted")
    pd.concat(parts, ignore_index=True).to_csv(REAL, index=False)
    log(f"wrote {REAL}")


def _stage_placebo(args) -> None:
    log = yt._logger("x_placebo")
    table = load_table()
    seeds = yt.PLACEBO_SEEDS[: args.draws]
    rows, ar = [], {}
    for name, spec in COMPARISONS.items():
        started = time.time()
        log(f"{name}: start ({len(seeds)} draws, jobs={args.jobs})")
        diffs, params = yt.run_placebo(
            table, spec, seeds, args.jobs, log=lambda m, n=name: log(f"{n}: {m}"), groups=GROUPS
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
    placebo = pd.read_csv(PLACEBO)
    ar = json.loads(AR1.read_text())
    results = yt.analyze(predictions, placebo, ar, COMPARISONS, GROUPS)
    table = load_table()
    used = table.loc[table.complete]
    payload = {
        "created_at": v2._now(),
        "label": LABEL,
        "protocol": PROTOCOL,
        "alphas": "logspace(-3,6,19)",
        "placebo_seeds": [yt.PLACEBO_SEEDS[0], yt.PLACEBO_SEEDS[-1]],
        "block_seed": v2.SEED,
        "sample": {
            "train_from": used.month.min(),
            "rows_to": used.month.max(),
            "rows": int(len(used)),
            "origins_from": yt.ORIGIN_START,
        },
        "groups": GROUPS,
        "index": json.loads(INDEX_SUMMARY.read_text()),
        "deviations": DEVIATIONS,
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
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_youtube_expanded")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("index")
    sub.add_parser("real")
    p = sub.add_parser("placebo")
    p.add_argument("--jobs", type=int, default=8)
    p.add_argument("--draws", type=int, default=len(yt.PLACEBO_SEEDS))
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
