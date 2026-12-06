import zipfile

import pandas as pd
import pytest

from housing_workbench import kb_data
from housing_workbench.districts import DISTRICTS

NORTH = list(kb_data.KB_ZONES["강북14개구"])
SOUTH = list(kb_data.KB_ZONES["강남11개구"])


def _column(index: int) -> str:
    name = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def _sheet_xml(rows: list[list[object]]) -> str:
    body = []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, value in enumerate(row):
            if value is None or value == "":
                continue
            ref = f"{_column(c)}{r}"
            if isinstance(value, int | float):
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is></c>')
        body.append(f'<row r="{r}">{"".join(cells)}</row>')
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    return f'<worksheet xmlns="{ns}"><sheetData>{"".join(body)}</sheetData></worksheet>'


def write_xlsx(path, sheets: dict[str, list[list[object]]]) -> None:
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    entries = "".join(
        f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>' for i, name in enumerate(sheets, 1)
    )
    rels = "".join(
        f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml" Type="x"/>'
        for i in range(1, len(sheets) + 1)
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets>{entries}</sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{rels}</Relationships>",
        )
        for i, rows in enumerate(sheets.values(), 1):
            archive.writestr(f"xl/worksheets/sheet{i}.xml", _sheet_xml(rows))


def _index_sheet(labels, start=100.0, gu_split_rows=True):
    """Like 2.매매APT: zone names in row 2, gu names in row 3, English row 4."""
    header1 = ["구분", "전국", "서울특별시", "강북\n14개구", *[""] * 14, "강남\n11개구"]
    header1 += [""] * 11 + ["6개광역시", "부산광역시", ""]
    header2 = ["", "", "", "", *NORTH, "", *SOUTH, "", "", "중구"]
    english = ["Classification", "Total", "Seoul", "N", *["x"] * 14, "S", *["y"] * 11]
    rows = [["title (2026.01=100.0)"], header1, header2, english]
    for i, label in enumerate(labels):
        value = start + i
        rows.append(
            [label, value, value, value, *[value + 1] * 14, value, *[value + 2] * 11, 1, 1, 999]
        )
    return rows


def _survey_sheet(labels, item="매수우위지수", items=("매도자 많음", "매수자 많음", "비슷함")):
    width = len(items) + 1
    regions = ["전국 Total", "서울특별시 Seoul", "강북14개구 Northern seoul", "강남11개구 Southern"]
    regions += ["부산광역시  Busan"]
    row1, row2 = [""], [""]
    for region in regions:
        row1 += [region] + [""] * (width - 1)
        row2 += [*items, item]
    rows = [["", "title"], row1, row2, ["", *["eng"] * (width * len(regions))]]
    for i, label in enumerate(labels):
        line = [label]
        for r in range(len(regions)):
            line += [10] * len(items) + [50 + r + i]
        rows.append(line)
    return rows


def test_parse_month_labels_handles_year_tokens_notes_and_rollover():
    labels = ["'98.12", "'99.1", "2", "노트", "", "86.1", "2000.1", "11", "12", "2024.1"]
    parsed = kb_data.parse_month_labels(labels)
    assert parsed == [
        "1998-12", "1999-01", "1999-02", None, None, "1986-01", "2000-01", "2000-11",
        "2000-12", "2024-01",
    ]  # fmt: skip
    # bare month that does not increase rolls the year forward
    assert kb_data.parse_month_labels(["'05.11", "12", "1"]) == ["2005-11", "2005-12", "2006-01"]


def test_excel_serial_date():
    assert kb_data.excel_serial_date("39545") == "2008-04-07"
    assert kb_data.excel_serial_date("구분") is None
    assert kb_data.excel_serial_date("") is None


def test_seoul_columns_stop_at_other_cities():
    names = [
        "구분",
        "전국",
        "서울특별시",
        "강북14개구",
        "종로구",
        "강남11개구",
        "강남구",
        "부산광역시",
        "중구",
    ]
    columns = kb_data.seoul_columns(names)
    assert columns["서울"] == ("seoul", 2)
    assert columns["강북14개구"] == ("권역", 3)
    assert columns["종로구"] == ("gu", 4)
    assert "중구" not in columns  # Busan's 중구 is outside the Seoul block


