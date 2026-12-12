"""README.md of the integrated output folder (Korean, plain): the command, the steps, what was not done."""

from __future__ import annotations

import json
from pathlib import Path

FROZEN_STEPS = [
    ("00_problem … 12_decision", "기획안 재현 실행 00~12단계(고정 코드 그대로)"),
    ("10b_youtube_forecast", "유튜브 예측 신호 보조 분석(보충 1, 고정 코드 그대로)"),
    ("10e_expanding", "시험 시점마다 다시 학습(보충 6, 고정 코드 그대로)"),
    ("12b_rule_comparison", "매수 규칙 비교(보충 5, 고정 코드 그대로)"),
    ("report.md", "고정 파이프라인 보고서(추가 분석 절 포함)"),
    ("reproduction_check", "다시 돌린 숫자와 발표된 proposal-run-v1 숫자의 대조(허용 오차 5e-4)"),
]
NEW_STEPS = [
    (
        "13_trades",
        "매매 원자료를 거래 단위로 읽음(해제·직거래 제외). 거래 행은 git 밖 비공개 캐시(data/processed/integrated-v1/)에만 있고, 이 폴더에는 건수만 있습니다.",
    ),
    (
        "14_prices",
        "가격 두 가지: 구 중위가(60~85㎡)와 같은 단지·면적 짝. 둘 다 값이 있는 칸에서 비교",
    ),
    ("15_b_groups", "매수 손해 패턴 분석의 H1(전세가율)·H2(금리 국면)를 월 단위로 합쳐 다시 계산"),
    (
        "16_c_events",
        "방향·사건연구 분석의 시차 사건연구를 기획안 재현 분석의 뉴스 논조로 다시 계산",
    ),
    (
        "17_c_direction",
        "방향 분류(시험 연도 2019~2025, 해마다 다시 학습), 변수를 기준월 값으로 씀. **변수 시점 가정 때문에 생긴 값**이라 예측력의 근거가 아닙니다(보충 8 정정).",
    ),
    (
        "17b_c_direction_lagged",
        "17단계의 정정판: 시장 변수 8개와 뉴스 논조를 구별로 공표 지연(1개월, 민감도 2개월)만큼 늦춤. '직전 추세의 반대' 기준 추가",
    ),
    ("18_c_oos", "뉴스 표본 밖 점검(확장 창 OLS 대 학습 평균)"),
    ("12b_ext_2011", "매수 규칙 비교를 매수월 2011-07부터로 넓힘(기존 12b는 그대로)"),
    (
        "19_compare",
        "매수 손해 패턴 분석과 방향·사건연구 분석의 발표 숫자와 나란히 보기(compare.md, compare.csv)",
    ),
]


