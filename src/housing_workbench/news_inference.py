"""Exploratory tests for a declared news-direction measure, not causal sentiment."""

import math

import numpy as np
import pandas as pd

from housing_workbench.diagnostics import _json_safe, monthly_block_bootstrap
from housing_workbench.validation import price_labels


def news_direction_test(panel, *, horizon=24, reporting_lag=1, as_of_month, seed=42):
    from scipy import stats

    frame = price_labels(panel, horizon, reporting_lag)
    last = min(
        pd.Period(as_of_month, freq="M") - horizon - reporting_lag,
        pd.Period(frame.month.max(), freq="M"),
    )
    grid = pd.period_range(frame.month.min(), last, freq="M").astype(str)
    frame = frame.loc[frame.month.le(str(last))]
    monthly = frame.groupby("month").agg(target=("target", "mean"), tone=("news_tone", "mean"))
    monthly = monthly.reindex(grid)
    valid = monthly.target.notna() & monthly.tone.notna()
    base = {
        "unit": "one Seoul-average observation per calendar month",
        "horizon_months": horizon,
        "available_months": int(valid.sum()),
        "eligible_calendar_months": len(grid),
        "threshold_rule": "positive > 0; negative < 0; zero excluded; fixed before outcome testing",
        "measurement": "declared news direction measure (lexicon or classifier per bundle manifest news block); unvalidated proxy",
        "causal": False,
    }
    if len(grid) == 0 or valid.mean() < 0.8:
        return {
            **base,
            "status": "insufficient_news_coverage",
            "note": "성숙 목표 기간 중 뉴스 확인 월이 80% 미만이므로 RQ1 탐색 검정을 수행하지 않았습니다.",
        }
    positive = monthly.loc[valid & monthly.tone.gt(0), "target"].to_numpy(float)
    negative = monthly.loc[valid & monthly.tone.lt(0), "target"].to_numpy(float)
    if min(len(positive), len(negative)) < 3:
        return {
            **base,
            "status": "insufficient_polarity_groups",
            "positive_months": len(positive),
            "negative_months": len(negative),
            "note": "낙관·비관 방향의 월이 각각 3개 이상 필요합니다. 임계값을 바꿔 표본 수를 맞추지 않습니다.",
        }
    difference = float(positive.mean() - negative.mean())
    v1, v2 = positive.var(ddof=1), negative.var(ddof=1)
    se2 = v1 / len(positive) + v2 / len(negative)
    dfden = (v1 / len(positive)) ** 2 / (len(positive) - 1) + (v2 / len(negative)) ** 2 / (
        len(negative) - 1
    )
    naive_ci = None
    if se2 > 0 and dfden > 0:
        critical = stats.t.ppf(0.975, se2**2 / dfden)
        naive_ci = [
            float(difference - critical * math.sqrt(se2)),
            float(difference + critical * math.sqrt(se2)),
        ]
    pooled = math.sqrt(
        ((len(positive) - 1) * v1 + (len(negative) - 1) * v2) / (len(positive) + len(negative) - 2)
    )
    effect = difference / pooled if pooled > 0 else None
    welch = stats.ttest_ind(positive, negative, equal_var=False)
    levene = stats.levene(positive, negative, center="median")
    mwu = stats.mannwhitneyu(positive, negative, alternative="two-sided")
    longest = run = 0
    for observed in valid:
        run = run + 1 if observed else 0
        longest = max(longest, run)
    blocks = longest // horizon
    draws = []
    if blocks >= 5:
        rng = np.random.default_rng(seed)
        target, tone = monthly.target.to_numpy(float), monthly.tone.to_numpy(float)
        for _ in range(2000):
            starts = rng.integers(
                0, len(monthly) - horizon + 1, size=math.ceil(len(monthly) / horizon)
            )
            selected = np.concatenate([np.arange(s, s + horizon) for s in starts])[: len(monthly)]
            yt, xt = target[selected], tone[selected]
            high = yt[np.isfinite(yt) & np.isfinite(xt) & (xt > 0)]
            low = yt[np.isfinite(yt) & np.isfinite(xt) & (xt < 0)]
            if min(len(high), len(low)) >= 3:
                draws.append(float(high.mean() - low.mean()))
    ci = [float(v) for v in np.quantile(draws, [0.025, 0.975])] if len(draws) >= 1600 else None
    qq = []
    for name, values in (("positive", positive), ("negative", negative)):
        theoretical, ordered = stats.probplot(values, dist="norm", fit=False)
        qq.extend(
            {"group": name, "theoretical": float(x), "observed_return_pct": float(y)}
            for x, y in zip(theoretical, ordered, strict=True)
        )
    return _json_safe(
        {
            **base,
            "status": "computed_exploratory_proxy",
            "positive_months": len(positive),
            "negative_months": len(negative),
            "positive_mean_pct": float(positive.mean()),
            "negative_mean_pct": float(negative.mean()),
            "difference_pp": difference,
            "cohens_d": effect,
            "welch_p_naive": float(welch.pvalue),
            "welch_ci_95_naive": naive_ci,
            "levene_p_naive": float(levene.pvalue),
            "mann_whitney_p_naive": float(mwu.pvalue),
            "shapiro_positive_p_naive": float(stats.shapiro(positive).pvalue),
            "shapiro_negative_p_naive": float(stats.shapiro(negative).pvalue),
            "qq_points": qq,
            "block_months": horizon,
            "effective_nonoverlap_blocks": blocks,
            "valid_bootstrap_draws": len(draws),
            "block_ci_95": ci,
            "note": "방향 지수에 대한 탐색 연관성입니다. 미보정 p값·CI는 시계열 독립성을 만족하지 않으며, 월 블록 CI도 적은 블록과 논조 측정 오차에 민감합니다. 인과 효과나 검증된 감성 분류 성능이 아닙니다.",
        }
    )


def paired_news_gain(predictions, *, horizon=24, seed=42):
    output = []
    for model, rows in predictions.groupby("model"):
        base = rows.loc[rows.feature_group.eq("B0"), ["gu_code", "month", "y_true", "y_pred"]]
        if base.empty:
            continue
        for group in ("B1", "B2"):
            extra = rows.loc[rows.feature_group.eq(group)]
            if extra.empty:
                continue
            paired = extra.merge(
                base, on=["gu_code", "month"], suffixes=("", "_base"), validate="one_to_one"
            )
            if (
                len(paired) != len(base)
                or len(paired) != len(extra)
                or not np.allclose(paired.y_true, paired.y_true_base)
            ):
                raise ValueError("뉴스 비교는 같은 구·월·정답 표본을 사용해야 합니다.")
            difference = (paired.y_pred - paired.y_true).abs() - (
                paired.y_pred_base - paired.y_true_base
            ).abs()
            monthly = pd.Series(difference.to_numpy(), index=paired.month).groupby(level=0).mean()
            interval = monthly_block_bootstrap(monthly, block_months=horizon, seed=seed)
            interval["interpretation"] = (
                "negative_favors_added_news"
                if monthly.mean() < 0
                else "positive_favors_B0"
                if monthly.mean() > 0
                else "tie"
            )
            output.append(
                {
                    "model": model,
                    "feature_group": group,
                    "reference_group": "B0",
                    "paired_rows": len(paired),
                    **interval,
                }
            )
    return {
        "status": "computed" if output else "needs_comparable_news_models",
        "comparisons": output,
    }
