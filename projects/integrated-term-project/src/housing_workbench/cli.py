"""수집은 CLI에서만 실행한다. 웹은 네트워크 수집을 호출하지 않는다."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pandas as pd

from housing_workbench.artifacts import validate_panel
from housing_workbench.sources import load_credentials, source_status


def _runtime_info() -> dict:
    root = Path(__file__).resolve().parents[2]
    revision = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD"], cwd=root, capture_output=True, text=True
    )
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True
    )
    packages = {}
    for name in (
        "pandas",
        "scikit-learn",
        "xgboost",
        "scipy",
        "streamlit",
        "kiwipiepy",
        "kiwipiepy-model",
    ):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = "not installed"
    source_hash = hashlib.sha256()
    for file in sorted((root / "src/housing_workbench").glob("*.py")):
        source_hash.update(file.name.encode())
        source_hash.update(file.read_bytes())
    return {
        "git_revision": revision.stdout.strip() or "uncommitted",
        "git_dirty": bool(status.stdout) if status.returncode == 0 else None,
        "source_tree_sha256": source_hash.hexdigest(),
        "python": platform.python_version(),
        "packages": packages,
    }


def _save_new_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive create prevents an accidental overwrite of a previous snapshot.
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2, allow_nan=False)


def _latest_snapshot_time(inputs: list[dict]) -> str:
    times = []
    for item in inputs:
        moment = pd.Timestamp(item["collected_at"])
        if pd.isna(moment):
            raise ValueError("원본 수집 기준 시각이 유효하지 않습니다.")
        times.append(
            moment.tz_localize("UTC") if moment.tzinfo is None else moment.tz_convert("UTC")
        )
    if not times:
        raise ValueError("수집 기준 시각을 확인할 원본이 없습니다.")
    return max(times).isoformat()


def _collect(args: argparse.Namespace) -> None:
    from housing_workbench.ingestion import fetch_ecos, fetch_molit

    load_credentials()
    collected = datetime.now(UTC).isoformat()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    if args.command == "fetch-molit":
        rows = fetch_molit(
            args.kind,
            args.gu,
            args.month,
            os.environ.get("DATA_GO_KR_SERVICE_KEY", ""),
            sale_service=args.sale_service,
        )
        source = f"molit-{args.kind}"
        query = {"gu_code": args.gu, "contract_month": args.month}
        if args.kind == "sale":
            query["sale_service"] = args.sale_service
        suffix = f"{args.gu}-{args.month}"
    else:
        frame = fetch_ecos(args.start, args.end, os.environ.get("ECOS_API_KEY", ""))
        rows = frame.to_dict(orient="records")
        source = "ecos-base-rate"
        query = {"start": args.start, "end": args.end, "stat": "722Y001", "item": "0101000"}
        suffix = f"{args.start}-{args.end}"
    payload = {
        "source": source,
        "collected_at": collected,
        "query": query,
        "is_demo": False,
        "row_count": len(rows),
        "rows": rows,
        "notice": "현재 snapshot. 과거 신고·수정 이력 재현을 보장하지 않습니다.",
    }
    output = args.output or Path("data/raw") / source / f"{suffix}-{stamp}.json"
    _save_new_json(output, payload)
    print(f"{len(rows)}행 저장: {output}")
    print("SHA-256:", hashlib.sha256(output.read_bytes()).hexdigest())


def _import_panel(args: argparse.Namespace) -> None:
    frame = validate_panel(pd.read_csv(args.csv, dtype={"gu_code": str}))
    target = args.output
    if target.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    source_hash = hashlib.sha256(args.csv.read_bytes()).hexdigest()
    manifest = {
        "run_id": args.run_id,
        "is_demo": args.demo,
        "label": "가져온 합성 예시" if args.demo else "사용자 제공 표준 패널",
        "created_at": datetime.now(UTC).isoformat(),
        "source_names": [args.source],
        "input_sha256": source_hash,
        "information_mode": "사용자 제공 snapshot: 당시 가용성 검증 별도",
        "price_unit": "만원/㎡",
        "ratio_unit": "0..1",
        "rate_unit": "%",
        "row_count": len(frame),
    }
    target.mkdir(parents=True)
    frame.to_csv(target / "district_month.csv", index=False)
    manifest["panel_sha256"] = hashlib.sha256(
        (target / "district_month.csv").read_bytes()
    ).hexdigest()
    _save_new_json(target / "manifest.json", manifest)
    print(f"표준 패널 {len(frame)}행 저장: {target}")
    print("HOUSING_ARTIFACT_DIR에 이 폴더를 지정한 뒤 앱을 실행하세요.")


def _build_panel(args: argparse.Namespace) -> None:
    from housing_workbench.panel import build_panel, read_snapshots

    sales, sale_provenance = read_snapshots(args.sale, "molit-sale")
    rents, rent_provenance = read_snapshots(args.rent, "molit-rent")
    rates, rate_provenance = read_snapshots([args.rates], "ecos-base-rate")
    snapshots = sale_provenance + rent_provenance
    if any(not {"gu_code", "contract_month"} <= set(p["query"]) for p in snapshots):
        raise ValueError("실거래 snapshot 조회 조건이 없습니다.")
    gu_codes = args.gu or sorted({p["query"]["gu_code"] for p in snapshots})

    def month(value: str) -> str:
        if len(value) != 6 or not value.isascii() or not value.isdigit():
            raise ValueError("월은 YYYYMM 형식이어야 합니다.")
        converted = f"{value[:4]}-{value[4:]}"
        pd.Period(converted, freq="M")
        return converted

    start, end = month(args.start), month(args.end)
    coverage = [
        {(p["query"]["gu_code"], month(p["query"]["contract_month"])) for p in records}
        for records in (sale_provenance, rent_provenance)
    ]
    panel, quality = build_panel(
        sales,
        rents,
        pd.DataFrame(rates, columns=["month", "base_rate", "unit"]),
        gu_codes=gu_codes,
        start=start,
        end=end,
        min_area=args.min_area,
        max_area=args.max_area,
        min_trades=args.min_trades,
        sale_coverage=coverage[0],
        rent_coverage=coverage[1],
    )
    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    args.output.mkdir(parents=True)
    panel.to_csv(args.output / "district_month.csv", index=False)
    manifest = {
        "run_id": args.run_id,
        "is_demo": False,
        "label": "국토부·ECOS snapshot 집계",
        "created_at": datetime.now(UTC).isoformat(),
        "source_names": ["국토교통부 아파트 실거래 snapshot", "한국은행 ECOS 월별 기준금리"],
        "inputs": snapshots + rate_provenance,
        "data_as_of": _latest_snapshot_time(snapshots + rate_provenance),
        "quality": quality,
        "information_mode": quality["information_mode"],
        "panel_sha256": hashlib.sha256(
            (args.output / "district_month.csv").read_bytes()
        ).hexdigest(),
        "price_unit": "만원/㎡",
        "ratio_unit": "0..1",
        "rate_unit": "%",
        "row_count": len(panel),
        "not_implemented": ["원본 정정 이력 복원", "뉴스·정책 피처", "모델 학습"],
    }
    _save_new_json(args.output / "manifest.json", manifest)
    print(f"구×월 패널 {len(panel)}행 저장: {args.output}")
    print(f"가격 결측 {quality['price_missing_months']}행; 뉴스·모델 결과는 아직 없습니다.")


def _train(args: argparse.Namespace) -> None:
    from housing_workbench.artifacts import _validate_results, load_bundle
    from housing_workbench.experiments import run_holdout, run_rolling_validation

    bundle = load_bundle(args.bundle)
    if bundle.manifest["is_demo"]:
        raise ValueError(
            "합성 예시 패널은 학습 명령의 대상이 아닙니다. 실제 snapshot을 준비하세요."
        )
    if bundle.manifest.get("data_complete") is False:
        raise ValueError("미수집 구·월이 있는 패널입니다. 이력을 완전히 수집한 뒤 학습하세요.")
    if args.output.exists():
        raise ValueError("결과 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    raw_as_of = bundle.manifest.get("data_as_of") or bundle.manifest.get("created_at")
    if not raw_as_of:
        raise ValueError("라벨 성숙도 검증에 필요한 데이터 기준일이 없습니다.")
    as_of_month = pd.Timestamp(raw_as_of).strftime("%Y-%m")
    news_articles = None
    if args.news_files:
        from housing_workbench.news import read_news

        expected = {
            item["name"]: item["sha256"]
            for item in bundle.manifest.get("news", {}).get("inputs", [])
        }
        supplied = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in args.news_files
        }
        if supplied != expected:
            raise ValueError("토픽 피처는 뉴스 집계에 사용한 동일한 export 파일 전체가 필요합니다.")
        news_articles = (
            pd.concat([read_news(path) for path in args.news_files], ignore_index=True)
            .drop_duplicates("article_id")
            .drop_duplicates(["published_at", "title"])
        )
    policy_events = None
    if args.policy_events:
        from housing_workbench.experiments import validate_policy_events

        policy_events = validate_policy_events(
            pd.read_csv(args.policy_events, dtype=str, keep_default_na=False)
        )
    rolling = None
    if args.rolling_folds:
        rolling = run_rolling_validation(
            bundle.panel,
            reserved_test_start=args.test_start,
            as_of_month=as_of_month,
            horizon=args.horizon,
            reporting_lag=args.reporting_lag,
            requested_folds=args.rolling_folds,
            validation_months=args.rolling_months,
            feature_ablation=args.feature_ablation,
            news_articles=news_articles,
            topic_tokenizer=args.topic_tokenizer,
            cluster_feature=args.cluster_feature,
            policy_events=policy_events,
            opinion_only=args.opinion_only,
            news_attention_feature=args.news_attention_feature,
            gangnam_spillover_feature=args.gangnam_spillover_feature,
        )
    metrics, predictions, context = run_holdout(
        bundle.panel,
        test_start=args.test_start,
        test_end=args.test_end,
        horizon=args.horizon,
        reporting_lag=args.reporting_lag,
        as_of_month=as_of_month,
        feature_ablation=args.feature_ablation,
        news_articles=news_articles,
        topic_tokenizer=args.topic_tokenizer,
        origin_start=args.origin_start,
        youtube_features=args.youtube_features,
        cluster_feature=args.cluster_feature,
        policy_events=policy_events,
        opinion_only=args.opinion_only,
        news_attention_feature=args.news_attention_feature,
        gangnam_spillover_feature=args.gangnam_spillover_feature,
    )
    if policy_events is not None:
        context["policy_feature"]["source_file"] = args.policy_events.name
        context["policy_feature"]["source_sha256"] = hashlib.sha256(
            args.policy_events.read_bytes()
        ).hexdigest()
    if "news" in bundle.manifest:
        context["news_measurement"] = bundle.manifest["news"]
    youtube_aux = bundle.manifest.get("youtube_aux") or {}
    if "Y1" in context["features"] and youtube_aux.get("measurement"):
        # The panel records which comment measure built yt_tone (model proxy or LLM labels).
        context["youtube_measurement"] = youtube_aux["measurement"]
    if "Y1" in context["features"]:
        from housing_workbench.youtube_sentiment import y1_vs_b1_differences

        context["youtube_comparison"] = y1_vs_b1_differences(
            predictions, block_months=args.horizon, seed=context["seed"]
        )
    args.output.mkdir(parents=True)
    bundle.panel.to_csv(args.output / "district_month.csv", index=False)
    metrics.to_csv(args.output / "metrics.csv", index=False)
    predictions.to_csv(args.output / "predictions.csv", index=False)
    if rolling is not None:
        fold_metrics, fold_predictions, rolling_context = rolling
        for fold_context in rolling_context["fold_contexts"]:
            _validate_results(
                bundle.panel,
                fold_predictions.loc[fold_predictions.fold.eq(fold_context["fold"])],
                fold_metrics.loc[fold_metrics.fold.eq(fold_context["fold"])],
                {"experiment": fold_context},
            )
        audit = args.output / "rolling_audit"
        audit.mkdir()
        fold_metrics.to_csv(audit / "metrics.csv", index=False)
        fold_predictions.to_csv(audit / "predictions.csv", index=False)
        rolling_context["audit_files_sha256"] = {
            name: hashlib.sha256((audit / name).read_bytes()).hexdigest()
            for name in ("metrics.csv", "predictions.csv")
        }
        rolling_context["audit_included"] = True
        context["rolling_validation"] = rolling_context
        context["limitations"][0] = (
            "고정 설정 단일 holdout과 별도 학습 구간 rolling 진단; 튜닝·블록 CI 미수행"
        )
    missing_features = [
        name
        for name, group in (("정책", "B0p"), ("토픽", "B2"), ("군집", "B0c"))
        if group not in context["features"]
    ]
    manifest = {
        **bundle.manifest,
        "run_id": args.run_id,
        "label": "단일 holdout 회고 비교",
        "created_at": datetime.now(UTC).isoformat(),
        "experiment": context,
        "runtime": _runtime_info(),
        "not_implemented": [
            "과거 신고·정정 이력 복원",
            "블록 CI" if rolling is not None else "rolling CV·블록 CI",
            *([f"{'·'.join(missing_features)} 피처"] if missing_features else []),
            "실시간 미래 예측",
        ],
        "parent_run_id": bundle.manifest["run_id"],
        "files_sha256": {
            name: hashlib.sha256((args.output / name).read_bytes()).hexdigest()
            for name in ("district_month.csv", "metrics.csv", "predictions.csv")
        },
        "panel_sha256": hashlib.sha256(
            (args.output / "district_month.csv").read_bytes()
        ).hexdigest(),
    }
    _save_new_json(args.output / "manifest.json", manifest)
    print(f"{len(metrics)}개 고정 설정 비교 저장: {args.output}")
    if rolling is not None:
        print(
            f"시험 이전 rolling 진단 {rolling_context['eligible_folds']}/{args.rolling_folds}회 저장. "
            "검증 구간과 제외 사유는 manifest, 개별 예측은 rolling_audit에 있습니다."
        )
    print("고정 설정 회고 분석입니다. 유의성 검증·튜닝·모델 채택 판정은 수행하지 않았습니다.")


def _analyze(args: argparse.Namespace) -> None:
    from housing_workbench.artifacts import load_bundle
    from housing_workbench.metadata import public_metadata
    from housing_workbench.research import build_research_report

    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    load_credentials()
    bundle = load_bundle(args.bundle)
    report = public_metadata(build_research_report(bundle))
    if args.news_files and report.get("news_topics", {}).get("status") != "ok":
        from housing_workbench.news import fit_news_topics, read_news

        articles = (
            pd.concat([read_news(path) for path in args.news_files], ignore_index=True)
            .drop_duplicates("article_id")
            .drop_duplicates(["published_at", "title"])
        )
        report["news_topics"] = fit_news_topics(
            articles, report["training_end"], tokenizer=args.topic_tokenizer
        )
    args.output.mkdir(parents=True)
    for name in ("district_month.csv", "metrics.csv", "predictions.csv"):
        shutil.copyfile(args.bundle / name, args.output / name)
    if (args.bundle / "rolling_audit").exists():
        shutil.copytree(args.bundle / "rolling_audit", args.output / "rolling_audit")
    _save_new_json(args.output / "research.json", report)
    experiment = bundle.manifest["experiment"].copy()
    experiment["limitations"] = [
        note.replace(
            "튜닝·블록 CI 미수행",
            "튜닝 미수행; 모델 오차 비교 CI는 연구 보고서의 유효 블록 수에 따라 계산·보류",
        ).replace(
            "rolling CV·튜닝·블록 CI는 후속 단계",
            "튜닝 미수행; 반복 검증과 모델 오차 비교 CI의 상태는 실행별 연구 보고서를 따름",
        )
        for note in experiment.get("limitations", [])
    ]
    manifest = {
        **bundle.manifest,
        "run_id": args.run_id,
        "label": "고정 모델·반복 검증·통계 진단·지역 군집",
        "parent_run_id": bundle.manifest["run_id"],
        "created_at": datetime.now(UTC).isoformat(),
        "analysis_runtime": _runtime_info(),
        "experiment": experiment,
        "not_implemented": [
            "rolling CV" if item == "rolling CV·블록 CI" else item
            for item in bundle.manifest.get("not_implemented", [])
            if item != "블록 CI"
        ],
        "files_sha256": {
            name: hashlib.sha256((args.output / name).read_bytes()).hexdigest()
            for name in ("district_month.csv", "metrics.csv", "predictions.csv", "research.json")
        },
    }
    _save_new_json(args.output / "manifest.json", manifest)
    load_bundle(args.output)
    print("검증된 통계 진단·군집 결과 저장:", args.output)
    print(report["news_status"])
    print("본문·댓글 분석과 논조 측정의 정확도 검증은 포함하지 않았습니다.")


def _import_news(args: argparse.Namespace) -> None:
    from housing_workbench.artifacts import load_bundle
    from housing_workbench.news import aggregate_news, read_news

    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    bundle = load_bundle(args.bundle)
    if bundle.manifest["is_demo"]:
        raise ValueError("실제 패널에만 뉴스 자료를 연결할 수 있습니다.")
    months = pd.period_range(args.coverage_start, args.coverage_end, freq="M").astype(str).tolist()
    frames = [read_news(path) for path in args.files]
    for path, frame in zip(args.files, frames, strict=True):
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
    aggregation = aggregate_news(
        articles, months, accept_unvalidated=args.allow_unvalidated_direction
    )
    news = pd.DataFrame(aggregation["rows"]).drop(columns="gu")
    panel = bundle.panel.drop(
        columns=[c for c in news if c not in ("gu_code", "month") and c in bundle.panel]
    )
    panel = validate_panel(
        panel.merge(news, on=["gu_code", "month"], how="left", validate="one_to_one")
    )
    args.output.mkdir(parents=True)
    panel.to_csv(args.output / "district_month.csv", index=False)
    manifest = {
        key: value
        for key, value in bundle.manifest.items()
        if key not in {"experiment", "files_sha256", "analysis_runtime"}
    }
    manifest.update(
        {
            "run_id": args.run_id,
            "parent_run_id": bundle.manifest["run_id"],
            "label": "실거래·금리·뉴스 집계 패널 (재학습 필요)",
            "created_at": datetime.now(UTC).isoformat(),
            "panel_sha256": hashlib.sha256(
                (args.output / "district_month.csv").read_bytes()
            ).hexdigest(),
            "news": {
                "coverage_months": months,
                "articles": len(articles),
                "quality_by_file": quality,
                "tone_method": aggregation["tone_method"],
                "count_definition": aggregation["count_definition"],
                "direction_definition": aggregation["direction_definition"],
                "scored_articles": aggregation["scored_article_count"],
                "scored_article_share": aggregation["scored_article_share"],
                "validated_direction_measure": False,
                "notice": aggregation["notice"],
                "inputs": [
                    {"name": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                    for path in args.files
                ],
                "original_text_public": False,
            },
            "source_names": [
                *bundle.manifest.get("source_names", []),
                "빅카인즈 공식 회원 다운로드 (제목·날짜·매체)",
            ]
            if not any("빅카인즈" in name for name in bundle.manifest.get("source_names", []))
            else bundle.manifest["source_names"],
            "not_implemented": [
                "검증된 논조 라벨",
                "뉴스 연결 후 모델 재학습",
                "당시 신고 이력 복원",
            ],
        }
    )
    _save_new_json(args.output / "manifest.json", manifest)
    load_bundle(args.output)
    print(f"뉴스 {len(articles)}건, 조회 확인 {len(months)}개월 연결: {args.output}")
    print("기존 모델 결과는 복사하지 않았습니다. train 명령으로 같은 표본을 다시 비교하세요.")


def _score_youtube(args: argparse.Namespace) -> None:
    from housing_workbench import youtube_sentiment as sentiment

    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    months = pd.period_range(args.start, args.end, freq="M").astype(str).tolist()
    if not months:
        raise ValueError("점수 집계 기간이 비어 있습니다.")
    manifest_path = args.corpus / "manifest.json"
    comments = sentiment.load_corpus_comments(args.corpus)
    corpus_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    scorer = sentiment.load_pinned_scorer()
    scored = sentiment.assign_months(
        sentiment.score_comments(comments, scorer=scorer, batch_size=args.batch_size)
    )
    index = sentiment.monthly_index(scored, months, min_comments=sentiment.MIN_COMMENTS)
    # The validation draft is drawn from the same months that feed the index.
    sample = sentiment.labeling_sample(scored.loc[scored.month.isin(months)])
    args.output.mkdir(parents=True)
    private_columns = [
        "comment_id",
        "video_id",
        "month",
        "edited_after_month",
        "p_positive",
        "p_neutral",
        "p_negative",
        "polarity",
        "model_label",
    ]
    scored[private_columns].to_csv(args.output / "comment_scores.csv", index=False)
    sample.to_csv(args.output / "labeling_sample.csv", index=False)
    index.to_csv(args.output / "monthly_index.csv", index=False)
    summary = {
        "measurement": sentiment.MEASUREMENT,
        "notice": sentiment.NOTICE,
        "validated_housing_optimism": False,
        "model": {
            "id": sentiment.MODEL_ID,
            "revision": sentiment.MODEL_REVISION,
            "safetensors_sha256": sentiment.SAFETENSORS_SHA256,
            "license": sentiment.LICENSE_NOTE,
            "label_map": {str(key): value for key, value in sorted(scorer.id2label.items())},
            "korean_in_training_languages": False,
            "inference_only": True,
        },
        "runtime": {"batch_size": args.batch_size, **getattr(scorer, "metadata", {})},
        "corpus": {
            "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "collected_at": corpus_manifest.get("collected_at"),
            "delete_or_refresh_by": corpus_manifest.get("delete_or_refresh_by"),
            "source_period": corpus_manifest.get("source_period"),
            **comments.attrs.get("load_summary", {}),
        },
        "coverage": {"start": months[0], "end": months[-1], **index.attrs["summary"]},
        "month_rule": "Asia/Seoul calendar month of published_at; edited in a later month excluded",
        "tone_definition": "monthly mean of P(positive) - P(negative); NaN below min_comments",
        "labeling_sample_rows": len(sample),
        "files": {
            "monthly_index.csv": {
                "public": True,
                "sha256": hashlib.sha256(
                    (args.output / "monthly_index.csv").read_bytes()
                ).hexdigest(),
            },
            "comment_scores.csv": {"public": False},
            "labeling_sample.csv": {"public": False, "contains_original_text": True},
        },
        "created_at": datetime.now(UTC).isoformat(),
    }
    _save_new_json(args.output / "summary.json", summary)
    print(
        f"댓글 {len(scored)}건 점수, 사용 가능 {summary['coverage']['months_available']}/"
        f"{len(months)}개월: {args.output}"
    )
    print("comment_scores.csv·labeling_sample.csv는 비공개 로컬 파일입니다. 공개 연결은 월 집계만.")
    print(sentiment.NOTICE)


def _import_youtube(args: argparse.Namespace) -> None:
    from housing_workbench.artifacts import load_bundle
    from housing_workbench.youtube_sentiment import MEASUREMENT, MIN_COMMENTS, NOTICE

    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    bundle = load_bundle(args.bundle)
    if bundle.manifest["is_demo"]:
        raise ValueError("실제 패널에만 YouTube 보조 자료를 연결할 수 있습니다.")
    try:
        summary = json.loads(args.summary.read_text(encoding="utf-8"))
        expected = summary["files"]["monthly_index.csv"]["sha256"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise ValueError("YouTube 점수 summary.json 형식이 유효하지 않습니다.") from error
    if hashlib.sha256(args.index.read_bytes()).hexdigest() != expected:
        raise ValueError("월 지수 파일 checksum이 summary와 다릅니다.")
    from housing_workbench.llm_youtube import MEASUREMENT as LLM_MEASUREMENT

    if summary.get("measurement") not in (MEASUREMENT, LLM_MEASUREMENT):
        raise ValueError("YouTube 측정 이름이 사전 설정과 다릅니다.")
    columns = ["month", "yt_tone", "yt_comment_count", "yt_available"]
    index = pd.read_csv(args.index, dtype={"month": str})
    if list(index.columns) != columns or index.empty:
        raise ValueError("월 지수 열은 " + ", ".join(columns) + "이어야 합니다.")
    if (
        not index.month.str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all()
        or index.month.duplicated().any()
    ):
        raise ValueError("월 지수의 월은 중복 없는 YYYY-MM이어야 합니다.")
    if not index.yt_available.isin([0, 1]).all() or not index.yt_tone.dropna().between(-1, 1).all():
        raise ValueError("월 지수 값의 범위를 확인하세요.")
    counts = index.yt_comment_count
    if counts.isna().any() or (counts < 0).any() or (counts % 1 != 0).any():
        raise ValueError("yt_comment_count는 0 이상의 정수여야 합니다.")
    if not index.yt_tone.notna().eq(index.yt_available.eq(1)).all():
        raise ValueError("관측 표시와 지수 결측이 일치하지 않습니다.")
    panel = bundle.panel.drop(columns=[c for c in columns[1:] if c in bundle.panel])
    panel = panel.merge(index, on="month", how="left", validate="many_to_one")
    panel["yt_available"] = panel.yt_available.fillna(0).astype(int)
    panel["yt_comment_count"] = panel.yt_comment_count.fillna(0).astype(int)
    panel = validate_panel(panel)
    args.output.mkdir(parents=True)
    panel.to_csv(args.output / "district_month.csv", index=False)
    source_name = "YouTube Data API 공개 상위 댓글 (월 집계만)"
    manifest = {
        key: value
        for key, value in bundle.manifest.items()
        if key not in {"experiment", "files_sha256", "analysis_runtime"}
    }
    manifest.update(
        {
            "run_id": args.run_id,
            "parent_run_id": bundle.manifest["run_id"],
            "label": "실거래·금리·뉴스·YouTube 보조 집계 패널 (재학습 필요)",
            "created_at": datetime.now(UTC).isoformat(),
            "panel_sha256": hashlib.sha256(
                (args.output / "district_month.csv").read_bytes()
            ).hexdigest(),
            "youtube_aux": {
                "measurement": summary["measurement"],
                "model": summary.get("model", {}).get("id"),
                "revision": summary.get("model", {}).get("revision"),
                "device": summary.get("runtime", {}).get("device"),
                "coverage_months": index.month.tolist(),
                "available_months": index.loc[index.yt_available.eq(1), "month"].tolist(),
                "min_comments": summary.get("coverage", {}).get("min_comments", MIN_COMMENTS),
                "monthly_index_sha256": expected,
                "summary_sha256": hashlib.sha256(args.summary.read_bytes()).hexdigest(),
                "broadcast": "같은 월 값을 25개 구 행에 동일하게 연결; 구별 측정 아님",
                "original_text_public": False,
                "notice": summary.get("notice", NOTICE),
            },
            "source_names": [*bundle.manifest.get("source_names", []), source_name]
            if source_name not in bundle.manifest.get("source_names", [])
            else bundle.manifest["source_names"],
        }
    )
    _save_new_json(args.output / "manifest.json", manifest)
    load_bundle(args.output)
    print(
        f"YouTube 월 지수 {len(index)}개월(사용 가능 {int(index.yt_available.sum())}개월) 연결: "
        f"{args.output}"
    )
    print("기존 모델 결과는 복사하지 않았습니다. train --youtube-features로 다시 비교하세요.")


def _youtube(args: argparse.Namespace) -> None:
    from housing_workbench.youtube import fetch_comments

    load_credentials()
    result = fetch_comments(
        args.video_id, os.environ.get("YOUTUBE_API_KEY", ""), max_pages=args.max_pages
    )
    now = datetime.now(UTC)
    path = (
        args.output
        or Path("data/raw/youtube-comments")
        / f"{args.video_id}-{now.strftime('%Y%m%dT%H%M%S%fZ')}.json"
    )
    payload = {
        "source": "youtube-commentThreads",
        "collected_at": now.isoformat(),
        "delete_or_refresh_by": (now + timedelta(days=30)).isoformat(),
        "query": {"video_id": args.video_id, "max_pages": args.max_pages},
        "is_demo": False,
        "row_count": len(result["rows"]),
        **result,
    }
    _save_new_json(path, payload)
    print(f"상위 댓글 {len(result['rows'])}건 저장: {path}")
    print("전체 페이지 완료:", result["complete"], "(답글 제외)")
    print("갱신·삭제 기한:", payload["delete_or_refresh_by"])


def _youtube_corpus(args: argparse.Namespace) -> None:
    from housing_workbench.youtube_corpus import collect_corpus

    load_credentials()
    result = collect_corpus(
        os.environ.get("YOUTUBE_API_KEY", ""),
        output=args.output,
        start=args.start,
        end=args.end,
        queries=tuple(args.query),
        max_channels=args.max_channels,
        videos_per_query=args.videos_per_query,
        comment_pages=args.comment_pages,
        channel_selection=args.channel_selection,
        cohort_cutoff=args.cohort_cutoff,
        exclude_news_publishers=args.exclude_news_publishers,
    )
    fields = (
        "start",
        "end",
        "videos",
        "channels",
        "collected_comments",
        "unavailable_videos",
        "failed_videos",
        "complete",
        "all_comments_complete",
        "delete_or_refresh_by",
    )
    print(json.dumps({key: result.get(key) for key in fields}, ensure_ascii=False, indent=2))
    print(
        "수집 원문은 비공개 로컬 파일에만 저장했습니다. 감성 점수와 예측 피처는 계산하지 않았습니다."
    )
    if not result["complete"]:
        raise ValueError("일부 영상 수집이 완료되지 않았습니다. 같은 명령으로 재개할 수 있습니다.")


def _youtube_purge(args: argparse.Namespace) -> None:
    from housing_workbench.youtube_corpus import purge_expired

    paths = purge_expired(args.output, dry_run=not args.apply)
    print(f"만료된 YouTube 파일 {len(paths)}개 {'삭제' if args.apply else '삭제 대상 확인'}")
    if not args.apply:
        print("실제 삭제는 --apply를 지정할 때만 실행합니다.")


def _history_collect(args: argparse.Namespace) -> None:
    from housing_workbench.districts import DISTRICTS
    from housing_workbench.history import collect_history

    def progress(completed, total, cached, errors):
        print(f"수집 {completed}/{total}, 캐시 {cached}, 오류 {errors}", flush=True)

    summary = collect_history(
        args.output,
        gu_codes=args.gu or list(DISTRICTS),
        start=args.start,
        end=args.end,
        workers=args.workers,
        sale_service=args.sale_service,
        progress=progress,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["errors"]:
        raise ValueError("일부 수집이 실패했습니다. summary.json 확인 후 같은 명령으로 재개하세요.")


def _history_build(args: argparse.Namespace) -> None:
    from housing_workbench.history import build_history_panel

    if args.output.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    panel, quality, provenance = build_history_panel(
        args.history,
        args.rates,
        start=args.start,
        end=args.end,
        min_area=args.min_area,
        max_area=args.max_area,
        min_trades=args.min_trades,
        allow_incomplete=args.allow_incomplete,
    )
    args.output.mkdir(parents=True)
    panel.to_csv(args.output / "district_month.csv", index=False)
    _save_new_json(args.output / "inputs.json", provenance)
    manifest = {
        "run_id": args.run_id,
        "is_demo": False,
        "label": "서울 실거래·ECOS 월별 집계",
        "created_at": datetime.now(UTC).isoformat(),
        "source_names": ["국토교통부 아파트 매매 상세·전월세", "한국은행 ECOS"],
        "information_mode": "current-snapshot retrospective; not point-in-time",
        "runtime": _runtime_info(),
        "quality_by_gu": quality,
        "data_complete": provenance["completeness"]["complete"],
        "collection": provenance["completeness"],
        "data_as_of": _latest_snapshot_time(
            provenance["sale"] + provenance["rent"] + provenance["rates"]
        ),
        "input_index": "inputs.json",
        "input_index_sha256": hashlib.sha256(
            (args.output / "inputs.json").read_bytes()
        ).hexdigest(),
        "panel_sha256": hashlib.sha256(
            (args.output / "district_month.csv").read_bytes()
        ).hexdigest(),
        "row_count": len(panel),
        "price_unit": "만원/㎡",
        "ratio_unit": "0..1",
        "rate_unit": "%",
        "not_implemented": ["뉴스·유튜브·정책 피처", "모델 학습", "과거 신고 이력 복원"],
    }
    _save_new_json(args.output / "manifest.json", manifest)
    print(f"서울 {panel.gu_code.nunique()}개 구, {len(panel)}행 패널 저장: {args.output}")
    print(
        f"가격 관측 {panel.price_per_m2.notna().sum()}행, 저거래·미수집 등 결측 {panel.missing_price.sum()}행"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="서울 주거 워크벤치 데이터 도구")
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("sources", help="공식 경로와 인증 설정 여부 (키 값 출력 없음)")
    status.add_argument("--json", action="store_true")
    molit = commands.add_parser("fetch-molit", help="구·계약월별 국토부 원본 조회")
    molit.add_argument("--kind", choices=["sale", "rent"], required=True)
    molit.add_argument(
        "--sale-service",
        choices=["basic", "detailed"],
        default="basic",
        help="매매는 일반 자료 기본. 상세 자료는 별도 서비스 승인 필요",
    )
    molit.add_argument("--gu", required=True, help="법정동 앞 5자리, 예: 11680")
    molit.add_argument("--month", required=True, help="계약월 YYYYMM")
    molit.add_argument("--output", type=Path)
    ecos = commands.add_parser("fetch-ecos", help="한국은행 월별 기준금리 원본 조회")
    ecos.add_argument("--start", required=True, help="YYYYMM")
    ecos.add_argument("--end", required=True, help="YYYYMM")
    ecos.add_argument("--output", type=Path)
    load = commands.add_parser("import-panel", help="문서화된 표준 CSV를 검증하여 웹에 연결")
    load.add_argument("--csv", type=Path, required=True)
    load.add_argument("--source", required=True, help="검토한 출처 설명")
    load.add_argument("--run-id", required=True)
    load.add_argument("--output", type=Path, required=True)
    load.add_argument("--demo", action="store_true", help="실제 관측이 아닌 합성/예시 파일")
    build = commands.add_parser(
        "build-panel", help="국토부·ECOS snapshot을 같은 면적대의 구×월로 집계"
    )
    build.add_argument("--sale", type=Path, nargs="+", required=True)
    build.add_argument("--rent", type=Path, nargs="+", required=True)
    build.add_argument("--rates", type=Path, required=True)
    build.add_argument("--start", required=True, help="YYYYMM")
    build.add_argument("--end", required=True, help="YYYYMM")
    build.add_argument("--gu", nargs="+", help="기본: 입력 snapshot에 포함된 구")
    build.add_argument("--min-area", type=float, default=60)
    build.add_argument("--max-area", type=float, default=85)
    build.add_argument("--min-trades", type=int, default=5)
    build.add_argument("--run-id", required=True)
    build.add_argument("--output", type=Path, required=True)
    train = commands.add_parser(
        "train", help="실제 패널의 단일 시간 holdout 모델 비교 (analysis 환경 필요)"
    )
    train.add_argument("--bundle", type=Path, required=True)
    train.add_argument("--test-start", required=True, help="YYYY-MM")
    train.add_argument("--test-end", required=True, help="YYYY-MM")
    train.add_argument("--horizon", type=int, choices=[6, 12, 24], default=24)
    train.add_argument("--reporting-lag", type=int, default=1, help="라벨 공표 지연 가정, 개월")
    train.add_argument(
        "--rolling-folds",
        type=int,
        default=0,
        help="0이면 생략. 2~20회 요청 중 시험 이전 성숙 라벨·최소 학습 월을 갖춘 구간만 검증",
    )
    train.add_argument("--rolling-months", type=int, default=6, help="각 검증 구간 길이, 2~24개월")
    train.add_argument("--run-id", required=True)
    train.add_argument("--output", type=Path, required=True)
    train.add_argument("--topic-tokenizer", choices=["regex", "kiwi"], default="regex")
    train.add_argument(
        "--news-files",
        type=Path,
        nargs="+",
        help="뉴스 집계에 사용한 동일한 export 전체; 토픽은 각 학습 구간에서만 적합",
    )
    train.add_argument(
        "--feature-ablation",
        action="store_true",
        help="원 변수 S0와 파생 변수 B0를 같은 표본에서 비교",
    )
    train.add_argument(
        "--origin-start", help="학습·평가 예측 기준 월의 시작 YYYY-MM; 시차는 전체 패널로 계산"
    )
    train.add_argument(
        "--youtube-features",
        action="store_true",
        help="B1에 YouTube 댓글 미검증 감성 대리 지표를 더한 Y1 보조 비교 (rolling 제외)",
    )
    train.add_argument(
        "--cluster-feature",
        action="store_true",
        help="각 학습 구간까지로 적합한 구 유형 원-핫을 B0에 더한 B0c 탐색 비교",
    )
    train.add_argument(
        "--policy-events",
        type=Path,
        help="공식 출처 정책 이벤트 CSV; policy_gap·최근 방향을 B0에 더한 B0p 탐색 비교",
    )
    train.add_argument(
        "--opinion-only",
        action="store_true",
        help="구 더미만 G0, 뉴스만 N, YouTube만 Yo 변수군을 더한 탐색 비교",
    )
    train.add_argument(
        "--news-attention-feature",
        action="store_true",
        help="구 기사 수의 직전 12개월 평균 대비 로그 비율을 B0에 더한 B0v 탐색 비교",
    )
    train.add_argument(
        "--gangnam-spillover-feature",
        action="store_true",
        help="강남·서초·송파 평균 6·12개월 변동률을 B0에 더한 B0g 탐색 비교",
    )
    analyze = commands.add_parser("analyze", help="저장된 실험의 EDA·회귀 진단·블록 CI·구 군집")
    analyze.add_argument("--bundle", type=Path, required=True)
    analyze.add_argument("--run-id", required=True)
    analyze.add_argument("--output", type=Path, required=True)
    analyze.add_argument("--topic-tokenizer", choices=["regex", "kiwi"], default="regex")
    analyze.add_argument(
        "--news-files",
        type=Path,
        nargs="+",
        help="토픽 학습에 사용할 로컬 공식 뉴스 export (원문은 공개 결과에 미포함)",
    )
    news = commands.add_parser(
        "import-news", help="공식 뉴스 export를 명시적 조회 기간의 패널에 연결"
    )
    news.add_argument("--bundle", type=Path, required=True)
    news.add_argument("--files", type=Path, nargs="+", required=True)
    news.add_argument(
        "--coverage-start", required=True, help="기사 최솟값이 아닌 실제 조회 시작 YYYY-MM"
    )
    news.add_argument("--coverage-end", required=True, help="실제 조회 종료 YYYY-MM")
    news.add_argument(
        "--allow-unvalidated-direction",
        action="store_true",
        help="미검증 가격 방향 사전의 탐색 점수를 허용; 검증된 감성 아님",
    )
    news.add_argument("--run-id", required=True)
    news.add_argument("--output", type=Path, required=True)
    score = commands.add_parser(
        "score-youtube", help="수집 댓글에 고정 다국어 감성 모델 추론 후 월 집계 (sentiment 환경)"
    )
    score.add_argument("--corpus", type=Path, default=Path("data/raw/youtube-study-v2"))
    score.add_argument("--output", type=Path, default=Path("data/processed/youtube-sentiment-v1"))
    score.add_argument("--start", default="2020-01", help="집계 시작 월 YYYY-MM")
    score.add_argument("--end", default="2026-10", help="집계 종료 월 YYYY-MM")
    score.add_argument("--batch-size", type=int, default=64)
    import_youtube = commands.add_parser(
        "import-youtube", help="YouTube 월 감성 지수를 패널의 모든 구 행에 연결"
    )
    import_youtube.add_argument("--bundle", type=Path, required=True)
    import_youtube.add_argument("--index", type=Path, required=True, help="monthly_index.csv")
    import_youtube.add_argument("--summary", type=Path, required=True, help="summary.json")
    import_youtube.add_argument("--run-id", required=True)
    import_youtube.add_argument("--output", type=Path, required=True)
    youtube = commands.add_parser(
        "fetch-youtube", help="선택 영상의 상위 댓글을 제한된 페이지로 수집"
    )
    youtube.add_argument("--video-id", required=True)
    youtube.add_argument("--max-pages", type=int, default=2)
    youtube.add_argument("--output", type=Path)
    corpus = commands.add_parser(
        "collect-youtube", help="기간별 공개 영상과 댓글을 재개 가능하게 수집"
    )
    corpus.add_argument("--start", default="2020-01", help="영상 게시 시작 월 YYYY-MM")
    corpus.add_argument("--end", default="2026-10", help="영상 게시 종료 월 YYYY-MM")
    corpus.add_argument("--query", nargs="+", default=["서울 아파트 집값", "부동산 전망"])
    corpus.add_argument("--max-channels", type=int, default=20)
    corpus.add_argument("--videos-per-query", type=int, default=5)
    corpus.add_argument("--comment-pages", type=int, default=2)
    corpus.add_argument(
        "--channel-selection", choices=["first_seen", "training_coverage"], default="first_seen"
    )
    corpus.add_argument("--cohort-cutoff", default="2022-05")
    corpus.add_argument("--exclude-news-publishers", action="store_true")
    corpus.add_argument("--output", type=Path, default=Path("data/raw/youtube-study"))
    purge = commands.add_parser("purge-youtube", help="수집한 YouTube 원문의 만료 파일 확인·삭제")
    purge.add_argument("--output", type=Path, default=Path("data/raw/youtube-study"))
    purge.add_argument("--apply", action="store_true", help="확인한 만료 파일을 실제로 삭제")
    history = commands.add_parser(
        "collect-history", help="서울 구별 매매·전월세 이력을 캐시하며 수집"
    )
    history.add_argument("--start", required=True, help="YYYYMM")
    history.add_argument("--end", required=True, help="YYYYMM")
    history.add_argument("--gu", nargs="+", help="기본: 서울 25개 구 전체")
    history.add_argument("--sale-service", choices=["basic", "detailed"], default="detailed")
    history.add_argument("--workers", type=int, default=3)
    history.add_argument("--output", type=Path, default=Path("data/raw/history"))
    history_build = commands.add_parser(
        "build-history", help="구별 이력 캐시를 메모리에 나눠 올려 패널 집계"
    )
    history_build.add_argument("--history", type=Path, required=True)
    history_build.add_argument("--rates", type=Path, required=True)
    history_build.add_argument("--start", required=True, help="YYYYMM")
    history_build.add_argument("--end", required=True, help="YYYYMM")
    history_build.add_argument("--min-area", type=float, default=60)
    history_build.add_argument("--max-area", type=float, default=85)
    history_build.add_argument("--min-trades", type=int, default=5)
    history_build.add_argument(
        "--allow-incomplete", action="store_true", help="누락을 명시한 탐색 전용 패널; 학습 불가"
    )
    history_build.add_argument("--run-id", required=True)
    history_build.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "sources":
            rows = source_status()
            print(
                json.dumps(rows, ensure_ascii=False, indent=2)
                if args.json
                else pd.DataFrame(rows)[["name", "access", "credential"]].to_string(index=False)
            )
        elif args.command == "import-panel":
            _import_panel(args)
        elif args.command == "build-panel":
            _build_panel(args)
        elif args.command == "train":
            _train(args)
        elif args.command == "analyze":
            _analyze(args)
        elif args.command == "import-news":
            _import_news(args)
        elif args.command == "score-youtube":
            _score_youtube(args)
        elif args.command == "import-youtube":
            _import_youtube(args)
        elif args.command == "fetch-youtube":
            _youtube(args)
        elif args.command == "collect-youtube":
            _youtube_corpus(args)
        elif args.command == "purge-youtube":
            _youtube_purge(args)
        elif args.command == "collect-history":
            _history_collect(args)
        elif args.command == "build-history":
            _history_build(args)
        else:
            _collect(args)
    except (ValueError, FileExistsError, OSError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
