"""Checks for analysis/build_results.py.

    pytest analysis/

1. results/selected.csv is what the script builds now (the committed table is not stale).
2. Every value in results/selected.csv equals the value in its source file, re-read here with a
   separate reader (not the script's ``lookup``), and every source file is inside this repository.
3. The 139 rows ported from the question-by-question selection equal its original output
   (``results/source/integrated-term-project/select-v1/selected_owner.csv``) in values, keys and source
   files; the only allowed differences are the question/role moves listed in ``RELABEL_RULES``.
"""

from __future__ import annotations

import importlib.util
import json
import math
import re
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
SELECTED = REPO / "results/selected.csv"
OWNER = REPO / "results/source/integrated-term-project/select-v1/selected_owner.csv"
VALUE_COLUMNS = ["estimate", "lo", "hi", "n", "value_text"]
KEY_OF = {"estimate": "key_estimate", "lo": "key_lo", "hi": "key_hi", "n": "key_n", "value_text": "key_text"}


def _module():
    spec = importlib.util.spec_from_file_location("build_results", REPO / "analysis/build_results.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def _same(a, b) -> bool:
    if _missing(a) and _missing(b):
        return True
    if _missing(a) or _missing(b):
        return False
    try:
        return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-12)
    except (TypeError, ValueError):
        return str(a) == str(b)


def _read(path: Path, key: str):
    """Independent reader for the four key forms."""
    kind, spec = key.split(":", 1)
    if kind == "json":
        value = json.loads(path.read_text(encoding="utf-8"))
        for token in spec.split("/"):
            if value is None:
                return None
            value = value[int(token)] if isinstance(value, list) else value[token]
        return value
    if kind == "re":
        return ", ".join(re.search(spec, path.read_text(encoding="utf-8")).groups())
    frame = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    where, column = spec.rsplit("|", 1)
    rows = frame
    for cond in where.split(";") if where else []:
        col, val = cond.split("=", 1)
        rows = rows[rows[col] == val]
    if kind == "count":
        if column == "*":
            return len(rows)
        col, limit = column.split("<", 1)
        return int((pd.to_numeric(rows[col]) < float(limit)).sum())
    assert len(rows) == 1, f"{path.name} {key}: {len(rows)} rows"
    text = rows.iloc[0][column]
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return text


@pytest.fixture(scope="module")
def table() -> pd.DataFrame:
    return pd.read_csv(SELECTED)


def test_committed_table_is_current(table):
    _, built, _ = _module().build()
    assert len(built) == len(table)
    for column in ["question", "role", "analysis", "quantity", "source"]:
        assert built[column].tolist() == table[column].tolist(), column
    for column in VALUE_COLUMNS:
        for i, (a, b) in enumerate(zip(built[column], table[column], strict=True)):
            assert _same(a, b), (i, column, a, b)


def test_every_value_equals_its_source(table):
    checked = 0
    for row in table.itertuples():
        path = (REPO / row.source).resolve()
        assert path.is_relative_to(REPO) and path.exists(), row.source
        for column in VALUE_COLUMNS:
            key = getattr(row, KEY_OF[column])
            stored = getattr(row, column)
            if _missing(key):
                assert _missing(stored), (row.Index, column)
                continue
            assert _same(stored, _read(path, key)), (row.Index, row.quantity, column, stored)
            checked += 1
    assert checked > len(table)


def test_ported_rows_match_original_selection(table):
    owner = pd.read_csv(OWNER)
    module = _module()
    assert len(owner) == module.N_PORTED == 139
    ported = table.iloc[: len(owner)].reset_index(drop=True)
    for column in ["analysis", "quantity", "source"] + list(KEY_OF.values()):
        left = ported[column].where(ported[column].notna(), None).tolist()
        right = owner[column].where(owner[column].notna(), None).tolist()
        assert left == right, column
    for column in VALUE_COLUMNS:
        for i, (a, b) in enumerate(zip(ported[column], owner[column], strict=True)):
            assert _same(a, b), (i, column, a, b)
    moved = 0
    for i in range(len(owner)):
        original = owner.iloc[i].to_dict()
        expected = module._relabel(original) or (original["question"], original["role"])
        assert (ported.at[i, "question"], ported.at[i, "role"]) == expected, i
        moved += expected != (original["question"], original["role"])
    assert moved == 14 + 14 + 4  # 14 price-measurement rows to RQ1; 14 loss-by-year rows; 4 KPI rows renamed


def test_no_missing_sources():
    result = json.loads((REPO / "results/selected.json").read_text(encoding="utf-8"))
    assert result["sources_not_found"] == []
    assert result["rows"] == len(pd.read_csv(SELECTED))


def test_source_copies_match_recorded_hashes():
    import hashlib

    listing = pd.read_csv(REPO / "results/source/SHA256.csv")
    for row in listing.itertuples():
        data = (REPO / row.path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row.sha256, row.path
    copied = {p.relative_to(REPO).as_posix() for p in (REPO / "results/source/integrated-term-project").rglob("*") if p.is_file()}
    assert copied == set(listing.path), copied ^ set(listing.path)
