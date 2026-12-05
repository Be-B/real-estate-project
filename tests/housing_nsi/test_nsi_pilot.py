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
    with pytest.raises(TypeError):
        agreement.score_pilot(gold, _labels(rows), key)  # labeler is required
    score = agreement.score_pilot(gold, _labels(rows), key, labeler="human")
    assert score["labeler"] == "human" and score["basis"] == "사람 기준"
    assert score["gold_labelled"] == 2 and score["majority"]["n"] == 2
    assert score["by_variant"]["A"]["relevance"]["accuracy"] == 1.0
    assert set(score["majority"]["by_period"]) == {"train", "oot"}


def test_labeler_fields_and_paths(tmp_path):
    for bad in ("", "ai:", "AI:x", "sonnet", "ai:a b"):
        with pytest.raises(ValueError):
            agreement.parse_labeler(bad)
    ai = agreement.labeler_fields("ai:claude-opus-5-5")
    assert ai["basis"] == "AI(claude-opus-5-5) 기준" and ai["labeler_kind"] == "ai"
    assert "사람" not in ai["metric_wording"] and "약한 근거" in ai["gate_note"]
    assert "gate_note" not in agreement.labeler_fields("human")
    assert agreement.gold_score_path(tmp_path, "human").name == "gold_score.json"
    assert agreement.gold_score_path(tmp_path, "ai:claude-opus-5-5").name == (
        "gold_score_ai-claude-opus-5-5.json"
    )
    assert agreement.ai_workbook_path(tmp_path / "골드.xlsx", "ai:claude-opus-5-5").name == (
        "골드_AI라벨-opus.xlsx"
    )


def _write_parts(tmp_path, chunks):
    paths = []
    for k, rows in enumerate(chunks, start=1):
        path = tmp_path / f"opus_part{k}.csv"
        pd.DataFrame(rows, columns=agreement.AI_PART_COLUMNS).to_csv(path, index=False)
        paths.append(path)
    return paths


def test_read_ai_parts_validates(tmp_path):
    ids = {"G1", "G2", "G3"}
    good = _write_parts(tmp_path, [[("G1", "포함", "현재", "긍정", ""), ("G2", "제외", "", "중립", "")],
                                   [("G3", "포함", "현재+미래", "부정", "애매")]])  # fmt: skip
    labels, notes = agreement.read_ai_parts(good, ids)
    assert notes["excluded_rows_with_time_or_sentiment_blanked"] == 1
    assert pd.isna(labels.set_index("id").loc["G2", "sentiment"])
    assert labels.set_index("id").loc["G3", "time"] == "현재+미래"
    with pytest.raises(ValueError, match="빠진 id 1개"):
        agreement.read_ai_parts(good[:1], ids)
    bad = _write_parts(tmp_path, [[("G1", "포함", "", "긍정", ""), ("G2", "포함?", "", "", ""),
                                   ("G3", "포함", "현재", "좋음", ""), ("G4", "제외", "", "", "")]])  # fmt: skip
    with pytest.raises(ValueError) as err:
        agreement.read_ai_parts(bad, ids)
    for part in (
        "키에 없는 id 1개",
        "관련성 값 오류 1개",
        "time 값 오류 1개",
        "sentiment 값 오류 1개",
    ):
        assert part in str(err.value)


