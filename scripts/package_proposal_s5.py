"""Study v2 §16: run the proposal §5 leftovers and package aggregates into study_v2.json.

Writes the full result (aggregates only) to data/processed/proposal-s5/proposal_s5.json,
adds key ``proposal_s5`` to public_artifacts/current/study_v2.json (other keys untouched;
research.json is checksummed by the bundle manifest, so it is left as is)
and draws the two slide figures into artifacts/study-v2-figures/.
"""

from __future__ import annotations

import json
from pathlib import Path

from housing_workbench.proposal_s5 import compute, compute_extra
from housing_workbench.proposal_s5_figure import draw_boxplots, draw_regime_elbow

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public_artifacts/current"


def _round(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {k: _round(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_round(v) for v in value]
    return value


def public_view(result: dict) -> dict:
    """Aggregates only; KPI cells keep the primary model and the conventional rule
    (all 14 model-group rows per cell stay in the private full file)."""
    view = json.loads(json.dumps(result))
    for cell in view["b4_kpi_sensitivity"]["cells"]:
        for scope in cell["scopes"].values():
            scope.pop("models", None)
    return _round(view)


def main() -> None:
    result = compute(PUBLIC)
    extra, box_frame = compute_extra(ROOT, PUBLIC)
    result.update(extra)
    private = ROOT / "data/processed/proposal-s5"
    private.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, ensure_ascii=False, indent=1, allow_nan=False)
    (private / "proposal_s5.json").write_text(text + "\n", encoding="utf-8")
    study_path = PUBLIC / "study_v2.json"
    study = json.loads(study_path.read_text(encoding="utf-8"))
    study["proposal_s5"] = public_view(result)
    study_path.write_text(json.dumps(study, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")  # fmt: skip
    figures = ROOT / "artifacts/study-v2-figures"
    figures.mkdir(parents=True, exist_ok=True)
    draw_regime_elbow(result, figures / "proposal_s5_regime_elbow.png")
    draw_boxplots(box_frame, figures / "proposal_s5_boxplots.png")
    print(json.dumps({
        "regime_months": result["rate_regime_month_counts"],
        "existing_check": result["existing_segment_check"],
        "elbow": {k: result["district_elbow"][k] for k in ("status", "elbow_k", "selected_k", "elbow_agrees")},
        "rq1": {k: result["b1_rq1_assumptions"][k] for k in ("reproduced", "max_abs_diff")},
        "b0r": [{k: r[k] for k in ("run_id", "reproduced", "b0_reproduction_max_abs_diff")} for r in result["b3_rate_regime_interaction"]["runs"]],
        "kpi": {k: result["b4_kpi_sensitivity"][k] for k in ("base_cell_reproduced", "no_discrimination_holds_everywhere")},
    }, ensure_ascii=False, indent=1))  # fmt: skip


if __name__ == "__main__":
    main()