def _load(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def min_districts_sentence(by_k: list[dict]) -> str:
    """Fewest districts behind a Seoul matched-pair month, over every lag k and per window."""
    parts = []
    for window in dict.fromkeys(r["window"] for r in by_k):
        rows = [r for r in by_k if r["window"] == window]
        low = int(min(r["min_districts"] for r in rows))
        ks = ", ".join(str(int(r["k"])) for r in rows if int(r["min_districts"]) == low)
        k4 = next((int(r["min_districts"]) for r in rows if int(r["k"]) == 4), None)
        parts.append(f"{window} 창 {low}개(k = {ks}; k = 4에서는 {k4}개)")
    return (
        "- **짝 가격의 구 수:** 일부 달의 서울 짝 가격은 적은 수의 구에 기댑니다. 시차 k = 1~12 전체에서 달별 최소 구 수는 "
        + ", ".join(parts)
        + "입니다. 16단계는 모든 시차를 쓰므로, 이런 달은 서울 값이 한두 구의 짝 변동률로 정해집니다. 달별 값은 `14_prices/seoul_monthly.csv`의 `districts_common`에 있습니다."
    )


def deviations(out: Path) -> list[str]:
    """Departures from 보충 8 and caveats (보충 8 정정), with numbers read from the step results."""
    p14 = _load(out / "14_prices" / "result.json") or {}
    b15 = _load(out / "15_b_groups" / "result.json") or {}
    lines = []
    if b15:
        months = b15["H2"]["buy_months"]
        lines.append(
            f"- **15단계 H2 매수월:** 직전 12개월 기준금리 변화가 필요하고 금리 자료가 2011-01부터라, H2의 매수월은 보충 8의 '2011-07 이후'가 아니라 {months[0]}~{months[1]}입니다. H1은 {b15['H1']['buy_months'][0]}부터입니다."
        )
    lines += [
        "- **17단계 변수 시점:** 17단계는 변수를 기준월 값으로 써서, 가격 변수와 정답이 같은 달의 구 중위가를 함께 씁니다. 모형이 월 중위가의 되돌림을 배워 '직전 달에 올랐으면 내린다'는 규칙만으로도 다수 기준보다 높게 나옵니다. 그래서 17단계 값은 변수 시점 가정 때문에 생긴 값이고, 정정한 17b(변수를 공표 지연만큼 늦춤)를 씁니다. 정정은 처음 결과를 본 뒤 정했습니다(보충 8 정정).",
        "- **18단계 학습 시작:** 보충 8에 학습 시작 월이 없어 방향·사건연구 분석의 참고 코드대로 2020-01부터 학습합니다. 판정 옆에 Holm 보정 Diebold–Mariano p값을 적었고, 부트스트랩 구간만 0 밖인 판정은 그렇다고 적었습니다.",
        "- **14단계 구간:** C − B 차이의 구간은 참고용입니다. 보충 8에 14단계 판정 규칙이 없어 판정하지 않습니다.",
    ]
    if p14:
        k4 = p14.get("k4", {})
        same = all(
            abs(v["jibun_diff_C_minus_B"] - v["diff_C_minus_B"]) < 1e-12 for v in k4.values()
        )
        lines.append(
            "- **지번 민감도:** 지번을 키에 더해도 단지·면적 키가 2개만 달라져"
            + (" 결과가 주 분석과 같습니다." if same else " 결과가 거의 같습니다.")
        )
        lines.append(min_districts_sentence(p14.get("by_k", [])))
        last = p14.get("definitions", {}).get("last_price_month")
        lines.append(
            f"- **마지막 가격 월({last}):** 원자료를 2026-11-27에 받았으므로 마지막 달은 늦게 신고된 거래가 빠져 조금 불완전할 수 있습니다."
        )
    return lines


def build(out: Path, info: dict) -> str:
    lines = [
        f"# 통합 실행 결과 ({out.name})",
        "",
        "기획안 재현 분석의 원자료 위에서 기획안 재현 실행(00~12단계와 추가 분석)을 그대로 다시 돌리고, 매수 손해 패턴 분석과 방향·사건연구 분석의 핵심 방법을 같은 자료로 다시 구현해 나란히 봅니다. 방법은 계산 전에 `docs/proposal-run-plan.md`의 보충 8에 고정했습니다. 모두 사후·탐색적 분석이며 확증 결과가 아닙니다.",
        "",
        "## 실행",
        "",
        "```bash",
        f"uv run --extra analysis python -m housing_workbench.integrated --out artifacts/{out.name}",
        "```",
        "",
        "- 고정 파이프라인의 05단계(텍스트)는 kiwipiepy가 필요합니다. `uv sync --all-extras`로 설치합니다.",
        "- 원자료(`data/raw`, `data/processed`)는 git에 없습니다. 이 폴더(`artifacts/`)도 git에 넣지 않습니다(proposal-run-v1과 같은 방식).",
        "- 이미 결과가 있는 새 단계는 덮어쓰지 않고 멈춥니다. 고정 단계는 결과가 있으면 건너뜁니다.",
        "",
        "## 단계",
        "",
        "| 폴더 | 내용 | 상태 |",
        "|---|---|---|",
    ]
    for name, text in FROZEN_STEPS:
        lines.append(f"| `{name}` | {text} | 고정 단계 |")
    for slug, text in NEW_STEPS:
        status = "실행함" if (out / slug / "result.json").exists() else "하지 않음"
        lines.append(f"| `{slug}` | {text} | {status} |")
    check = _load(out / "reproduction_check" / "result.json")
    lines += ["", "## 재현 대조", ""]
    if check:
        bad = [f["file"] for f in check["files"] if f["status"] != "match"]
        lines.append(
            f"- 비교한 파일 {len(check['files'])}개, 어긋난 값 {check['mismatch_count']}개"
            + (f"(파일: {', '.join(bad)})" if bad else "")
            + ". 어긋난 값은 고치지 않고 `reproduction_check/mismatches.csv`에 그대로 적었습니다."
        )
    else:
        lines.append("- 이번 실행에는 재현 대조가 없습니다.")
    lines += ["", "## 보충 8과 다른 점, 읽을 때 알아 둘 점", ""]
    lines += deviations(out)
    not_done = info.get("not_done", [])
    lines += ["", "## 하지 못한 것", ""]
    lines += [f"- `{n['step']}`: {n['reason']}" for n in not_done] or ["- 없습니다."]
    lines += [
        "- 보충 8의 '하지 않는 것'(매수 손해 패턴 분석의 의사결정나무 규칙, 정책·강남권 사건연구, 그레인저 검정, 2007년 창, 방향·사건연구 분석의 기사 분류기와 LLM 판정, 유튜브 자막)은 계획대로 하지 않았습니다.",
        "",
        "## 읽을 때 주의",
        "",
        "- 다시 구현한 결과가 원래 분석의 판정과 다르면 `19_compare/compare.md`에 둘을 함께 적었습니다. 뉴스 지수(기획안 재현 분석의 사전 논조 대 방향·사건연구 분석의 분류기 지수)와 자료·기간이 다르므로 원래 코드의 재현 실패가 아닙니다.",
        "- 사람을 구분하지 않고 분석 이름(기획안 재현 분석, 매수 손해 패턴 분석, 방향·사건연구 분석)으로 적습니다. 공개 산출물은 집계만 담습니다.",
        "",
        f"실행 시간: {info.get('seconds', '—')}초. 단계별 시간은 `integrated_run.json`에 있습니다.",
    ]
    return "\n".join(lines) + "\n"