def test_ai_workbook_copy_marked_and_score_checks_labeler(tmp_path):
    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = "라벨링"
    sheet.append(["id", "날짜", "제목", "본문 발췌", "관련성", "시점", "감성", "메모"])
    for i in ("G1", "G2"):
        sheet.append([i, "2021-01-01", "t", "e", None, None, None, None])
    original = tmp_path / "골드.xlsx"
    book.save(original)
    before = original.read_bytes()
    labels = pd.DataFrame({"id": ["G1", "G2"], "relevance": ["포함", "제외"], "time": ["미래", None],
                           "sentiment": ["부정", None], "memo": [None, "m"]})  # fmt: skip
    with pytest.raises(ValueError, match="AI라벨"):
        agreement.write_ai_workbook(original, labels, original, "ai:claude-opus-5-5")
    with pytest.raises(ValueError, match="AI라벨"):
        agreement.write_ai_workbook(original, labels, tmp_path / "copy.xlsx", "ai:claude-opus-5-5")
    dest = agreement.ai_workbook_path(original, "ai:claude-opus-5-5")
    agreement.write_ai_workbook(original, labels, dest, "ai:claude-opus-5-5")
    assert original.read_bytes() == before
    assert agreement.workbook_labeler(original) == "human"
    assert agreement.workbook_labeler(dest) == "ai:claude-opus-5-5"
    agreement.check_workbook_labeler(dest, "ai:claude-opus-5-5")
    with pytest.raises(ValueError, match="라벨러는 ai:claude-opus-5-5"):
        agreement.check_workbook_labeler(dest, "human")
    with pytest.raises(ValueError, match="라벨러는 human"):
        agreement.check_workbook_labeler(original, "ai:claude-opus-5-5")
    gold = agreement.read_gold(dest)
    assert gold.relevance.tolist() == ["포함", "제외"] and gold.time[0] == "미래"
    with pytest.raises(ValueError, match="이미"):
        agreement.write_ai_workbook(dest, labels, tmp_path / "x_AI라벨.xlsx", "ai:claude-opus-5-5")


def test_pilot_score_requires_labeler():
    from housing_nsi import cli

    with pytest.raises(SystemExit, match="--labeler"):
        cli.main(["pilot", "score"])
    with pytest.raises(SystemExit):
        cli.main(["ai-gold", "--parts", "x.csv"])


# ------------------------------------------------------------------ main batch ledger


def test_stop_error_detection_and_classify():
    from housing_nsi import mainbatch

    billing = {"type": "error", "error": {"type": "invalid_request_error",
                                          "message": "Your credit balance is too low"}}  # fmt: skip
    assert mainbatch.is_stop_error(billing)
    assert mainbatch.is_stop_error({"type": "error", "error": {"type": "authentication_error"}})
    assert not mainbatch.is_stop_error({"type": "error", "error": {"type": "overloaded_error",
                                                                     "message": "Overloaded"}})  # fmt: skip
    ok = {"custom_id": "M1-A", "type": "succeeded",
          "text": '{"relevance": "제외", "time": null, "sentiment": null}'}  # fmt: skip
    assert mainbatch.classify(ok)[0] == "ok"
    assert (
        mainbatch.classify({"custom_id": "M1-A", "type": "errored", "error": billing})[0] == "stop"
    )
    assert mainbatch.classify({"custom_id": "M1-A", "type": "expired"})[0] == "fail"
    assert mainbatch.classify({"custom_id": "M1-A", "type": "succeeded", "text": "x"})[0] == "fail"


def test_status_resubmits_only_missing_and_retries_once():
    from housing_nsi import mainbatch

    ids = ["M1-A", "M2-B", "M3-C", "M4-D", "M5-A", "M6-B"]
    ledger = {"chunks": [{"name": "c01", "status": "collected", "custom_ids": ids[:4]},
                         {"name": "c02", "status": "in_flight", "custom_ids": ["M5-A"]}]}  # fmt: skip
    good = '{"relevance": "제외", "time": null, "sentiment": null}'
    billing = {"type": "error", "error": {"type": "billing_error", "message": "credit"}}
    rows = [{"custom_id": "M1-A", "type": "succeeded", "text": good},
            {"custom_id": "M2-B", "type": "expired"},
            {"custom_id": "M3-C", "type": "errored", "error": billing},
            {"custom_id": "M4-D", "type": "expired"}, {"custom_id": "M4-D", "type": "expired"}]  # fmt: skip
    st = mainbatch.status(ids, ledger, rows)
    assert st["done"] == {"M1-A"} and st["in_flight"] == {"M5-A"}
    assert st["first"] == ["M3-C", "M6-B"]  # billing failures are not attempts
    assert st["retry"] == ["M2-B"] and st["given_up"] == ["M4-D"]


