"""Package the study v2 §10.2 expanded YouTube sample into public_artifacts/current/study_v2.json.

uv run --all-extras python scripts/package_study_v2_youtube_expanded.py

Writes only the ``youtube_expanded`` key of study_v2.json (other keys are left as they are).
Derived statistics only: collection counts, per-month video counts, errors, differences,
CIs, p-values. No video titles, descriptions, video/channel IDs, monthly tone values or
AR(1) parameters.
"""

import json
from pathlib import Path

from package_study_v2 import OUTPUT, _round
from package_study_v2_youtube import LENGTH_KEYS, _coverage, _row

SOURCE = Path("data/processed/study-v2/youtube_x_results.json")
NAMES = {
    "Y4a_x": "Y4a_x 확대 표본 제목 Yx+ − F+ (h=3, §10.2)",
    "Y4c_x": "Y4c_x 확대 표본 제목 Yx+ − F+ (h=1, §10.2)",
    "Y4a_xd": "Y4a_xd 확대 표본 설명란 Yxd+ − F+ (h=3, §10.2)",
    "Y4c_xd": "Y4c_xd 확대 표본 설명란 Yxd+ − F+ (h=1, §10.2)",
}


def youtube_expanded() -> dict | None:
    if not SOURCE.exists():
        return None
    data = json.loads(SOURCE.read_text())
    index = data["index"]
    rows = []
    for name, row in data["comparisons"].items():
        out = _row("Y4a", row)  # shared shaping; the label is replaced below
        out["name"], out["label"] = name, NAMES[name]
        rows.append(out)
    return {
        "label": "§10.2 유튜브 표본 확대 (수집 전 등록 9de3aad, 2026-12-01) — 탐색적",
        "protocol": "docs/study-v2-protocol.md#102-유튜브-표본-확대-2026-12-01-확대-표본-결과-계산-전-고정--탐색적",
        "notice": (
            "YouTube Data API(공식)의 search.list로 '부동산 전망'을 2020-01~2026-10 Asia/Seoul "
            "월별 창마다 게시일순으로 최대 2페이지(100개)씩 받고, 언론사 채널을 빼고(채널 상한 "
            "없음) 월을 넘는 중복 영상을 지운 뒤 videos.list로 설명란을 받았습니다. §3 TF-IDF "
            "분류기(다시 학습하지 않음)를 제목과 설명란에 각각 적용해 §10과 같은 규칙의 서울 월 "
            "지수(평균, log(1+영상 수), 결측 표시와 0)를 만들고, §10과 같은 모델·학습 행·검정"
            "(블록 CI, 단측 DM-HLN, AR(1) 강한 가짜 변수 200번)으로 비교했으며 이 네 비교에만 "
            "BH-FDR 10%를 적용했습니다. Q4 결과를 본 뒤 정한 확대라 모두 탐색적이고, 검색 "
            "결과는 확률 표본이 아닙니다."
        ),
        "collection": index["collection"],
        "measurement": {
            "classifier": "direction-v1 TF-IDF(char_wb 2-4gram) + LR, P(낙관) − P(비관)",
            "videos": index["videos"],
            "per_month_counts": index["per_month_counts"],
            "count_distribution": index["count_distribution"],
            "count_distribution_from_origins": index["count_distribution_from_origins"],
            "title_coverage": _coverage(index["title_coverage"]),
            "title_coverage_from_origins": _coverage(index["title_coverage_from_origins"]),
            "description_lengths": {k: index["description_lengths"][k] for k in LENGTH_KEYS},
            "description_coverage": _coverage(index["description_coverage"]),
            "description_coverage_from_origins": _coverage(
                index["description_coverage_from_origins"]
            ),
            "corr_title_description_video": index["corr_title_description_video"],
        },
        "sample": data["sample"],
        "groups": data["groups"],
        "comparisons": rows,
        "bh_family": data["bh_family"],
        "alpha_choice": data["alphas"],
        "deviations": data["deviations"],
    }


def main() -> None:
    payload = json.loads(OUTPUT.read_text())
    payload["youtube_expanded"] = youtube_expanded()
    OUTPUT.write_text(json.dumps(_round(payload), ensure_ascii=False, indent=2) + "\n")
    print(f"wrote youtube_expanded into {OUTPUT}")


if __name__ == "__main__":
    main()
