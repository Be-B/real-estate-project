"""Build results/selected.csv, results/selected.md and results/selected.json from result files in this repository.

    python analysis/build_results.py

Every number is read from a result file inside this repository (no recomputation). Each row records the
file (``source``, a path from the repository root) and the key used to read the value, so
``analysis/test_build_results.py`` can re-read each one.

The first 139 rows are a port of the question-by-question selection (supplement 9, ``selected`` step in
``projects/integrated-term-project/src/housing_workbench/select/selected.py``); their values and keys equal
that step's output, kept in ``results/source/integrated-term-project/select-v1/selected_owner.csv``. The final
arrangement (record ``## 17``) moved some of those rows to another question or role; ``RELABEL`` lists every
such move. Rows after the first 139 were added here: the corrected computations, every cell of the 6-month
auxiliary comparison in 10_rq2, the news-only one-variable model, the dropped 2020-window result, the
YouTube + news ensemble, and the work outside the four questions.

Only pandas and the standard library are used; no project package is imported.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results"

# where the source files are, from the repository root
PR = "results/source/integrated-term-project/proposal-run-v1"  # proposal-run steps (aggregate copies)
SEL = "results/source/integrated-term-project/select-v1"  # supplement 9 corrections (aggregate copies)
SEL2 = "results/source/integrated-term-project/select-v2"  # plan supplement 10 (aggregate copies)
SEL3 = "results/source/integrated-term-project/select-v3"  # plan supplement 11 (aggregate copies)
SEL4 = "results/source/integrated-term-project/select-v4"  # plan supplement 12 (aggregate copies)
SEL5 = "results/source/integrated-term-project/select-v5"  # plan supplements 13 and 14 (aggregate copies)
LLMK = "results/source/integrated-term-project/llm-kappa"  # supplement 13 addendum: human vs LLM labels
HUMAN = "results/source/integrated-term-project/human-labels"  # study v2 §12.5 kit, two human labellers
SELM = "results/source/integrated-term-project/select-m-v1"  # 14_gu24.py run (aggregate copies)
NSI = "results/source/integrated-term-project/nsi-validation-v1"  # part 2 validation (aggregate copies)
NB02 = "results/notebook02_executed"
ITP = "projects/integrated-term-project"
APT = "projects/apt-price-direction"
MSK = "projects/mskim-ongoing"

A, B, C = "기획안 재현 분석", "매수 손해 패턴 분석", "방향·사건연구 분석"
COLUMNS = ["question", "role", "analysis", "quantity", "estimate", "lo", "hi", "n", "value_text",
           "source", "key_estimate", "key_lo", "key_hi", "key_n", "key_text", "note"]  # fmt: skip
ABSENT_C_OUTPUTS = ["poc/out/gu24", "poc/out/direction", "poc/out/horizons", "poc/results.txt"]
N_PORTED = 139


def _relabel(row: dict) -> tuple[str, str] | None:
    """Final arrangement (record ## 17) for ported rows: (question, role) or None if unchanged."""
    q = row["quantity"]
    if row["question"] == "RQ3" and (q.startswith("사건연구 차이의 짝 − 구 중위가") or ", ax 지수, k=4 상승 − 하락 우세 차이" in q):
        return "RQ1", "보완(가격 측정)"  # 17-1, 17-3: price-measurement sensitivity belongs to RQ1
    if row["source"] == f"{APT}/outputs/loss_pattern/loss_by_year.csv":
        return "KPI", "공동 대표"  # 17-4: the loss-pattern analysis's 2011-2024 table is a co-headline
    if row["role"] == "대표(사전 지정 KPI)":
        return "KPI", "대표(기획안에서 미리 정한 KPI)"  # wording: only the v2 protocol is called pre-registered
    return None


RELABEL_RULES = [
    "RQ3 보완의 가격 측정 민감도 행(짝 − 구 중위가, k=4 두 측정) → RQ1 보완(가격 측정)",
    "KPI 보완의 매수 연도별 손해 비율 행 → KPI 공동 대표",
    "역할 이름 '대표(사전 지정 KPI)' → '대표(기획안에서 미리 정한 KPI)' (용어 통일)",
]

_cache: dict = {}


def _load(path: Path):
    if path not in _cache:
        if path.suffix == ".json":
            _cache[path] = json.loads(path.read_text(encoding="utf-8"))
        elif path.suffix == ".csv":
            _cache[path] = pd.read_csv(path, encoding="utf-8-sig")
        else:
            _cache[path] = path.read_text(encoding="utf-8")
    return _cache[path]


def _mask(data: pd.DataFrame, where: str) -> pd.Series:
    mask = pd.Series(True, index=data.index)
    for cond in where.split(";") if where else []:
        col, val = cond.split("=", 1)
        mask &= data[col].astype(str).eq(val)
    return mask


def lookup(source: str, key: str | None):
    """Key forms:
    ``json:a/b/0/c``               dict keys and list indices
    ``csv:col=val;col=val|column``  the one matching row
    ``count:col=val;...|column<x``  number of matching rows with column < x (``|*``: all matching rows)
    ``re:pattern``                 regular expression on a text file; matched groups joined by ", "
    """
    if not key:
        return None
    data = _load(REPO / source)
    kind, spec = key.split(":", 1)
    if kind == "json":
        value = data
        for token in spec.split("/"):
            if value is None:  # e.g. an interval recorded as null (too few blocks)
                return None
            value = value[int(token)] if isinstance(value, list) else value[token]
        return value
    if kind == "re":
        match = re.search(spec, data)
        if match is None:
            raise KeyError(f"{source} {key}: 일치 없음")
        return ", ".join(match.groups())
    where, column = spec.rsplit("|", 1)
    mask = _mask(data, where)
    if kind == "count":
        if column == "*":
            return int(mask.sum())
        col, limit = column.split("<", 1)
        return int((data.loc[mask, col] < float(limit)).sum())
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
    def __init__(self):
        self.rows, self.missing = [], []

    def add(self, question, role, analysis, quantity, source, est=None, lo=None, hi=None, n=None, text=None, note=""):
        if not (REPO / source).exists():
            self.missing.append({"question": question, "quantity": quantity, "source": source})
            return
        get = lambda k: lookup(source, k)  # noqa: E731
        self.rows.append({"question": question, "role": role, "analysis": analysis, "quantity": quantity,
                          "estimate": get(est), "lo": get(lo), "hi": get(hi), "n": get(n), "value_text": get(text),
                          "source": source, "key_estimate": est, "key_lo": lo, "key_hi": hi, "key_n": n,
                          "key_text": text, "note": note})  # fmt: skip


# ---------------------------------------------------------------- port of select/selected.py (139 rows)


def rq1(b: Builder) -> None:
    s = f"{PR}/06_rq1/result.json"
    q, r = "RQ1", "대표"
    b.add(q, r, A, "낙관 달의 24개월 뒤 변동률 평균(%)", s, "json:positive_mean_pct", n="json:positive_months")
    b.add(q, r, A, "비관 달의 24개월 뒤 변동률 평균(%)", s, "json:negative_mean_pct", n="json:negative_months")
    b.add(q, r, A, "낙관 − 비관(%p), 24개월 블록 구간", s, "json:difference_pp", "json:block_ci_95/0",
          "json:block_ci_95/1", "json:available_months")  # fmt: skip
    b.add(q, r, A, "Welch t 검정 p(독립 가정)", s, "json:welch_p_naive")
    b.add(q, r, A, "Cohen's d", s, "json:cohens_d")
    b.add(q, r, A, "겹치지 않는 24개월 블록 수", s, "json:effective_nonoverlap_blocks")
    r = "보완"
    for index in ("rule", "ax"):
        sel = f"window=full;index={index};rule=sign;k=12"
        b.add(q, r, C, f"뉴스 {index} 지수, 상승 − 하락 우세 달 뒤 12개월 변동률 차이(%p), 2007-01~2025-09 기준월",
              f"{MSK}/poc/out/lag2007/event_study_intervals.csv", f"csv:{sel};block=12;metric=diff|estimate",
              f"csv:{sel};block=12;metric=diff|lo", f"csv:{sel};block=12;metric=diff|hi",
              note="구간: 12개월 순환 블록 부트스트랩")  # fmt: skip
        b.add(q, r, C, f"뉴스 {index} 지수, 상승 우세 달 수", f"{MSK}/poc/out/lag2007/event_study.csv", f"csv:{sel}|up_n")
        b.add(q, r, C, f"뉴스 {index} 지수, 하락 우세 달 수", f"{MSK}/poc/out/lag2007/event_study.csv", f"csv:{sel}|down_n")
        b.add(q, r, C, f"뉴스 {index} 지수, 균형 일치율과 판정(k = 12)", f"{MSK}/poc/out/lag2007/verdicts.csv",
              f"csv:{sel}|agree_balanced", f"csv:{sel}|agree_balanced_lo", f"csv:{sel}|agree_balanced_hi",
              text=f"csv:{sel}|verdict")  # fmt: skip
        b.add(q, r, C, f"뉴스 {index} 지수, Bonferroni(36개) 판정(k = 12)", f"{MSK}/poc/out/lag2007/verdicts.csv",
              text=f"csv:{sel}|verdict_bonf36")  # fmt: skip
        sel2 = f"window=full;signal={index};price=C;k=12"
        b.add(q, r, C, f"같은 단지·면적 짝 가격, 뉴스 {index} 지수, 12개월 변동률 차이(%p)",
              f"{MSK}/poc/out/matched2007/intervals_by_price.csv", f"csv:{sel2};metric=diff|estimate",
              f"csv:{sel2};metric=diff|lo", f"csv:{sel2};metric=diff|hi")  # fmt: skip
        b.add(q, r, C, f"같은 단지·면적 짝 가격, 뉴스 {index} 지수, 달별 최소 구 수와 판정",
              f"{MSK}/poc/out/matched2007/event_study_by_price.csv", f"csv:{sel2}|min_districts", text=f"csv:{sel2}|verdict")  # fmt: skip


def rq2(b: Builder) -> None:
    s = f"{ITP}/public_artifacts/current/study_v2.json"
    study = _load(REPO / s)
    q, r = "RQ2", "대표"

    def comparison(label, path, note=""):
        b.add(q, r, A, f"{label}: MAE(비교 기준, %p)", s, f"json:{path}/mae_a_pp", n=f"json:{path}/months")
        b.add(q, r, A, f"{label}: MAE(뉴스·설문 추가, %p)", s, f"json:{path}/mae_b_pp")
        b.add(q, r, A, f"{label}: 차이(%p)", s, f"json:{path}/diff_b_minus_a_pp", f"json:{path}/ci_95/0",
              f"json:{path}/ci_95/1", f"json:{path}/months", note=note)  # fmt: skip

    comparison("Q2 h=1 뉴스 증분(N − F)", "primary/Q2")
    b.add(q, r, A, "Q2 h=1 Holm 보정 p", s, "json:primary/Q2/holm_p")
    rob = study["robustness"]["comparisons"]
    for h in (1, 3):
        for bb in ("N+", "S+"):
            i = find_index(rob, check="R1", horizon=h, b=bb, a="F+")
            comparison(f"§8 시점 통제 R1 h={h} ({bb} − F+)", f"robustness/comparisons/{i}")
            b.add(q, r, A, f"§8 시점 통제 R1 h={h} ({bb} − F+) BH q", s, f"json:robustness/comparisons/{i}/bh_q")
    i = find_index(study["secondary"], question="Q2b", horizon=1, model="ridge")
    comparison("Q2b h=1 설문 위 뉴스(SN − S)", f"secondary/{i}")
    b.add(q, r, A, "Q2b h=1 BH q", s, f"json:secondary/{i}/bh_q")
    comparison("재현 창 2016–2019 설문 h=3 (S+ − F+, C2)", "replication/confirmatory/C2")
    b.add(q, r, A, "재현 창 C2 Holm 보정 p", s, "json:replication/confirmatory/C2/holm_p")
    s10 = f"{PR}/10_rq2/result.json"
    hold = _load(REPO / s10)["holdout"]
    r = "기획안 원안"
    for model, group in (("과거 평균", "baseline"), ("XGBoost", "B0"), ("XGBoost", "B1")):
        i = find_index(hold["metrics"], model=model, feature_group=group)
        b.add(q, r, A, f"24개월 시험 MAE(%p), {model} {group}", s10, f"json:holdout/metrics/{i}/mae_pp",
              n=f"json:holdout/metrics/{i}/n_test")  # fmt: skip
    i = find_index(hold["paired_block_bootstrap"]["comparisons"], model="XGBoost", feature_group="B1")
    p = f"holdout/paired_block_bootstrap/comparisons/{i}"
    b.add(q, r, A, "XGBoost +뉴스 − 기준 오차 차이(%p)", s10, f"json:{p}/mean_error_difference_pp",
          n=f"json:{p}/effective_nonoverlap_blocks", text=f"json:{p}/status",
          note="n은 겹치지 않는 24개월 블록 수(1개라 구간과 판정 기준을 계산할 수 없음)")  # fmt: skip
    r = "참고"
    for h in (1, 3, 6, 12):
        sel = f"h={h};model=L2 로지스틱;variant=뉴스 제외"
        b.add(q, r, C, f"뉴스를 뺀 방향 분류 균형정확도 − 전체(h={h})", f"{MSK}/poc/out/ds_supplement/ablation_drop_group.csv",
              f"csv:{sel}|delta", f"csv:{sel}|lo", f"csv:{sel}|hi", f"csv:{sel}|months")  # fmt: skip


def rq3(b: Builder) -> None:
    s = f"{ITP}/public_artifacts/current/plan_tests.json"
    runs = _load(REPO / s)["rq3"]["runs"]
    q, r = "RQ3", "민감도(군집 2014~2021, 결과 기간과 겹침)"  # 2026-12-14: 기획안 3.3에 따라 주 결과는 11단계
    p = "rq3/runs/0"
    b.add(q, r, A, "부록 C 상호작용 결합 Wald χ²(자유도 2)", s, f"json:{p}/joint_wald/statistic", n=f"json:{p}/sample/rows")
    b.add(q, r, A, "부록 C 결합 Wald p", s, f"json:{p}/joint_wald/p_value", n=f"json:{p}/sample/months")
    b.add(q, r, A, "서울 전체 논조로 대체한 구·월 비율", s, f"json:{p}/sample/seoul_fallback_share")
    for i, slope in enumerate(runs[0]["news_tone_slopes"]):
        b.add(q, r, A, f"뉴스 논조 기울기, {slope['cluster_name']}", s, f"json:{p}/news_tone_slopes/{i}/news_tone_slope",
              f"json:{p}/news_tone_slopes/{i}/ci_95/0", f"json:{p}/news_tone_slopes/{i}/ci_95/1",
              f"json:{p}/news_tone_slopes/{i}/rows")  # fmt: skip
    for i, run in enumerate(runs[1:], start=1):
        b.add(q, "민감도(부록 C 측정·기한)", A, f"결합 Wald p, {run['measure']} {run['horizon_months']}개월", s,
              f"json:rq3/runs/{i}/joint_wald/p_value", n=f"json:rq3/runs/{i}/sample/rows")  # fmt: skip
    s11 = f"{PR}/11_rq3_segments/result.json"
    r = "대표(기획안 3.3: 구 유형은 학습 구간으로만)"
    b.add(q, r, A, "군집 기간을 2019-11로 바꾼 결합 Wald p(11단계)", s11, "json:rq3/joint_wald/p_value", n="json:rq3/sample/rows")
    b.add(q, r, A, "11단계 결합 Wald χ²", s11, "json:rq3/joint_wald/statistic")
    sc = f"{SEL}/cluster_match/result.json"
    r = "강건성"
    b.add(q, r, A, "두 군집 배정에서 번호를 맞춘 뒤 유형이 달라진 구 수", sc, "json:districts_differing_after_matching",
          n="json:districts")  # fmt: skip
    b.add(q, r, A, "두 군집 배정의 ARI", sc, "json:adjusted_rand_index")
    r = "보완"
    for k in range(1, 13):
        sel = f"window=full;signal=ax;contrast=C-A;k={k}"
        b.add(q, r, C, f"사건연구 차이의 짝 − 구 중위가(C − A), ax 지수, k={k}", f"{MSK}/poc/out/matched2007/price_contrasts.csv",
              f"csv:{sel}|estimate", f"csv:{sel}|lo", f"csv:{sel}|hi")  # fmt: skip
    for price, label in (("A", "구 중위가"), ("C", "같은 단지·면적 짝")):
        sel = f"window=full;signal=ax;price={price};k=4;metric=diff"
        b.add(q, r, C, f"{label}, ax 지수, k=4 상승 − 하락 우세 차이(%p)", f"{MSK}/poc/out/matched2007/intervals_by_price.csv",
              f"csv:{sel}|estimate", f"csv:{sel}|lo", f"csv:{sel}|hi")  # fmt: skip


def kpi(b: Builder) -> None:
    q = "KPI"
    s12b = f"{PR}/12b_rule_comparison/result.json"
    s12c = f"{SEL}/12c_rules_lagged/result.json"
    for scope in ("all_2014-01_2024-10", "holdout_2022-01_2024-10"):
        for cost in ("C1", "S1", "S2"):
            for src, prefix, label in ((s12b, f"scopes/{scope}", "12b(신호 = 같은 달 가격)"),
                                       (s12c, f"results/1/{scope}", "12c L=1(신호 한 달 앞)")):  # fmt: skip
                base = f"{prefix}/costs/{cost}/rules"
                b.add(q, "대표", A, f"{label}, {scope}, {cost}: 항상 매수 평균 순이득(%p)", src,
                      f"json:{base}/R0/mean_net_gain_pp", n=f"json:{base}/R0/rows")  # fmt: skip
                for rule, name in (("R2", "통념"), ("R4", "경고 신호")):
                    v = f"{base}/{rule}/vs_always_buy"
                    b.add(q, "대표", A, f"{label}, {scope}, {cost}: {name} − 항상 매수(%p)", src,
                          f"json:{v}/mean_difference_pp", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1",
                          f"json:{base}/{rule}/rows", text=f"json:{v}/status")  # fmt: skip
    s12 = f"{PR}/12_decision/result.json"
    models = _load(REPO / s12)["scopes"]["holdout"]["models"]
    i = find_index(models, model="XGBoost", feature_group="B1")
    m = f"scopes/holdout/models/{i}"
    r = "대표(사전 지정 KPI)"  # renamed by _relabel; kept here so the ported rows match the original output
    b.add(q, r, A, "XGBoost +뉴스 매수 신호 정밀도(시험 2022-01~2024-10)", s12, f"json:{m}/precision", n=f"json:{m}/buy_signals")
    b.add(q, r, A, "XGBoost +뉴스 실현 평균 이득(%p)", s12, f"json:{m}/mean_realized_advantage_pp", n=f"json:{m}/n")
    b.add(q, r, A, "통념 규칙 매수 신호 정밀도", s12, "json:scopes/holdout/conventional/precision",
          n="json:scopes/holdout/conventional/buy_signals")  # fmt: skip
    b.add(q, r, A, "모델 − 통념 실현 이득 차이(%p)", s12, "json:scopes/holdout/primary_comparison/mean_advantage_difference_pp",
          n="json:scopes/holdout/primary_comparison/effective_nonoverlap_blocks", text="json:scopes/holdout/primary_comparison/status",
          note="n은 겹치지 않는 24개월 블록 수")  # fmt: skip
    src = f"{APT}/outputs/loss_pattern/loss_by_year.csv"
    for y in _load(REPO / src)["ym"]:
        b.add(q, "보완", B, f"{y}년 매수: 전세보다 손해인 구·월 비율(%)", src, f"csv:ym={y}|손해비율", n=f"csv:ym={y}|n")


# ---------------------------------------------------------------- rows added in this repository


def corrected(b: Builder) -> None:
    """Supplement 9 corrections and addendum 2 (post hoc, exploratory)."""
    r = "고친 계산"
    s = f"{SEL}/b_own_data/result.json"
    nb = f"{NB02}/rerun_summary.json"
    i = find_index(_load(REPO / nb)["a_readme_vs_rerun"], item="H1 차이(%p)")
    j = find_index(_load(REPO / nb)["a_readme_vs_rerun"], item="H1 95% CI")
    b.add("KPI", r, B, "H1 전세가율 높은 쪽 − 낮은 쪽, 24개월 뒤 변동률(%p), 행 단위(README 방식) 재실행 값", nb,
          text=f"json:a_readme_vs_rerun/{i}/rerun", note="통념 규칙의 전제; 구간은 다음 행의 value_text")  # fmt: skip
    b.add("KPI", r, B, "H1 행 단위 95% 구간(재실행)", nb, text=f"json:a_readme_vs_rerun/{j}/rerun")
    p = "c_dependence_robust/H1"
    b.add("KPI", r, B, "H1 월 단위 블록 부트스트랩(기준 값)", nb, f"json:{p}/difference_a_minus_b", f"json:{p}/bootstrap_ci_95/0",
          f"json:{p}/bootstrap_ci_95/1", f"json:{p}/nonoverlap_blocks_total", text=f"json:{p}/welch_p",
          note="value_text는 월 단위 Welch p, n은 겹치지 않는 블록 수")  # fmt: skip
    for model in ("logistic", "random_forest"):
        for variant, label in (("original_label", "원래 라벨"), ("fixed_label_drop_rows_without_future_price", "라벨 결함을 고침")):
            b.add("RQ 밖", r, B, f"노트북 02의 6개월 방향 분류 균형정확도, {model}, {label}", nb,
                  f"json:b_label_fix_6m_balanced_accuracy/{variant}/{model}", n=f"json:b_label_fix_6m_balanced_accuracy/{variant}/n_test",
                  note="구간 없음")  # fmt: skip
    for h, q, label in (("H2", "RQ1", "금리 인상기 − 동결기, 12개월 뒤 변동률(%p)"),
                        ("H3", "RQ3", "고가권(강남·서초·송파·용산) − 나머지 21구, 24개월 뒤 변동률(%p)")):  # fmt: skip
        p = f"readme_values_without_code/{h}"
        b.add(q, r, B, f"{h} {label}, 행 단위(구·월을 독립으로 셈, README 방식)", s,
              f"json:{p}/row_level_as_readme/difference", f"json:{p}/row_level_as_readme/ci_95_normal/0",
              f"json:{p}/row_level_as_readme/ci_95_normal/1", text=f"json:{p}/row_level_as_readme/welch_p")  # fmt: skip
        b.add(q, r, B, f"{h} {label}, 월 단위 블록 부트스트랩(기준 값)", s,
              f"json:{p}/month_level/difference_a_minus_b", f"json:{p}/month_level/bootstrap_ci_95/0",
              f"json:{p}/month_level/bootstrap_ci_95/1", f"json:{p}/month_level/nonoverlap_blocks_total",
              text=f"json:{p}/month_level/welch_p", note="value_text는 월 단위 Welch p, n은 겹치지 않는 블록 수")  # fmt: skip
    b.add("RQ3", r, B, "H3 군집 수(실루엣 최대)", s, "json:readme_values_without_code/H3/clustering/best_k",
          text="json:readme_values_without_code/H3/clustering/high_price_districts/3",
          note="value_text는 고가권 네 번째 구(강동구가 아니라 용산구)")  # fmt: skip
    b.add("RQ3", "폐기한 값", A, "번호를 그대로 비교해 '유형이 달라진 구'로 셌던 수(쓰지 않음)", f"{SEL}/cluster_match/result.json",
          "json:raw_label_differing_count")  # fmt: skip
    for k in (3, 4, 5, 6):
        b.add("RQ3", r, C, f"방향·사건연구 분석의 구 군집 seed ARI 평균, k={k}(기준 0.7)",
              f"{MSK}/poc/out/ds_supplement/cluster_k_selection.csv", f"csv:k={k}|seed_ari_mean")  # fmt: skip
    # 12c: L=2 sensitivity, always-wait rule, warning counts (L=1 rows of the main table are in kpi())
    s12c = f"{SEL}/12c_rules_lagged/result.json"
    s12b = f"{PR}/12b_rule_comparison/result.json"
    for cost in ("C1", "S1", "S2"):
        base = f"results/2/all_2014-01_2024-10/costs/{cost}/rules"
        for rule, name in (("R2", "통념"), ("R4", "경고 신호")):
            v = f"{base}/{rule}/vs_always_buy"
            b.add("KPI", r, A, f"12c L=2(신호 두 달 앞), all_2014-01_2024-10, {cost}: {name} − 항상 매수(%p)", s12c,
                  f"json:{v}/mean_difference_pp", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1", f"json:{base}/{rule}/rows",
                  text=f"json:{v}/status")  # fmt: skip
    for label, src, base in (("12b(신호 = 같은 달 가격)", s12b, "scopes/all_2014-01_2024-10/costs/C1/rules/R1/vs_always_buy"),
                             ("12c L=1", s12c, "results/1/all_2014-01_2024-10/costs/C1/rules/R1/vs_always_buy")):  # fmt: skip
        b.add("KPI", r, A, f"{label}, all_2014-01_2024-10, C1: 항상 대기 − 항상 매수(%p)", src, f"json:{base}/mean_difference_pp",
              f"json:{base}/ci_95/0", f"json:{base}/ci_95/1", text=f"json:{base}/status")  # fmt: skip
    b.add("KPI", r, A, "2014-01~2024-10 매수 중 실제로 매수가 유리했던 비율(C1)", s12b,
          "json:scopes/all_2014-01_2024-10/costs/C1/actual_buy_share", n="json:scopes/all_2014-01_2024-10/rows")  # fmt: skip
    for scope in ("all_2014-01_2024-10", "holdout_2022-01_2024-10"):
        for w in (0, 1):
            b.add("KPI", r, A, f"12c L=1 경고 {w}개인 구·월의 손해 비율(C1, {scope})", s12c,
                  f"json:by_warning_count_C1_L1/{scope}/{w}/loss_share_C1", n=f"json:by_warning_count_C1_L1/{scope}/{w}/rows")  # fmt: skip
            b.add("KPI", r, A, f"12b 경고 {w}개인 구·월의 손해 비율(C1, {scope}, 같은 달 신호)", s12b,
                  f"json:by_warning_count_C1/{scope}/{w}/loss_share_C1", n=f"json:by_warning_count_C1/{scope}/{w}/rows")  # fmt: skip
    # same rules on the loss-pattern analysis's own data
    for lag in (0, 1):
        for cost, cname in (("B_own", "그 분석의 원래 비용식"), ("C1", "C1")):
            base = f"results/{lag}/costs/{cost}/rules"
            b.add("KPI", r, B, f"그 분석의 자료, L={lag}, {cname}: 항상 매수 평균 순이득(%p)", s,
                  f"json:{base}/R0/mean_net_gain_pp", n=f"json:{base}/R0/rows")  # fmt: skip
            for rule, name in (("R2", "통념(0.69)"), ("R4", "경고 신호")):
                v = f"{base}/{rule}/vs_always_buy"
                b.add("KPI", r, B, f"그 분석의 자료, L={lag}, {cname}: {name} − 항상 매수(%p)", s,
                      f"json:{v}/mean_difference_pp", f"json:{v}/ci_95/0", f"json:{v}/ci_95/1",
                      f"json:{base}/{rule}/rows", text=f"json:{v}/status")  # fmt: skip
    # the 2020-window 4-month result that was dropped (index and lag chosen after seeing results)
    r0 = "빼낸 결과(2020년 창)"
    sel = "signal=ax;price=A;k=4;metric=diff"
    b.add("RQ1", r0, C, "2020-01~ 기준월, ax 지수 k=4, 구 중위가: 상승 − 하락 우세 차이(%p)",
          f"{MSK}/poc/out/matched2020/intervals_by_price.csv", f"csv:{sel}|estimate", f"csv:{sel}|lo", f"csv:{sel}|hi",
          note="지수·시차를 결과를 본 뒤 고름; 기준월을 2007년으로 넓히면 k=4 구 중위가 값이 0을 포함")  # fmt: skip
    sel = "signal=ax;contrast=C-A;k=4"
    b.add("RQ1", r0, C, "2020-01~ 기준월, ax 지수 k=4: 짝 − 구 중위가(C − A)(%p)", f"{MSK}/poc/out/matched2020/price_contrasts.csv",
          f"csv:{sel}|estimate", f"csv:{sel}|lo", f"csv:{sel}|hi")  # fmt: skip
    for index in ("rule", "ax"):
        sel = f"window=full;index={index};rule=sign"
        b.add("RQ1", "보완", C, f"{index} 지수, 2007-01~2025-09 기준월: 12개 시차 중 보정 전 '구분 불가' 수",
              f"{MSK}/poc/out/lag2007/verdicts.csv", f"count:{sel};verdict=구분 불가|*", n=f"count:{sel}|*")  # fmt: skip
        b.add("RQ1", "보완", C, f"{index} 지수, 2007-01~2025-09 기준월: 12개 시차 중 보정 전 '추종' 수",
              f"{MSK}/poc/out/lag2007/verdicts.csv", f"count:{sel};verdict=추종|*", n=f"count:{sel}|*")  # fmt: skip
        b.add("RQ1", "보완", C, f"{index} 지수, 2007-01~2025-09 기준월: 12개 시차 중 Bonferroni(36개 판정) '구분 불가' 수",
              f"{MSK}/poc/out/lag2007/verdicts.csv", f"count:{sel};verdict_bonf36=구분 불가|*", n=f"count:{sel}|*")  # fmt: skip
    sel = "window=past;index=rule;rule=sign"
    b.add("RQ1", "보완", C, "규칙 지수, 2007-01~2019-12 창: 12개 시차 중 '구분 불가' 판정 수", f"{MSK}/poc/out/lag2007/verdicts.csv",
          f"count:{sel};verdict=구분 불가|*", n=f"count:{sel}|*")  # fmt: skip
    # 14_gu24.py run unchanged on rebuilt inputs (addendum 2)
    g = f"{SELM}/14_gu24/result.json"
    note = "방향·사건연구 분석의 코드, 입력 일부는 기획안 재현 분석의 원자료로 대신함(사후·탐색적)"
    b.add("RQ1", r, C, "14_gu24 시험 33개월: 낙관 − 비관 24개월 변동률(%p), Welch 구간", g, "json:headline/rq1/diff",
          "json:headline/rq1/welch_lo", "json:headline/rq1/welch_hi", text="json:headline/rq1/p", note=note + "; value_text는 Welch p")  # fmt: skip
    b.add("RQ1", r, C, "14_gu24 같은 차이, 24개월 블록 구간", g, "json:headline/rq1/diff", "json:headline/rq1/ci24_lo",
          "json:headline/rq1/ci24_hi", note=note)  # fmt: skip
    b.add("RQ1", r, C, "14_gu24 Cohen's d", g, "json:headline/rq1/d", note=note)
    b.add("RQ1", r, C, "14_gu24 낙관 달 수 / 비관 달 수", g, "json:headline/rq1/high_n", n="json:headline/rq1/low_n",
          note=note + "; estimate = 낙관, n = 비관")  # fmt: skip
    b.add("RQ3", r, C, "14_gu24 군집 × 논조 결합 p(6개월)", g, "json:headline/rq3_joint/0/joint_p", n="json:headline/rq3_joint/0/n_month",
          note=note)  # fmt: skip
    b.add("RQ3", r, C, "14_gu24 군집 seed ARI(k=3, 기준 0.7)", f"{SELM}/14_gu24/cluster_k.csv", "csv:k=3|ari", note=note)
    for strategy in ("전세가율규칙", "항상전세", "항상매수", "정형"):
        sel = f"equity=0.3;strategy={strategy}"
        b.add("KPI", r, C, f"14_gu24 자기자본 30%, {strategy}: 평균 이득(만원)", f"{SELM}/14_gu24/decision.csv",
              f"csv:{sel}|mean_gain_manwon", n=f"csv:{sel}|buy_n", note=note + "; n = 매수 건수(821건 중)")  # fmt: skip


def loss_pattern(b: Builder) -> None:
    """KPI co-headline (b): the loss-pattern analysis's 2011-2024 table and out-of-period tree check (17-4)."""
    q, r = "KPI", "공동 대표"
    src = f"{APT}/outputs/loss_pattern/rule_comparison.csv"
    sel = "구간=전체 2011.07~2024.09;규칙=항상 매수"
    b.add(q, r, B, "전체 2011.07~2024.09, 항상 매수: 전세보다 손해인 구·월 비율(%)", src, f"csv:{sel}|매수 권고 중 손해(%)",
          n=f"csv:{sel}|n", note="취득세를 매수 쪽에만 넣은 그 분석의 비용식")  # fmt: skip
    for rule in ("체크리스트(나무)", "항상 매수"):
        sel = f"구간=검증 2020.01~2024.09;규칙={rule}"
        b.add(q, r, B, f"검증 2020.01~2024.09, {rule}: 매수 권고 중 손해(%)", src, f"csv:{sel}|매수 권고 중 손해(%)", n=f"csv:{sel}|n")
    b.add(q, r, B, "의사결정나무(2011–17 학습)의 '손해' 가지: 기준금리 > x, 전세가율 ≤ y",
          f"{APT}/outputs/loss_pattern/tree_rules.txt", text=r"re:\|--- 기준금리 >\s+([0-9.]+)\n\|   \|--- 전세가율 <= ([0-9.]+)")  # fmt: skip
    src = f"{APT}/outputs/loss_pattern/sensitivity.csv"
    for spread in ("1.0", "1.5", "2.5"):
        for rule in ("체크리스트(나무)", "항상 매수"):
            sel = f"가산금리={spread};규칙={rule}"
            b.add(q, r, B, f"검증 2020.01~2024.09, 가산금리 {spread}%p, {rule}: 매수 권고 중 손해(%)", src,
                  f"csv:{sel}|매수 권고 중 손해(%)")  # fmt: skip
        for rule in ("체크리스트(나무)", "항상 매수", "통념"):
            sel = f"가산금리={spread};규칙={rule}"
            b.add(q, r, B, f"검증 2020.01~2024.09, 가산금리 {spread}%p, {rule}: 전체 평균 순이득(%p)", src,
                  f"csv:{sel}|전체 평균 순이득(%p)", text=f"csv:{sel}|매수 권고 비율(%)", note="value_text는 매수 권고 비율(%)")  # fmt: skip


def rq2_more(b: Builder) -> None:
    """6-month auxiliary comparison (document correction), news-only model, YouTube + news ensemble."""
    s10 = f"{PR}/10_rq2/result.json"
    aux = _load(REPO / s10)["youtube_aux"]
    i = find_index(aux, horizon_months=6)
    for part, label, items in (("b1_vs_b0/comparisons", "+뉴스 − 기준", aux[i]["b1_vs_b0"]["comparisons"]),
                               ("y1_vs_b1/models", "+유튜브 댓글 − +뉴스", aux[i]["y1_vs_b1"]["models"])):  # fmt: skip
        for j, item in enumerate(items):
            p = f"youtube_aux/{i}/{part}/{j}"
            b.add("RQ2", "참고(보조 6개월)", A, f"6개월 보조(원점 2020-01~, 시험 844행), {item['model']} {label} 오차 차이(%p)",
                  s10, f"json:{p}/mean_error_difference_pp", f"json:{p}/ci_95/0", f"json:{p}/ci_95/1",
                  f"json:{p}/effective_nonoverlap_blocks", note="n은 겹치지 않는 6개월 블록 수")  # fmt: skip
    src = f"{MSK}/poc/out/oos2020/news_oos_scores.csv"
    for signal in ("ax", "rule"):
        for k in (1, 3, 6, 12):
            sel = f"signal={signal};k={k};k_role=사전"
            b.add("RQ2", "참고(뉴스 한 변수 모형)", C, f"뉴스 {signal} 지수 한 변수 모형 MAE ÷ 과거 평균 MAE, {k}개월", src,
                  f"csv:{sel}|mae_ratio", n=f"csv:{sel}|n_eval", text=f"csv:{sel}|verdict_b12_bonf10",
                  note="RQ2의 증분(다른 변수 위에 뉴스를 더한 효과)이 아님; value_text는 12개월 블록·Bonferroni 판정")  # fmt: skip
            b.add("RQ2", "참고(뉴스 한 변수 모형)", C, f"뉴스 {signal} 지수 한 변수 모형, {k}개월: DM 검정 p(홀름 보정 p)", src,
                  f"csv:{sel}|dm_p", text=f"csv:{sel}|dm_p_holm10", note="value_text는 홀름 보정 p")  # fmt: skip
    # YouTube + news ensemble: second analysis for RQ2 (17-2); scores used video transcripts and AI scoring
    note = "유튜브 점수는 영상 자막을 포함해 2026-12에 AI가 매긴 점수; 사후 분석"
    src = f"{MSK}/poc/out/youtube_news_ensemble/model_scores.csv"
    for index in ("부동산원 지수", "KB 지수"):
        for h in (1, 2, 3):
            sel = f"설계=A 지수·월말 기준;가격기준={index};h={float(h)};입력=추세+뉴스+유튜브;모델=합의 앙상블"
            b.add("RQ 밖", "그 밖의 시도(앙상블)", C, f"유튜브+뉴스 앙상블 {index} {h}개월: 적중률(%)", src, f"csv:{sel}|적중률_pct",
                  n=f"csv:{sel}|평가_달", note=note)  # fmt: skip
            b.add("RQ 밖", "그 밖의 시도(앙상블)", C, f"유튜브+뉴스 앙상블 {index} {h}개월: 평가한 예측 달(첫 달 / 끝 달)", src,
                  text=f"csv:{sel}|평가_첫달", n=f"csv:{sel}|평가_달", note="value_text는 첫 예측 달; 끝 달은 다음 행")  # fmt: skip
            b.add("RQ 밖", "그 밖의 시도(앙상블)", C, f"유튜브+뉴스 앙상블 {index} {h}개월: 평가한 마지막 예측 달", src, text=f"csv:{sel}|평가_끝달")
            b.add("RQ 밖", "그 밖의 시도(앙상블)", C, f"유튜브+뉴스 앙상블 {index} {h}개월: − 항상 상승(%p)", src, f"csv:{sel}|항상상승_차이_pp",
                  f"csv:{sel}|항상상승_lo", f"csv:{sel}|항상상승_hi", text=f"csv:{sel}|항상상승_판정", note=note)  # fmt: skip
            b.add("RQ 밖", "그 밖의 시도(앙상블)", C, f"유튜브+뉴스 앙상블 {index} {h}개월: − 직전 추세 부호(%p)", src, f"csv:{sel}|직전추세_차이_pp",
                  f"csv:{sel}|직전추세_lo", f"csv:{sel}|직전추세_hi", text=f"csv:{sel}|직전추세_판정", note=note)  # fmt: skip
    src = f"{MSK}/poc/out/youtube_news_ensemble/input_ablation.csv"
    for compare, label in (("추세+뉴스+유튜브  대  추세+뉴스", "유튜브를 더한 효과(추세+뉴스+유튜브 − 추세+뉴스)"),
                           ("추세+뉴스+유튜브  대  추세+유튜브", "뉴스를 더한 효과(추세+뉴스+유튜브 − 추세+유튜브)")):  # fmt: skip
        for design, indices, extra in (("A 지수·월말 기준", ("부동산원 지수", "KB 지수"), ""),
                                       ("B 실거래·월 단위", ("구 중위가 평균", "같은 단지·면적 짝"), "보조 설계(실거래 월 단위); ")):  # fmt: skip
            if compare.endswith("추세+유튜브") and design.startswith("B"):
                continue
            for index in indices:
                for h in (1, 2, 3):
                    sel = f"설계={design};가격기준={index};h={float(h)};모델=합의 앙상블;비교={compare}"
                    b.add("RQ 밖", "그 밖의 시도(앙상블)", C, f"{label} Brier 차이, {index} {h}개월", src, f"csv:{sel}|Brier_차이",
                          f"csv:{sel}|Brier_lo", f"csv:{sel}|Brier_hi", f"csv:{sel}|평가_달", text=f"csv:{sel}|Brier_판정",
                          note=extra + "음수가 개선; " + note)  # fmt: skip


def beyond(b: Builder) -> None:
    q, r = "RQ 밖", "그 밖의 시도"
    # theme 1: policy follows the market
    src = f"{APT}/outputs/policy_event/pooled_test.csv"
    for direction, measure in (("강화", "거래량Δ-1 (발표 직전달)"), ("강화", "거래량Δ1 (log)"), ("완화", "거래량Δ1 (log)"),
                               ("강화", "CAR+3")):  # fmt: skip
        sel = f"방향={direction};지표={measure}"
        b.add(q, r, B, f"정책 이벤트 {direction} {measure}: 평균(%, CAR은 %p)", src, f"csv:{sel}|평균",
              n=f"csv:{sel}|n", text=f"csv:{sel}|p(묶음)", note="value_text는 묶음 검정 p")  # fmt: skip
    src = f"{MSK}/poc/out/policy_rate2007/event_pretrend.csv"
    for window in ("2007-2025", "2007-2019"):
        sel = f"window={window};signal=policy_hybrid;pre_window=t-12→t"
        b.add(q, r, C, f"정책 {window}: 완화 달 직전 12개월 변동률(%)", src, f"csv:{sel}|U_mean", n=f"csv:{sel}|U_n",
              text=f"csv:{sel}|U_group")  # fmt: skip
        b.add(q, r, C, f"정책 {window}: 강화 달 직전 12개월 변동률(%)", src, f"csv:{sel}|D_mean", n=f"csv:{sel}|D_n",
              text=f"csv:{sel}|D_group")  # fmt: skip
        b.add(q, r, C, f"정책 {window}: 완화 − 강화 직전 12개월(%p)", src, f"csv:{sel}|diff_U_minus_D",
              f"csv:{sel}|lo", f"csv:{sel}|hi", text=f"csv:{sel}|reading")  # fmt: skip
    src = f"{MSK}/poc/out/policy_rate2007/matched_event_study.csv"
    for window in ("2007-2025", "2007-2019"):
        sel = f"window={window};signal=rate;price=C;k=12"
        b.add(q, r, C, f"금리 {window}, 같은 단지·면적 짝 가격: 인하 뒤 12개월 변동률(%)", src, f"csv:{sel}|up_mean", n=f"csv:{sel}|up_n")
        b.add(q, r, C, f"금리 {window}, 같은 단지·면적 짝 가격: 인상 뒤 12개월 변동률(%)", src, f"csv:{sel}|down_mean", n=f"csv:{sel}|down_n")
        b.add(q, r, C, f"금리 {window}, 같은 단지·면적 짝 가격: 인하 − 인상 12개월(%p)", src, f"csv:{sel}|diff",
              f"csv:{sel}|diff_lo", f"csv:{sel}|diff_hi", text=f"csv:{sel}|verdict")  # fmt: skip
    src = f"{MSK}/poc/out/policy_rate2007/event_study_intervals.csv"
    for window in ("2007-2025", "2007-2019"):
        sel = f"window={window};signal=rate;variant=all_changes;sample=full;k=12;method=block12;metric=diff"
        b.add(q, r, C, f"금리 {window}, 구 중위가: 인하 − 인상 12개월(%p)", src, f"csv:{sel}|estimate", f"csv:{sel}|lo", f"csv:{sel}|hi")
    # theme 2: news does not lead prices
    src = f"{MSK}/poc/out/lag2007/granger_tests.csv"
    for index in ("ax", "rule", "tfidf"):
        for direction in ("뉴스→가격(주)", "가격→뉴스(참고)"):
            sel = f"index={index};window=full;direction={direction}"
            b.add(q, r, C, f"그레인저 {direction}, {index} 지수 2007-01~: HAC 홀름 p < .05인 검정 수", src,
                  f"count:{sel}|hac_p_holm<0.05", n=f"count:{sel}|*")  # fmt: skip
            b.add(q, r, C, f"그레인저 {direction}, {index} 지수 2007-01~: 보통 홀름 p < .05인 검정 수", src,
                  f"count:{sel}|p_holm<0.05", n=f"count:{sel}|*")  # fmt: skip
    for period in ("2020-2025", "2014-2019", "2007-2013"):
        b.add(q, r, C, f"ax 분류기 하락 재현율, {period} 기사(LLM 판정 기준, AI 기준 일치도)",
              f"{MSK}/poc/out/lag2007/past_validation.csv", f"csv:model=ax;period={period}|recall_D",
              n=f"csv:model=ax;period={period}|n")  # fmt: skip
    s = f"{NSI}/rq2.json"
    p = "surveys/price_outlook"
    b.add(q, r, A, "NSI → KB 매매가격전망 그레인저 F (시차 1)", s, f"json:{p}/granger_nsi_to_s/F",
          n=f"json:{p}/granger_nsi_to_s/n_obs", text=f"json:{p}/granger_nsi_to_s/p_holm", note="value_text는 홀름 p")  # fmt: skip
    b.add(q, r, A, "KB 매매가격전망 → NSI(역방향) 그레인저 F", s, f"json:{p}/granger_s_to_nsi/F",
          n=f"json:{p}/granger_s_to_nsi/n_obs", text=f"json:{p}/granger_s_to_nsi/p", note="value_text는 p")  # fmt: skip
    s = f"{NSI}/rq5.json"
    responses = _load(REPO / s)["responses"]["log_kb_seoul_apt_price"]
    for k in range(1, 7):
        j = find_index(responses, k=k)
        p = f"responses/log_kb_seoul_apt_price/{j}"
        b.add(q, r, A, f"NSI 충격 뒤 KB 서울 아파트 가격 누적 반응 k={k}", s, f"json:{p}/beta",
              f"json:{p}/ci95/0", f"json:{p}/ci95/1", f"json:{p}/n_obs", text=f"json:{p}/p", note="value_text는 p")  # fmt: skip
    # theme 3: measurement changes the conclusion
    s = f"{ITP}/public_artifacts/current/study_v2.json"
    rob = _load(REPO / s)["robustness"]["comparisons"]
    i = find_index(rob, check="R1", horizon=1, a="F", b="F+")
    p = f"robustness/comparisons/{i}"
    b.add(q, r, A, "§8 이미 공표된 KB 주간 시세를 더한 h=1: MAE 변화(F+ − F, %p)", s,
          f"json:{p}/diff_b_minus_a_pp", f"json:{p}/ci_95/0", f"json:{p}/ci_95/1", f"json:{p}/months",
          text=f"json:{p}/mae_b_pp", note="value_text는 F+의 MAE(F의 MAE는 RQ2 대표 Q2 행의 비교 기준)")  # fmt: skip


def documented(b: Builder) -> None:
    """Values the READMEs quote that were not yet rows (review item 29), the part-2 model result
    (item 12), the data facts for the data section, and the appendix-C cluster period (item 27)."""
    q, r = "자료", "자료"
    s = f"{PR}/01_data/result.json"
    for key, label in (("panel/rows", "구 × 월 패널 행 수(2014-01~2026-10)"), ("trades/sale_accepted", "매매 거래 중 분석에 쓴 건수(60~85㎡, 해제·직거래 제외)"),
                       ("trades/sale_outside_60_85m2", "면적 조건(60~85㎡) 밖이라 뺀 매매 건수"), ("trades/rent_accepted_jeonse", "분석에 쓴 전세 거래 건수(60~85㎡)"),
                       ("news/articles_in_coverage", "뉴스 기사 수(빅카인즈, 중복 제거 뒤)"), ("news/scored_share", "방향 사전으로 점수가 매겨진 제목 비율"),
                       ("news/seoul_fallback_share", "서울 전체 논조로 대체한 구·월 비율(전체 패널)"), ("policy/events", "정책 발표 목록 건수")):  # fmt: skip
        b.add(q, r, A, label, s, f"json:{key}")
    b.add(q, r, A, "패널에서 서울 전체 논조를 쓴 구·월 수 / 전체 구·월 수", "results/data/panel_gu_month.csv",
          "count:used_seoul_fallback=1|*", n="count:|*", note="RQ3 표본(2015-01~2024-10)의 98.0%와 표본이 달라 비율이 다름")  # fmt: skip
    s = f"{PR}/02_quality/result.json"
    for regime in ("인상기", "동결기", "인하기"):
        b.add(q, r, A, f"가격 결측률, 금리 {regime}", s, f"json:mnar/rate_regime/{regime}/missing_share", n=f"json:mnar/rate_regime/{regime}/rows")
    b.add(q, r, A, "가격 결측 로지스틱: 금리 인상기 오즈비", s, "json:mnar/coefficients/2/odds_ratio", text="json:mnar/coefficients/2/term")
    # appendix C: cluster-building period and the RQ3 sample (item 27)
    s = f"{ITP}/public_artifacts/current/plan_tests.json"
    b.add("RQ3", "대표", A, "부록 C 군집을 만든 기간의 끝(시작은 패널 첫 달 2014-01)", s, text="json:rq3/clustering/training_end")
    b.add("RQ3", "대표", A, "부록 C RQ3 표본의 첫 기준월", s, text="json:rq3/runs/0/sample/first_month")
    b.add("RQ3", "대표", A, "부록 C RQ3 표본의 마지막 기준월", s, text="json:rq3/runs/0/sample/last_month")
    s = f"{PR}/07_clusters/result.json"
    b.add("RQ3", "강건성", A, "11단계 군집(학습 종료 2019-11) 10개 seed 평균 ARI", s, "json:selected_mean_pairwise_ari")
    b.add("RQ3", "강건성", A, "11단계 군집 실루엣", s, "json:selected_silhouette")
    b.add("RQ3", "고친 계산", B, "H3 군집(k=2) 실루엣", f"{SEL}/b_own_data/result.json", "json:readme_values_without_code/H3/clustering/silhouette/2")
    # part-2 model: news on top of the survey (SN - S) and the main family (FN - F), Holm within each family of six (item 12)
    s = f"{NSI}/rq6.json"
    for fam, label in (("SN-S", "설문 위에 뉴스(SN − S)"), ("FN-F", "뉴스 추가(FN − F)")):
        for h in (1, 3):
            for model in ("lasso", "en", "dipls"):
                p = f"comparisons/{fam}|h{h}|{model}"
                b.add("RQ2", "참고(2부 모형)", A, f"2부 모형 {label}, {h}개월, {model}: RMSE 개선율(%)", s, f"json:{p}/improvement_pct",
                      f"json:{p}/improvement_ci95/0", f"json:{p}/improvement_ci95/1", f"json:{p}/origins", text=f"json:{p}/dm_squared/p_holm",
                      note="value_text는 홀름 보정 p(같은 가족 6개 안에서), 탐색적 후속 연구, AI 라벨")  # fmt: skip
    # bridge: the same news index in the part-1 model (Q2b = survey + news vs survey)
    s = f"{ITP}/public_artifacts/current/study_v2.json"
    v2 = _load(REPO / s)["bridge"]["v2"]
    for test in ("Q2b ridge h=1", "Q2b ridge h=3"):
        i = find_index(v2, test=test)
        for measure, label in (("original", "원래 뉴스 측정"), ("NSI", "2부 NSI")):
            p = f"bridge/v2/{i}/{measure}"
            b.add("RQ2", "참고(2부 모형)", A, f"연결 분석: 1부 모형에서 {test.replace(' ridge', '')} 설문 위에 뉴스, {label}(%p)", s,
                  f"json:{p}/diff", f"json:{p}/ci_95/0", f"json:{p}/ci_95/1", text=f"json:{p}/bh_q", note="value_text는 BH q")  # fmt: skip
    i = find_index(v2, test="§9.4 wide α N+ − F+ h=3")
    p = f"bridge/v2/{i}/original"
    b.add("RQ2", "대표", A, "§8 통제 뒤 뉴스 3개월, 넓힌 α 격자로 다시 계산(%p)", s, f"json:{p}/diff", f"json:{p}/ci_95/0", f"json:{p}/ci_95/1",
          note="보조 재계산(§9.4)")  # fmt: skip
    # proposal 3: error ratio in realised-decline segments (stage 11)
    s = f"{PR}/11_rq3_segments/result.json"
    rows = _load(REPO / s)["segments"]["rows"]
    for model, group in (("과거 평균", "baseline"), ("직전 변동률 지속", "baseline"), ("선형회귀", "B1"), ("랜덤포레스트", "B1"), ("XGBoost", "B1")):
        i = find_index(rows, dimension="realized_regime", segment="실현 하락", model=model, feature_group=group)
        b.add("KPI", "참고", A, f"실현 하락 구간의 MAE ÷ 전체 MAE, {model} {group}", s, f"json:segments/rows/{i}/ratio",
              n=f"json:segments/rows/{i}/rows", text=f"json:segments/rows/{i}/verdict")  # fmt: skip
    nb = f"{NB02}/rerun_summary.json"
    i = find_index(_load(REPO / nb)["a_readme_vs_rerun"], item="선형회귀 MAE")
    b.add("RQ 밖", "고친 계산", B, "노트북 02 재실행: 선형회귀 시험 MAE(%p)", nb, text=f"json:a_readme_vs_rerun/{i}/rerun")
    b.add("KPI", "고친 계산", B, "그 분석의 자료로 본 규칙의 통념 임계(전세가율)", f"{SEL}/b_own_data/result.json", "json:conventional_threshold/value")
    # 14_gu24: the conventional-rule cut and the test-period jeonse ratio
    b.add("KPI", "고친 계산", C, "14_gu24 통념 규칙 임계(학습 기간 전세가율 중앙값, %)", f"{SELM}/14_gu24/decision.csv",
          "csv:equity=0.3;strategy=전세가율규칙|ratio_cut")  # fmt: skip
    b.add("KPI", "고친 계산", C, "14_gu24 시험 기간 전세가율 평균(%)", f"{SELM}/14_gu24/test_quality.csv", "csv:Unnamed: 0=jeonse_ratio|mean",
          n="csv:Unnamed: 0=jeonse_ratio|count")  # fmt: skip
    # ensemble baselines for the six main comparisons
    src = f"{MSK}/poc/out/youtube_news_ensemble/model_scores.csv"
    for index in ("부동산원 지수", "KB 지수"):
        for h in (1, 2, 3):
            sel = f"설계=A 지수·월말 기준;가격기준={index};h={float(h)};입력=추세+뉴스+유튜브;모델=합의 앙상블"
            b.add("RQ 밖", "그 밖의 시도(앙상블)", C, f"유튜브+뉴스 앙상블 {index} {h}개월: 기준선 적중률(항상 상승 / 직전 추세 부호, %)", src,
                  f"csv:{sel}|항상상승_pct", text=f"csv:{sel}|직전추세부호_pct", note="estimate = 항상 상승, value_text = 직전 추세 부호")  # fmt: skip


def supplement10(b: Builder) -> None:
    """Plan supplement 10 (post hoc, exploratory): 12d updating threshold, 12e equity view (e = 0.3),
    10f 24-month model-error diagnosis, 02b dropped rows."""
    r = "고친 계산(보충 10)"
    src = f"{SEL2}/12d_rule_updating_threshold/rules_updating.csv"
    for scope in ("all_2014-01_2024-10", "holdout_2022-01_2024-10"):
        for cost in ("C1", "S1", "S2"):
            for rule, name in (("R2_updating_threshold", "통념(임계 갱신)"), ("R2_fixed_threshold", "통념(임계 고정)")):
                sel = f"scope={scope};cost={cost};rule={rule}"
                b.add("KPI", r, A, f"12d {scope}, {cost}: {name} − 항상 매수(%p)", src, f"csv:{sel}|diff_vs_always_buy_pp",
                      f"csv:{sel}|ci_lo", f"csv:{sel}|ci_hi", f"csv:{sel}|nonoverlap_blocks", text=f"csv:{sel}|reading",
                      note="n은 겹치지 않는 24개월 블록 수")  # fmt: skip
    for scope in ("all_2014-01_2024-10", "holdout_2022-01_2024-10"):
        for rule, name in (("R0_always_buy", "항상 매수"), ("R2_updating_threshold", "통념(임계 갱신)"), ("R2_fixed_threshold", "통념(임계 고정)")):
            sel = f"scope={scope};cost=C1;rule={rule}"
            b.add("KPI", r, A, f"12d {scope}, C1, {name}: 평균 순이득(%p)", src, f"csv:{sel}|mean_net_gain_pp", n=f"csv:{sel}|rows")
            b.add("KPI", r, A, f"12d {scope}, C1, {name}: 매수 비율(전체 / 2022~2024년)", src, f"csv:{sel}|buy_share",
                  text=f"csv:{sel}|buy_share_2022_2024", note="value_text는 2022~2024년 매수월의 매수 비율")  # fmt: skip
            b.add("KPI", r, A, f"12d {scope}, C1, {name}: 매수 중 손해 비율", src, f"csv:{sel}|loss_share_among_buys")
    s = f"{SEL2}/12d_rule_updating_threshold/result.json"
    b.add("KPI", r, A, "12d 고정 임계(학습 기간 전세가율 중앙값)", s, "json:fixed_threshold")
    b.add("KPI", r, A, "12d 갱신 임계의 2022~2024년 평균", s, "json:updating_threshold_summary/mean_2022_2024")
    b.add("KPI", r, A, "12d 갱신 임계의 창 길이(개월)", s, "json:updating_threshold_summary/min_window_months",
          text="json:jeonse_ratio_check/identical", note="value_text: 2014-01 이후 전세가율이 동결 패널과 같은지")  # fmt: skip
    src = f"{SEL2}/12e_equity_view/equity_view.csv"
    rules = (("R0_always_buy", "항상 매수"), ("R1_always_wait", "항상 대기"), ("R2_fixed_threshold", "통념(임계 고정)"),
             ("R2_updating_threshold", "통념(임계 갱신)"), ("R4_warning", "경고 규칙"))  # fmt: skip
    for scope in ("all_2014-01_2024-10", "holdout_2022-01_2024-10"):
        for rule, name in rules:
            sel = f"scope={scope};equity_share=0.3;rule={rule}"
            label = f"12e 자기자본 30%, {scope}, {name}"
            b.add("KPI", r, A, f"{label}: 평균 자기자본 수익률(%)", src, f"csv:{sel}|mean_equity_return_pct", n=f"csv:{sel}|rows",
                  text=f"csv:{sel}|buy_share", note="value_text는 매수 비율")  # fmt: skip
            if rule != "R1_always_wait":
                b.add("KPI", r, A, f"{label}: 매수 중 손해 확률", src, f"csv:{sel}|loss_probability_among_buys",
                      text=f"csv:{sel}|loss_probability_all", note="value_text는 전체 구·월 중 손해 확률")  # fmt: skip
                b.add("KPI", r, A, f"{label}: 매수분 하위 10% 순이득(%p)", src, f"csv:{sel}|p10_net_gain_pp_among_buys",
                      text=f"csv:{sel}|p10_equity_return_pct_among_buys", note="value_text는 같은 값을 자기자본 대비 %로")  # fmt: skip
                b.add("KPI", r, A, f"{label}: 전체 구·월 하위 10% 순이득(%p)", src, f"csv:{sel}|p10_net_gain_pp_all",
                      text=f"csv:{sel}|p10_equity_return_pct_all", note="value_text는 같은 값을 자기자본 대비 %로")  # fmt: skip
            if rule != "R0_always_buy":
                b.add("KPI", r, A, f"{label}: − 항상 매수, 자기자본 수익률(%p)", src, f"csv:{sel}|diff_vs_always_buy_equity_pct",
                      f"csv:{sel}|ci_lo", f"csv:{sel}|ci_hi", text=f"csv:{sel}|status")  # fmt: skip
    q, r2 = "RQ2", "참고(24개월 오차 진단)"
    src = f"{SEL2}/10f_model_error_diagnosis/fixed_split_by_year.csv"
    for year in (2022, 2023, 2024):
        sel = f"model=XGBoost;feature_group=B1;origin_year={year}"
        b.add(q, r2, A, f"10f 고정 분할 XGBoost +뉴스, {year}년 원점: 평균 예측(%)", src, f"csv:{sel}|mean_prediction_pp", n=f"csv:{sel}|rows")
        b.add(q, r2, A, f"10f 고정 분할 XGBoost +뉴스, {year}년 원점: 평균 실제(%)", src, f"csv:{sel}|mean_actual_pp")
        b.add(q, r2, A, f"10f 고정 분할 XGBoost +뉴스, {year}년 원점: 평균 오차(예측 − 실제, %p)", src, f"csv:{sel}|mean_error_pp")
    src = f"{SEL2}/10f_model_error_diagnosis/expanding_by_year_10e.csv"
    for model, group in (("과거 평균", "baseline"), ("XGBoost", "B1")):
        for year in (2022, 2023, 2024):
            sel = f"origin_year={year};model={model};feature_group={group}"
            b.add(q, r2, A, f"10f 매월 재학습(10e) {model} {group}, {year}년 원점: 평균 오차(%p)", src, f"csv:{sel}|mean_error_pp",
                  n=f"csv:{sel}|rows")  # fmt: skip
    src = f"{SEL2}/10f_model_error_diagnosis/target_distribution.csv"
    for origins, label in (("train_origins", "학습 원점 2014-01~2019-11"), ("test_origins", "시험 원점 2022-01~2024-10"), ("test_2022", "2022년 원점")):
        sel = f"origins={origins}"
        b.add(q, r2, A, f"10f 24개월 실제 변동률 분포, {label}: 중앙값(%)", src, f"csv:{sel}|median_pp", f"csv:{sel}|q25_pp", f"csv:{sel}|q75_pp",
              f"csv:{sel}|rows", note="lo·hi는 1·3사분위")  # fmt: skip
        b.add(q, r2, A, f"10f 24개월 실제 변동률 분포, {label}: 음수 비율", src, f"csv:{sel}|share_negative")
    q, r3 = "자료", "자료(보충 10 02b)"
    s = f"{SEL2}/02b_dropped_rows/result.json"
    for key, label in (("district_months", "25개 구 × 2014-01~2024-10 구·월"), ("no_target", "24개월 목표가 없는 구·월"),
                       ("price_now_missing", "그중 기준월 가격 없음"), ("price_later_missing", "그중 24개월 뒤 가격 없음"),
                       ("in_12b", "규칙 비교(12b) 표본"), ("in_12c_L1", "신호를 한 달 앞당긴 규칙 비교(12c L=1) 표본")):  # fmt: skip
        b.add(q, r3, A, label, s, f"json:totals/{key}")
    src = f"{SEL2}/02b_dropped_rows/dropped_by_rate_regime.csv"
    for regime in ("동결기", "인상기", "인하기"):
        b.add(q, r3, A, f"목표가 없는 구·월, 금리 {regime}", src, f"csv:rate_regime={regime}|no_target", n=f"csv:rate_regime={regime}|district_months")
    src = f"{SEL2}/02b_dropped_rows/dropped_by_year.csv"
    for year in (2020, 2022):
        b.add(q, r3, A, f"목표가 없는 구·월, {year}년 기준월", src, f"csv:year={year}|no_target", n=f"csv:year={year}|district_months",
              text=f"csv:year={year}|price_now_missing", note="value_text는 그중 기준월 가격이 없는 수")  # fmt: skip


def supplement11(b: Builder) -> None:
    """Plan supplement 11 (post hoc, exploratory): 06x RQ1 24-month comparison from 2011 with the
    direction/event-study analysis's monthly indices; 12f rule comparison from 2011-07."""
    q, r = "RQ1", "고친 계산(보충 11)"
    src = f"{SEL3}/06x_rq1_from_2011/rq1_from_2011.csv"
    runs = (("rule_2011", "규칙 지수 2011-01~2024-10(주)"), ("ax_2011", "ax 지수 2011-01~2024-10"),
            ("rule_2014", "규칙 지수 2014-01~2024-10"), ("ax_2014", "ax 지수 2014-01~2024-10"),
            ("stage06_dictionary_2014_check", "06단계 사전 지수 2014-01~2024-10(재현 확인)"))  # fmt: skip
    for key, label in runs:
        sel = f"analysis={key}"
        b.add(q, r, A, f"06x {label}: 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간", src, f"csv:{sel}|difference_pp",
              f"csv:{sel}|ci_lo", f"csv:{sel}|ci_hi", f"csv:{sel}|nonoverlap_blocks", text=f"csv:{sel}|status",
              note="n은 겹치지 않는 24개월 구간 수(5개 미만이면 블록 구간 없음); 지수는 방향·사건연구 분석의 월별 지수")  # fmt: skip
        b.add(q, r, A, f"06x {label}: 낙관 달 수 / 비관 달 수", src, f"csv:{sel}|optimistic_months", n=f"csv:{sel}|pessimistic_months",
              text=f"csv:{sel}|available_months", note="estimate = 낙관, n = 비관, value_text = 지수가 있는 달")  # fmt: skip
        b.add(q, r, A, f"06x {label}: Welch p(독립 가정) / Cohen's d", src, f"csv:{sel}|welch_p", text=f"csv:{sel}|cohens_d",
              note="value_text는 Cohen's d; 기준은 p < .05 그리고 |d| ≥ 0.2")  # fmt: skip
    sel = "analysis=rule_2011_min5_directional"
    b.add(q, r, A, "06x (가) 규칙 지수, 방향 기사 5건 미만 달 제외: 계산 상태(남는 달 / 대상 달)", src, f"csv:{sel}|available_months",
          n=f"csv:{sel}|eligible_months", text=f"csv:{sel}|status", note="06단계의 80% 기준에 못 미쳐 계산하지 않음")  # fmt: skip
    s = f"{SEL3}/06x_rq1_from_2011/result.json"
    for key, label in (("rule_2014", "규칙 지수"), ("ax_2014", "ax 지수")):
        p = f"results/{key}/agreement_with_stage06_dictionary_index"
        b.add(q, r, A, f"06x {label}와 06단계 사전 지수의 월 분류 일치율(2014~2024)", s, f"json:{p}/share_same_class",
              n=f"json:{p}/months_both_available", text=f"json:{p}/share_same_direction",
              note="value_text는 둘 다 방향이 있는 달의 방향 일치율")  # fmt: skip
    q, r = "KPI", "고친 계산(보충 11)"
    src = f"{SEL3}/12f_rules_from_2011/rules_from_2011.csv"
    for cost in ("C1", "S1", "S2"):
        for rule, name in (("R2_fixed_threshold", "통념(임계 고정)"), ("R2_updating_threshold", "통념(임계 갱신)"),
                           ("R4_warning", "경고 규칙"), ("R1_always_wait", "항상 대기")):  # fmt: skip
            sel = f"cost={cost};rule={rule}"
            b.add(q, r, A, f"12f 2011-07~2024-10, {cost}: {name} − 항상 매수(%p)", src, f"csv:{sel}|diff_vs_always_buy_pp",
                  f"csv:{sel}|ci_lo", f"csv:{sel}|ci_hi", f"csv:{sel}|nonoverlap_blocks", text=f"csv:{sel}|reading",
                  note="n은 겹치지 않는 24개월 블록 수; 갱신 규칙은 2012-01부터 평가")  # fmt: skip
    for rule, name in (("R0_always_buy", "항상 매수"), ("R2_fixed_threshold", "통념(임계 고정)"), ("R2_updating_threshold", "통념(임계 갱신)"),
                       ("R4_warning", "경고 규칙")):  # fmt: skip
        sel = f"cost=C1;rule={rule}"
        b.add(q, r, A, f"12f 2011-07~2024-10, C1, {name}: 평균 순이득(%p)", src, f"csv:{sel}|mean_net_gain_pp", n=f"csv:{sel}|rows",
              text=f"csv:{sel}|buy_share", note="value_text는 매수 비율")  # fmt: skip
    s = f"{SEL3}/12f_rules_from_2011/result.json"
    b.add(q, r, A, "12f 표본: 행 수 / 매수월 수", s, "json:rows", n="json:months/2", text="json:months/0", note="value_text는 첫 매수월")
    b.add(q, r, A, "12f 갱신 규칙에서 뺀 달 수(창 12개월 미만)", s, "json:updating_threshold/months_left_out_count",
          n="json:updating_threshold/rows_left_out", text="json:updating_threshold/first_month_evaluated")  # fmt: skip
    src = f"{SEL3}/12f_rules_from_2011/equity_from_2011.csv"
    for rule, name in (("R0_always_buy", "항상 매수"), ("R2_fixed_threshold", "통념(임계 고정)"), ("R2_updating_threshold", "통념(임계 갱신)"),
                       ("R4_warning", "경고 규칙"), ("R1_always_wait", "항상 대기")):  # fmt: skip
        sel = f"rule={rule}"
        label = f"12f 자기자본 30%, C1, {name}"
        b.add(q, r, A, f"{label}: 평균 자기자본 수익률(%)", src, f"csv:{sel}|mean_equity_return_pct", n=f"csv:{sel}|rows")
        if rule != "R1_always_wait":
            b.add(q, r, A, f"{label}: 매수 중 손해 확률", src, f"csv:{sel}|loss_probability_among_buys", text=f"csv:{sel}|loss_probability_all",
                  note="value_text는 전체 구·월 중 손해 확률")  # fmt: skip
            b.add(q, r, A, f"{label}: 매수분 하위 10% 순이득(%p)", src, f"csv:{sel}|p10_net_gain_pp_among_buys",
                  text=f"csv:{sel}|p10_equity_return_pct_among_buys", note="value_text는 자기자본 대비 %")  # fmt: skip
        if rule != "R0_always_buy":
            b.add(q, r, A, f"{label}: − 항상 매수, 자기자본 수익률(%p)", src, f"csv:{sel}|diff_vs_always_buy_equity_pct",
                  f"csv:{sel}|ci_lo", f"csv:{sel}|ci_hi", text=f"csv:{sel}|status")  # fmt: skip
    src = f"{SEL3}/12f_rules_from_2011/loss_by_year.csv"
    for year in range(2011, 2025):
        sel = f"purchase_year={year}"
        b.add(q, r, A, f"12f {year}년 매수: 손해 비율(공통 비용 C1)", src, f"csv:{sel}|loss_share_C1", n=f"csv:{sel}|rows",
              text=f"csv:{sel}|loss_share_S1", note="value_text는 S1(매수 쪽 취득세 포함) 기준")  # fmt: skip


def human_labels(b: Builder) -> None:
    """Study v2 §12.5 kit: two team members labelled 200 titles (human basis, separate from AI basis)."""
    q, r = "측정 검증", "사람 기준"
    s = f"{HUMAN}/more_label_scores.json"
    note = "조원 2명·200건(기획안의 300건보다 적음); 연구 v2 제목 분류기만 채점"
    b.add(q, r, A, "사람 간 Cohen κ", s, "json:inter_annotator/cohen_kappa", n="json:n", note=note)
    b.add(q, r, A, "사람 간 일치율", s, "json:inter_annotator/percent_agreement", n="json:n", text="json:inter_annotator/disagreements",
          note="value_text는 불일치 건수")  # fmt: skip
    for k, label in (("1", "1번 라벨러"), ("2", "2번 라벨러")):
        for cls in ("중립", "상승", "하락"):
            b.add(q, r, A, f"{label} 라벨 분포: {cls}", s, f"json:label_counts_{k}/{cls}")
    for key, label in (("vs_label_1", "1번 라벨러 기준"), ("vs_label_2", "2번 라벨러 기준"), ("vs_adjudicated", "두 사람이 일치한 항목 기준")):
        b.add(q, r, A, f"분류기, {label}: 정확도", s, f"json:{key}/accuracy", n=f"json:{key}/n",
              text=f"json:{key}/accuracy_population_weighted", note="value_text는 모집단 가중 정확도")  # fmt: skip
        b.add(q, r, A, f"분류기, {label}: macro-F1", s, f"json:{key}/macro_f1")
        b.add(q, r, A, f"분류기, {label}: Cohen κ(기획안 기준 0.6)", s, f"json:{key}/cohen_kappa")
        for cls in ("낙관", "중립", "비관"):
            b.add(q, r, A, f"분류기, {label}: '{cls}'라고 예측한 것의 정확도", s, f"json:{key}/by_predicted_class/{cls}/accuracy",
                  n=f"json:{key}/by_predicted_class/{cls}/n")  # fmt: skip
    b.add(q, r, A, "조정 라벨이 있는가(불일치 항목)", s, text="json:adjudication/complete", n="json:adjudication/covered",
          note="조정 라벨 없음; n은 두 사람이 일치한 항목 수")  # fmt: skip
    s1 = f"{HUMAN}/more_label_scores_labeller1_only_20261203.json"
    b.add(q, r, A, "1번 라벨러만으로 낸 2026-12-03 채점: 분류기 정확도(보존본)", s1, "json:vs_label_1/accuracy", n="json:n",
          text="json:inter_annotator_status")  # fmt: skip


def youtuber_channels(b: Builder) -> None:
    """Study v2 §17 YouTuber forecasts (titles/descriptions labelled by AI, no transcripts; channels anonymised)."""
    q, r = "RQ 밖", "그 밖의 시도"
    s = f"{PR.rsplit('/', 1)[0]}/youtube_channels/public_summary.json"
    note = "제목·설명란 AI 라벨(자막 미사용), 12개월 기한, 사후·탐색적"
    b.add(q, r, A, "유튜버 예측: 채점된 예측 수 / 수집 채널 수", s, "json:main_default_h12/scored", n="json:collection/channels_final",
          text="json:collection/halves", note="value_text는 수집 기간(반기)")  # fmt: skip
    for key, label in (("vs_momentum", "직전 추세 지속"), ("vs_always_up", "항상 상승"), ("vs_outlook", "연구기관 전망")):
        p = f"main_default_h12/{key}"
        b.add(q, r, A, f"유튜버 예측 적중률 − {label} 기준 적중률(12개월)", s, f"json:{p}/diff", f"json:{p}/ci95/0", f"json:{p}/ci95/1",
              f"json:{p}/n", text=f"json:{p}/rate_b", note=f"value_text는 {label} 기준의 적중률; " + note)  # fmt: skip
    b.add(q, r, A, "유튜버 예측 전체 적중률(12개월)", s, "json:main_default_h12/vs_momentum/rate_a", n="json:main_default_h12/vs_momentum/n", note=note)
    for d in ("상승", "하락"):
        p = f"main_default_h12/splits/direction/{d}"
        b.add(q, r, A, f"유튜버 '{d}' 예측의 적중률(12개월)", s, f"json:{p}/hit", n=f"json:{p}/n", text=f"json:{p}/always_up",
              note="value_text는 같은 예측에 '항상 상승'을 적용한 적중률")  # fmt: skip
    p = "main_default_h12/seoul_only_vs_momentum"
    b.add(q, r, A, "유튜버 예측(서울만) − 직전 추세 지속(12개월)", s, f"json:{p}/diff", f"json:{p}/ci95/0", f"json:{p}/ci95/1", f"json:{p}/n",
          text=f"json:{p}/rate_a", note="value_text는 서울 예측의 적중률")  # fmt: skip
    for key, label in (("vs_momentum", "직전 추세 지속"), ("vs_always_up", "항상 상승")):
        p = f"sensitivity_default_h6/{key}"
        b.add(q, r, A, f"유튜버 예측 − {label}(6개월 기한, 민감도)", s, f"json:{p}/diff", f"json:{p}/ci95/0", f"json:{p}/ci95/1", f"json:{p}/n",
              text=f"json:{p}/rate_a", note="value_text는 유튜버 적중률")  # fmt: skip
    s2 = f"{PR.rsplit('/', 1)[0]}/youtube_channels/channel_vs_always_up.json"
    b.add(q, r, A, "채널별 비교: 대상 채널 수(예측 10건 이상)", s2, "json:channels_tested")
    for base, label in (("always_up", "항상 상승"), ("fixed_direction", "한 방향 고정")):
        b.add(q, r, A, f"채널별 비교: {label}보다 홀름 기준 나은 채널 수 / 나쁜 채널 수", s2, f"json:summary/{base}/holm_better",
              n=f"json:summary/{base}/holm_worse", note="estimate = 나은 채널, n = 나쁜 채널")  # fmt: skip
    s3 = f"{PR.rsplit('/', 1)[0]}/youtube_channels/best_channel_split.json"
    b.add(q, r, A, "앞 기간 1등 채널의 뒤 기간 판정", s3, n="json:eligible_channels", text="json:verdict", note="n은 대상 채널 수")


def council(b: Builder) -> None:
    """Rows the review council asked for (record ## 21): the full §8 timing-control bundle, Q1, Clark-West,
    the minimum detectable effect, the deep-learning measure D, the weekly comparison, the YouTuber split."""
    s = f"{ITP}/public_artifacts/current/study_v2.json"
    study = _load(REPO / s)
    q = "RQ2"
    p = "primary/Q1"
    b.add(q, "대표", A, "Q1 h=1 설문 증분(S − F): 차이(%p)", s, f"json:{p}/diff_b_minus_a_pp", f"json:{p}/ci_95/0", f"json:{p}/ci_95/1",
          f"json:{p}/months", text=f"json:{p}/holm_p", note="사전등록 확증 검정; value_text는 홀름 p")  # fmt: skip
    for key in ("Q1", "Q2"):
        p = f"primary/{key}/clark_west"
        b.add(q, "대표", A, f"{key} h=1 Clark–West 검정 통계량", s, f"json:{p}/statistic", text=f"json:{p}/p_value", note="value_text는 p")
    b.add(q, "대표", A, "탐지 가능한 최소 MAE 차이(검정력 0.8, h=1, %p)", s, "json:power/mde_mae_difference_pp", n="json:power/months",
          text="json:power/mde_relative_to_f_mae", note="value_text는 F 모형 MAE 대비 비율")  # fmt: skip
    rob = study["robustness"]["comparisons"]
    labels = {"R1": "공표 시세 통제(R1)", "R2": "조사 기준일 이전 기사만(R2)", "R3": "가격 보도 기사 제외(R3)"}
    for i, c in enumerate(rob):
        if c["check"] == "R1" and c["a"] == "F+":
            continue  # already in the ported rows
        name = labels[c["check"]] + (" + 공표 시세 통제" if c["check"] == "R2" and c["a"] == "F+" else "")
        p = f"robustness/comparisons/{i}"
        b.add(q, "나중에 한 해석(§8)", A, f"§8 {name} h={c['horizon']} ({c['b']} − {c['a']}): 차이(%p)", s, f"json:{p}/diff_b_minus_a_pp",
              f"json:{p}/ci_95/0", f"json:{p}/ci_95/1", f"json:{p}/months", text=f"json:{p}/bh_q", note="value_text는 BH q; 사후 통제")  # fmt: skip
    v2 = study["bridge"]["v2"]
    for test in ("Q2 ridge h=1 (주)", "Q2 ridge h=3", "§8 R1 N+ − F+ h=1", "§8 R1 N+ − F+ h=3", "§8 R2 N_r2 − F h=1", "§8 R2 N_r2 − F h=3",
                 "§8 R2 N+_r2 − F+ h=1", "§8 R2 N+_r2 − F+ h=3", "§8 R3 N_r3 − F h=1", "§8 R3 N_r3 − F h=3", "weekly Q2"):  # fmt: skip
        i = find_index(v2, test=test)
        p = f"bridge/v2/{i}/D"
        b.add(q, "탐색(딥러닝 측정 D)", A, f"딥러닝 뉴스 측정 D: {test}(%p)", s, f"json:{p}/diff", f"json:{p}/ci_95/0", f"json:{p}/ci_95/1",
              text=f"json:{p}/bh_q", note="value_text는 BH q(Q2 주 검정은 홀름 p가 별도)")  # fmt: skip
    w = study["weekly"]["comparisons"]
    i = find_index(w, question="Q2")
    p = f"weekly/comparisons/{i}"
    b.add(q, "탐색(주간)", A, "주간 4주 앞 예측, 뉴스 추가(N − F): 차이(%p)", s, f"json:{p}/diff_b_minus_a_pp", f"json:{p}/ci_95/0",
          f"json:{p}/ci_95/1", f"json:{p}/weeks", text=f"json:{p}/bh_q", note="n은 주 수, value_text는 BH q")  # fmt: skip
    s3 = f"{PR.rsplit('/', 1)[0]}/youtube_channels/best_channel_split.json"
    for key, label in (("selected_by_rule", "규칙으로 고른 앞 기간 1등"), ("first_half_top_raw_hit_rate", "앞 기간 단순 적중률 1등")):
        p = f"{key}/second_half"
        b.add("RQ 밖", "그 밖의 시도", A, f"유튜버 앞·뒤 기간: {label}의 뒤 기간 '항상 상승' 기준 적중률", s3, f"json:{p}/vs_always_up/baseline_hit_rate",
              n=f"json:{p}/n", text=f"json:{p}/hit_rate", note="value_text는 그 채널의 뒤 기간 적중률")  # fmt: skip
    b.add("RQ 밖", "그 밖의 시도", A, "유튜버 앞·뒤 기간 성적의 순위상관", s3, "json:rank_correlation_first_vs_second_diff/rho",
          "json:rank_correlation_first_vs_second_diff/ci95/0", "json:rank_correlation_first_vs_second_diff/ci95/1", n="json:eligible_channels",
          text="json:boundary_month", note="value_text는 앞·뒤 기간 경계 월")  # fmt: skip


def supplement12(b: Builder) -> None:
    """Plan supplement 12 and its addendum (post hoc, exploratory; answers to the review council):
    few-block intervals, random abstention, symmetric regret, equity share, rate path, RQ1 MDE,
    skill scores, the dictionary and the classifier against the human labels, population-weighted kappa."""
    r = "고친 계산(보충 12)"
    src = f"{SEL4}/06p_rq1_mde/result.json"
    for key, label in (("06_dictionary_2014", "06단계 사전 지수 2014~2024(주)"), ("06x_ax_2011", "06x ax 지수 2011~2024")):
        p = f"json:results/{key}"
        b.add("RQ1", r, A, f"06p {label}: 탐지 가능한 최소 차이(%p, 양측 5%·검정력 80%)", src, f"{p}/mde_pp", text=f"{p}/mde_over_mean_change",
              note="value_text는 24개월 평균 변동률 대비 배수")  # fmt: skip
        b.add("RQ1", r, A, f"06p {label}: 24개월 평균 변동률(%) / 블록 부트스트랩 표준오차(%p)", src, f"{p}/mean_24m_change_pp",
              text=f"{p}/bootstrap_se_pp", note="value_text는 표준오차")  # fmt: skip
    src = f"{SEL4}/06q_12j_few_block_intervals/result.json"
    comps = (("RQ1", "06_dictionary_2014", "RQ1 06단계 낙관 − 비관"), ("RQ1", "06x_ax_2011", "RQ1 06x ax 지수 2011~"),
             ("KPI", "12c_L1_2014|R2_fixed_threshold", "12c 통념(임계 고정) − 항상 매수"),
             ("KPI", "12c_L1_2014|R2_updating_threshold", "12c 통념(임계 갱신) − 항상 매수"),
             ("KPI", "12c_L1_2014|R4_warning", "12c 경고 규칙 − 항상 매수"), ("KPI", "12c_L1_2014|R1_always_wait", "12c 항상 대기 − 항상 매수"),
             ("KPI", "12f_2011|R2_fixed_threshold", "12f(2011-07~) 통념(임계 고정) − 항상 매수"),
             ("KPI", "12f_2011|R2_updating_threshold", "12f(2011-07~) 통념(임계 갱신) − 항상 매수"),
             ("KPI", "12f_2011|R4_warning", "12f(2011-07~) 경고 규칙 − 항상 매수"),
             ("KPI", "12f_2011|R1_always_wait", "12f(2011-07~) 항상 대기 − 항상 매수"))  # fmt: skip
    for q, key, label in comps:
        p = f"json:results/{key}"
        for k in ("4", "5", "6"):
            b.add(q, r, A, f"06q·12j {label}: Ibragimov–Müller 구간 q={k}(%p)", src, f"{p}/estimate", f"{p}/im/{k}/ci_95/0",
                  f"{p}/im/{k}/ci_95/1", text=f"{p}/im/{k}/status",
                  note="추정값은 전체 표본의 차이, 구간은 시간 순서 q개 구간 추정치의 t 구간(구간이 비면 계산 불가)")  # fmt: skip
        for k in ("12", "24", "36"):
            b.add(q, r, A, f"06q·12j {label}: 이동 블록 {k}개월 구간(%p)", src, f"{p}/estimate", f"{p}/block/{k}/ci_95/0",
                  f"{p}/block/{k}/ci_95/1", note="블록이 적어 실제보다 좁을 수 있는 구간; 24개월이 기존 보고 구간")  # fmt: skip
    src = f"{SEL4}/12k_random_abstention/result.json"
    for sample, slabel in (("12c_L1_2014", "12c 2014-02~2024-10"), ("12f_2011", "12f 2011-07~2024-10")):
        for rule, name in (("R2_fixed_threshold", "통념(임계 고정)"), ("R2_updating_threshold", "통념(임계 갱신)"), ("R4_warning", "경고 규칙")):
            p = f"json:results/{sample}|{rule}"
            b.add("KPI", r, A, f"12k {slabel}, {name}: 규칙의 실제 평균 순이득(%p)", src, f"{p}/actual_mean_net_gain_pp",
                  text=f"{p}/expected_mean_net_gain_pp", note="value_text는 같은 매수 비율로 무작위로 기다릴 때의 기대 평균")  # fmt: skip
            b.add("KPI", r, A, f"12k {slabel}, {name}: 매수 달 − 대기 달 평균 순이득 차(%p), IM q=5", src, f"{p}/conditional_difference/estimate",
                  f"{p}/conditional_difference/im/5/ci_95/0", f"{p}/conditional_difference/im/5/ci_95/1", text=f"{p}/buy_share",
                  note="value_text는 규칙의 매수 비율")  # fmt: skip
    src = f"{SEL4}/12i_symmetric_regret/symmetric_regret.csv"
    for sample in ("2014-02~2024-10", "2011-07~2024-10", "2012-01~2024-10(갱신 임계 평가 달)"):
        for rule, name in (("R0_always_buy", "항상 매수"), ("R2_updating_threshold", "통념(임계 갱신)"), ("R4_warning", "경고 규칙"), ("R1_always_wait", "항상 대기")):
            sel = f"sample={sample};rule={rule}"
            if lookup(src, f"count:{sel}|*") != 1:
                continue
            b.add("KPI", r, A, f"12i {sample}, {name}: 평균 후회(%p)", src, f"csv:{sel}|mean_regret_pp", n=f"csv:{sel}|rows",
                  text=f"csv:{sel}|p90_regret_pp", note="후회 = 그 구·월의 max(순이득, 0) − 규칙의 이득; value_text는 90분위")  # fmt: skip
    src = f"{SEL4}/12g_equity_share/result.json"
    for e in ("0.3", "0.4", "0.5", "0.6"):
        p = f"json:results/all_2014-01_2024-10/{e}/R0_always_buy"
        b.add("KPI", r, A, f"12g 자기자본 비율 {e}, 항상 매수: 평균 자기자본 수익률(%)", src, f"{p}/mean_equity_return_pct",
              text=f"{p}/p10_equity_return_pct_among_buys", note="value_text는 매수분 하위 10%(자기자본 대비 %); 손익분기는 30% 가정 그대로")  # fmt: skip
    src = f"{SEL4}/12h_rate_path/rate_path.csv"
    for cost, clabel in (("C1_가", "지금과 같음"), ("C1_나", "실현 기준금리 평균"), ("C1_다_1", "전세 대출 금리 −1%p"), ("C1_다_2", "전세 대출 금리 −2%p")):
        for rule, name in (("R2_fixed_threshold", "통념(임계 고정)"), ("R2_updating_threshold", "통념(임계 갱신)"), ("R4_warning", "경고 규칙")):
            sel = f"cost={cost};rule={rule}"
            b.add("KPI", r, A, f"12h 비용 {cost}({clabel}): {name} − 항상 매수(%p)", src, f"csv:{sel}|diff_vs_always_buy_pp",
                  f"csv:{sel}|ci_lo", f"csv:{sel}|ci_hi", n=f"csv:{sel}|rows", note="기존 24개월 블록 구간(블록이 적어 실제보다 좁을 수 있음)")  # fmt: skip
        sel = f"cost={cost};rule=R0_always_buy"
        b.add("KPI", r, A, f"12h 비용 {cost}({clabel}): 항상 매수 평균 순이득(%p)", src, f"csv:{sel}|mean_net_gain_pp", n=f"csv:{sel}|rows",
              text=f"csv:{sel}|loss_share_among_buys", note="value_text는 매수 중 손해 비율")  # fmt: skip
    src = f"{SEL4}/12h_rate_path/rate_path_loss_by_year.csv"
    for cost in ("C1_가", "C1_나", "C1_다_1", "C1_다_2"):
        for year in range(2014, 2025):
            sel = f"cost={cost};purchase_year={year}"
            b.add("KPI", r, A, f"12h 비용 {cost}, {year}년 매수: 항상 매수 중 손해 비율", src, f"csv:{sel}|loss_share", n=f"csv:{sel}|rows",
                  text=f"csv:{sel}|mean_cost_pp", note="value_text는 평균 비용(%p); C1_가가 지금과 같은 비용")  # fmt: skip
    src = f"{SEL4}/10g_skill_scores/skill_scores.csv"
    for design, dlabel in (("fixed_split", "고정 분할"), ("expanding_10e", "매월 재학습(10e)")):
        for model in ("직전 변동률 지속", "선형회귀", "랜덤포레스트", "XGBoost"):
            for group in ("baseline", "B0", "B1", "B2"):
                sel = f"design={design};model={model};feature_group={group}"
                if lookup(src, f"count:{sel}|*") != 1:
                    continue
                b.add("RQ2", r, A, f"10g 24개월 {dlabel}, {model} {group}: 기술 점수(1 − MAE/과거 평균 MAE)", src, f"csv:{sel}|skill",
                      text=f"csv:{sel}|mae_pp", note="0보다 작으면 과거 평균보다 나쁨; value_text는 MAE(%p)")  # fmt: skip
    s = f"{ITP}/public_artifacts/current/study_v2.json"
    b.add("RQ2", "대표", A, "C2 재현 창 2016~2019 h=3 Clark–West 검정 통계량", s, "json:replication/confirmatory/C2/clark_west/statistic",
          text="json:replication/confirmatory/C2/clark_west/p_value", note="value_text는 p")  # fmt: skip
    q = "측정 검증"
    src = f"{SEL4}/13x_measures_vs_humans/result.json"
    b.add(q, r, A, "13x 기획안 재현 분석의 16단어 방향 사전: 점수가 매겨진 제목 비율(사람 라벨 200건 중)", src, "json:dictionary/scored_share",
          n="json:dictionary/scored", text="json:dictionary/titles", note="n은 점수가 매겨진 제목 수, value_text는 전체 제목 수")  # fmt: skip
    for who, wlabel in (("labeller_1", "1번 라벨러"), ("labeller_2", "2번 라벨러"), ("agreed", "두 사람이 일치한 항목")):
        p = f"json:dictionary/vs_{who}"
        b.add(q, r, A, f"13x 16단어 사전 대 {wlabel}: 정확도(점수가 매겨진 제목)", src, f"{p}/accuracy", n=f"{p}/n", text=f"{p}/cohen_kappa",
              note="사람 기준; value_text는 κ")  # fmt: skip
    for truth, tlabel in (("agreed", "일치 항목 기준"), ("labeller_1", "1번 라벨러 기준")):
        p = f"json:simulation/{truth}"
        b.add(q, r, A, f"13x 월 지수 신뢰도 모의실험({tlabel}): 참 지수와 측정 지수의 상관(중앙값)", src, f"{p}/correlation_q025_median_q975/1",
              f"{p}/correlation_q025_median_q975/0", f"{p}/correlation_q025_median_q975/2", n=f"{p}/months",
              note="가정에 기댄 모의실험(분류기 혼동 행렬을 키트에서 추정, 보류 기간 월별 제목 수); 구간은 반복의 2.5·97.5% 분위")  # fmt: skip
        b.add(q, r, A, f"13x 월 지수 신뢰도 모의실험({tlabel}): 측정 지수의 감쇠 기울기(중앙값)", src, f"{p}/attenuation_slope_q025_median_q975/1",
              f"{p}/attenuation_slope_q025_median_q975/0", f"{p}/attenuation_slope_q025_median_q975/2", n=f"{p}/months",
              note="가정에 기댄 모의실험; 1이면 크기 보존, 작을수록 효과가 작게 보임")  # fmt: skip
    src = f"{SEL4}/13y_weighted_kappa/result.json"
    for pair, plabel in (("classifier_vs_labeller_1", "분류기 대 1번 라벨러"), ("classifier_vs_labeller_2", "분류기 대 2번 라벨러"),
                         ("classifier_vs_agreed", "분류기 대 두 사람 일치 항목"), ("labeller_1_vs_labeller_2", "1번 대 2번 라벨러(사람 간)")):  # fmt: skip
        p = f"json:results/{pair}"
        b.add(q, r, A, f"13y {plabel}: 모집단 가중 κ", src, f"{p}/kappa_population_weighted", f"{p}/ci_95/0", f"{p}/ci_95/1", n=f"{p}/n",
              text=f"{p}/kappa_unweighted", note="층(분류기 예측 클래스)을 모집단 제목 수로 가중; 구간은 층별 부트스트랩 2000회; value_text는 가중 안 한 κ")  # fmt: skip
    b.add(q, r, A, "13y 사람 대 AI 라벨 κ: 계산하지 못함(이유)", src, text="json:ai_labels/status")


def supplement13(b: Builder) -> None:
    """Plan supplement 13 (post hoc, exploratory): the proposal's LLM-label rule. The v2 news comparisons
    rerun with two non-LLM indices; the human-label kit extended to 300 titles (200 + 100)."""
    r = "고친 계산(보충 13)"
    src = f"{SEL5}/13z_nonllm_news/nonllm_news.csv"
    for index, ilabel in (("dictionary", "16단어 사전(LLM 미사용)"), ("sopmi", "SO-PMI 자동 사전(LLM 미사용)"),
                          ("classifier(참고)", "분류기(LLM 라벨로 학습, 참고)")):  # fmt: skip
        for check, h, label in (("Q2", 1, "Q2 h=1 N − F"), ("R1", 1, "§8 R1 h=1 N+ − F+"), ("R1", 3, "§8 R1 h=3 N+ − F+")):
            sel = f"index={index};check={check};horizon={h}"
            qcol = "stored_bh_or_holm" if index.startswith("classifier") else "bh_q"
            b.add("RQ2", r, A, f"13z {ilabel}: {label} MAE 차이(%p)", src, f"csv:{sel}|diff_b_minus_a", f"csv:{sel}|ci_lo", f"csv:{sel}|ci_hi",
                  f"csv:{sel}|months", text=f"csv:{sel}|{qcol}",
                  note="value_text는 BH q(이 보충의 6개 비교 가족); 분류기 행은 원래 v2의 홀름(Q2) 또는 BH q")  # fmt: skip
    s = f"{SEL5}/13z_nonllm_news/result.json"
    for index, ilabel in (("dictionary", "16단어 사전"), ("sopmi", "SO-PMI")):
        p = f"json:coverage/{index}"
        b.add("RQ2", r, A, f"13z {ilabel}: 점수가 매겨진 제목 비율", s, f"{p}/titles_scored_share", n=f"{p}/articles",
              text=f"{p}/district_months_seoul_fallback_share", note="value_text는 구·월 중 서울 값으로 대체한 비율")  # fmt: skip
    b.add("RQ2", r, A, "13z 분류기 지수 경로로 저장값 재현 확인", s, text="json:reproduction_with_classifier_index/passed")
    q, r = "측정 검증", "사람 기준(300건)"
    for f, nlabel in (("more_label_scores_ext100.json", "추가 100건"), ("more_label_scores_300.json", "합친 300건")):
        s = f"{HUMAN}/{f}"
        note = "조원 2명; 층화 표본(처음 200건 + 추가 100건)"
        b.add(q, r, A, f"{nlabel}: 사람 간 Cohen κ", s, "json:inter_annotator/cohen_kappa", n="json:n", note=note)
        b.add(q, r, A, f"{nlabel}: 사람 간 일치율", s, "json:inter_annotator/percent_agreement", n="json:n",
              text="json:inter_annotator/disagreements", note="value_text는 불일치 건수")  # fmt: skip
        for key, label in (("vs_label_1", "1번 라벨러 기준"), ("vs_label_2", "2번 라벨러 기준"), ("vs_adjudicated", "두 사람이 일치한 항목 기준")):
            b.add(q, r, A, f"{nlabel}, 분류기, {label}: 정확도", s, f"json:{key}/accuracy", n=f"json:{key}/n",
                  text=f"json:{key}/accuracy_population_weighted", note="value_text는 모집단 가중 정확도")  # fmt: skip
            b.add(q, r, A, f"{nlabel}, 분류기, {label}: Cohen κ(가중 안 함)", s, f"json:{key}/cohen_kappa", n=f"json:{key}/n")


def llm_gate(b: Builder) -> None:
    """Supplement 13 addendum: the proposal's rule (section 4.2) - human vs LLM-label kappa >= 0.6 allows LLM labels.
    Same model and prompt as the v2 training labels, titles only; stratified kit (provisional verdict)."""
    q, r = "측정 검증", "사람 대 LLM 라벨(기획안 규칙)"
    s = f"{LLMK}/result.json"
    for scope, slabel in (("scope_300", "300건"), ("scope_200", "처음 200건")):
        for key, label in (("llm_vs_labeller_1", "LLM 라벨 대 1번 라벨러"), ("llm_vs_labeller_2", "LLM 라벨 대 2번 라벨러"),
                           ("llm_vs_agreed_items", "LLM 라벨 대 두 사람 일치 항목"), ("classifier_vs_labeller_1", "분류기 대 1번 라벨러"),
                           ("classifier_vs_labeller_2", "분류기 대 2번 라벨러"), ("classifier_vs_agreed_items", "분류기 대 두 사람 일치 항목"),
                           ("human_vs_human", "1번 대 2번 라벨러(사람 간)")):  # fmt: skip
            p = f"json:{scope}/{key}"
            b.add(q, r, A, f"{slabel}, {label}: 층 가중 κ", s, f"{p}/kappa_population_weighted", f"{p}/ci_95/0", f"{p}/ci_95/1", n=f"{p}/n",
                  text=f"{p}/kappa_unweighted", note="층(분류기 예측)을 모집단 비율로 가중; 구간은 층별 부트스트랩 2000회; value_text는 가중 안 한 κ")  # fmt: skip
        b.add(q, r, A, f"층화 {slabel}(보조): 기획안 규칙 판정(세 비교 모두 같을 때)", s, text=f"json:{scope}/gate_verdict", n=f"json:{scope}/n",
              note="층화 표본의 판정(보조); 기획안 판정은 단순 무작위 300건")  # fmt: skip
    b.add(q, r, A, "LLM 배치: 보낸 제목 수 / 추정 비용(USD)", s, "json:llm/titles_sent", text="json:llm/cost_usd_estimate", note="제목만(본문 없음); 청구서 금액 아님")
    b.add(q, r, A, "재현성: 원래 학습 라벨과 새 LLM 라벨의 일치율", s, "json:retest_original_training_labels/agreement",
          n="json:retest_original_training_labels/n", text="json:retest_original_training_labels/cohen_kappa", note="value_text는 κ")  # fmt: skip
    p = "json:random_300"
    for key, label in (("human_vs_human", "1번 대 2번 라벨러(사람 간)"), ("classifier_vs_labeller_1", "분류기 대 1번 라벨러"),
                       ("classifier_vs_labeller_2", "분류기 대 2번 라벨러"), ("classifier_vs_agreed_items", "분류기 대 두 사람 일치 항목"),
                       ("llm_vs_labeller_1", "LLM 라벨 대 1번 라벨러"), ("llm_vs_labeller_2", "LLM 라벨 대 2번 라벨러"),
                       ("llm_vs_agreed_items", "LLM 라벨 대 두 사람 일치 항목")):  # fmt: skip
        b.add(q, r, A, f"단순 무작위 300건(주), {label}: Cohen κ", s, f"{p}/{key}/cohen_kappa", f"{p}/{key}/ci_95/0", f"{p}/{key}/ci_95/1",
              n=f"{p}/{key}/n", text=f"{p}/{key}/agreement", note="가중 없는 κ(무작위 표본); 구간은 항목 부트스트랩 2000회 seed 48; value_text는 일치율")  # fmt: skip
    b.add(q, r, A, "단순 무작위 300건(주): 기획안 규칙 판정(확정)", s, text=f"{p}/gate_verdict", n=f"{p}/n",
          note="기획안 4.2절 판정은 이 표본의 사람 대 LLM κ 점추정")  # fmt: skip


def supplement14(b: Builder) -> None:
    """Plan supplement 14 (post hoc, exploratory): SHAP of the frozen 24-month XGBoost B1 refit (09s) and
    STL seasonal decomposition of the KB Seoul index, the 25-gu median price and Seoul trades (03t)."""
    q, r = "RQ2", "참고(보충 14 모델 설명)"
    nature = "사후·탐색적(보충 14); SHAP은 모델이 무엇에 기대는지의 설명이지 예측력·인과의 증거가 아님"
    s = f"{SEL5}/09s_shap/result.json"
    b.add(q, r, A, "09s XGBoost B1(+뉴스) 24개월 다시 학습한 시험 MAE(%p)", s, "json:model/refit_mae_pp", n="json:model/n_test",
          text="json:model/stored_mae_pp", note=f"value_text는 09단계 저장값; {nature}")  # fmt: skip
    b.add(q, r, A, "09s 평균 |SHAP| 상위 10개가 09단계 저장값과 같은 순서인지", s, "json:stage09_check/max_abs_difference",
          text="json:stage09_check/same_order", note=f"estimate는 최대 절대 차이(허용 1e-6); {nature}")  # fmt: skip
    src = f"{SEL5}/09s_shap/shap_ranking_b1_test.csv"
    for rank in range(1, 6):
        b.add(q, r, A, f"09s B1 시험 748행 평균 |SHAP| {rank}위 변수(%p)", src, f"csv:rank={rank}|mean_abs_shap_pp",
              text=f"csv:rank={rank}|label", note=f"value_text는 변수 이름; {nature}")  # fmt: skip
    for feat, flabel in (("news_tone", "뉴스 논조"), ("news_count", "뉴스 기사 수")):
        p = f"json:news_ranks/{feat}"
        b.add(q, r, A, f"09s B1 {flabel}: 평균 |SHAP|(%p)", s, f"{p}/mean_abs_shap_pp", text=f"{p}/rank",
              note=f"value_text는 22개 변수 중 순위; {nature}")  # fmt: skip
        b.add(q, r, A, f"09s B1 {flabel}: 전체 평균 |SHAP| 대비 비중", s, f"{p}/share_of_total", note=nature)
    src = f"{SEL5}/09s_shap/shap_news_by_year.csv"
    for scope, years, slabel in (("test", range(2022, 2025), "시험"), ("train", range(2014, 2020), "학습")):
        for year in years:
            sel = f"origin_year={year};feature=news_tone;scope={scope}"
            b.add(q, r, A, f"09s B1 뉴스 논조 평균 SHAP, {slabel} 원점 {year}년(%p)", src, f"csv:{sel}|mean_shap_pp", n=f"csv:{sel}|rows",
                  text=f"csv:{sel}|direction", note=f"value_text는 예측을 올리는지 내리는지; {nature}")  # fmt: skip
    src = f"{SEL5}/09s_shap/shap_ranking_b2_test.csv"
    for feat, flabel in (("news_tone", "뉴스 논조"), ("topic_2_share", "토픽 2 비중"), ("topic_1_share", "토픽 1 비중"), ("news_count", "뉴스 기사 수")):
        b.add(q, r, A, f"09s 보조 B2(+뉴스·토픽) {flabel}: 평균 |SHAP|(%p)", src, f"csv:feature={feat}|mean_abs_shap_pp",
              text=f"csv:feature={feat}|rank", note=f"value_text는 24개 변수 중 순위; {nature}")  # fmt: skip
    p = "json:notebook02_secondary"
    b.add(q, r, B, "09s 보조 노트북 02 XGBoost 다시 학습한 시험 MAE(%p)", s, f"{p}/refit_mae_pp", n=f"{p}/n_test", text=f"{p}/rerun_mae_pp",
          note=f"기획안 재현 분석 코드가 노트북 코드 그대로 다시 학습; value_text는 재실행값; 뉴스 변수 없음; {nature}")  # fmt: skip
    src = f"{SEL5}/09s_shap/shap_ranking_notebook02_test.csv"
    b.add(q, r, B, "09s 보조 노트북 02 XGBoost 계약월: 평균 |SHAP|(%p)", src, "csv:feature=계약월|mean_abs_shap_pp",
          text="csv:feature=계약월|rank", note=f"value_text는 9개 변수 중 순위; 계절 분해와 함께 읽음; {nature}")  # fmt: skip

    r = "참고(보충 14 계절 분해)"
    nature = "사후·탐색적(보충 14); STL(주기 12, robust), 100×log, 2014-01~2026-10"
    src = f"{SEL5}/03t_stl_seasonality/stl_summary.csv"
    chg = f"{SEL5}/03t_stl_seasonality/stl_changes_by_horizon.csv"
    for series in ("KB 서울 매매지수", "25개 구 ㎡당 중위가의 중앙값", "서울 거래 수"):
        sel = f"series={series}"
        b.add(q, r, A, f"03t {series}: 계절 진폭(달별 평균 계절 성분의 최고 − 최저, %)", src, f"csv:{sel}|seasonal_amplitude_pp",
              n=f"csv:{sel}|months", text=f"csv:{sel}|seasonal_strength", note=f"value_text는 계절 강도(Hyndman); {nature}")  # fmt: skip
        b.add(q, r, A, f"03t {series}: 계절 성분이 가장 높은 달", src, f"csv:{sel}|peak_month", text=f"csv:{sel}|trough_month",
              note=f"value_text는 가장 낮은 달; {nature}")  # fmt: skip
        b.add(q, r, A, f"03t {series}: 계절 진폭 / 24개월 변화의 중앙 절대값", src, f"csv:{sel}|amplitude_over_median_abs_24m_change", note=nature)
        b.add(q, r, A, f"03t {series}: 1개월 변화율의 달 효과 Kruskal–Wallis H", src, f"csv:{sel}|kw_h", text=f"csv:{sel}|kw_p",
              note=f"value_text는 p(자기상관 무시·보정 없음, 서술 목적); {nature}")  # fmt: skip
        for h in (1, 3, 24):
            hs = f"{sel};horizon_months={h}"
            b.add(q, r, A, f"03t {series}: h={h}개월 계절 성분 변화 / 실제 변화(평균 절대값 비율)", chg, f"csv:{hs}|seasonal_to_actual_mean_abs",
                  n=f"csv:{hs}|pairs", text=f"csv:{hs}|variance_share", note=f"value_text는 분산 비율 var(Δs)/var(Δy); {nature}")  # fmt: skip
    s = f"{SEL5}/03t_stl_seasonality/result.json"
    for h in ("1", "3"):
        p = f"json:kb_seasonal_vs_study_v2_mae/{h}"
        b.add(q, r, A, f"03t KB 서울 h={h}개월 계절 성분 변화의 평균 절대값(%p) / 연구 v2 R1 F+ 시험 MAE", s, f"{p}/ratio",
              text=f"{p}/f_plus_test_mae_pp", note=f"value_text는 F+ 시험 MAE(%p); {nature}")  # fmt: skip


def supplement15(b: Builder) -> None:
    """Plan supplement 15 and its addenda (post hoc, exploratory, each fixed before computing): RQ1 with the SO-PMI
    and local KLUE sentiment indices plus a tercile sensitivity (06s, 06k); LLM labels re-tested on the random 300
    with the human labellers' instructions; RQ2 v2 design with the direction/event-study rule index (13r)."""
    nature = "사후·탐색적(보충 15, 계산 전 기록); 06단계 결과와 기획안 판정을 바꾸지 않음"
    q, r = "RQ1", "보충 15(측정 바꾸기)"
    for step, csvn, items in (("06s_rq1_sopmi", "rq1_sopmi.csv", (("sopmi_tercile_2014", "SO-PMI 자동 사전 지수, 상·하위 1/3 달"),
                                                                 ("dictionary_tercile_2014", "16단어 사전 지수, 상·하위 1/3 달(애매한 달 제외)"))),
                              ("06k_rq1_klue", "rq1_klue.csv", (("klue_2014", "로컬 KLUE 금융뉴스 감성 지수, 0 기준"),
                                                               ("klue_tercile_2014", "로컬 KLUE 금융뉴스 감성 지수, 상·하위 1/3 달")))):  # fmt: skip
        src = f"{SEL5}/{step}/{csvn}"
        for a, label in items:
            sel = f"csv:analysis={a}"
            b.add(q, r, A, f"{step[:3]} {label}: 낙관 − 비관 24개월 변동률(%p), 24개월 블록 구간", src, f"{sel}|difference_pp",
                  f"{sel}|ci_lo", f"{sel}|ci_hi", n=f"{sel}|nonoverlap_blocks", note=f"매수월 2014-01~2024-10, 06단계 함수 그대로; {nature}")
            b.add(q, r, A, f"{step[:3]} {label}: 낙관 달 수 / 비관 달 수", src, f"{sel}|optimistic_months", n=f"{sel}|pessimistic_months", note=nature)
            b.add(q, r, A, f"{step[:3]} {label}: Welch p(독립 가정) / Cohen's d", src, f"{sel}|welch_p", text=f"{sel}|cohens_d",
                  note=f"value_text는 Cohen's d; 기준 p < 0.05 그리고 |d| ≥ 0.2; {nature}")  # fmt: skip
    src = f"{SEL5}/06s_rq1_sopmi/rq1_sopmi.csv"
    b.add(q, r, A, "06s SO-PMI 자동 사전 지수, 0 기준: 낙관 달 수 / 비관 달 수", src, "csv:analysis=sopmi_2014|optimistic_months",
          n="csv:analysis=sopmi_2014|pessimistic_months", text="csv:analysis=sopmi_2014|status",
          note=f"지수가 모든 달 양수라 0 기준으로는 나눌 수 없음(계산 불가), 그래서 상·하위 1/3로 비교; {nature}")  # fmt: skip
    b.add(q, r, A, "06s 06단계 사전 지수로 같은 경로를 돌렸을 때 06단계와의 최대 차이", f"{SEL5}/06s_rq1_sopmi/result.json",
          "json:results/stage06_dictionary_2014_check/reproduces_stage06/max_abs_difference", note="재현 확인(0이어야 함)")
    q, r = "RQ2", "보충 15(규칙 지수)"
    src = f"{SEL5}/13r_rq2_rule/rq2_rule.csv"
    for check, h in (("Q2", 1), ("R1", 1), ("R1", 3)):
        sel = f"csv:check={check};horizon={h}"
        b.add(q, r, A, f"13r 규칙 지수(방향·사건연구 분석) {check} h={h}: 뉴스 추가 MAE 차이(%p)", src, f"{sel}|diff_b_minus_a",
              f"{sel}|ci_lo", f"{sel}|ci_hi", n=f"{sel}|months", text=f"{sel}|bh_q",
              note=f"value_text는 세 비교의 BH q; 구간은 결측 달 때문에 계산되지 않음; 13z와 같은 경로(사전 지수로 13z 재현); {nature}")  # fmt: skip
        b.add(q, r, A, f"13r 규칙 지수 {check} h={h}: 디볼드–마리아노 p", src, f"{sel}|dm_p", note=nature)
    q, r = "측정 검증", "보충 15(LLM 지시문 재검정)"
    s = f"{LLMK}/codebook_random300.json"
    for model in ("claude-sonnet-5-5", "claude-opus-5-5"):
        for key, label in (("llm_vs_labeller_1", "1번 라벨러"), ("llm_vs_labeller_2", "2번 라벨러"), ("llm_vs_agreed_items", "두 사람 일치 항목")):
            p = f"json:models/{model}/{key}"
            b.add(q, r, A, f"사람 안내문 지시문 LLM 라벨({model}) 대 {label}: Cohen κ(무작위 300건)", s, f"{p}/cohen_kappa", f"{p}/ci_95/0",
                  f"{p}/ci_95/1", n=f"{p}/n", text=f"{p}/agreement",
                  note="value_text는 일치율; 구간은 항목 부트스트랩 2000회 seed 48; 결과를 본 뒤 지시문·모델을 바꾼 재검정(보충 15의 2), 기획안 판정(불허)은 바꾸지 않고 이 라벨로 다시 계산하지 않음")  # fmt: skip


def build() -> tuple[dict, pd.DataFrame, str]:
    _cache.clear()
    b = Builder()
    for part in (rq1, rq2, rq3, kpi):
        part(b)
    assert len(b.rows) == N_PORTED, len(b.rows)
    for row in b.rows:
        moved = _relabel(row)
        if moved:
            row["question"], row["role"] = moved
    for part in (corrected, loss_pattern, rq2_more, beyond, documented, supplement10, supplement11, human_labels, youtuber_channels, council, supplement12, supplement13, llm_gate, supplement14, supplement15):
        part(b)
    table = pd.DataFrame(b.rows, columns=COLUMNS)
    absent = [p for p in ABSENT_C_OUTPUTS if not (REPO / MSK / p).exists()]
    result = {
        "rule": "저장소 안 결과 파일의 값을 그대로 읽습니다(다시 계산하지 않음). 행마다 출처 파일(저장소 루트 기준 경로)과 읽은 위치(key)를 적었습니다.",
        "nature": "사후·탐색적 정리입니다. 질문별 선정(보충 9)과 최종 배치(2026-12-13), 고친 계산, 질문 밖 시도를 한 표에 모았습니다.",
        "rows": len(table),
        "ported_rows": N_PORTED,
        "relabelled_ported_rows": RELABEL_RULES,
        "rows_by_role": table.groupby("role", sort=False).size().to_dict(),
        "sources_not_found": b.missing,
        "notes": [
            "RQ1: 방향·사건연구 분석의 2020년 이후 4개월 결과는 지수와 시차를 결과를 본 뒤 골랐고, 기준월을 2007년으로 넓히면 사라지므로 주·둘째 결과에서 뺐습니다(역할 '빼낸 결과').",
            "RQ1: 같은 단지·면적 짝 가격에 따른 민감도는 RQ1의 보완(가격 측정)으로 둡니다.",
            "RQ2 기획안 원안(24개월)은 겹치지 않는 블록이 1개라 판정 기준을 계산할 수 없다는 사실로만 씁니다.",
            "RQ3 강건성: 11단계 출력의 '유형이 달라진 구 16개'는 번호를 그대로 비교한 값이라 쓰지 않고(역할 '폐기한 값'), 번호를 맞춘 값(7개, ARI 0.374)을 씁니다.",
            "KPI: 12c L=1(신호를 한 달 전 값으로) 값이 인용하는 값이고, 12b 값은 '신호를 같은 달 가격으로 만든 원 계산'입니다. 매수 손해 패턴 분석의 2011~2024년 표와 학습 기간 밖 검증이 공동 대표입니다.",
            "'고친 계산' 행: H1·H2·H3은 월 단위 값이 기준이고 행 단위 값은 README와 맞는지 확인용입니다. 14_gu24 행은 방향·사건연구 분석의 코드를 입력 일부를 바꿔 그대로 돌린 것입니다.",
            "유튜브+뉴스 앙상블의 유튜브 점수는 영상 자막을 포함해 AI가 매긴 점수이고, NSI와 ax 분류기의 기사 라벨도 AI 라벨입니다.",
            f"방향·사건연구 분석의 결과 폴더 중 {', '.join(absent) if absent else '(없음)'}은 입력 자료가 없어 만들 수 없으므로 실행하지 않았습니다.",
        ],
    }  # fmt: skip
    return result, table, markdown(table, result)


def _num(v) -> str:
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "—"
    return f"{v:,.4g}" if isinstance(v, float) else str(v)


def _isna(v) -> bool:
    return v is None or (isinstance(v, float) and np.isnan(v))


def markdown(table: pd.DataFrame, result: dict) -> str:
    lines = [
        "# 질문별 선정 결과",
        "",
        "`python analysis/build_results.py`가 만든 표입니다. 숫자는 모두 저장소 안 결과 파일에서 그대로 읽었고, 마지막 열이 그 파일입니다. "
        "열의 뜻과 행을 만드는 규칙은 `results/README.md`에 있습니다.",
        "",
        f"- 성격: {result['nature']}",
    ]
    lines += [f"- {n}" for n in result["notes"]]
    order = ["자료", "측정 검증", "RQ1", "RQ2", "RQ3", "KPI", "RQ 밖"]
    for q in order:
        part = table[table.question == q]
        lines += ["", f"## {q}", "", "| 역할 | 분석 | 값 | 추정 [구간] | n | 판정·상태 | 출처 |", "|---|---|---|---|---|---|---|"]
        for r in part.itertuples():
            ci = f" [{_num(r.lo)}, {_num(r.hi)}]" if not _isna(r.lo) else ""
            text = "" if _isna(r.value_text) else _num(r.value_text)
            lines.append(f"| {r.role} | {r.analysis} | {r.quantity} | {_num(r.estimate)}{ci} | {_num(r.n)} | {text} | `{r.source}` |")
        if q == "RQ1":
            c = part[part.quantity.str.startswith("사건연구 차이의 짝 − 구 중위가")]
            out = [q2.split("k=")[-1] for q2, lo, hi in zip(c.quantity, c.lo, c.hi, strict=True) if lo > 0 or hi < 0]
            lines += ["", f"- 표에서 읽음: 짝 − 구 중위가(C − A) 구간이 0을 벗어난 시차 k = {', '.join(out) if out else '없음'}."]
    if result["sources_not_found"]:
        lines += ["", "## 찾지 못한 출처", ""] + [
            f"- {m['question']} {m['quantity']}: {m['source']}" for m in result["sources_not_found"]
        ]
    return "\n".join(lines) + "\n"


def main() -> int:
    result, table, text = build()
    OUT.mkdir(exist_ok=True)
    table.to_csv(OUT / "selected.csv", index=False)
    (OUT / "selected.md").write_text(text, encoding="utf-8")
    (OUT / "selected.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(table)} rows -> results/selected.csv, results/selected.md, results/selected.json")
    if result["sources_not_found"]:
        print(f"sources not found: {len(result['sources_not_found'])}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
