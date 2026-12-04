"""Package study v2 §14 (housing-nsi bridge) into public_artifacts/current/study_v2.json.

uv run --all-extras python scripts/package_study_v2_bridge.py

Writes only the ``bridge`` key of study_v2.json (other keys are left as they are). Every
news-dependent comparison is extracted with the §13 function (``v2_rows``) from the
original v2 output, the §13 T and D workspaces and the §14 NSI, NSI-U and ENSI workspaces,
so the rows line up one to one, and the verdict is the §13.4 rule. Aggregates only: no
titles, excerpts, article ids or KB index values.
"""

import json
from pathlib import Path

import pandas as pd
from package_study_v2 import OUTPUT, _round
from package_study_v2_excerpt import ORIGINAL, _read, side_by_side, v2_rows

from housing_workbench import study_v2_nsi as nsi

WORKSPACES = {
    "T": Path("tmp/x13-ws/T"),
    "D": Path("tmp/x13-ws/D"),
    "NSI": Path("tmp/nsi-ws/NSI"),
    "NSIU": Path("tmp/nsi-ws/NSIU"),
    "ENSI": Path("tmp/nsi-ws/ENSI"),
}
OUT = Path("data/processed/study-v2")
# §14.6 rows, in table order (labels as produced by v2_rows).
HEADLINE = [
    "Q2 ridge h=1 (주)",
    "Q2b ridge h=1",
    "Q2 ridge h=3",
    "Q2b ridge h=3",
    "§8 R1 N+ − F+ h=1",
    "§8 R1 N+ − F+ h=3",
    "§8 R2 N_r2 − F h=1",
    "§8 R2 N+_r2 − F+ h=3",
    "§8 R3 N_r3 − F h=1",
    "§9.4 wide α N − F h=1",
    "§9.4 wide α N+ − F+ h=1",
    "§9.4 wide α N+ − F+ h=3",
    "weekly Q2",
    "weekly Q2b",
    "§9 Q2 original",
    "§9 Q2 wide",
    "§9 R8_N+ original",
    "§9 R8_N+ wide",
]
MEASURE_KEYS = ("measure", "article_rule", "tau", "labels", "scope_articles", "measure_articles",
                "share_of_scope", "months", "index_stats", "reproduction_on_housing_nsi_set",
                "article_set_check", "original_set_vs_housing_nsi_monthly",
                "gu_comparison_with_housing_nsi", "inputs_sha256")  # fmt: skip


def measures() -> dict:
    out = {}
    for name, path in nsi.MEASURES.items():
        summary = _read(path / "summary.json")
        out[name] = None if summary is None else {k: summary.get(k) for k in MEASURE_KEYS}
    return out


def checks(workspace: Path) -> dict:
    out = workspace / OUT
    robust = _read(out / "robustness_news_summary.json") or {}
    weekly = _read(out / "dl_weekly_timing.json") or {}
    q2 = _read(out / "dl_q2_results.json") or {}
    return {
        **(_read(out / "bridge_checks.json") or {}),
        "robustness_rebuild_reproduces_index": robust.get("reproduces_direction_v1"),
        "r2_kept_share": robust.get("r2_kept_share"),
        "r2_fallback_rows": robust.get("r2_fallback_rows"),
        "r3_dropped_share": robust.get("r3_dropped_share"),
        "weekly_index_reproduces_primary": weekly.get("weekly_index_reproduces_primary"),
        "weekly_seoul_fallback_share": weekly.get("seoul_fallback_share"),
        "q2_narrow_grid_reproduced": None
        if not q2
        else q2["q2_narrow_grid_reproduced_diff"] == q2["q2_primary_diff"],
    }


def contrasts() -> dict:
    out = {}
    dtype = {"gu_code": str, "month": str}
    for label, (file, group, horizon) in nsi.CONTRASTS.items():
        a = WORKSPACES["NSI"] / OUT / file
        b = WORKSPACES["NSIU"] / OUT / file
        if a.exists() and b.exists():
            out[label] = nsi.filter_contrast(
                pd.read_csv(a, dtype=dtype), pd.read_csv(b, dtype=dtype), group, horizon
            )
    return out


def bridge() -> dict:
    original = v2_rows(ORIGINAL)
    new = {name: v2_rows(path / OUT) for name, path in WORKSPACES.items()}
    new = {name: rows for name, rows in new.items() if rows}
    rows = side_by_side(original, new)
    return {
        "protocol": "docs/study-v2-protocol.md §14",
        "label": "사후·탐색적: v2·§13·housing-nsi 결과를 모두 본 뒤 등록. 원래 판정을 대체하지 않음",
        "labels_note": "NSI 분류기 학습 라벨은 claude-sonnet-5-5 주석, 골드는 AI만(claude-opus-5-5), "
        "사람 검증 없음",
        "verdict_rule": "원래와 같음 = 부호와 원래 기준(홀름 5% → BH 10% → CI)의 유의 여부가 같음",
        "measures": measures(),
        "checks": {name: checks(WORKSPACES[name]) for name in ("NSI", "NSIU", "ENSI")},
        "headline": HEADLINE,
        "v2": rows,
        "nsi_vs_nsiu": contrasts(),
        "nsi_vs_nsiu_note": "월별 |오차_NSI| − |오차_NSI-U| 평균(같은 F/F+), 블록 = h, seed 42, "
        "보정 없음, 기술 통계",
        "unchanged": "Q1·C2(설문), RQ4(§11), RQ5–RQ8(§12), §10 유튜브는 뉴스 지수를 입력으로 "
        "쓰지 않아 다시 계산하지 않았습니다. v1은 §14 범위가 아닙니다.",
    }


def main() -> None:
    payload = json.loads(OUTPUT.read_text())
    payload["bridge"] = _round(bridge())
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(f"bridge: {len(payload['bridge']['v2'])} v2 rows")


if __name__ == "__main__":
    main()
