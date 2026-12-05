import numpy as np
import pandas as pd
import pytest

from housing_nsi import districts, index


def _matcher():
    table = pd.DataFrame(
        {"dong": ["목동", "면목동", "반포동"], "gu": ["양천구", "중랑구", "서초구"]}
    )
    return districts.Matcher(table, ambiguous=["신사동"])


def test_title_rule_uses_left_boundary_longest_name_and_drops_ambiguous():
    m = _matcher()
    assert m.title("면목동 아파트") == {"중랑구"}  # not also 목동
    assert m.title("목동 재건축") == {"양천구"}
    assert m.title("송파구 집값") == {"송파구"}
    assert m.title("신사동 상가") == set()  # ambiguous dong dropped
    assert m.assign("반포동 단지", "서울,강남구, 목동") == ("강남구", "서초구", "양천구")
    assert m.entities("서울,강남") == set()  # short names are not the primary rule


def _articles():
    return pd.DataFrame({
        "month": ["2019-12"] * 4 + ["2020-01"] * 3,
        "relevant": [True, True, True, False, True, True, False],
        "time": ["현재", "미래", "현재+미래", None, "미래", "현재", None],
        "sentiment": ["긍정", "부정", "중립", "긍정", "긍정", "긍정", "부정"],
        "intensity": [0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3],
    })  # fmt: skip


def test_article_labels_decodes_time_only_for_relevant():
    scores = pd.DataFrame({"p_rel": [0.6, 0.2], "p_cur": [0.7, np.nan], "p_fut": [0.9, np.nan],
                           "p_pos": [0.1, 0.7], "p_neu": [0.2, 0.2], "p_neg": [0.7, 0.1]})  # fmt: skip
    out = index.article_labels(scores, tau=0.5)
    assert out.relevant.tolist() == [True, False]
    assert out.time.iloc[0] == "현재+미래" and pd.isna(out.time.iloc[1])
    assert out.sentiment.tolist() == ["부정", "긍정"]
    np.testing.assert_allclose(out.intensity, [0.7, 0.7])


def test_intensities_follow_bok_footnote():
    arts = _articles()
    out = index.intensities(arts, ["2019-12", "2020-01"])
    # 2019-12 future set = {미래(부정 .8), 현재+미래(중립 .7)} → neg = .8/2, pos = 0
    assert out.loc["2019-12", "fut_neg_intensity"] == pytest.approx(0.4)
    assert out.loc["2019-12", "fut_pos_intensity"] == 0
    # current set = {현재(긍정 .9), 현재+미래} → pos = .9/2
    assert out.loc["2019-12", "cur_pos_intensity"] == pytest.approx(0.45)


def test_gu_monthly_falls_back_to_seoul_below_five_articles():
    arts = pd.DataFrame({"month": ["2019-12"] * 6, "relevant": [True] * 6,
                         "sentiment": ["긍정"] * 5 + ["부정"]})  # fmt: skip
    mentions = pd.Series([("강남구",)] * 5 + [("강남구", "서초구")])
    seoul = pd.DataFrame(
        {"nsi_raw": [0.0, 1.0], "nsi": [95.0, 105.0]}, index=["2019-11", "2019-12"]
    )
    out = index.gu_monthly(arts, mentions, seoul, ["2019-12"], ["강남구", "서초구"],
                           base=("2019-11", "2019-12"))  # fmt: skip
    gangnam = out.set_index("gu").loc["강남구"]
    assert gangnam.gu_n == 6 and not gangnam.seoul_fallback
    # raw 4/6; Seoul base mean .5 sd .7071
    assert gangnam.gu_nsi == pytest.approx((4 / 6 - 0.5) / np.sqrt(0.5) * 10 + 100)
    seocho = out.set_index("gu").loc["서초구"]
    assert seocho.seoul_fallback and seocho.gu_nsi == 105.0
