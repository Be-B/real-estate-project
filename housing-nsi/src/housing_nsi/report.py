"""Markdown tables from the aggregate JSON outputs (no private values)."""

from __future__ import annotations

import json

from housing_nsi import evaluate
from housing_nsi import validate as v


def _f(x, nd=3):
    return "—" if x is None else f"{x:.{nd}f}"


def classifier_tables() -> str:
    ev = json.loads(evaluate.EVAL_FILE.read_text())
    lines = []

    def row(name, t):
        r, ti, s = t["relevance"], t["time"], t["sentiment"]
        return (f"| {name} | {_f(r['accuracy'])} | {_f(r['recall'])} | {_f(r['precision'])} | "
                f"{_f(r['f1'])} | {_f(ti['current_accuracy'])} | {_f(ti['future_accuracy'])} | "
                f"{_f(ti['hamming_loss'])} ({ti['n']}) | {_f(s['accuracy'])} | "
                f"{_f(s['macro_precision'])} | {_f(s['macro_recall'])} | {_f(s['macro_f1'])} "
                f"({s['n']}) |")  # fmt: skip

    head = ("| 모형 | 관련성 정확도 | 포함 재현율 | 포함 정밀도 | 관련성 F1 | 시점 현재 정확도 | "
            "시점 미래 정확도 | 해밍 손실 (n) | 감성 정확도 | macro 정밀도 | macro 재현율 | "
            "macro-F1 (n) |\n|" + "---|" * 12)  # fmt: skip
    for title, block, keys in (
        ("AI 골드 OOT 210건 — AI(claude-opus-5-5) 기준, 표본 그대로", ev["ai_gold_oot"], "sample"),
        ("AI 골드 OOT 210건 — AI(claude-opus-5-5) 기준, 층 모집단 가중", ev["ai_gold_oot"],
         "population_weighted"),
        ("AI 골드 학습기간 90건 — AI 기준, 표본 그대로(참고)", ev["ai_gold_train"], "sample"),
    ):  # fmt: skip
        lines += [f"**{title}**", "", head]
        for name, label in (("klue", "KLUE-RoBERTa (로컬)"), ("tfidf", "TF-IDF+로지스틱 (기준선)"),
                            ("llm_annotator_majority", "LLM 주석자 다수결 (sonnet-5-5, 파일럿)")):  # fmt: skip
            lines.append(row(label, block[name][keys]))
        lines.append("")
    lines += ["**LLM OOT 3,000건 — LLM(claude-sonnet-5-5) 기준**", "", head]
    lines.append(row("KLUE-RoBERTa (로컬)", ev["llm_oot"]["klue"]))
    lines.append(row("TF-IDF+로지스틱 (기준선)", ev["llm_oot"]["tfidf"]))
    return "\n".join(lines)


def forecast_table() -> str:
    r6 = json.loads((v.OUT_DIR / "rq6.json").read_text())
    lines = ["| 비교 | h | 모형 | RMSE 기준 | RMSE 뉴스 | 개선율 % [95% CI] | DM-HLN p(단측) | 홀름 p |",
             "|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for key, c in r6["comparisons"].items():
        pair, h, m = key.split("|")
        dm = c["dm_squared"]
        lines.append(f"| {pair} | {h[1:]} | {m} | {_f(c['rmse_base'])} | {_f(c['rmse_news'])} | "
                     f"{c['improvement_pct']:.2f} [{c['improvement_ci95'][0]:.2f}, "
                     f"{c['improvement_ci95'][1]:.2f}] | {_f(dm['p_one_sided'])} | "
                     f"{_f(dm.get('p_holm'))} |")  # fmt: skip
    return "\n".join(lines)
