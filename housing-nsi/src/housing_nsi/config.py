"""Paths and fixed constants (docs/protocol.md §3, §9).

The source corpus lives in the parent ``term_project`` repository (this package sits in its
``housing-nsi/`` folder since 2026-12-05) and is read only: nothing in this package writes there. Private outputs go to this repository's git-ignored ``data/``.
"""

from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get("HOUSING_NSI_SOURCE", REPO.parent)).resolve()
WIDE_V2 = SOURCE / "data" / "raw" / "bigkinds-wide-v2"
KB_DIR = SOURCE / "data" / "raw" / "kb"
POLICY_EVENTS = SOURCE / "data" / "reference" / "policy_events.csv"
# Earlier human label kits in term_project; their titles are excluded from the gold set.
EARLIER_KITS = [
    SOURCE / "data" / "processed" / "label-kit-v2" / "sheet.csv",
    SOURCE / "data" / "processed" / "label-kit-v3" / "sheet.csv",
]

DATA = REPO / "data"
GOLD_DIR = DATA / "goldset-v1"
GOLD_WORKBOOK = GOLD_DIR / "부동산NSI-골드라벨.xlsx"
LLM_SAMPLE_DIR = DATA / "llm-sample-v1"

# Corpus span (protocol §3): monthly files 2014-01 .. 2026-11.
FIRST_MONTH = "2014-01"
LAST_MONTH = "2026-11"
# Training-label period and out-of-time (OOT) period (protocol §4.1).
TRAIN_PERIOD = ("2014-01-01", "2019-12-31")
OOT_PERIOD = ("2020-01-01", "2026-11-30")
# Standardisation base period for NSI = 100 + 10 z (protocol §6).
BASE_PERIOD = ("2014-01", "2019-12")

SEED = 20261203
