"""CSV exports from rt.molit.go.kr must become API-shaped snapshots that build-history accepts."""

import importlib.util
import json
from pathlib import Path

import pytest

from housing_workbench.history import build_history_panel

ROOT = Path(__file__).resolve().parents[1]
PREAMBLE = [
    '"□ 본 서비스에서 제공하는 정보는 법적인 효력이 없으므로 참고용으로만 활용하시기 바랍니다."',
    '"□ 검색조건"',
    '"계약일자 : 2013-01-01 ~ 2013-12-31"',
    '"실거래구분 : {kind}"',
    '"시도 : 서울특별시"',
]
TRADE_HEADER = (
    '"NO","시군구","번지","본번","부번","단지명","전용면적(㎡)","계약년월","계약일","거래금액(만원)",'
    '"동","층","매수자","매도자","건축년도","도로명","해제사유발생일","거래유형","중개사소재지","등기일자"'
)
RENT_HEADER = (
    '"NO","시군구","번지","본번","부번","단지명","전월세구분","전용면적(㎡)","계약년월","계약일",'
    '"보증금(만원)","월세금(만원)","층","건축년도","도로명","계약기간","계약구분","갱신요구권 사용",'
    '"종전계약 보증금(만원)","종전계약 월세(만원)","주택유형"'
)


def _module():
    spec = importlib.util.spec_from_file_location(
        "import_molit_csv", ROOT / "scripts/import_molit_csv.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write(path: Path, kind: str, header: str, rows: list[str]) -> Path:
    lines = [line.format(kind=kind) for line in PREAMBLE] + [header, *rows]
    path.write_bytes("\n".join(lines).encode("cp949"))
    return path


def _trade(no: int, day: int, amount: str, area: str = "84.9", cancel: str = "-") -> str:
    return (
        f'"{no}","서울특별시 종로구 무악동","82","0082","0000","현대","{area}","201303","{day}",'
        f'"{amount}","-","3","-","-","2000","통일로 246-20","{cancel}","-","-","-"'
    )


def _rent(no: int, deposit: str, monthly: str, area: str = "84.9") -> str:
    return (
        f'"{no}","서울특별시 종로구 무악동","82","0082","0000","현대","전세","{area}","201303","5",'
        f'"{deposit}","{monthly}","3","2000","통일로 246-20","-","-","-","","","아파트"'
    )


def test_rows_map_to_api_fields():
    module = _module()
    row = dict(
        zip(
            [h.strip('"') for h in TRADE_HEADER.split(",")],
            [v.strip('"') for v in _trade(1, 7, "33,500", cancel="20130410").split('","')],
            strict=True,
        )
    )
    api = module.to_api_row(row, "trade")
    assert api["sggCd"] == "11110"
    assert (api["dealYear"], api["dealMonth"], api["dealDay"]) == ("2013", "3", "7")
    assert api["dealAmount"] == "33,500"
    assert api["cdealDay"] == "20130410"
    assert api["dealingGbn"] == ""


def test_convert_builds_panel_and_drops_zero_area(tmp_path):
    module = _module()
    inputs = tmp_path / "in"
    inputs.mkdir()
    trades = [_trade(i, 1 + i, "60,000") for i in range(6)]
    trades.append(_trade(7, 20, "99,000", cancel="20130501"))  # canceled: excluded by panel
    rents = [_rent(i, "40,000", "0") for i in range(6)]
    rents.append(_rent(7, "9,000", "0", area="0.0000"))  # export error: dropped
    _write(inputs / "apt_trade_seoul_2013.csv", "아파트(매매)", TRADE_HEADER, trades)
    _write(inputs / "apt_rent_seoul_2013.csv", "아파트(전월세)", RENT_HEADER, rents)
    out = tmp_path / "history"
    out.mkdir()
    report = module.convert(sorted(inputs.glob("*.csv")), out, sale_service="detailed")
    assert report["snapshots_written"] == 2 * 25 * 1
    dropped = {f["kind"]: f["dropped_nonpositive_area"] for f in report["files"]}
    assert dropped == {"trade": 0, "rent": 1}
    snapshot = json.loads((out / "sale/11110/201303.json").read_text())
    assert snapshot["source"] == "molit-sale" and snapshot["row_count"] == 7
    assert "CSV" in snapshot["export_origin"]
    (out / "dataset_config.json").write_text(
        json.dumps(
            {
                "gu_codes": sorted({p.name for p in (out / "sale").iterdir()}),
                "start": "201303",
                "end": "201303",
                "sale_service": "detailed",
            }
        )
    )
    rates = tmp_path / "rates.json"
    rates.write_text(
        json.dumps(
            {
                "source": "ecos-base-rate",
                "query": {"start": "201303", "end": "201303"},
                "collected_at": "2026-11-28T00:00:00+00:00",
                "is_demo": False,
                "row_count": 1,
                "rows": [{"month": "2013-03", "base_rate": 2.75, "unit": "연%"}],
            }
        )
    )
    panel, _, _ = build_history_panel(out, rates, start="201303", end="201303")
    jongno = panel.loc[panel.gu_code.eq("11110")].iloc[0]
    assert jongno.trade_cnt == 6
    assert jongno.price_per_m2 == pytest.approx(60000 / 84.9)
    assert jongno.jeonse_ratio == pytest.approx(40000 / 60000)


def test_rejects_wrong_kind(tmp_path):
    module = _module()
    path = _write(tmp_path / "apt_trade_seoul_2013.csv", "아파트(전월세)", TRADE_HEADER, [])
    with pytest.raises(ValueError, match="실거래 구분"):
        module.read_export(path, "trade")
