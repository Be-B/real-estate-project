"""Policy-announcement event study on the Seoul monthly price change (appendix H item 8).

Exploratory. Each event contributes the path k = −3..+6 months around its announcement
month. post − pre = mean(k = +1..+6) − mean(k = −3..−1); k = 0 is shown but excluded
from both sides. Events without a complete window are dropped. CIs resample calendar
years of announcements (all events of a year together) because windows overlap.
"""

import numpy as np
import pandas as pd

from housing_workbench.experiments import POLICY_DIRECTIONS, validate_policy_events

PRE, POST = range(-3, 0), range(1, 7)
WINDOW = range(-3, 7)


def event_windows(change: pd.Series, events: pd.DataFrame) -> pd.DataFrame:
    """One row per event with a complete window: k columns, pre/post means and the difference."""
    events = validate_policy_events(events)
    change = change.copy()
    change.index = pd.PeriodIndex(change.index, freq="M")
    rows, dropped = [], []
    for event in events.itertuples():
        values = change.reindex([event.announced_month + k for k in WINDOW])
        if values.isna().any():
            dropped.append(event.announced_date.strftime("%Y-%m-%d"))
            continue
        path = dict(zip(WINDOW, values.to_numpy(float), strict=True))
        pre = float(np.mean([path[k] for k in PRE]))
        post = float(np.mean([path[k] for k in POST]))
        rows.append(
            {
                "announced_month": event.announced_month,
                "direction": event.direction,
                **{f"k{k}": path[k] for k in WINDOW},
                "pre": pre,
                "post": post,
                "post_minus_pre": post - pre,
            }
        )
    table = pd.DataFrame(rows)
    table.attrs["dropped_incomplete"] = dropped
    return table


def overlap_summary(events: pd.DataFrame) -> dict:
    """Events whose −3..+6 window contains another announcement month."""
    months = validate_policy_events(events)[["announced_month", "direction"]]
    ordinals = months.announced_month.map(lambda period: period.ordinal).to_numpy()
    any_other, same_direction = 0, 0
    for i, (ordinal, direction) in enumerate(zip(ordinals, months.direction, strict=True)):
        inside = (ordinals >= ordinal - 3) & (ordinals <= ordinal + 6)
        inside[i] = False
        any_other += bool(inside.any())
        same_direction += bool((inside & months.direction.eq(direction).to_numpy()).any())
    return {
        "events": len(months),
        "events_with_other_event_in_window": int(any_other),
        "events_with_same_direction_event_in_window": int(same_direction),
        "note": "창이 겹치는 사건은 서로 독립이 아니며, 평균 경로에는 다른 대책의 영향이 섞입니다.",
    }


def event_study(
    change: pd.Series, events: pd.DataFrame, *, seed: int = 42, repetitions: int = 2000
) -> dict:
    table = event_windows(change, events)
    years = table.announced_month.map(lambda period: period.year)
    unique_years = np.array(sorted(years.unique()))
    rng = np.random.default_rng(seed)
    draws = rng.choice(len(unique_years), size=(repetitions, len(unique_years)), replace=True)
    output = []
    for direction in POLICY_DIRECTIONS:
        rows = table.loc[table.direction.eq(direction)]
        result = {
            "direction": direction,
            "events": len(rows),
            "mean_path_pp": {
                str(k): float(rows[f"k{k}"].mean()) if len(rows) else None for k in WINDOW
            },
            "pre_mean_pp": float(rows.pre.mean()) if len(rows) else None,
            "post_mean_pp": float(rows.post.mean()) if len(rows) else None,
            "post_minus_pre_pp": float(rows.post_minus_pre.mean()) if len(rows) else None,
            "year_blocks": int(years[rows.index].nunique()),
            "ci_95": None,
        }
        if result["year_blocks"] < 5:
            result["status"] = "insufficient_blocks"
            output.append(result)
            continue
        sums = (
            rows.groupby(years[rows.index]).post_minus_pre.sum().reindex(unique_years, fill_value=0)
        )
        counts = rows.groupby(years[rows.index]).size().reindex(unique_years, fill_value=0)
        boot_sum = sums.to_numpy()[draws].sum(axis=1)
        boot_count = counts.to_numpy()[draws].sum(axis=1)
        valid = boot_count > 0
        means = boot_sum[valid] / boot_count[valid]
        result["ci_95"] = [float(value) for value in np.quantile(means, [0.025, 0.975])]
        result["status"] = "computed"
        result["bootstrap_draws_with_events"] = int(valid.sum())
        output.append(result)
    return {
        "window_months": [min(WINDOW), max(WINDOW)],
        "pre_months": [min(PRE), max(PRE)],
        "post_months": [min(POST), max(POST)],
        "events_used": len(table),
        "dropped_incomplete_window": table.attrs["dropped_incomplete"],
        "bootstrap": {
            "unit": "calendar year of announcement (all events in a sampled year kept together)",
            "years": len(unique_years),
            "repetitions": repetitions,
            "seed": seed,
            "minimum_year_blocks": 5,
        },
        "by_direction": output,
        "overlap": overlap_summary(events),
    }
