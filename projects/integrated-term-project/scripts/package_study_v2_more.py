"""Package study v2 §12 (RQ5–RQ8, human label kit) into public_artifacts/current/study_v2.json.

uv run --all-extras python scripts/package_study_v2_more.py

Writes only the ``more`` key of study_v2.json (other keys are left as they are).
Derived statistics only: MAE, hit rates, differences, CIs, p-values, turning-point months,
model forecasts of % changes (RQ8), label-kit counts and agreement scores. No KB index
values, titles or article keys.
"""

import json
from pathlib import Path

from package_study_v2 import OUTPUT, _round
from package_study_v2_classic import TEST_KEYS

OUT = Path("data/processed/study-v2")
ITEMS = OUT / "more_items_results.json"
DIRECTION = OUT / "more_direction_results.json"
COMBINE = OUT / "more_combine_results.json"
PROSPECTIVE = Path("public_artifacts/current/study_v2_prospective_2026-11.json")
PROSPECTIVE_SCORES = OUT / "more_prospective_scores.json"
KIT = Path("data/processed/label-kit-v2/kit_summary.json")
LABEL_SCORES = OUT / "more_label_scores.json"
DIRECTION_KEYS = (
    "b", "a", "scope", "months_total", "months_in_scope", "rows_in_scope", "hit_rate_b",
    "hit_rate_a", "always_up_hit_rate", "diff_loss_b_minus_a", "ci_95", "bootstrap_status",
    "dm_on", "dm_one_sided_p", "holm_p", "reject_5pct_holm", "mcnemar_reference",
)  # fmt: skip


def _read(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def _tests(tests: dict, extra=("item", "family")) -> dict:
    return {n: {k: r.get(k) for k in (*TEST_KEYS, *extra) if k in r} for n, r in tests.items()}


def _items() -> dict | None:
    data = _read(ITEMS)
    if data is None:
        return None
    return {
        "protocol": data["protocol"],
        "label": data["label"],
        "horizon": data["horizon"],
        "items": data["items"],
        "windows_spec": data["windows_spec"],
        "reproduction": data["reproduction"],
        "windows": {
            w: {"mae": b["mae"], "tests": _tests(b["tests"])} for w, b in data["windows"].items()
        },
        "verdict": data["verdict"],
    }


def _direction() -> dict | None:
    data = _read(DIRECTION)
    if data is None:
        return None
    windows = {}
    for window, block in data["windows"].items():
        tests = {}
        for name, row in block["tests"].items():
            tests[name] = {k: row.get(k) for k in DIRECTION_KEYS}
            tests[name]["dm_statistic"] = row["dm"].get("statistic")
            tests[name]["dm_status"] = row["dm"].get("status")
        windows[window] = {
            "origins": block["origins"],
            "turning_window_origins": block["turning_window_origins"],
            "hit_rates_all": block["hit_rates_all"],
            "hit_rates_turning": block["hit_rates_turning"],
            "holm_role": block["holm_role"],
            "tests": tests,
        }
    keys = ("protocol", "label", "horizon", "hit_rule", "turning_rule", "test", "turning_points")
    return {**{k: data[k] for k in keys}, "ma_defined": data["ma_defined"], "windows": windows}


def _combine() -> dict | None:
    data = _read(COMBINE)
    if data is None:
        return None
    return {
        "protocol": data["protocol"],
        "label": data["label"],
        "combinations": data["combinations"],
        "weights": data["weights"],
        "windows": {
            w: {"mae": b["mae"], "tests": _tests(b["tests"], ("family",))}
            for w, b in data["windows"].items()
        },
    }


def _prospective() -> dict | None:
    meta = _read(PROSPECTIVE)
    if meta is None:
        return None
    keys = (
        "protocol", "label", "origin_month", "targets", "prospective_rule", "kb_refresh",
        "assumptions", "models", "seoul_mean_forecast_pct", "units", "csv", "csv_sha256",
        "ridge_fits", "arima_orders",
    )  # fmt: skip
    out = {k: meta.get(k) for k in keys}
    scores = _read(PROSPECTIVE_SCORES)
    out["scores"] = (
        None if scores is None else {k: scores[k] for k in ("scored", "pending", "created_at")}
    )
    return out


def _labels() -> dict | None:
    kit = _read(KIT)
    if kit is None:
        return None
    keys = (
        "protocol", "holdout_months", "holdout_unique_titles", "population_by_predicted_class",
        "sample_by_predicted_class", "seed", "llm_used",
    )  # fmt: skip
    scores = _read(LABEL_SCORES)
    return {
        "kit": {k: kit.get(k) for k in keys},
        "scores": scores,
        "status": "사람 라벨 대기 중" if scores is None else "채점함",
    }


def more() -> dict | None:
    blocks = {
        "items": _items(),
        "direction": _direction(),
        "combine": _combine(),
        "prospective": _prospective(),
        "labels": _labels(),
    }
    return None if all(v is None for v in blocks.values()) else blocks


def main() -> None:
    payload = json.loads(OUTPUT.read_text())
    payload["more"] = more()
    OUTPUT.write_text(json.dumps(_round(payload), ensure_ascii=False, indent=2) + "\n")
    print(f"wrote more into {OUTPUT}")


if __name__ == "__main__":
    main()
