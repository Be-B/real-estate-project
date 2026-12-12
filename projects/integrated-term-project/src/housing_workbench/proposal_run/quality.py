"""02 품질·전처리: 직전 관측 월 채우기, MNAR 진단, 그룹 IQR 이상치, 품질 5대 기준."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.artifacts import validate_panel
from housing_workbench.diagnostics import _json_safe
from housing_workbench.experiments import rate_regime_features
from housing_workbench.panel import _number
from housing_workbench.proposal_run import config
from housing_workbench.validation import price_labels

FILL_COLUMNS = ["price_per_m2", "jeonse_per_m2", "bldg_age"]
AREA_BANDS = [
    (0, 60, "60㎡ 미만"),
    (60, 85, "60–85㎡"),
    (85, 135, "85–135㎡"),
    (135, math.inf, "135㎡ 이상"),
]
IQR_MIN_GROUP = 4


def carry_forward(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Fill each column with the latest earlier observed month of the same district.

    Never looks ahead: a value at month t depends only on months ≤ t. Leading gaps stay
    missing. Adds ``<col>_filled`` (bool) and ``<col>_fill_gap`` (months since the value used).
    """
    out = frame.sort_values(["gu_code", "month"]).copy()
    ordinal = pd.Series(pd.PeriodIndex(out.month, freq="M").asi8, index=out.index, dtype=float)
    for column in columns:
        observed = out[column].notna()
        filled = out.groupby("gu_code")[column].ffill()
        last = ordinal.where(observed).groupby(out.gu_code).ffill()
        out[f"{column}_filled"] = ~observed & filled.notna()
        out[f"{column}_fill_gap"] = (ordinal - last).where(out[f"{column}_filled"], 0.0)
        out[column] = filled
    return out.loc[frame.index]


def _shifted(frame: pd.DataFrame, column: str, months: int) -> pd.Series:
    """Value of ``column`` at month t − months for the same district (NaN when absent)."""
    table = frame.set_index(["gu_code", "month"])[column]
    periods = pd.PeriodIndex(frame.month, freq="M")
    index = pd.MultiIndex.from_arrays([frame.gu_code, (periods - months).astype(str)])
    return pd.Series(table.reindex(index).to_numpy(), index=frame.index)


def price_features(panel: pd.DataFrame) -> pd.DataFrame:
    """Price-derived features from carried-forward inputs, keyed by gu_code and month.

    jeonse_ratio, ret_6m and ret_12m are recomputed from the filled series. ``cf_flag`` is 1
    when any input of the row (price, jeonse, age at t; price at t−6 or t−12) was filled.
    """
    filled = carry_forward(panel[["gu_code", "month", *FILL_COLUMNS]], FILL_COLUMNS)
    out = filled[["gu_code", "month"]].copy()
    out["price_per_m2"] = filled.price_per_m2
    out["bldg_age"] = filled.bldg_age
    out["jeonse_ratio"] = filled.jeonse_per_m2 / filled.price_per_m2
    flags = filled[[f"{c}_filled" for c in FILL_COLUMNS]].any(axis=1)
    for lag in (6, 12):
        out[f"ret_{lag}m"] = 100 * (filled.price_per_m2 / _shifted(filled, "price_per_m2", lag) - 1)
        lag_flag = _shifted(filled, "price_per_m2_filled", lag)
        flags = flags | lag_flag.astype("boolean").fillna(False).astype(bool)
    out["cf_flag"] = flags.astype(float)
    for column in FILL_COLUMNS:
        out[f"{column}_filled"] = filled[f"{column}_filled"]
        out[f"{column}_fill_gap"] = filled[f"{column}_fill_gap"]
    return out


