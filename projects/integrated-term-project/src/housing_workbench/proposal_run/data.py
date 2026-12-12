"""00 문제 정의와 01 수집·결합. 원자료에서 구×월 패널을 다시 만든다(v1 함수 그대로)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.artifacts import validate_panel
from housing_workbench.experiments import POLICY_DIRECTIONS, validate_policy_events
from housing_workbench.history import build_history_panel
from housing_workbench.news import aggregate_news, read_news
from housing_workbench.proposal_run import config


def stage_problem(ctx: dict, out: Path) -> dict:
    """§2 as fixed before the run: decision, questions, KPI, target and evaluation design."""
    return {
        "nature": "결과를 이미 본 뒤의 재현 실행입니다. 확증 결과가 아니며 v1과 다르면 차이와 이유를 적습니다.",
        "decision_maker": "서울에서 집을 구하는 신혼부부",
        "decision": "관심 구의 아파트를 지금 매수할지, 전세로 2년 거주한 뒤 매수할지",
        "cadence": "매수 준비 기간 동안 월 1회 점검",
        "research_questions": [
            {
                "id": "RQ1",
                "question": "뉴스 논조가 낙관적이었던 시점과 비관적이었던 시점에 매수한 경우 이후 2년 변동률이 다른가",
                "h1": "두 집단의 평균 2년 변동률이 다르다",
                "method": "Welch t, 평균 차이 95% CI, Cohen's d, Shapiro·Levene, Mann–Whitney, 24개월 블록 CI",
                "criterion": "α = 0.05, |d| ≥ 0.2",
            },
            {
                "id": "RQ2",
                "question": "가격·전세가율·금리 등 여론 없는 변수에 뉴스(·유튜브) 여론을 더하면 오차가 줄어드는가",
                "h1": "여론 변수를 더한 모델의 MAE가 더 낮다",
                "method": "추가 전후 MAE 차이의 블록 부트스트랩 95% CI",
                "criterion": "CI 상한 < 0",
            },
            {
                "id": "RQ3",
                "question": "뉴스와 가격의 관계는 구 유형마다 다른가",
                "h1": "구 유형에 따라 뉴스 계수와 예측 오차가 다르다",
                "method": "유형별 계수 비교, 유형 × 뉴스 상호작용 결합 Wald 검정",
                "criterion": "α = 0.05",
            },
        ],
        "kpi": "모델 판단대로 매수·전세를 정했을 때의 2년 뒤 결과가 '전세가율이 높으면 매수'라는 통념보다 좋다(사후 검증)",
        "analysis_metrics": ["MAE(주)", "RMSE", "R²", "매수 유리 판정의 정밀도·재현율"],
        "problem_type": "회귀(예측값을 비용 기준과 비교해 매수 유리 여부로 변환)",
        "target": "구별 24개월 뒤 면적당 매매가격 변동률(%) = 100 × (원점 24개월 뒤 중위 면적당 가격 / 원점 가격 − 1). 관측된 가격만 정답",
        "success_criteria": [
            "앙상블 모델의 MAE가 선형회귀보다 낮다",
            "여론 변수를 더했을 때 MAE 차이의 95% CI가 0을 포함하지 않는다(상한 < 0)",
        ],
        "evaluation": {
            "train_origins": "2014-01–2019-11 (공표 지연 1개월 가정, 정답이 시험 시작 전에 공표된 행)",
            "test_origins": f"{config.TEST_START}–{config.TEST_END}",
            "gap_months": config.HORIZON,
            "random_split": False,
            "rolling": f"학습 안 시간순 확장창 {config.ROLLING_FOLDS}구간, 구간당 {config.ROLLING_MONTHS}개월",
            "baselines": [
                "과거 평균 변동률",
                "직전 2년 변동률 지속",
                "선형회귀",
                "랜덤포레스트",
                "XGBoost",
            ],
            "feature_groups": {
                "B0": "기준 = 여론이 아닌 기획안 변수 전부(가격·건축 연수·전세가율·변동률·거래·금리·정책 경과·구 유형·금리 국면×전세가율)",
                "B1": "+뉴스 = 기준 + 논조 지수·기사 수",
                "B2": "+뉴스·토픽 = +뉴스 + LDA 토픽 비중",
                "Y1": "유튜브 보조(2020년 이후, 6·12개월) = +뉴스 + 유튜브 댓글 지수",
            },
        },
        "plan_changes": [
            "결측 가격: 특성은 직전 관측 월 값으로 채우고 결측 표시를 붙임(목표는 보간하지 않음)",
            "MNAR 진단: 결측 ~ 직전 6개월 변동률 + 금리 국면 로지스틱, 하락기·상승기 결측률",
            "이상치: 구·면적대별 그룹 IQR 밖 거래 수 보고(제외하지 않고 중위값 사용)",
            "품질 5대 기준 점수",
            "탐색 분석 정적 PNG",
        ],
        "unavoidable_differences": [
            "LLM 논조 라벨: 사람 2인 300건 κ 조건을 확인할 수 없어 기획안의 대체 규칙대로 사전(lexicon) 논조만 사용",
            "유튜브: 원본 댓글을 지워 월 집계만 사용(댓글 단위 전처리 불가)",
            "정정 신고: 받은 실거래 자료가 현재 시점 스냅숏이라 정정 이력 없음",
        ],
        "seed": config.SEED,
    }


def _news_pipeline():
    """Load the v1 export verifier from scripts/news_pipeline.py without copying it."""
    spec = importlib.util.spec_from_file_location("news_pipeline", config.NEWS_PIPELINE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _latest(provenance: dict) -> str:
    times = [
        pd.Timestamp(item["collected_at"])
        for key in ("sale", "rent", "rates")
        for item in provenance[key]
    ]
    times = [t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC") for t in times]
    return max(times).isoformat()


def load_news(news_dir: Path) -> tuple[pd.DataFrame, dict]:
    """Verified BigKinds exports → deduplicated title records (kept in memory only)."""
    files, inventory = _news_pipeline().verified_exports(
        news_dir, config.NEWS_START, config.NEWS_END
    )
    frames = [read_news(path) for path in files]
    for path, frame in zip(files, frames, strict=True):
        sidecar = json.loads(path.with_suffix(".json").read_text())
        if sidecar.get("source") == "BigKinds authenticated official UI export":
            first, last = (
                datetime.strptime(sidecar[key], "%Y%m%d").date().isoformat()
                for key in ("start", "end")
            )
            if not frame.published_at.between(first, last).all():
                raise ValueError("뉴스 기사 날짜가 검증된 파일의 조회 기간을 벗어납니다.")
    articles = pd.concat(frames, ignore_index=True)
    distinct = articles.drop_duplicates(
        subset=["article_id", "published_at", "publisher", "title", "gu_mentions", "manual_tone"]
    )
    if distinct.article_id.duplicated().any():
        raise ValueError("뉴스 파일 간 같은 식별자에 서로 다른 기사가 있습니다.")
    before = len(articles)
    articles = articles.drop_duplicates("article_id").drop_duplicates(["published_at", "title"])
    quality = [frame.attrs.get("quality", {}) for frame in frames]
    summary = {
        "verified_files": inventory["verified_files"],
        "query": inventory["query"],
        "export_rows": int(sum(item.get("export_rows", 0) for item in quality)),
        "after_provider_exclusions": int(
            sum(item.get("after_provider_exclusions", 0) for item in quality)
        ),
        "normalized_per_file": int(before),
        "articles_after_dedup": int(len(articles)),
        "cross_file_duplicates_removed": int(before - len(articles)),
    }
    return articles, summary


def load_youtube(directory: Path) -> tuple[pd.DataFrame, dict]:
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    path = directory / "monthly_index.csv"
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != summary["files"]["monthly_index.csv"]["sha256"]
    ):
        raise ValueError("유튜브 월 지수 checksum이 summary와 다릅니다.")
    index = pd.read_csv(path, dtype={"month": str})
    if list(index.columns) != ["month", *config.YOUTUBE_COLUMNS]:
        raise ValueError("유튜브 월 지수 열이 예상과 다릅니다.")
    return index, summary


def compare_with_v1(panel: pd.DataFrame, path: Path) -> dict:
    """Column-by-column comparison with the v1 news panel (same raw inputs expected)."""
    if not path.exists():
        return {"status": "v1_panel_not_found"}
    v1 = pd.read_csv(path, dtype={"gu_code": str}).sort_values(["gu_code", "month"])
    mine = panel.sort_values(["gu_code", "month"]).reset_index(drop=True)
    v1 = v1.reset_index(drop=True)
    if len(v1) != len(mine) or not v1[["gu_code", "month"]].equals(mine[["gu_code", "month"]]):
        return {"status": "different_keys", "v1_rows": len(v1), "rows": len(mine)}
    mismatched = []
    for column in v1.columns:
        if column not in mine:
            mismatched.append(column)
            continue
        left, right = v1[column], mine[column]
        if pd.api.types.is_numeric_dtype(left) and pd.api.types.is_numeric_dtype(right):
            same = np.allclose(left.astype(float), right.astype(float), equal_nan=True)
        else:
            same = left.astype(str).str.lower().equals(right.astype(str).str.lower())
        if not same:
            mismatched.append(column)
    return {
        "status": "identical" if not mismatched else "different",
        "columns_compared": len(v1.columns),
        "mismatched_columns": mismatched,
        "source": str(path.relative_to(config.ROOT))
        if path.is_relative_to(config.ROOT)
        else path.name,
    }


def stage_data(ctx: dict, out: Path) -> dict:
    """Trades + rates → panel; verified news → district tone; YouTube months; policy events."""
    panel, quality_by_gu, provenance = build_history_panel(
        config.HISTORY_DIR, config.RATES_PATH, start=config.PANEL_START, end=config.PANEL_END
    )
    if not provenance["completeness"]["complete"]:
        raise ValueError("미수집 구·월이 있습니다. 완전한 실거래 이력이 필요합니다.")
    data_as_of = _latest(provenance)
    as_of_month = str(pd.Timestamp(data_as_of).tz_localize(None).to_period("M"))
    months = pd.period_range(panel.month.min(), panel.month.max(), freq="M").astype(str).tolist()

    articles, news_summary = load_news(config.NEWS_DIR)
    aggregation = aggregate_news(articles, months, accept_unvalidated=True)
    news = pd.DataFrame(aggregation["rows"]).drop(columns="gu")
    panel = panel.drop(columns=[c for c in news if c not in ("gu_code", "month") and c in panel])
    panel = validate_panel(
        panel.merge(news, on=["gu_code", "month"], how="left", validate="one_to_one")
    )
    v1_check = compare_with_v1(panel, config.V1_PANEL)

    youtube, youtube_summary = load_youtube(config.YOUTUBE_DIR)
    panel = panel.merge(youtube, on="month", how="left", validate="many_to_one")
    panel["yt_available"] = panel.yt_available.fillna(0).astype(int)
    panel["yt_comment_count"] = panel.yt_comment_count.fillna(0).astype(int)
    panel = validate_panel(panel)

    events = validate_policy_events(
        pd.read_csv(config.POLICY_PATH, dtype=str, keep_default_na=False)
    )
    ctx.update(
        panel=panel,
        articles=articles[["article_id", "month", "title"]],
        events=events,
        as_of_month=as_of_month,
        quality_by_gu=quality_by_gu,
        news_summary=news_summary,
    )

    def total(kind: str, key: str) -> int:
        return int(sum(item[kind].get(key, 0) for item in quality_by_gu.values()))

    fallback = panel.used_seoul_fallback.astype(str).str.lower().eq("true")
    yt_months = youtube.loc[youtube.month.between("2020-01", panel.month.max())]
    return {
        "sources": [
            {"name": "국토교통부 아파트 매매 실거래(상세)", "unit": "구 × 계약월 조회 스냅숏"},
            {"name": "국토교통부 아파트 전월세 실거래", "unit": "구 × 계약월 조회 스냅숏"},
            {"name": "한국은행 ECOS 기준금리", "unit": "월"},
            {"name": "빅카인즈 회원 다운로드(제목·날짜·매체)", "unit": "기사"},
            {"name": "유튜브 댓글 월 논조 집계(원문 삭제, 집계만)", "unit": "월"},
            {"name": "정책 발표 목록(국토부·정책브리핑)", "unit": "발표"},
        ],
        "data_as_of": data_as_of,
        "as_of_month": as_of_month,
        "panel": {
            "rows": len(panel),
            "districts": int(panel.gu_code.nunique()),
            "months": int(panel.month.nunique()),
            "first_month": str(panel.month.min()),
            "last_month": str(panel.month.max()),
            "price_observed_rows": int(panel.price_per_m2.notna().sum()),
            "price_missing_rows": int(panel.missing_price.sum()),
            "key": "구 코드 × 월",
        },
        "trades": {
            "sale_input_rows": total("sale", "input_rows"),
            "sale_canceled": total("sale", "canceled"),
            "sale_direct": total("sale", "direct"),
            "sale_outside_60_85m2": total("sale", "outside_area"),
            "sale_accepted": total("sale", "accepted_rows"),
            "rent_input_rows": total("rent", "input_rows"),
            "rent_monthly_rent": total("rent", "monthly_rent"),
            "rent_outside_60_85m2": total("rent", "outside_area"),
            "rent_accepted_jeonse": total("rent", "accepted_rows"),
            "snapshot_jobs": provenance["completeness"]["expected_jobs"],
            "area_m2": "60 이상 85 미만",
            "min_trades_for_price": 5,
        },
        "rates": {
            "months": int(panel.base_rate.notna().groupby(panel.month).any().sum()),
            "min_pct": float(panel.base_rate.min()),
            "max_pct": float(panel.base_rate.max()),
        },
        "news": {
            **news_summary,
            "articles_in_coverage": aggregation["article_count"],
            "scored_articles": aggregation["scored_article_count"],
            "scored_share": aggregation["scored_article_share"],
            "district_scope_share": float(1 - fallback.mean()),
            "seoul_fallback_share": float(fallback.mean()),
            "fallback_rule": "구 이름이 제목에 나온 기사가 월 10건 미만이면 서울 전체 논조 사용",
            "tone_method": aggregation["tone_method"],
        },
        "youtube": {
            "measurement": youtube_summary.get("measurement"),
            "months_2020_on": int(len(yt_months)),
            "months_available": int(yt_months.yt_available.sum()),
            "comments_counted": int(yt_months.yt_comment_count.sum()),
            "first_month": str(yt_months.month.min()),
            "last_month": str(yt_months.month.max()),
            "broadcast": "같은 월 값을 25개 구 행에 연결(구별 측정 아님)",
        },
        "policy": {
            "events": len(events),
            "directions": {
                name: int(events.direction.eq(name).sum()) for name in POLICY_DIRECTIONS
            },
            "first_announced": events.announced_date.min().strftime("%Y-%m-%d"),
            "last_announced": events.announced_date.max().strftime("%Y-%m-%d"),
        },
        "v1_panel_check": v1_check,
    }
