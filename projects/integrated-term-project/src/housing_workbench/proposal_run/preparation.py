"""03 탐색 분석, 04 변수, 05 텍스트."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.diagnostics import _target_eda
from housing_workbench.experiments import (
    POLICY_COLUMNS,
    RATE_REGIME_COLUMNS,
    policy_features,
    rate_regime_features,
)
from housing_workbench.news import LEXICON_PATH, fit_news_topics
from housing_workbench.proposal_run import config, figures
from housing_workbench.proposal_run.modeling import get_clusters, holdout_train_end
from housing_workbench.proposal_run.quality import price_features
from housing_workbench.proposal_s5 import box_stats, leakage_check
from housing_workbench.validation import holdout_masks, price_labels

FEATURE_DEFINITIONS = {
    "price_per_m2": (
        "구별 60–85㎡ 매매 중위 면적당 가격(만원/㎡)",
        "원점 월 t, 결측이면 직전 관측 월",
    ),
    "bldg_age": ("거래 아파트 평균 건축 연수(년)", "원점 월 t, 결측이면 직전 관측 월"),
    "jeonse_ratio": (
        "전세 중위 면적당 보증금 ÷ 매매 중위 면적당 가격",
        "원점 월 t, 두 값 각각 직전 관측 월로 채움",
    ),
    "ret_6m": ("직전 6개월 가격 변동률(%)", "t와 t−6 가격(채운 값)"),
    "ret_12m": ("직전 12개월 가격 변동률(%)", "t와 t−12 가격(채운 값)"),
    "trade_cnt": ("월 매매 거래 건수(60–85㎡)", "원점 월 t, 현재 스냅숏 기준"),
    "base_rate": ("한국은행 기준금리(%)", "원점 월 t"),
    "rate_chg": ("기준금리 12개월 변동 폭(%p)", "t와 t−12"),
    "policy_gap": ("최근 정책 발표 후 경과 개월", "t보다 이른 달에 발표된 가장 최근 정책"),
    "policy_dir_*": ("그 정책의 방향(강화·완화·공급) 원-핫", "같은 정책"),
    "rr_hike, rr_cut": ("금리 국면(기준금리 t − t−6 부호, 동결기 기준)", "t와 t−6"),
    "rr_*_x_jeonse": ("금리 국면 × 전세가율", "t"),
    "cf_flag": ("직전 관측 월 값으로 채운 입력이 있는 행 표시", "t, t−6, t−12"),
    "gu_type_k": ("구 유형 원-핫(07 군집, 학습 기간으로만 적합)", "학습 원점 마지막 월까지"),
    "news_tone, news_count": (
        "방향 사전 논조 지수와 구 기사 수(10건 미만이면 서울 논조)",
        "원점 월 t의 기사",
    ),
    "topic_k_share": (
        "LDA 토픽 월평균 비중(마지막 토픽 기준)",
        "학습 원점 마지막 월까지의 제목으로 적합",
    ),
}
FILLED_COLUMNS = ["price_per_m2", "bldg_age", "jeonse_ratio", "ret_6m", "ret_12m", "cf_flag"]


def build_feature_frame(panel: pd.DataFrame, events: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Labels from observed prices; features from carried-forward prices, policy and rates."""
    frame = price_labels(panel, horizon, config.REPORTING_LAG)
    features = price_features(panel)[["gu_code", "month", *FILLED_COLUMNS]]
    frame = frame.drop(columns=[c for c in FILLED_COLUMNS if c in frame]).merge(
        features, on=["gu_code", "month"], how="left", validate="one_to_one"
    )
    frame[POLICY_COLUMNS] = policy_features(frame.month, events)
    frame[RATE_REGIME_COLUMNS] = rate_regime_features(frame)
    return frame


def _observed_targets(panel: pd.DataFrame, as_of_month: str) -> pd.DataFrame:
    frame = price_labels(panel, config.HORIZON, config.REPORTING_LAG)
    return frame.loc[frame.target.notna() & frame.label_available_month.le(as_of_month)].copy()


