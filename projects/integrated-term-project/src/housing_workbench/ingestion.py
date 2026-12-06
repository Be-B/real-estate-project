"""Authenticated readers for the official housing and base-rate APIs.

The functions in this module return source-shaped records. Normalization into the
project's panel schema belongs in a later pipeline step.
"""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from typing import Any
from urllib.parse import quote, unquote

import pandas as pd
import requests


class SourceError(ValueError):
    """A sanitized source, transport, or response-contract failure."""


_MOLIT_ENDPOINTS = {
    "sale": ("https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade"),
    "rent": ("https://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent"),
}
_MOLIT_PAGE_SIZE = 1_000
_ECOS_PAGE_SIZE = 1_000
_MAX_PAGES = 1_000
_SUCCESS_CODES = {"00", "000"}
_MONTH_PATTERN = re.compile(r"\d{6}")


def _required_secret(value: str, source: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SourceError(f"{source}: 인증키가 설정되지 않았습니다.")
    return value.strip()


def _valid_month(value: str, field: str) -> str:
    if not isinstance(value, str) or not _MONTH_PATTERN.fullmatch(value):
        raise SourceError(f"입력 오류: {field}는 YYYYMM 형식이어야 합니다.")
    month_number = int(value[4:])
    if month_number < 1 or month_number > 12:
        raise SourceError(f"입력 오류: {field}의 월이 유효하지 않습니다.")
    return value


def _safe_get(client: Any, source: str, url: str, **kwargs: Any) -> Any:
    try:
        response = client.get(url, timeout=30, **kwargs)
    except Exception:
        raise SourceError(f"{source}: 네트워크 요청에 실패했습니다.") from None

    status = getattr(response, "status_code", None)
    if status != 200:
        label = str(status) if isinstance(status, int) else "unknown"
        raise SourceError(f"{source}: HTTP 응답 오류({label})입니다.")
    return response


def _response_bytes(response: Any, source: str) -> bytes:
    content = getattr(response, "content", None)
    if isinstance(content, bytes):
        return content
    if isinstance(content, str):
        return content.encode("utf-8")
    text = getattr(response, "text", None)
    if isinstance(text, str):
        return text.encode("utf-8")
    raise SourceError(f"{source}: 응답 본문이 없습니다.")


def _xml_text(parent: ET.Element | None, name: str) -> str | None:
    if parent is None:
        return None
    child = parent.find(name)
    if child is None or child.text is None:
        return None
    return child.text.strip()


def _parse_molit_page(response: Any) -> tuple[int, list[dict[str, str]]]:
    try:
        root = ET.fromstring(_response_bytes(response, "국토부 실거래가 API"))
    except ET.ParseError:
        raise SourceError("국토부 실거래가 API: XML 응답을 해석할 수 없습니다.") from None

    common_error = root.find(".//cmmMsgHeader")
    if common_error is not None:
        raise SourceError("국토부 실거래가 API: 인증 또는 요청 오류 응답입니다.")

    header = root.find("./header")
    if header is None:
        header = root.find(".//header")
    code = _xml_text(header, "resultCode")
    if code not in _SUCCESS_CODES:
        raise SourceError("국토부 실거래가 API: 소스 오류 응답입니다.")

    body = root.find("./body")
    if body is None:
        body = root.find(".//body")
    total_text = _xml_text(body, "totalCount")
    if total_text is None:
        raise SourceError("국토부 실거래가 API: totalCount가 없는 응답입니다.")
    try:
        total = int(total_text)
    except ValueError:
        raise SourceError("국토부 실거래가 API: totalCount가 유효하지 않습니다.") from None
    if total < 0:
        raise SourceError("국토부 실거래가 API: totalCount가 유효하지 않습니다.")

    records: list[dict[str, str]] = []
    if body is not None:
        for item in body.findall("./items/item"):
            record: dict[str, str] = {}
            for child in item:
                if child.tag in record:
                    raise SourceError("국토부 실거래가 API: 중복 필드가 있는 응답입니다.")
                record[child.tag] = (child.text or "").strip()
            records.append(record)
    return total, records


def fetch_molit(
    kind: str,
    gu_code: str,
    month: str,
    service_key: str,
    *,
    sale_service: str = "basic",
    session: Any = None,
) -> list[dict[str, str]]:
    """Fetch every page of monthly apartment sale or rent records.

    ``service_key`` may be copied from data.go.kr in URL-encoded form. It is
    decoded once before being handed to ``requests`` so the client performs one
    canonical query-string encoding pass.
    """

    if kind not in _MOLIT_ENDPOINTS:
        raise SourceError("입력 오류: kind는 sale 또는 rent여야 합니다.")
    if sale_service not in ("basic", "detailed"):
        raise SourceError("입력 오류: sale_service는 basic 또는 detailed여야 합니다.")
    if not isinstance(gu_code, str) or not re.fullmatch(r"\d{5}", gu_code):
        raise SourceError("입력 오류: gu_code는 법정동 코드 앞 5자리여야 합니다.")
    query_month = _valid_month(month, "month")
    key = unquote(_required_secret(service_key, "국토부 실거래가 API"))
    if not key:
        raise SourceError("국토부 실거래가 API: 인증키가 설정되지 않았습니다.")

    client = session if session is not None else requests.Session()
    endpoint = _MOLIT_ENDPOINTS[kind]
    if kind == "sale" and sale_service == "detailed":
        endpoint = (
            "https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"
        )
    records: list[dict[str, str]] = []
    expected_total: int | None = None
    page = 1

    while True:
        if page > _MAX_PAGES:
            raise SourceError("국토부 실거래가 API: 페이지 수가 안전 한도를 넘었습니다.")
        response = _safe_get(
            client,
            "국토부 실거래가 API",
            endpoint,
            params={
                "LAWD_CD": gu_code,
                "DEAL_YMD": query_month,
                "serviceKey": key,
                "pageNo": page,
                "numOfRows": _MOLIT_PAGE_SIZE,
            },
        )
        page_total, page_records = _parse_molit_page(response)
        if expected_total is None:
            expected_total = page_total
            if expected_total > _MOLIT_PAGE_SIZE * _MAX_PAGES:
                raise SourceError("국토부 실거래가 API: 결과 크기가 안전 한도를 넘었습니다.")
        elif page_total != expected_total:
            raise SourceError("국토부 실거래가 API: 페이지 사이 totalCount가 달라졌습니다.")

        if not page_records and len(records) < expected_total:
            raise SourceError("국토부 실거래가 API: 전체 결과 전에 빈 페이지가 반환됐습니다.")
        records.extend(page_records)
        if len(records) > expected_total:
            raise SourceError("국토부 실거래가 API: totalCount보다 많은 행이 반환됐습니다.")
        if len(records) == expected_total:
            return records
        page += 1


def _response_json(response: Any) -> Mapping[str, Any]:
    try:
        payload = response.json()
    except Exception:
        raise SourceError("한국은행 ECOS API: JSON 응답을 해석할 수 없습니다.") from None
    if not isinstance(payload, Mapping):
        raise SourceError("한국은행 ECOS API: JSON 객체가 아닌 응답입니다.")
    return payload


def _parse_ecos_page(payload: Mapping[str, Any]) -> tuple[int, list[Mapping[str, Any]]]:
    if "RESULT" in payload:
        raise SourceError("한국은행 ECOS API: 소스 오류 응답입니다.")
    block = payload.get("StatisticSearch")
    if not isinstance(block, Mapping):
        raise SourceError("한국은행 ECOS API: StatisticSearch가 없는 응답입니다.")
    if "RESULT" in block:
        raise SourceError("한국은행 ECOS API: 소스 오류 응답입니다.")

    total = block.get("list_total_count")
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        raise SourceError("한국은행 ECOS API: list_total_count가 유효하지 않습니다.")
    rows = block.get("row", [])
    if rows is None:
        rows = []
    if not isinstance(rows, list) or any(not isinstance(row, Mapping) for row in rows):
        raise SourceError("한국은행 ECOS API: row 형식이 유효하지 않습니다.")
    return total, rows


def fetch_ecos(
    start: str,
    end: str,
    api_key: str,
    *,
    session: Any = None,
) -> pd.DataFrame:
    """Fetch the complete monthly BOK base-rate series for an inclusive range."""

    start_month = _valid_month(start, "start")
    end_month = _valid_month(end, "end")
    if start_month > end_month:
        raise SourceError("입력 오류: start는 end보다 늦을 수 없습니다.")
    key = _required_secret(api_key, "한국은행 ECOS API")
    safe_key = quote(key, safe="")
    client = session if session is not None else requests.Session()

    raw_rows: list[Mapping[str, Any]] = []
    expected_total: int | None = None
    first_row = 1
    page = 1
    while True:
        if page > _MAX_PAGES:
            raise SourceError("한국은행 ECOS API: 페이지 수가 안전 한도를 넘었습니다.")
        last_row = first_row + _ECOS_PAGE_SIZE - 1
        url = (
            f"https://ecos.bok.or.kr/api/StatisticSearch/{safe_key}/json/kr/"
            f"{first_row}/{last_row}/722Y001/M/{start_month}/{end_month}/0101000"
        )
        response = _safe_get(client, "한국은행 ECOS API", url)
        page_total, page_rows = _parse_ecos_page(_response_json(response))
        if expected_total is None:
            expected_total = page_total
            if expected_total > _ECOS_PAGE_SIZE * _MAX_PAGES:
                raise SourceError("한국은행 ECOS API: 결과 크기가 안전 한도를 넘었습니다.")
        elif page_total != expected_total:
            raise SourceError("한국은행 ECOS API: 페이지 사이 전체 행 수가 달라졌습니다.")

        if not page_rows and len(raw_rows) < expected_total:
            raise SourceError("한국은행 ECOS API: 전체 결과 전에 빈 페이지가 반환됐습니다.")
        raw_rows.extend(page_rows)
        if len(raw_rows) > expected_total:
            raise SourceError("한국은행 ECOS API: 전체 행 수보다 많은 행이 반환됐습니다.")
        if len(raw_rows) == expected_total:
            break
        first_row += _ECOS_PAGE_SIZE
        page += 1

    normalized: list[dict[str, object]] = []
    seen_months: set[str] = set()
    for raw in raw_rows:
        time_value = raw.get("TIME")
        value = raw.get("DATA_VALUE")
        unit = raw.get("UNIT_NAME")
        if not isinstance(time_value, str):
            raise SourceError("한국은행 ECOS API: TIME이 없는 행입니다.")
        row_month = _valid_month(time_value.strip(), "TIME")
        if row_month < start_month or row_month > end_month:
            raise SourceError("한국은행 ECOS API: 요청 범위 밖의 월이 반환됐습니다.")
        if row_month in seen_months:
            raise SourceError("한국은행 ECOS API: 같은 월이 중복 반환됐습니다.")
        seen_months.add(row_month)
        try:
            rate = float(value)
        except (TypeError, ValueError):
            raise SourceError("한국은행 ECOS API: DATA_VALUE가 숫자가 아닙니다.") from None
        if not math.isfinite(rate) or rate < 0:
            raise SourceError("한국은행 ECOS API: 기준금리 값이 유효하지 않습니다.")
        if not isinstance(unit, str) or not unit.strip():
            raise SourceError("한국은행 ECOS API: UNIT_NAME이 없는 행입니다.")
        if unit.strip() not in ("연%", "%"):
            raise SourceError("한국은행 ECOS API: 예상한 금리 단위(연%)가 아닙니다.")
        normalized.append(
            {
                "month": f"{row_month[:4]}-{row_month[4:]}",
                "base_rate": rate,
                "unit": unit.strip(),
            }
        )

    return pd.DataFrame(normalized, columns=["month", "base_rate", "unit"]).sort_values(
        "month", ignore_index=True
    )
