import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import cohen_kappa_score

from housing_nsi import agreement, annotate, llm
from housing_nsi.cost import BATCH

# ------------------------------------------------------------------ prompts and requests


def test_prompt_document_blocks_and_variants():
    blocks = annotate.prompt_blocks()
    assert "{examples}" in blocks["system_table"] and "{title}" in blocks["user"]
    assert annotate.output_schema()["required"] == ["relevance", "time", "sentiment"]
    a, b, c, d = (annotate.system_prompt(v) for v in annotate.VARIANTS)
    assert "Q1." not in a and "Q1." in b and "Q1." in d
    assert a != c and "{examples}" not in a + b + c + d
    ex1, ex2 = annotate.examples()["set1"], annotate.examples()["set2"]
    assert ex1[0]["title"] in a and ex1[0]["title"] not in c and ex2[0]["title"] in c
    assert ex1[0]["title"] not in d  # D's examples are in the user turn


def test_example_sets_meet_the_stratification_rule():
    titles = set()
    for examples in annotate.examples().values():
        labels = pd.DataFrame([e["label"] for e in examples])
        inc = labels[labels.relevance == "포함"]
        assert (labels.relevance == "제외").sum() >= 3
        assert (inc.time == "미래").sum() >= 2 and (inc.time == "현재+미래").sum() >= 2
        assert all((inc.sentiment == s).sum() >= 2 for s in annotate.SENTIMENT)
        for e in examples:
            assert annotate.parse_label(annotate.format_label(e["label"]))[1] is None
        titles |= {e["title"] for e in examples}
    assert len(titles) == 24  # the two sets do not overlap


def test_request_params_and_variant_d_similarity():
    item = annotate.Item("G999", "서울 아파트값 하락 전환", "서울 아파트 매매가격이 내렸다.")
    sim = annotate.SimilarExamples()
    shots = sim.top(item)
    assert len(shots) == annotate.SIMILAR_EXAMPLES and "하락" in shots[0]["title"]
    p = annotate.request_params(item, "D", sim)
    assert p["model"] == "claude-sonnet-5-5" and p["thinking"] == {"type": "between_tools"}
    assert p["system"][0]["cache_control"] == {"type": "ephemeral", "ttl": "1h"}
    assert p["messages"][0]["content"].startswith("[유사 예시]")
    assert p["messages"][0]["content"].endswith("</기사>")
    assert annotate.request_params(item, "A")["messages"][0]["content"].startswith("<기사>")
    assert annotate.split_custom_id(annotate.custom_id("G001", "B")) == ("G001", "B")


@pytest.mark.parametrize(
    "text,error",
    [
        ('{"relevance": "포함", "time": "현재", "sentiment": "긍정"}', None),
        ('{"relevance": "제외", "time": null, "sentiment": null}', None),
        ('{"relevance": "제외", "time": "현재", "sentiment": null}', "excluded_with_labels"),
        ('{"relevance": "포함", "time": null, "sentiment": "긍정"}', "included_missing_labels"),
        ('{"relevance": "maybe"}', "relevance"),
        ("not json", "json"),
        (None, "empty"),
    ],
)
def test_parse_label(text, error):
    assert annotate.parse_label(text)[1] == error


# ------------------------------------------------------------------ cost


def test_usage_cost_and_upper_bound():
    usage = {"input_tokens": 1_000_000, "output_tokens": 1_000_000,
             "cache_read_input_tokens": 1_000_000, "cache_creation_input_tokens": 1_000_000,
             "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000,
                                "ephemeral_5m_input_tokens": 0}}  # fmt: skip
    assert llm.usage_cost(usage) == pytest.approx(1.0 + 5.0 + 0.05 + 2.0)
    # 1,000 requests × 1,000 input tokens at the 1h-write price + 256 output tokens each.
    bound = llm.max_cost_usd([1000] * 1000, 256)
    assert bound == pytest.approx((1e6 * BATCH["cache_write_1h"] + 256e3 * BATCH["output"]) / 1e6)


# ------------------------------------------------------------------ agreement


def test_cohen_kappa_matches_sklearn():
    rng = np.random.default_rng(0)
    a = rng.choice(["긍정", "중립", "부정"], 200)
    b = np.where(rng.random(200) < 0.7, a, rng.choice(["긍정", "중립", "부정"], 200))
    assert agreement.cohen_kappa(a, b) == pytest.approx(cohen_kappa_score(a, b))