def mnar_diagnostic(panel: pd.DataFrame) -> dict:
    """missing_price(t) ~ prior 6-month return (t−7→t−1, filled prices) + rate regime at t."""
    import statsmodels.api as sm
    from scipy import stats

    frame = panel[["gu_code", "month", "price_per_m2", "base_rate", "missing_price"]].copy()
    frame["jeonse_ratio"] = 0.0  # rate_regime_features needs the column; products unused here
    filled = carry_forward(frame, ["price_per_m2"])
    frame["prior_ret_6m"] = 100 * (
        _shifted(filled, "price_per_m2", 1) / _shifted(filled, "price_per_m2", 7) - 1
    )
    regimes = rate_regime_features(frame)[["rr_hike", "rr_cut"]]
    frame = frame.join(regimes)
    frame["missing"] = frame.missing_price.astype(bool).astype(float)
    sample = frame.dropna(subset=["prior_ret_6m", "rr_hike", "rr_cut"])
    result: dict = {
        "model": "logit P(가격 결측) = const + 직전 6개월 변동률 + 금리 인상기 + 금리 인하기 (동결기 기준)",
        "prior_return_definition": "직전 관측 월 값으로 채운 가격의 t−7 → t−1 변동률(%)",
        "rate_regime_definition": "기준금리 t − (t−6) 부호(> 0 인상기, < 0 인하기, 0 동결기)",
        "rows": len(sample),
        "missing_rows": int(sample.missing.sum()),
        "missing_share": float(sample.missing.mean()) if len(sample) else None,
    }
    if sample.missing.sum() < 5 or sample.missing.eq(1).all():
        result["status"] = "too_few_missing_rows"
    else:
        terms = [c for c in ("prior_ret_6m", "rr_hike", "rr_cut") if sample[c].nunique() > 1]
        # A regime with no (or only) missing rows separates perfectly and has no finite MLE;
        # it is merged into the reference (동결기) and recorded.
        separated = [
            c
            for c in ("rr_hike", "rr_cut")
            if c in terms and sample.missing[sample[c].eq(1)].nunique() < 2
        ]
        terms = [c for c in terms if c not in separated]
        dummies = [c for c in terms if c.startswith("rr_")]
        reference = ~sample[dummies].eq(1).any(axis=1)
        if dummies and sample.missing[reference].nunique() < 2:  # reference itself separates
            separated += dummies
            terms = [c for c in terms if c not in dummies]
        result["separation_merged_into_reference"] = separated
        design = sm.add_constant(sample[terms].astype(float), has_constant="add")
        groups = pd.factorize(sample.gu_code)[0]
        try:
            fitted = sm.Logit(sample.missing.to_numpy(), design).fit(
                disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": groups}
            )
            result["status"] = "computed"
            result["covariance"] = "구 단위 군집 강건 표준오차"
            result["coefficients"] = [
                {
                    "term": name,
                    "estimate": float(fitted.params[name]),
                    "odds_ratio": float(np.exp(fitted.params[name])),
                    "se": float(fitted.bse[name]),
                    "p_value": float(fitted.pvalues[name]),
                }
                for name in design.columns
            ]
            result["pseudo_r2"] = float(fitted.prsquared)
            result["converged"] = bool(fitted.mle_retvals.get("converged"))
        except (np.linalg.LinAlgError, ValueError) as error:
            result["status"] = f"logit_failed: {type(error).__name__}"
    phase = np.where(frame.prior_ret_6m.lt(0), "하락기", "상승기")
    phase = pd.Series(phase, index=frame.index).where(frame.prior_ret_6m.notna())
    rates = {}
    for name in ("하락기", "상승기"):
        rows = frame.loc[phase.eq(name)]
        rates[name] = {
            "rows": len(rows),
            "missing_rows": int(rows.missing.sum()),
            "missing_share": float(rows.missing.mean()) if len(rows) else None,
        }
    table = [[rates[n]["missing_rows"], rates[n]["rows"] - rates[n]["missing_rows"]] for n in rates]
    fisher = stats.fisher_exact(table) if all(sum(row) for row in table) else None
    result["market_phase"] = {
        "definition": "구별 직전 6개월 변동률 < 0이면 하락기, 아니면 상승기",
        "rates": rates,
        "fisher_odds_ratio": float(fisher[0]) if fisher else None,
        "fisher_p_value": float(fisher[1]) if fisher else None,
    }
    regime = np.select(
        [frame.rr_hike.eq(1), frame.rr_cut.eq(1), frame.rr_hike.eq(0) & frame.rr_cut.eq(0)],
        ["인상기", "인하기", "동결기"],
        default="",
    )
    result["rate_regime"] = {
        name: {
            "rows": int((regime == name).sum()),
            "missing_share": float(frame.missing[regime == name].mean())
            if (regime == name).any()
            else None,
        }
        for name in ("인상기", "동결기", "인하기")
    }
    years = frame.assign(year=frame.month.str[:4]).groupby("year").missing.sum()
    result["missing_rows_by_year"] = {str(k): int(v) for k, v in years.items() if v}
    result["note"] = (
        "결측 여부를 관측 변수로 설명하는 진단입니다. MNAR은 관측 자료로 증명할 수 없습니다."
    )
    return _json_safe(result)


