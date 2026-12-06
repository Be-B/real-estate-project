import os

# One test process now loads both xgboost (1부) and torch (housing_nsi). On this Mac their two
# OpenMP runtimes segfault or deadlock together unless OpenMP is single-threaded; set before
# either library is imported. The analysis pipelines never load both in one process.
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_demo_default(monkeypatch):
    """UI tests must not depend on a developer's packaged/live dataset."""
    monkeypatch.setenv("HOUSING_DEMO", "1")
    monkeypatch.delenv("HOUSING_ARTIFACT_DIR", raising=False)