def test_fleiss_kappa_known_values():
    perfect = np.array([["a"] * 4, ["b"] * 4, ["a"] * 4])
    assert agreement.fleiss_kappa(perfect) == pytest.approx(1.0)
    # Fleiss (1971)-style check against a hand computation: 2 items, 4 raters.
    labels = np.array([["a", "a", "b", "b"], ["a", "a", "a", "b"]])
    p_i = np.array([(4 + 4 - 4) / 12, (9 + 1 - 4) / 12])
    p_j = np.array([5 / 8, 3 / 8])
    expected = (p_i.mean() - (p_j**2).sum()) / (1 - (p_j**2).sum())
    assert agreement.fleiss_kappa(labels) == pytest.approx(expected)


def _labels(rows):
    return pd.DataFrame(rows, columns=["id", "variant", "relevance", "time", "sentiment"])


def test_majority_vote_ties_and_inter_prompt():
    rows = []
    for v, rel, tim, sen in [("A", "포함", "현재", "긍정"), ("B", "포함", "현재", "긍정"),
                             ("C", "제외", None, None), ("D", "제외", None, None)]:  # fmt: skip
        rows.append(("G1", v, rel, tim, sen))
    for v, sen in zip("ABCD", ["긍정", "부정", "부정", "긍정"], strict=True):
        rows.append(("G2", v, "포함", "미래", sen))
    labels = _labels(rows)
    maj = agreement.majority_vote(labels).set_index("id")
    assert maj.loc["G1", "relevance"] == "포함" and maj.loc["G1", "relevance_tie"]
    assert maj.loc["G1", "sentiment"] == "긍정"
    assert maj.loc["G2", "time"] == "미래" and pd.isna(maj.loc["G2", "sentiment"])
    assert maj.loc["G2", "sentiment_tie"]
    stats = agreement.inter_prompt(labels)
    assert stats["sentiment"]["n_all_four"] == 1  # only G2 is 포함 under all four
    assert stats["relevance"]["pairwise"]["A-B"]["agreement"] == 1.0


def test_score_against_gold_gates():
    gold = pd.DataFrame({"id": ["G1", "G2", "G3", "G4"], "relevance": ["포함", "포함", "제외", "포함"],
                         "time": ["현재", "미래", None, "현재"],
                         "sentiment": ["긍정", "부정", None, "중립"], "memo": None})  # fmt: skip
    pred = gold[["id", "relevance", "time", "sentiment"]].copy()
    score = agreement.score_against_gold(gold, pred)
    assert score["relevance"]["kappa"] == pytest.approx(1.0) and score["gate_pass"]
    pred.loc[pred.id == "G4", ["relevance", "time", "sentiment"]] = [None, None, None]  # unparsed
    score = agreement.score_against_gold(gold, pred)
    assert score["relevance"]["include_recall"] == pytest.approx(2 / 3, abs=1e-3)
    assert score["sentiment"]["n"] == 2


def test_read_gold_and_score_pilot_roundtrip(tmp_path):
    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = "라벨링"
    sheet.append(["id", "날짜", "제목", "본문 발췌", "관련성", "시점", "감성", "메모"])
    sheet.append(["G1", "2016-01-01", "t", "e", "포함", "현재", "긍정", None])
    sheet.append(["G2", "2021-01-01", "t", "e", "제외", None, None, "애매"])
    sheet.append(["G3", "2021-01-01", "t", "e", None, None, None, None])  # not yet labelled
    path = tmp_path / "gold.xlsx"
    book.save(path)
    gold = agreement.read_gold(path)
    assert list(gold.relevance[:2]) == ["포함", "제외"] and pd.isna(gold.relevance[2])
    rows = [(i, v, "포함", "현재", "긍정") for i in ("G1", "G3") for v in "ABCD"]
    rows += [("G2", v, "제외", None, None) for v in "ABCD"]
    key = pd.DataFrame({"id": ["G1", "G2", "G3"], "period": ["train", "oot", "oot"]})
    score = agreement.score_pilot(gold, _labels(rows), key)
    assert score["gold_labelled"] == 2 and score["majority"]["n"] == 2
    assert score["by_variant"]["A"]["relevance"]["accuracy"] == 1.0
    assert set(score["majority"]["by_period"]) == {"train", "oot"}