def stage_eda(ctx: dict, out: Path) -> dict:
    panel, as_of = ctx["panel"], ctx["as_of_month"]
    font = figures.setup()
    frame = price_labels(panel, config.HORIZON, config.REPORTING_LAG)
    eda = _target_eda(frame, as_of)
    observed = _observed_targets(panel, as_of)
    files = figures.target_distribution(observed, out)
    scatter_columns = {
        "jeonse_ratio": "전세가율",
        "base_rate": "기준금리(%)",
        "news_tone": "뉴스 논조 지수",
    }
    files.append(figures.scatter(observed, scatter_columns, out))
    columns = [
        "target",
        "price_per_m2",
        "jeonse_ratio",
        "base_rate",
        "rate_chg",
        "ret_6m",
        "ret_12m",
        "trade_cnt",
        "bldg_age",
        "news_tone",
        "news_count",
    ]
    matrix = observed[columns].corr(method="spearman")
    files.append(figures.heatmap(matrix, out))
    clusters = get_clusters(ctx)
    box, box_frame = box_stats(panel, clusters["assignments"])
    by_type = {name: rows.target for name, rows in box_frame.groupby("cluster_name")}
    files.append(
        figures.boxplot(by_type, "구 유형별 24개월 변동률", "구 유형", out / "box_gu_type.png")
    )
    order = ["인상기", "동결기", "인하기"]
    by_regime = {k: box_frame.loc[box_frame.rate_regime.eq(k), "target"] for k in order}
    files.append(
        figures.boxplot(
            {k: v for k, v in by_regime.items() if len(v)},
            "금리 국면별 24개월 변동률",
            "금리 국면(기준금리 6개월 변화 부호)",
            out / "box_rate_regime.png",
        )
    )
    eda.pop("histogram", None)
    return {
        "scope": "정답이 자료 기준 월까지 공표된 구·월(관측 가격만)",
        "target": eda,
        "spearman_matrix": {
            row: {col: (None if pd.isna(v) else float(v)) for col, v in values.items()}
            for row, values in matrix.to_dict(orient="index").items()
        },
        "boxplots": box,
        "box_note": "구 유형은 07단계와 같은 군집(학습 원점 마지막 월까지 적합)입니다.",
        "figures": files,
        "font": font,
    }


def _truncation_check(panel: pd.DataFrame) -> dict:
    """Features at month m recomputed from the panel cut at m must equal the full-panel values."""
    full = price_features(panel).set_index(["gu_code", "month"])
    columns = ["price_per_m2", "bldg_age", "jeonse_ratio", "ret_6m", "ret_12m", "cf_flag"]
    mismatched = 0
    months = sorted(panel.month.unique())
    for month in months:
        cut = price_features(panel.loc[panel.month.le(month)])
        cut = cut.loc[cut.month.eq(month)].set_index(["gu_code", "month"])[columns]
        if not np.allclose(
            cut.to_numpy(float), full.loc[cut.index, columns].to_numpy(float), equal_nan=True
        ):
            mismatched += 1
    return {
        "months_checked": len(months),
        "mismatching_months": mismatched,
        "passed": mismatched == 0,
    }


