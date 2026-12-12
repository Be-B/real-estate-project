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
    ("15_b_groups", "팀원B의 H1(전세가율)·H2(금리 국면)를 월 단위로 합쳐 다시 계산"),
    ("16_c_events", "팀원C의 시차 사건연구를 팀원A의 뉴스 논조로 다시 계산"),
    ("17_c_direction", "방향 분류(시험 연도 2019~2025, 해마다 다시 학습)"),
    ("18_c_oos", "뉴스 표본 밖 점검(확장 창 OLS 대 학습 평균)"),
    ("12b_ext_2011", "매수 규칙 비교를 매수월 2011-07부터로 넓힘(기존 12b는 그대로)"),
    ("19_compare", "팀원B·C의 발표 숫자와 나란히 보기(compare.md, compare.csv)"),
]


def _load(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def build(out: Path, info: dict) -> str:
    lines = [
        "# 통합 실행 결과 (integrated-v1)",
        "",
        "팀원A의 원자료 위에서 기획안 재현 실행(00~12단계와 추가 분석)을 그대로 다시 돌리고, 팀원B·C의 핵심 방법을 같은 자료로 다시 구현해 나란히 봅니다. 방법은 계산 전에 `docs/proposal-run-plan.md`의 보충 8에 고정했습니다. 모두 사후·탐색적 분석이며 확증 결과가 아닙니다.",
        "",
        "## 실행",
        "",
        "```bash",
        "uv run --extra analysis python -m housing_workbench.integrated --out artifacts/integrated-v1",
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
    not_done = info.get("not_done", [])
    lines += ["", "## 하지 못한 것", ""]
    lines += [f"- `{n['step']}`: {n['reason']}" for n in not_done] or ["- 없습니다."]
    lines += [
        "- 보충 8의 '하지 않는 것'(팀원B의 의사결정나무 규칙, 정책·강남권 사건연구, 그레인저 검정, 2007년 창, 팀원C의 기사 분류기와 LLM 판정, 유튜브 자막)은 계획대로 하지 않았습니다.",
        "",
        "## 읽을 때 주의",
        "",
        "- 다시 구현한 결과가 팀원의 원래 판정과 다르면 `19_compare/compare.md`에 둘을 함께 적었습니다. 뉴스 지수(팀원A 사전 논조 대 팀원C 분류기 지수)와 자료·기간이 다르므로 팀원 코드의 재현 실패가 아닙니다.",
        "- 팀원 이름 대신 팀원A·B·C로 적습니다. 공개 산출물은 집계만 담습니다.",
        "",
        f"실행 시간: {info.get('seconds', '—')}초. 단계별 시간은 `integrated_run.json`에 있습니다.",
    ]
    return "\n".join(lines) + "\n"
