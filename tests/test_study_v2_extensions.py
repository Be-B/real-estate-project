import numpy as np
import pandas as pd
import pytest

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_extensions as ext
from housing_workbench.districts import DISTRICTS


def test_alpha_grid_overrides_and_restores_choose_alpha():
    original = v2.choose_alpha
    seen = []

    def spy(*args, **kwargs):
        seen.append(kwargs.get("alphas"))
        return 1.0, []

    v2.choose_alpha = spy
    try:
        with ext.alpha_grid(ext.WIDE_ALPHAS):
            v2.choose_alpha(None, None, None, None, 1, alphas=v2.ALPHAS)
        assert seen[0] is ext.WIDE_ALPHAS  # the wide grid wins over an explicit argument
        assert v2.choose_alpha is spy
    finally:
        v2.choose_alpha = original


def test_wide_grid_contains_narrow_grid_and_extends_to_1e6():
    assert len(ext.WIDE_ALPHAS) == 19 and ext.WIDE_ALPHAS.max() == pytest.approx(1e6)
    assert all(np.isclose(ext.WIDE_ALPHAS, a).any() for a in v2.ALPHAS)


def test_with_news_replaces_index_columns():
    base = pd.DataFrame(
        {"gu_code": ["11110", "11140"], "month": ["2020-01"] * 2, "news_tone": [0.1, 0.2],
         "news_count": [3, 4], "seoul_tone": [0.0, 0.0], "used_seoul_fallback": [False] * 2,
         "news_count_log": [1.0, 1.0], "ret_1m": [0.5, 0.6]}
    )  # fmt: skip
    index = pd.DataFrame(
        {"gu_code": ["11140", "11110"], "month": ["2020-01"] * 2, "news_tone": [-0.4, 0.9],
         "news_count": [0, 7], "seoul_tone": [0.3, 0.3], "used_seoul_fallback": [True, False]}
    )  # fmt: skip
    out = ext.with_news(base, index).set_index("gu_code")
    assert out.loc["11110", "news_tone"] == 0.9 and out.loc["11140", "news_tone"] == -0.4
    assert out.loc["11110", "news_count_log"] == pytest.approx(np.log1p(7))
    assert out.loc["11110", "ret_1m"] == 0.5


def test_before_reference_index_excludes_reference_day_articles():
    weeks = ["2024-01-08", "2024-01-15"]
    gu = DISTRICTS["11110"]
    rows = [("2024-01-08", 1.0)] * 5 + [("2024-01-09", -1.0)] * 5 + [("2024-01-15", 0.5)] * 5
    articles = pd.DataFrame(
        {"published_at": [d for d, _ in rows], "gu_mentions": [(gu,)] * len(rows),
         "polarity": [p for _, p in rows]}
    )  # fmt: skip
    full = v2.weekly_news_index(articles, weeks).set_index(["week", "gu_code"])
    early = ext.before_reference_weekly_index(articles, weeks).set_index(["week", "gu_code"])
    # all-articles: 01-08 week holds the reference-day articles; 01-15 week holds 01-09..01-15
    assert full.loc[("2024-01-08", "11110"), "news_tone_w"] == 1.0
    assert full.loc[("2024-01-15", "11110"), "news_count_w"] == 10
    # before-reference: 01-08 articles move to the 01-15 week, 01-15 articles drop out
    assert ("2024-01-08", "11110") not in early.index
    assert early.loc[("2024-01-15", "11110"), "news_tone_w"] == pytest.approx(0.0)
    assert early.loc[("2024-01-15", "11110"), "news_count_w"] == 10


def test_family_rows_skip_reference_and_use_wide_weekly():
    q2 = {
        "indexes": {
            "tfidf_v1": {"comparisons": [{"b": "N", "a": "F", "horizon": 1, "p_value": 0.01}]},
            "dl": {"comparisons": [{"b": "N+", "a": "F+", "horizon": 3, "p_value": 0.2}]},
        }
    }
    weekly = {
        "variants": {
            "before_reference_wide": {"comparisons": [{"question": "Q2", "p_value": 0.03}]},
            "before_reference_narrow": {"comparisons": [{"question": "Q2", "p_value": 0.5}]},
        }
    }
    rows = ext.family_rows(q2, weekly)
    assert [r["test"] for r in rows] == ["dl N+ − F+ h=3", "weekly before_reference Q2"]
    assert [r["p_value"] for r in rows] == [0.2, 0.03]


def test_comparisons_are_nested_pairs():
    for b, a, _ in ext.COMPARISONS:
        assert set(ext.GROUPS[a]) < set(ext.GROUPS[b])
        assert set(ext.GROUPS[b]) - set(ext.GROUPS[a]) == set(v2.NEWS)
