import json
import threading
import urllib.error
import urllib.request

import pandas as pd
import pytest

from housing_workbench import labeling_server as ls
from housing_workbench import news_sentiment as ns

# Synthetic fixtures only; real sheets are never read by these tests.
NEWS_ROWS = [
    ("N001", "합성 제목 하나, 쉼표"),
    ("N002", '합성 "따옴표" 제목'),
    ("N003", "합성\r\n줄바꿈"),
]
YT_ROWS = [("Y001", "합성 댓글 하나"), ("Y002", "합성 댓글 둘")]
KEY_SECRET = "KEY-SECRET-MODEL-LABEL"


def _write_sheet(path, rows, order):
    lines = ["item_id,text,label"]
    for item_id, text in (rows[i] for i in order):
        quoted = (
            f'"{text.replace(chr(34), chr(34) * 2)}"' if any(c in text for c in ',"\r\n') else text
        )
        lines.append(f"{item_id},{quoted},")
    path.write_bytes(("﻿" + "\n".join(lines) + "\n").encode("utf-8"))


@pytest.fixture
def root(tmp_path):
    for domain, rows, prefix in (("news", NEWS_ROWS, "N"), ("youtube", YT_ROWS, "Y")):
        folder = tmp_path / domain
        folder.mkdir()
        _write_sheet(folder / "sheet_annotator_A.csv", rows, range(len(rows)))
        _write_sheet(folder / "sheet_annotator_B.csv", rows, reversed(range(len(rows))))
        (folder / "key.csv").write_text(
            "﻿item_id,domain,source_id,month,model_label,polarity\n"
            f"{prefix}001,{domain},{KEY_SECRET},2024-01,positive,0.9\n",
            encoding="utf-8",
        )
    (tmp_path / "news" / "README_라벨링.md").write_text(
        "# 안내\n\n## 판단 기준: 방향\n\n- **상승**: 오를 때.\n- **중립**: 애매할\n  때.\n\n"
        "## 예시 (합성)\n\n| 예시 제목 | 라벨 |\n|---|---|\n| 합성 예시 | 상승 |\n",
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture
def tokens(root):
    raw = ls.generate_tokens(root / "tokens.json")
    return {(o["domain"], o["annotator"]): t for t, o in raw.items()}


@pytest.fixture
def server(root, tokens):
    app = ls.LabelingApp(root, ls.load_tokens(root / "tokens.json"), root / "audit.jsonl")
    httpd = ls.make_server(app, "127.0.0.1", 0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def _get(base, path):
    try:
        with urllib.request.urlopen(base + path) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8")


def _post(base, payload, raw=None):
    data = raw if raw is not None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        base + "/api/labeling/label", data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def test_tokens_file_has_four_distinct_owner_only_tokens(root, tokens):
    assert set(tokens) == {(d, a) for d in ("news", "youtube") for a in ("A", "B")}
    assert len(set(tokens.values())) == 4
    assert (root / "tokens.json").stat().st_mode & 0o077 == 0


def test_session_returns_only_own_sheet(server, tokens):
    status, body = _get(server, f"/api/labeling/session?token={tokens['news', 'B']}")
    session = json.loads(body)
    assert status == 200
    assert (session["domain"], session["annotator"]) == ("news", "B")
    assert session["labels"] == ["상승", "하락", "중립"]
    assert [i["item_id"] for i in session["items"]] == ["N003", "N002", "N001"]
    assert session["items"][2]["text"] == "합성 제목 하나, 쉼표"
    assert session["progress"] == {"labeled": 0, "total": 3}
    assert session["guide"]["rules"] == ["상승: 오를 때.", "중립: 애매할 때."]
    assert session["guide"]["examples"] == [{"text": "합성 예시", "label": "상승"}]
    assert KEY_SECRET not in body and "model_label" not in body


def test_bad_or_missing_token_is_401_without_traceback(server, tokens):
    for path in ("/api/labeling/session", "/api/labeling/session?token=nope"):
        status, body = _get(server, path)
        assert status == 401
        assert "Traceback" not in body and "합성" not in body
    status, body = _post(server, {"token": "nope", "item_id": "N001", "label": "상승"})
    assert status == 401


def test_key_csv_and_other_paths_are_never_served(server, tokens):
    token = tokens["news", "A"]
    for path in ("/key.csv", "/news/key.csv", f"/api/labeling/key?token={token}", "/tokens.json"):
        status, body = _get(server, path)
        assert status == 404
        assert KEY_SECRET not in body and token not in body


def test_label_writes_only_own_sheet_and_audit(server, root, tokens):
    status, body = _post(server, {"token": tokens["news", "A"], "item_id": "N002", "label": "하락"})
    assert status == 200 and body["progress"] == {"labeled": 1, "total": 3}
    a = pd.read_csv(
        root / "news" / "sheet_annotator_A.csv",
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )
    b = pd.read_csv(
        root / "news" / "sheet_annotator_B.csv",
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )
    assert a.set_index("item_id").label.to_dict() == {"N001": "", "N002": "하락", "N003": ""}
    assert b.label.eq("").all()
    # B's session never sees A's label.
    _, body_b = _get(server, f"/api/labeling/session?token={tokens['news', 'B']}")
    assert "하락" not in json.dumps(json.loads(body_b)["items"], ensure_ascii=False)
    audit = [
        json.loads(line) for line in (root / "audit.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert audit[0]["item_id"] == "N002" and audit[0]["label"] == "하락"
    assert set(audit[0]) == {"ts", "domain", "annotator", "item_id", "label"}


def test_vocabulary_and_item_ownership_are_validated(server, root, tokens):
    before = (root / "news" / "sheet_annotator_A.csv").read_bytes()
    cases = [
        {"token": tokens["news", "A"], "item_id": "N001", "label": "긍정"},  # youtube vocabulary
        {"token": tokens["news", "A"], "item_id": "N001", "label": ""},
        {"token": tokens["news", "A"], "item_id": "Y001", "label": "상승"},  # other domain's item
        {"token": tokens["news", "A"], "item_id": "../key", "label": "상승"},
        {"token": tokens["news", "A"], "item_id": ["N001"], "label": "상승"},
    ]
    for payload in cases:
        status, body = _post(server, payload)
        assert status in (400, 404), payload
        assert "error" in body
    assert _post(server, None, raw=b"not json")[0] == 400
    assert (root / "news" / "sheet_annotator_A.csv").read_bytes() == before
    assert not (root / "audit.jsonl").exists()


def test_write_preserves_bom_order_quoting_and_line_endings(root):
    path = root / "news" / "sheet_annotator_A.csv"
    before = path.read_bytes()
    ls.write_label(path, "N003", "중립")
    after = path.read_bytes()
    assert after.startswith(b"\xef\xbb\xbf")
    assert after == before.replace('줄바꿈",\n'.encode(), '줄바꿈",중립\n'.encode())
    assert b"\r\n" in after  # the embedded CRLF inside the quoted cell survives
    assert not [p for p in path.parent.iterdir() if p.name.startswith(".labeling-")]


def test_written_sheet_still_feeds_agreement(root):
    for annotator in ("A", "B"):
        path = root / "news" / f"sheet_annotator_{annotator}.csv"
        for item_id, _ in NEWS_ROWS:
            ls.write_label(path, item_id, "중립")
    labels = ns._read_labels(root / "news" / "sheet_annotator_A.csv", ns.VOCABULARY["news"])
    assert labels.to_dict() == {"N001": "중립", "N002": "중립", "N003": "중립"}


def test_crlf_sheet_keeps_crlf(tmp_path):
    path = tmp_path / "sheet.csv"
    path.write_bytes(b"item_id,text,label\r\nX1,a,\r\nX2,b,\r\n")
    ls.write_label(path, "X2", "중립")
    assert path.read_bytes() == "item_id,text,label\r\nX1,a,\r\nX2,b,중립\r\n".encode()


def test_vocabulary_matches_news_sentiment():
    assert ls.VOCABULARY == ns.VOCABULARY
