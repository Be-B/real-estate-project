"""Package appendix L (per-district effects and district traits) into a public aggregate.

uv run --all-extras python scripts/package_district_effects.py
"""

import json
from pathlib import Path

SOURCE = Path("data/processed/district-effects-v1/results.json")
OUTPUT = Path("public_artifacts/current/district_effects.json")


def _round(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {k: _round(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_round(v) for v in value]
    return value


def main() -> None:
    data = json.loads(SOURCE.read_text())
    payload = {
        "schema": "district_effects.v1",
        "protocol": "docs/improvement-protocol.md#부록-l-구-개별-효과와-구-특성-2026-11-30-구별-결과-계산-전-고정",
        "status": "exploratory",
        "notice": (
            "시험 기간을 이미 본 뒤의 탐색적 분석입니다. 구별 차이는 6개월 예측에서 같은 모델의 "
            "B1(뉴스 포함) − B0 절대오차 차이(%p, 음수가 개선)입니다. LLM을 쓰지 않았습니다."
        ),
        "conventions": {
            "test_start": "2022-01",
            "first_half": "2022-01~2024-02",
            "second_half": "2024-03~2026-04",
            "block_bootstrap": "moving block 6 months, seed 42; CI withheld below 5 blocks",
            "district_p": "Diebold–Mariano (HLN) on the district's monthly loss differential",
            "permutations": data["permutations"],
            "traits_period": "2014-01~2021-12 (training period only)",
            "trait_sign": "spearman(구별 차이, 특성) < 0 이면 특성이 클수록 뉴스가 더 도움",
        },
        "primary_measure": data["primary_measure"],
        "measures": data["measures"],
        "deviations": [
            "가짜 변수 대조는 사전등록상 부록 J 측정치만 대상이었으나, 예측값이 저장되어 있지 "
            "않아 seed 42 섞기 예측을 다시 만들면서 다섯 측정치 모두에 적용했습니다(B0 예측은 "
            "저장본과 동일함을 확인).",
            "가격 결측으로 시험 월이 52개월보다 적은 구(최소 28개월)는 프로젝트 규칙대로 신뢰구간과 "
            "DM p값을 보류했고(complete_months=false), 구별 FDR은 나머지 구로만 계산했습니다. "
            "앞·뒤 절반 평균과 특성 상관에는 모든 구를 씁니다.",
            "뉴스 기사 수와 구 자체 논조 비율은 측정치마다 그 실행의 부모 패널에서 계산하므로 측정치별로 "
            "값이 다릅니다. 나머지 다섯 특성은 측정치 간에 같습니다.",
            "3단계 해석 규칙을 모델별 trait_interpretation으로 기록했습니다: 2단계(안정성) p<0.05면 "
            "confirmatory_candidate, 아니면 descriptive_only. 같은 계산을 섞은 뉴스에도 했으므로, "
            "섞은 뉴스에서도 안정성이 유의하면 뉴스 때문이라고 해석하지 않습니다.",
        ],
        "limitations": [
            "구가 25개뿐이라 상관 검정의 검정력이 낮고, 구 특성끼리 강하게 상관합니다.",
            "구 자체 논조 비율은 위치 개체명 배정 뒤 거의 모든 구·월이 1이라 값이 몇 개뿐이며"
            "(near_constant_traits), 그 상관은 동점이 많아 해석하기 어렵습니다.",
            "가짜 뉴스는 seed 42 한 번이며, 15개 측정치×모델의 안정성 검정은 보정하지 않았습니다.",
            "측정치 5개 × 모델 3개를 함께 보므로 안정성 검정 자체도 여러 번 한 셈입니다.",
            "트리 모델은 뉴스 순서를 섞어도 구별 차이가 안정적이고 구 특성과 상관할 수 있어, "
            "실제 뉴스와 가짜 뉴스를 함께 봐야 합니다.",
        ],
        "original_text_public": False,
    }
    OUTPUT.write_text(json.dumps(_round(payload), ensure_ascii=False, indent=1))
    print(f"부록 L 결과 저장: {OUTPUT}")


if __name__ == "__main__":
    main()
