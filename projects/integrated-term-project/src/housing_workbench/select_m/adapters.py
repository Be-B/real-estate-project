"""입력 어댑터: 이 저장소의 원자료(공공 자료)와 그 분석의 커밋된 결과를 `14_gu24.py`가 읽는 형식으로 바꿉니다.

형식만 바꿉니다. 규칙은 그 분석의 전처리 스크립트를 따릅니다(괄호 안은 `projects/mskim-ongoing/poc/src/`의 파일:줄).
- 매매 `data/proc/trades_clean.parquet` (04_build_panel.py:14-39): 해제·직거래 제외, 지번·면적·층·계약일·금액
  중복 제거(해제 아닌 행만), 금액·면적 결측 제외, 계약월 2026-09까지, ppm2 = 거래금액(만원)/전용면적(㎡),
  age = 계약연도 − 건축연도, 면적 제한 없음.
- 전세 `data/proc/jeonse_gu_month.csv` (13_collect_jeonse.py:18,43-48): 순수 전세(월세 0, 보증금·면적 양수)의
  ㎡당 보증금 중위값과 건수, 2013Q1~2026Q3 계약.
- 금리 `data/proc/base_rate_monthly.csv` (02_collect_rate.py:10-16): 월말 기준금리(연%).
- 서울 뉴스 월 지수 `out/seoul_news/monthly.csv` (12_seoul_news.py:138-148,195-199): 그 분석이 커밋한
  `projects/mskim-ongoing/poc/out/lag2007/rule_monthly.csv`에서 2014-01 이후만. 같은 규칙의 지수이고, 2014년 이후 값이 원래 monthly.csv와
  같다는 점은 그 분석의 `out/lag2007/corpus_checks.csv`(rule_tone_index_2014plus_vs_seoul_news_monthly)가 확인했습니다.
- 구 뉴스 `out/seoul_news/district_monthly.csv`: 만들 수 없습니다(기사 원문 필요). `14_gu24.panel()`의 결합을 위해
  값이 모두 비어 있는 자리 표시 파일만 둡니다. 이 값을 쓰는 결과는 내지 않습니다.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.districts import DISTRICTS
from housing_workbench.history import _validate_snapshot
from housing_workbench.panel import read_snapshots
from housing_workbench.proposal_run import config as frozen
from housing_workbench.select.common import sibling_project

ROOT = frozen.ROOT
# 방향·사건연구 분석 폴더(projects/mskim-ongoing). 팀 저장소 안이면 이웃 폴더를 찾고, 아니면 None(--m-dir 필요).
DEFAULT_M_DIR = sibling_project("mskim-ongoing")
HISTORY_DIR = ROOT / "data/raw/seoul-history-201101-202610"
RATES_PATH = ROOT / "data/raw/ecos-base-rate/201101-202610-20261127T233458318896Z.json"

LAST_FULL = "2026-09"  # 04_build_panel.py:6
JEONSE_START, JEONSE_END = "2013-01", "2026-09"  # 13_collect_jeonse.py:18 (2013Q1~2026Q3)
NEWS_START = "2014-01"  # 12_seoul_news.py:77-78
# 12_seoul_news.py:18 의 구 순서(district_monthly.csv 행 순서)
DISTRICT_ORDER = (
    "강남구 강동구 강북구 강서구 관악구 광진구 구로구 금천구 노원구 도봉구 동대문구 동작구 마포구 "
    "서대문구 서초구 성동구 성북구 송파구 양천구 영등포구 용산구 은평구 종로구 중구 중랑구"
).split()
PLACEHOLDER_COLUMNS = [
    "tone_coverage",
    "tone_index_feature",
    "outlook_tone_index_feature",
    "topic_1_feature",
    "topic_2_feature",
    "topic_3_feature",
]


def script_path(m_dir: Path) -> Path:
    return m_dir / "poc/src/14_gu24.py"


def rule_monthly_path(m_dir: Path) -> Path:
    return m_dir / "poc/out/lag2007/rule_monthly.csv"


def _num(series: pd.Series) -> pd.Series:
    """문자열 숫자 -> float64 (원래 입력 파일과 같은 dtype; 결측은 NaN, pandas NA가 아님)."""
    text = series.astype("string").str.replace(",", "").str.strip()
    return pd.to_numeric(text, errors="coerce").astype("float64")


def _ym(frame: pd.DataFrame) -> pd.Series:
    year, month = _num(frame["dealYear"]), _num(frame["dealMonth"])
    if year.isna().any() or month.isna().any():
        raise ValueError("계약 연·월이 비어 있는 행이 있습니다.")
    return (
        year.astype(int).astype(str).str.zfill(4) + "-" + month.astype(int).astype(str).str.zfill(2)
    )


def _gu(frame: pd.DataFrame) -> pd.Series:
    code = frame["sggCd"].astype(str).str.strip()
    if not code.isin(list(DISTRICTS)).all():
        raise ValueError("서울 구 코드가 아닌 행이 있습니다.")
    return code.map(DISTRICTS)


def trades_clean(rows: list[dict]) -> tuple[pd.DataFrame, dict]:
    """매매 원본 행 -> 거래 1건 1행(gu, ym, ppm2, age). 04_build_panel.py:14-39 의 규칙."""
    d = pd.DataFrame(rows)
    counts = {"input_rows": len(d)}
    if d.empty:
        return pd.DataFrame(columns=["gu", "ym", "ppm2", "age"]), counts
    canceled_type = (
        d.get("cdealType", pd.Series("", index=d.index)).fillna("").astype(str).str.strip()
    )
    if not canceled_type.isin(["", "N", "0", "O", "Y", "1"]).all():
        raise ValueError("해제 여부 cdealType 값이 확인한 형식과 다릅니다.")
    cancel_day = d.get("cdealDay", pd.Series("", index=d.index)).fillna("").astype(str).str.strip()
    cancel = canceled_type.isin(["O", "Y", "1"]) | cancel_day.ne("")
    direct = (
        d.get("dealingGbn", pd.Series("", index=d.index))
        .fillna("")
        .astype(str)
        .str.contains("직거래")
    )
    d["ym"] = _ym(d)
    d["gu"] = _gu(d)
    price, area = _num(d["dealAmount"]), _num(d["excluUseAr"])
    # 04_build_panel.py:22 key = 시군구(구+동), 번지, 단지명, 전용면적, 계약년월, 계약일, 거래금액, 층
    key = pd.DataFrame(
        {
            "sgg": d["sggCd"].astype(str).str.strip(),
            "dong": d.get("umdNm", pd.Series("", index=d.index)).fillna("").astype(str).str.strip(),
            "jibun": d.get("jibun", pd.Series("", index=d.index))
            .fillna("")
            .astype(str)
            .str.strip(),
            "apt": d.get("aptNm", pd.Series("", index=d.index)).fillna("").astype(str).str.strip(),
            "area": area,
            "ym": d["ym"],
            "day": _num(d["dealDay"]),
            "price": price,
            "floor": d.get("floor", pd.Series("", index=d.index))
            .fillna("")
            .astype(str)
            .str.strip(),
        }
    )
    dup = key.duplicated(keep="first") & ~cancel
    keep = ~cancel & ~direct & ~dup & price.notna() & area.notna() & d["ym"].le(LAST_FULL)
    built = _num(d.get("buildYear", pd.Series(np.nan, index=d.index)))
    built = built.where(built.ne(0))
    year = d["ym"].str[:4].astype(int)
    out = pd.DataFrame(
        {
            "gu": d["gu"],
            "ym": d["ym"],
            "ppm2": price / area,
            "age": (year - built).astype(float),
        }
    )[keep].reset_index(drop=True)
    counts.update(
        canceled=int(cancel.sum()),
        direct=int((direct & ~cancel).sum()),
        duplicate=int(dup.sum()),
        missing_price_or_area=int((price.isna() | area.isna()).sum()),
        after_last_full=int(d["ym"].gt(LAST_FULL).sum()),
        build_year_missing=int(built.isna().sum()),
        kept=int(keep.sum()),
    )
    return out, counts


def jeonse_gu_month(rows: list[dict]) -> pd.DataFrame:
    """전월세 원본 행 -> 구·월 순수 전세 ㎡당 보증금 중위값. 13_collect_jeonse.py:43-48 의 규칙."""
    d = pd.DataFrame(rows)
    columns = ["gu", "ym", "rent_total", "jeonse_n", "jeonse_ppm"]
    if d.empty:
        return pd.DataFrame(columns=columns)
    d["ym"] = _ym(d)
    d["gu"] = _gu(d)
    d = d[d.ym.between(JEONSE_START, JEONSE_END)].copy()
    rent, deposit, area = _num(d["monthlyRent"]), _num(d["deposit"]), _num(d["excluUseAr"])
    d["rent_ppm"] = (deposit / area).where(rent.eq(0) & deposit.gt(0) & area.gt(0))
    out = (
        d.groupby(["gu", "ym"])
        .agg(
            rent_total=("ym", "size"),
            jeonse_n=("rent_ppm", "count"),
            jeonse_ppm=("rent_ppm", "median"),
        )
        .reset_index()
    )
    if out.duplicated(["gu", "ym"]).any():
        raise ValueError("구·월 키가 중복됩니다.")
    return out[columns]


def base_rate_monthly(payload: dict) -> pd.DataFrame:
    """ECOS 722Y001 월별 기준금리 snapshot -> ym, base_rate (02_collect_rate.py 형식)."""
    if payload.get("source") != "ecos-base-rate" or payload.get("is_demo") is not False:
        raise ValueError("ECOS 기준금리 snapshot이 아닙니다.")
    frame = pd.DataFrame(payload["rows"])
    if not frame["unit"].eq("연%").all():
        raise ValueError("기준금리 단위가 연%가 아닙니다.")
    out = frame.rename(columns={"month": "ym"})[["ym", "base_rate"]].astype({"base_rate": float})
    out = out.sort_values("ym").reset_index(drop=True)
    if out.ym.duplicated().any() or out.base_rate.isna().any():
        raise ValueError("월이 중복되거나 금리가 비어 있습니다.")
    expected = pd.period_range(out.ym.iloc[0], out.ym.iloc[-1], freq="M").astype(str).tolist()
    if out.ym.tolist() != expected:
        raise ValueError("빠진 달이 있습니다.")
    return out


def city_news_monthly(rule_monthly: pd.DataFrame) -> pd.DataFrame:
    """rule_monthly.csv -> 12_seoul_news.py 의 monthly.csv 형식(ym, tone_index, tone_coverage 등), 2014-01 이후."""
    r = rule_monthly[rule_monthly.ym.ge(NEWS_START)].copy()
    scored = r.up + r.down + r.flat
    if not scored.eq(r.rule_n_directional).all():
        raise ValueError("rule_n_directional이 상승+하락+보합과 다릅니다.")
    recomputed = (r.up - r.down) / scored.replace(0, np.nan)
    if not np.allclose(recomputed, r.tone_index, equal_nan=True, rtol=0, atol=1e-12):
        raise ValueError("tone_index가 (상승−하락)/(상승+하락+보합)과 다릅니다.")
    # 12_seoul_news.py:145-146 tone_coverage = scored / n (기사 0건 달은 원래 결측)
    r["tone_coverage"] = scored / r.n.replace(0, np.nan)
    return r[["ym", "n", "up", "down", "flat", "tone_index", "tone_coverage"]].reset_index(
        drop=True
    )


def district_placeholder(months: list[str]) -> pd.DataFrame:
    """구 뉴스 자리 표시(값 없음). 12_seoul_news.py:203-210 의 행 구성(달 × 25개 구)만 따릅니다.

    use_city=True 는 12번이 지역 기사가 10건 미만인 구에 서울 값을 쓰는 경로입니다. 실제 구별 값은 없으므로
    모든 특성 열은 결측이고, 이 열을 쓰는 결과(뉴스 특성 모델)는 내지 않습니다.
    """
    index = pd.MultiIndex.from_product([months, DISTRICT_ORDER], names=["ym", "gu"])
    frame = index.to_frame(index=False)
    frame["use_city"] = True
    for column in PLACEHOLDER_COLUMNS:
        frame[column] = np.nan
    return frame


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def iter_history_rows(kind: str, directory: Path = HISTORY_DIR):
    """구 하나씩(sale/rent) 구 × 계약월 snapshot 행을 내줍니다(검증은 history 모듈과 같음).

    중복 제거 키와 집계 키가 모두 구를 포함하므로 구 단위로 나눠 처리해도 결과가 같습니다.
    """
    config = json.loads((directory / "dataset_config.json").read_text(encoding="utf-8"))
    months = pd.period_range(config["start"], config["end"], freq="M").strftime("%Y%m")
    for gu in sorted(config["gu_codes"]):
        paths = [directory / kind / gu / f"{month}.json" for month in months]
        missing = [p for p in paths if not p.exists()]
        if missing:
            raise ValueError(f"{kind} snapshot {len(missing)}개가 없습니다.")
        for path, month in zip(paths, months, strict=True):
            _validate_snapshot(path, kind, gu, month, config["sale_service"])
        rows, _ = read_snapshots(paths, f"molit-{kind}")
        yield gu, rows


def copy_script(script: Path, work: Path) -> Path:
    """스크립트를 바이트 그대로 작업 폴더 src/ 에 복사하고 해시가 같은지 확인합니다."""
    target = work / "src" / script.name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(script, target)
    if sha256(target) != sha256(script):
        raise RuntimeError("복사본이 원본과 바이트 단위로 다릅니다.")
    return target