def read_sale_trades(
    history_dir: Path, gu_codes: list[str], months: list[str]
) -> tuple[pd.DataFrame, dict]:
    """Sale trades after the v1 domain rules (canceled and direct deals dropped), all areas."""
    rows, raw_rows, duplicates, canceled, direct = [], 0, 0, 0, 0
    for gu in gu_codes:
        seen: set[str] = set()
        for month in months:
            payload = json.loads(
                (history_dir / "sale" / gu / f"{month.replace('-', '')}.json").read_text()
            )
            for row in payload["rows"]:
                raw_rows += 1
                identity = json.dumps(row, sort_keys=True, ensure_ascii=False)
                if identity in seen:
                    duplicates += 1
                seen.add(identity)
                if (
                    str(row.get("cdealType", "")).strip() in ("O", "Y", "1")
                    or str(row.get("cdealDay", "")).strip()
                ):
                    canceled += 1
                    continue
                if str(row.get("dealingGbn", "")).strip() == "직거래":
                    direct += 1
                    continue
                area = _number(row, "excluUseAr")
                rows.append((gu, month, area, _number(row, "dealAmount") / area))
    trades = pd.DataFrame(rows, columns=["gu_code", "month", "area", "unit_price"])
    return trades, {
        "raw_rows": raw_rows,
        "exact_duplicate_rows": duplicates,
        "canceled": canceled,
        "direct": direct,
        "kept": len(trades),
    }


def group_iqr_outliers(trades: pd.DataFrame) -> dict:
    """Count trades outside Q1 − 1.5·IQR or Q3 + 1.5·IQR within 구 × 면적대 × 계약월."""
    frame = trades.copy()
    frame["band"] = pd.cut(
        frame.area,
        [band[0] for band in AREA_BANDS] + [math.inf],
        right=False,
        labels=[band[2] for band in AREA_BANDS],
    )
    keys = ["gu_code", "band", "month"]
    grouped = frame.groupby(keys, observed=True).unit_price
    size = grouped.transform("size")
    q1, q3 = grouped.transform("quantile", 0.25), grouped.transform("quantile", 0.75)
    iqr = q3 - q1
    eligible = size.ge(IQR_MIN_GROUP)
    outside = eligible & (frame.unit_price.lt(q1 - 1.5 * iqr) | frame.unit_price.gt(q3 + 1.5 * iqr))
    frame["eligible"], frame["outside"] = eligible, outside
    bands = []
    for band, rows in frame.groupby("band", observed=True):
        bands.append(
            {
                "band": str(band),
                "trades": len(rows),
                "in_eligible_groups": int(rows.eligible.sum()),
                "outside_iqr": int(rows.outside.sum()),
                "outside_share": float(rows.outside.sum() / rows.eligible.sum())
                if rows.eligible.any()
                else None,
            }
        )
    return {
        "rule": "구 × 면적대 × 계약월 그룹에서 면적당 가격이 Q1 − 1.5·IQR 미만 또는 Q3 + 1.5·IQR 초과",
        "minimum_group_trades": IQR_MIN_GROUP,
        "treatment": "제외하지 않음. 패널은 60–85㎡ 그룹의 중위값을 써서 이상치 영향을 줄임(기획안 §3.3)",
        "trades": len(frame),
        "outside_iqr": int(frame.outside.sum()),
        "outside_share_of_eligible": float(frame.outside.sum() / frame.eligible.sum())
        if frame.eligible.any()
        else None,
        "bands": bands,
    }