def stage_features(ctx: dict, out: Path) -> dict:
    panel, as_of = ctx["panel"], ctx["as_of_month"]
    frame = build_feature_frame(panel, ctx["events"], config.HORIZON)
    ctx["features"] = frame
    train_mask, test_mask = holdout_masks(
        frame, config.TEST_START, config.TEST_END, as_of_month=as_of
    )
    raw = price_labels(panel, config.HORIZON, config.REPORTING_LAG)
    columns = [
        *config.PRICE_COLUMNS,
        *config.RATE_COLUMNS,
        *POLICY_COLUMNS,
        *RATE_REGIME_COLUMNS,
        "cf_flag",
    ]
    missing = []
    for column in columns:
        entry = {"feature": column, "missing_all_rows": int(frame[column].isna().sum())}
        if column in raw and column in FILLED_COLUMNS:
            entry["missing_before_fill"] = int(raw[column].isna().sum())
        entry["missing_train"] = int(frame.loc[train_mask, column].isna().sum())
        entry["missing_test"] = int(frame.loc[test_mask, column].isna().sum())
        missing.append(entry)
    train = frame.loc[train_mask, columns]
    summary = [
        {
            "feature": column,
            "mean": float(train[column].mean()),
            "sd": float(train[column].std()),
            "min": float(train[column].min()),
            "max": float(train[column].max()),
        }
        for column in columns
        if train[column].notna().any()
    ]
    return {
        "definitions": {
            k: {"meaning": v[0], "information_time": v[1]} for k, v in FEATURE_DEFINITIONS.items()
        },
        "holdout": {
            "train_rows": int(train_mask.sum()),
            "test_rows": int(test_mask.sum()),
            "train_end": holdout_train_end(panel, as_of),
            "test_window": [config.TEST_START, config.TEST_END],
        },
        "missing": missing,
        "train_summary": summary,
        "cf_rows": {
            "all": int(frame.cf_flag.sum()),
            "train": int(frame.loc[train_mask, "cf_flag"].sum()),
            "test": int(frame.loc[test_mask, "cf_flag"].sum()),
        },
        "leakage_checks": {
            "carry_forward_truncation": _truncation_check(panel),
            "rate_regime_truncation": leakage_check(panel),
            "policy_rule": "정책 경과는 원점 월보다 이른 달에 발표된 정책만 사용(experiments.policy_features)",
            "remaining_imputation": "앞쪽 결측(첫 관측 전, 첫 정책 전)은 학습 구간 중앙값과 결측 표시로 대체",
        },
    }


def stage_text(ctx: dict, out: Path) -> dict:
    panel, articles = ctx["panel"], ctx["articles"]
    train_end = holdout_train_end(panel, ctx["as_of_month"])
    fit = fit_news_topics(articles, train_end, seed=config.SEED, tokenizer="kiwi")
    ctx["topic_fit"] = fit
    lexicon = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
    seoul = panel.groupby("month").news_tone.mean()
    city = panel.drop_duplicates("month").set_index("month")
    result = {
        "lexicon": {
            "name": lexicon.get("name"),
            "positive_terms": len(lexicon["positive"]),
            "negative_terms": len(lexicon["negative"]),
            "score": "(긍정 단어 수 − 부정 단어 수) / (긍정 + 부정), 단어가 없으면 점수 없음",
            "validated": False,
        },
        "llm_labels": "사용하지 않음(사람 2인 300건 κ 조건 확인 불가 → 기획안 대체 규칙대로 사전만)",
        "tone_index": {
            "seoul_monthly_months": int(seoul.notna().sum()),
            "positive_months": int(seoul.gt(0).sum()),
            "negative_months": int(seoul.lt(0).sum()),
            "zero_months": int(seoul.eq(0).sum()),
            "mean": float(seoul.mean()),
            "sd": float(seoul.std()),
            "seoul_articles_per_month_median": float(city.seoul_count.median()),
        },
        "topics": {
            key: fit.get(key)
            for key in (
                "status",
                "training_end",
                "training_articles",
                "eligible_training_articles",
                "vocabulary_size",
                "n_topics",
                "seed",
                "text_processor",
                "sampling",
                "lda_settings",
            )
        },  # fmt: skip
    }
    if fit.get("status") == "ok":
        monthly = pd.DataFrame(fit["monthly_topic_shares"]).set_index("month").sort_index()
        monthly.to_csv(out / "monthly_topic_shares.csv")
        yearly = monthly.groupby(monthly.index.str[:4]).mean()
        result["topics"].update(
            tfidf_terms=[item["term"] for item in fit["tfidf_terms"]],
            topic_terms=fit["topics"],
            share_by_year={
                year: {k: float(v) for k, v in row.items()} for year, row in yearly.iterrows()
            },
        )
        figures.setup()
        result["figures"] = [figures.topic_shares(monthly, train_end, out)]
    return result
