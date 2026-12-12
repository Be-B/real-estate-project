"""명령 하나로 00–12단계를 순서대로 실행하고 report.md·v1_comparison.json을 쓴다."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from housing_workbench.diagnostics import _json_safe
from housing_workbench.proposal_run import config, report
from housing_workbench.proposal_run.data import stage_data, stage_problem
from housing_workbench.proposal_run.decision_stage import stage_decision, stage_rq3_segments
from housing_workbench.proposal_run.inference import stage_clusters, stage_rq1
from housing_workbench.proposal_run.prediction import stage_linear, stage_rq2, stage_trees
from housing_workbench.proposal_run.preparation import stage_eda, stage_features, stage_text
from housing_workbench.proposal_run.quality import stage_quality

STAGE_FUNCTIONS: dict[str, Callable[[dict, Path], dict]] = {
    "00_problem": stage_problem,
    "01_data": stage_data,
    "02_quality": stage_quality,
    "03_eda": stage_eda,
    "04_features": stage_features,
    "05_text": stage_text,
    "06_rq1": stage_rq1,
    "07_clusters": stage_clusters,
    "08_linear": stage_linear,
    "09_trees": stage_trees,
    "10_rq2": stage_rq2,
    "11_rq3_segments": stage_rq3_segments,
    "12_decision": stage_decision,
}


def write_json(path: Path, value) -> None:
    path.write_text(
        json.dumps(_json_safe(value), ensure_ascii=False, indent=1, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _runtime() -> dict:
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=config.ROOT, capture_output=True, text=True
    )
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=config.ROOT, capture_output=True, text=True
    )
    packages = {}
    for name in ("pandas", "numpy", "scikit-learn", "xgboost", "scipy", "statsmodels", "shap",
                 "kiwipiepy", "matplotlib"):  # fmt: skip
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = "not installed"
    return {
        "git_revision": revision.stdout.strip() or None,
        "git_dirty": bool(status.stdout) if status.returncode == 0 else None,
        "python": platform.python_version(),
        "packages": packages,
    }


def _inputs() -> dict:
    news = sorted(config.NEWS_DIR.glob("NewsResult_*.json"))
    return {
        "history_summary_sha256": _sha256(config.HISTORY_DIR / "summary.json"),
        "rates_sha256": _sha256(config.RATES_PATH),
        "news_sidecars": len(news),
        "news_sidecars_sha256": hashlib.sha256(
            b"".join(_sha256(p).encode() for p in news)
        ).hexdigest(),
        "youtube_index_sha256": _sha256(config.YOUTUBE_DIR / "monthly_index.csv"),
        "policy_events_sha256": _sha256(config.POLICY_PATH),
    }


def run(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    run_info = {"started_at": datetime.now(UTC).isoformat(), "seed": config.SEED, "stages": []}
    ctx: dict = {"results": {}}
    for slug, act, title, section in config.STAGES:
        directory = out / slug
        directory.mkdir(exist_ok=True)
        print(f"[{slug}] {title} ...", flush=True)
        began = time.perf_counter()
        result = STAGE_FUNCTIONS[slug](ctx, directory)
        seconds = time.perf_counter() - began
        result = _json_safe(
            {"stage": {"slug": slug, "act": act, "title": title, "proposal": section}, **result}
        )
        write_json(directory / "result.json", result)
        ctx["results"][slug] = result
        run_info["stages"].append({"slug": slug, "seconds": round(seconds, 1)})
        print(f"[{slug}] {seconds:.1f}초", flush=True)
    run_info["seconds"] = round(time.perf_counter() - started, 1)
    run_info["finished_at"] = datetime.now(UTC).isoformat()
    run_info["runtime"] = _runtime()
    run_info["inputs"] = _inputs()
    comparison = report.build_comparison(ctx["results"])
    write_json(out / "v1_comparison.json", comparison)
    text = report.build_report(ctx["results"], comparison, run_info)
    (out / "report.md").write_text(text, encoding="utf-8")
    run_info["report_missing_sections"] = text.count(report.MISSING)
    write_json(out / "run.json", run_info)
    return run_info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, required=True, help="산출 폴더 (예: artifacts/proposal-run-v1)"
    )
    parser.add_argument("--overwrite", action="store_true", help="이미 있는 산출 폴더에 덮어씀")
    parser.add_argument(
        "--public",
        type=Path,
        help="집계만 담긴 산출물(result.json, 그림, report.md, v1_comparison.json)을 복사할 폴더",
    )
    args = parser.parse_args(argv)
    if args.out.exists() and any(args.out.iterdir()) and not args.overwrite:
        parser.error(f"{args.out}가 이미 있습니다. 새 경로를 쓰거나 --overwrite를 주세요.")
    info = run(args.out)
    if args.public:
        shutil.copytree(args.out, args.public, dirs_exist_ok=args.overwrite)
    print(f"완료: {args.out} ({info['seconds']}초, 누락 절 {info['report_missing_sections']}개)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