def _fake_run_env(monkeypatch, tmp_path, ledger, collect_plan):
    """run() with every API/corpus call faked: 4 items; each item costs $0.10 once collected;
    worst case $2.50 per item; ``collect_plan[name]`` = number of polls before a chunk ends."""
    import json as _json

    from housing_nsi import mainbatch

    items = pd.DataFrame({"custom_id": [f"M{i}-A" for i in range(4)], "item_id": [f"M{i}" for i in range(4)],
                          "variant": "A", "title": "t", "excerpt": "e"})  # fmt: skip
    good = '{"relevance": "제외", "time": null, "sentiment": null}'
    calls = {"create": [], "sleep": 0, "polls": {}}

    def collect(api, chunk, out):
        n = calls["polls"][chunk["name"]] = calls["polls"].get(chunk["name"], 0) + 1
        if n < collect_plan.get(chunk["name"], 1):
            return False
        path = out / "results" / f"{chunk['name']}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(_json.dumps({"custom_id": c, "type": "succeeded", "text": good})
                                  for c in chunk["custom_ids"]) + "\n")  # fmt: skip
        chunk.update(status="collected", request_counts={})
        return True

    def create(api, requests):
        calls["create"].append([c["status"] for c in mainbatch.load_ledger(tmp_path)["chunks"]])
        return type("Batch", (), {"id": f"b{len(calls['create'])}"})()

    def sleep(_):
        calls["sleep"] += 1

    mainbatch.save_ledger(ledger, tmp_path)
    monkeypatch.setattr(mainbatch, "build_items", lambda out: items)
    monkeypatch.setattr(mainbatch, "fixed_tokens_by_variant", lambda: {"A": 0})
    monkeypatch.setattr(mainbatch.annotate, "SimilarExamples", lambda: None)
    monkeypatch.setattr(mainbatch.llm, "client", lambda: None)
    monkeypatch.setattr(mainbatch, "requests_for", lambda items, similar: [])
    monkeypatch.setattr(mainbatch, "worst_case_usd", lambda items, fixed: 2.5 * len(items))
    monkeypatch.setattr(mainbatch, "spent_usd",
                        lambda out, include_pilot=True: 0.1 * len(mainbatch.result_rows(out)))  # fmt: skip
    monkeypatch.setattr(mainbatch, "_collect", collect)
    monkeypatch.setattr(mainbatch, "_create", create)
    monkeypatch.setattr(mainbatch.time, "sleep", sleep)
    return mainbatch, calls


def test_run_waits_for_in_flight_chunks_when_cap_would_be_exceeded(monkeypatch, tmp_path):
    ledger = {"chunks": [{"name": "c01", "status": "in_flight", "custom_ids": ["M0-A", "M1-A"],
                          "max_cost_usd": 5.0}]}  # fmt: skip
    mainbatch, calls = _fake_run_env(monkeypatch, tmp_path, ledger, {"c01": 3})
    # cap 8: spent 0 + in-flight worst 5 + next worst 5 > 8 → wait (old code raised); once c01
    # is collected (spent 0.2), 0.2 + 0 + 5 ≤ 8 → submit.
    summary = mainbatch.run(cap_usd=8.0, chunk_size=2, out=tmp_path)
    assert calls["create"] == [["collected"]]  # submitted only after c01 was collected
    assert calls["sleep"] >= 2 and summary["done"] == 4


def test_run_stops_on_cap_when_nothing_is_in_flight(monkeypatch, tmp_path):
    mainbatch, calls = _fake_run_env(monkeypatch, tmp_path, {"chunks": []}, {})
    with pytest.raises(mainbatch.StopSubmitting) as err:
        mainbatch.run(cap_usd=4.0, chunk_size=2, out=tmp_path)  # next worst 5 > 4
    assert err.value.kind == "cap" and calls["create"] == []
