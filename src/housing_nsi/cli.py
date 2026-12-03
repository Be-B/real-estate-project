"""Command line (this phase: no LLM call, no model training).

housing-nsi status                 # is the term_project re-download complete?
housing-nsi goldset [--copy-to P]  # human gold-set workbook (refuses until complete)
housing-nsi llm-sample             # LLM-annotation sample manifest + size statistics
housing-nsi cost                   # cost scenarios from the manifest statistics
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from housing_nsi import config, corpus, cost, goldset, sampling
from housing_nsi.preprocess import clean_text


def _require_complete() -> None:
    status = corpus.download_status()
    if not status.complete:
        raise SystemExit(
            f"다운로드가 끝나지 않았습니다: {status.months_done}/{status.months_expected}개월, "
            f"_incoming {status.incoming_files}개, 실패 {status.failed_checks}"
        )


def _status(_args) -> None:
    print(json.dumps(corpus.download_status().__dict__, ensure_ascii=False))


def _goldset(args) -> None:
    _require_complete()
    articles = corpus.load_corpus()
    exclude = corpus.earlier_kit_title_keys()
    sample = sampling.gold_sample(articles, exclude_keys=exclude)
    sample["title_clean"] = sample.title.map(clean_text)
    sample["excerpt_clean"] = sample.excerpt.map(clean_text)
    summary = goldset.write_kit(
        sample, config.GOLD_DIR, config.GOLD_WORKBOOK,
        {"excluded_earlier_kit_titles": len(exclude), "seed": config.SEED,
         "corpus_articles": int(len(articles))},
    )  # fmt: skip
    if args.copy_to:
        shutil.copyfile(config.GOLD_WORKBOOK, args.copy_to)
    print(json.dumps({k: summary[k] for k in ("items", "by_period", "by_period_stratum")},
                     ensure_ascii=False))  # fmt: skip


def _llm_sample(_args) -> None:
    _require_complete()
    out = config.LLM_SAMPLE_DIR
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out}가 이미 있습니다.")
    articles = corpus.load_corpus()
    gold_key = config.GOLD_DIR / "key_private.csv"
    if not gold_key.is_file():
        raise SystemExit("골드셋을 먼저 만드세요 (LLM 표본에서 골드 기사를 빼야 합니다).")
    import pandas as pd

    gold_ids = set(pd.read_csv(gold_key, dtype=str).article_id)
    gold_keys = set(articles.loc[articles.article_id.isin(gold_ids), "title_key"])
    exclude = gold_keys | corpus.earlier_kit_title_keys()
    train = sampling.llm_training_sample(articles, sampling.event_days(), exclude)
    oot = sampling.llm_oot_sample(articles, exclude | set(train.title_key))
    out.mkdir(parents=True)
    columns = ["article_id", "date", "split", "variant"]
    manifest = pd.concat([train[columns + ["source", "day_rank"]], oot[columns]], ignore_index=True)
    manifest.to_parquet(out / "manifest_private.parquet", index=False)
    texts = pd.concat([train.text, oot.text])
    summary = {
        "protocol": "docs/protocol.md §4.2",
        "items": {k: int(v) for k, v in manifest.split.value_counts().items()},
        "major_day_items": int(train.source.eq("major_day").sum()),
        "major_days": int(train.loc[train.source.eq("major_day")].date.nunique()),
        "ordinary_day_items": int(train.source.eq("ordinary_day").sum()),
        "text_chars": {
            "mean": round(float(texts.str.len().mean()), 1),
            "p95": float(texts.str.len().quantile(0.95)),
            "max": int(texts.str.len().max()),
        },  # fmt: skip
        "seed": config.SEED,
        "llm_called": False,
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps(summary, ensure_ascii=False))


def _cost(args) -> None:
    summary = json.loads((config.LLM_SAMPLE_DIR / "summary.json").read_text())
    items = summary["items"]
    chars = summary["text_chars"]["mean"]
    # Tokens per Korean character is an assumption (docs/cost-estimate.md); +60 wrapper tokens.
    item_tokens = round(chars * args.tokens_per_char) + 60
    rows = cost.scenarios(
        train_items=items.get("train", 0) + items.get("validation", 0),
        oot_items=items.get("oot", 0), pilot_items=args.pilot_items, item_tokens=item_tokens,
    )  # fmt: skip
    print(json.dumps({"model": cost.MODEL, "pricing": cost.PRICING_SOURCE, "batch": cost.BATCH,
                      "scenarios": rows}, ensure_ascii=False, indent=1))  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="housing-nsi")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status").set_defaults(run=_status)
    gold = commands.add_parser("goldset")
    gold.add_argument("--copy-to", type=Path)
    gold.set_defaults(run=_goldset)
    commands.add_parser("llm-sample").set_defaults(run=_llm_sample)
    estimate = commands.add_parser("cost")
    estimate.add_argument("--tokens-per-char", type=float, default=1.0)
    estimate.add_argument("--pilot-items", type=int, default=300)
    estimate.set_defaults(run=_cost)
    args = parser.parse_args(argv)
    args.run(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
