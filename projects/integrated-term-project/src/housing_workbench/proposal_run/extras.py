"""추가 분석(사후·탐색적) 절: 10b·10c·10d 유튜브 예측 신호 결과를 report.md에 넣는다.

Plan: docs/proposal-run-plan.md 보충 1–4 (10c·10d는 보충 4로 철회). 본 파이프라인(00–12)은 다시 돌리지 않고, 각 폴더의
result.json만 읽어 report.md의 "## v1과 비교" 앞에 절 하나를 넣거나 바꾼다.

    uv run python -m housing_workbench.proposal_run.extras
"""

from __future__ import annotations

import json
from pathlib import Path

from housing_workbench.proposal_run.report import ci, num

START = "<!-- extras:youtube start -->"
END = "<!-- extras:youtube end -->"
ANCHOR = "## v1과 비교"
MODELS = ("선형회귀", "랜덤포레스트", "XGBoost")


def verdict(interval) -> str:
    """Plan reading rule: upper < 0 reduces error, lower > 0 increases it."""
    if not interval:
        return "CI 없음"
    if interval[1] < 0:
        return "**줄임**"
    if interval[0] > 0:
        return "**늘림**"
    return "차이 없음"


def _rows(label: str, horizons: list[dict], key: str) -> list[str]:
    out = []
    for h in horizons:
        fit = h.get(key) or {}
        cmp_ = fit.get("y1_vs_b1", {})
        if "models" not in cmp_:
            status = fit.get("split", {}).get("youtube", {})
            months = status.get("available_months", {})
            out.append(
                f"| {label} | {h['horizon_months']} | 전체 | 계산 불가 (신호 있는 달: 학습 {months.get('train', '—')}, 시험 {months.get('test', '—')}; 기준 24·6) | | |"
            )
            continue
        by_model = {m["model"]: m for m in cmp_["models"]}
        for model in MODELS:
            m = by_model.get(model)
            if m is None:
                continue
            out.append(
                f"| {label} | {h['horizon_months']} | {model} | {num(m['mean_error_difference_pp'])} | {ci(m.get('ci_95'))} | {verdict(m.get('ci_95'))} |"
            )
    return out


def _tally(lines: list[str]) -> str:
    """Summarise the table's verdicts (forecast-signal rows only) without hand-written conclusions."""
    rows = [
        r for r in lines if r.startswith("| ") and "(참고)" not in r and not r.startswith("| 신호")
    ]

    def pick(word):
        return [
            f"{r.split(' | ')[0][2:]} h{r.split(' | ')[1]} {r.split(' | ')[2]}"
            for r in rows
            if word in r
        ]

    down, up = pick("**줄임**"), pick("**늘림**")
    return (f"- **판정 집계(유튜브 예측 신호 행만):** 오차를 줄인 경우 {len(down)}건{(' — ' + ', '.join(down)) if down else ''}; "
            f"늘린 경우 {len(up)}건{(' — ' + ', '.join(up)) if up else ''}; 나머지는 차이 없음, CI 없음, 계산 불가.")  # fmt: skip


