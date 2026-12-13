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

from housing_workbench.select import (
    b_own,
    clusters,
    council,
    diagnosis,
    dropped,
    explain,
    from_2011,
    labels,
    nonllm,
    rules_lagged,
    selected,
    updating,
)
from housing_workbench.select.common import PUBLISHED, ROOT, refuse_existing, write_step

STEPS = (
    "12c_rules_lagged",
    "b_own_data",
    "cluster_match",
    "12d_rule_updating_threshold",
    "12e_equity_view",
    "10f_model_error_diagnosis",
    "02b_dropped_rows",
    "06x_rq1_from_2011",
    "06s_rq1_sopmi",
    "06k_rq1_klue",
    "12f_rules_from_2011",
    "12g_equity_share",
    "12h_rate_path",
    "12i_symmetric_regret",
    "06p_rq1_mde",
    "06q_12j_few_block_intervals",
    "12k_random_abstention",
    "10g_skill_scores",
    "13x_measures_vs_humans",
    "13y_weighted_kappa",
    "13z_nonllm_news",
    "13r_rq2_rule",
    "09s_shap",
    "03t_stl_seasonality",
    "selected",
)
EXPLAIN = {"09s_shap", "03t_stl_seasonality"}  # 보충 14
COUNCIL = {
    "12g_equity_share",
    "12h_rate_path",
    "12i_symmetric_regret",
    "06p_rq1_mde",
    "06q_12j_few_block_intervals",
    "12k_random_abstention",
}
FROM_2011 = {"06x_rq1_from_2011", "12f_rules_from_2011", "06s_rq1_sopmi", "06k_rq1_klue"}  # 06s: 보충 15
RULE_STEPS = {
    "12c_rules_lagged",
    "12d_rule_updating_threshold",
    "12e_equity_view",
    "02b_dropped_rows",
}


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


def council_steps(out, steps, ctx, panel_long, scopes, threshold, frames, m_dir, log) -> None:
    """Supplement 12 and its addendum (12g, 12h, 12i, 06p, 06q/12j, 12k)."""
    import json as _json

    began = time.perf_counter()
    lagged, upd = frames["all_2014-01_2024-10"]
    f12f = from_2011.frames_12f(panel_long)
    long = (f12f["lagged"], f12f["upd"])
    rates = panel_long.groupby("month").base_rate.first()
    if "12g_equity_share" in steps:
        write_step(out, "12g_equity_share", *council.run_12g(frames, threshold))
    if "12h_rate_path" in steps:
        write_step(out, "12h_rate_path", *council.run_12h(lagged, upd, threshold, rates))
    if "12i_symmetric_regret" in steps:
        write_step(out, "12i_symmetric_regret", *council.run_12i((lagged, upd), long, threshold))
    idx = from_2011.load_index(m_dir).set_index("month")
    monthly06 = council.rq1_monthly(ctx["panel"], ctx["as_of_month"])
    monthly_ax = council.rq1_monthly(
        from_2011.with_tone(panel_long, idx["tone_ax"]), ctx["as_of_month"]
    )
    pub06 = _json.loads((PUBLISHED / "06_rq1/result.json").read_text(encoding="utf-8"))
    pub_ax = from_2011.rq1(panel_long, idx["tone_ax"], ctx["as_of_month"])
    if "06p_rq1_mde" in steps:
        write_step(out, "06p_rq1_mde", *council.run_06p(monthly06, monthly_ax, pub06, pub_ax))
    samples = {"12c_L1_2014": (lagged, upd), "12f_2011": long}
    if "06q_12j_few_block_intervals" in steps:
        r12c, _ = rules_lagged.run(ctx["panel"], scopes, threshold)
        r12d, _, _ = updating.run_12d(scopes, ctx["panel"], panel_long, threshold)
        r12f, _ = from_2011.run_12f(panel_long)
        c12c = r12c["results"]["1"]["all_2014-01_2024-10"]["costs"]["C1"]["rules"]
        c12d = r12d["results"]["all_2014-01_2024-10"]["costs"]["C1"]
        c12f = r12f["results"]["C1"]
        published = {("12c_L1_2014", "R2_fixed_threshold"): c12d["R2_fixed_threshold"]["ci_95"],
                     ("12c_L1_2014", "R2_updating_threshold"): c12d["R2_updating_threshold"]["ci_95"],
                     ("12c_L1_2014", "R4_warning"): c12c["R4"]["vs_always_buy"]["ci_95"],
                     ("12c_L1_2014", "R1_always_wait"): c12c["R1"]["vs_always_buy"]["ci_95"],
                     **{("12f_2011", k): c12f[k]["ci_95"] for k in ("R2_fixed_threshold", "R2_updating_threshold", "R4_warning", "R1_always_wait")}}  # fmt: skip
        rq1 = {
            "06_dictionary_2014": (monthly06, pub06["block_ci_95"]),
            "06x_ax_2011": (monthly_ax, pub_ax["block_ci_95"]),
        }
        write_step(
            out,
            "06q_12j_few_block_intervals",
            *council.run_06q_12j(rq1, samples, threshold, published),
        )
    if "12k_random_abstention" in steps:
        write_step(out, "12k_random_abstention", *council.run_12k(samples, threshold))
    log["council"] = round(time.perf_counter() - began, 1)


