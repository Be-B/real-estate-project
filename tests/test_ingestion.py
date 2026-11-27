"""Contract tests for authenticated official API readers (no live network)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd
import pytest

from housing_workbench.ingestion import SourceError, fetch_ecos, fetch_molit


@dataclass
class FakeResponse:
    status_code: int = 200
    content: bytes = b""
    payload: Any = None

    def json(self) -> Any:
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class FakeSession:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append((url, kwargs))
        if not self.responses:
            raise AssertionError("unexpected network call")
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def molit_xml(total: int, records: list[dict[str, str]], code: str = "000") -> bytes:
    items = "".join(
        "<item>" + "".join(f"<{key}>{value}</{key}>" for key, value in row.items()) + "</item>"
        for row in records
    )
    return (
        f"<response><header><resultCode>{code}</resultCode><resultMsg>OK</resultMsg></header>"
        f"<body><items>{items}</items><numOfRows>1000</numOfRows>"
        f"<pageNo>1</pageNo><totalCount>{total}</totalCount></body></response>"
    ).encode()


def ecos_payload(total: int, rows: list[dict[str, str]]) -> dict[str, Any]:
    return {"StatisticSearch": {"list_total_count": total, "row": rows}}


def ecos_row(month: str, value: str = "3.50", unit: str = "연%") -> dict[str, str]:
    return {"TIME": month, "DATA_VALUE": value, "UNIT_NAME": unit}


def test_molit_decodes_key_once_trims_records_and_uses_sale_endpoint() -> None:
    session = FakeSession(
        [
            FakeResponse(
                content=molit_xml(1, [{"aptNm": "  한강아파트  ", "dealAmount": " 10,000 "}])
            )
        ]
    )

    rows = fetch_molit("sale", "11110", "202601", "abc%2Fdef%2B%3D%3D", session=session)

    assert rows == [{"aptNm": "한강아파트", "dealAmount": "10,000"}]
    url, kwargs = session.calls[0]
    assert url.endswith("RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade")
    assert kwargs["params"] == {
        "LAWD_CD": "11110",
        "DEAL_YMD": "202601",
        "serviceKey": "abc/def+==",
        "pageNo": 1,
        "numOfRows": 1000,
    }
    assert kwargs["timeout"] == 30


def test_molit_reads_all_pages_and_uses_rent_endpoint() -> None:
    first = [{"id": str(index)} for index in range(1_000)]
    session = FakeSession(
        [
            FakeResponse(content=molit_xml(1_001, first)),
            FakeResponse(content=molit_xml(1_001, [{"id": "1000"}])),
        ]
    )

    rows = fetch_molit("rent", "11680", "202512", "secret", session=session)

    assert len(rows) == 1_001
    assert rows[-1] == {"id": "1000"}
    assert len(session.calls) == 2
    assert "RTMSDataSvcAptRent" in session.calls[0][0]
    assert session.calls[1][1]["params"]["pageNo"] == 2


def test_detailed_sale_can_be_selected_without_changing_auth_contract():
    session = FakeSession([FakeResponse(content=molit_xml(0, []))])
    assert (
        fetch_molit("sale", "11680", "202410", "test-key", sale_service="detailed", session=session)
        == []
    )
    assert session.calls[0][0].endswith("RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev")
    assert session.calls[0][1]["params"]["LAWD_CD"] == "11680"


@pytest.mark.parametrize(
    ("kind", "gu_code", "month", "key"),
    [
        ("other", "11110", "202601", "key"),
        ("sale", "1111", "202601", "key"),
        ("sale", "11110", "202613", "key"),
        ("sale", "11110", "202601", ""),
    ],
)
def test_molit_rejects_invalid_inputs(kind: str, gu_code: str, month: str, key: str) -> None:
    with pytest.raises(SourceError):
        fetch_molit(kind, gu_code, month, key, session=FakeSession([]))


def test_molit_distinguishes_genuine_empty_result_from_early_empty_page() -> None:
    empty = FakeSession([FakeResponse(content=molit_xml(0, []))])
    assert fetch_molit("sale", "11110", "202601", "key", session=empty) == []

    first = [{"id": str(index)} for index in range(1_000)]
    incomplete = FakeSession(
        [FakeResponse(content=molit_xml(1_001, first)), FakeResponse(content=molit_xml(1_001, []))]
    )
    with pytest.raises(SourceError, match="빈 페이지"):
        fetch_molit("sale", "11110", "202601", "key", session=incomplete)


def test_molit_rejects_changed_total_and_source_error_envelopes() -> None:
    first = [{"id": str(index)} for index in range(1_000)]
    changed = FakeSession(
        [
            FakeResponse(content=molit_xml(1_001, first)),
            FakeResponse(content=molit_xml(1_002, [{"id": "last"}])),
        ]
    )
    with pytest.raises(SourceError, match="totalCount"):
        fetch_molit("sale", "11110", "202601", "key", session=changed)

    header_error = FakeSession([FakeResponse(content=molit_xml(0, [], code="30"))])
    with pytest.raises(SourceError, match="소스 오류"):
        fetch_molit("sale", "11110", "202601", "key", session=header_error)

    auth_xml = b"<OpenAPI_ServiceResponse><cmmMsgHeader><errMsg>bad key</errMsg></cmmMsgHeader></OpenAPI_ServiceResponse>"
    auth_error = FakeSession([FakeResponse(content=auth_xml)])
    with pytest.raises(SourceError, match="인증 또는 요청 오류"):
        fetch_molit("sale", "11110", "202601", "key", session=auth_error)


def test_transport_errors_never_expose_molit_key_or_url() -> None:
    secret = "very-secret-key"
    session = FakeSession([RuntimeError(f"failed URL serviceKey={secret}")])

    with pytest.raises(SourceError) as caught:
        fetch_molit("sale", "11110", "202601", secret, session=session)

    message = str(caught.value)
    assert secret not in message
    assert "serviceKey" not in message
    assert "http" not in message.lower()

    http_error = FakeSession([FakeResponse(status_code=403, content=b"secret response")])
    with pytest.raises(SourceError, match=r"HTTP 응답 오류\(403\)") as http_caught:
        fetch_molit("sale", "11110", "202601", secret, session=http_error)
    assert secret not in str(http_caught.value)

    malformed = FakeSession([FakeResponse(content=b"<not-closed>")])
    with pytest.raises(SourceError, match="XML 응답"):
        fetch_molit("sale", "11110", "202601", secret, session=malformed)


def test_ecos_single_month_has_stable_schema_and_encoded_key() -> None:
    session = FakeSession([FakeResponse(payload=ecos_payload(1, [ecos_row("202601")]))])

    frame = fetch_ecos("202601", "202601", "abc/def", session=session)

    pd.testing.assert_frame_equal(
        frame,
        pd.DataFrame([{"month": "2026-01", "base_rate": 3.5, "unit": "연%"}]),
    )
    url, kwargs = session.calls[0]
    assert "/abc%2Fdef/json/kr/1/1000/722Y001/M/202601/202601/0101000" in url
    assert kwargs == {"timeout": 30}


def test_ecos_reads_all_windows_and_sorts_months() -> None:
    first = [
        ecos_row(f"{2014 + index // 12:04d}{index % 12 + 1:02d}", "1.0") for index in range(1_000)
    ]
    session = FakeSession(
        [
            FakeResponse(payload=ecos_payload(1_001, first)),
            FakeResponse(payload=ecos_payload(1_001, [ecos_row("209705", "2.0")])),
        ]
    )

    frame = fetch_ecos("201401", "209705", "key", session=session)

    assert len(frame) == 1_001
    assert frame.iloc[0]["month"] == "2014-01"
    assert frame.iloc[-1]["month"] == "2097-05"
    assert "/1001/2000/" in session.calls[1][0]


@pytest.mark.parametrize(
    "payload",
    [
        {"RESULT": {"CODE": "ERROR-301", "MESSAGE": "bad key"}},
        {"StatisticSearch": {"RESULT": {"CODE": "INFO-200"}}},
        {"unexpected": {}},
        {"StatisticSearch": {"list_total_count": "1", "row": []}},
    ],
)
def test_ecos_rejects_error_and_unexpected_envelopes(payload: dict[str, Any]) -> None:
    with pytest.raises(SourceError):
        fetch_ecos("202601", "202601", "key", session=FakeSession([FakeResponse(payload=payload)]))


def test_ecos_rejects_changed_total_and_malformed_json() -> None:
    first = [ecos_row(f"{2014 + index // 12:04d}{index % 12 + 1:02d}") for index in range(1_000)]
    changed = FakeSession(
        [
            FakeResponse(payload=ecos_payload(1_001, first)),
            FakeResponse(payload=ecos_payload(1_002, [ecos_row("209705")])),
        ]
    )
    with pytest.raises(SourceError, match="전체 행 수"):
        fetch_ecos("201401", "209706", "key", session=changed)

    malformed = FakeSession([FakeResponse(payload=ValueError("bad JSON"))])
    with pytest.raises(SourceError, match="JSON 응답"):
        fetch_ecos("202601", "202601", "key", session=malformed)


@pytest.mark.parametrize(
    "rows",
    [
        [ecos_row("202601"), ecos_row("202601")],
        [ecos_row("202601", "NaN")],
        [ecos_row("202601", "-1")],
        [{"TIME": "202601", "DATA_VALUE": "1.0"}],
        [ecos_row("202602")],
    ],
)
def test_ecos_rejects_invalid_rows(rows: list[dict[str, str]]) -> None:
    with pytest.raises(SourceError):
        fetch_ecos(
            "202601",
            "202601",
            "key",
            session=FakeSession([FakeResponse(payload=ecos_payload(len(rows), rows))]),
        )


def test_ecos_rejects_invalid_dates_and_redacts_transport_error() -> None:
    with pytest.raises(SourceError):
        fetch_ecos("202613", "202601", "key", session=FakeSession([]))
    with pytest.raises(SourceError):
        fetch_ecos("202602", "202601", "key", session=FakeSession([]))
    with pytest.raises(SourceError):
        fetch_ecos("202601", "202601", "", session=FakeSession([]))

    secret = "ecos-secret"
    with pytest.raises(SourceError) as caught:
        fetch_ecos(
            "202601",
            "202601",
            secret,
            session=FakeSession([RuntimeError(f"failed {secret} URL")]),
        )
    assert secret not in str(caught.value)
    assert "http" not in str(caught.value).lower()


def test_ecos_allows_structurally_valid_empty_result() -> None:
    frame = fetch_ecos(
        "202601",
        "202601",
        "key",
        session=FakeSession([FakeResponse(payload=ecos_payload(0, []))]),
    )
    assert frame.empty
    assert list(frame.columns) == ["month", "base_rate", "unit"]
