"""One command for the integrated run (docs/proposal-run-plan.md 보충 8, post hoc, exploratory).

    uv run --extra analysis python -m housing_workbench.integrated --out artifacts/integrated-v1

Step 1 runs the frozen pipeline (00-12, 10b, 10e, 12b, report insert) unchanged and checks it against
the published results; steps 13-18, the 12b extension and 19 re-implement the key methods of the buy-loss pattern analysis and
the direction and event-study analysis on the proposal re-run analysis's raw data. Each step writes result.json and aggregate CSVs under ``<out>/<step>/``. New steps never
overwrite: the command stops if a requested step already has a result.
"""

from __future__ import annotations

import argparse
import json
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_workbench.diagnostics import _json_safe
from housing_workbench.history import build_history_panel
from housing_workbench.integrated import (
    b_groups,
    c_direction,
    c_events,
    c_oos,
    compare,
    frozen,
    prices,
    readme,
    rule_ext,
    trades,
)
from housing_workbench.proposal_run.__main__ import _runtime

STEPS = {
    "13_trades": "거래 단위 자료",
    "14_prices": "가격 두 가지(구 중위가, 같은 단지·면적 짝)",
    "15_b_groups": "매수 손해 패턴 분석의 집단 비교(H1·H2, 월 단위)",
    "16_c_events": "방향·사건연구 분석의 시차 사건연구",
    "17_c_direction": "방향 분류(방향·사건연구 분석 방식) — 변수 시점 가정 때문에 생긴 값, 예측력의 근거 아님",
    "17b_c_direction_lagged": "방향 분류 정정판(변수를 공표 지연만큼 늦춤, 보충 8 정정)",
    "18_c_oos": "뉴스 표본 밖 점검(방향·사건연구 분석 방식)",
    "12b_ext_2011": "매수 규칙 비교, 매수월 2011-07부터(12b 확장)",
    "19_compare": "나란히 보기",
}
FROZEN = "frozen"


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(_json_safe(value), ensure_ascii=False, indent=1, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def write_step(
    out: Path, slug: str, result: dict, files: dict[str, pd.DataFrame], seconds: float
) -> None:
    directory = out / slug
    directory.mkdir(parents=True, exist_ok=True)
    for name, frame in files.items():
        frame.to_csv(directory / name, index=False)
    stage = {"slug": slug, "title": STEPS[slug], "nature": "사후·탐색적(보충 8)"}
    write_json(directory / "result.json", {"stage": stage, **result, "seconds": round(seconds, 1)})


def run(out: Path, steps: list[str]) -> dict:
    started = time.perf_counter()
    info = {"started_at": datetime.now(UTC).isoformat(), "steps": [], "not_done": []}

    def timed(slug, began):
        seconds = time.perf_counter() - began
        info["steps"].append({"step": slug, "seconds": round(seconds, 1)})
        print(f"[{slug}] {seconds:.1f}초", flush=True)
        return seconds

    if FROZEN in steps:
        began = time.perf_counter()
        info["frozen_log"] = frozen.run_frozen(out)
        timed("frozen", began)
        began = time.perf_counter()
        check = frozen.reproduction_check(out)
        mismatches = pd.DataFrame(check["mismatches"])
        write_json(out / "reproduction_check" / "result.json", check)
        mismatches.to_csv(out / "reproduction_check" / "mismatches.csv", index=False)
        print(
            f"[reproduction_check] all_match={check['all_match']} mismatches={check['mismatch_count']}",
            flush=True,
        )
        timed("reproduction_check", began)
    new = [s for s in STEPS if s in steps]
    if not new:
        return info

    began = time.perf_counter()
    from housing_workbench.proposal_run.data import stage_data

    ctx: dict = {"results": {}}
    with tempfile.TemporaryDirectory() as tmp:
        stage_data(
            ctx, Path(tmp)
        )  # frozen panel with the re-run analysis's news tone (stage 01, unchanged)
    timed("load_frozen_panel", began)

    began = time.perf_counter()
    trade_rows, quality = trades.read_trades()
    trades.CACHE.parent.mkdir(parents=True, exist_ok=True)
    trade_rows.to_parquet(trades.CACHE, index=False)
    if "13_trades" in steps:
        write_step(out, "13_trades", {"summary": trades.summary(trade_rows, quality)},
                   {"trades_by_year.csv": trades.by_year(trade_rows)}, timed("13_trades", began))  # fmt: skip

    began = time.perf_counter()
    r14, f14, state = prices.run(trade_rows, ctx["panel"])
    if "14_prices" in steps:
        write_step(out, "14_prices", r14, f14, timed("14_prices", began))

    began = time.perf_counter()
    panel2011, _, _ = build_history_panel(
        trades.HISTORY_DIR, trades.RATES_PATH, start="201101", end="202610"
    )
    check = prices.panel_check(state["price"], prices.trade_counts(trade_rows), panel2011)
    r15, f15 = b_groups.run(panel2011, check)
    if "15_b_groups" in steps:
        write_step(out, "15_b_groups", r15, f15, timed("15_b_groups", began))

    began = time.perf_counter()
    r16, f16 = c_events.run(state["series"], state["origins"], c_events.monthly_tone(ctx["panel"]))
    if "16_c_events" in steps:
        write_step(out, "16_c_events", r16, f16, timed("16_c_events", began))

    extra = {}
    if "17_c_direction" in steps:
        began = time.perf_counter()
        extra["17_c_direction"], f17 = c_direction.run(ctx["panel"])
        write_step(
            out, "17_c_direction", extra["17_c_direction"], f17, timed("17_c_direction", began)
        )
    if "17b_c_direction_lagged" in steps:
        began = time.perf_counter()
        extra["17b_c_direction_lagged"], f17b = c_direction.run(ctx["panel"], lagged=True)
        write_step(out, "17b_c_direction_lagged", extra["17b_c_direction_lagged"], f17b,
                   timed("17b_c_direction_lagged", began))  # fmt: skip
    if "18_c_oos" in steps:
        began = time.perf_counter()
        extra["18_c_oos"], f18 = c_oos.run(state["price"], c_events.monthly_tone(ctx["panel"]))
        write_step(out, "18_c_oos", extra["18_c_oos"], f18, timed("18_c_oos", began))
    if "12b_ext_2011" in steps:
        began = time.perf_counter()
        published = frozen.PUBLISHED / "12b_rule_comparison" / "result.json"
        threshold = (json.loads(published.read_text(encoding="utf-8"))["conventional_threshold"]["median_jeonse_ratio"]
                     if published.exists() else None)  # fmt: skip
        extra["12b_ext_2011"], fx = rule_ext.run(panel2011, threshold)
        write_step(out, "12b_ext_2011", extra["12b_ext_2011"], fx, timed("12b_ext_2011", began))
    if "19_compare" in steps:
        began = time.perf_counter()
        r19, table, text = compare.build(r15, r16, extra)
        write_step(out, "19_compare", r19, {"compare.csv": table}, timed("19_compare", began))
        (out / "19_compare" / "compare.md").write_text(text, encoding="utf-8")

    info["not_done"] = [
        {"step": s, "reason": "이 실행에서 요청하지 않은 단계입니다(--steps)."}
        for s in STEPS
        if s not in steps
    ]
    info["seconds"] = round(time.perf_counter() - started, 1)
    return info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m housing_workbench.integrated", description=__doc__
    )
    parser.add_argument(
        "--out", type=Path, required=True, help="산출 폴더 (예: artifacts/integrated-v1)"
    )
    parser.add_argument("--steps", nargs="+", choices=[FROZEN, *STEPS], default=[FROZEN, *STEPS],
                        help="실행할 단계(기본: 전부)")  # fmt: skip
    args = parser.parse_args(argv)
    if args.out.resolve() == frozen.PUBLISHED.resolve():
        parser.error("발표된 proposal-run-v1 폴더에는 쓰지 않습니다.")
    existing = [s for s in STEPS if s in args.steps and (args.out / s / "result.json").exists()]
    if existing:
        parser.error(f"이미 결과가 있는 단계: {', '.join(existing)}. 덮어쓰지 않습니다.")
    if (
        FROZEN in args.steps
        and args.out.exists()
        and any(args.out.iterdir())
        and not (args.out / "run.json").exists()
    ):
        parser.error(
            f"{args.out}에 고정 단계 결과(run.json) 없이 다른 파일이 있습니다. 새 경로를 쓰세요."
        )
    info = run(args.out, args.steps)
    info["finished_at"] = datetime.now(UTC).isoformat()
    info["runtime"] = _runtime()
    info["command"] = "uv run --extra analysis python -m housing_workbench.integrated --out " + str(
        args.out
    )
    write_json(args.out / "integrated_run.json", info)
    (args.out / "README.md").write_text(readme.build(args.out, info), encoding="utf-8")
    print(f"완료: {args.out} ({info.get('seconds')}초)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