def quality_scores(
    panel: pd.DataFrame,
    *,
    trade_audit: dict,
    news_summary: dict,
    as_of_month: str,
    youtube_months: tuple[int, int] | None = None,
) -> list[dict]:
    """Five 0..1 scores (완전성·유일성·유효성·일관성·적시성), each with its definition."""
    frame = validate_panel(panel)
    completeness = {
        column: float(frame[column].notna().mean())
        for column in ("price_per_m2", "jeonse_ratio", "base_rate", "news_tone")
    }
    news_before = news_summary.get("normalized_per_file", 0)
    news_dup = news_summary.get("cross_file_duplicates_removed", 0)
    uniqueness = {
        "panel_key_unique_share": float(1 - frame.duplicated(["gu_code", "month"]).mean()),
        "sale_rows_not_exact_duplicate": float(
            1 - trade_audit["exact_duplicate_rows"] / trade_audit["raw_rows"]
        )
        if trade_audit.get("raw_rows")
        else None,
        "news_rows_not_cross_file_duplicate": float(1 - news_dup / news_before)
        if news_before
        else None,
    }
    rules = {
        "price_per_m2 > 0": frame.price_per_m2.dropna().gt(0),
        "0 < jeonse_ratio ≤ 1": frame.jeonse_ratio.dropna().between(0, 1, inclusive="right"),
        "0 ≤ base_rate ≤ 10": frame.base_rate.dropna().between(0, 10),
        "−1 ≤ news_tone ≤ 1": frame.news_tone.dropna().between(-1, 1),
        "trade_cnt 0 이상 정수": frame.trade_cnt.dropna().pipe(lambda s: s.ge(0) & s.mod(1).eq(0)),
        "0 ≤ bldg_age ≤ 80": frame.bldg_age.dropna().between(0, 80)
        if "bldg_age" in frame
        else pd.Series(dtype=bool),
    }
    validity = {name: float(values.mean()) for name, values in rules.items() if len(values)}
    labels = price_labels(frame, config.HORIZON, config.REPORTING_LAG)
    both = (
        frame.jeonse_per_m2.notna() & frame.price_per_m2.notna()
        if "jeonse_per_m2" in frame
        else None
    )
    checks = {}
    if both is not None and both.any():
        ratio = frame.jeonse_per_m2 / frame.price_per_m2
        checks["jeonse_ratio = jeonse_per_m2 / price_per_m2"] = float(
            np.isclose(ratio[both], frame.jeonse_ratio[both]).mean()
        )
    if "target_ret_24m" in frame:
        checks["target_ret_24m = 가격으로 다시 계산한 정답"] = float(
            np.isclose(
                pd.to_numeric(frame.target_ret_24m).to_numpy(float),
                labels.target.to_numpy(float),
                equal_nan=True,
            ).mean()
        )
    if "ret_6m" in frame:
        checks["ret_6m = 가격으로 다시 계산한 값"] = float(
            np.isclose(
                frame.ret_6m.to_numpy(float), labels.ret_6m.to_numpy(float), equal_nan=True
            ).mean()
        )
    if {"news_count", "seoul_count"} <= set(frame):
        valid = frame.news_count.notna() & frame.seoul_count.notna()
        checks["구 기사 수 ≤ 서울 기사 수"] = float(
            frame.news_count[valid].le(frame.seoul_count[valid]).mean()
        )
    checks["missing_price = 가격 결측"] = float(
        frame.missing_price.astype(bool).eq(frame.price_per_m2.isna()).mean()
    )
    checks["같은 달 기준금리가 모든 구에서 같음"] = float(
        frame.groupby("month").base_rate.nunique(dropna=True).le(1).mean()
    )
    last = pd.Period(frame.month.max(), freq="M")
    lag = pd.Period(as_of_month, freq="M").ordinal - last.ordinal
    seoul = frame.groupby("month").trade_cnt.sum()
    seoul.index = pd.PeriodIndex(seoul.index, freq="M")
    previous = seoul.loc[(seoul.index >= last - 12) & (seoul.index < last)]
    report_ratio = float(seoul.get(last, np.nan) / previous.median()) if len(previous) else None
    timeliness = {
        "freshness": 1.0 if lag <= 1 else 1.0 / lag,
        "last_month_report_completeness": min(1.0, report_ratio)
        if report_ratio is not None
        else None,
    }

    def score(parts: dict) -> float | None:
        values = [v for v in parts.values() if v is not None]
        return float(np.mean(values)) if values else None

    extra = {}
    if youtube_months:
        extra["youtube_months_available_share_2020_on"] = youtube_months[1] / youtube_months[0]
    return _json_safe(
        [
            {
                "criterion": "완전성",
                "score": score(completeness),
                "definition": "구×월 격자에서 가격·전세가율·기준금리·뉴스 논조가 비결측인 비율의 평균",
                "components": {**completeness, **{f"보조_{k}": v for k, v in extra.items()}},
            },
            {
                "criterion": "유일성",
                "score": score(uniqueness),
                "definition": "1 − 중복 비율의 평균(패널 구·월 키, 매매 원자료의 완전 중복 행, 뉴스 파일 간 중복 기사)",
                "components": uniqueness,
            },
            {
                "criterion": "유효성",
                "score": score(validity),
                "definition": "값이 있는 칸 중 도메인 범위를 지키는 비율의 평균",
                "components": validity,
            },
            {
                "criterion": "일관성",
                "score": score(checks),
                "definition": "서로 연결된 열이 같은 값을 주는 행 비율의 평균(파생 열 재계산·포함 관계)",
                "components": checks,
            },
            {
                "criterion": "적시성",
                "score": score(timeliness),
                "definition": "평균(최신성 = 자료 기준 월 − 패널 마지막 월이 1개월 이하면 1, 아니면 1/개월; 마지막 달 신고 완전성 = 마지막 달 서울 거래 수 ÷ 직전 12개월 중앙값, 상한 1)",
                "components": {
                    **timeliness,
                    "as_of_month": as_of_month,
                    "panel_last_month": str(last),
                    "lag_months": int(lag),
                    "last_month_ratio_uncapped": report_ratio,
                },
            },
        ]
    )


