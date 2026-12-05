"""Human gold-set workbook (protocol §4.1). Blind: no model output, no stratum, shuffled rows.

Files (all git-ignored under data/goldset-v1/): the workbook, ``sheet.csv`` with the same rows,
``key_private.csv`` linking ids to article ids and strata, and ``summary.json`` (aggregates).
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

RELEVANCE = ("포함", "제외")
TIME = ("현재", "미래", "현재+미래")
SENTIMENT = ("긍정", "중립", "부정")
COLUMNS = ["id", "날짜", "제목", "본문 발췌", "관련성", "시점", "감성", "메모"]

GUIDE = [
    "서울 부동산 뉴스심리지수(NSI) 골드 라벨링 안내",
    "자세한 기준은 저장소 docs/labeling-guideline.md에 있습니다. 아래는 요약입니다.",
    "기사마다 제목과 본문 앞 200자만 보고 판단합니다. 검색하지 않고, 다른 라벨러와 상의하지 않으며, "
    "AI 도구로 채우지 않습니다. 기사에 명시적으로 쓰인 내용만 근거로 삼고, 추론·배경지식으로 보태지 않습니다.",
    "① 관련성(포함/제외): '서울 주택시장'에 대한 정보가 기사의 주된 내용이면 포함입니다. 서울 주택의 가격·거래·"
    "전월세·공급·재건축, 서울이 포함된 수도권·전국 주택정책(대출·세제·공급·청약 제도), 금리 등 거시 변수가 "
    "주택시장에 미치는 영향이 해당합니다.",
    "  제외: 서울이 아닌 지역(경기·인천 단독, 지방) 주택시장이 주된 내용인 기사, 분양 홍보·광고·모집 공고·"
    "견본주택·이벤트, 해외 부동산, 상업용·오피스만 다루는 기사, 주택과 무관한 기사(정치·사건·인물 등).",
    "  애매하면: 서울과 다른 지역을 함께 다루면 서울 정보가 판단 가능한 분량이면 포함. 특정 단지 분양 기사라도 "
    "청약 경쟁률·분양가처럼 시장 상황을 보여주는 수치가 중심이면 포함, 단지 소개·혜택 위주면 제외.",
    "② 시점(포함일 때만): 현재 = 이미 일어난 일·발표된 수치·현행 정책 평가. 미래 = 전망·예측·시행 예정 정책·"
    "계획을 구체적으로 서술. 현재+미래 = 현재 상황과 향후 전망이 각각 독립적으로 판단 가능하게 함께 있음.",
    "③ 감성(포함일 때만): 기사가 전하는 서울 주택시장의 방향·분위기. 긍정 = 가격 상승·거래 증가·매수심리 회복·"
    "규제 완화 등 시장 강세 신호. 부정 = 가격 하락·거래 위축·매수심리 악화·규제 강화 부담 등 시장 약세 신호. "
    "중립 = 방향 없음·단순 사실 나열·강세와 약세 신호가 비슷함.",
    "  감성은 '좋다/나쁘다'의 가치판단이 아니라 시장의 강세(긍정)·약세(부정) 방향입니다. 예: 집값 급등으로 "
    "무주택자 불안 → 긍정(시장 강세).",
    "제외로 고른 행은 시점·감성을 비워 둡니다. 확신이 낮으면 메모에 '애매'라고 적어 주세요.",
    "라벨 칸은 목록에서만 고를 수 있습니다. 행 순서·id를 바꾸지 마세요.",
]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_workbook(sample: pd.DataFrame, path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    font, bold = Font(name="맑은 고딕", size=12), Font(name="맑은 고딕", size=12, bold=True)
    book = Workbook()
    guide = book.active
    guide.title = "안내"
    guide.column_dimensions["A"].width = 120
    for i, line in enumerate(GUIDE, start=1):
        cell = guide.cell(row=i, column=1, value=line)
        cell.font = Font(name="맑은 고딕", size=14, bold=True) if i == 1 else font
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet = book.create_sheet("라벨링")
    sheet.append(COLUMNS)
    for row in sample.itertuples(index=False):
        sheet.append([row.id, row.date.strftime("%Y-%m-%d"), row.title_clean, row.excerpt_clean,
                      None, None, None, None])  # fmt: skip
    widths = {"A": 7, "B": 12, "C": 50, "D": 90, "E": 9, "F": 11, "G": 9, "H": 24}
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    fill = PatternFill("solid", fgColor="DDE6F0")
    for cell in sheet[1]:
        cell.font, cell.fill = bold, fill
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.font = font
            cell.alignment = Alignment(wrap_text=cell.column_letter in "CDH", vertical="top")
    sheet.freeze_panes = "C2"
    last = len(sample) + 1
    for column, options in (("E", RELEVANCE), ("F", TIME), ("G", SENTIMENT)):
        validation = DataValidation(
            type="list", formula1='"' + ",".join(options) + '"', allow_blank=True,
            showErrorMessage=True, errorTitle="허용되지 않는 값",
            error=f"{', '.join(options)} 중 하나를 고르세요.",
        )  # fmt: skip
        validation.add(f"{column}2:{column}{last}")
        sheet.add_data_validation(validation)
    book.active = 1
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def write_kit(sample: pd.DataFrame, directory: Path, workbook: Path, extra: dict) -> dict:
    """Workbook + sheet.csv + key_private.csv + summary.json. Refuses to overwrite labels."""
    if directory.exists() and any(directory.iterdir()):
        raise FileExistsError(
            f"{directory}가 이미 있습니다. 라벨을 지우지 않도록 덮어쓰지 않습니다."
        )
    directory.mkdir(parents=True, exist_ok=True)
    write_workbook(sample, workbook)
    sheet = pd.DataFrame({
        "id": sample.id, "date": sample.date.dt.strftime("%Y-%m-%d"),
        "title": sample.title_clean, "excerpt": sample.excerpt_clean,
        "relevance": "", "time": "", "sentiment": "", "memo": "",
    })  # fmt: skip
    sheet.to_csv(directory / "sheet.csv", index=False, encoding="utf-8-sig")
    key = sample[["id", "article_id", "date", "period", "stratum", "stratum_population"]]
    key.to_csv(directory / "key_private.csv", index=False, encoding="utf-8-sig")
    summary = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "protocol": "docs/protocol.md §4.1",
        "items": int(len(sample)),
        "by_period": sample.period.value_counts().sort_index().to_dict(),
        "by_period_stratum": {
            f"{p}/{s}": int(n) for (p, s), n in sample.groupby(["period", "stratum"]).size().items()
        },
        "population_by_period_stratum": {
            f"{p}/{s}": int(n)
            for (p, s), n in sample.groupby(["period", "stratum"])
            .stratum_population.first()
            .items()
        },
        "llm_used": False,
        "labels_filled": False,
        "files": {
            p.name: _sha(p)
            for p in (workbook, directory / "sheet.csv", directory / "key_private.csv")
        },  # fmt: skip
        **extra,
    }
    (directory / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary
