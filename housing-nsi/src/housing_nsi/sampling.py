"""Sampling plans (protocol §4.1-§4.3): human gold set and the LLM-annotation sample.

Everything is deterministic given ``config.SEED``. Items are unique by normalised title (the
earliest article carrying a title represents it), so syndicated copies are labelled once.
Cue strata are keyword heuristics used only to over-sample rare kinds of articles; the key
file records each stratum's population so metrics can be re-weighted to the population.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from housing_nsi import config

SEOUL = re.compile(
    r"서울|강남|강북|마용성|노도강|잠실|목동|반포|압구정|여의도|용산|송파|서초|강동|마포|성동|"
    r"노원|도봉|강서구|양천|영등포|동작|관악|금천|구로|은평|서대문|종로|중구|동대문|중랑|성북|광진"
)
NON_SEOUL = re.compile(
    r"부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|충청|전북|전남|전라|경북|경남|경상|제주|"
    r"수원|성남|분당|판교|용인|고양|일산|화성|동탄|평택|김포|하남|과천|광명|의정부|파주|남양주|안양|"
    r"부천|시흥|안산|창원|청주|천안|전주|포항|김해|지방|비수도권"
)
AD = re.compile(
    r"분양(?!가|시장|권|물량|가상한)|모집|견본주택|모델하우스|홍보관|그랜드\s?오픈|선착순|이벤트|사은|"
    r"특별\s?혜택|선보|청약\s?접수|당첨자|계약\s?조건|중도금\s?무이자|평형|단지\s?공개"
)
FUTURE = re.compile(
    r"전망|예정|예상|내년|하반기|상반기|앞으로|향후|우려|가능성|할\s?듯|될\s?듯|보인다|관측|계획|"
    r"추진|다음\s?달|이달부터"
)
STRATA = ("ad", "non_seoul", "future", "other")


def cue_stratum(title: str) -> str:
    """Priority: ad cue > non-Seoul cue (a region named, no Seoul term) > future cue > other."""
    if AD.search(title):
        return "ad"
    if NON_SEOUL.search(title) and not SEOUL.search(title):
        return "non_seoul"
    if FUTURE.search(title):
        return "future"
    return "other"


def half_year(dates: pd.Series) -> pd.Series:
    return dates.dt.year.astype(str) + np.where(dates.dt.month <= 6, "H1", "H2")


def unique_titles(articles: pd.DataFrame) -> pd.DataFrame:
    """One row per normalised title: the earliest article (date, id order) with a body."""
    frame = articles.loc[articles.excerpt.str.strip().ne("")]
    frame = frame.sort_values(["date", "article_id"], kind="stable")
    return frame.drop_duplicates("title_key").reset_index(drop=True)


def in_period(frame: pd.DataFrame, period: tuple[str, str]) -> pd.Series:
    return frame.date.between(pd.Timestamp(period[0]), pd.Timestamp(period[1]))


def allocate(total: int, k: int) -> list[int]:
    base, extra = divmod(total, k)
    return [base + (i < extra) for i in range(k)]


def _draw(pool: pd.DataFrame, size: int, rng: np.random.Generator) -> pd.DataFrame:
    pool = pool.sort_values("article_id").reset_index(drop=True)
    if len(pool) < size:
        raise ValueError(f"표본 {size}건을 뽑을 수 없습니다 (모집단 {len(pool)}건).")
    return pool.iloc[np.sort(rng.choice(len(pool), size=size, replace=False))]


# ------------------------------------------------------------------------------ gold set


def gold_sample(
    articles: pd.DataFrame,
    n_train: int = 90,
    n_oot: int = 210,
    exclude_keys: set[str] | frozenset[str] = frozenset(),
    seed: int = config.SEED,
) -> pd.DataFrame:
    """~300 new items: 30% training period, 70% out-of-time (BOK: 70% of the evaluation set
    post-dates the training period), equal allocation over the four cue strata, shuffled."""
    rng = np.random.default_rng(seed)
    titles = unique_titles(articles)
    titles = titles.loc[~titles.title_key.isin(exclude_keys)].copy()
    titles["stratum"] = titles.title.map(cue_stratum)
    parts = []
    for period_name, period, total in (
        ("train", config.TRAIN_PERIOD, n_train),
        ("oot", config.OOT_PERIOD, n_oot),
    ):
        scope = titles.loc[in_period(titles, period)]
        for stratum, size in zip(STRATA, allocate(total, len(STRATA)), strict=True):
            pool = scope.loc[scope.stratum.eq(stratum)]
            parts.append(
                _draw(pool, size, rng).assign(period=period_name, stratum_population=len(pool))
            )
    sample = pd.concat(parts, ignore_index=True)
    sample = sample.iloc[rng.permutation(len(sample))].reset_index(drop=True)
    sample.insert(0, "id", [f"G{i:03d}" for i in range(1, len(sample) + 1)])
    return sample


# ------------------------------------------------------------------------------ LLM sample


def event_days(path=config.POLICY_EVENTS) -> set[pd.Timestamp]:
    """Policy announcement dates and the following day (BOK: days with major issues)."""
    try:
        events = pd.read_csv(path, dtype=str)
    except FileNotFoundError:
        return set()
    days = pd.to_datetime(events.announced_date)
    return set(days) | set(days + pd.Timedelta(days=1))


def rank_major_days(scope: pd.DataFrame, events: set[pd.Timestamp]) -> pd.DataFrame:
    """Days per half-year in priority order: policy-event days first, then by unique-title
    volume (descending), ties by date."""
    days = scope.groupby("date").size().rename("volume").reset_index()
    days["half"] = half_year(days.date)
    days["event"] = days.date.isin(events)
    days = days.sort_values(
        ["half", "event", "volume", "date"], ascending=[True, False, False, True]
    )
    days["rank"] = days.groupby("half").cumcount() + 1
    return days.reset_index(drop=True)


def llm_training_sample(
    articles: pd.DataFrame,
    events: set[pd.Timestamp],
    exclude_keys: set[str] | frozenset[str] = frozenset(),
    major_quota: int = 2000,
    ordinary_quota: int = 500,
    per_day: int = 200,
    validation_share: float = 0.15,
    seed: int = config.SEED,
) -> pd.DataFrame:
    """Training-period LLM sample (protocol §4.2): per half-year, ``major_quota`` titles from
    major-news days (≤ ``per_day`` per day, days in priority order until the quota is met) and
    ``ordinary_quota`` titles from the remaining days. Days are split train/validation as whole
    days (synchronicity), and each item gets one of four prompt variants A-D."""
    rng = np.random.default_rng(seed)
    titles = unique_titles(articles)
    titles = titles.loc[
        in_period(titles, config.TRAIN_PERIOD) & ~titles.title_key.isin(exclude_keys)
    ]
    titles = titles.assign(half=half_year(titles.date))
    ranked = rank_major_days(titles, events)
    parts = []
    for half, days in ranked.groupby("half", sort=True):
        taken, chosen_days = 0, []
        for day in days.itertuples():
            if taken >= major_quota:
                break
            pool = titles.loc[titles.date.eq(day.date)]
            size = min(per_day, len(pool), major_quota - taken)
            parts.append(_draw(pool, size, rng).assign(source="major_day", day_rank=day.rank))
            taken += size
            chosen_days.append(day.date)
        rest = titles.loc[titles.half.eq(half) & ~titles.date.isin(chosen_days)]
        size = min(ordinary_quota, len(rest))
        parts.append(_draw(rest, size, rng).assign(source="ordinary_day", day_rank=0))
    sample = pd.concat(parts, ignore_index=True)
    days = np.sort(sample.date.unique())
    validation_days = set(rng.choice(days, size=round(len(days) * validation_share), replace=False))
    sample["split"] = np.where(sample.date.isin(validation_days), "validation", "train")
    order = rng.permutation(len(sample))
    sample = sample.iloc[order].reset_index(drop=True)
    sample["variant"] = np.array(list("ABCD"))[np.arange(len(sample)) % 4]
    return sample


def llm_oot_sample(
    articles: pd.DataFrame,
    exclude_keys: set[str] | frozenset[str] = frozenset(),
    total: int = 3000,
    seed: int = config.SEED + 1,
) -> pd.DataFrame:
    """Secondary out-of-time validation set (LLM labels): equal allocation per half-year."""
    rng = np.random.default_rng(seed)
    titles = unique_titles(articles)
    titles = titles.loc[in_period(titles, config.OOT_PERIOD) & ~titles.title_key.isin(exclude_keys)]
    titles = titles.assign(half=half_year(titles.date))
    halves = sorted(titles.half.unique())
    parts = [
        _draw(titles.loc[titles.half.eq(h)], size, rng)
        for h, size in zip(halves, allocate(total, len(halves)), strict=True)
    ]
    sample = pd.concat(parts, ignore_index=True).assign(split="oot")
    sample = sample.iloc[rng.permutation(len(sample))].reset_index(drop=True)
    sample["variant"] = np.array(list("ABCD"))[np.arange(len(sample)) % 4]
    return sample


def review_sample(labelled: pd.DataFrame, share: float = 0.10, seed: int = config.SEED + 2):
    """10% human review of LLM training labels (BOK ¶17), stratified by prompt variant and the
    LLM's relevance label so that rare '제외' items are reviewed in proportion."""
    rng = np.random.default_rng(seed)
    parts = []
    for _, group in labelled.groupby(["variant", "relevance"], sort=True):
        parts.append(_draw(group, round(len(group) * share), rng))
    return pd.concat(parts, ignore_index=True)
