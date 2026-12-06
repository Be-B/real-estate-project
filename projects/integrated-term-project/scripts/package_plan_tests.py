"""Package appendix C items 1-2 (RQ3 interaction, business KPI) as aggregate-only JSON."""

import argparse
import json
from pathlib import Path

from housing_workbench.plan_tests import PROTOCOL, run_plan_tests


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument(
        "--output", type=Path, default=Path("public_artifacts/current/plan_tests.json")
    )
    args = parser.parse_args()
    result = run_plan_tests(args.root)
    payload = {
        "schema": "plan_tests.v1",
        "protocol": PROTOCOL,
        "status": "exploratory",
        "items": ["C1 RQ3 구 유형 × 뉴스 상호작용", "C2 비즈니스 KPI 사후 검증"],
        "notice": (
            "2022-01 이후 시험 기간을 이미 확인한 뒤 수행한 탐색적 분석입니다. "
            "결과와 무관하게 사전 설정의 모든 항목을 보고하며, 인과 효과나 투자 권고가 아닙니다."
        ),
        "limitations": [
            result["rq3"]["limitation"],
            "KPI는 84㎡·자기자본 30%·대출 금리 = 기준금리 + 1.5%p·단순 이자만 반영하며 세금·거래비용·보유비용을 넣지 않았습니다.",
            *(
                ["비중첩 24개월 블록이 5개 미만이라 KPI 차이의 신뢰구간을 보류했습니다."]
                if result["kpi"]["scopes"]["pooled"]["primary_comparison"]["ci_95"] is None
                else []
            ),
            "구·월 중위가격은 관측 거래 구성에 영향을 받습니다.",
        ],
        "deviations": [
            *result["deviations"],
            "부록 K(LLM 완전 배제)에 따라 RQ3 민감도 분석의 LLM 제목 지수 패널(seoul-newsl)을 분류기 "
            "위치 개체명 지수 패널(seoul-newskl)로 바꿨습니다. 주 분석(감성 사전)은 그대로입니다.",
        ],
        "llm_excluded": "LLM 기반 측정치는 부록 K 결정에 따라 실행했으나 제외했습니다.",
        "rq3": result["rq3"],
        "kpi": result["kpi"],
        "original_text_public": False,
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    )
    primary = next(run for run in result["rq3"]["runs"] if run["role"] == "primary")
    print(
        f"계획 검정 결과 저장: {args.output} "
        f"(RQ3 주 분석 Wald p={primary['joint_wald']['p_value']:.4f})"
    )


if __name__ == "__main__":
    main()
