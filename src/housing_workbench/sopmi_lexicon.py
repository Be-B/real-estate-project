"""LLM-free SO-PMI housing-direction lexicon from news titles (improvement-protocol appendix G).

The lexicon is learned from 2014-01..2021-12 titles only, then scores every title. All
outputs go to git-ignored ``data/processed``; titles are never written.

    python -m housing_workbench.sopmi_lexicon --files ... --output data/processed/sopmi-v1
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.llm_tone import LABELS as LLM_LABELS
from housing_workbench.llm_tone import _title_id, cohen_kappa
from housing_workbench.news_sentiment import (
    MIN_ARTICLES,
    SOPMI_MEASUREMENT,
    _sha256,
    aggregate_monthly,
    load_articles,
)

POSITIVE_SEEDS = ("상승", "급등", "강세", "반등", "신고가", "오름세", "상승세")
NEGATIVE_SEEDS = ("하락", "급락", "약세", "하락세", "내림세", "폭락", "침체")
TRAIN_START, TRAIN_END = "2014-01", "2021-12"
START, END = "2014-01", "2026-10"
MIN_DF = 50
LEXICON_SIZE = 200
NOTICE = (
    "LLM·외부 모델 없이 2014~2021년 뉴스 제목의 공출현(SO-PMI)으로 자동 구축한 주택가격 방향 "
    "사전 점수입니다. 사람 라벨로 검증하지 않았으며, LLM 라벨과의 일치는 참값 대비 정확도가 아닙니다."
)
LIMITATIONS = [
    "사람 라벨 검증 전입니다. LLM 라벨과의 상관·일치는 두 미검증 측정 사이의 일치입니다.",
    "사전은 씨앗 단어와 같은 제목에 자주 나오는 단어이므로 방향이 아닌 주제어(예: 지역명)도 들어갈 수 있습니다.",
    "제목만 사용하며 부정어·문맥(예: '상승세 꺾여')을 반영하지 않습니다.",
    "학습 기간 이후 새로 쓰이기 시작한 단어는 사전에 없습니다.",
]


def _is_content(tag: str) -> bool:
    # Nouns (NNG/NNP/NNB, as the LDA tokenizer) and verb/adjective stems incl. irregular (VV-I).
    return tag.startswith("NN") or tag.split("-")[0] in ("VV", "VA")


def kiwi_engine():
    """Same engine settings as ``news._kiwi_engine``, plus seeds Kiwi would split as user nouns.

    A private instance keeps the shared LDA engine unchanged.
    """
    try:
        from kiwipiepy import Kiwi
    except ImportError as error:
        raise ValueError(
            "Kiwi 형태소 분석에는 uv sync --extra analysis --extra text가 필요합니다."
        ) from error
    kiwi = Kiwi(num_workers=4)
    added = []
    for seed in (*POSITIVE_SEEDS, *NEGATIVE_SEEDS):
        forms = [t.form for t in kiwi.tokenize(seed) if _is_content(t.tag)]
        if forms != [seed]:
            kiwi.add_user_word(seed, "NNG")
            added.append({"seed": seed, "default_tokens": forms})
    return kiwi, added


def tokenize(titles: list[str], kiwi) -> list[list[str]]:
    return [[t.form for t in tokens if _is_content(t.tag)] for tokens in kiwi.tokenize(titles)]


def build_lexicon(
    tokens: list[list[str]],
    months,
    *,
    train_start: str = TRAIN_START,
    train_end: str = TRAIN_END,
    min_df: int = MIN_DF,
    size: int = LEXICON_SIZE,
    positive=POSITIVE_SEEDS,
    negative=NEGATIVE_SEEDS,
) -> tuple[pd.DataFrame, dict]:
    """SO(w) = Σ PMI(w, +seed) − Σ PMI(w, −seed) on training-title co-occurrence.

    PMI(w, s) = log2(((c(w, s) + 1) / N) / ((c(w) / N) · (c(s) / N))), counts = titles.
    Returns every candidate (df ≥ ``min_df``, seeds excluded) plus the seeds, with ``side``
    set for the top/bottom ``size`` candidates and all seeds.
    """
    months = pd.Series(list(months), dtype=str)
    if len(months) != len(tokens):
        raise ValueError("토큰과 월 목록의 길이가 다릅니다.")
    training = months.between(train_start, train_end).to_numpy()
    docs = [set(doc) for doc, keep in zip(tokens, training, strict=True) if keep]
    n = len(docs)
    if n == 0:
        raise ValueError("학습 기간 제목이 없습니다.")
    seeds = {**dict.fromkeys(positive, 1), **dict.fromkeys(negative, -1)}
    df = Counter(word for doc in docs for word in doc)
    absent = [s for s in seeds if df[s] == 0]
    if absent:
        raise ValueError(f"학습 기간에 나오지 않는 씨앗 단어가 있습니다: {absent}")
    candidates = sorted(w for w, c in df.items() if c >= min_df and w not in seeds)
    if len(candidates) < 2 * size:
        raise ValueError("후보 단어가 사전 크기의 두 배보다 적습니다.")
    co = {s: Counter() for s in seeds}
    for doc in docs:
        for s in doc & seeds.keys():
            co[s].update(doc)
    words = [*candidates, *seeds]
    c_w = np.array([df[w] for w in words], float)
    so = np.zeros(len(words))
    for s, sign in seeds.items():
        joint = np.array([co[s][w] for w in words], float)
        so += sign * np.log2((joint + 1) * n / (c_w * df[s]))
    frame = pd.DataFrame(
        {"word": words, "so": so, "df": c_w.astype(int), "seed": [w in seeds for w in words]}
    )
    frame["side"] = None
    ranked = frame.loc[~frame.seed].sort_values(["so", "word"], ascending=[False, True])
    frame.loc[ranked.index[:size], "side"] = "positive"
    frame.loc[ranked.index[-size:], "side"] = "negative"
    frame.loc[frame.seed, "side"] = frame.loc[frame.seed, "word"].map(
        lambda w: "positive" if seeds[w] > 0 else "negative"
    )
    info = {
        "training_titles": n,
        "candidates": len(candidates),
        "seed_df": {s: int(df[s]) for s in seeds},
        "smoothing": "+1 on title co-occurrence count c(w,s); marginals unsmoothed",
        "pmi_log_base": 2,
    }
    return frame, info


def score_titles(tokens: list[list[str]], lexicon: pd.DataFrame) -> np.ndarray:
    """(positive tokens − negative tokens) / lexicon tokens in the title; 0 without any."""
    sides = lexicon.dropna(subset=["side"]).set_index("word").side.to_dict()
    scores = np.zeros(len(tokens))
    for i, doc in enumerate(tokens):
        pos = sum(sides.get(w) == "positive" for w in doc)
        neg = sum(sides.get(w) == "negative" for w in doc)
        if pos + neg:
            scores[i] = (pos - neg) / (pos + neg)
    return scores


def _sign_label(score: float) -> str:
    return "낙관" if score > 0 else "비관" if score < 0 else "중립"


def _spearman(a: pd.Series, b: pd.Series) -> float | None:
    value = a.rank().corr(b.rank())
    return None if math.isnan(value) else float(value)


def _title_agreement(titles: pd.DataFrame) -> dict:
    """Title-level sign(score) vs LLM label on unique labeled titles (not a ground truth)."""
    pair = titles.dropna(subset=["llm_label"])
    if pair.empty:
        return {"n_titles": 0}
    lexicon = pair.score.map(_sign_label)
    order = ["낙관", "중립", "비관"]
    confusion = pd.crosstab(pair.llm_label, lexicon).reindex(index=order, columns=order).fillna(0)
    llm_value = pair.llm_label.map(LLM_LABELS).astype(float)
    directional = pair.llm_label.ne("중립") & lexicon.ne("중립")
    return {
        "n_titles": int(len(pair)),
        "agreement": float((lexicon == pair.llm_label).mean()),
        "cohen_kappa": float(cohen_kappa(pair.llm_label.tolist(), lexicon.tolist())),
        "spearman_score_vs_llm_value": _spearman(pair.score, llm_value),
        "directional_both": int(directional.sum()),
        "directional_sign_agreement": float(
            (lexicon[directional] == pair.llm_label[directional]).mean()
        )
        if directional.any()
        else None,
        "confusion": {
            "rows": "LLM label",
            "columns": "lexicon sign",
            "matrix": {r: {c: int(confusion.loc[r, c]) for c in order} for r in order},
        },
    }


def llm_agreement(scored: pd.DataFrame, labels: pd.DataFrame, llm_index, index) -> dict:
    lookup = dict(zip(labels.title_id, labels.label, strict=True))
    titles = (
        scored.assign(title_id=scored.title.map(_title_id), score=scored.polarity)
        .sort_values("month", kind="stable")
        .drop_duplicates("title_id")
    )
    titles["llm_label"] = titles.title_id.map(lookup)
    periods = {
        "all": titles,
        "training_2014_2021": titles.loc[titles.month.le(TRAIN_END)],
        "test_2022_2026": titles.loc[titles.month.gt(TRAIN_END)],
    }
    keys = ["gu_code", "month"]
    merged = index[[*keys, "news_tone", "used_seoul_fallback"]].merge(
        llm_index[[*keys, "news_tone", "used_seoul_fallback"]],
        on=keys,
        suffixes=("_sopmi", "_llm"),
        validate="one_to_one",
    )
    both = merged.dropna(subset=["news_tone_sopmi", "news_tone_llm"])
    district = both.loc[~both.used_seoul_fallback_sopmi & ~both.used_seoul_fallback_llm]
    article = scored.assign(llm=scored.title.map(lambda t: lookup.get(_title_id(t))))
    article = article.dropna(subset=["llm"])
    monthly = (
        article.assign(llm_value=article.llm.map(LLM_LABELS).astype(float))
        .groupby("month")[["polarity", "llm_value"]]
        .mean()
    )
    return {
        "reference": "Claude Sonnet 5.5 title labels (부록 B); 참값이 아님",
        "title_level": {name: _title_agreement(frame) for name, frame in periods.items()},
        "title_period_rule": "unique titles assigned to the month of first appearance",
        "district_month_spearman": {
            "all_rows": {
                "n": int(len(both)),
                "rho": _spearman(both.news_tone_sopmi, both.news_tone_llm),
            },
            "both_district_rows": {
                "n": int(len(district)),
                "rho": _spearman(district.news_tone_sopmi, district.news_tone_llm),
            },
            "seoul_monthly_mean": {
                "n": int(len(monthly)),
                "rho": _spearman(monthly.polarity, monthly.llm_value),
            },
        },
    }


def run(args) -> dict:
    if (args.output / "summary.json").exists():
        raise ValueError("산출물 폴더에 summary.json이 이미 있습니다. 새로운 경로를 지정하세요.")
    articles = load_articles(args.files)
    months = pd.period_range(START, END, freq="M").astype(str).tolist()
    scope = articles.loc[articles.month.isin(months)].reset_index(drop=True)
    kiwi, added = kiwi_engine()
    tokens = tokenize(scope.title.tolist(), kiwi)
    lexicon, info = build_lexicon(tokens, scope.month)
    scope["polarity"] = score_titles(tokens, lexicon)
    index = aggregate_monthly(scope, months)
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    lexicon.sort_values("so", ascending=False).to_csv(out / "lexicon.csv", index=False)
    private = scope[["article_id", "month", "gu_mentions", "polarity"]].copy()
    private["gu_mentions"] = private.gu_mentions.map("|".join)
    private.to_csv(out / "headline_scores.csv", index=False)
    index.to_csv(out / "district_month_index.csv", index=False)
    agreement = None
    if args.llm_labels.exists() and args.llm_index.exists():
        agreement = llm_agreement(
            scope,
            pd.read_csv(args.llm_labels),
            pd.read_csv(args.llm_index, dtype={"gu_code": str, "month": str}),
            index,
        )
        (out / "llm_agreement.json").write_text(json.dumps(agreement, ensure_ascii=False, indent=1))
    tone = index.news_tone.dropna()
    unique_scores = scope.assign(title_id=scope.title.map(_title_id)).drop_duplicates("title_id")
    lexicon_sha = _sha256(out / "lexicon.csv")
    in_lexicon = lexicon.dropna(subset=["side"])
    summary = {
        "measurement": SOPMI_MEASUREMENT,
        "notice": NOTICE,
        "limitations": LIMITATIONS,
        "validated_direction_measure": False,
        "tone_method": (
            f"SO-PMI auto lexicon (seeds fixed, training {TRAIN_START}..{TRAIN_END}, df>={MIN_DF}, "
            f"top/bottom {LEXICON_SIZE} + seeds); title score = (pos - neg) / lexicon tokens"
        ),
        "model": {
            "id": f"SO-PMI lexicon, Kiwi {version('kiwipiepy')}",
            "revision": f"lexicon.csv sha256 {lexicon_sha}",
            "license": "built from project news titles; no external model",
        },
        "seeds": {"positive": list(POSITIVE_SEEDS), "negative": list(NEGATIVE_SEEDS)},
        "tokenizer": {
            "engine": f"kiwipiepy {version('kiwipiepy')} Kiwi(num_workers=4)",
            "tags": "NN* nouns, VV*/VA* verb/adjective stems (incl. irregular -I/-R)",
            "stopwords_or_length_filter": False,
            "seeds_added_as_user_nouns": added,
        },
        "lexicon": {
            **info,
            "min_df": MIN_DF,
            "size_per_side_excluding_seeds": LEXICON_SIZE,
            "positive_words": int(in_lexicon.side.eq("positive").sum()),
            "negative_words": int(in_lexicon.side.eq("negative").sum()),
            "sha256": lexicon_sha,
        },
        "inputs": [{"name": path.name, "sha256": _sha256(path)} for path in args.files],
        "articles": {
            "in_coverage_months": int(len(scope)),
            "unique_titles": int(len(unique_scores)),
            "nonzero_share_articles": float(scope.polarity.ne(0).mean()),
            "nonzero_share_unique_titles": float(unique_scores.polarity.ne(0).mean()),
            "nonzero_share_training_articles": float(
                scope.loc[scope.month.le(TRAIN_END)].polarity.ne(0).mean()
            ),
            "nonzero_share_test_articles": float(
                scope.loc[scope.month.gt(TRAIN_END)].polarity.ne(0).mean()
            ),
            "sign_counts": {
                k: int(v) for k, v in scope.polarity.map(_sign_label).value_counts().items()
            },
            "polarity_mean": float(scope.polarity.mean()),
            "polarity_std": float(scope.polarity.std()),
        },
        "coverage": {"start": START, "end": END, **index.attrs["summary"]},
        "tone_definition": (
            "mean of lexicon title score (-1..1) over titles mentioning the district when at least "
            f"{MIN_ARTICLES}, else the marked Seoul monthly mean over all titles"
        ),
        "count_definition": "district-title mentions only; never replaced by Seoul volume",
        "index_stats": {
            "news_tone_mean": float(tone.mean()),
            "news_tone_std": float(tone.std()),
            "news_tone_min": float(tone.min()),
            "news_tone_max": float(tone.max()),
        },
        "llm_agreement_file": "llm_agreement.json" if agreement else None,
        "files": {
            "district_month_index.csv": {
                "public": True,
                "sha256": _sha256(out / "district_month_index.csv"),
            },
            "lexicon.csv": {"public": True, "sha256": lexicon_sha, "contains_original_text": False},
            "headline_scores.csv": {"public": False, "contains_original_text": False},
        },
        "created_at": datetime.now(UTC).isoformat(),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.sopmi_lexicon")
    parser.add_argument("--files", nargs="+", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    llm = Path("data/processed/llm-tone-v1")
    parser.add_argument("--llm-labels", type=Path, default=llm / "title_labels_private.csv")
    parser.add_argument("--llm-index", type=Path, default=llm / "district_month_index.csv")
    args = parser.parse_args(argv)
    try:
        summary = run(args)
    except ValueError as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    print(
        f"사전 긍정 {summary['lexicon']['positive_words']}·부정 {summary['lexicon']['negative_words']}개, "
        f"0이 아닌 제목 {summary['articles']['nonzero_share_articles']:.3f}, "
        f"서울 대체 비율 {summary['coverage']['seoul_fallback_share']:.3f}: {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
