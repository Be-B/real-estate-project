"""19: side-by-side view of the re-implemented results and teammates B's and C's published numbers.

Signs and verdicts are compared, not values: the news index (A's lexicon tone versus C's classifier
index) and the data (A's raw files versus each teammate's own files and periods) differ. A different
verdict is reported next to the original; it is not a failed reproduction of the teammate's code.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from housing_workbench.proposal_run import config as frozen

TEAM_C_OUT = frozen.ROOT / ".worktrees/final-submission/projects/mskim-ongoing/poc/out"
B_README = "projects/apt-price-direction/README.md"
B_RERUN = "보충 7 재실행 요약(final/b_rerun/rerun_summary.md, 월 단위 의존 보정)"
# Teammate B's published numbers (README) and the 보충 7 month-level re-run, copied as published.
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
           "teammate_verdict", "ours_value", "ours_interval", "ours_verdict", "same_sign",
           "same_verdict", "note"]  # fmt: skip


def zero_reading(interval) -> str:
    if interval is None or any(v is None or not np.isfinite(v) for v in interval):
        return "구간 없음"
    return "0 포함" if interval[0] <= 0 <= interval[1] else "0을 벗어남"


def _sign(value) -> float:
    return float(np.sign(value)) if value is not None and np.isfinite(value) else float("nan")


def _row(
    topic, item, source, t_value, t_interval, t_verdict, o_value, o_interval, o_verdict, note="",
    sign=True,
):  # fmt: skip
    same_sign = None
    if sign and np.isfinite(_sign(t_value)) and np.isfinite(_sign(o_value)):
        same_sign = bool(_sign(t_value) == _sign(o_value))
    return {"topic": topic, "item": item, "teammate_source": source, "teammate_value": t_value,
            "teammate_interval": t_interval, "teammate_verdict": t_verdict, "ours_value": o_value,
            "ours_interval": o_interval, "ours_verdict": o_verdict, "same_sign": same_sign,
            "same_verdict": bool(t_verdict == o_verdict), "note": note}  # fmt: skip


def b_rows(step15: dict) -> list[dict]:
    rows = []
    for h, label in (
        ("H1", "전세가율 높음 − 낮음, 24개월 뒤(%p)"),
        ("H2", "인상기 − 동결기, 12개월 뒤(%p)"),
    ):
        ours = step15[h]
        o_ci = ours["bootstrap_ci_95"]
        for kind, source in (("readme", B_README), ("rerun", B_RERUN)):
            value, ci, how = B_NUMBERS[h][kind]
            rows.append(_row("팀원B 집단 비교", f"{h} {label}", f"{source} — {how}", value, ci,
                             zero_reading(ci), ours["difference_a_minus_b"], o_ci, zero_reading(o_ci),
                             f"우리: 월 단위, 매수월 {ours['buy_months'][0]}~{ours['buy_months'][1]}, 팀원A 원자료"))  # fmt: skip
    return rows


def _read(name: str) -> pd.DataFrame | None:
    path = TEAM_C_OUT / name
    return pd.read_csv(path) if path.exists() else None


def _c_tertile_verdicts() -> pd.DataFrame | None:
    """C's lag2020 tertile rows (ax index, district median) with C's verdict rule applied."""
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
         "팀원C: ax 분류기 지수, 기준월 2020-01~2025-09; 우리: 팀원A 사전 논조, 2020-01~마지막 가격 월 − 12"),
        ("2014", "matched2007/event_study_by_price.csv", "full",
         "참고(창이 다름): 팀원C 2007-01~2025-09 창, 우리 2014-01 창"),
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
                rows.append(_row(f"팀원C 시차 사건연구({window} 창)", f"{label}, k={k}, 낙관 − 비관(%p)",
                                 f"poc/out/{name}", float(t["diff"]), [float(t.diff_lo), float(t.diff_hi)],
                                 t.verdict, float(o["diff"]), [float(o.diff_lo), float(o.diff_hi)], o.verdict, note))  # fmt: skip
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
            rows.append(_row("팀원C 시차 사건연구(2020 창, 삼분위)", f"구 중위가, k={k}, 상위 − 하위 1/3(%p)",
                             "poc/out/lag2020/event_study.csv, event_study_intervals.csv(블록 12)",
                             float(t["diff"]), [float(t.lo_diff), float(t.hi_diff)], t.verdict,
                             float(o["diff"]), [float(o.diff_lo), float(o.diff_hi)], o.verdict,
                             "민감도; 팀원C 판정은 그 표의 균형 일치율 블록 12 구간에 C의 규칙을 적용"))  # fmt: skip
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


# Teammate B's loss-pattern summary (04 notebook; cost includes the acquisition tax, like our S1).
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
        rows.append(_row("팀원B 매수 손해 패턴(12b 확장)", f"{year}년 매수, 전세보다 손해인 구·월 비율",
                         B_LOSS_SOURCE, share, None, "절반 넘게 손해" if share > 0.5 else "절반 이하",
                         ours, None, "절반 넘게 손해" if ours > 0.5 else "절반 이하",
                         "우리: S1(C1 + 취득세) 기준. 비율이라 부호 비교는 하지 않음", sign=False))  # fmt: skip
    scope = next(iter(ext["scopes"].values()))
    for cost in ("S1", "C1"):
        r4 = scope["costs"][cost]["rules"]["R4"]["vs_always_buy"]
        rows.append(_row("팀원B 매수 손해 패턴(12b 확장)", f"경고 규칙 − 항상 매수, 평균 순이득(%p), 비용 {cost}",
                         B_LOSS_SOURCE + " (8억 원 기준 금액을 %p로 환산)", B_WARNING_MINUS_ALWAYS_PP, None,
                         "항상 매수가 더 큼", r4["mean_difference_pp"], r4.get("ci_95"),
                         zero_reading(r4.get("ci_95")), "팀원B는 구간 없이 평균만 보고"))  # fmt: skip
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
        rows.append(_row("팀원C 뉴스 표본 밖 점검", f"k={o['k']}({o['k_role']}), 평균 손실 차이 d(양수면 뉴스 모형이 나음)",
                         "poc/out/oos2020/news_oos_scores.csv(ax, 블록 12)", float(t.mean_d),
                         [float(t.d_lo_b12), float(t.d_hi_b12)], t.verdict, o["mean_d"], [o["d_lo"], o["d_hi"]],
                         o["verdict"], "팀원C: s + k ≤ t, ax 지수; 우리: s + k + 1 ≤ t, 팀원A 논조"))  # fmt: skip
    return rows


def c_direction_rows(step17: dict) -> list[dict]:
    c = _read("ds_supplement/boost_compare.csv")
    if c is None:
        return []
    ours = pd.DataFrame(step17["scores"])
    rows = []
    for c_model, mine, label in (
        ("L2 로지스틱", "logit_B1", "로지스틱"),
        ("랜덤포레스트", "forest_B1", "랜덤포레스트"),
    ):
        for h in (1, 3, 6, 12):
            t = c[c.h.eq(h) & c.model.eq(c_model)]
            o = ours[ours.lag.eq(1) & ours.h.eq(h) & ours.model.eq(mine)]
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
            rows.append(_row("팀원C 방향 분류", f"{label}, h={h}, 균형정확도 − 다수 기준",
                             "poc/out/ds_supplement/boost_compare.csv", float(t.vs_majority_delta), t_ci,
                             t_reading, float(o.delta_vs_majority), [float(o.lo), float(o.hi)], o.reading,
                             "팀원C: 자기 변수 묶음(정책·매체 포함); 우리: 시장·금리 + 뉴스 논조(B1), 공표 지연 1개월"))  # fmt: skip
    return rows


def build(step15: dict, step16: dict, extra: dict | None = None) -> tuple[dict, pd.DataFrame, str]:
    extra = extra or {}
    rows = b_rows(step15) + c_event_rows(step16)
    if "12b_ext_2011" in extra:
        rows += rule_ext_rows(extra["12b_ext_2011"])
    if "17_c_direction" in extra:
        rows += c_direction_rows(extra["17_c_direction"])
    if "18_c_oos" in extra:
        rows += c_oos_rows(extra["18_c_oos"])
    table = pd.DataFrame(rows, columns=COLUMNS)
    for col in ("teammate_interval", "ours_interval"):
        table[col] = table[col].map(
            lambda v: None if v is None else [round(float(x), 4) for x in v]
        )
    summary = {
        topic: {
            "rows": int(len(part)),
            "same_sign": int(part.same_sign.eq(True).sum()),
            "same_verdict": int(part.same_verdict.sum()),
        }
        for topic, part in table.groupby("topic", sort=False)
    }
    result = {
        "rule": "값이 아니라 부호와 판정을 비교합니다. 뉴스 지수(팀원A 사전 논조 대 팀원C 분류기 지수)와 자료(팀원A 원자료 대 각자의 자료·기간)가 다릅니다. 판정이 다르면 둘을 함께 적고, 팀원 코드의 재현 실패라고 쓰지 않습니다.",
        "team_c_tables": str(TEAM_C_OUT.relative_to(frozen.ROOT)),
        "team_c_tables_found": TEAM_C_OUT.exists(),
        "summary": summary,
        "rows": table.to_dict("records"),
    }
    return result, table, markdown(table, summary)


def _fmt(value) -> str:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "—"
    return f"{value:+.2f}"


def _fmt_ci(ci) -> str:
    return "—" if ci is None else f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"


def markdown(table: pd.DataFrame, summary: dict) -> str:
    lines = [
        "# 19 나란히 보기: 다시 구현한 결과와 팀원B·C의 발표 숫자",
        "",
        "사후·탐색적 분석입니다. 뉴스 지수와 자료가 다르므로 **값이 아니라 부호와 판정**을 비교합니다.",
        "",
        "- 뉴스 지수: 팀원A의 사전(lexicon) 논조. 팀원C는 기사 분류기(ax) 지수를 썼습니다.",
        "- 자료: 팀원A의 원자료(국토부 상세 실거래 2011-01~2026-10). 팀원B·C는 각자 받은 자료와 기간을 썼습니다.",
        "- 판정이 다르면 둘을 함께 적습니다. 팀원 코드의 재현 실패가 아닙니다.",
        "- 팀원B의 판정 칸은 구간이 0을 벗어나는지로 적었습니다(README의 '채택'은 0을 벗어난 경우입니다).",
        "",
        "## 요약",
        "",
        "| 주제 | 행 | 부호 같음 | 판정 같음 |",
        "|---|---:|---:|---:|",
    ]
    lines += [
        f"| {t} | {s['rows']} | {s['same_sign']} | {s['same_verdict']} |"
        for t, s in summary.items()
    ]
    for topic, part in table.groupby("topic", sort=False):
        lines += ["", f"## {topic}", "",
                  "| 항목 | 팀원 값 [구간] | 팀원 판정 | 우리 값 [구간] | 우리 판정 | 부호 | 판정 |",
                  "|---|---|---|---|---|---|---|"]  # fmt: skip
        for r in part.itertuples():
            sign = "—" if r.same_sign is None else ("같음" if r.same_sign else "다름")
            lines.append(f"| {r.item} | {_fmt(r.teammate_value)} {_fmt_ci(r.teammate_interval)} | {r.teammate_verdict} | "
                         f"{_fmt(r.ours_value)} {_fmt_ci(r.ours_interval)} | {r.ours_verdict} | {sign} | "
                         f"{'같음' if r.same_verdict else '다름'} |")  # fmt: skip
        sources = sorted(set(part.teammate_source))
        notes = sorted({n for n in part.note if n})
        lines += [""] + [f"- 출처: {s}" for s in sources] + [f"- 참고: {n}" for n in notes]
    return "\n".join(lines) + "\n"
