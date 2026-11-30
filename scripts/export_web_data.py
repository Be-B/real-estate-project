"""Export the reviewed public bundle as compact JSON for the React workbench (web/).

Usage::

    uv run python scripts/export_web_data.py                  # public_artifacts/current
    uv run python scripts/export_web_data.py --bundle DIR --out web/public/data

Only already-public aggregates leave this script: the district x month panel, model
metrics and evaluation predictions, research diagnostics, the news acquisition summary
and (optionally) YouTube collection *counts*. Article titles/bodies, comment text,
comment or channel IDs, author fields and credentials are never written; every payload
also passes through ``public_metadata`` (credential redaction) and a key denylist.

Optional YouTube auxiliary hook
-------------------------------
If the bundle manifest has a ``youtube_aux`` object, or the bundle directory contains
``youtube_aux.json``, it is passed through as ``bundle.json["youtube_aux"]`` (manifest
wins when both exist). Otherwise the key is omitted and the web UI shows a pending
placeholder. The web UI reads the ``youtube_aux.v1`` shape written by
``scripts/package_youtube_aux.py``::

    {
      "schema": "youtube_aux.v1",
      "measurement": str, "validated_housing_optimism": bool, "notice": str,
      "model": {"id", "revision", "license", "korean_in_training_languages"},
      "corpus": {"source_period": {"start", "end"},
                 "files_by_status": {"collected", "unavailable", "failed"},
                 "unique_comments": int, "collected_at": str},
      "coverage": {"usable_comments", "min_comments", "months_total", "months_available", ...},
      "human_validation": {"sample_rows": int, "labeled": bool},
      "monthly_index": [{"month": "YYYY-MM", "yt_tone": float | null,
                         "yt_comment_count": int, "yt_available": 0 | 1}],
      "experiments": [{"horizon_months": 6 | 12, "train_months", "test_months",
                       "youtube_coverage": {...},
                       "metrics": [{"model", "feature_group", "mae_pp", "rmse_pp", "n_test",
                                    "test_start", "test_end", ...}],
                       "comparison": {"difference": str, "models": [
                           {"model", "mae_pp": {"B1", "Y1"}, "mean_error_difference_pp",
                            "effective_nonoverlap_blocks", "ci_95": [lo, hi] | null,
                            "status": "computed" | "insufficient_blocks", "note"}]}}]
    }

Optional exploratory horizon reanalysis
---------------------------------------
``horizons.json`` (``horizons.v1``, written by ``scripts/package_horizons.py``) is passed
through as ``bundle.json["horizons"]`` the same way: ``{"schema", "status": "exploratory",
"notice", "horizons": [{"horizon_months", "train_end", "test_start", "test_end",
"test_months", "metrics": [...], "vs_mean_baseline": [comparison...],
"news_vs_b0": [comparison...], "rq1": {...}}]}``. See ``OPTIONAL_BLOCKS``.

``news_classifier.json`` (``news_classifier.v1``, ``scripts/package_news_classifier.py``) is
passed through as ``bundle.json["news_classifier"]``: model id/revision/license, article
label counts, ``seoul_monthly`` tone, ``seoul_fallback_share``, ``human_validation`` and per
horizon ``news_mae`` / ``classifier_vs_b0`` / ``classifier_vs_lexicon`` /
``classifier_vs_mean_baseline`` / ``rq1``. Titles are never part of it.

Add new aggregate-only keys freely; text/identity keys (see ``FORBIDDEN_KEYS``) are
always stripped before writing.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from housing_workbench.artifacts import Bundle, load_bundle  # noqa: E402
from housing_workbench.districts import DISTRICTS  # noqa: E402
from housing_workbench.metadata import public_metadata  # noqa: E402

SCHEMA_VERSION = 1
DEFAULT_BUNDLE = ROOT / "public_artifacts/current"
DEFAULT_OUT = ROOT / "web/public/data"
DEFAULT_GEOJSON = ROOT / "assets/seoul_gu.geojson"
DEFAULT_GEO_SOURCE = ROOT / "assets/seoul_gu.source.json"
# Counts-only collection status. v2 is the corpus used by the auxiliary analysis.
YOUTUBE_MANIFEST_CANDIDATES = (
    ROOT / "data/raw/youtube-study-v2/manifest.json",
    ROOT / "data/raw/youtube-study/manifest.json",
)
DEFAULT_YOUTUBE_MANIFEST = next(
    (path for path in YOUTUBE_MANIFEST_CANDIDATES if path.exists()), YOUTUBE_MANIFEST_CANDIDATES[0]
)

# Keys that could carry raw text or identities. Removed recursively from every payload.
FORBIDDEN_KEYS = frozenset(
    {
        "title",
        "titles",
        "body",
        "content",
        "text",
        "comment",
        "comment_text",
        "comment_id",
        "comment_ids",
        "comments_text",
        "author",
        "author_name",
        "author_channel_id",
        "author_display_name",
        "channel_id",
        "channel_ids",
        "selected_channel_ids",
        "video_id",
        "video_ids",
        "api_key",
    }
)
PANEL_LABELS = {
    "price_per_m2": ("면적당 매매가격", "만원/㎡"),
    "jeonse_per_m2": ("면적당 전세가격", "만원/㎡"),
    "jeonse_ratio": ("전세가율", "0..1"),
    "base_rate": ("기준금리", "%"),
    "trade_cnt": ("매매 거래 건수", "건"),
    "jeonse_cnt": ("전세 거래 건수", "건"),
    "bldg_age": ("거래 아파트 평균 건축 연수", "년"),
    "ret_6m": ("직전 6개월 변동률", "%"),
    "ret_12m": ("직전 12개월 변동률", "%"),
    "rate_chg": ("12개월 금리 변화", "%p"),
    "target_ret_6m": ("이후 6개월 변동률", "%"),
    "target_ret_12m": ("이후 12개월 변동률", "%"),
    "target_ret_24m": ("이후 24개월 변동률", "%"),
    "news_count": ("구 언급 기사 수", "건"),
    "news_tone": ("가격 방향 지수(미검증)", "-1..1"),
    "district_count": ("구 언급 기사 수(원 집계)", "건"),
    "seoul_count": ("서울 기사 수", "건"),
    "scored_articles": ("방향 점수 확인 기사 수", "건"),
    "tone_article_count": ("방향 지수 분모 기사 수", "건"),
    "scored_share": ("점수 확인 비율", "0..1"),
    "missing_price": ("가격 결측 표시", "bool"),
    "used_seoul_fallback": ("서울 지수 대체", "bool"),
    "news_missing": ("뉴스 결측", "bool"),
    "sale_collected": ("매매 조회 완료", "bool"),
    "rent_collected": ("전월세 조회 완료", "bool"),
    "tone_source": ("방향 지수 출처", "code"),
}
CODED_COLUMNS = ("tone_source",)


def _round(value: Any, digits: int = 6) -> Any:
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        if value == 0:
            return 0.0
        magnitude = int(math.floor(math.log10(abs(value))))
        return round(value, max(digits - 1 - magnitude, 0))
    return value


def _scrub(value: Any) -> Any:
    """Drop text/identity keys, round floats, and make the value JSON-safe."""
    if isinstance(value, dict):
        return {
            str(key): _scrub(item)
            for key, item in value.items()
            if str(key).casefold() not in FORBIDDEN_KEYS
        }
    if isinstance(value, (list, tuple)):
        return [_scrub(item) for item in value]
    return _round(value)


def _clean(value: Any) -> Any:
    return _scrub(public_metadata(value))


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    return [
        {key: (None if pd.isna(item) else item) for key, item in row.items()}
        for row in frame.astype(object).to_dict(orient="records")
    ]


def build_panel(bundle: Bundle) -> dict[str, Any]:
    panel = bundle.panel.copy()
    months = sorted(panel["month"].astype(str).unique().tolist())
    districts = [
        {"code": code, "name": DISTRICTS[code]}
        for code in sorted(panel["gu_code"].astype(str).unique())
    ]
    columns = [col for col in PANEL_LABELS if col in panel.columns]
    indexed = panel.set_index(["gu_code", "month"]).sort_index()
    full_index = pd.MultiIndex.from_product([[d["code"] for d in districts], months])
    indexed = indexed.reindex(full_index)
    codes: dict[str, list[str]] = {}
    values: dict[str, list[list[Any]]] = {}
    for col in columns:
        series = indexed[col]
        if col in CODED_COLUMNS:
            vocabulary = sorted(series.dropna().astype(str).unique().tolist())
            codes[col] = vocabulary
            lookup = {name: i for i, name in enumerate(vocabulary)}
            flat = [None if pd.isna(v) else lookup[str(v)] for v in series]
        elif series.dtype == bool or col in ("missing_price", "sale_collected", "rent_collected"):
            flat = [None if pd.isna(v) else bool(v) for v in series]
        else:
            flat = [None if pd.isna(v) else _round(float(v), 6) for v in series]
            if all(v is None or float(v).is_integer() for v in flat) and col.endswith(
                ("_cnt", "_count", "_articles")
            ):
                flat = [None if v is None else int(v) for v in flat]
        n = len(months)
        values[col] = [flat[i * n : (i + 1) * n] for i in range(len(districts))]
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": bundle.manifest["run_id"],
        "months": months,
        "districts": districts,
        "columns": {
            col: {"label": PANEL_LABELS[col][0], "unit": PANEL_LABELS[col][1]} for col in columns
        },
        "codes": codes,
        "values": values,
    }


def build_predictions(bundle: Bundle) -> dict[str, Any]:
    frame = bundle.predictions
    if frame.empty:
        return {}
    pairs = frame[["model", "feature_group"]].drop_duplicates().itertuples(index=False, name=None)
    series = [{"model": model, "feature_group": group} for model, group in pairs]
    months = sorted(frame["month"].astype(str).unique().tolist())
    month_index = {m: i for i, m in enumerate(months)}
    by_gu: dict[str, Any] = {}
    for code, rows in frame.groupby(frame["gu_code"].astype(str)):
        y_true: list[Any] = [None] * len(months)
        preds = [[None] * len(months) for _ in series]
        for s_index, item in enumerate(series):
            sample = rows.loc[
                rows.model.eq(item["model"]) & rows.feature_group.eq(item["feature_group"])
            ]
            for _, row in sample.iterrows():
                i = month_index[str(row["month"])]
                y_true[i] = _round(float(row["y_true"]))
                preds[s_index][i] = _round(float(row["y_pred"]))
        by_gu[code] = {"y_true": y_true, "y_pred": preds}
    return {
        "horizon_months": int(frame["horizon_months"].iloc[0]),
        "months": months,
        "series": series,
        "by_gu": by_gu,
    }


def build_experiment(manifest: dict[str, Any]) -> dict[str, Any]:
    experiment = dict(manifest.get("experiment", {}))
    for heavy in ("topic_fit", "news_measurement", "feature_train_digests"):
        experiment.pop(heavy, None)
    rolling = experiment.get("rolling_validation")
    if isinstance(rolling, dict):
        experiment["rolling_validation"] = {
            key: value for key, value in rolling.items() if key != "fold_contexts"
        }
    return experiment


def build_news(manifest: dict[str, Any]) -> dict[str, Any]:
    news = dict(manifest.get("news", {}))
    quality = news.pop("quality_by_file", []) or []
    news.pop("inputs", None)
    totals = {
        key: sum(int(row.get(key, 0) or 0) for row in quality)
        for key in ("export_rows", "after_provider_exclusions", "normalized_articles")
    }
    news["quality_totals"] = totals if quality else None
    acquisition = dict(news.get("acquisition", {}))
    exports = acquisition.pop("exports", []) or []
    acquisition["export_files"] = len(exports)
    acquisition["exports"] = [
        {"start": row.get("start"), "end": row.get("end"), "rows": row.get("rows")}
        for row in exports
    ]
    news["acquisition"] = acquisition
    coverage = news.pop("coverage_months", []) or []
    news["coverage_month_count"] = len(coverage)
    news["coverage_start"] = min(coverage) if coverage else None
    news["coverage_end"] = max(coverage) if coverage else None
    return news


def build_sources() -> list[dict[str, Any]]:
    """Static source descriptions; credential configuration is never exported."""
    try:
        from housing_workbench.sources import source_status
    except ImportError:  # pragma: no cover - dotenv missing
        return []
    return [
        {key: value for key, value in row.items() if key != "credential"} for row in source_status()
    ]


def build_youtube_collection(path: Path | None) -> dict[str, Any] | None:
    """Counts-only view of the local YouTube collection manifest (never comment text)."""
    if path is None or not path.exists():
        return None
    try:
        inventory = json.loads(path.read_text())
        deadline = datetime.fromisoformat(inventory["delete_or_refresh_by"].replace("Z", "+00:00"))
        if deadline.tzinfo is None:
            raise ValueError("deadline without timezone")
        counts = {
            key: inventory[key]
            for key in (
                "videos",
                "channels",
                "collected_comments",
                "unavailable_videos",
                "failed_videos",
            )
            if key in inventory
        }
        if any(
            isinstance(value, bool) or not isinstance(value, int) or value < 0
            for value in counts.values()
        ) or not {"videos", "channels", "collected_comments"} <= set(counts):
            raise ValueError("invalid counts")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"status": "invalid"}
    if deadline <= datetime.now(UTC):
        return {"status": "expired", "delete_or_refresh_by": deadline.date().isoformat()}
    return {
        "status": "ok",
        **counts,
        "start": inventory.get("start"),
        "end": inventory.get("end"),
        "collected_at": str(inventory.get("collected_at", ""))[:10],
        "delete_or_refresh_by": deadline.isoformat(),
        "complete": bool(inventory.get("complete")),
        "all_comments_complete": bool(inventory.get("all_comments_complete")),
        "search_sample_complete": bool(inventory.get("search_sample_complete")),
        "policy_status": inventory.get("policy_status"),
        "disclaimer": inventory.get("disclaimer"),
    }


# Optional public-safe blocks packaged next to the bundle: {bundle.json key: file name}.
# Each is passed through (manifest key wins over the file) and scrubbed like everything else.
OPTIONAL_BLOCKS = {
    "youtube_aux": "youtube_aux.json",
    "horizons": "horizons.json",
    "news_classifier": "news_classifier.json",
    "history_extension": "history_extension.json",
    "plan_tests": "plan_tests.json",
    "eda_extras": "eda_extras.json",
    "feature_groups": "feature_groups.json",
    "effect_bounds": "effect_bounds.json",
    "dong_matching": "dong_matching.json",
    "opinion_only": "opinion_only.json",
    "sopmi": "sopmi.json",
    "location_matching": "location_matching.json",
    "appendix_h_core": "appendix_h_core.json",
    "appendix_h_ts": "appendix_h_ts.json",
    "signal_search": "signal_search.json",
    "appendix_j": "appendix_j.json",
    "district_effects": "district_effects.json",
    "study_v2": "study_v2.json",
}


def find_optional_block(
    bundle_dir: Path, manifest: dict[str, Any], key: str
) -> dict[str, Any] | None:
    block = manifest.get(key)
    if isinstance(block, dict):
        return block
    candidate = bundle_dir / OPTIONAL_BLOCKS[key]
    if candidate.exists():
        payload = json.loads(candidate.read_text())
        if isinstance(payload, dict):
            return payload
    return None


def find_youtube_aux(bundle_dir: Path, manifest: dict[str, Any]) -> dict[str, Any] | None:
    return find_optional_block(bundle_dir, manifest, "youtube_aux")


def build_geo(geojson_path: Path, source_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    payload = json.loads(geojson_path.read_text(encoding="utf-8"))
    features = payload.get("features", [])
    codes = {feature.get("properties", {}).get("gu_code") for feature in features}
    if payload.get("type") != "FeatureCollection" or codes != set(DISTRICTS):
        raise ValueError("서울 구 경계 GeoJSON이 25개 구 코드와 일치하지 않습니다.")
    for feature in features:
        properties = feature["properties"]
        feature["properties"] = {"gu_code": properties["gu_code"], "gu": properties["gu"]}

        def _trim(coords: Any) -> Any:
            if isinstance(coords, list) and coords and isinstance(coords[0], (int, float)):
                return [round(float(c), 5) for c in coords]
            return [_trim(c) for c in coords]

        feature["geometry"]["coordinates"] = _trim(feature["geometry"]["coordinates"])
    source = json.loads(source_path.read_text()) if source_path.exists() else {}
    attribution = {
        key: source.get(key)
        for key in (
            "attribution",
            "license",
            "license_reference",
            "upstream_repo",
            "source_commit",
            "boundary_year",
            "notice",
        )
    }
    return payload, attribution


def build_payload(
    bundle: Bundle,
    *,
    bundle_dir: Path,
    geojson_path: Path = DEFAULT_GEOJSON,
    geo_source_path: Path = DEFAULT_GEO_SOURCE,
    youtube_manifest: Path | None = DEFAULT_YOUTUBE_MANIFEST,
) -> dict[str, Any]:
    """Return {file name: JSON object} for everything the web UI reads."""
    manifest = bundle.manifest
    geojson, attribution = build_geo(geojson_path, geo_source_path)
    run = {
        key: manifest.get(key)
        for key in (
            "run_id",
            "is_demo",
            "label",
            "created_at",
            "data_as_of",
            "data_complete",
            "row_count",
            "source_names",
            "information_mode",
            "not_implemented",
            "notice",
            "price_unit",
            "ratio_unit",
            "rate_unit",
            "runtime",
            "analysis_runtime",
            "files_sha256",
        )
        if key in manifest
    }
    main: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "run": run,
        "news": build_news(manifest),
        "experiment": build_experiment(manifest),
        "metrics": _records(bundle.metrics),
        "predictions": build_predictions(bundle),
        "research": bundle.research,
        "sources": build_sources(),
        "geo_attribution": attribution,
        "optional_sections": [],
    }
    youtube_collection = build_youtube_collection(youtube_manifest)
    if youtube_collection is not None:
        main["youtube_collection"] = youtube_collection
        main["optional_sections"].append("youtube_collection")
    for key in OPTIONAL_BLOCKS:
        block = find_optional_block(bundle_dir, manifest, key)
        if block is not None:
            main[key] = block
            main["optional_sections"].append(key)
    return {
        "bundle.json": _clean(main),
        "panel.json": _clean(build_panel(bundle)),
        "seoul_gu.geojson": geojson,
    }


def write_payload(payload: dict[str, Any], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, value in payload.items():
        path = out_dir / name
        path.write_text(
            json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
            encoding="utf-8",
        )
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--youtube-manifest", type=Path, default=DEFAULT_YOUTUBE_MANIFEST)
    parser.add_argument(
        "--no-youtube-collection",
        action="store_true",
        help="YouTube 수집 현황(건수)을 내보내지 않습니다.",
    )
    args = parser.parse_args(argv)
    bundle = load_bundle(args.bundle)
    payload = build_payload(
        bundle,
        bundle_dir=args.bundle,
        youtube_manifest=None if args.no_youtube_collection else args.youtube_manifest,
    )
    for path in write_payload(payload, args.out):
        print(
            f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}: "
            f"{path.stat().st_size / 1024:,.1f} KB"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
