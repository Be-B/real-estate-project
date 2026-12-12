"""report.md(기승전결 순서, 모든 숫자는 단계 result.json에서)와 v1_comparison.json."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from housing_workbench.proposal_run import config

# Values as reported in docs/final-report.md §6.1 (rounded); precise values are read from
# public_artifacts/current when present.
V1_REPORTED = {
    "rq1_difference_pp": -6.07,
    "rq1_cohens_d": -0.35,
    "rq1_welch_p": 0.187,
    "holdout_mae_mean": 23.193,
    "holdout_mae_b0_xgb": 47.890,
    "holdout_mae_b1_xgb": 46.073,
    "holdout_mae_b2_xgb": 45.282,
    "rq3_wald_p": 0.156,
    "cluster_k": 3,
    "cluster_ari": 0.895,
    "kpi_primary_precision": 0.623,
    "kpi_actual_buy_share": 0.623,
    "kpi_primary_buy_signals": 748,
    "conventional_buy_signals": 9,
    "conventional_precision": 0.889,
}
DECIMALS = {
    "rq1_difference_pp": 2,
    "rq1_cohens_d": 2,
    "rq1_welch_p": 3,
    "rq3_wald_p": 3,
    "cluster_ari": 3,
    "kpi_primary_precision": 3,
    "kpi_actual_buy_share": 3,
    "conventional_precision": 3,
}


def get(data, *keys, default=None):
    for key in keys:
        if isinstance(data, dict) and key in data:
            data = data[key]
        elif isinstance(data, list) and isinstance(key, int) and -len(data) <= key < len(data):
            data = data[key]
        else:
            return default
    return data


def num(value, digits: int = 2) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "예" if value else "아니오"
    if isinstance(value, int):
        return f"{value:,}"
    return f"{value:,.{digits}f}"


def pct(value, digits: int = 1) -> str:
    return "—" if value is None else f"{100 * value:.{digits}f}%"


def ci(values, digits: int = 2) -> str:
    if not values:
        return "계산 안 함"
    return f"[{num(values[0], digits)}, {num(values[1], digits)}]"


def _metric(result: dict, path: tuple, model: str, group: str, key: str = "mae_pp"):
    for row in get(result, *path, default=[]) or []:
        if row.get("model") == model and row.get("feature_group") == group:
            return row.get(key)
    return None


def _primary(scope: dict) -> dict:
    for row in get(scope, "models", default=[]) or []:
        if (row.get("model"), row.get("feature_group")) == ("XGBoost", "B1"):
            return row
    return {}


# ----------------------------------------------------------------- v1 comparison


def v1_values(public_dir: Path) -> tuple[dict, dict]:
    values, sources = dict(V1_REPORTED), {k: "docs/final-report.md §6.1" for k in V1_REPORTED}
    try:
        research = json.loads((public_dir / "research.json").read_text(encoding="utf-8"))
        news = research["news_hypothesis"]
        values.update(
            rq1_difference_pp=news["difference_pp"],
            rq1_cohens_d=news["cohens_d"],
            rq1_welch_p=news["welch_p_naive"],
            cluster_k=research["clustering"]["selected_k"],
            cluster_ari=research["clustering"]["selected_mean_pairwise_ari"],
        )
        for key in ("rq1_difference_pp", "rq1_cohens_d", "rq1_welch_p", "cluster_k", "cluster_ari"):
            sources[key] = "public_artifacts/current/research.json"
    except (OSError, KeyError, json.JSONDecodeError):
        pass
    try:
        metrics = pd.read_csv(public_dir / "metrics.csv")
        metrics = (
            metrics.loc[metrics.horizon_months.eq(24)] if "horizon_months" in metrics else metrics
        )
        lookup = metrics.set_index(["model", "feature_group"]).mae_pp
        for key, index in (
            ("holdout_mae_mean", ("과거 평균", "baseline")),
            ("holdout_mae_b0_xgb", ("XGBoost", "B0")),
            ("holdout_mae_b1_xgb", ("XGBoost", "B1")),
            ("holdout_mae_b2_xgb", ("XGBoost", "B2")),
        ):
            values[key] = float(lookup.loc[index])
            sources[key] = "public_artifacts/current/metrics.csv"
    except (OSError, KeyError, ValueError):
        pass
    try:
        plan = json.loads((public_dir / "plan_tests.json").read_text(encoding="utf-8"))
        primary = next(r for r in plan["rq3"]["runs"] if r["role"] == "primary")
        values["rq3_wald_p"] = primary["joint_wald"]["p_value"]
        hold = plan["kpi"]["scopes"]["holdout"]
        main = _primary(hold)
        values.update(
            kpi_primary_precision=main["precision"],
            kpi_primary_buy_signals=main["buy_signals"],
            kpi_actual_buy_share=hold["actual_buy_share"],
            conventional_buy_signals=hold["conventional"]["buy_signals"],
            conventional_precision=hold["conventional"]["precision"],
        )
        for key in ("rq3_wald_p", "kpi_primary_precision", "kpi_primary_buy_signals",
                    "kpi_actual_buy_share", "conventional_buy_signals", "conventional_precision"):  # fmt: skip
            sources[key] = "public_artifacts/current/plan_tests.json"
    except (OSError, KeyError, StopIteration, json.JSONDecodeError):
        pass
    return values, sources


def new_values(results: dict) -> dict:
    rq1, rq2 = results.get("06_rq1", {}), results.get("10_rq2", {})
    path = ("holdout", "metrics")
    hold = get(results, "12_decision", "scopes", "holdout", default={})
    return {
        "rq1_difference_pp": rq1.get("difference_pp"),
        "rq1_cohens_d": rq1.get("cohens_d"),
        "rq1_welch_p": rq1.get("welch_p_naive"),
        "holdout_mae_mean": _metric(rq2, path, "과거 평균", "baseline"),
        "holdout_mae_b0_xgb": _metric(rq2, path, "XGBoost", "B0"),
        "holdout_mae_b1_xgb": _metric(rq2, path, "XGBoost", "B1"),
        "holdout_mae_b2_xgb": _metric(rq2, path, "XGBoost", "B2"),
        "rq3_wald_p": get(results, "11_rq3_segments", "rq3", "joint_wald", "p_value"),
        "cluster_k": get(results, "07_clusters", "selected_k"),
        "cluster_ari": get(results, "07_clusters", "selected_mean_pairwise_ari"),
        "kpi_primary_precision": _primary(hold).get("precision"),
        "kpi_primary_buy_signals": _primary(hold).get("buy_signals"),
        "kpi_actual_buy_share": hold.get("actual_buy_share"),
        "conventional_buy_signals": get(hold, "conventional", "buy_signals"),
        "conventional_precision": get(hold, "conventional", "precision"),
    }


def _explain(key: str, same: bool, new: dict, results: dict) -> str:
    panel_same = get(results, "01_data", "v1_panel_check", "status") == "identical"
    panel_note = "패널이 v1과 같음" if panel_same else "패널이 v1과 다름(01단계 v1_panel_check)"
    if key.startswith("rq1_"):
        return (
            f"같음: {panel_note}, 같은 함수(news_direction_test). 특성 채우기·기준 변수군은 RQ1에 들어가지 않음"
            if same
            else f"다름: {panel_note}"
        )
    if key == "holdout_mae_mean":
        return (
            "같음: 목표는 채우지 않으므로 학습 정답 표본이 v1과 같음"
            if same
            else "다름: 학습 정답 표본이 달라짐(01·04단계 행 수 확인)"
        )
    if key.startswith("holdout_mae_b"):
        return (
            "변수군이 다름(계획의 의도된 변경). v1 B0 = 가격·전세가율·금리·거래·변동률·건축 연수 + 25개 구 원-핫. "
            "이번 기준 = 여기에 정책 경과·방향, 금리 국면 × 전세가율, 채움 표시를 더하고, 25개 구 원-핫 대신 "
            "학습 기간 구 유형 원-핫을 씀. 가격 특성은 직전 관측 월 값으로 채움. B1·B2는 같은 기준 위에 뉴스·토픽을 더함"
        )
    if key == "rq3_wald_p":
        match = get(results, "11_rq3_segments", "rq3_v1_cluster_check", "assignments_identical")
        ari = get(results, "11_rq3_segments", "rq3_v1_cluster_check", "adjusted_rand_index")
        if same:
            return "같음: 같은 패널, 같은 구 유형 배정"
        return (
            "다름: 구 유형 학습 종료 월이 다름(v1 RQ3는 2021-12, 이번은 하나의 군집을 학습 원점 마지막 월로 적합). "
            + (
                "두 배정이 같으므로 차이는 다른 원인"
                if match
                else f"두 배정이 달라(ARI {num(ari, 3)}) 상호작용 항이 바뀜"
            )
        )
    if key.startswith("cluster_"):
        return (
            "같음: 같은 함수·같은 학습 종료 월·seed"
            if same
            else "다름: 군집 입력 또는 학습 종료 월이 다름"
        )
    if key.startswith("kpi_") or key.startswith("conventional_"):
        if key.startswith("conventional_") or key == "kpi_actual_buy_share":
            return (
                "같음: 같은 정답·손익분기·통념 임계값(전세가율 학습 기간 중앙값)"
                if same
                else "다름: 시험 표본 또는 임계값이 달라짐"
            )
        signals, rows = (
            new.get("kpi_primary_buy_signals"),
            get(results, "12_decision", "scopes", "holdout", "district_months"),
        )
        return (
            "같음: 주 모델(XGBoost +뉴스)이 여전히 거의 모든 행에 매수를 냄"
            if same
            else f"다름: 주 모델 예측이 바뀌어 매수 신호가 {signals}/{rows}행(변수군 변경의 결과)"
        )
    return ""


def build_comparison(results: dict, public_dir: Path = config.V1_PUBLIC) -> dict:
    v1, sources = v1_values(public_dir)
    new = new_values(results)
    items = []
    for key, old in v1.items():
        value = new.get(key)
        digits = DECIMALS.get(key, 3)
        same = value is not None and round(float(value), digits) == round(float(old), digits)
        items.append(
            {
                "metric": key,
                "v1": old,
                "v1_source": sources[key],
                "v1_reported": V1_REPORTED[key],
                "new": value,
                "difference": None if value is None else float(value) - float(old),
                "same_at_reported_precision": bool(same),
                "explanation": _explain(key, same, new, results),
            }
        )
    return {
        "note": "v1 숫자는 public_artifacts/current(없으면 docs/final-report.md §6.1)에서, 새 숫자는 이번 단계 result.json에서 가져옴",
        "items": items,
    }


# ----------------------------------------------------------------- report


def _stage00(r: dict) -> list[str]:
    lines = [
        f"- **의사결정자:** {r['decision_maker']}. 결정: {r['decision']}.",
        f"- **목표 변수:** {r['target']}.",
    ]
    for q in r["research_questions"]:
        lines.append(
            f"- **{q['id']}:** {q['question']} → {q['method']}; 판단 기준 {q['criterion']}."
        )
    lines.append(f"- **KPI:** {r['kpi']}.")
    e = r["evaluation"]
    lines.append(
        f"- **평가:** 학습 원점 {e['train_origins']}, 시험 원점 {e['test_origins']}, 간격 {e['gap_months']}개월, 무작위 분할 없음. {e['rolling']}."
    )
    lines.append("- **기획안대로 바꾼 점:** " + "; ".join(r["plan_changes"]) + ".")
    lines.append("- **달라질 수밖에 없는 점:** " + "; ".join(r["unavoidable_differences"]) + ".")
    return lines


def _stage01(r: dict) -> list[str]:
    p, t, n, y, pol = r["panel"], r["trades"], r["news"], r["youtube"], r["policy"]
    v1 = r.get("v1_panel_check", {})
    return [
        f"- **패널:** {p['districts']}개 구 × {p['months']}개월 = {num(p['rows'])}행({p['first_month']}–{p['last_month']}). 가격 관측 {num(p['price_observed_rows'])}행, 결측 {num(p['price_missing_rows'])}행. 자료 기준 월 {r['as_of_month']}.",
        f"- **실거래:** 매매 원자료 {num(t['sale_input_rows'])}행 중 해제 {num(t['sale_canceled'])}, 직거래 {num(t['sale_direct'])}, 60–85㎡ 밖 {num(t['sale_outside_60_85m2'])}행을 빼고 {num(t['sale_accepted'])}행. 전월세 {num(t['rent_input_rows'])}행 중 월세 {num(t['rent_monthly_rent'])}행 등을 빼고 순수 전세 {num(t['rent_accepted_jeonse'])}행.",
        f"- **기준금리:** {r['rates']['months']}개월, {num(r['rates']['min_pct'])}–{num(r['rates']['max_pct'])}%.",
        f"- **뉴스:** 검증된 빅카인즈 파일 {n['verified_files']}개, 중복 제거 후 {num(n['articles_after_dedup'])}건. 방향 사전으로 점수가 매겨진 제목 {num(n['scored_articles'])}건({pct(n['scored_share'])}). 구·월의 {pct(n['seoul_fallback_share'])}는 구 기사가 10건 미만이라 서울 논조를 씀.",
        f"- **유튜브:** 2020년 이후 {y['months_2020_on']}개월 중 {y['months_available']}개월 관측, 댓글 {num(y['comments_counted'])}건(월 집계만).",
        f"- **정책:** 발표 {pol['events']}건(강화 {pol['directions']['tighten']}, 완화 {pol['directions']['ease']}, 공급 {pol['directions']['supply']}), {pol['first_announced']}–{pol['last_announced']}.",
        f"- **v1 패널과 대조:** {v1.get('status')}({v1.get('columns_compared', '—')}개 열 비교, 다른 열: {', '.join(v1.get('mismatched_columns', [])) or '없음'}).",
    ]


def _stage02(r: dict) -> list[str]:
    m, mnar, o = r["missing"], r["mnar"], r["outliers"]
    cf = m["carry_forward"]
    lines = [
        f"- **결측:** 가격 결측 {num(m['price_missing_rows'])}행({pct(m['price_missing_share'])}). 직전 관측 월로 채운 칸: 가격 {cf['price_per_m2']['filled']}, 전세 {cf['jeonse_per_m2']['filled']}, 건축 연수 {cf['bldg_age']['filled']}(최대 간격 {cf['price_per_m2']['max_gap_months']}개월). 채움 표시가 붙은 행 {num(m['rows_with_cf_flag'])}. 목표 변수는 채우지 않음.",
    ]
    coefficients = {c["term"]: c for c in mnar.get("coefficients", [])}
    if coefficients:
        names = {"prior_ret_6m": "직전 6개월 변동률 1%p당", "rr_hike": "인상기", "rr_cut": "인하기"}
        terms = ", ".join(
            f"{label} 오즈비 {num(coefficients[k]['odds_ratio'], 3)}(p {num(coefficients[k]['p_value'], 3)})"
            for k, label in names.items()
            if k in coefficients
        )
        lines.append(
            f"- **MNAR 진단(로지스틱, {num(mnar['rows'])}행, 결측 {mnar['missing_rows']}):** {terms}. 수렴 {num(mnar.get('converged'))}."
        )
        if mnar.get("separation_merged_into_reference"):
            lines.append(
                f"  - 결측이 한 건도 없는 국면({', '.join(mnar['separation_merged_into_reference'])})은 완전 분리라 기준(동결기)에 합쳤습니다."
            )
        regime = mnar.get("rate_regime", {})
        lines.append(
            "  - 국면별 결측률: "
            + ", ".join(
                f"{k} {pct(v.get('missing_share'), 2)}({v.get('rows')}행)"
                for k, v in regime.items()
            )
            + "."
        )
    else:
        lines.append(f"- **MNAR 진단:** {mnar.get('status')}.")
    phase = mnar["market_phase"]["rates"]
    lines.append(
        f"- **하락기·상승기 결측률:** 하락기 {pct(phase['하락기']['missing_share'], 2)}({phase['하락기']['rows']}행), 상승기 {pct(phase['상승기']['missing_share'], 2)}({phase['상승기']['rows']}행), Fisher p {num(mnar['market_phase']['fisher_p_value'], 3)}. 관측 자료로 MNAR을 증명할 수는 없습니다."
    )
    iqr = o["group_iqr"]
    band = next((b for b in iqr["bands"] if b["band"] == "60–85㎡"), {})
    lines.append(
        f"- **이상치:** 해제 {num(o['domain_rules']['sale_canceled_dropped'])}·직거래 {num(o['domain_rules']['sale_direct_dropped'])}건 제외(도메인 규칙). 구×면적대×월 그룹 IQR 밖 거래 {num(iqr['outside_iqr'])}건({pct(iqr['outside_share_of_eligible'])}), 60–85㎡는 {num(band.get('outside_iqr'))}건. 빼지 않고 중위값을 씀."
    )
    lines.append(
        f"- **중복:** 매매 원자료 완전 중복 {num(r['duplicates']['sale_exact_duplicate_rows'])}행, 뉴스 파일 간 중복 {num(r['duplicates']['news_cross_file_duplicates'])}건. 정정 신고 이력은 스냅숏이라 없음."
    )
    lines.append("")
    lines.append("| 품질 기준 | 점수 | 정의 |")
    lines.append("|---|---:|---|")
    for row in r["quality_scores"]:
        lines.append(f"| {row['criterion']} | {num(row['score'], 3)} | {row['definition']} |")
    return lines


def _stage03(r: dict) -> list[str]:
    t, box = r["target"], r["boxplots"]
    q = t["quantiles"]
    rho = {row["feature"]: row["rho"] for row in t["spearman_correlations"]}
    types = ", ".join(f"{k} {num(v['median'], 1)}%" for k, v in box["by_cluster"].items())
    regimes = ", ".join(
        f"{k} {num(v['median'], 1)}%({box['rate_regime_month_counts'].get(k, 0)}개월)"
        for k, v in box["by_rate_regime"].items()
    )
    news_rho = get(r, "spearman_matrix", "target", "news_tone")
    return [
        f"- **목표 분포:** {num(t['rows'])}구·월, 중앙값 {num(q['0.5'], 1)}%, 사분위 {num(q['0.25'], 1)}–{num(q['0.75'], 1)}%, 최소 {num(q['0'], 1)}%, 최대 {num(q['1'], 1)}%.",
        f"- **변수 관계(Spearman ρ):** 전세가율 {num(rho.get('jeonse_ratio'))}, 기준금리 {num(rho.get('base_rate'))}, 직전 12개월 변동률 {num(rho.get('ret_12m'))}, 뉴스 논조 {num(news_rho)}. 상관은 인과가 아닙니다.",
        f"- **구 유형별 중앙값:** {types}.",
        f"- **금리 국면별 중앙값:** {regimes}.",
        f"- **그림:** {', '.join(r['figures'])} (글꼴 {r['font']['korean_font'] or '기본'}).",
    ]


def _stage04(r: dict) -> list[str]:
    h, checks = r["holdout"], r["leakage_checks"]
    filled = {row["feature"]: row for row in r["missing"]}
    ret6 = filled.get("ret_6m", {})
    return [
        "- **변수:** 면적당 가격, 건축 연수, 전세가율, 직전 6·12개월 변동률, 거래 건수, 기준금리·12개월 변동 폭, 정책 경과 개월·방향, 금리 국면 × 전세가율, 채움 표시. 구 유형은 07단계에서 더함.",
        f"- **holdout:** 학습 {num(h['train_rows'])}행(원점 ~{h['train_end']}), 시험 {num(h['test_rows'])}행({h['test_window'][0]}–{h['test_window'][1]}).",
        f"- **채우기 효과:** ret_6m 결측 {ret6.get('missing_before_fill', '—')} → {ret6.get('missing_all_rows', '—')}행. 채움 표시 행: 학습 {r['cf_rows']['train']}, 시험 {r['cf_rows']['test']}.",
        f"- **누수 점검:** 직전 관측 월 채우기를 월마다 잘라 다시 계산해도 같음({checks['carry_forward_truncation']['months_checked']}개월 중 불일치 {checks['carry_forward_truncation']['mismatching_months']}). 금리 국면도 같음(불일치 {checks['rate_regime_truncation']['mismatching_months']}). {checks['policy_rule']}.",
    ]


def _stage05(r: dict) -> list[str]:
    tone, topics = r["tone_index"], r["topics"]
    lines = [
        f"- **논조 지수:** 방향 사전(긍정 {r['lexicon']['positive_terms']}·부정 {r['lexicon']['negative_terms']}개 표현, 미검증). 서울 월 지수 {tone['seoul_monthly_months']}개월 중 낙관 {tone['positive_months']}, 비관 {tone['negative_months']}, 0 {tone['zero_months']}개월.",
        f"- **LLM 라벨:** {r['llm_labels']}.",
        f"- **토픽:** Kiwi 형태소(명사·동사·형용사) → TF-IDF 상위어, LDA {topics['n_topics']}개. 학습 제목 {num(topics['training_articles'])}건(~{topics['training_end']}), 어휘 {num(topics['vocabulary_size'])}개.",
    ]
    for item in topics.get("topic_terms", []):
        lines.append(f"  - 토픽 {item['topic']}: {', '.join(item['terms'][:8])}")
    return lines


def _stage06(r: dict) -> list[str]:
    d = r["decision"]
    return [
        f"- **표본:** 서울 월 평균 {r['available_months']}개월, 낙관 {r['positive_months']}개월(평균 {num(r['positive_mean_pct'])}%), 비관 {r['negative_months']}개월(평균 {num(r['negative_mean_pct'])}%).",
        f"- **차이:** {num(r['difference_pp'])}%p, Welch 95% CI {ci(r['welch_ci_95_naive'])}, Cohen's d {num(r['cohens_d'])}, Welch p {num(r['welch_p_naive'], 3)}, 24개월 블록 CI {ci(r['block_ci_95'])}.",
        f"- **가정 점검:** Shapiro p {num(r['shapiro_positive_p_naive'], 3)}·{num(r['shapiro_negative_p_naive'], 3)}, Levene p {num(r['levene_p_naive'], 3)}, Mann–Whitney p {num(r['mann_whitney_p_naive'], 3)}.",
        f"- **판정:** {'H0 기각' if d['reject_h0'] else 'H0 기각 못 함'}({d['criterion']}). 인과가 아니라 시점의 특징입니다.",
    ]


def _stage07(r: dict) -> list[str]:
    candidates = ", ".join(
        f"K={c['k']} 실루엣 {num(c.get('silhouette'), 3)}·ARI {num(c.get('mean_pairwise_ari'), 3)}"
        for c in r["candidates"]
        if c.get("valid")
    )
    lines = [
        f"- **K 선택:** {candidates}. 선택 K = {r['selected_k']}(ARI {num(r['selected_mean_pairwise_ari'], 3)}, 엘보우 K = {r['elbow']['elbow_k']}). 학습 기간 ~{r['training_end']}.",
    ]
    for p in r["profiles"]:
        lines.append(
            f"- **{p['cluster_name']}({p['label']}):** {p['districts']}개 구, 대표 {p['representative']}. 평균 면적당 가격 {num(p['mean_price_per_m2'], 0)}만원, 전세가율 {num(p['mean_jeonse_ratio'], 3)}, 월 거래 {num(p['mean_trade_cnt'], 1)}건, 변동 표준편차 {num(p['return_volatility'], 2)}%."
        )
    lines.append(
        f"- **피처 추가:** {', '.join(r['feature_added']['columns'])}. 그림: {', '.join(r['figures'])}."
    )
    return lines


def _stage08(r: dict) -> list[str]:
    lr = r["linear_regression"]
    rows = r["baselines_and_linear"]
    table = ", ".join(f"{x['model']} {x['feature_group']} {num(x['mae_pp'], 3)}" for x in rows)
    effects = ", ".join(
        f"{e['feature']} {e['step']} → {num(e['effect_pp'])}%p" for e in r["readable_effects"]
    )
    res = lr["residuals"]
    return [
        f"- **holdout MAE(%p):** {table}.",
        f"- **선형회귀(+뉴스 변수, 학습 {num(lr['rows'])}행):** R² {num(lr['r_squared'], 3)}. 읽기 쉬운 효과: {effects}.",
        f"- **VIF ≥ 10:** {', '.join(lr['high_vif_features']) or '없음'}. 선형 종속으로 뺀 열: {', '.join(lr['dropped_dependent']) or '없음'}.",
        "- **해석:** 시험 MAE가 과거 평균보다 크게 나쁜 것은 학습 기간(2014–2019)에 없던 2022년 금리 급등·하락장을 선형식이 그대로 연장하기 때문입니다. v1의 같은 변수군(B0) 선형회귀도 63.68이었습니다. 학습 R²는 학습 표본 안의 설명력이라 시험 성능과 다릅니다.",
        f"- **잔차:** Shapiro p {num(res['shapiro_p'], 3)}, Breusch–Pagan p {num(res['breusch_pagan_p'], 3)}, Durbin–Watson {num(res['durbin_watson_district_time_order'])}, 월평균 잔차 1개월 자기상관 {num(res['monthly_mean_residual_acf'].get('1'))}.",
    ]


def _stage09(r: dict) -> list[str]:
    lines = []
    for c in r["tree_vs_linear"]:
        lines.append(
            f"- **{config.GROUP_LABELS.get(c['feature_group'], c['feature_group'])}:** 선형 {num(c['linear_mae'], 3)}, 랜덤포레스트 {num(c['random_forest_mae'], 3)}, XGBoost {num(c['xgboost_mae'], 3)} → 앙상블 < 선형: {num(c['ensemble_beats_linear'])}."
        )
    pi = r["permutation_importance"]
    for name in ("랜덤포레스트", "XGBoost"):
        top = ", ".join(row["feature"] for row in pi[name]["rows"][:3])
        ranks = ", ".join(f"{k} {v}위" for k, v in pi[name]["news_ranks"].items())
        lines.append(
            f"- **순열 중요도 {name}({pi['feature_group']}):** 상위 {top}; 뉴스 {ranks} / {pi[name]['features']}개."
        )
    shap = r["shap"]
    if shap.get("status") == "computed":
        years = ", ".join(
            f"{row['origin_year']} {num(row['news_total_mean_shap_pp'])}"
            for row in shap["holdout_news_by_origin_year"]
        )
        lines.append(f"- **시기별 SHAP(XGBoost +뉴스, holdout):** 뉴스 변수 평균 기여(%p) {years}.")
    return lines


def _stage10(r: dict) -> list[str]:
    h, roll = r["holdout"], r["rolling"]
    m = h["metrics"]
    lines = ["| 모델 | 기준 | +뉴스 | +뉴스·토픽 |", "|---|---:|---:|---:|"]
    for model in ("과거 평균", "직전 변동률 지속"):
        lines.append(
            f"| {model} | {num(_metric(r, ('holdout', 'metrics'), model, 'baseline'), 3)} | | |"
        )
    for model in ("선형회귀", "랜덤포레스트", "XGBoost"):
        cells = [num(_metric({"m": m}, ("m",), model, g), 3) for g in ("B0", "B1", "B2")]
        lines.append(f"| {model} | {' | '.join(cells)} |")
    lines.append("")
    comps = h["paired_block_bootstrap"]["comparisons"]
    text = "; ".join(
        f"{c['model']} {c['feature_group']} − 기준 {num(c['mean_error_difference_pp'])}%p, CI {ci(c.get('ci_95'))}({c['status']}, 블록 {c['effective_nonoverlap_blocks']})"
        for c in comps
    )
    lines.append(f"- **holdout 뉴스 추가 효과(MAE 차이):** {text}.")
    summary = {(s["model"], s["feature_group"]): s for s in roll["summary"]}
    xgb = ", ".join(
        f"{g} {num(summary.get(('XGBoost', g), {}).get('mae_pp'), 3)}" for g in ("B0", "B1", "B2")
    )
    lines.append(
        f"- **반복 검증({roll['eligible_folds']}/{roll['requested_folds']}구간 유효, 시험 {num(get(roll, 'summary', 0, 'n_test'))}행):** 과거 평균 {num(summary.get(('과거 평균', 'baseline'), {}).get('mae_pp'), 3)}, XGBoost {xgb}."
    )
    for y in r["youtube_aux"]:
        rows = {c["model"]: c for c in get(y, "y1_vs_b1", "models", default=[])}
        part = "; ".join(
            f"{k} +유튜브 − +뉴스 {num(v['mean_error_difference_pp'])}%p(CI {ci(v.get('ci_95'))})"
            for k, v in rows.items()
        )
        s = y["split"]
        lines.append(
            f"- **유튜브 보조 {y['horizon_months']}개월(원점 {s['origin_start']}~, 시험 {s['n_test']}행, Y1 {s['youtube']['status']}):** {part or '비교 없음'}."
        )
    sc = r["success_criteria"]
    lines.append(
        f"- **성공 기준:** 앙상블 < 선형(모든 변수군) {num(sc['ensemble_below_linear_all_groups'])}; 여론 CI 상한 < 0 {num(sc['news_ci_upper_below_zero_any'])} → {sc['rq2_verdict']}."
    )
    return lines


def _stage11(r: dict) -> list[str]:
    rq3, seg = r["rq3"], r["segments"]
    slopes = ", ".join(
        f"{s['cluster_name']} {num(s['news_tone_slope'])} {ci(s['ci_95'])}"
        for s in rq3["news_tone_slopes"]
    )
    flagged = "; ".join(
        f"{f['dimension']}={f['segment']} {f['model']} {f['feature_group']} {num(f['ratio'])}배"
        for f in seg["flagged"]
    )
    decline = ", ".join(
        f"{d['model']} {d['feature_group']} {num(d['ratio'])}배"
        for d in seg["decline_errors"]
        if d["feature_group"] in ("baseline", "B1")
    )
    return [
        f"- **RQ3:** {num(rq3['sample']['rows'])}행·{rq3['sample']['months']}개월, 결합 Wald χ²({rq3['joint_wald']['df']}) = {num(rq3['joint_wald']['statistic'])}, p {num(rq3['joint_wald']['p_value'], 3)} → {rq3['verdict']}. 유형별 논조 기울기: {slopes}.",
        "- **금리 국면(시험 원점):** "
        + ", ".join(f"{k} {v}개월" for k, v in seg["rate_regime_month_counts"].items())
        + ".",
        f"- **실현 하락기 오차(전체 대비):** {decline}.",
        f"- **1.5배 규칙 해당:** {flagged or '없음'}.",
    ]


def _stage12(r: dict) -> list[str]:
    hold, pooled = r["scopes"]["holdout"], r["scopes"]["pooled"]
    main, conv = _primary(hold), hold["conventional"]
    comp = pooled.get("primary_comparison") or {}
    today = r["today_break_even"]
    ev = r["expected_vs_actual"]
    lines = [
        f"- **holdout({num(hold['district_months'])}행):** 실제 매수 유리 {pct(hold['actual_buy_share'])}. XGBoost +뉴스 매수 신호 {main.get('buy_signals')}행, 정밀도 {num(main.get('precision'), 3)}, 재현율 {num(main.get('recall'), 3)}. 통념 규칙 매수 {conv['buy_signals']}행, 정밀도 {num(conv['precision'], 3)}.",
        f"- **pooled(holdout + 반복 검증):** 모델 − 통념 평균 실현 이득 {num(comp.get('mean_advantage_difference_pp'))}%p, CI {ci(comp.get('ci_95'))}({comp.get('status')}).",
        f"- **민감도(자기자본 {r['sensitivity']['grid']['equity_share']}, 가산 금리 {r['sensitivity']['grid']['loan_spread_pp']}, 안전 여유 {r['sensitivity']['grid']['margin_pp']}):** 모든 칸 '판별력 없음' holdout {num(r['sensitivity']['no_discrimination_everywhere']['holdout'])}, pooled {num(r['sensitivity']['no_discrimination_everywhere']['pooled'])}.",
        f"- **예상 대비 실제(XGBoost +뉴스):** 잘못된 매수 {ev['false_buy_total']}행, 놓친 매수 {ev['missed_buy_total']}행. 평균 실현 이득 {num(ev['mean_realized_advantage_pp'])}%p(8억 원 아파트 기준 {num(ev['example_8eok_won'] / 10_000, 0)}만 원).",
        f"- **지금({today['month']}) 손익분기:** 서울 중위 84㎡ 기준 2년 {num(today['break_even_pct'])}% 이상 올라야 매수가 전세보다 유리({today['note']}).",
    ]
    for p in r["proposals"]:
        lines.append(
            f"- **제안 {p['id']}:** {p['proposal']} → {'채택' if p['adopted'] else '채택하지 않음'}: {p['why']}."
        )
    return lines


def _headline(slug: str, r: dict) -> str:
    try:
        if slug == "00_problem":
            return "RQ1–3, KPI, 24개월 목표 변수 고정"
        if slug == "01_data":
            return f"{r['panel']['districts']}개 구 × {r['panel']['months']}개월, 뉴스 {num(r['news']['articles_after_dedup'])}건; v1 패널 {r['v1_panel_check'].get('status')}"
        if slug == "02_quality":
            scores = ", ".join(
                f"{s['criterion']} {num(s['score'], 2)}" for s in r["quality_scores"]
            )
            return f"가격 결측 {r['missing']['price_missing_rows']}행; {scores}"
        if slug == "03_eda":
            return (
                f"목표 중앙값 {num(r['target']['quantiles']['0.5'], 1)}%, PNG {len(r['figures'])}장"
            )
        if slug == "04_features":
            return f"학습 {num(r['holdout']['train_rows'])}·시험 {num(r['holdout']['test_rows'])}행, 누수 점검 통과 {num(r['leakage_checks']['carry_forward_truncation']['passed'])}"
        if slug == "05_text":
            return f"사전 논조 + LDA {r['topics']['n_topics']}토픽(~{r['topics']['training_end']})"
        if slug == "06_rq1":
            return f"차이 {num(r['difference_pp'])}%p, d {num(r['cohens_d'])}, p {num(r['welch_p_naive'], 3)} → {'기각' if r['decision']['reject_h0'] else '기각 못 함'}"
        if slug == "07_clusters":
            return f"K = {r['selected_k']}, ARI {num(r['selected_mean_pairwise_ari'], 3)}, 엘보우 {r['elbow']['elbow_k']}"
        if slug == "08_linear":
            row = next(
                x
                for x in r["baselines_and_linear"]
                if x["model"] == "선형회귀" and x["feature_group"] == "B0"
            )
            return f"선형 기준 시험 MAE {num(row['mae_pp'], 3)} (학습 R² {num(r['linear_regression']['r_squared'], 3)})"
        if slug == "09_trees":
            c = next(x for x in r["tree_vs_linear"] if x["feature_group"] == "B0")
            return f"기준 XGBoost {num(c['xgboost_mae'], 3)}, RF {num(c['random_forest_mae'], 3)}"
        if slug == "10_rq2":
            return r["success_criteria"]["rq2_verdict"]
        if slug == "11_rq3_segments":
            return f"Wald p {num(r['rq3']['joint_wald']['p_value'], 3)}; 1.5배 해당 {len(r['segments']['flagged'])}개"
        if slug == "12_decision":
            main = _primary(r["scopes"]["holdout"])
            return f"정밀도 {num(main.get('precision'), 3)} vs 통념 {num(r['scopes']['holdout']['conventional']['precision'], 3)}"
    except (KeyError, TypeError, IndexError, StopIteration):
        return "결과 항목 누락"
    return ""


BODIES: dict[str, Callable[[dict], list[str]]] = {
    "00_problem": _stage00,
    "01_data": _stage01,
    "02_quality": _stage02,
    "03_eda": _stage03,
    "04_features": _stage04,
    "05_text": _stage05,
    "06_rq1": _stage06,
    "07_clusters": _stage07,
    "08_linear": _stage08,
    "09_trees": _stage09,
    "10_rq2": _stage10,
    "11_rq3_segments": _stage11,
    "12_decision": _stage12,
}
MISSING = "- 결과 항목 누락"


def build_report(results: dict, comparison: dict, run: dict) -> str:
    lines = [
        "# 기획안 재현 실행 결과 (proposal-run-v1)",
        "",
        "- **성격:** 결과를 이미 본 뒤의 재현 실행입니다. 확증 결과가 아니며, 계획은 `docs/proposal-run-plan.md`(2026-12-11, 실행 전 고정)입니다.",
        f"- **실행:** {run.get('started_at', '—')} 시작, {num(run.get('seconds'), 0)}초, seed {config.SEED}, 자료 기준 월 {get(results, '01_data', 'as_of_month', default='—')}.",
        "- **숫자 출처:** 모두 각 단계 폴더의 `result.json`입니다. 뉴스 논조는 미검증 사전 지표이고, LLM·사람 라벨은 쓰지 않았습니다.",
        "",
        "| 구조 | 단계 | 기획안 | 한 줄 결과 |",
        "|---|---|---|---|",
    ]
    for slug, act, title, section in config.STAGES:
        lines.append(
            f"| {act} | {slug[:2]} {title} | {section} | {_headline(slug, results.get(slug, {}))} |"
        )
    current = None
    for slug, act, title, section in config.STAGES:
        if act != current:
            lines += ["", f"## {config.ACTS[act]}"]
            current = act
        lines += ["", f"### {slug[:2]} {title} ({section})", ""]
        try:
            lines += BODIES[slug](results.get(slug, {}))
        except (KeyError, TypeError, IndexError, StopIteration):
            lines.append(MISSING)
    lines += [
        "",
        "## v1과 비교",
        "",
        "| 지표 | v1 | 이번 | 같음 | 이유 |",
        "|---|---:|---:|---|---|",
    ]
    for item in comparison.get("items", []):
        lines.append(
            f"| {item['metric']} | {num(item['v1'], 3)} | {num(item['new'], 3)} | {num(item['same_at_reported_precision'])} | {item['explanation']} |"
        )
    limitations = get(results, "12_decision", "limitations", default=[]) or []
    lines += ["", "## 한계", ""] + [f"- {text}" for text in limitations]
    return "\n".join(lines) + "\n"
