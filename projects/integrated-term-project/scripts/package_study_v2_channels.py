"""Package study v2 §15 (YouTube channel-type clustering) into public_artifacts/current/study_v2.json.

uv run --all-extras python scripts/package_study_v2_channels.py

Writes only the ``channels`` key of study_v2.json (other keys are left as they are).
Aggregates only: K grid, chosen K, stability, cluster sizes, centroid means and z values,
names, missing-month counts, and the downstream comparison statistics. No channel or
video identifiers, titles, descriptions, monthly tone values or AR(1) parameters.
"""

import json
from pathlib import Path

from package_study_v2 import OUTPUT, _comparison, _round

CLUSTERS = Path("data/processed/study-v2/channels_clusters.json")
RESULTS = Path("data/processed/study-v2/channels_results.json")


def _row(name: str, row: dict) -> dict:
    out = _comparison(row)
    out.pop("subperiods", None)
    strong = row.get("strong_placebo")
    out.update(
        {
            "name": name,
            "label": f"{name} {row['cluster_name']}: SC+ − S+ (h=3, §15)",
            "cluster_name": row["cluster_name"],
            "dm_one_sided_p": row["dm_one_sided_p"],
            "holm_p": row["holm_p"],
            "significant_holm_5pct": row["significant_holm_5pct"],
            "strong_placebo": None
            if strong is None
            else {
                k: strong[k]
                for k in (
                    "draws",
                    "at_least_as_good",
                    "empirical_p",
                    "placebo_median",
                    "placebo_q05",
                )
            },  # fmt: skip
        }
    )
    return out


def channels() -> dict | None:
    if not CLUSTERS.exists():
        return None
    c = json.loads(CLUSTERS.read_text())
    r = json.loads(RESULTS.read_text()) if RESULTS.exists() else None
    keep = ("videos", "videos_in_window", "channels_total", "min_videos", "channels_eligible",
            "videos_in_eligible", "channels_without_description", "features", "feature_labels",
            "k_grid", "k", "silhouette", "weak_structure", "stability", "clusters",
            "cluster_index", "sensitivity_min5")  # fmt: skip
    return {
        "label": "§15 유튜브 채널 성향 군집화 (군집·예측 결과 계산 전 등록, 2026-12-06) — 사후·탐색적",
        "protocol": "docs/study-v2-protocol.md#15-유튜브-채널-성향-군집화-2026-12-06-군집예측-결과-계산-전-고정--사후탐색적",
        "notice": (
            "§10.2 확대 표본(YouTube Data API 공식 search.list·videos.list, '부동산 전망', "
            "2020-01~2026-10, 언론사 제외)의 영상 7,549개를 채널로 묶어, 영상 10개 이상 채널의 "
            "특성 6개(영상 수, 활동 기간, 월 영상 수, 같은 달 평균 대비 제목 성향, 제목 논조 기복, "
            "설명란 성향)를 표준화해 K-means로 나눴습니다. 논조는 §3 뉴스 제목 분류기를 유튜브 "
            "제목에 적용한 값이라(사람 라벨 없음, 도메인 차이) 성향 측정이 거칩니다. 군집 소속은 "
            "시험 기간 영상도 써서 정했으므로 후속 예측 검사의 '효과 있음'은 확증할 수 없습니다. "
            "채널·영상 식별자와 텍스트, 월별 논조 값은 공개하지 않습니다."
        ),
        **{k: c[k] for k in keep},
        "downstream": None
        if r is None
        else {
            "sample": r["sample"],
            "groups": r["groups"],
            "comparisons": [_row(n, row) for n, row in r["comparisons"].items()],
            "holm_family": r["holm_family"],
            "alpha_choice": r["alphas_chosen"],
        },
    }


def main() -> None:
    payload = json.loads(OUTPUT.read_text())
    payload["channels"] = channels()
    OUTPUT.write_text(json.dumps(_round(payload), ensure_ascii=False, indent=2) + "\n")
    print(f"wrote channels into {OUTPUT}")


if __name__ == "__main__":
    main()
