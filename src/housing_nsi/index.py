"""Step ⑦ index formula (protocol §6; BOK ¶16).

    raw = (positive − negative) / (positive + negative + neutral)
    NSI = (raw − mean_base) / sd_base × 10 + 100

The unit counted is an article (title + excerpt), not a sentence (deviation D2). Only articles
the relevance model keeps are counted. ENSI uses articles whose time label is 미래 or 현재+미래;
CNSI uses 현재 or 현재+미래.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from housing_nsi import config

SENTIMENTS = ("긍정", "중립", "부정")
TIMES = ("현재", "미래", "현재+미래")
FUTURE_TIMES = ("미래", "현재+미래")
CURRENT_TIMES = ("현재", "현재+미래")


def raw_index(positive, negative, neutral) -> np.ndarray:
    positive, negative, neutral = (
        np.asarray(x, dtype=float) for x in (positive, negative, neutral)
    )
    total = positive + negative + neutral
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(total > 0, (positive - negative) / total, np.nan)


def standardize(raw: pd.Series, base: tuple[str, str] = config.BASE_PERIOD) -> pd.Series:
    """Mean 100, sd 10 over the base months (inclusive). Base = training period, so the
    transform uses no information from the out-of-sample period (deviation D6)."""
    months = raw.index.astype(str)
    reference = raw.loc[(months >= base[0]) & (months <= base[1])].dropna()
    if len(reference) < 2 or reference.std(ddof=1) == 0:
        raise ValueError("기준 기간 관측치가 부족해 표준화할 수 없습니다.")
    return (raw - reference.mean()) / reference.std(ddof=1) * 10 + 100


def monthly_counts(articles: pd.DataFrame, times=None) -> pd.DataFrame:
    """Sentiment counts per month among relevant articles (optionally a time subset)."""
    scope = articles.loc[articles.relevant.astype(bool)]
    if times is not None:
        scope = scope.loc[scope.time.isin(times)]
    counts = pd.crosstab(scope.month, scope.sentiment).reindex(columns=SENTIMENTS, fill_value=0)
    return counts.rename(columns={"긍정": "positive", "중립": "neutral", "부정": "negative"})


def monthly_index(
    articles: pd.DataFrame, base: tuple[str, str] = config.BASE_PERIOD
) -> pd.DataFrame:
    """NSI, ENSI and CNSI by month from article-level predictions.

    ``articles`` needs columns month (YYYY-MM), relevant (bool), time (TIMES), sentiment
    (SENTIMENTS).
    """
    out = {}
    for name, times in (("nsi", None), ("ensi", FUTURE_TIMES), ("cnsi", CURRENT_TIMES)):
        counts = monthly_counts(articles, times)
        raw = pd.Series(
            raw_index(counts.positive, counts.negative, counts.neutral), index=counts.index
        )
        out[f"{name}_raw"] = raw
        out[name] = standardize(raw, base)
        out[f"{name}_n"] = counts.sum(axis=1)
    return pd.DataFrame(out).sort_index()
