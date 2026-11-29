"""SO-PMI lexicon (appendix G): seeds drive the sign, training-only fit, df threshold, scoring."""

import pandas as pd
import pytest

from housing_workbench import sopmi_lexicon as sl

POS, NEG = ("오름",), ("내림",)


def _corpus(extra=()):
    """Training titles: 'good' co-occurs with the positive seed, 'bad' with the negative."""
    docs, months = [], []
    for k in range(20):
        docs += [["오름", "good", "filler"], ["내림", "bad", "filler"]]
        months += ["2015-01", "2016-06"]
        docs.append([f"rare{k}", "filler"])
        months.append("2017-01")
    for doc, month in extra:
        docs.append(doc)
        months.append(month)
    return docs, months


def _build(docs, months, **kw):
    params = {"min_df": 5, "size": 1, "positive": POS, "negative": NEG, **kw}
    return sl.build_lexicon(docs, months, **params)


def test_seeds_drive_so_sign():
    lexicon, info = _build(*_corpus())
    so = lexicon.set_index("word").so
    assert so["good"] > 0 > so["bad"]
    assert so["filler"] == pytest.approx(0)
    sides = lexicon.dropna(subset=["side"]).set_index("word").side
    assert sides.to_dict() == {
        "good": "positive",
        "bad": "negative",
        "오름": "positive",
        "내림": "negative",
    }
    assert info["training_titles"] == 60


def test_so_matches_smoothed_pmi_formula():
    import math

    lexicon, _ = _build(*_corpus())
    n, c_w, c_pos, c_neg = 60, 20, 20, 20
    expected = math.log2((20 + 1) * n / (c_w * c_pos)) - math.log2((0 + 1) * n / (c_w * c_neg))
    assert lexicon.set_index("word").so["good"] == pytest.approx(expected)


def test_test_period_titles_do_not_affect_lexicon():
    docs, months = _corpus()
    base, _ = _build(docs, months)
    # 2022+ titles where 'bad' co-occurs with the positive seed must change nothing.
    extra = [(["오름", "bad", "late"], "2022-03")] * 50
    shifted, info = _build(*_corpus(extra))
    pd.testing.assert_frame_equal(base, shifted)
    assert "late" not in set(shifted.word)
    assert info["training_titles"] == 60


def test_frequency_threshold_excludes_rare_words():
    docs, months = _corpus([(["오름", "seldom"], "2015-02")] * 4)
    lexicon, info = _build(docs, months)
    assert "seldom" not in set(lexicon.word)
    assert not any(w.startswith("rare") for w in lexicon.word)
    with_low, _ = _build(docs, months, min_df=4)
    assert "seldom" in set(with_low.word)


def test_absent_seed_rejected():
    docs, months = _corpus()
    with pytest.raises(ValueError, match="씨앗"):
        sl.build_lexicon(docs, months, min_df=5, size=1, positive=("없음",), negative=NEG)


def test_score_titles():
    lexicon = pd.DataFrame(
        {
            "word": ["up", "jump", "down", "other"],
            "so": [3.0, 1.0, -2.0, 0.0],
            "df": [50] * 4,
            "seed": [True, False, True, False],
            "side": ["positive", "positive", "negative", None],
        }
    )
    tokens = [["up", "jump", "down"], ["down"], ["other", "x"], [], ["up", "up"]]
    assert sl.score_titles(tokens, lexicon).tolist() == pytest.approx([1 / 3, -1.0, 0.0, 0.0, 1.0])


def test_title_agreement_counts_sign_against_llm():
    titles = pd.DataFrame(
        {"score": [0.5, -1.0, 0.0, 0.2], "llm_label": ["낙관", "낙관", "중립", None]}
    )
    got = sl._title_agreement(titles)
    assert got["n_titles"] == 3
    assert got["agreement"] == pytest.approx(2 / 3)
    assert got["confusion"]["matrix"]["낙관"] == {"낙관": 1, "중립": 0, "비관": 1}
    assert got["directional_both"] == 2
