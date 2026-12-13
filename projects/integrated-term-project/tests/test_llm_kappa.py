"""보충 13 추가: 사람 대 LLM κ 도우미 (합성 자료만, API 호출 없음)."""

import json

import numpy as np
import pandas as pd
import pytest

from housing_workbench import llm_kappa, llm_tone


def _frame(n_per=(10, 10, 10), seed=0, agree=0.8):
    rng = np.random.default_rng(seed)
    rows = []
    for stratum, n, pop in zip(("낙관", "중립", "비관"), n_per, (300, 600, 100), strict=True):
        for i in range(n):
            rows.append({"id": f"{stratum}{i}", "title_id": f"t{stratum}{i}", "stratum": stratum,
                         "stratum_population": pop, "predicted": stratum})  # fmt: skip
    key = pd.DataFrame(rows)
    truth = rng.choice(["상승", "중립", "하락"], size=len(key))
    noisy = np.where(
        rng.random(len(key)) < agree, truth, rng.choice(["상승", "중립", "하락"], len(key))
    )
    humans = pd.DataFrame({"id": key.id, "label_1": truth, "label_2": noisy})
    to_llm = {v: k for k, v in llm_kappa.TO_HUMAN.items()}
    llm = pd.DataFrame({"title_id": key.title_id, "label": pd.Series(truth).map(to_llm)})
    return key, humans, llm


def test_prompt_hash_matches_the_recorded_training_run_definition():
    text = llm_tone.SYSTEM + json.dumps(llm_tone.SCHEMA, ensure_ascii=False)
    assert llm_kappa.prompt_sha256() == __import__("hashlib").sha256(text.encode()).hexdigest()


def test_items_maps_llm_words_and_refuses_missing():
    key, humans, llm = _frame()
    frame = llm_kappa.items(key, humans, llm)
    assert set(frame.llm) <= {"상승", "중립", "하락"}
    assert (frame.llm == frame.label_1).all()  # synthetic LLM copies labeller 1
    with pytest.raises(ValueError, match="비어 있는"):
        llm_kappa.items(key, humans, llm.iloc[:-1])


def test_score_kappa_gate_and_determinism():
    key, humans, llm = _frame()
    frame = llm_kappa.items(key, humans, llm)
    a, b = llm_kappa.score(frame), llm_kappa.score(frame)
    assert a == b
    one = a["llm_vs_labeller_1"]
    assert one["kappa_population_weighted"] == pytest.approx(1.0)
    assert one["accuracy_unweighted"] == 1.0 and one["gate"].startswith("허용")
    assert sum(sum(r.values()) for r in one["confusion_human_rows"].values()) == 30
    assert a["n_agreed"] == a["llm_vs_agreed_items"]["n"]
    assert llm_kappa.gate(0.59).startswith("불허") and llm_kappa.gate(0.6).startswith("허용")


def test_batch_meta_reads_state_and_costs(tmp_path):
    (tmp_path / "batches.json").write_text(json.dumps(
        {"model": "claude-sonnet-5-5", "batches": ["b1"], "titles": 300, "submitted_at": "x"}))  # fmt: skip
    entry = {"usage_tokens": {"input": 1_000_000, "output": 100_000}, "collected_at": "y",
             "labeled": 300, "missing": 0}  # fmt: skip
    # collect re-reads all results each run: repeated runs must not be added up
    (tmp_path / "collect_log.json").write_text(json.dumps([entry, entry, entry]))
    meta = llm_kappa.batch_meta(tmp_path)
    assert meta["titles_sent"] == 300 and meta["cost_usd_estimate"] == pytest.approx(1.5)
    assert meta["collect_runs"] == 3


def test_classifier_rows_retest_and_random_scoring():
    key, humans, llm = _frame()
    frame = llm_kappa.items(key, humans, llm)
    result = llm_kappa.score(frame)
    assert {"classifier_vs_labeller_1", "human_vs_human"} <= set(result)
    original = llm.iloc[:12].copy()
    original.loc[original.index[:3], "label"] = "중립"
    rt = llm_kappa.retest(frame, original)
    assert rt["n"] == 12 and rt["agreement"] <= 1.0
    r1, r2 = llm_kappa.score_random(frame), llm_kappa.score_random(frame)
    assert r1 == r2 and r1["llm_vs_labeller_1"]["cohen_kappa"] == pytest.approx(1.0)
    lo, hi = r1["human_vs_human"]["ci_95"]
    assert lo <= r1["human_vs_human"]["cohen_kappa"] <= hi


def test_provenance_reads_saving_application(tmp_path):
    from openpyxl import Workbook

    path = tmp_path / "x.xlsx"
    Workbook().save(path)
    info = llm_kappa.provenance(path)
    assert "openpyxl" in info["application"].lower() and info["has_docprops"]
    assert info["modified"] and info["file_mtime_utc"]
