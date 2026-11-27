"""Sanitize run metadata before presenting it to users."""

from __future__ import annotations

import math
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote, quote_plus, urlencode, urlsplit, urlunsplit

REDACTED = "[REDACTED]"
SENSITIVE_PARTS = (
    "key",
    "secret",
    "token",
    "password",
    "credential",
    "authorization",
)
SECRET_ENV_NAMES = (
    "DATA_GO_KR_SERVICE_KEY",
    "ECOS_API_KEY",
    "YOUTUBE_API_KEY",
)


def _is_sensitive_name(name: object) -> bool:
    lowered = str(name).casefold()
    return any(part in lowered for part in SENSITIVE_PARTS)


def _configured_secrets() -> tuple[str, ...]:
    return tuple(
        value for name in SECRET_ENV_NAMES if len(value := os.environ.get(name, "").strip()) >= 8
    )


def _redact_configured_values(value: str) -> str:
    sanitized = value
    for secret in _configured_secrets():
        variants = {secret, quote(secret, safe=""), quote_plus(secret, safe="")}
        for variant in variants:
            if variant:
                sanitized = sanitized.replace(variant, REDACTED)
    return sanitized


def _safe_netloc(parsed) -> str:
    hostname = parsed.hostname or ""
    if ":" in hostname and not hostname.startswith("["):
        hostname = f"[{hostname}]"
    try:
        port = parsed.port
    except ValueError:
        port = None
    return f"{hostname}:{port}" if port is not None else hostname


def _redact_ecos_path(path: str) -> str:
    segments = path.split("/")
    for index, segment in enumerate(segments[:-1]):
        if segment.casefold() == "statisticsearch" and segments[index + 1]:
            segments[index + 1] = REDACTED
    return "/".join(segments)


def _sanitize_string(value: str) -> str:
    sanitized = _redact_configured_values(value)
    parsed = urlsplit(sanitized)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return sanitized

    query = urlencode(
        [
            (name, REDACTED if _is_sensitive_name(name) else query_value)
            for name, query_value in parse_qsl(parsed.query, keep_blank_values=True)
        ],
        doseq=True,
    )
    return urlunsplit(
        (
            parsed.scheme,
            _safe_netloc(parsed),
            _redact_ecos_path(parsed.path),
            query,
            parsed.fragment,
        )
    )


def public_metadata(value: Any) -> Any:
    """Return a recursively JSON-safe copy with credentials redacted."""
    if isinstance(value, dict):
        return {
            str(name): REDACTED if _is_sensitive_name(name) else public_metadata(item)
            for name, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [public_metadata(item) for item in value]
    if isinstance(value, str):
        return _sanitize_string(value)
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Path):
        return _sanitize_string(str(value))
    return _sanitize_string(str(value))
