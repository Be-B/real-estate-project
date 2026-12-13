"""19: side-by-side view of the re-implemented results and the published numbers of the buy-loss pattern analysis and
the direction and event-study analysis.

Signs and verdicts are compared, not values: the news index (the re-run analysis's lexicon tone versus
the direction analysis's classifier index) and the data (the re-run analysis's raw files versus
each analysis's own files and periods) differ. A different
verdict is reported next to the original; it is not a failed reproduction of the original code.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.proposal_run import config as frozen
from housing_workbench.select.common import sibling_project

# Read-only folder of the direction and event-study analysis outputs. Outputs record only the
# file names under poc/out (REFERENCE_FILES), never the folder's location. The folder is found
# through INTEGRATED_REFERENCE_OUT, else the team-repo layout (projects/mskim-ongoing next to this
# project); when neither exists the reference tables are reported as not found.


def _reference_out() -> Path:
    given = os.environ.get("INTEGRATED_REFERENCE_OUT")
    if given:
        return Path(given)
    sibling = sibling_project("mskim-ongoing")
    return (sibling if sibling else frozen.ROOT / "projects" / "mskim-ongoing") / "poc" / "out"


REFERENCE_OUT = _reference_out()
REFERENCE_FILES = (
    "matched2020/event_study_by_price.csv",
    "matched2007/event_study_by_price.csv",
    "lag2020/event_study.csv",
    "lag2020/event_study_intervals.csv",
    "matched2020/price_contrasts.csv",
    "oos2020/news_oos_scores.csv",
    "ds_supplement/boost_compare.csv",
)
B_README = "projects/apt-price-direction/README.md"
B_RERUN = "보충 7 재실행 요약(final/b_rerun/rerun_summary.md, 월 단위 의존 보정)"
# Published numbers of the buy-loss pattern analysis (README) and the 보충 7 month-level re-run, copied as published.
B_NUMBERS = {
    "H1": {
        "readme": (13.4, [12.1, 14.7], "행 단위 Welch, 2014-01~2024-10 매수월(02 노트북 자료)"),
        "rerun": (4.159853466464124, [-1.7754525534721404, 11.245454457166908],
                  "월 단위 Welch·블록 24 부트스트랩, 같은 자료"),
    },
    "H2": {
        "readme": (-5.1, [-7.1, -3.1], "행 단위 Welch(구간은 README에만 있고 코드 없음)"),
        "rerun": (-5.092535775063083, [-13.759837074232644, 6.634779556204271],
                  "월 단위 Welch·블록 12 부트스트랩, 같은 자료"),
    },
}  # fmt: skip
COLUMNS = ["topic", "item", "teammate_source", "teammate_value", "teammate_interval",
           "teammate_verdict", "teammate_verdict_interval", "ours_value", "ours_interval",
           "ours_verdict", "ours_verdict_interval", "same_sign", "same_verdict", "note",
           "ours_lag2_value", "ours_lag2_interval", "ours_lag2_verdict"]  # fmt: skip
EVENT_NOTE = ("판정은 균형 일치율 구간(하한 > 0.5 추종, 상한 < 0.5 역행)에 근거합니다. 값 옆 구간은 차이(낙관 − 비관)의 "
              "구간이고, 판정 근거 구간은 '판정 근거 구간' 칸에 따로 적었습니다.")  # fmt: skip


def zero_reading(interval) -> str:
    if interval is None or any(v is None or not np.isfinite(v) for v in interval):
        return "구간 없음"
    return "0 포함" if interval[0] <= 0 <= interval[1] else "0을 벗어남"


def _sign(value) -> float:
    return float(np.sign(value)) if value is not None and np.isfinite(value) else float("nan")


def _row(
    topic, item, source, t_value, t_interval, t_verdict, o_value, o_interval, o_verdict, note="",
    sign=True, verdicts=True, same=None, t_basis=None, o_basis=None,
):  # fmt: skip
    """One comparison row. ``verdicts`` False keeps the row out of the verdict count; ``same``
    overrides the verdict match (when the shown verdict text carries extra words); ``*_basis`` is
    the interval the verdict rests on when it is not the interval shown next to the value."""
    same_sign = None
    if sign and np.isfinite(_sign(t_value)) and np.isfinite(_sign(o_value)):
        same_sign = bool(_sign(t_value) == _sign(o_value))
    same_verdict = None
    if verdicts:
        same_verdict = bool(t_verdict == o_verdict) if same is None else bool(same)
    return {"topic": topic, "item": item, "teammate_source": source, "teammate_value": t_value,
            "teammate_interval": t_interval, "teammate_verdict": t_verdict,
            "teammate_verdict_interval": t_basis, "ours_value": o_value, "ours_interval": o_interval,
            "ours_verdict": o_verdict, "ours_verdict_interval": o_basis, "same_sign": same_sign,
            "same_verdict": same_verdict, "note": note}  # fmt: skip


def b_rows(step15: dict) -> list[dict]:
    rows = []
    for h, label in (
        ("H1", "전세가율 높음 − 낮음, 24개월 뒤(%p)"),
        ("H2", "인상기 − 동결기, 12개월 뒤(%p)"),
    ):
        ours = step15[h]
        months = (
            f"매수월 {ours['buy_months'][0]}~{ours['buy_months'][1]}, 기획안 재현 분석의 원자료"
        )
        level = {
            "readme": ("행 단위", ours["row_level"]["difference"], ours["row_level"]["ci_95_normal"],
                       f"우리 행 단위 값(Welch, 정규 근사 구간), {months}"),
            "rerun": ("월 단위", ours["difference_a_minus_b"], ours["bootstrap_ci_95"],
                      f"우리 월 단위 값(블록 부트스트랩 구간), {months}"),
        }  # fmt: skip
        for kind, source in (("readme", B_README), ("rerun", B_RERUN)):
            value, ci, how = B_NUMBERS[h][kind]
            name, o_value, o_ci, note = level[kind]
            rows.append(_row("매수 손해 패턴 분석: 집단 비교", f"{h} {label} [{name} 대 {name}]", f"{source} — {how}",
                             value, ci, zero_reading(ci), o_value, o_ci, zero_reading(o_ci), note))  # fmt: skip
    return rows


def _read(name: str) -> pd.DataFrame | None:
    path = REFERENCE_OUT / name
    return pd.read_csv(path) if path.exists() else None


def _c_tertile_verdicts() -> pd.DataFrame | None:
    """The reference lag2020 tertile rows (ax index, district median) with its verdict rule applied."""
    es, iv = _read("lag2020/event_study.csv"), _read("lag2020/event_study_intervals.csv")
    if es is None or iv is None:
        return None
    es = es[(es["index"] == "ax") & es.rule.eq("tertile")].set_index("k")
    iv = iv[(iv["index"] == "ax") & iv.rule.eq("tertile") & iv.block.eq(12)]
    bal = iv[iv.metric.eq("agree_balanced")].set_index("k")
    dif = iv[iv.metric.eq("diff")].set_index("k")
    dif = dif[["lo", "hi"]].rename(columns={"lo": "lo_diff", "hi": "hi_diff"})
    out = es[["up_n", "down_n", "diff"]].join(bal[["lo", "hi"]]).join(dif)
    ok = out.up_n.ge(5) & out.down_n.ge(5)
    out["verdict"] = [("판단 불가" if not g else "추종" if lo > 0.5 else "역행" if hi < 0.5 else "구분 불가")
                      for g, lo, hi in zip(ok, out.lo, out.hi, strict=True)]  # fmt: skip
    return out.reset_index()


def c_event_rows(step16: dict) -> list[dict]:
    ours = pd.DataFrame(step16["rows"])
    rows = []
    sources = (
        ("2020", "matched2020/event_study_by_price.csv", None,
         "방향·사건연구 분석: ax 분류기 지수, 기준월 2020-01~2025-09; 우리: 기획안 재현 분석의 사전 논조, 2020-01~마지막 가격 월 − 12"),
        ("2014", "matched2007/event_study_by_price.csv", "full",
         "참고(창이 다름): 방향·사건연구 분석 2007-01~2025-09 창, 우리 2014-01 창"),
    )  # fmt: skip
    for window, name, c_window, note in sources:
        c = _read(name)
        if c is None:
            continue
        c = c[c.signal.eq("ax")]
        if c_window:
            c = c[c.window.eq(c_window)]
        for price, label in (
            ("A", "구 중위가"),
            ("B", "구 중위가(공통 칸)"),
            ("C", "같은 단지·면적 짝"),
        ):
            for k in range(1, 13):
                t = c[c.price.eq(price) & c.k.eq(k)]
                o = ours[
                    ours.window.eq(window)
                    & ours.rule.eq("sign")
                    & ours.price.eq(price)
                    & ours.k.eq(k)
                ]
                if t.empty or o.empty:
                    continue
                t, o = t.iloc[0], o.iloc[0]
                rows.append(_row(f"방향·사건연구 분석: 시차 사건연구({window} 창)", f"{label}, k={k}, 낙관 − 비관(%p)",
                                 f"poc/out/{name}", float(t["diff"]), [float(t.diff_lo), float(t.diff_hi)],
                                 t.verdict, float(o["diff"]), [float(o.diff_lo), float(o.diff_hi)], o.verdict, note,
                                 t_basis=[float(t.balanced_lo), float(t.balanced_hi)],
                                 o_basis=[float(o.balanced_lo), float(o.balanced_hi)]))  # fmt: skip
    tert = _c_tertile_verdicts()
    if tert is not None:
        for k in range(1, 13):
            t = tert[tert.k.eq(k)]
            o = ours[
                ours.window.eq("2020") & ours.rule.eq("tertile") & ours.price.eq("A") & ours.k.eq(k)
            ]
            if t.empty or o.empty:
                continue
            t, o = t.iloc[0], o.iloc[0]
            rows.append(_row("방향·사건연구 분석: 시차 사건연구(2020 창, 삼분위)", f"구 중위가, k={k}, 상위 − 하위 1/3(%p)",
                             "poc/out/lag2020/event_study.csv, event_study_intervals.csv(블록 12)",
                             float(t["diff"]), [float(t.lo_diff), float(t.hi_diff)], t.verdict,
                             float(o["diff"]), [float(o.diff_lo), float(o.diff_hi)], o.verdict,
                             "민감도; 방향·사건연구 분석의 판정은 그 표의 균형 일치율 블록 12 구간에 그 분석의 규칙을 적용",
                             t_basis=[float(t.lo), float(t.hi)],
                             o_basis=[float(o.balanced_lo), float(o.balanced_hi)]))  # fmt: skip
    contrasts = _read("matched2020/price_contrasts.csv")
    if contrasts is not None:
        mine = pd.DataFrame(step16["contrasts"])
        for k in range(1, 13):
            t = contrasts[
                contrasts.signal.eq("ax") & contrasts.contrast.eq("C-B") & contrasts.k.eq(k)
            ]
            o = mine[
                mine.window.eq("2020")
                & mine.rule.eq("sign")
                & mine.contrast.eq("C-B")
                & mine.k.eq(k)
            ]
            if t.empty or o.empty:
                continue
            t, o = t.iloc[0], o.iloc[0]
            t_ci, o_ci = [float(t.lo), float(t.hi)], [float(o.lo), float(o.hi)]
            rows.append(_row("가격 측정 차이(2020 창)", f"사건연구 차이의 짝 − 구 중위가(C − B), k={k}",
                             "poc/out/matched2020/price_contrasts.csv", float(t.estimate), t_ci,
                             zero_reading(t_ci), float(o.estimate), o_ci, zero_reading(o_ci),
                             "같은 블록으로 함께 재추출"))  # fmt: skip
    return rows


# Loss-pattern summary of the buy-loss pattern analysis (04 notebook; cost includes the acquisition tax, like our S1).
B_LOSS_SOURCE = "projects/apt-price-direction/outputs/loss_pattern/README.md"
B_LOSS_SHARE = {"2011": 0.92, "2012": 0.66, "2021": 0.79}
# Same README, 2011~2024 buy months, 8억 원 기준: always buy 1억 11만 원, warning rule 7,813만 원.
B_WARNING_MINUS_ALWAYS_PP = 100 * (7_813 - 10_011) / 80_000


def rule_ext_rows(ext: dict) -> list[dict]:
    rows = []
    years = {r["purchase_year"]: r for r in ext["loss_by_year"]}
    for year, share in B_LOSS_SHARE.items():
        if year not in years:
            continue
        ours = years[year]["loss_share_S1"]
        rows.append(_row("매수 손해 패턴 분석: 손해 패턴(12b 확장)", f"{year}년 매수, 전세보다 손해인 구·월 비율",
                         B_LOSS_SOURCE, share, None, "절반 넘게 손해" if share > 0.5 else "절반 이하",
                         ours, None, "절반 넘게 손해" if ours > 0.5 else "절반 이하",
                         "우리: S1(C1 + 취득세) 기준. 비율이라 부호 비교는 하지 않음. 매수 손해 패턴 분석이 구간을 내지 않아 판정 일치 계산에서 뺌",
                         sign=False, verdicts=False))  # fmt: skip
    scope = next(iter(ext["scopes"].values()))
    for cost in ("S1", "C1"):
        r4 = scope["costs"][cost]["rules"]["R4"]["vs_always_buy"]
        rows.append(_row("매수 손해 패턴 분석: 손해 패턴(12b 확장)", f"경고 규칙 − 항상 매수, 평균 순이득(%p), 비용 {cost}",
                         B_LOSS_SOURCE + " (8억 원 기준 금액을 %p로 환산)", B_WARNING_MINUS_ALWAYS_PP, None,
                         "항상 매수가 더 큼", r4["mean_difference_pp"], r4.get("ci_95"),
                         zero_reading(r4.get("ci_95")), "매수 손해 패턴 분석은 구간 없이 평균만 보고해 판정 일치 계산에서 뺌",
                         verdicts=False))  # fmt: skip
    return rows


def c_oos_rows(step18: dict) -> list[dict]:
    c = _read("oos2020/news_oos_scores.csv")
    if c is None:
        return []
    c = c[c.signal.eq("ax")].set_index("k")
    rows = []
    for o in step18["scores"]:
        if o["k"] not in c.index:
            continue
        t = c.loc[o["k"]]
        rows.append(_row("방향·사건연구 분석: 뉴스 표본 밖 점검", f"k={o['k']}({o['k_role']}), 평균 손실 차이 d(양수면 뉴스 모형이 나음)",
                         "poc/out/oos2020/news_oos_scores.csv(ax, 블록 12)", float(t.mean_d),
                         [float(t.d_lo_b12), float(t.d_hi_b12)],
                         f"{t.verdict} (Holm DM p {float(t.dm_p_holm10):.2f}, 평가 {int(t.n_eval)}개월)",
                         o["mean_d"], [o["d_lo"], o["d_hi"]], o["verdict_reading"],
                         "방향·사건연구 분석: s + k ≤ t, ax 지수, Holm은 10행; 우리: s + k + 1 ≤ t, 기획안 재현 분석의 논조, Holm은 5행",
                         same=t.verdict == o["verdict"]))  # fmt: skip
    return rows


def c_direction_rows(step17b: dict) -> list[dict]:
    c = _read("ds_supplement/boost_compare.csv")
    if c is None:
        return []
    ours = pd.DataFrame(step17b["scores"])
    rows = []
    for c_model, mine, label in (
        ("L2 로지스틱", "logit_B1", "로지스틱"),
        ("랜덤포레스트", "forest_B1", "랜덤포레스트"),
    ):
        for h in (1, 3, 6, 12):
            t = c[c.h.eq(h) & c.model.eq(c_model)]
            o = ours[ours.lag.eq(1) & ours.h.eq(h) & ours.model.eq(mine)]
            o2 = ours[ours.lag.eq(2) & ours.h.eq(h) & ours.model.eq(mine)]
            if t.empty or o.empty:
                continue
            t, o = t.iloc[0], o.iloc[0]
            t_ci = [float(t.vs_majority_lo), float(t.vs_majority_hi)]
            t_reading = (
                "다수 기준보다 나음"
                if t_ci[0] > 0
                else "다수 기준보다 나쁨"
                if t_ci[1] < 0
                else "구분 불가"
            )
            rows.append(_row("방향·사건연구 분석: 방향 분류", f"{label}, h={h}, 균형정확도 − 다수 기준",
                             "poc/out/ds_supplement/boost_compare.csv", float(t.vs_majority_delta), t_ci,
                             t_reading, float(o.delta_vs_majority), [float(o.lo), float(o.hi)], o.reading,
                             "방향·사건연구 분석: 자기 변수 묶음(정책·매체 포함); 우리: 17b(시장 변수 8개와 뉴스 논조를 구별로 1개월 늦춤), 시장·금리 + 뉴스 논조(B1). 17단계(변수 시점 가정 때문에 생긴 값)는 비교에 쓰지 않음"))  # fmt: skip
            if not o2.empty:
                o2 = o2.iloc[0]
                rows[-1].update(ours_lag2_value=float(o2.delta_vs_majority),
                                ours_lag2_interval=[float(o2.lo), float(o2.hi)],
                                ours_lag2_verdict=o2.reading)  # fmt: skip
    return rows


DIRECTION_TOPIC = "방향·사건연구 분석: 방향 분류"


def direction_notes(rows: pd.DataFrame, step17b: dict) -> list[str]:
    """Which shown readings change at the 2-month lag, and how many 17b cells were read (보충 8 정정)."""
    changed = [f"{r.item.split(', 균형')[0]}: 1개월 '{r.ours_verdict}' → 2개월 '{r.ours_lag2_verdict}'"
               for r in rows.itertuples() if isinstance(r.ours_lag2_verdict, str)
               and r.ours_lag2_verdict != r.ours_verdict]  # fmt: skip
    scores = pd.DataFrame(step17b["scores"])
    cells = scores[scores.model.ne("majority")]
    return [
        "2개월 지연(민감도)에서 판정이 달라지는 칸: "
        + ("; ".join(changed) if changed else "없음")
        + ".",
        f"17b의 판정 칸은 모형 {cells.model.nunique()}개 × 기간 {cells.h.nunique()}개 × 지연 {cells.lag.nunique()}개 = "
        f"{len(cells)}개이고 다중 비교 보정을 하지 않았습니다. 변수를 늦추는 정정은 처음 결과를 본 뒤 정했습니다(보충 8 정정).",
    ]


def build(step15: dict, step16: dict, extra: dict | None = None) -> tuple[dict, pd.DataFrame, str]:
    extra = extra or {}
    rows = b_rows(step15) + c_event_rows(step16)
    if "12b_ext_2011" in extra:
        rows += rule_ext_rows(extra["12b_ext_2011"])
    if "17b_c_direction_lagged" in extra:
        rows += c_direction_rows(extra["17b_c_direction_lagged"])
    if "18_c_oos" in extra:
        rows += c_oos_rows(extra["18_c_oos"])
    table = pd.DataFrame(rows, columns=COLUMNS)
    for col in (
        "teammate_interval",
        "ours_interval",
        "teammate_verdict_interval",
        "ours_verdict_interval",
        "ours_lag2_interval",
    ):
        table[col] = table[col].map(
            lambda v: [round(float(x), 4) for x in v] if isinstance(v, (list, tuple)) else None
        )
    summary = {
        topic: {
            "rows": int(len(part)),
            "same_sign": int(part.same_sign.eq(True).sum()),
            "verdict_rows": int(part.same_verdict.notna().sum()),
            "same_verdict": int(part.same_verdict.eq(True).sum()),
        }
        for topic, part in table.groupby("topic", sort=False)
    }
    result = {
        "rule": "값이 아니라 부호와 판정을 비교합니다. 뉴스 지수(기획안 재현 분석의 사전 논조 대 방향·사건연구 분석의 분류기 지수)와 자료(기획안 재현 분석의 원자료 대 각 분석의 자료·기간)가 다릅니다. 판정이 다르면 둘을 함께 적고, 원래 코드의 재현 실패라고 쓰지 않습니다.",
        "reference_tables": [f"poc/out/{name}" for name in REFERENCE_FILES],
        "reference_tables_found": all((REFERENCE_OUT / name).exists() for name in REFERENCE_FILES),
        "summary": summary,
        "rows": table.to_dict("records"),
    }
    section_notes = {}
    if "17b_c_direction_lagged" in extra and table.topic.eq(DIRECTION_TOPIC).any():
        notes = direction_notes(
            table[table.topic.eq(DIRECTION_TOPIC)], extra["17b_c_direction_lagged"]
        )
        section_notes[DIRECTION_TOPIC] = result["direction_notes"] = notes
    return result, table, markdown(table, summary, section_notes)


def _fmt(value) -> str:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "—"
    return f"{value:+.2f}"


def _fmt_ci(ci) -> str:
    return "—" if ci is None else f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"


def markdown(table: pd.DataFrame, summary: dict, section_notes: dict | None = None) -> str:
    section_notes = section_notes or {}
    lines = [
        "# 19 나란히 보기: 다시 구현한 결과와 매수 손해 패턴 분석과 방향·사건연구 분석의 발표 숫자",
        "",
        "사후·탐색적 분석입니다. 뉴스 지수와 자료가 다르므로 **값이 아니라 부호와 판정**을 비교합니다.",
        "",
        "- 뉴스 지수: 기획안 재현 분석의 사전(lexicon) 논조. 방향·사건연구 분석은 기사 분류기(ax) 지수를 썼습니다.",
        "- 자료: 기획안 재현 분석의 원자료(국토부 상세 실거래 2011-01~2026-10). 매수 손해 패턴 분석과 방향·사건연구 분석은 각자 받은 자료와 기간을 썼습니다.",
        "- 판정이 다르면 둘을 함께 적습니다. 원래 코드의 재현 실패가 아닙니다.",
        "- 매수 손해 패턴 분석의 판정 칸은 구간이 0을 벗어나는지로 적었습니다(README의 '채택'은 0을 벗어난 경우입니다). README 숫자(행 단위)는 우리 행 단위 값과, 재실행 숫자(월 단위)는 우리 월 단위 값과 비교합니다.",
        "- 12b 확장 행은 매수 손해 패턴 분석이 구간을 내지 않아 판정 일치 계산에서 뺐습니다('—').",
        "- 방향 분류는 정정한 17b(변수를 공표 지연만큼 늦춤)로 비교합니다. 17단계 값은 변수 시점 가정 때문에 생긴 값이라 비교에 쓰지 않습니다.",
        "",
        "## 요약",
        "",
        "| 주제 | 행 | 부호 같음 | 판정 비교 행 | 판정 같음 |",
        "|---|---:|---:|---:|---:|",
    ]
    lines += [
        f"| {t} | {s['rows']} | {s['same_sign']} | {s['verdict_rows'] or '—'} | "
        f"{s['same_verdict'] if s['verdict_rows'] else '—'} |"
        for t, s in summary.items()
    ]
    for topic, part in table.groupby("topic", sort=False):
        event = "시차 사건연구" in topic
        lag2 = topic == DIRECTION_TOPIC
        lines += ["", f"## {topic}", ""] + ([f"- {EVENT_NOTE}", ""] if event else [])
        head = "| 항목 | 원래 분석 값 [구간] | 원래 분석 판정 | 우리 값 [구간] | 우리 판정 |"
        extra_head = (
            " 판정 근거 구간(원래 분석 / 우리) |"
            if event
            else " 우리, 2개월 지연 [구간] 판정 |"
            if lag2
            else ""
        )
        lines += [head + extra_head + " 부호 | 판정 |",
                  "|---|---|---|---|---|" + ("---|" if event or lag2 else "") + "---|---|"]  # fmt: skip
        for r in part.itertuples():
            sign = "—" if pd.isna(r.same_sign) else ("같음" if r.same_sign else "다름")
            verdict = "—" if pd.isna(r.same_verdict) else ("같음" if r.same_verdict else "다름")
            basis = (f" {_fmt_ci(r.teammate_verdict_interval)} / {_fmt_ci(r.ours_verdict_interval)} |"
                     if event else "")  # fmt: skip
            if lag2:
                basis = (f" {_fmt(r.ours_lag2_value)} {_fmt_ci(r.ours_lag2_interval)} {r.ours_lag2_verdict} |"
                         if isinstance(r.ours_lag2_verdict, str) else " — |")  # fmt: skip
            lines.append(f"| {r.item} | {_fmt(r.teammate_value)} {_fmt_ci(r.teammate_interval)} | {r.teammate_verdict} | "
                         f"{_fmt(r.ours_value)} {_fmt_ci(r.ours_interval)} | {r.ours_verdict} |{basis} {sign} | "
                         f"{verdict} |")  # fmt: skip
        sources = sorted(set(part.teammate_source))
        notes = sorted({n for n in part.note if n})
        lines += [""] + [f"- 출처: {s}" for s in sources] + [f"- 참고: {n}" for n in notes]
        lines += [f"- {n}" for n in section_notes.get(topic, [])]
    return "\n".join(lines) + "\n"
