import pytest


@pytest.fixture(autouse=True)
def isolated_demo_default(monkeypatch):
    """UI tests must not depend on a developer's packaged/live dataset."""
    monkeypatch.setenv("HOUSING_DEMO", "1")
    monkeypatch.delenv("HOUSING_ARTIFACT_DIR", raising=False)