def stage_quality(ctx: dict, out: Path) -> dict:
    panel = ctx["panel"]
    months = sorted(panel.month.unique())
    trades, trade_audit = read_sale_trades(
        config.HISTORY_DIR, sorted(panel.gu_code.unique()), months
    )
    outliers = group_iqr_outliers(trades)
    features = price_features(panel)
    filled = {
        column: {
            "missing_before": int(panel[column].isna().sum()),
            "filled": int(features[f"{column}_filled"].sum()),
            "still_missing_leading": int(
                panel[column].isna().sum() - features[f"{column}_filled"].sum()
            ),
            "max_gap_months": int(features[f"{column}_fill_gap"].max()),
        }
        for column in FILL_COLUMNS
    }
    yt = panel.drop_duplicates("month")
    yt = yt.loc[yt.month.ge("2020-01")]
    scores = quality_scores(
        panel,
        trade_audit=trade_audit,
        news_summary=ctx["news_summary"],
        as_of_month=ctx["as_of_month"],
        youtube_months=(len(yt), int(yt.yt_available.sum())),
    )
    return {
        "missing": {
            "definition": "60–85㎡ 매매가 5건 미만이거나 미수집인 구·월은 가격 결측",
            "price_missing_rows": int(panel.missing_price.sum()),
            "price_missing_share": float(panel.missing_price.mean()),
            "carry_forward": filled,
            "carry_forward_rule": "특성만 같은 구의 직전 관측 월 값으로 채움(다음 달 값은 쓰지 않음). 목표 변수는 채우지 않음",
            "flag": "cf_flag = 그 행의 가격·전세·건축 연수(t) 또는 가격(t−6, t−12) 중 하나라도 채운 값이면 1",
            "rows_with_cf_flag": int(features.cf_flag.sum()),
        },
        "mnar": mnar_diagnostic(panel),
        "outliers": {
            "domain_rules": {
                "sale_canceled_dropped": trade_audit["canceled"],
                "sale_direct_dropped": trade_audit["direct"],
                "rent_monthly_rent_dropped": int(
                    sum(item["rent"]["monthly_rent"] for item in ctx["quality_by_gu"].values())
                ),
            },
            "group_iqr": outliers,
        },
        "duplicates": {
            "sale_exact_duplicate_rows": trade_audit["exact_duplicate_rows"],
            "sale_raw_rows": trade_audit["raw_rows"],
            "news_cross_file_duplicates": ctx["news_summary"]["cross_file_duplicates_removed"],
            "correction_history": "스냅숏이라 정정 신고 이력이 없어 '최신 건만 남기기'는 할 수 없음",
        },
        "quality_scores": scores,
    }