def _monthly_book(path, labels):
    write_xlsx(
        path,
        {
            "2.매매APT": _index_sheet(labels),
            "21.매수우위": _survey_sheet(labels),
            "22.매매거래활발": _survey_sheet(
                labels, "매매거래활발지수", ("활발함", "보통", "한산함")
            ),
            "25.KB부동산 매매가격 전망지수": _survey_sheet(
                labels,
                "KB부동산 매매전망지수",
                ("크게상승", "약간상승", "보통", "약간하락", "크게하락"),
            ),
            "28.아파트매매전세비": _index_sheet(labels, start=50.0),
        },
    )


def test_build_monthly_tidy_table(tmp_path):
    path = tmp_path / "m.xlsx"
    _monthly_book(path, ["'25.11", "12", "안내 문구", "2026.1", "2"])
    table = kb_data.build_monthly(path)
    assert list(table.columns) == kb_data.MONTHLY_COLUMNS
    assert sorted(table.month.unique()) == ["2025-11", "2025-12", "2026-01", "2026-02"]
    gu = table.loc[table.level.eq("gu")]
    assert set(gu.gu_code) == set(DISTRICTS)
    # Busan 중구 (999) must not leak into Seoul 중구
    jung = gu.loc[gu.region.eq("중구")]
    assert (jung.apt_sale_index < 900).all()
    assert gu.buyer_superiority.isna().all()  # survey only at Seoul/권역
    seoul = table.loc[table.level.eq("seoul")].set_index("month")
    assert seoul.loc["2025-11", "buyer_superiority"] == 51  # 2nd block, first row
    assert seoul.loc["2026-02", "price_outlook"] == 51 + 4  # note row also counts
    zone = table.loc[table.region.eq("강남11개구")].set_index("month")
    assert zone.loc["2025-12", "trade_activity"] == 53 + 1
    report = kb_data.validate(table, "month")
    assert report["apt_sale_index"]["gu"]["regions"] == 25
    assert report["buyer_superiority"].keys() == {"seoul", "권역"}


def test_validate_rejects_missing_gu_and_duplicates(tmp_path):
    path = tmp_path / "m.xlsx"
    _monthly_book(path, ["'25.11", "12"])
    table = kb_data.build_monthly(path)
    with pytest.raises(ValueError, match="빠진 구"):
        kb_data.validate(table.loc[~table.region.eq("강남구")], "month")
    with pytest.raises(ValueError, match="중복"):
        kb_data.validate(pd.concat([table, table.iloc[:1]]), "month")


def test_attach_to_districts_uses_zone_values(tmp_path):
    path = tmp_path / "m.xlsx"
    _monthly_book(path, ["'25.11", "12"])
    district = kb_data.attach_to_districts(kb_data.build_monthly(path))
    assert len(district) == 50
    row = district.loc[district.gu.eq("강남구") & district.month.eq("2025-11")].iloc[0]
    assert row.buyer_superiority == 53  # 강남11개구 block
    assert row.buyer_superiority_level == "권역"
    assert row.apt_sale_index_level == "gu"
    north = district.loc[district.gu.eq("종로구") & district.month.eq("2025-11")].iloc[0]
    assert north.buyer_superiority == 52


def test_build_weekly(tmp_path):
    path = tmp_path / "w.xlsx"
    weekly_index = _index_sheet(["46335", "46342"])
    weekly_index = [weekly_index[0], weekly_index[1][:1] + [
        "전국", "서울특별시", "강북14개구", *NORTH, "강남11개구", *SOUTH, "6개광역시", "부산광역시", "중구",
    ], weekly_index[3], *weekly_index[4:]]  # fmt: skip
    write_xlsx(
        path,
        {
            "3.매매지수": weekly_index,
            "5.매수우위": _survey_sheet(["46335", "46342"], items=("매도자많음", "매수자많음")),
        },
    )
    table = kb_data.build_weekly(path)
    assert sorted(table.week.unique()) == ["2026-11-09", "2026-11-16"]
    assert table.loc[table.level.eq("gu")].gu_code.nunique() == 25
    kb_data.validate(table, "week")
