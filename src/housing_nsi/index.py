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


# ------------------------------------------------------------------ article labels → full index

MIN_GU_ARTICLES = 5  # protocol §6: fewer relevant gu-month articles → Seoul value, flagged
SENT_COLUMNS = {"긍정": "p_pos", "중립": "p_neu", "부정": "p_neg"}


def article_labels(scores: pd.DataFrame, tau: float) -> pd.DataFrame:
    """Scores (p_rel, p_cur, p_fut, p_pos, p_neu, p_neg) → relevant/time/sentiment/intensity."""
    out = pd.DataFrame(index=scores.index)
    out["relevant"] = scores.p_rel.to_numpy() >= tau
    cur, fut = scores.p_cur.to_numpy() >= 0.5, scores.p_fut.to_numpy() >= 0.5
    time = np.where(cur & fut, "현재+미래", np.where(fut, "미래", "현재")).astype(object)
    out["time"] = np.where(out.relevant, time, None)
    proba = scores[list(SENT_COLUMNS.values())].to_numpy()
    out["sentiment"] = np.asarray(SENTIMENTS, dtype=object)[proba.argmax(axis=1)]
    out["intensity"] = proba.max(axis=1)
    return out


def _raw_from_counts(counts: pd.DataFrame) -> pd.Series:
    return pd.Series(
        raw_index(counts.positive, counts.negative, counts.neutral), index=counts.index
    )


def intensities(articles: pd.DataFrame, months) -> pd.DataFrame:
    """BOK footnote 17 per time set: Σ max-prob of 긍정(부정) articles / relevant articles in set."""
    scope = articles.loc[articles.relevant.astype(bool)]
    out = {}
    for tname, times in (("cur", CURRENT_TIMES), ("fut", FUTURE_TIMES)):
        part = scope.loc[scope.time.isin(times)]
        n = part.groupby("month").size().reindex(months)
        for sname, label in (("pos", "긍정"), ("neg", "부정")):
            mass = part.loc[part.sentiment.eq(label)].groupby("month").intensity.sum()
            out[f"{tname}_{sname}_intensity"] = mass.reindex(months, fill_value=0.0) / n
    return pd.DataFrame(out, index=months)


def full_monthly(articles: pd.DataFrame, months, base=config.BASE_PERIOD) -> pd.DataFrame:
    """NSI/ENSI/CNSI (relevant), NSI-U (all articles), counts and intensities by month."""
    out = monthly_index(articles, base).reindex(months)
    counts = pd.crosstab(articles.month, articles.sentiment).reindex(columns=SENTIMENTS,
                                                                     fill_value=0)  # fmt: skip
    counts = counts.rename(columns={"긍정": "positive", "중립": "neutral", "부정": "negative"})
    raw_u = _raw_from_counts(counts).reindex(months)
    out["nsi_u_raw"] = raw_u
    out["nsi_u"] = standardize(raw_u, base)
    out["all_n"] = counts.sum(axis=1).reindex(months)
    out["relevant_share"] = out.nsi_n / out.all_n
    return out.join(intensities(articles, months))


def gu_monthly(articles: pd.DataFrame, gu_mentions: pd.Series, seoul: pd.DataFrame, months,
               districts, base=config.BASE_PERIOD) -> pd.DataFrame:  # fmt: skip
    """Gu-month NSI on the Seoul base scale; < MIN_GU_ARTICLES → Seoul NSI (flagged).

    ``gu_mentions`` holds a tuple of gu names per article (aligned with ``articles``)."""
    reference = seoul.nsi_raw.loc[(seoul.index >= base[0]) & (seoul.index <= base[1])].dropna()
    mean, sd = reference.mean(), reference.std(ddof=1)
    frame = articles[["month", "relevant", "sentiment"]].assign(gu=gu_mentions.to_numpy())
    frame = frame.explode("gu").dropna(subset=["gu"])
    all_n = frame.groupby(["gu", "month"]).size()
    rel = frame.loc[frame.relevant.astype(bool)]
    counts = pd.crosstab([rel.gu, rel.month], rel.sentiment).reindex(columns=SENTIMENTS,
                                                                    fill_value=0)  # fmt: skip
    counts = counts.rename(columns={"긍정": "positive", "중립": "neutral", "부정": "negative"})
    grid = pd.MultiIndex.from_product([list(districts), list(months)], names=["gu", "month"])
    counts = counts.reindex(grid, fill_value=0)
    out = pd.DataFrame(index=grid)
    out["gu_n"] = counts.sum(axis=1)
    out["gu_all_n"] = all_n.reindex(grid, fill_value=0)
    out["gu_nsi_raw"] = _raw_from_counts(counts)
    out["gu_nsi"] = (out.gu_nsi_raw - mean) / sd * 10 + 100
    out["seoul_fallback"] = out.gu_n < MIN_GU_ARTICLES
    seoul_nsi = seoul.nsi.reindex(grid.get_level_values("month")).to_numpy()
    out.loc[out.seoul_fallback, "gu_nsi"] = seoul_nsi[out.seoul_fallback.to_numpy()]
    return out.reset_index()


def weekly_index(
    articles: pd.DataFrame, dates: pd.Series, base_years=("2014", "2019")
) -> pd.DataFrame:
    """Exploratory weekly NSI (weeks ending Sunday), standardised on 2014–2019 weeks."""
    week = pd.to_datetime(dates).dt.to_period("W-SUN")
    scope = articles.assign(week=week.to_numpy()).loc[articles.relevant.astype(bool)]
    counts = pd.crosstab(scope.week, scope.sentiment).reindex(columns=SENTIMENTS, fill_value=0)
    counts = counts.rename(columns={"긍정": "positive", "중립": "neutral", "부정": "negative"})
    raw = _raw_from_counts(counts)
    end_year = raw.index.end_time.year.astype(str)
    reference = raw[(end_year >= base_years[0]) & (end_year <= base_years[1])].dropna()
    out = pd.DataFrame({"nsi_raw": raw, "n": counts.sum(axis=1)})
    out["nsi"] = (raw - reference.mean()) / reference.std(ddof=1) * 10 + 100
    return out
