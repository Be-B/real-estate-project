"""KB 월간·주간 주택 시계열 정리 (study v2, docs/study-v2-protocol.md §2).

The raw KB workbooks stay private in ``data/raw/kb/``; this module turns the sheets the
protocol names into tidy tables under ``data/processed/kb-v1/``. KB values never go to
public artifacts.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from posixpath import normpath
from xml.etree import ElementTree

import pandas as pd

from housing_workbench.districts import DISTRICTS


def _column_index(reference: str) -> int:
    match = re.match(r"([A-Z]+)", reference)
    if not match:
        raise ValueError(f"XLSX 셀 주소가 유효하지 않습니다: {reference!r}")
    column = 0
    for letter in match.group(1):
        column = column * 26 + ord(letter) - 64
    return column - 1


def read_sheet(path: str | Path, name: str) -> list[list[str]]:
    """Cell values of one named sheet as a ragged string matrix (cached values, no formulas).

    Cell contents are treated as data only: formulas are never evaluated, the cached value
    written by Excel is used.
    """
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
            relationships = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
            targets = {
                node.attrib.get("Id"): node.attrib.get("Target", "") for node in relationships
            }
            sheet_path = None
            for sheet in workbook.findall(".//{*}sheet"):
                if sheet.attrib.get("name", "").strip() != name:
                    continue
                rid = next((v for k, v in sheet.attrib.items() if k.endswith("}id")), None)
                target = targets.get(rid, "")
                sheet_path = normpath(
                    target.lstrip("/") if target.startswith("/xl/") else f"xl/{target}"
                )
                break
            if sheet_path is None or sheet_path not in names:
                raise ValueError(f"시트를 찾을 수 없습니다: {name}")
            shared: list[str] = []
            if "xl/sharedStrings.xml" in names:
                root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
                shared = ["".join(node.itertext()) for node in root]
            root = ElementTree.fromstring(archive.read(sheet_path))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as error:
        raise ValueError("KB XLSX 파일을 해석할 수 없습니다.") from error
    rows: dict[int, dict[int, str]] = {}
    for row in root.findall(".//{*}sheetData/{*}row"):
        number = int(row.attrib.get("r", len(rows) + 1)) - 1
        values: dict[int, str] = {}
        for cell in row.findall("{*}c"):
            kind = cell.attrib.get("t")
            if kind == "inlineStr":
                node = cell.find("{*}is")
                value = "".join(node.itertext()) if node is not None else ""
            else:
                node = cell.find("{*}v")
                value = node.text if node is not None and node.text is not None else ""
                if kind == "s" and value:
                    value = shared[int(value)]
            values[_column_index(cell.attrib.get("r", "A"))] = value.strip()
        rows[number] = values
    if not rows:
        return []
    height = max(rows) + 1
    out = []
    for index in range(height):
        values = rows.get(index, {})
        width = max(values, default=-1) + 1
        out.append([values.get(column, "") for column in range(width)])
    return out


# KB 권역 (KB 시계열 헤더와 같은 구성; build 시 헤더와 일치하는지 검사).
KB_ZONES = {
    "강북14개구": (
        "강북구", "광진구", "노원구", "도봉구", "동대문구", "마포구", "서대문구",
        "성동구", "성북구", "용산구", "은평구", "종로구", "중구", "중랑구",
    ),
    "강남11개구": (
        "강남구", "강동구", "강서구", "관악구", "구로구", "금천구", "동작구",
        "서초구", "송파구", "양천구", "영등포구",
    ),
}  # fmt: skip
SEOUL = "서울"
GU_CODE = {name: code for code, name in DISTRICTS.items()}
ZONE_OF_GU = {gu: zone for zone, members in KB_ZONES.items() for gu in members}

MONTHLY_FILE = "202611-월간-주택-시계열.xlsx"
WEEKLY_FILE = "20261123-주간시계열.xlsx"
# tidy variable -> KB sheet name
MONTHLY_SHEETS = {
    "apt_sale_index": "2.매매APT",
    "buyer_superiority": "21.매수우위",
    "trade_activity": "22.매매거래활발",
    "price_outlook": "25.KB부동산 매매가격 전망지수",
    "apt_sale_jeonse_ratio": "28.아파트매매전세비",
}
WEEKLY_SHEETS = {"apt_sale_index": "3.매매지수", "buyer_superiority": "5.매수우위"}
MONTHLY_COLUMNS = ["month", "region", "level", "gu_code", *MONTHLY_SHEETS]
WEEKLY_COLUMNS = ["week", "region", "level", "gu_code", *WEEKLY_SHEETS]


def _label(value: str) -> str:
    """'강북\\n14개구' -> '강북14개구'; '서울특별시 Seoul' -> '서울특별시'."""
    text = value.replace("\n", "").strip()
    return text.split()[0] if text else ""


def _number(value: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


_YEAR_MONTH = re.compile(r"^'?(\d{2}|\d{4})\.(\d{1,2})$")


def parse_month_labels(labels: list[str]) -> list[str | None]:
    """KB monthly row labels ("'98.12", '86.1', '2000.1', then bare '2'..'12') -> 'YYYY-MM'.

    Rows whose label is neither a year.month token nor a bare month (notes, blanks) get None.
    """
    out: list[str | None] = []
    year = month = None
    for raw in labels:
        text = (raw or "").strip()
        match = _YEAR_MONTH.match(text)
        if match:
            token = int(match.group(1))
            year = token if token >= 1000 else (1900 + token if token >= 50 else 2000 + token)
            month = int(match.group(2))
        elif text.isdigit() and year is not None and 1 <= int(text) <= 12:
            value = int(text)
            if value <= month:
                year += 1
            month = value
        else:
            out.append(None)
            continue
        if not 1 <= month <= 12:
            raise ValueError(f"월 값이 유효하지 않습니다: {raw!r}")
        out.append(f"{year:04d}-{month:02d}")
    return out


def excel_serial_date(value: str) -> str | None:
    """Excel 1900 date serial (e.g. '39545') -> 'YYYY-MM-DD'; None for non-dates."""
    text = (value or "").strip()
    if not re.fullmatch(r"\d{5}(\.0+)?", text):
        return None
    day = pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(float(text)))
    return day.strftime("%Y-%m-%d")


def seoul_columns(names: list[str]) -> dict[str, tuple[str, int]]:
    """Map the Seoul block of a header (one name per column) to {region: (level, column)}.

    The block starts at '서울특별시' and ends at the first column that is not a KB zone or a
    Seoul gu, so same-named gu of other cities (중구, 강서구, ...) are never picked up.
    """
    labels = [_label(name) for name in names]
    if "서울특별시" not in labels:
        raise ValueError("헤더에 서울특별시가 없습니다.")
    start = labels.index("서울특별시")
    out = {SEOUL: ("seoul", start)}
    for column in range(start + 1, len(labels)):
        label = labels[column]
        if not label:
            continue
        if label in KB_ZONES:
            out[label] = ("권역", column)
        elif label in GU_CODE and label not in out:
            out[label] = ("gu", column)
        else:
            break
    return out


def _block_names(rows: list[list[str]], header_rows: tuple[int, ...]) -> list[str]:
    """Per-column name: the deepest header cell containing Hangul (English rows are skipped)."""
    width = max(len(rows[index]) for index in header_rows)
    names = []
    for column in range(width):
        name = ""
        for index in header_rows:
            row = rows[index]
            if column < len(row) and re.search("[가-힣]", row[column]):
                name = row[column]
        names.append(name)
    return names


def _check_zone_header(names: list[str], columns: dict[str, tuple[str, int]]) -> None:
    """Gu columns between the two zone headers must match KB_ZONES."""
    zone_columns = {zone: columns[zone][1] for zone in KB_ZONES if zone in columns}
    if len(zone_columns) < 2:
        return
    north, south = zone_columns["강북14개구"], zone_columns["강남11개구"]
    for gu, (level, column) in columns.items():
        if level != "gu":
            continue
        zone = "강북14개구" if north < column < south else "강남11개구"
        if ZONE_OF_GU[gu] != zone:
            raise ValueError(f"KB 권역 구성이 예상과 다릅니다: {gu}")


def _date_rows(labels):
    return [(index, label) for index, label in enumerate(labels) if label is not None]


def tidy_wide_sheet(
    rows: list[list[str]], header_rows: tuple[int, ...], *, date_parser, date_name: str
) -> pd.DataFrame:
    """Index-style sheet (one value column per region) -> date, region, level, value."""
    names = _block_names(rows, header_rows)
    columns = seoul_columns(names)
    _check_zone_header(names, columns)
    first = max(header_rows) + 1
    labels = [None] * first + date_parser([row[0] if row else "" for row in rows[first:]])
    records = []
    for index, date in _date_rows(labels):
        row = rows[index]
        for region, (level, column) in columns.items():
            value = _number(row[column]) if column < len(row) else float("nan")
            records.append((date, region, level, value))
    return pd.DataFrame(records, columns=[date_name, "region", "level", "value"])


def tidy_survey_sheet(
    rows: list[list[str]], *, region_row: int, item_row: int, date_parser, date_name: str
) -> pd.DataFrame:
    """Survey sheet (region blocks of answer shares + one '...지수' column) -> index values."""
    region_names = rows[region_row]
    items = rows[item_row]
    blocks: list[tuple[int, str]] = [
        (column, name) for column, name in enumerate(region_names) if _label(name)
    ]
    starts = [column for column, _ in blocks] + [len(items)]
    columns: dict[str, tuple[str, int]] = {}
    for (start, name), end in zip(blocks, starts[1:], strict=True):
        label = _label(name)
        index_columns = [c for c in range(start, min(end, len(items))) if "지수" in items[c]]
        if len(index_columns) != 1:
            raise ValueError(f"지수 열을 하나로 정할 수 없습니다: {label}")
        if label == "서울특별시":
            columns[SEOUL] = ("seoul", index_columns[0])
        elif label in KB_ZONES:
            columns[label] = ("권역", index_columns[0])
        elif label in GU_CODE:
            columns[label] = ("gu", index_columns[0])
    if SEOUL not in columns:
        raise ValueError("설문 시트에 서울 블록이 없습니다.")
    first = item_row + 1
    labels = [None] * first + date_parser([row[0] if row else "" for row in rows[first:]])
    records = []
    for index, date in _date_rows(labels):
        row = rows[index]
        for region, (level, column) in columns.items():
            value = _number(row[column]) if column < len(row) else float("nan")
            records.append((date, region, level, value))
    return pd.DataFrame(records, columns=[date_name, "region", "level", "value"])


def _first_date_header(rows: list[list[str]], probe) -> int:
    """Index of the first row whose first cell parses as a date (headers are above it)."""
    for index, row in enumerate(rows):
        if row and probe(row[0]):
            return index
    raise ValueError("날짜 행을 찾을 수 없습니다.")


def _is_month_token(value: str) -> bool:
    return bool(_YEAR_MONTH.match((value or "").strip()))


def _combine(frames: dict[str, pd.DataFrame], date_name: str) -> pd.DataFrame:
    keys = [date_name, "region", "level"]
    merged = None
    for variable, frame in frames.items():
        part = frame.dropna(subset=["value"]).rename(columns={"value": variable})
        if part.duplicated(keys).any():
            raise ValueError(f"{variable}: 날짜·지역 키가 중복되었습니다.")
        merged = part if merged is None else merged.merge(part, on=keys, how="outer")
    merged["gu_code"] = merged.region.map(GU_CODE).where(merged.level.eq("gu"))
    order = {"seoul": 0, "권역": 1, "gu": 2}
    merged["_order"] = merged.level.map(order)
    merged = merged.sort_values([date_name, "_order", "region"]).drop(columns="_order")
    return merged.reset_index(drop=True)


def build_monthly(path: str | Path) -> pd.DataFrame:
    frames = {}
    for variable, sheet in MONTHLY_SHEETS.items():
        rows = read_sheet(path, sheet)
        first = _first_date_header(rows, _is_month_token)
        if variable in ("apt_sale_index", "apt_sale_jeonse_ratio"):
            frame = tidy_wide_sheet(
                rows,
                tuple(range(1, first)),
                date_parser=parse_month_labels,
                date_name="month",
            )
        else:
            frame = tidy_survey_sheet(
                rows,
                region_row=1,
                item_row=2,
                date_parser=parse_month_labels,
                date_name="month",
            )
        frames[variable] = frame
    return _combine(frames, "month")[MONTHLY_COLUMNS]


def _weekly_parser(labels: list[str]) -> list[str | None]:
    return [excel_serial_date(label) for label in labels]


def build_weekly(path: str | Path) -> pd.DataFrame:
    frames = {}
    for variable, sheet in WEEKLY_SHEETS.items():
        rows = read_sheet(path, sheet)
        first = _first_date_header(rows, excel_serial_date)
        if variable == "apt_sale_index":
            frame = tidy_wide_sheet(
                rows, tuple(range(1, first)), date_parser=_weekly_parser, date_name="week"
            )
        else:
            frame = tidy_survey_sheet(
                rows, region_row=1, item_row=2, date_parser=_weekly_parser, date_name="week"
            )
        frames[variable] = frame
    return _combine(frames, "week")[WEEKLY_COLUMNS]


def validate(table: pd.DataFrame, date_name: str) -> dict:
    """25 gu for the sale index, unique keys, monotonic dates; first/last date per variable."""
    keys = [date_name, "region"]
    if table.duplicated(keys).any():
        raise ValueError("날짜·지역 키가 중복되었습니다.")
    gu = table.loc[table.level.eq("gu") & table.apt_sale_index.notna()]
    missing = sorted(set(DISTRICTS) - set(gu.gu_code))
    if missing:
        raise ValueError(f"매매지수에 빠진 구가 있습니다: {missing}")
    for region, part in table.groupby("region"):
        dates = part[date_name].tolist()
        if dates != sorted(dates):
            raise ValueError(f"{region}: 날짜가 단조 증가하지 않습니다.")
    variables = [c for c in table.columns if c not in (date_name, "region", "level", "gu_code")]
    report = {}
    for variable in variables:
        for level, part in table.loc[table[variable].notna()].groupby("level"):
            dates = part[date_name]
            report.setdefault(variable, {})[level] = {
                "first": dates.min(),
                "last": dates.max(),
                "regions": int(part.region.nunique()),
            }
    for variable in variables:
        if variable not in report:
            raise ValueError(f"{variable}: 값이 하나도 없습니다.")
    return report


def attach_to_districts(monthly: pd.DataFrame) -> pd.DataFrame:
    """Gu-month table: gu values where KB has them, else the KB 권역 value, else Seoul.

    Adds ``<variable>_level`` columns recording which level each value came from.
    """
    variables = [c for c in MONTHLY_SHEETS]
    gu = monthly.loc[monthly.level.eq("gu"), ["month", "region", "gu_code", *variables]]
    months = sorted(monthly.month.unique())
    grid = pd.MultiIndex.from_product([months, sorted(DISTRICTS)], names=["month", "gu_code"])
    out = pd.DataFrame(index=grid).reset_index()
    out["gu"] = out.gu_code.map(DISTRICTS)
    out["kb_zone"] = out.gu.map(ZONE_OF_GU)
    out = out.merge(gu.drop(columns="region"), on=["month", "gu_code"], how="left")
    zone = monthly.loc[monthly.level.eq("권역")].set_index(["month", "region"])[variables]
    seoul = monthly.loc[monthly.level.eq("seoul")].set_index("month")[variables]
    for variable in variables:
        source = pd.Series("gu", index=out.index).where(out[variable].notna())
        zone_values = zone[variable].reindex(pd.MultiIndex.from_frame(out[["month", "kb_zone"]]))
        fill = out[variable].isna() & zone_values.notna().to_numpy()
        out.loc[fill, variable] = zone_values.to_numpy()[fill.to_numpy()]
        source[fill] = "권역"
        seoul_values = seoul[variable].reindex(out.month).to_numpy()
        fill = out[variable].isna() & pd.notna(seoul_values)
        out.loc[fill, variable] = seoul_values[fill.to_numpy()]
        source[fill] = "seoul"
        out[f"{variable}_level"] = source
    return out


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="KB 월간·주간 시계열을 정리합니다.")
    parser.add_argument("--raw", default="data/raw/kb")
    parser.add_argument("--output", default="data/processed/kb-v1")
    args = parser.parse_args(argv)
    raw, output = Path(args.raw), Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    monthly = build_monthly(raw / MONTHLY_FILE)
    weekly = build_weekly(raw / WEEKLY_FILE)
    report = {
        "monthly": validate(monthly, "month"),
        "weekly": validate(weekly, "week"),
        "district_attachment": {
            "rule": "구 값이 있으면 구, 없으면 KB 권역(강북14·강남11), 그것도 없으면 서울",
            "zones": {zone: list(members) for zone, members in KB_ZONES.items()},
        },
        "sources": {"monthly": MONTHLY_FILE, "weekly": WEEKLY_FILE},
    }
    monthly.to_csv(output / "kb_monthly.csv", index=False)
    weekly.to_csv(output / "kb_weekly.csv", index=False)
    (output / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