def _load(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def build_section(out: Path) -> str:
    b = _load(out / "10b_youtube_forecast" / "result.json")
    c = _load(out / "10c_youtube_transcript" / "result.json")
    d = _load(out / "10d_youtube_transcript_m10" / "result.json")
    lines = [
        START,
        "## 추가 분석 (사후·탐색적): 유튜브 예측 신호",
        "",
        "- **성격:** 기획안의 유튜브 변수(댓글 논조) 대신, 연구 v2 §17에서 AI가 붙인 유튜버 예측 라벨을 월 여론 변수로 바꿔 10단계 유튜브 보조 분석과 같은 자리에 넣었습니다. 방법은 결과 전에 `docs/proposal-run-plan.md` 보충 1에 고정했습니다. 라벨은 모두 AI 라벨입니다(사람 라벨 아님).",
        "- **변수(서울 공통, 월):** 그달 게시된 상승·하락 예측 중 하락 비율, log(1+예측 수), 예측 5건 이상 여부. 설계는 h = 6·12개월, 원점 2020-01부터, 시험 2023-07부터입니다.",
        "- **비교:** 같은 모델에서 +뉴스 대비 +뉴스+유튜브 신호의 절대오차 차이(%p, 음수면 유튜브를 넣은 쪽이 나음), 이동 블록 부트스트랩 95% CI입니다. 상한 < 0이면 줄임, 하한 > 0이면 늘림으로 읽고, 두 기간 × 세 모델을 모두 적습니다.",
        "",
        "| 신호 | h | 모델 | 오차 차이(%p) | 95% CI | 판정 |",
        "|---|---:|---|---:|---|---|",
    ]
    if b:
        lines += _rows("제목 라벨(10b)", b["horizons"], "forecast_signal")
        lines += _rows("(참고) 댓글 논조", b["horizons"], "comment_tone")
    for res, tag in ((c, "10c"), (d, "10d")):
        for v in (res or {}).get("variants", []):
            label = {"T1_transcript_only": "자막만", "T2_title_corrected": "제목+자막 보정"}[
                v["name"]
            ]
            count = f", {v['videos']}편" if v["name"] == "T1_transcript_only" else ""
            lines += _rows(f"{label}({tag}{count})", v["horizons"], "forecast_signal")
    lines += [""]
    if b:
        s = b["signal"]
        lines.append(
            f"- **제목 신호 범위:** 2020년 이후 {s['months_from_2020']}개월 중 {s['months_available']}개월 사용 가능, 평균 하락 비율 {num(s['mean_down_share'])}."
        )
    for res, tag in ((c, "10c"), (d, "10d")):
        for v in (res or {}).get("variants", []):
            if v["name"] == "T1_transcript_only":
                s = v["signal"]
                lines.append(
                    f"- **자막만 신호({tag}):** 자막 판정 {v['videos']}편, 2020년 이후 예측이 있는 {s['months_with_forecasts_from_2020']}개월 중 5건 이상 {s['months_available']}개월, 평균 하락 비율 {num(s['mean_down_share'])}."
                )
    if c or d:
        lines += [
            "- **자막 검증(연구 v2 §17.11):** 무작위 400편에서 제목 판단과 자막 판단의 방향이 92% 같았고, 제목상 예측의 16%는 자막상 예측이 아니었습니다. 제목·자막이 모두 있는 414편에서 분기별 하락 비율 상관은 0.95입니다.",
            "- **10d 주의:** 추가 자막(§17.14)은 달마다 고르게 뽑았으므로 자막만 신호의 예측 수 변수는 실제 게시량이 아니라 표본 수를 반영합니다.",
        ]
    else:
        lines.append(
            "- **자막 변형 철회:** 자막 라벨로 만든 변형(10c·10d)은 자막 수집이 YouTube 약관 밖이어서 2026-12-12에 자료와 결과를 지우고 철회했습니다(계획 보충 4)."
        )
    lines += [
        "- **12개월 기간:** 시험 구간이 짧아 유효 비중첩 블록이 2개뿐이라 CI를 계산하지 않았습니다.",
        _tally(lines),
        END,
    ]
    return "\n".join(lines) + "\n"


def insert(report_text: str, section: str) -> str:
    if START in report_text and END in report_text:
        head, rest = report_text.split(START, 1)
        tail = rest.split(END, 1)[1].lstrip("\n")
        return head + section + "\n" + tail
    if ANCHOR not in report_text:
        return report_text.rstrip("\n") + "\n\n" + section
    head, tail = report_text.split(ANCHOR, 1)
    return head + section + "\n" + ANCHOR + tail


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="python -m housing_workbench.proposal_run.extras")
    parser.add_argument("--out", type=Path, default=Path("artifacts/proposal-run-v1"))
    args = parser.parse_args(argv)
    path = args.out / "report.md"
    path.write_text(
        insert(path.read_text(encoding="utf-8"), build_section(args.out)), encoding="utf-8"
    )
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
