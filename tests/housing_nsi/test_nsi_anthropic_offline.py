"""housing_nsi's Batch API calls under the merged env's anthropic SDK, fully offline.

The merge moved housing_nsi from anthropic 1.x to the root's 2.x pin. These tests run the real
``mainbatch._create``/``_collect`` and ``llm.count_tokens`` against an ``httpx2.MockTransport`` (anthropic 2.x's transport):
no network, no key, no cost.
"""

from __future__ import annotations

import json

import pytest

anthropic = pytest.importorskip("anthropic")
httpx = pytest.importorskip("httpx2")  # the transport package anthropic 2.x uses

from housing_nsi import annotate, llm, mainbatch  # noqa: E402

BATCH = {
    "id": "msgbatch_test", "type": "message_batch", "processing_status": "ended",
    "request_counts": {"processing": 0, "succeeded": 1, "errored": 0, "canceled": 0,
                       "expired": 0},
    "created_at": "2026-12-05T00:00:00Z", "expires_at": "2026-12-06T00:00:00Z",
    "ended_at": "2026-12-05T00:10:00Z", "archived_at": None, "cancel_initiated_at": None,
    "results_url": "https://api.anthropic.com/v1/messages/batches/msgbatch_test/results",
}  # fmt: skip
RESULT = {
    "custom_id": "x1-A",
    "result": {"type": "succeeded", "message": {
        "id": "msg_1", "type": "message", "role": "assistant", "model": annotate.MODEL,
        "content": [{"type": "text", "text": '{"relevance": "제외"}'}],
        "stop_reason": "end_turn", "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5}}},
}  # fmt: skip


def _client(seen: list[httpx.Request]):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path = request.url.path
        if path.endswith("/count_tokens"):
            return httpx.Response(200, json={"input_tokens": 123})
        if path.endswith("/results"):
            return httpx.Response(200, text=json.dumps(RESULT, ensure_ascii=False) + "\n")
        return httpx.Response(200, json=BATCH)

    return anthropic.Anthropic(api_key="test-not-a-key", max_retries=0,
                               http_client=httpx.Client(transport=httpx.MockTransport(handler)))  # fmt: skip


def _request():
    params = annotate.request_params(annotate.Item("x1", "가상 제목", "가상 발췌"), "A")
    return {"custom_id": annotate.custom_id("x1", "A"), "params": params}


def test_batch_create_sends_the_full_request_body():
    seen: list[httpx.Request] = []
    req = _request()
    batch = mainbatch._create(_client(seen), [req])
    assert batch.id == "msgbatch_test"
    body = json.loads(seen[-1].content)
    sent = body["requests"][0]
    assert sent["custom_id"] == "x1-A"
    for key in ("model", "max_tokens", "system", "messages", "thinking", "output_config"):
        assert sent["params"][key] == json.loads(json.dumps(req["params"][key]))


def test_count_tokens_drops_max_tokens():
    seen: list[httpx.Request] = []
    assert llm.count_tokens(_client(seen), _request()["params"]) == 123
    assert "max_tokens" not in json.loads(seen[-1].content)


def test_collect_parses_results(tmp_path):
    seen: list[httpx.Request] = []
    chunk = {"name": "c01", "batch_id": "msgbatch_test"}
    assert mainbatch._collect(_client(seen), chunk, tmp_path) is True
    row = json.loads((tmp_path / "results" / "c01.jsonl").read_text().splitlines()[0])
    assert row["type"] == "succeeded" and row["usage"]["input_tokens"] == 10
    assert row["text"] == '{"relevance": "제외"}'


def test_billing_errors_stop_submitting():
    def handler(request):
        return httpx.Response(402, json={"type": "error", "error": {
            "type": "billing_error", "message": "credit balance too low"}})  # fmt: skip

    api = anthropic.Anthropic(api_key="test-not-a-key", max_retries=0,
                              http_client=httpx.Client(transport=httpx.MockTransport(handler)))  # fmt: skip
    with pytest.raises(mainbatch.StopSubmitting):
        mainbatch._create(api, [_request()])
