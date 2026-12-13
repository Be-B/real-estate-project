"""selected: per question, the representative and complementary numbers read from each analysis's own
result files, without recomputation (보충 9 item 4).

Every value is read through ``lookup`` with a recorded key, so a test can re-read each one from its
source. Roots: ``repo`` (this repository), ``b`` (the loss-pattern analysis folder), ``m`` (the
direction and event-study analysis folder), ``select`` (this command's own output folder).
Sources are written relative to their root; folder paths are not written.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.select.common import ANALYSES

A, B, C = ANALYSES["A"], ANALYSES["B"], ANALYSES["C"]
COLUMNS = ["question", "role", "analysis", "quantity", "estimate", "lo", "hi", "n", "value_text",
           "root", "source", "key_estimate", "key_lo", "key_hi", "key_n", "key_text", "note"]  # fmt: skip
ROOT_LABELS = {
    "repo": "이 저장소",
    "b": f"{B} 폴더",
    "m": f"{C} 폴더",
    "select": "이 명령의 출력 폴더",
}
ABSENT_C_OUTPUTS = ["poc/out/gu24", "poc/out/direction", "poc/out/horizons", "poc/results.txt"]

_cache: dict = {}


def _load(path: Path):
    if path not in _cache:
        if path.suffix == ".json":
            _cache[path] = json.loads(path.read_text(encoding="utf-8"))
        else:
            _cache[path] = pd.read_csv(path, encoding="utf-8-sig")
    return _cache[path]


def lookup(roots: dict[str, Path], root: str, source: str, key: str | None):
    """``json:a/b/0/c`` (dict keys and list indices) or ``csv:col=val;col=val|column`` (one row)."""
    if not key:
        return None
    data = _load(roots[root] / source)
    kind, spec = key.split(":", 1)
    if kind == "json":
        value = data
        for token in spec.split("/"):
            if value is None:  # e.g. an interval recorded as null (too few blocks)
                return None
            value = value[int(token)] if isinstance(value, list) else value[token]
        return value
    where, column = spec.rsplit("|", 1)
    mask = pd.Series(True, index=data.index)
    for cond in where.split(";") if where else []:
        col, val = cond.split("=", 1)
        mask &= data[col].astype(str).eq(val)
    hit = data.loc[mask, column]
    if len(hit) != 1:
        raise KeyError(f"{source} {key}: {len(hit)}행")
    value = hit.iloc[0]
    return value.item() if isinstance(value, np.generic) else value


def find_index(items: list, **conds) -> int:
    hits = [i for i, r in enumerate(items) if all(r.get(k) == v for k, v in conds.items())]
    if len(hits) != 1:
        raise KeyError(f"{conds}: {len(hits)}개")
    return hits[0]


class Builder:
    def __init__(self, roots: dict[str, Path]):
        self.roots, self.rows, self.missing = roots, [], []

    def add(self, question, role, analysis, quantity, root, source, est=None, lo=None, hi=None, n=None,
            text=None, note=""):  # fmt: skip
        if not (self.roots[root] / source).exists():
            self.missing.append(
                {
                    "question": question,
                    "quantity": quantity,
                    "source": f"{ROOT_LABELS[root]}: {source}",
                }
            )
            return
        get = lambda k: lookup(self.roots, root, source, k)  # noqa: E731
        self.rows.append({"question": question, "role": role, "analysis": analysis, "quantity": quantity,
                          "estimate": get(est), "lo": get(lo), "hi": get(hi), "n": get(n), "value_text": get(text),
                          "root": root, "source": source, "key_estimate": est, "key_lo": lo, "key_hi": hi,
                          "key_n": n, "key_text": text, "note": note})  # fmt: skip


def rq1(b: Builder) -> None:
    s = "artifacts/proposal-run-v1/06_rq1/result.json"
    q, r = "RQ1", "대표"
    b.add(
        q,
        r,
        A,
        "낙관 달의 24개월 뒤 변동률 평균(%)",
        "repo",
        s,
        "json:positive_mean_pct",
        n="json:positive_months",
    )
    b.add(
        q,
        r,
        A,
        "비관 달의 24개월 뒤 변동률 평균(%)",
        "repo",
        s,
        "json:negative_mean_pct",
        n="json:negative_months",
    )
    b.add(q, r, A, "낙관 − 비관(%p), 24개월 블록 구간", "repo", s, "json:difference_pp", "json:block_ci_95/0",
          "json:block_ci_95/1", "json:available_months")  # fmt: skip
    b.add(q, r, A, "Welch t 검정 p(독립 가정)", "repo", s, "json:welch_p_naive")
    b.add(q, r, A, "Cohen's d", "repo", s, "json:cohens_d")
    b.add(q, r, A, "겹치지 않는 24개월 블록 수", "repo", s, "json:effective_nonoverlap_blocks")
    r = "보완"
    for index in ("rule", "ax"):
        sel = f"window=full;index={index};rule=sign;k=12"
        b.add(q, r, C, f"뉴스 {index} 지수, 상승 − 하락 우세 달 뒤 12개월 변동률 차이(%p), 2007-01~2025-09 기준월",
              "m", "poc/out/lag2007/event_study_intervals.csv", f"csv:{sel};block=12;metric=diff|estimate",
              f"csv:{sel};block=12;metric=diff|lo", f"csv:{sel};block=12;metric=diff|hi",
              note="구간: 12개월 순환 블록 부트스트랩")  # fmt: skip
        b.add(
            q,
            r,
            C,
            f"뉴스 {index} 지수, 상승 우세 달 수",
            "m",
            "poc/out/lag2007/event_study.csv",
            f"csv:{sel}|up_n",
        )
        b.add(
            q,
            r,
            C,
            f"뉴스 {index} 지수, 하락 우세 달 수",
            "m",
            "poc/out/lag2007/event_study.csv",
            f"csv:{sel}|down_n",
        )
        b.add(q, r, C, f"뉴스 {index} 지수, 균형 일치율과 판정(k = 12)", "m", "poc/out/lag2007/verdicts.csv",
              f"csv:{sel}|agree_balanced", f"csv:{sel}|agree_balanced_lo", f"csv:{sel}|agree_balanced_hi",
              text=f"csv:{sel}|verdict")  # fmt: skip
        b.add(q, r, C, f"뉴스 {index} 지수, Bonferroni(36개) 판정(k = 12)", "m", "poc/out/lag2007/verdicts.csv",
              text=f"csv:{sel}|verdict_bonf36")  # fmt: skip
        sel2 = f"window=full;signal={index};price=C;k=12"
        b.add(q, r, C, f"같은 단지·면적 짝 가격, 뉴스 {index} 지수, 12개월 변동률 차이(%p)", "m",
              "poc/out/matched2007/intervals_by_price.csv", f"csv:{sel2};metric=diff|estimate",
              f"csv:{sel2};metric=diff|lo", f"csv:{sel2};metric=diff|hi")  # fmt: skip
        b.add(q, r, C, f"같은 단지·면적 짝 가격, 뉴스 {index} 지수, 달별 최소 구 수와 판정", "m",
              "poc/out/matched2007/event_study_by_price.csv", f"csv:{sel2}|min_districts", text=f"csv:{sel2}|verdict")  # fmt: skip


def rq2(b: Builder) -> None:
    s = "public_artifacts/current/study_v2.json"
    study = _load(b.roots["repo"] / s)
    q, r = "RQ2", "대표"

    def comparison(label, path, note=""):
        b.add(
            q,
            r,
            A,
            f"{label}: MAE(비교 기준, %p)",
            "repo",
            s,
            f"json:{path}/mae_a_pp",
            n=f"json:{path}/months",
        )
        b.add(q, r, A, f"{label}: MAE(뉴스·설문 추가, %p)", "repo", s, f"json:{path}/mae_b_pp")
        b.add(q, r, A, f"{label}: 차이(%p)", "repo", s, f"json:{path}/diff_b_minus_a_pp", f"json:{path}/ci_95/0",
              f"json:{path}/ci_95/1", f"json:{path}/months", note=note)  # fmt: skip

    comparison("Q2 h=1 뉴스 증분(N − F)", "primary/Q2")
    b.add(q, r, A, "Q2 h=1 Holm 보정 p", "repo", s, "json:primary/Q2/holm_p")
    rob = study["robustness"]["comparisons"]
    for h in (1, 3):
        for bb in ("N+", "S+"):
            i = find_index(rob, check="R1", horizon=h, b=bb, a="F+")
            comparison(f"§8 시점 통제 R1 h={h} ({bb} − F+)", f"robustness/comparisons/{i}")
            b.add(
                q,
                r,
                A,
                f"§8 시점 통제 R1 h={h} ({bb} − F+) BH q",
                "repo",
                s,
                f"json:robustness/comparisons/{i}/bh_q",
            )
    i = find_index(study["secondary"], question="Q2b", horizon=1, model="ridge")
    comparison("Q2b h=1 설문 위 뉴스(SN − S)", f"secondary/{i}")
    b.add(q, r, A, "Q2b h=1 BH q", "repo", s, f"json:secondary/{i}/bh_q")
    comparison("재현 창 2016–2019 설문 h=3 (S+ − F+, C2)", "replication/confirmatory/C2")
    b.add(q, r, A, "재현 창 C2 Holm 보정 p", "repo", s, "json:replication/confirmatory/C2/holm_p")
    s10 = "artifacts/proposal-run-v1/10_rq2/result.json"
    hold = _load(b.roots["repo"] / s10)["holdout"]
    r = "기획안 원안"
    for model, group in (("과거 평균", "baseline"), ("XGBoost", "B0"), ("XGBoost", "B1")):
        i = find_index(hold["metrics"], model=model, feature_group=group)
        b.add(q, r, A, f"24개월 시험 MAE(%p), {model} {group}", "repo", s10, f"json:holdout/metrics/{i}/mae_pp",
              n=f"json:holdout/metrics/{i}/n_test")  # fmt: skip
    i = find_index(
        hold["paired_block_bootstrap"]["comparisons"], model="XGBoost", feature_group="B1"
    )
    p = f"holdout/paired_block_bootstrap/comparisons/{i}"
    b.add(q, r, A, "XGBoost +뉴스 − 기준 오차 차이(%p)", "repo", s10, f"json:{p}/mean_error_difference_pp",
          n=f"json:{p}/effective_nonoverlap_blocks", text=f"json:{p}/status",
          note="n은 겹치지 않는 24개월 블록 수(1개라 구간과 판정 기준을 계산할 수 없음)")  # fmt: skip
    r = "참고"
    for h in (1, 3, 6, 12):
        sel = f"h={h};model=L2 로지스틱;variant=뉴스 제외"
        b.add(q, r, C, f"뉴스를 뺀 방향 분류 균형정확도 − 전체(h={h})", "m", "poc/out/ds_supplement/ablation_drop_group.csv",
              f"csv:{sel}|delta", f"csv:{sel}|lo", f"csv:{sel}|hi", f"csv:{sel}|months")  # fmt: skip


def rq3(b: Builder) -> None:
    s = "public_artifacts/current/plan_tests.json"
    runs = _load(b.roots["repo"] / s)["rq3"]["runs"]
    q, r = "RQ3", "대표"
    p = "rq3/runs/0"
    b.add(q, r, A, "부록 C 상호작용 결합 Wald χ²(자유도 2)", "repo", s, f"json:{p}/joint_wald/statistic",
          n=f"json:{p}/sample/rows")  # fmt: skip
    b.add(
        q,
        r,
        A,
        "부록 C 결합 Wald p",
        "repo",
        s,
        f"json:{p}/joint_wald/p_value",
        n=f"json:{p}/sample/months",
    )
    b.add(
        q,
        r,
        A,
        "서울 전체 논조로 대체한 구·월 비율",
        "repo",
        s,
        f"json:{p}/sample/seoul_fallback_share",
    )
    for i, slope in enumerate(runs[0]["news_tone_slopes"]):
        b.add(q, r, A, f"뉴스 논조 기울기, {slope['cluster_name']}", "repo", s, f"json:{p}/news_tone_slopes/{i}/news_tone_slope",
              f"json:{p}/news_tone_slopes/{i}/ci_95/0", f"json:{p}/news_tone_slopes/{i}/ci_95/1",
              f"json:{p}/news_tone_slopes/{i}/rows")  # fmt: skip
    for i, run in enumerate(runs[1:], start=1):
        b.add(q, "대표(민감도)", A, f"결합 Wald p, {run['measure']} {run['horizon_months']}개월", "repo", s,
              f"json:rq3/runs/{i}/joint_wald/p_value", n=f"json:rq3/runs/{i}/sample/rows")  # fmt: skip
    s11 = "artifacts/proposal-run-v1/11_rq3_segments/result.json"
    r = "강건성"
    b.add(q, r, A, "군집 기간을 2019-11로 바꾼 결합 Wald p(11단계)", "repo", s11, "json:rq3/joint_wald/p_value",
          n="json:rq3/sample/rows")  # fmt: skip
    b.add(q, r, A, "11단계 결합 Wald χ²", "repo", s11, "json:rq3/joint_wald/statistic")
    sc = "cluster_match/result.json"
    b.add(q, r, A, "두 군집 배정에서 번호를 맞춘 뒤 유형이 달라진 구 수", "select", sc,
          "json:districts_differing_after_matching", n="json:districts")  # fmt: skip
    b.add(q, r, A, "두 군집 배정의 ARI", "select", sc, "json:adjusted_rand_index")
    r = "보완"
    for k in range(1, 13):
        sel = f"window=full;signal=ax;contrast=C-A;k={k}"
        b.add(q, r, C, f"사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k={k}", "m", "poc/out/matched2007/price_contrasts.csv",
              f"csv:{sel}|estimate", f"csv:{sel}|lo", f"csv:{sel}|hi")  # fmt: skip
    for price, label in (("A", "구 중위가"), ("C", "같은 단지·면적 짝")):
        sel = f"window=full;signal=ax;price={price};k=4;metric=diff"
        b.add(q, r, C, f"{label}, ax 지수, k=4 상승 − 하락 우세 차이(%p)", "m", "poc/out/matched2007/intervals_by_price.csv",
              f"csv:{sel}|estimate", f"csv:{sel}|lo", f"csv:{sel}|hi")  # fmt: skip


def kpi(b: Builder) -> None:
    q = "KPI"
    s12b = "artifacts/proposal-run-v1/12b_rule_comparison/result.json"
    s12c = "12c_rules_lagged/result.json"
    for scope in ("all_2014-01_2024-10", "holdout_2022-01_2024-10"):
        for cost in ("C1", "S1", "S2"):
            for root, src, prefix, label in (("repo", s12b, f"scopes/{scope}", "12b(신호 = 같은 달 가격)"),
                                              ("select", s12c, f"results/1/{scope}", "12c L=1(신호 한 달 앞)")):  # fmt: skip
                base = f"{prefix}/costs/{cost}/rules"
                b.add(q, "대표", A, f"{label}, {scope}, {cost}: 항상 매수 평균 순이득(%p)", root, src,
                      f"json:{base}/R0/mean_net_gain_pp", n=f"json:{base}/R0/rows")  # fmt: skip
                for rule, name in (("R2", "통념"), ("R4", "경고 신호")):
                    v = f"{base}/{rule}/vs_always_buy"
                    b.add(q, "대표", A, f"{label}, {scope}, {cost}: {name} − 항상 매수(%p)", root, src,
                          f"json:{v}/mean_difference_pp", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1",
                          f"json:{base}/{rule}/rows", text=f"json:{v}/status")  # fmt: skip
    s12 = "artifacts/proposal-run-v1/12_decision/result.json"
    models = _load(b.roots["repo"] / s12)["scopes"]["holdout"]["models"]
    i = find_index(models, model="XGBoost", feature_group="B1")
    m = f"scopes/holdout/models/{i}"
    b.add(q, "대표(사전 지정 KPI)", A, "XGBoost +뉴스 매수 신호 정밀도(시험 2022-01~2024-10)", "repo", s12,
          f"json:{m}/precision", n=f"json:{m}/buy_signals")  # fmt: skip
    b.add(
        q,
        "대표(사전 지정 KPI)",
        A,
        "XGBoost +뉴스 실현 평균 이득(%p)",
        "repo",
        s12,
        f"json:{m}/mean_realized_advantage_pp",
        n=f"json:{m}/n",
    )
    b.add(q, "대표(사전 지정 KPI)", A, "통념 규칙 매수 신호 정밀도", "repo", s12, "json:scopes/holdout/conventional/precision",
          n="json:scopes/holdout/conventional/buy_signals")  # fmt: skip
    b.add(q, "대표(사전 지정 KPI)", A, "모델 − 통념 실현 이득 차이(%p)", "repo", s12,
          "json:scopes/holdout/primary_comparison/mean_advantage_difference_pp",
          n="json:scopes/holdout/primary_comparison/effective_nonoverlap_blocks", text="json:scopes/holdout/primary_comparison/status",
          note="n은 겹치지 않는 24개월 블록 수")  # fmt: skip
    src = "outputs/loss_pattern/loss_by_year.csv"
    years = _load(b.roots["b"] / src)["ym"] if (b.roots["b"] / src).exists() else []
    for y in years:
        b.add(
            q,
            "보완",
            B,
            f"{y}년 매수: 전세보다 손해인 구·월 비율(%)",
            "b",
            src,
            f"csv:ym={y}|손해비율",
            n=f"csv:ym={y}|n",
        )


def supplement10(b: Builder) -> None:
    """Rows for 보충 10 (12d, 12e, 10f, 02b), read from this command's own outputs."""
    scope = "all_2014-01_2024-10"
    s12d = "12d_rule_updating_threshold/result.json"
    for cost in ("C1", "S1", "S2"):
        for rule, name in (
            ("R2_updating_threshold", "통념(임계 갱신)"),
            ("R2_fixed_threshold", "통념(임계 고정)"),
        ):
            v = f"results/{scope}/costs/{cost}/{rule}"
            b.add("KPI", "보완", A, f"12d L=1, {cost}: {name} − 항상 매수(%p)", "select", s12d,
                  f"json:{v}/diff_vs_always_buy_pp", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1", f"json:{v}/rows",
                  text=f"json:{v}/reading")  # fmt: skip
    for rule, name in (
        ("R2_updating_threshold", "통념(임계 갱신)"),
        ("R2_fixed_threshold", "통념(임계 고정)"),
    ):
        v = f"results/{scope}/costs/C1/{rule}"
        b.add(
            "KPI",
            "보완",
            A,
            f"12d L=1: {name} 매수 비율, 2022-01~2024-10",
            "select",
            s12d,
            f"json:{v}/buy_share_2022_2024",
        )
    s12e = "12e_equity_view/result.json"
    for rule, name in (("R0_always_buy", "항상 매수"), ("R2_fixed_threshold", "통념(임계 고정)"),
                       ("R2_updating_threshold", "통념(임계 갱신)"), ("R4_warning", "경고 신호"), ("R1_always_wait", "항상 대기")):  # fmt: skip
        v = f"results/{scope}/0.3/{rule}"
        b.add("KPI", "보완", A, f"12e 자기자본 30%, {name}: 평균 자기자본 수익률(%)", "select", s12e,
              f"json:{v}/mean_equity_return_pct", n=f"json:{v}/rows")  # fmt: skip
        b.add(
            "KPI",
            "보완",
            A,
            f"12e 자기자본 30%, {name}: 손해 확률(매수한 것 중)",
            "select",
            s12e,
            f"json:{v}/loss_probability_among_buys",
        )
        b.add(
            "KPI",
            "보완",
            A,
            f"12e 자기자본 30%, {name}: 손해 확률(전체 구·월)",
            "select",
            s12e,
            f"json:{v}/loss_probability_all",
        )
        b.add(
            "KPI",
            "보완",
            A,
            f"12e 자기자본 30%, {name}: 순이득 하위 10%(가격 대비 %p, 전체)",
            "select",
            s12e,
            f"json:{v}/p10_net_gain_pp_all",
        )
        b.add(
            "KPI",
            "보완",
            A,
            f"12e 자기자본 30%, {name}: 순이득 하위 10%(자기자본 대비 %, 전체)",
            "select",
            s12e,
            f"json:{v}/p10_equity_return_pct_all",
        )
        if rule != "R0_always_buy":
            b.add("KPI", "보완", A, f"12e 자기자본 30%, {name} − 항상 매수(자기자본 대비 %)", "select", s12e,
                  f"json:{v}/diff_vs_always_buy_equity_pct", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1")  # fmt: skip
    s10f = "10f_model_error_diagnosis/result.json"
    diag = _load(b.roots["select"] / s10f) if (b.roots["select"] / s10f).exists() else None
    if diag:
        for i, r in enumerate(diag["fixed_split_by_origin_year"]):
            v = f"fixed_split_by_origin_year/{i}"
            b.add("RQ2", "강건성", A, f"10f 고정 분할 XGBoost +뉴스, {r['origin_year']}년 원점: 평균 오차(예측 − 실제, %p)",
                  "select", s10f, f"json:{v}/mean_error_pp", n=f"json:{v}/rows")  # fmt: skip
        for i, r in enumerate(diag["fixed_split_overall"]):
            v = f"fixed_split_overall/{i}"
            b.add("RQ2", "강건성", A, f"10f 고정 분할 전체 MAE(%p), {r['model']} {r['feature_group']}", "select", s10f,
                  f"json:{v}/mae_pp", n=f"json:{v}/rows")  # fmt: skip
        for i, r in enumerate(diag["target_distribution"]):
            v = f"target_distribution/{i}"
            b.add("RQ2", "강건성", A, f"10f 24개월 목표 중앙값(%), {r['origins']}", "select", s10f, f"json:{v}/median_pp",
                  f"json:{v}/q25_pp", f"json:{v}/q75_pp", f"json:{v}/rows", note="구간 칸은 사분위(25%, 75%)")  # fmt: skip
    else:
        b.add("RQ2", "강건성", A, "10f", "select", s10f)
    s02b = "02b_dropped_rows/result.json"
    for key, name in (("district_months", "구·월 전체(원점 2014-01~2024-10)"), ("no_target", "목표가 없는 구·월"),
                      ("dropped_12b_other", "목표는 있으나 12b에서 빠진 구·월"), ("dropped_12c_lag", "12c L=1에서 더 빠진 구·월")):  # fmt: skip
        b.add("자료", "보완", A, f"02b {name}", "select", s02b, f"json:totals/{key}")


def supplement11(b: Builder) -> None:
    """Rows for 보충 11 (06x and 12f), read from this command's own outputs."""
    s06 = "06x_rq1_from_2011/result.json"
    note = "가격: 기획안 재현 분석의 2011년 패널, 뉴스 지수: 방향·사건연구 분석의 월별 지수(사후)"
    labels = {"rule_2011": "규칙 지수, 2011-01~2024-10", "ax_2011": "ax 지수, 2011-01~2024-10",
              "rule_2011_min5_directional": "규칙 지수, 방향 기사 5건 미만 달 제외(가)",
              "rule_2014": "규칙 지수, 2014-01~2024-10(나)", "ax_2014": "ax 지수, 2014-01~2024-10(나)"}  # fmt: skip
    path = b.roots["select"] / s06
    status = (
        {k: r.get("status") for k, r in _load(path)["results"].items()} if path.exists() else {}
    )
    for name, label in labels.items():
        v = f"results/{name}"
        if status.get(name, "computed_exploratory_proxy") != "computed_exploratory_proxy":
            b.add("RQ1", "강건성", A, f"06x {label}: 계산 여부(06단계 규칙)", "select", s06,
                  n=f"json:{v}/available_months", text=f"json:{v}/status",
                  note="06단계 함수가 뉴스 확인 월 80% 미만이면 검정하지 않음. n은 지수가 있는 달 수")  # fmt: skip
            continue
        b.add("RQ1", "강건성", A, f"06x {label}: 낙관 − 비관(%p), 24개월 블록 구간", "select", s06,
              f"json:{v}/difference_pp", f"json:{v}/block_ci_95/0", f"json:{v}/block_ci_95/1",
              f"json:{v}/available_months", note=note)  # fmt: skip
        b.add(
            "RQ1",
            "강건성",
            A,
            f"06x {label}: 낙관 달 수",
            "select",
            s06,
            f"json:{v}/positive_months",
        )
        b.add(
            "RQ1",
            "강건성",
            A,
            f"06x {label}: 비관 달 수",
            "select",
            s06,
            f"json:{v}/negative_months",
        )
        b.add("RQ1", "강건성", A, f"06x {label}: Welch p", "select", s06, f"json:{v}/welch_p_naive")
        b.add("RQ1", "강건성", A, f"06x {label}: Cohen's d", "select", s06, f"json:{v}/cohens_d")
        b.add(
            "RQ1",
            "강건성",
            A,
            f"06x {label}: 겹치지 않는 24개월 블록 수",
            "select",
            s06,
            f"json:{v}/effective_nonoverlap_blocks",
        )
    for name in ("rule_2014", "ax_2014"):
        v = f"results/{name}/agreement_with_stage06_dictionary_index"
        b.add("RQ1", "강건성", A, f"06x {labels[name]}: 06단계 사전 지수와 분류가 같은 달 비율", "select", s06,
              f"json:{v}/share_same_class", n=f"json:{v}/months_both_available")  # fmt: skip
    s12f = "12f_rules_from_2011/result.json"
    for cost in ("C1", "S1", "S2"):
        for rule, name in (("R2_fixed_threshold", "통념(임계 고정)"), ("R2_updating_threshold", "통념(임계 갱신)"),
                           ("R4_warning", "경고 신호")):  # fmt: skip
            v = f"results/{cost}/{rule}"
            b.add("KPI", "강건성", A, f"12f 2011-07~2024-10, {cost}: {name} − 항상 매수(%p)", "select", s12f,
                  f"json:{v}/diff_vs_always_buy_pp", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1",
                  f"json:{v}/nonoverlap_blocks", text=f"json:{v}/reading", note="n은 겹치지 않는 24개월 블록 수")  # fmt: skip
            b.add(
                "KPI",
                "강건성",
                A,
                f"12f 2011-07~2024-10, {cost}: {name} 매수 비율",
                "select",
                s12f,
                f"json:{v}/buy_share",
            )
    for rule, name in (("R0_always_buy", "항상 매수"), ("R2_fixed_threshold", "통념(임계 고정)"),
                       ("R2_updating_threshold", "통념(임계 갱신)"), ("R4_warning", "경고 신호")):  # fmt: skip
        v = f"equity_C1_e0.3/{rule}"
        b.add(
            "KPI",
            "강건성",
            A,
            f"12f 자기자본 30%, {name}: 손해 확률(매수한 것 중)",
            "select",
            s12f,
            f"json:{v}/loss_probability_among_buys",
        )
        b.add(
            "KPI",
            "강건성",
            A,
            f"12f 자기자본 30%, {name}: 손해 확률(전체)",
            "select",
            s12f,
            f"json:{v}/loss_probability_all",
        )
        b.add(
            "KPI",
            "강건성",
            A,
            f"12f 자기자본 30%, {name}: 순이득 하위 10%(가격 대비 %p, 전체)",
            "select",
            s12f,
            f"json:{v}/p10_net_gain_pp_all",
        )
    path = b.roots["select"] / s12f
    years = _load(path)["loss_by_year"] if path.exists() else []
    for i, r in enumerate(years):
        b.add("KPI", "강건성", A, f"12f {r['purchase_year']}년 매수: 전세보다 손해인 구·월 비율(C1)", "select", s12f,
              f"json:loss_by_year/{i}/loss_share_C1", n=f"json:loss_by_year/{i}/rows")  # fmt: skip


def supplement12(b: Builder) -> None:
    """Rows for 보충 12 and its addendum, read from this command's own outputs."""
    scope = "all_2014-01_2024-10"
    names = {"R0_always_buy": "항상 매수", "R1_always_wait": "항상 대기", "R2_fixed_threshold": "통념(임계 고정)",
             "R2_updating_threshold": "통념(임계 갱신)", "R4_warning": "경고 신호"}  # fmt: skip
    s = "12g_equity_share/result.json"
    for e in ("0.3", "0.4", "0.5", "0.6"):
        for rule in ("R0_always_buy", "R2_updating_threshold", "R4_warning"):
            v = f"results/{scope}/{e}/{rule}"
            b.add("KPI", "강건성", A, f"12g 자기자본 {e}, {names[rule]}: 평균 자기자본 수익률(%)", "select", s,
                  f"json:{v}/mean_equity_return_pct", n=f"json:{v}/rows")  # fmt: skip
            if rule != "R0_always_buy":
                b.add("KPI", "강건성", A, f"12g 자기자본 {e}, {names[rule]} − 항상 매수(자기자본 대비 %)", "select", s,
                      f"json:{v}/diff_vs_always_buy_equity_pct", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1")  # fmt: skip
    s = "12h_rate_path/result.json"
    for cost in ("C1_가", "C1_나", "C1_다_1", "C1_다_2"):
        for rule in ("R2_fixed_threshold", "R2_updating_threshold", "R4_warning"):
            v = f"results/{cost}/{rule}"
            b.add("KPI", "강건성", A, f"12h 비용 {cost}: {names[rule]} − 항상 매수(%p)", "select", s,
                  f"json:{v}/diff_vs_always_buy_pp", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1", f"json:{v}/rows",
                  text=f"json:{v}/reading")  # fmt: skip
    s = "12i_symmetric_regret/result.json"
    path = b.roots["select"] / s
    for i, r in enumerate(_load(path)["rows"] if path.exists() else []):
        v = f"rows/{i}"
        b.add("KPI", "강건성", A, f"12i {r['sample']}, {names[r['rule']]}: 평균 후회(%p)", "select", s,
              f"json:{v}/mean_regret_pp", n=f"json:{v}/rows")  # fmt: skip
        if r["rule"] != "R0_always_buy":
            b.add("KPI", "강건성", A, f"12i {r['sample']}, {names[r['rule']]} − 항상 매수: 평균 후회 차이(%p)", "select", s,
                  f"json:{v}/diff_mean_regret_vs_always_buy_pp", f"json:{v}/ci_lo", f"json:{v}/ci_hi")  # fmt: skip
    s = "06p_rq1_mde/result.json"
    for run in ("06_dictionary_2014", "06x_ax_2011"):
        v = f"results/{run}"
        for key, label in (("mde_pp", "탐지 가능한 최소 차이(%p)"), ("bootstrap_se_pp", "블록 부트스트랩 표준오차(%p)"),
                           ("observed_difference_pp", "관측 차이(%p)"), ("mean_24m_change_pp", "24개월 평균 변동률(%)")):  # fmt: skip
            b.add("RQ1", "강건성", A, f"06p {run}: {label}", "select", s, f"json:{v}/{key}")
    s = "06q_12j_few_block_intervals/result.json"
    path = b.roots["select"] / s
    for name in _load(path)["results"] if path.exists() else {}:
        v = f"results/{name}"
        question = "RQ1" if name.startswith("06") else "KPI"
        b.add(question, "강건성", A, f"06q·12j {name}: Ibragimov–Müller q=5 구간", "select", s, f"json:{v}/estimate",
              f"json:{v}/im/5/ci_95/0", f"json:{v}/im/5/ci_95/1", note="추정치는 전체 표본 값, 구간은 5개 연속 구간의 t(4) 구간")  # fmt: skip
        b.add(question, "강건성", A, f"06q·12j {name}: 기존 24개월 블록 구간", "select", s, f"json:{v}/estimate",
              f"json:{v}/published_block24_ci/0", f"json:{v}/published_block24_ci/1")  # fmt: skip
    s = "12k_random_abstention/result.json"
    path = b.roots["select"] / s
    for name in _load(path)["results"] if path.exists() else {}:
        v = f"results/{name}"
        b.add(
            "KPI",
            "강건성",
            A,
            f"12k {name}: 같은 매수 비율 무작위 대기의 기대 평균(%p)",
            "select",
            s,
            f"json:{v}/expected_mean_net_gain_pp",
        )
        b.add(
            "KPI",
            "강건성",
            A,
            f"12k {name}: 규칙의 실제 평균(%p)",
            "select",
            s,
            f"json:{v}/actual_mean_net_gain_pp",
        )
        b.add("KPI", "강건성", A, f"12k {name}: 매수 달 − 대기 달 평균 순이득 차(%p), IM q=5", "select", s,
              f"json:{v}/conditional_difference/estimate", f"json:{v}/conditional_difference/im/5/ci_95/0",
              f"json:{v}/conditional_difference/im/5/ci_95/1")  # fmt: skip
    s = "10g_skill_scores/result.json"
    path = b.roots["select"] / s
    for i, r in enumerate(_load(path)["rows"] if path.exists() else []):
        b.add("RQ2", "강건성", A, f"10g {r['design']} {r['model']} {r['feature_group']}: 기술 점수(1 − MAE/과거 평균 MAE)", "select", s,
              f"json:rows/{i}/skill")  # fmt: skip
    s = "13x_measures_vs_humans/result.json"
    b.add(
        "측정",
        "보완",
        A,
        "13x 16단어 사전: 점수가 매겨진 제목 비율",
        "select",
        s,
        "json:dictionary/scored_share",
        n="json:dictionary/titles",
    )
    for who in ("labeller_1", "labeller_2", "agreed"):
        v = f"dictionary/vs_{who}"
        b.add(
            "측정",
            "보완",
            A,
            f"13x 16단어 사전 대 {who}: 정확도(점수 있는 제목)",
            "select",
            s,
            f"json:{v}/accuracy",
            n=f"json:{v}/n",
        )
        b.add(
            "측정",
            "보완",
            A,
            f"13x 16단어 사전 대 {who}: κ",
            "select",
            s,
            f"json:{v}/cohen_kappa",
            n=f"json:{v}/n",
        )
    for who in ("agreed", "labeller_1"):
        v = f"simulation/{who}"
        b.add("측정", "보완", A, f"13x 월 지수 신뢰도 시뮬레이션({who}): 참·측정 지수 상관(중앙값, 95%)", "select", s,
              f"json:{v}/correlation_q025_median_q975/1", f"json:{v}/correlation_q025_median_q975/0",
              f"json:{v}/correlation_q025_median_q975/2", f"json:{v}/months")  # fmt: skip
        b.add("측정", "보완", A, f"13x 월 지수 신뢰도 시뮬레이션({who}): 감쇠 기울기(중앙값, 95%)", "select", s,
              f"json:{v}/attenuation_slope_q025_median_q975/1", f"json:{v}/attenuation_slope_q025_median_q975/0",
              f"json:{v}/attenuation_slope_q025_median_q975/2")  # fmt: skip
    s = "13y_weighted_kappa/result.json"
    for pair in (
        "classifier_vs_labeller_1",
        "classifier_vs_labeller_2",
        "classifier_vs_agreed",
        "labeller_1_vs_labeller_2",
    ):
        v = f"results/{pair}"
        b.add("측정", "보완", A, f"13y {pair}: 모집단 가중 κ", "select", s, f"json:{v}/kappa_population_weighted",
              f"json:{v}/ci_95/0", f"json:{v}/ci_95/1", f"json:{v}/n")  # fmt: skip
    b.add("측정", "보완", A, "13y 사람 대 AI 라벨 κ", "select", s, text="json:ai_labels/status")


def v2_carried(b: Builder) -> None:
    """Already computed study-v2 results carried without recomputation (보충 12 item 7, addendum item 11)."""
    s = "public_artifacts/current/study_v2.json"
    study = _load(b.roots["repo"] / s)
    q, r = "RQ2", "보완(연구 v2, 옮김)"

    def comp(label, path, q_key="bh_q", diff="diff_b_minus_a_pp"):
        b.add(q, r, A, label, "repo", s, f"json:{path}/{diff}", f"json:{path}/ci_95/0", f"json:{path}/ci_95/1",
              text=f"json:{path}/{q_key}" if q_key else None)  # fmt: skip

    for i, c in enumerate(study["robustness"]["comparisons"]):
        comp(
            f"§8 시점 강건성 {c['check']} h={c['horizon']} {c['b']} − {c['a']} (판정 칸 = BH q)",
            f"robustness/comparisons/{i}",
        )
    for name, path in (
        ("Q1 h=1", "primary/Q1"),
        ("Q2 h=1", "primary/Q2"),
        ("C2 2016–2019 h=3", "replication/confirmatory/C2"),
    ):
        b.add(q, r, A, f"사전 지정 Clark–West, {name}: 통계량", "repo", s, f"json:{path}/clark_west/statistic",
              text=f"json:{path}/clark_west/p_value")  # fmt: skip
    b.add(
        q,
        r,
        A,
        "사전 검정력: 탐지 가능한 최소 MAE 차이(%p)",
        "repo",
        s,
        "json:power/mde_mae_difference_pp",
        n="json:power/months",
    )
    tests = study["excerpt"]["v2"]
    for name in ("§8 R1 N+ − F+ h=1", "§8 R2 N_r2 − F h=1", "§8 R1 N+ − F+ h=3", "weekly Q2"):
        i = find_index(tests, test=name)
        b.add(q, r, A, f"딥러닝 제목+발췌(D): {name} (판정 칸 = BH q)", "repo", s, f"json:excerpt/v2/{i}/D/diff",
              f"json:excerpt/v2/{i}/D/ci_95/0", f"json:excerpt/v2/{i}/D/ci_95/1", text=f"json:excerpt/v2/{i}/D/bh_q")  # fmt: skip
    for i, c in enumerate(study["extensions"]["q2"]["indexes"]["dl"]["comparisons"]):
        comp(
            f"§9.4 딥러닝 제목 지수 h={c['horizon']} {c['b']} − {c['a']} (판정 칸 = BH q)",
            f"extensions/q2/indexes/dl/comparisons/{i}",
        )
    i = find_index(study["weekly"]["comparisons"], question="Q2")
    comp("주간 4주 뉴스 증분 N − F (판정 칸 = BH q)", f"weekly/comparisons/{i}")
    for variant in ("before_reference_narrow", "before_reference_wide"):
        rows = study["extensions"]["weekly_timing"]["variants"][variant]
        i = find_index(rows, question="Q2")
        comp(f"§9.4 주간 조사기준일 이전 기사만, {variant}, N − F (판정 칸 = BH q, 있을 때)",
             f"extensions/weekly_timing/variants/{variant}/{i}", q_key="bh_q" if "bh_q" in rows[i] else None)  # fmt: skip


def supplement13(b: Builder) -> None:
    """Rows for 보충 13: v2 news comparisons with non-LLM indices, next to the classifier index."""
    s = "13z_nonllm_news/result.json"
    path = b.roots["select"] / s
    if not path.exists():
        b.add("RQ2", "대표(기획안 규칙)", A, "13z", "select", s)
        return
    data = _load(path)
    labels = {"dictionary": "16단어 사전 지수", "sopmi": "SO-PMI 지수"}
    for name, label in labels.items():
        v = f"coverage/{name}"
        b.add("RQ2", "대표(기획안 규칙)", A, f"13z {label}: 점수가 매겨진 기사 비율", "select", s, f"json:{v}/titles_scored_share",
              n=f"json:{v}/articles")  # fmt: skip
        b.add("RQ2", "대표(기획안 규칙)", A, f"13z {label}: 서울 대체 구·월 비율", "select", s,
              f"json:{v}/district_months_seoul_fallback_share")  # fmt: skip
        b.add("RQ2", "대표(기획안 규칙)", A, f"13z {label}: 점수 매긴 제목이 없는 달 수", "select", s,
              f"json:{v}/months_without_scored_title", n=f"json:{v}/months")  # fmt: skip
    for i, r in enumerate(data["results"]):
        v = f"results/{i}"
        b.add("RQ2", "대표(기획안 규칙)", A, f"13z {labels[r['index']]}: {r['check']} {r['b']} − {r['a']} h={r['horizon']} (판정 칸 = BH q, 6개)",
              "select", s, f"json:{v}/diff_b_minus_a", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1", f"json:{v}/months",
              text=f"json:{v}/bh_q")  # fmt: skip
    for i, r in enumerate(data["classifier_reference"]):
        v = f"classifier_reference/{i}"
        b.add("RQ2", "참고(기획안 규칙상 쓰지 않았어야 할 측정)", A,
              f"13z 분류기 지수(LLM 라벨 학습): {r['check']} {r['b']} − {r['a']} h={r['horizon']} (판정 칸 = 원래 v2의 홀름 또는 BH)",
              "select", s, f"json:{v}/diff_b_minus_a", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1", f"json:{v}/months",
              text=f"json:{v}/stored_bh_or_holm")  # fmt: skip
    for i, _ in enumerate(data["status"]):
        b.add(
            "RQ2",
            "대표(기획안 규칙)",
            A,
            "13z 계산 불가",
            "select",
            s,
            text=f"json:status/{i}/status",
        )


def build(roots: dict[str, Path]) -> tuple[dict, pd.DataFrame, str]:
    _cache.clear()
    b = Builder(roots)
    for part in (
        rq1,
        rq2,
        rq3,
        kpi,
        supplement10,
        supplement11,
        supplement12,
        v2_carried,
        supplement13,
    ):
        part(b)
    table = pd.DataFrame(b.rows, columns=COLUMNS)
    absent = [p for p in ABSENT_C_OUTPUTS if not (roots["m"] / p).exists()]
    result = {
        "rule": "각 분석이 남긴 결과 파일의 값을 그대로 읽습니다(다시 계산하지 않음). 행마다 출처 파일과 읽은 위치(key)를 적었습니다.",
        "roots": ROOT_LABELS,
        "analyses": list(ANALYSES.values()),
        "rows": len(table),
        "sources_not_found": b.missing,
        "notes": [
            "RQ1: 방향·사건연구 분석의 2020년 이후 4개월 결과는 지수와 시차를 결과를 본 뒤 골랐으므로 대표·보완에서 뺐습니다(보충 9).",
            "RQ2 기획안 원안(24개월)은 겹치지 않는 블록이 1개라 판정 기준을 계산할 수 없다는 사실로만 씁니다.",
            "RQ3 강건성: 11단계 출력의 '유형이 달라진 구 16개'는 번호를 그대로 비교한 값이라 쓰지 않고, 번호를 맞춘 cluster_match 값을 씁니다.",
            "KPI: 12c L=1 값이 인용하는 값이고, 12b 값은 '신호를 같은 달 가격으로 만든 원 계산'입니다.",
            f"{C}의 결과 파일 중 {', '.join(absent) if absent else '(없음)'}은 그 폴더에 입력 자료가 없어 실행할 수 없으므로 실행하지 않았습니다(보충 9 추가).",
        ],
    }  # fmt: skip
    return result, table, markdown(table, result)


def _num(v) -> str:
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "—"
    return f"{v:,.4g}" if isinstance(v, float) else str(v)


def markdown(table: pd.DataFrame, result: dict) -> str:
    lines = [
        "# 질문별 선정 결과 (보충 9)",
        "",
        "사후·탐색적 정리입니다. 세 분석을 같은 비중으로 놓고 질문마다 고른 대표·보완 숫자를 각 분석의 결과 파일에서 그대로 읽었습니다.",
        "",
    ]
    lines += [f"- {n}" for n in result["notes"]]
    for q, part in table.groupby("question", sort=False):
        lines += [
            "",
            f"## {q}",
            "",
            "| 역할 | 분석 | 값 | 추정 [구간] | n | 판정·상태 | 출처 |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in part.itertuples():
            ci = f" [{_num(r.lo)}, {_num(r.hi)}]" if r.lo is not None and not pd.isna(r.lo) else ""
            text = "" if r.value_text is None or pd.isna(r.value_text) else str(r.value_text)
            lines.append(
                f"| {r.role} | {r.analysis} | {r.quantity} | {_num(r.estimate)}{ci} | {_num(r.n)} | {text} | {ROOT_LABELS[r.root]}: `{r.source}` |"
            )
        if q == "RQ3":
            c = part[part.quantity.str.startswith("사건연구 차이의 짝 − 구 중위가")]
            out = [
                q2.split("k=")[-1]
                for q2, lo, hi in zip(c.quantity, c.lo, c.hi, strict=True)
                if lo > 0 or hi < 0
            ]
            lines += [
                "",
                f"- 표에서 읽음: 짝 − 구 중위가(C − A) 구간이 0을 벗어난 시차 k = {', '.join(out) if out else '없음'}.",
            ]
    if result["sources_not_found"]:
        lines += ["", "## 찾지 못한 출처", ""] + [
            f"- {m['question']} {m['quantity']}: {m['source']}" for m in result["sources_not_found"]
        ]
    return "\n".join(lines) + "\n"
