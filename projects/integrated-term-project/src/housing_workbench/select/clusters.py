"""cluster_match: label-matched comparison of the two cluster assignments behind stage 11 (보충 9 item 3).

Stage 11 compared this run's district types (fit ending 2019-11, stage 07) with the earlier RQ3
types (fit ending 2021-12) by raw label number ("districts_differing"); label numbers are arbitrary,
so that count is not meaningful. The 2021-12 assignment is not stored per district in any output,
so both assignments are regenerated with the unchanged frozen functions and checked against what
was stored (stage 07 members, plan_tests type sizes, stage 11's ARI and raw-label list). Labels are
then matched with the Hungarian method on the contingency table. The old output is not modified.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from housing_workbench.clustering import cluster_districts
from housing_workbench.districts import DISTRICTS
from housing_workbench.plan_tests import CLUSTER_TRAINING_END
from housing_workbench.proposal_run import config as frozen
from housing_workbench.proposal_run.modeling import get_clusters
from housing_workbench.select.common import PUBLISHED, ROOT


def matched_difference(a: dict[str, int], b: dict[str, int]) -> dict:
    """Contingency table, Hungarian label matching (max agreement), differing count, ARI."""
    from scipy.optimize import linear_sum_assignment
    from sklearn.metrics import adjusted_rand_score

    keys = sorted(set(a) & set(b))
    x, y = [a[k] for k in keys], [b[k] for k in keys]
    table = pd.crosstab(pd.Series(x, name="fit_2019_11"), pd.Series(y, name="fit_2021_12"))
    rows, cols = linear_sum_assignment(-table.to_numpy())
    mapping = {int(table.columns[c]): int(table.index[r]) for r, c in zip(rows, cols, strict=True)}
    matched = int(table.to_numpy()[rows, cols].sum())
    differing = sorted(k for k in keys if mapping.get(b[k]) != a[k])
    return {
        "districts": len(keys),
        "contingency": table,
        "mapping_2021_12_to_2019_11": mapping,
        "districts_same_after_matching": matched,
        "districts_differing_after_matching": len(keys) - matched,
        "differing_after_matching": differing,
        "raw_label_differing": sorted(k for k in keys if a[k] != b[k]),
        "adjusted_rand_index": float(adjusted_rand_score(x, y)),
    }


def stored_checks(
    fit19: dict[str, int], fit21: dict[str, int], published=PUBLISHED, root=ROOT
) -> dict:
    s07 = json.loads((published / "07_clusters/result.json").read_text(encoding="utf-8"))
    s11 = json.loads((published / "11_rq3_segments/result.json").read_text(encoding="utf-8"))[
        "rq3_v1_cluster_check"
    ]
    plan = json.loads(
        (root / "public_artifacts/current/plan_tests.json").read_text(encoding="utf-8")
    )["rq3"]["clustering"]
    names = {DISTRICTS[k]: v for k, v in fit19.items()}
    members_ok = all(names.get(m) == p["cluster"] for p in s07["profiles"] for m in p["members"])
    sizes = {f"유형{k}": int(v) for k, v in pd.Series(fit21).value_counts().items()}
    raw = sorted(k for k in fit19 if fit19.get(k) != fit21.get(k))
    from sklearn.metrics import adjusted_rand_score

    ari = adjusted_rand_score(
        [fit19[k] for k in sorted(fit19)], [fit21.get(k, 0) for k in sorted(fit19)]
    )
    return {
        "fit_2019_11_equals_stage07_members": bool(members_ok),
        "fit_2021_12_sizes": sizes,
        "fit_2021_12_sizes_equal_plan_tests": sizes == plan["districts_per_type"],
        "stage11_ari": s11["adjusted_rand_index"],
        "stage11_ari_reproduced": bool(abs(ari - s11["adjusted_rand_index"]) < 1e-12),
        "stage11_raw_list_reproduced": raw == s11["districts_differing"],
        "stage11_raw_count": len(s11["districts_differing"]),
    }


def run(ctx: dict) -> tuple[dict, dict]:
    fit19 = {str(r["gu_code"]): int(r["cluster"]) for r in get_clusters(ctx)["assignments"]}
    v1 = cluster_districts(ctx["panel"], training_end=CLUSTER_TRAINING_END, seed=frozen.SEED)
    fit21 = {str(r["gu_code"]): int(r["cluster"]) for r in v1["assignments"]}
    checks = stored_checks(fit19, fit21)
    if not all(v for k, v in checks.items() if isinstance(v, bool)):
        raise SystemExit(f"재생성한 군집 배정이 저장된 값과 다릅니다: {checks}")
    m = matched_difference(fit19, fit21)
    table = m.pop("contingency")
    names = lambda ks: [DISTRICTS[k] for k in ks]  # noqa: E731
    result = {
        "assignments": {
            "fit_2019_11": "이번 실행의 구 유형(07단계, 학습 원점 ~2019-11, proposal_run.modeling.get_clusters)",
            "fit_2021_12": f"v1 RQ3 구 유형(학습 ~{CLUSTER_TRAINING_END}, clustering.cluster_districts, seed {frozen.SEED})",
            "how_obtained": "2021-12 배정은 구별로 저장된 출력이 없어 동결 함수로 다시 만들고, 저장된 값(07단계 구성, plan_tests의 유형별 구 수, 11단계의 ARI·번호 비교 목록)과 같은지 확인했습니다.",
        },
        "stored_value_checks": checks,
        **{k: v for k, v in m.items() if k not in ("differing_after_matching", "raw_label_differing")},
        "differing_after_matching": names(m["differing_after_matching"]),
        "raw_label_differing_count": len(m["raw_label_differing"]),
        "contingency": {str(i): {str(c): int(v) for c, v in row.items()} for i, row in table.iterrows()},
        "note": "11단계 출력의 districts_differing(16개)은 두 군집의 번호를 그대로 비교한 값입니다. 번호는 실행마다 바뀔 수 있어 의미가 없으므로, 번호를 헝가리안 방법으로 맞춘 뒤 다시 셌습니다. 기존 출력은 바꾸지 않았습니다.",
    }  # fmt: skip
    tidy = table.reset_index().rename(
        columns=lambda c: f"fit_2021_12_type{c}" if isinstance(c, int | np.integer) else c
    )
    return result, {"contingency.csv": tidy}
