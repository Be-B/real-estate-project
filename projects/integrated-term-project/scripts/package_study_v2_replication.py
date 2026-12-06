"""Package the study v2 §9 replication (Seoul only) into public_artifacts/current/study_v2.json.

uv run --all-extras python scripts/package_study_v2_replication.py

Writes the ``replication`` key of study_v2.json (``package_study_v2.py`` also calls
``replication()`` so a full repackage keeps it). Derived statistics only: errors,
differences, CIs, p-values, chosen ridge alphas. No KB index or survey values, no AR(1)
intercepts or variances, no article titles.
"""

import json
from pathlib import Path

from package_study_v2 import OUTPUT, _comparison, _round

SOURCE = Path("data/processed/study-v2/replication_results.json")
NAMES = {
    "C2": "C2 기간 재현(서울, 원점 2016-01~2019-12)",
    "Q1": "v2 Q1 설문 S − F (h=1)",
    "Q2": "v2 Q2 뉴스 N − F (h=1)",
    "R8_S+": "§8 설문 S+ − F+ (h=3)",
    "R8_N+": "§8 뉴스 N+ − F+ (h=3)",
}


def _strong(row: dict) -> dict | None:
    block = row.get("strong_placebo")
    if block is None:
        return None
    keys = ("draws", "at_least_as_good", "empirical_p", "placebo_median", "placebo_q05")
    return {k: block[k] for k in keys}


def _row(name: str, row: dict) -> dict:
    out = _comparison(row)
    out["name"] = name
    out["grid"] = row["grid"]
    out["dm_one_sided_p"] = row["dm_one_sided_p"]
    out["strong_placebo"] = _strong(row)
    if name == "C2":  # 2020/2022 split labels do not apply to 2016-2019 origins
        out.pop("subperiods")
    for key in ("holm_p", "reject_5pct_holm", "bh_q", "significant_fdr_10pct"):
        if key in row:
            out[key] = row[key]
    return out


def replication() -> dict | None:
    if not SOURCE.exists():
        return None
    data = json.loads(SOURCE.read_text())
    comparisons = data["comparisons"]
    c2 = comparisons["C2"]["grids"]["wide"]
    recomputes = []
    for name, block in comparisons.items():
        if name == "C2":
            continue
        stored = block["stored"]
        recomputes.append(
            {
                "name": name,
                "label": NAMES[name],
                "stored_narrow_grid": {
                    "diff_b_minus_a_pp": stored["diff_b_minus_a"],
                    "ci_95": stored["ci_95"],
                    "dm_p_two_sided": stored["p_value"],
                    "shuffle_placebo_p_20": stored["placebo_shuffle_p"],
                },
                "narrow_grid_reproduces_stored": block["grids"]["original"]["reproduces_stored"],
                "narrow_grid": _row(name, block["grids"]["original"]),
                "wide_grid": _row(name, block["grids"]["wide"]),
            }
        )
    return {
        "label": "§9 재현(결과 계산 전 고정, 2026-11-30); 확증 검정은 C2 하나",
        "protocol": "docs/study-v2-protocol.md#9-재현확장-2026-11-30-재현-결과-계산-전-고정",
        "scope_note": "서울 기준: 2026-11-30 범위 결정으로 C1(서울 외 지역)과 C3(지역 뉴스)는 "
        "실행하지 않았습니다.",
        "notice": (
            "C2는 2020년대와 겹치지 않는 서울 2016-01~2019-12 원점에서 §8의 3개월 설문 이득"
            "(S+ − F+)을 다시 검정했습니다. 학습은 원점까지 목표가 확정된 2014-01 이후 행만 "
            "쓰고, 릿지 α는 logspace(-3,6,19)에서 고릅니다. 검정은 DM-HLN 단측(개선 방향), "
            "이동 블록 부트스트랩 95% CI(블록 3개월, seed 42)이며, 홀름 가족은 C2 하나입니다. "
            "강한 가짜 변수 검사(§9.2)는 추가 변수마다 실제 계열과 AR(1) 계수·혁신 분산이 같은 "
            "가짜 계열을 같은 집계 수준(권역·구·서울)에 넣어 200번(seed 1–200) 다시 학습합니다."
        ),
        "alphas": {"narrow": "logspace(-3,3,13)", "wide": "logspace(-3,6,19)"},
        "c2_sample": data["c2_sample"],
        "confirmatory": {"C2": _row("C2", c2)},
        "recomputes": recomputes,
        "secondary_family": data["secondary_family"],
        "alpha_choice": data["alphas"],
        "deviations": data.get("deviations", []),
    }


def main() -> None:
    payload = json.loads(OUTPUT.read_text())
    payload["replication"] = replication()
    OUTPUT.write_text(json.dumps(_round(payload), ensure_ascii=False, indent=2) + "\n")
    print(f"wrote replication into {OUTPUT}")


if __name__ == "__main__":
    main()
