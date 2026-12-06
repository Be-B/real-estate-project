"""Tests for public metadata redaction."""

import json
from datetime import date
from pathlib import Path
from urllib.parse import quote

from housing_workbench.metadata import REDACTED, public_metadata


def test_nested_secrets_are_redacted_but_reproducibility_fields_survive(monkeypatch) -> None:
    data_key = "public-portal-fake-key-123"
    ecos_key = "ecos-fake-key-456"
    youtube_key = "youtube-fake-key-789"
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", data_key)
    monkeypatch.setenv("ECOS_API_KEY", ecos_key)
    monkeypatch.setenv("YOUTUBE_API_KEY", youtube_key)
    metadata = {
        "run_id": "real-v3",
        "created_at": "2026-11-26",
        "price_unit": "만원/㎡",
        "input_hashes": {"panel_sha256": "abc123"},
        "runtime": {"api_key": data_key, "normal": "kept"},
        "inputs": [{"token": youtube_key}, {"source": f"prefix:{ecos_key}:suffix"}],
    }

    safe = public_metadata(metadata)
    rendered = json.dumps(safe, ensure_ascii=False)

    assert safe["run_id"] == "real-v3"
    assert safe["price_unit"] == "만원/㎡"
    assert safe["input_hashes"]["panel_sha256"] == "abc123"
    assert safe["runtime"] == {"api_key": REDACTED, "normal": "kept"}
    assert safe["inputs"][0]["token"] == REDACTED
    assert all(secret not in rendered for secret in (data_key, ecos_key, youtube_key))


def test_urls_remove_userinfo_sensitive_query_and_ecos_auth_path() -> None:
    metadata = {
        "normal_source": "https://example.com/open/data?month=202401",
        "protected_source": (
            "https://user:pass@example.com/x?serviceKey=abc123&month=202401&access_token=z9"
        ),
        "ecos_source": (
            "https://ecos.bok.or.kr/api/StatisticSearch/AUTH-VALUE/json/kr/1/10/722Y001/M"
        ),
        "malformed_port": "https://user:pass@example.com:not-a-port/x?api_key=hidden",
    }

    safe = public_metadata(metadata)

    assert safe["normal_source"] == "https://example.com/open/data?month=202401"
    assert "user" not in safe["protected_source"]
    assert "pass" not in safe["protected_source"]
    assert "abc123" not in safe["protected_source"]
    assert "z9" not in safe["protected_source"]
    assert "month=202401" in safe["protected_source"]
    assert "AUTH-VALUE" not in safe["ecos_source"]
    assert "StatisticSearch" in safe["ecos_source"]
    assert safe["malformed_port"] == "https://example.com/x?api_key=%5BREDACTED%5D"


def test_known_environment_values_are_removed_in_plain_and_encoded_forms(monkeypatch) -> None:
    secret = "fake/key+with spaces"
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", secret)

    safe = public_metadata(
        [
            f"header {secret} footer",
            f"https://example.com/path/{quote(secret, safe='')}/file",
        ]
    )

    assert all(secret not in value for value in safe)
    assert quote(secret, safe="") not in safe[1]
    assert all(REDACTED in value for value in safe)


def test_output_is_strict_json_safe_and_normal_values_are_preserved() -> None:
    safe = public_metadata(
        {
            "period": ("2024-01", "2025-12"),
            "generated_on": date(2026, 11, 26),
            "artifact_path": Path("public_artifacts/current/manifest.json"),
            "missing": float("nan"),
        }
    )

    assert safe == {
        "period": ["2024-01", "2025-12"],
        "generated_on": "2026-11-26",
        "artifact_path": "public_artifacts/current/manifest.json",
        "missing": None,
    }
    json.dumps(safe, allow_nan=False)
