import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _module():
    spec = importlib.util.spec_from_file_location(
        "bigkinds_wide_project", ROOT / "scripts" / "bigkinds_wide_project.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeScorer:
    id2label = {0: "negative", 1: "positive", 2: "neutral"}
    metadata = {"device": "cpu"}
    max_length = 256

    def __init__(self):
        self.seen = []

    def __call__(self, texts):
        self.seen.extend(texts)
        return np.array([[0.1, 0.8, 0.1] if "상승" in t else [0.7, 0.1, 0.2] for t in texts])


def _frame():
    return pd.DataFrame(
        {
            "뉴스 식별자": ["a1", "a2", "a3"],
            "일자": ["20200101", "20200102", "20200103"],
            "언론사": ["P", "P", "Q"],
            "기고자": ["기자1", "기자2", "기자3"],
            "제목": ["t1", "t2", "t3"],
            "위치": ["송파구,잠실동", "", "마포"],
            "본문": ["집값 상승" + "가" * 300, "하락", None],
            "URL": ["u", "u", "u"],
            "분석제외 여부": ["", "", ""],
        }
    )


def test_project_frame_scores_body_in_memory_and_keeps_only_allowed_columns():
    module = _module()
    scorer = FakeScorer()
    kept, scores, checks = module.project_frame(_frame(), 3, scorer)
    assert list(kept.columns) == module.KEEP
    assert "본문" not in kept and "URL" not in kept and "기고자" not in kept
    assert max(map(len, scorer.seen)) == module.BODY_CHARS
    assert scores.polarity.iloc[0] == pytest.approx(0.7)
    assert scores.polarity.iloc[1] == pytest.approx(-0.6)
    assert np.isnan(scores.polarity.iloc[2]) and not scores.has_body.iloc[2]
    assert checks["rows_with_body"] == 2 and checks["rows_with_locations"] == 2


def test_project_frame_rejects_count_mismatch_and_missing_body():
    module = _module()
    with pytest.raises(ValueError, match="화면 건수"):
        module.project_frame(_frame(), 4, FakeScorer())
    with pytest.raises(ValueError, match="열 없음"):
        module.project_frame(_frame().drop(columns="본문"), 3, FakeScorer())


def test_project_writes_no_body_text_and_deletes_original(tmp_path):
    module = _module()
    incoming = tmp_path / "NewsResult_20200101-20200131.xlsx"
    incoming.write_bytes(b"xlsx")
    module._xlsx_cells = lambda path: _frame()
    out = tmp_path / "out"
    meta = module.project(incoming, 3, FakeScorer(), out=out)
    assert not incoming.exists()
    written = "".join(p.read_text(encoding="utf-8-sig") for p in out.rglob("*.*"))
    assert "집값 상승" not in written and "기자1" not in written
    assert meta["start"] == "20200101" and meta["body_scores"]["body_text_written"] is False
    sidecar = json.loads((out / "NewsResult_20200101-20200131.json").read_text())
    assert sidecar["source"] == module.SOURCE

    from housing_workbench.news_sentiment import load_articles

    articles = load_articles([out / sidecar["file"]])
    assert set(articles.article_id) == {"a1", "a2", "a3"}