def run(out: Path, steps: list[str], b_dir: Path, m_dir: Path, numbers_json: Path | None,
        kit_dir: Path = labels.KIT, labels_1: Path = labels.LABELS_1, labels_2: Path = labels.LABELS_2) -> dict:  # fmt: skip
    log = {}
    ctx = None
    rule_steps = (RULE_STEPS | COUNCIL) & set(steps)
    if rule_steps or {"cluster_match", "10f_model_error_diagnosis", *FROM_2011, *EXPLAIN} & set(
        steps
    ):
        began = time.perf_counter()
        ctx = frozen_context(bool(rule_steps) or "09s_shap" in steps)
        log["load_frozen_data"] = round(time.perf_counter() - began, 1)
    if rule_steps:
        from housing_workbench.proposal_run.prediction import holdout
        from housing_workbench.proposal_run.rule_comparison import build_frames

        began = time.perf_counter()
        fit = holdout(ctx)  # the frozen 12b procedure (stage-10 fit) for R3 and the threshold
        allf, hold, threshold = build_frames(ctx["panel"], fit)
        scopes = {"holdout_2022-01_2024-10": (hold, True), "all_2014-01_2024-10": (allf, False)}
        log["build_12b_frames"] = round(time.perf_counter() - began, 1)
    if "12c_rules_lagged" in steps:
        began = time.perf_counter()
        result, files = rules_lagged.run(ctx["panel"], scopes, threshold)
        write_step(out, "12c_rules_lagged", result, files)
        log["12c_rules_lagged"] = round(time.perf_counter() - began, 1)
    if (rule_steps - {"12c_rules_lagged"}) or (FROM_2011 & set(steps)):  # also every council step
        from housing_workbench.history import build_history_panel
        from housing_workbench.integrated import trades

        began = time.perf_counter()
        panel_long, _, _ = build_history_panel(
            trades.HISTORY_DIR, trades.RATES_PATH, start="201101", end="202610"
        )
        log["load_2011_panel"] = round(time.perf_counter() - began, 1)
    if rule_steps - {"12c_rules_lagged"}:
        began = time.perf_counter()
        r12d, f12d, frames = updating.run_12d(scopes, ctx["panel"], panel_long, threshold)
        if "12d_rule_updating_threshold" in steps:
            write_step(out, "12d_rule_updating_threshold", r12d, f12d)
        if "12e_equity_view" in steps:
            write_step(out, "12e_equity_view", *updating.run_12e(frames, threshold))
        log["12d_12e"] = round(time.perf_counter() - began, 1)
        if "02b_dropped_rows" in steps:
            began = time.perf_counter()
            rates = panel_long.groupby("month").base_rate.first()
            lagged_all, _ = rules_lagged.lag_frame(allf, ctx["panel"], 1)
            write_step(out, "02b_dropped_rows", *dropped.run(ctx["panel"], allf, lagged_all, rates))
            log["02b_dropped_rows"] = round(time.perf_counter() - began, 1)
    if "06x_rq1_from_2011" in steps:
        began = time.perf_counter()
        r06x, f06x = from_2011.run_06x(ctx["panel"], panel_long, m_dir, ctx["as_of_month"])
        write_step(out, "06x_rq1_from_2011", r06x, f06x)
        log["06x_rq1_from_2011"] = round(time.perf_counter() - began, 1)
    if "06s_rq1_sopmi" in steps:
        from housing_workbench.select import rq1_sopmi

        began = time.perf_counter()
        write_step(out, "06s_rq1_sopmi", *rq1_sopmi.run_06s(ctx["panel"], panel_long, ctx["as_of_month"]))
        log["06s_rq1_sopmi"] = round(time.perf_counter() - began, 1)
    if "06k_rq1_klue" in steps:
        from housing_workbench.select import rq1_sopmi

        began = time.perf_counter()
        write_step(out, "06k_rq1_klue", *rq1_sopmi.run_06s(ctx["panel"], panel_long, ctx["as_of_month"],
                                                             rq1_sopmi.KLUE_INDEX, "klue"))  # fmt: skip
        log["06k_rq1_klue"] = round(time.perf_counter() - began, 1)
    if "12f_rules_from_2011" in steps:
        began = time.perf_counter()
        r12f, f12f = from_2011.run_12f(panel_long)
        r12f["panel_check"] = from_2011.panel_check(ctx["panel"], panel_long)
        write_step(out, "12f_rules_from_2011", r12f, f12f)
        log["12f_rules_from_2011"] = round(time.perf_counter() - began, 1)
    if COUNCIL & set(steps):
        council_steps(out, steps, ctx, panel_long, scopes, threshold, frames, m_dir, log)
    if "10g_skill_scores" in steps:
        write_step(out, "10g_skill_scores", *council.run_10g())
    if {"13x_measures_vs_humans", "13y_weighted_kappa"} & set(steps):
        began = time.perf_counter()
        kit = labels.load_kit(kit_dir, labels_1, labels_2)
        if "13x_measures_vs_humans" in steps:
            write_step(out, "13x_measures_vs_humans", *labels.run_13x(kit))
        if "13y_weighted_kappa" in steps:
            write_step(out, "13y_weighted_kappa", *labels.run_13y(kit))
        log["13x_13y"] = round(time.perf_counter() - began, 1)
    if "13z_nonllm_news" in steps:
        began = time.perf_counter()
        write_step(out, "13z_nonllm_news", *nonllm.run())
        log["13z_nonllm_news"] = round(time.perf_counter() - began, 1)
    if "13r_rq2_rule" in steps:  # 보충 15 추가 2
        began = time.perf_counter()
        write_step(out, "13r_rq2_rule", *nonllm.run_13r(m_dir))
        log["13r_rq2_rule"] = round(time.perf_counter() - began, 1)
    if "10f_model_error_diagnosis" in steps:
        began = time.perf_counter()
        write_step(out, "10f_model_error_diagnosis", *diagnosis.run(ctx["panel"]))
        log["10f_model_error_diagnosis"] = round(time.perf_counter() - began, 1)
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
    if "09s_shap" in steps:
        began = time.perf_counter()
        write_step(out, "09s_shap", *explain.run_09s(ctx, b_dir, out / "09s_shap"))
        log["09s_shap"] = round(time.perf_counter() - began, 1)
    if "03t_stl_seasonality" in steps:
        began = time.perf_counter()
        write_step(
            out, "03t_stl_seasonality", *explain.run_03t(ctx["panel"], out / "03t_stl_seasonality")
        )
        log["03t_stl_seasonality"] = round(time.perf_counter() - began, 1)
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
    parser.add_argument("--b-numbers", type=Path, default=None,
                        help="02 노트북 실행본의 _numbers.json(선택. 주면 H2 행 단위 값 대조에만 쓰고, 없으면 대조를 건너뜀)")  # fmt: skip
    parser.add_argument(
        "--kit-dir", type=Path, default=labels.KIT, help="사람 라벨 키트 폴더(13x·13y, 비공개)"
    )
    parser.add_argument(
        "--labels-1", type=Path, default=labels.LABELS_1, help="1번 라벨러 통합 문서"
    )
    parser.add_argument(
        "--labels-2", type=Path, default=labels.LABELS_2, help="2번 라벨러 완료 통합 문서"
    )
    args = parser.parse_args(argv)
    if args.out.resolve() == PUBLISHED.resolve():
        parser.error("발표된 proposal-run-v1 폴더에는 쓰지 않습니다.")
    for step in args.steps:
        refuse_existing(args.out, step)
    began = time.perf_counter()
    log = run(
        args.out,
        args.steps,
        args.b_dir,
        args.m_dir,
        args.b_numbers,
        args.kit_dir,
        args.labels_1,
        args.labels_2,
    )
    log["total_seconds"] = round(time.perf_counter() - began, 1)
    args.out.mkdir(parents=True, exist_ok=True)
    name = "all" if list(args.steps) == list(STEPS) else "_".join(args.steps)
    name = name if len(name) <= 120 else f"{len(args.steps)}_steps"
    log["steps"] = list(args.steps)
    (args.out / f"run_{name}.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(log, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
