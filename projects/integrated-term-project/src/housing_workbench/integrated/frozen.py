"""Step 1 of the integrated run: the frozen proposal pipeline, called unchanged, and a check.

Runs ``python -m housing_workbench.proposal_run`` (stages 00-12) and the extra commands 10b, 10e,
12b and the report insert through their ``main(argv)`` into the new output folder. Each extra command
rebuilds its data and refuses to overwrite an existing result, so a step whose result already exists
is skipped (never overwritten). 10e's built-in check reads the published 10_rq2 result; it only
reads it. The reproduction check compares, against ``artifacts/proposal-run-v1``, the 16 files
``<slug>/result.json`` for stages 00-12, 10b, 10e and 12b, plus ``v1_comparison.json`` and the
``inputs`` block of ``run.json`` (input file fingerprints): numbers at tolerance 5e-4, other values
exactly, timing and environment keys ignored. ``report.md`` and figures are not compared. It also
checks the 12b ``EXPECTED`` constants and 10e's own check. Mismatches are reported, never adjusted.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from housing_workbench.proposal_run import config as frozen
from housing_workbench.proposal_run import expanding, extras, rule_comparison, youtube_signal
from housing_workbench.proposal_run.__main__ import main as proposal_main

PUBLISHED = frozen.ROOT / "artifacts/proposal-run-v1"
TOL = 5e-4
EXTRA_STEPS = (
    ("10b_youtube_forecast", youtube_signal.main),
    ("10e_expanding", expanding.main),
    ("12b_rule_comparison", rule_comparison.main),
)
COMPARED = [slug for slug, *_ in frozen.STAGES] + [slug for slug, _ in EXTRA_STEPS]
# Timing and environment fields are not results.
IGNORED_KEYS = {"seconds", "runtime_seconds", "started_at", "finished_at", "runtime"}


def run_frozen(out: Path) -> list[dict]:
    """Run whatever part of the frozen pipeline is not yet in ``out``; returns a log."""
    log = []
    steps = [("00-12", lambda: proposal_main(["--out", str(out)]), out / "run.json")]
    steps += [(slug, (lambda m=main, s=slug: m(["--out", str(out / s)])), out / slug / "result.json")
              for slug, main in EXTRA_STEPS]  # fmt: skip
    steps.append(("report_extras", lambda: extras.main(["--out", str(out)]), None))
    for name, call, done in steps:
        if done is not None and done.exists():
            log.append({"step": name, "status": "skipped_existing"})
            continue
        print(f"[frozen {name}] ...", flush=True)
        began = time.perf_counter()
        try:
            code = call()
            status = "ok" if code in (0, None) else f"exit {code}"
        except SystemExit as stop:  # 10e/12b stop on their own reproduction check
            status = f"stopped: {stop.code}"
        log.append(
            {"step": name, "status": status, "seconds": round(time.perf_counter() - began, 1)}
        )
        print(f"[frozen {name}] {status}", flush=True)
    return log


def compare_values(published, rerun, path: str = "") -> tuple[int, list[dict]]:
    """Recursively compare two JSON trees; numbers within ``TOL``, everything else exactly."""
    if isinstance(published, dict) and isinstance(rerun, dict):
        count, bad = 0, []
        for key in sorted(set(published) | set(rerun)):
            if key in IGNORED_KEYS:
                continue
            if key not in published or key not in rerun:
                bad.append({"path": f"{path}/{key}", "published": key in published, "rerun": key in rerun,
                            "kind": "missing_key"})  # fmt: skip
                continue
            c, b = compare_values(published[key], rerun[key], f"{path}/{key}")
            count, bad = count + c, bad + b
        return count, bad
    if isinstance(published, list) and isinstance(rerun, list):
        if len(published) != len(rerun):
            return 1, [
                {"path": path, "published": len(published), "rerun": len(rerun), "kind": "length"}
            ]
        count, bad = 0, []
        for i, (a, b) in enumerate(zip(published, rerun, strict=True)):
            c, m = compare_values(a, b, f"{path}[{i}]")
            count, bad = count + c, bad + m
        return count, bad
    numeric = (int, float)
    if (isinstance(published, numeric) and isinstance(rerun, numeric)
            and not isinstance(published, bool) and not isinstance(rerun, bool)):  # fmt: skip
        if abs(published - rerun) <= TOL:
            return 1, []
        return 1, [{"path": path, "published": published, "rerun": rerun, "kind": "number"}]
    if published == rerun:
        return 1, []
    return 1, [{"path": path, "published": published, "rerun": rerun, "kind": "value"}]


def reproduction_check(out: Path, published: Path = PUBLISHED) -> dict:
    files = [f"{slug}/result.json" for slug in COMPARED] + ["v1_comparison.json", "run.json"]
    per_file, mismatches = [], []
    for name in files:
        mine, ref = out / name, published / name
        if not mine.exists() or not ref.exists():
            per_file.append(
                {
                    "file": name,
                    "status": "missing",
                    "rerun": mine.exists(),
                    "published": ref.exists(),
                }
            )
            continue
        a = json.loads(ref.read_text(encoding="utf-8"))
        b = json.loads(mine.read_text(encoding="utf-8"))
        if name == "run.json":  # only the input fingerprints are results
            a, b = a.get("inputs", {}), b.get("inputs", {})
        count, bad = compare_values(a, b)
        per_file.append({"file": name, "status": "match" if not bad else "mismatch", "values": count,
                         "mismatches": len(bad)})  # fmt: skip
        mismatches += [{"file": name, **m} for m in bad]
    expected = {}
    rule = out / "12b_rule_comparison/result.json"
    if rule.exists():
        checks = json.loads(rule.read_text(encoding="utf-8"))["reproduction_checks"]
        got = {"mae_pp": checks["holdout_xgboost_b1_mae_pp"], "rows": checks["rows"],
               "model_buys": checks["model_buys_s2"], "conventional_buys": checks["conventional_buys"],
               "actual_buy": checks["actual_buy_share_s2"]}  # fmt: skip
        expected = {k: {"expected": v, "rerun": got[k], "match": abs(got[k] - v) < TOL}
                    for k, v in rule_comparison.EXPECTED.items()}  # fmt: skip
    expanding_check = out / "10e_expanding/result.json"
    if expanding_check.exists():
        rc = json.loads(expanding_check.read_text(encoding="utf-8"))["reproduction_checks"]
        expected["10e_internal_check_passed"] = rc.get("passed")
    return {
        "tolerance": TOL,
        "published": str(published.relative_to(frozen.ROOT)),
        "ignored_keys": sorted(IGNORED_KEYS),
        "files": per_file,
        "all_match": all(f["status"] == "match" for f in per_file)
        and all(v["match"] for k, v in expected.items() if isinstance(v, dict)),
        "rule_comparison_expected": expected,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "note": "어긋난 값은 고치지 않고 그대로 보고합니다. 10e의 내장 재현 검사는 발표된 10_rq2 결과(proposal-run-v1)와 비교합니다(읽기만 함).",
    }
