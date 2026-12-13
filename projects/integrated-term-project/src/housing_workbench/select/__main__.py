"""Supplement 9 command (post hoc, exploratory).

    uv run --extra analysis python -m housing_workbench.select --out artifacts/select-v1 \\
        --b-dir <loss-pattern analysis folder> --m-dir <direction and event-study analysis folder>

Each step writes result.json plus CSVs under ``<out>/<step>/`` and refuses to overwrite.
"""

from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path

from housing_workbench.select import b_own, clusters, rules_lagged, selected
from housing_workbench.select.common import PUBLISHED, ROOT, refuse_existing, write_step

STEPS = ("12c_rules_lagged", "b_own_data", "cluster_match", "selected")
B_NUMBERS = Path(
    "/private/tmp/claude-501/-Users-mklee-----2026-2-----------term-project/"
    "681d8c7b-ba8b-4438-a4e2-f29d0381bf8d/scratchpad/final/b_rerun/_numbers.json"
)


def frozen_context(with_features: bool) -> dict:
    from housing_workbench.proposal_run.data import stage_data
    from housing_workbench.proposal_run.preparation import stage_features, stage_text

    ctx: dict = {"results": {}}
    with tempfile.TemporaryDirectory() as tmp:
        stage_data(ctx, Path(tmp))
        if with_features:
            stage_features(ctx, Path(tmp))
            stage_text(ctx, Path(tmp))
    return ctx


def run(out: Path, steps: list[str], b_dir: Path, m_dir: Path, numbers_json: Path | None) -> dict:
    log = {}
    ctx = None
    if "12c_rules_lagged" in steps or "cluster_match" in steps:
        began = time.perf_counter()
        ctx = frozen_context("12c_rules_lagged" in steps)
        log["load_frozen_data"] = round(time.perf_counter() - began, 1)
    if "12c_rules_lagged" in steps:
        from housing_workbench.proposal_run.prediction import holdout
        from housing_workbench.proposal_run.rule_comparison import build_frames

        began = time.perf_counter()
        fit = holdout(ctx)
        allf, hold, threshold = build_frames(ctx["panel"], fit)
        scopes = {"holdout_2022-01_2024-10": (hold, True), "all_2014-01_2024-10": (allf, False)}
        result, files = rules_lagged.run(ctx["panel"], scopes, threshold)
        write_step(out, "12c_rules_lagged", result, files)
        log["12c_rules_lagged"] = round(time.perf_counter() - began, 1)
    if "b_own_data" in steps:
        began = time.perf_counter()
        result, files = b_own.run(b_dir, numbers_json)
        write_step(out, "b_own_data", result, files)
        log["b_own_data"] = round(time.perf_counter() - began, 1)
    if "cluster_match" in steps:
        began = time.perf_counter()
        result, files = clusters.run(ctx)
        write_step(out, "cluster_match", result, files)
        log["cluster_match"] = round(time.perf_counter() - began, 1)
    if "selected" in steps:
        began = time.perf_counter()
        result, table, text = selected.build({"repo": ROOT, "b": b_dir, "m": m_dir, "select": out})
        write_step(out, "selected", result, {"selected.csv": table})
        (out / "selected" / "selected.md").write_text(text, encoding="utf-8")
        log["selected"] = round(time.perf_counter() - began, 1)
    return log


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.select", description=__doc__)
    parser.add_argument(
        "--out", type=Path, required=True, help="산출 폴더 (예: artifacts/select-v1)"
    )
    parser.add_argument(
        "--steps", nargs="+", choices=STEPS, default=list(STEPS), help="실행할 단계(기본: 전부)"
    )
    parser.add_argument(
        "--b-dir", type=Path, required=True, help="매수 손해 패턴 분석 폴더(읽기만 함)"
    )
    parser.add_argument(
        "--m-dir", type=Path, required=True, help="방향·사건연구 분석 폴더(읽기만 함)"
    )
    parser.add_argument("--b-numbers", type=Path, default=B_NUMBERS,
                        help="02 노트북 실행본의 _numbers.json(있으면 H2 행 단위 값 대조에만 씀)")  # fmt: skip
    args = parser.parse_args(argv)
    if args.out.resolve() == PUBLISHED.resolve():
        parser.error("발표된 proposal-run-v1 폴더에는 쓰지 않습니다.")
    for step in args.steps:
        refuse_existing(args.out, step)
    began = time.perf_counter()
    log = run(args.out, args.steps, args.b_dir, args.m_dir, args.b_numbers)
    log["total_seconds"] = round(time.perf_counter() - began, 1)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"run_{'_'.join(args.steps)}.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(log, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
