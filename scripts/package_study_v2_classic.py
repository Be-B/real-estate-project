"""Package study v2 §11 (ARIMA/Prophet baselines, DBSCAN) into public_artifacts/current/study_v2.json.

uv run --all-extras python scripts/package_study_v2_classic.py

Writes only the ``classic`` key of study_v2.json (other keys are left as they are).
Derived statistics only: MAE/RMSE/hit rates, differences, CIs, p-values, ARIMA order
counts, DBSCAN cluster labels of districts. No KB index values or forecasts.
"""

import json
from pathlib import Path

from package_study_v2 import OUTPUT, _round

SOURCE = Path("data/processed/study-v2/classic_results.json")
DBSCAN = Path("data/processed/study-v2/classic_dbscan.json")
NAMES = {
    "H4a": "H4a S+ − ARIMA (h=3, 홀름)",
    "H4b": "H4b S+ − Prophet (h=3, 홀름)",
    "H4c_h1": "H4c G0 − ARIMA (h=1, 보조)",
    "H4c_h3": "H4c G0 − ARIMA (h=3, 보조)",
    "H4a_wide": "민감도: 넓힌 α S+ − ARIMA (h=3)",
    "H4b_wide": "민감도: 넓힌 α S+ − Prophet (h=3)",
}
TEST_KEYS = (
    "horizon", "b", "a", "paired_rows", "months", "mae_a", "mae_b", "diff_b_minus_a", "ci_95",
    "bootstrap_status", "p_value", "dm_one_sided_p", "holm_p", "reject_5pct_holm", "subperiods",
)  # fmt: skip


def _test(name: str, row: dict) -> dict:
    return {"name": NAMES.get(name, name), **{k: row.get(k) for k in TEST_KEYS}}


def _window(block: dict) -> dict:
    return {
        "mae": block["mae"],
        "tests": {n: _test(n, r) for n, r in block["tests"].items()},
        "sensitivity": {n: _test(n, r) for n, r in block.get("sensitivity", {}).items()},
    }


def _dbscan() -> dict | None:
    if not DBSCAN.exists():
        return None
    data = json.loads(DBSCAN.read_text())
    keys = (
        "features", "training_end", "districts", "min_samples", "eps_rule", "eps", "knee_rank",
        "clusters", "cluster_sizes", "noise", "usable", "verdict", "kmeans_k",
        "ari_vs_kmeans_all", "ari_vs_kmeans_non_noise", "pca_explained_variance_ratio",
    )  # fmt: skip
    out = {k: data.get(k) for k in keys}
    out["k_distance_curve"] = data["k_distance_curve"]
    out["assignments"] = [
        {k: a[k] for k in ("gu_code", "gu", "dbscan_label", "kmeans_type", "pc1", "pc2")}
        for a in data["assignments"]
    ]
    rerun = data.get("rq3_rerun")
    out["rq3_rerun"] = (
        None
        if rerun is None
        else {
            "noise_excluded": rerun["noise_excluded"],
            "runs": [
                {
                    "measure": r["measure"],
                    "role": r["role"],
                    "horizon_months": r["horizon_months"],
                    "sample": r["sample"],
                    "news_tone_slopes": r["news_tone_slopes"],
                    "joint_wald": r["joint_wald"],
                }
                for r in rerun["runs"]
            ],
        }
    )
    return out


def classic() -> dict | None:
    if not SOURCE.exists():
        return None
    data = json.loads(SOURCE.read_text())
    full = data.get("sensitivity_full_history") or {}
    return {
        "protocol": data["protocol"],
        "label": data["label"],
        "series": data["series"],
        "windows": data["windows"],
        "orders": data["orders"],
        "block_seed": data["block_seed"],
        "prophet_status": data["prophet_status"],
        "c2_reproduced": data["c2_reproduced"],
        "arima": data["arima"],
        "results": {w: _window(b) for w, b in data["results"].items()},
        "sensitivity_full_history": {w: _window(b) for w, b in full.items()} or None,
        "arima_full_history": data.get("arima_full_history"),
        "dbscan": _dbscan(),
        "deviations": data["deviations"],
    }


def main() -> None:
    payload = json.loads(OUTPUT.read_text())
    payload["classic"] = classic()
    OUTPUT.write_text(json.dumps(_round(payload), ensure_ascii=False, indent=2) + "\n")
    print(f"wrote classic into {OUTPUT}")


if __name__ == "__main__":
    main()
