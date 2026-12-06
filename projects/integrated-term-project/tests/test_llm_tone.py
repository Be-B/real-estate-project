"""LLM label parsing must reject any chunk whose labels cannot be tied to exact titles."""

import json
from types import SimpleNamespace

import pandas as pd
import pytest

from housing_workbench import llm_tone


def _message(payload, stop_reason="end_turn"):
    text = (
        payload if isinstance(payload, str) else json.dumps({"labels": payload}, ensure_ascii=False)
    )
    return SimpleNamespace(
        stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)]
    )


def test_parse_accepts_exact_indexed_labels():
    got = llm_tone.parse_labels(_message(["1:비관", "0:낙관", "2:중립"]), 3)
    assert got == {0: "낙관", 1: "비관", 2: "중립"}


@pytest.mark.parametrize(
    "labels",
    [
        ["0:낙관", "1:비관"],  # missing index
        ["0:낙관", "1:비관", "1:중립"],  # duplicate index
        ["0:낙관", "1:비관", "3:중립"],  # out of range
        ["0:낙관", "1:상승", "2:중립"],  # unknown label
        ["낙관", "비관", "중립"],  # unindexed
    ],
)
def test_parse_rejects_misaligned_chunks(labels):
    assert llm_tone.parse_labels(_message(labels), 3) == {}


def test_parse_rejects_refusal_and_bad_json():
    assert llm_tone.parse_labels(_message(["0:낙관"], stop_reason="refusal"), 1) == {}
    assert llm_tone.parse_labels(_message("not json"), 1) == {}


def test_unique_titles_dedupes_and_limits_months():
    articles = pd.DataFrame(
        {
            "title": ["집값 상승", "집값 상승", "전세 하락", "옛 기사"],
            "month": ["2015-01", "2016-02", "2020-03", "2013-12"],
        }
    )
    titles = llm_tone.unique_titles(articles)
    assert titles.title.tolist() == ["집값 상승", "전세 하락"]
    assert titles.title_id.is_unique


def test_request_params_keep_titles_in_user_turn_only():
    params = llm_tone.request_params(llm_tone.FULL_MODEL, ["a", "b"])
    assert params["messages"][0]["content"] == "0\ta\n1\tb"
    assert params["thinking"] == {"type": "between_tools"}
    assert "thinking" not in llm_tone.request_params(llm_tone.CHECK_MODEL, ["a"])


def test_cohen_kappa():
    assert llm_tone.cohen_kappa(["낙관", "비관"], ["낙관", "비관"]) == 1.0
    a = ["낙관", "낙관", "비관", "비관"]
    b = ["낙관", "비관", "낙관", "비관"]
    assert llm_tone.cohen_kappa(a, b) == pytest.approx(0.0)
