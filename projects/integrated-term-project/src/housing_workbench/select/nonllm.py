"""13z: the v2 news comparisons with news indices that use no LLM labels (보충 13, post hoc).

The proposal (§4.2) drops LLM labels when their agreement with two people is κ < 0.6; the v2
study's classifier index was trained on LLM labels and its human-label κ is 0.45–0.57. Here the
same v2 design is rerun with the news index swapped, through the v2 code itself (imported, not
copied): ``study_v2.build_table`` with another ``district_month_index``-shaped news frame, then
``study_v2.expanding_predictions`` / ``study_v2.compare`` for Q2 (N − F, h = 1, ridge) and the
§8 R1 comparison through ``study_v2_robustness.build_table`` (N+ − F+, h = 1 and 3, ridge). The
robustness table keeps the stored R2/R3 columns so its sample rule is the original one.

Indices, each with its existing definition (training, application and monthly aggregation):
(가) the proposal-replication analysis's 16-word direction dictionary index (step 06's index; the
frozen v1 news panel, identical to stage 01's), (나) the SO-PMI index (v1 appendix G,
``data/processed/sopmi-v1``). ``seoul_tone`` (a v2 news feature) is each index's own Seoul monthly
mean, read from its fallback rows (all fallback rows of a month carry that mean).
Before swapping, the classifier index run through the same path must reproduce the stored v2
table and the stored Q2 and R1 numbers.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_robustness as rb
from housing_workbench.select.common import PUBLISHED, ROOT

SOPMI = ROOT / "data/processed/sopmi-v1"
DICTIONARY_PANEL = ROOT / "artifacts/seoul-full-news-v1-panel/district_month.csv"
STUDY_JSON = ROOT / "public_artifacts/current/study_v2.json"
NEWS_COLUMNS = ["gu_code", "month", "news_tone", "news_count", "seoul_tone", "used_seoul_fallback"]
COMPARISONS = [("Q2", "N", "F", 1), ("R1", "N+", "F+", 1), ("R1", "N+", "F+", 3)]
TOL = 1e-9


def _flag(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().eq("true")


def seoul_from_fallback(index: pd.DataFrame) -> pd.Series:
    """The Seoul monthly mean an index uses for its fallback rows (checked equal within a month)."""
    fb = index.loc[_flag(index.used_seoul_fallback)]
    spread = fb.groupby("month").news_tone.agg(
        lambda s: s.max() - s.min() if s.notna().any() else 0.0
    )
    if (spread > 1e-12).any():
        raise ValueError("같은 달의 서울 대체 값이 서로 다릅니다.")
    return fb.groupby("month").news_tone.first()


def to_news(index: pd.DataFrame, seoul: pd.Series) -> pd.DataFrame:
    out = index.astype({"gu_code": str, "month": str}).copy()
    out["used_seoul_fallback"] = _flag(out.used_seoul_fallback)
    out["seoul_tone"] = out.month.map(seoul)
    return out[NEWS_COLUMNS]


def dictionary_index(panel_path: Path = DICTIONARY_PANEL) -> tuple[pd.DataFrame, dict]:
    panel = pd.read_csv(panel_path, dtype={"gu_code": str, "month": str})
    index = panel[
        ["gu_code", "month", "news_tone", "news_count", "used_seoul_fallback", "news_missing"]
    ]
    seoul = seoul_from_fallback(index)
    stage01 = json.loads((PUBLISHED / "01_data/result.json").read_text(encoding="utf-8"))["news"]
    news = to_news(index, seoul)
    months = sorted(index.month.unique())
    return news, {
        "source": "artifacts/seoul-full-news-v1-panel (01단계 v1 패널 대조: 같음)",
        "titles_scored_share": stage01["scored_share"], "articles": stage01["articles_in_coverage"],
        "months": len(months), "months_without_scored_title": int(seoul.reindex(months).isna().sum()),
        "district_months_seoul_fallback_share": float(_flag(index.used_seoul_fallback).mean()),
        "district_months_missing": int(news.news_tone.isna().sum()),
    }  # fmt: skip


def sopmi_index(directory: Path = SOPMI) -> tuple[pd.DataFrame, dict]:
    index = pd.read_csv(
        directory / "district_month_index.csv", dtype={"gu_code": str, "month": str}
    )
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    seoul = seoul_from_fallback(index)
    scores = pd.read_csv(
        directory / "headline_scores.csv", dtype={"month": str}, usecols=["month", "polarity"]
    )
    city = scores.groupby("month").polarity.mean()
    months = sorted(index.month.unique())
    missing = [m for m in months if m not in seoul.index]
    seoul = pd.concat([seoul, city.reindex(missing)]).sort_index()  # months without a fallback row
    news = to_news(index, seoul)
    nonzero = scores.polarity.ne(0).groupby(scores.month).any()
    return news, {
        "source": "data/processed/sopmi-v1 (v1 부록 G, LLM 미사용)",
        "titles_scored_share": summary["articles"]["nonzero_share_articles"],
        "articles": summary["articles"]["in_coverage_months"], "months": len(months),
        "months_without_scored_title": int((~nonzero.reindex(months, fill_value=False)).sum()),
        "district_months_seoul_fallback_share": float(_flag(index.used_seoul_fallback).mean()),
        "district_months_missing": int(news.news_tone.isna().sum()),
        "seoul_tone_from_scores_months": len(missing),
    }  # fmt: skip


def classifier_index() -> pd.DataFrame:
    return v2._read(ROOT / v2.NEWS_INDEX)[NEWS_COLUMNS]


def inputs() -> dict:
    return {
        "kb_monthly": v2._read(ROOT / v2.KB_MONTHLY),
        "panel": v2._read(ROOT / v2.PANEL),
        "history": v2._read(ROOT / v2.PANEL_HISTORY),
        "kb_weekly": pd.read_csv(ROOT / v2.KB_WEEKLY, dtype={"gu_code": str}),
        "r23": pd.read_csv(ROOT / v2.OUT / "robustness_news.csv", dtype={"gu_code": str}),
    }


def run_index(news: pd.DataFrame, data: dict) -> tuple[pd.DataFrame, list[dict]]:
    """The v2 table with ``news`` and the three comparisons (ridge, same origins/refits/bootstrap/seed)."""
    table = v2.build_table(data["kb_monthly"], data["panel"], news, data["history"])
    base = v2.prepare(table)
    r23 = data["r23"].drop(columns=[c for c in data["r23"].columns if c.startswith("used_seoul")])
    post = rb.post_survey_returns(data["kb_weekly"], sorted(table.month.unique()))
    robust = v2.prepare(rb.build_table(table, post, r23))
    rows = []
    for check, b, a, h in COMPARISONS:
        frame, groups = (base, v2.GROUPS) if check == "Q2" else (robust, rb.GROUPS)
        preds = pd.concat([v2.expanding_predictions(frame, g, h, "ridge", features=groups[g]) for g in (a, b)],
                          ignore_index=True)  # fmt: skip
        r = v2.compare(preds, "ridge", b, a, h)
        rows.append({"check": check, "b": b, "a": a, "horizon": h, "months": r["months"], "paired_rows": r["paired_rows"],
                     "mae_a": r["mae_a"], "mae_b": r["mae_b"], "diff_b_minus_a": r["diff_b_minus_a"], "ci_95": r["ci_95"],
                     "dm_p": r["p_value"], "clark_west_p": (r.get("clark_west") or {}).get("p_value"),
                     "complete_rows": int(frame.complete.sum())})  # fmt: skip
    return table, rows


def stored_classifier() -> dict:
    s = json.loads(STUDY_JSON.read_text(encoding="utf-8"))
    out = {("Q2", 1): s["primary"]["Q2"]}
    for c in s["robustness"]["comparisons"]:
        if c.get("check") == "R1" and c["b"] == "N+" and c["a"] == "F+":
            out[("R1", c["horizon"])] = c
    return out


def table_check(table: pd.DataFrame) -> dict:
    stored = v2._read(ROOT / v2.OUT / "model_table.csv")
    mine = table.reset_index(drop=True)
    same_shape = list(stored.columns) == list(mine.columns) and len(stored) == len(mine)
    diff = 0.0
    if same_shape:
        num = stored.select_dtypes("number").columns
        diff = float(np.nanmax(np.abs(stored[num].to_numpy(float) - mine[num].to_numpy(float))))
        same_shape = same_shape and bool((stored[num].isna() == mine[num].isna()).all().all())
    return {
        "same_columns_rows_and_missing": same_shape,
        "max_abs_difference": diff,
        "passed": same_shape and diff < 1e-9,
    }


def run(data: dict | None = None) -> tuple[dict, dict]:
    from housing_workbench.signal_search import benjamini_hochberg

    data = data or inputs()
    table, ref_rows = run_index(classifier_index(), data)
    stored = stored_classifier()
    check = {"table": table_check(table), "comparisons": []}
    for r in ref_rows:
        s = stored[(r["check"], r["horizon"])]
        diff = abs(r["diff_b_minus_a"] - s["diff_b_minus_a_pp"])
        ci = max(abs(x - y) for x, y in zip(r["ci_95"], s["ci_95"], strict=True))
        check["comparisons"].append(
            {"check": r["check"], "horizon": r["horizon"], "max_abs_difference": max(diff, ci)}
        )
    check["passed"] = check["table"]["passed"] and all(
        c["max_abs_difference"] < 5e-6 for c in check["comparisons"]
    )
    if not check["passed"]:
        raise SystemExit(f"분류기 지수로 저장된 v2 값을 재현하지 못했습니다: {check}")
    indices, coverage, rows = {"dictionary": dictionary_index, "sopmi": sopmi_index}, {}, []
    status = []
    for name, build in indices.items():
        news, coverage[name] = build()
        try:
            _, found = run_index(news, data)
        except (ValueError, KeyError) as error:  # e.g. too sparse to fit; reported, not patched
            status.append({"index": name, "status": f"계산 불가: {error}"})
            continue
        rows += [{"index": name, **r} for r in found]
    q = benjamini_hochberg([r["dm_p"] for r in rows]) if rows else []
    for r, value in zip(rows, q, strict=True):
        r["bh_q"] = float(value)
        r["significant_fdr_10pct"] = bool(value < 0.10)
    side = [{"index": "classifier(참고)", **r, "stored_bh_or_holm": stored[(r["check"], r["horizon"])].get("bh_q",
             stored[(r["check"], r["horizon"])].get("holm_p"))} for r in ref_rows]  # fmt: skip
    result = {
        "definitions": {
            "rule": "기획안 4.2: 사람 2명 대비 LLM 라벨 κ < 0.6이면 LLM 라벨을 쓰지 않고 감성 사전만 씀. 분류기(LLM 라벨로 학습)의 사람 기준 층 가중 κ는 0.45~0.57",
            "swap": "연구 v2 코드(study_v2.build_table·expanding_predictions·compare, study_v2_robustness.build_table)를 그대로 불러 뉴스 지수만 바꿈. 모형 릿지, 원점·재학습·블록 부트스트랩·seed는 v2와 같음. 설문 모형과 기준(F, F+)은 바꾸지 않음",
            "indices": {"dictionary": "기획안 재현 분석의 16단어 방향 사전 지수(06단계 지수와 같은 동결 함수, LLM 미사용)",
                        "sopmi": "SO-PMI 자동 사전 지수(v1 부록 G, 2014~2021 제목으로 학습, LLM 미사용)"},
            "seoul_tone": "각 지수가 서울 대체에 쓰는 서울 월 평균(대체 행에서 읽음; 대체 행이 없는 달은 SO-PMI 제목 점수의 월 평균)",
            "multiplicity": "이 보충의 6개 비교(Q2 h=1, R1 h=1, R1 h=3 × 지수 2개)에 BH 10%. 원래 v2의 홀름·BH 가족과 다름",
            "reading": "기획안 규칙에 따른 주 결과는 이 대체 지수의 결과이고, 분류기 지수 결과는 '기획안 규칙상 쓰지 않았어야 할 측정의 결과(참고)'. 사전 지수는 제목의 일부만 점수를 매겨(사람 라벨 200건 중 4%, 전체 기사 중 6.4%) 지수 자체가 약함",
        },
        "reproduction_with_classifier_index": check,
        "coverage": coverage,
        "results": rows,
        "classifier_reference": side,
        "status": status,
        "not_done": "사람 라벨 키트 제목에 LLM 라벨을 새로 붙이는 일은 제목을 외부 AI 서비스로 다시 보내야 하므로 하지 않음(보충 13의 5)",
    }  # fmt: skip
    flat = [{**{k: v for k, v in r.items() if k != "ci_95"}, "ci_lo": r["ci_95"][0] if r["ci_95"] else None,
             "ci_hi": r["ci_95"][1] if r["ci_95"] else None} for r in rows + side]  # fmt: skip
    return result, {"nonllm_news.csv": pd.DataFrame(flat)}


# --------------------------------------------------------------------------- 13r (보충 15 추가 2)


def rule_index(m_dir: Path) -> tuple[pd.DataFrame, dict]:
    """The direction/event-study rule index (Seoul monthly) on every district; counts from the frozen panel."""
    from housing_workbench.select.from_2011 import load_index

    tone = load_index(m_dir).set_index("month")["tone_rule"]
    news, _ = dictionary_index()
    news = news.copy()
    news["news_tone"] = news.month.map(tone)
    news["seoul_tone"] = news.news_tone
    news["used_seoul_fallback"] = True
    months = sorted(news.month.unique())
    return news, {"source": "poc/out/lag2007/monthly_index.csv tone_rule (방향·사건연구 분석, LLM 미사용)",
                  "months": len(months), "months_missing_tone": int(tone.reindex(months).isna().sum()),
                  "news_count": "06단계 패널 값 그대로"}  # fmt: skip


def run_13r(m_dir: Path, data: dict | None = None) -> tuple[dict, dict]:
    from housing_workbench.signal_search import benjamini_hochberg

    data = data or inputs()
    stored = pd.read_csv(ROOT / "artifacts/select-v5/13z_nonllm_news/nonllm_news.csv")
    stored = stored.loc[stored["index"].eq("dictionary")].set_index(["check", "horizon"])
    _, dict_rows = run_index(dictionary_index()[0], data)
    gaps = [abs(r["diff_b_minus_a"] - stored.loc[(r["check"], r["horizon"]), "diff_b_minus_a"]) for r in dict_rows]
    check = {"max_abs_difference": float(max(gaps)), "passed": bool(max(gaps) < 1e-9)}
    if not check["passed"]:
        raise SystemExit(f"사전 지수로 13z 값을 재현하지 못했습니다: {check}")
    news, coverage = rule_index(m_dir)
    _, rows = run_index(news, data)
    rows = [{"index": "rule", **r} for r in rows]
    for r, q in zip(rows, benjamini_hochberg([r["dm_p"] for r in rows]), strict=True):
        r["bh_q"] = float(q)
        r["significant_fdr_10pct"] = bool(q < 0.10)
    result = {
        "definitions": {
            "index": "방향·사건연구 분석의 규칙 지수(서울 월 값)를 25개 구에 같은 값으로 넣음, 기사 수는 06단계 패널 그대로",
            "path": "13z와 같음(nonllm.run_index, 연구 v2 코드 그대로): Q2 N − F h=1, R1 N+ − F+ h=1·3, 릿지",
            "multiplicity": "이 세 비교에 BH 10%",
            "reading": "사후·탐색적. 기존 RQ2 주 결과(13z)를 바꾸지 않고 나란히 둠",
        },
        "reproduction_with_dictionary_index": check,
        "coverage": coverage,
        "results": rows,
    }  # fmt: skip
    flat = [{**{k: v for k, v in r.items() if k != "ci_95"}, "ci_lo": r["ci_95"][0] if r["ci_95"] else None,
             "ci_hi": r["ci_95"][1] if r["ci_95"] else None} for r in rows]  # fmt: skip
    return result, {"rq2_rule.csv": pd.DataFrame(flat)}
