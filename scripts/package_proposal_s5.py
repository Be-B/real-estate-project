"""Study v2 §16: run the proposal §5 leftovers and package aggregates into research.json.

Writes the full result (aggregates only) to data/processed/proposal-s5/proposal_s5.json,
adds key ``proposal_s5`` to public_artifacts/current/research.json (other keys untouched)
and draws the two slide figures into artifacts/study-v2-figures/.
"""

from __future__ import annotations

import json
from pathlib import Path

from housing_workbench.proposal_s5 import compute, compute_extra
from housing_workbench.proposal_s5_figure import draw_boxplots, draw_regime_elbow

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public_artifacts/current"


def main() -> None:
    result = compute(PUBLIC)
    extra, box_frame = compute_extra(ROOT, PUBLIC)
    result.update(extra)
    private = ROOT / "data/processed/proposal-s5"
    private.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, ensure_ascii=False, indent=1, allow_nan=False)
    (private / "proposal_s5.json").write_text(text + "\n", encoding="utf-8")
    research_path = PUBLIC / "research.json"
    research = json.loads(research_path.read_text(encoding="utf-8"))
    research["proposal_s5"] = result
    research_path.write_text(json.dumps(research, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")  # fmt: skip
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
