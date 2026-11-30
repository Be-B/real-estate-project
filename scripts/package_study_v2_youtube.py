"""Package the study v2 §10 YouTube analysis (Q4) into public_artifacts/current/study_v2.json.

uv run --all-extras python scripts/package_study_v2_youtube.py

Writes only the ``youtube`` key of study_v2.json (other keys are left as they are).
Derived statistics only: coverage counts, errors, differences, CIs, p-values. No video
titles, comments, video/comment/channel IDs, monthly tone values or AR(1) parameters.
"""

import json
from pathlib import Path

from package_study_v2 import OUTPUT, _comparison, _round

SOURCE = Path("data/processed/study-v2/youtube_results.json")
NAMES = {
    "Y4a": "Y4a 유튜브 제목 Y+ − F+ (h=3, 주)",
    "Y4b": "Y4b 설문 위 유튜브 제목 SY+ − S+ (h=3)",
    "Y4c": "Y4c 유튜브 제목 Y+ − F+ (h=1)",
    "Y4a_c": "Y4a 댓글 지수 Yc+ − F+ (h=3, 보조)",
    "Y4b_c": "Y4b 댓글 지수 SYc+ − S+ (h=3, 보조)",
    "Y4c_c": "Y4c 댓글 지수 Yc+ − F+ (h=1, 보조)",
    "Y4a_d": "Y4a 설명란 지수 Y+_설명 − F+ (h=3, §10.1)",
    "Y4c_d": "Y4c 설명란 지수 Y+_설명 − F+ (h=1, §10.1)",
}
LENGTH_KEYS = (
    "texts", "empty", "chars_mean", "chars_median", "chars_p90", "chars_max", "over_1000_chars",
)  # fmt: skip
COVERAGE_KEYS = (
    "from", "to", "months", "months_with_items", "items",
    "per_month_mean", "per_month_median", "per_covered_month_mean", "max_per_month",
)  # fmt: skip


def _coverage(block: dict) -> dict:
    return {k: block[k] for k in COVERAGE_KEYS}


def _row(name: str, row: dict) -> dict:
    out = _comparison(row)
    out.pop("subperiods")  # origins start 2022-01; the 2020-2021 split is empty
    out["name"] = name
    out["label"] = NAMES[name]
    out["index"] = row["index"]
    out["role"] = row["role"]
    out["dm_one_sided_p"] = row["dm_one_sided_p"]
    strong = row.get("strong_placebo")
    out["strong_placebo"] = (
        None
        if strong is None
        else {
            k: strong[k]
            for k in ("draws", "at_least_as_good", "empirical_p", "placebo_median", "placebo_q05")
        }
    )
    return out


def youtube() -> dict | None:
    if not SOURCE.exists():
        return None
    data = json.loads(SOURCE.read_text())
    index = data["index"]
    rules = index["comment_month_rules"]
    return {
        "label": "§10 유튜브 보조 분석 Q4 (결과 계산 전 고정, 2026-11-30) + §10.1 설명란 "
        "(Q4 결과 산출 후·열람 전 등록) — 모두 탐색적",
        "protocol": "docs/study-v2-protocol.md#10-유튜브-보조-분석-q4-2026-11-30-결과-계산-전-고정--탐색적",
        "notice": (
            "유튜브 '부동산 전망' 검색 결과의 선택 채널 20개 영상(2020-01~2026-10)의 제목과 "
            "댓글에 §3 TF-IDF 집값 방향 분류기(다시 학습하지 않음)를 적용해 서울 월 지수를 "
            "만들었습니다. 영상이 없는 달은 0과 결측 표시를 넣습니다. 구 고정효과 릿지(α는 "
            "logspace(-3,6,19)), 원점 2022-01부터 매월, 학습은 2020-01 이후 행만 쓰고 비교 "
            "모델은 모두 같은 행을 씁니다. 검정은 이동 블록 부트스트랩 95% CI(블록 = h, "
            "seed 42), DM-HLN 단측 p(개선 방향), §9.2 강한 가짜 변수 검사(서울 단일 계열 "
            "AR(1), 200번), 실행한 Q4 여덟 비교의 BH-FDR 10%입니다. §10.1 설명란 지수는 "
            "설명란 전체를 한 텍스트로 같은 분류기에 넣어 제목 지수와 같은 규칙으로 만들었고, "
            "자막은 수집이 29/294에서 차단되어 비교하지 않았습니다. 2022 이후는 v1에서 본 구간이라 "
            "모두 탐색적이며, 관련도순 검색 결과는 확률 표본이 아닙니다."
        ),
        "measurement": {
            "classifier": "direction-v1 TF-IDF(char_wb 2-4gram) + LR, P(낙관) − P(비관)",
            "videos": index["videos"],
            "comments_loaded": index["comments_loaded"]["unique_comments"],
            "comments_usable": rules["usable_comments"],
            "comments_outside_months": rules["outside_requested_months"],
            "comments_edited_after_month_excluded": rules["excluded_edited_after_month"],
            "title_coverage": _coverage(index["title_coverage"]),
            "title_coverage_from_origins": _coverage(index["title_coverage_from_origins"]),
            "comment_coverage": _coverage(index["comment_coverage"]),
            "comment_coverage_from_origins": _coverage(index["comment_coverage_from_origins"]),
            "corr_title_comment_tone": index["corr_title_comment_tone_both_present"],
            "description_lengths": {k: index["description_lengths"][k] for k in LENGTH_KEYS},
            "description_coverage": _coverage(index["description_coverage"]),
            "description_coverage_from_origins": _coverage(
                index["description_coverage_from_origins"]
            ),
            "corr_title_description_video": index["corr_title_description_video"],
            "transcripts": {k: index["transcripts"][k] for k in ("videos", "ok", "used", "reason")},
        },
        "sample": data["sample"],
        "groups": data["groups"],
        "comparisons": [_row(name, row) for name, row in data["comparisons"].items()],
        "bh_family": data["bh_family"],
        "not_run": data.get("not_run", {}),
        "alpha_choice": data["alphas"],
        "deviations": data["deviations"],
    }


def main() -> None:
    payload = json.loads(OUTPUT.read_text())
    payload["youtube"] = youtube()
    OUTPUT.write_text(json.dumps(_round(payload), ensure_ascii=False, indent=2) + "\n")
    print(f"wrote youtube into {OUTPUT}")


if __name__ == "__main__":
    main()
