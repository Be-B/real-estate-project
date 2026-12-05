"""Command line (this phase: no LLM call, no model training).

housing-nsi status                 # is the term_project re-download complete?
housing-nsi goldset [--copy-to P]  # human gold-set workbook (refuses until complete)
housing-nsi llm-sample             # LLM-annotation sample manifest + size statistics
housing-nsi cost                   # cost scenarios from the manifest statistics
housing-nsi pilot calibrate|smoke|submit|wait|analyze   # annotator pilot (paid, approved)
housing-nsi pilot score --labeler human|ai:<model> [--workbook P]   # LLM vs gold (no API call)
housing-nsi ai-gold --labeler ai:<model> --parts CSV...   # AI gold → marked workbook copy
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


def _pilot(args) -> None:
    from housing_nsi import agreement, llm

    out = llm.PILOT_DIR
    if args.action == "calibrate":
        result = llm.calibrate()
    elif args.action == "smoke":
        result = llm.smoke(llm.gold_items())
    elif args.action == "submit":
        if (out / "batch.json").is_file():
            raise SystemExit("이미 제출한 배치가 있습니다 (data/pilot-v1/batch.json).")
        result = llm.submit(llm.pilot_requests(llm.gold_items()), cap_usd=args.cap_usd)
    elif args.action == "retry":
        labels = llm.load_results()
        failed = set(zip(labels.loc[labels.relevance.isna(), "id"],
                         labels.loc[labels.relevance.isna(), "variant"], strict=True))  # fmt: skip
        reqs = [r for r in llm.pilot_requests(llm.gold_items())
                if tuple(r["custom_id"].rsplit("-", 1)) in failed]  # fmt: skip
        if not reqs:
            raise SystemExit("재요청할 항목이 없습니다.")
        result = llm.submit(reqs, cap_usd=args.cap_usd, name="retry")
    elif args.action == "wait":
        result = llm.wait_and_collect(name=args.name, interval=args.interval)
    elif args.action == "analyze":
        labels = llm.load_results()
        labels.to_csv(out / "labels_private.csv", index=False, encoding="utf-8-sig")
        majority = agreement.majority_vote(labels)
        majority.to_csv(out / "majority_private.csv", index=False, encoding="utf-8-sig")
        result = {
            "requests": len(labels),
            "parsed": int(labels.relevance.notna().sum()),
            "errors": {k: int(v) for k, v in labels.error.value_counts().items()},
            "distributions": agreement.distributions(labels),
            "inter_prompt": agreement.inter_prompt(labels),
            "majority": agreement.majority_summary(majority),
            "cost": llm.actual_cost(),
            "main_batch_projection": llm.main_batch_projection(),
        }
        import pandas as pd

        key = pd.read_csv(config.GOLD_DIR / "key_private.csv", dtype=str)
        population = json.loads((config.GOLD_DIR / "summary.json").read_text())
        result["include_share"] = agreement.include_by_stratum(
            majority, key[["id", "period", "stratum"]], population["population_by_period_stratum"]
        )
        (out / "analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
    elif args.action == "score":
        import pandas as pd

        if not args.labeler:
            raise SystemExit("pilot score에는 --labeler human 또는 ai:<모델>이 필요합니다.")
        try:
            labeler = agreement.parse_labeler(args.labeler)
            agreement.check_workbook_labeler(args.workbook, labeler)
        except ValueError as err:
            raise SystemExit(str(err)) from None
        gold = agreement.read_gold(args.workbook)
        labelled = int(gold.relevance.isin(agreement.RELEVANCE).sum())
        if labelled == 0:
            raise SystemExit(f"{args.workbook}: 관련성 라벨이 하나도 없습니다.")
        if labelled < len(gold):
            print(f"주의: {len(gold)}건 중 {labelled}건만 라벨됨 — 라벨된 항목만 채점합니다.")
        key = pd.read_csv(config.GOLD_DIR / "key_private.csv", dtype=str)
        labels = llm.load_results()
        result = agreement.score_pilot(gold, labels, key[["id", "period"]], labeler=labeler)
        population = json.loads((config.GOLD_DIR / "summary.json").read_text())
        strata = key[["id", "period", "stratum"]]
        cells = population["population_by_period_stratum"]
        labelled = gold[gold.relevance.isin(agreement.RELEVANCE)]
        result["include_share"] = {
            "gold": agreement.include_by_stratum(labelled, strata, cells),
            "llm_majority": agreement.include_by_stratum(
                agreement.majority_vote(labels), strata, cells
            ),
        }
        result["workbook_sha256"] = goldset._sha(args.workbook)
        path = agreement.gold_score_path(out, labeler)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=1))
        print(f"{result['basis']} → {path}")
    print(json.dumps(result, ensure_ascii=False, indent=1))


def _ai_gold(args) -> None:
    import pandas as pd

    from housing_nsi import agreement

    try:
        labeler = agreement.parse_labeler(args.labeler)
        if labeler == "human":
            raise ValueError("ai-gold는 ai:<모델> 라벨러만 받습니다.")
        key = pd.read_csv(config.GOLD_DIR / "key_private.csv", dtype=str)
        labels, notes = agreement.read_ai_parts(args.parts, set(key.id))
        dest = agreement.ai_workbook_path(config.GOLD_WORKBOOK, labeler)
        agreement.write_ai_workbook(config.GOLD_WORKBOOK, labels, dest, labeler)
    except ValueError as err:
        raise SystemExit(str(err)) from None
    inc = labels[labels.relevance == "포함"]
    print(json.dumps({
        "labeler": labeler, "items": len(labels), "workbook": dest.name,
        "relevance": labels.relevance.value_counts().to_dict(),
        "time": inc.time.value_counts().to_dict(),
        "sentiment": inc.sentiment.value_counts().to_dict(),
        "notes": notes, "sha256": goldset._sha(dest),
    }, ensure_ascii=False))  # fmt: skip


def _main_batch(args) -> None:
    from housing_nsi import mainbatch

    if args.action == "run":
        try:
            result = mainbatch.run(cap_usd=args.cap_usd, chunk_size=args.chunk_size,
                                   max_in_flight=args.max_in_flight, interval=args.interval)  # fmt: skip
        except mainbatch.StopSubmitting as err:
            info = mainbatch.record_stop(err)
            print("STOPPED " + json.dumps(info, ensure_ascii=False), flush=True)
            raise SystemExit(3) from None
    elif args.action == "status":
        ledger = mainbatch.load_ledger()
        items = mainbatch.build_items()
        st = mainbatch.status(list(items.custom_id), ledger, mainbatch.result_rows())
        result = {k: len(v) for k, v in st.items()} | {
            "spent_usd_incl_pilot": round(mainbatch.spent_usd(), 4),
            "chunks": {c["name"]: c["status"] for c in ledger["chunks"]},
            "stopped": ledger.get("stopped")}  # fmt: skip
    elif args.action == "analyze":
        result = mainbatch.analyze()
    print(json.dumps(result, ensure_ascii=False, indent=1))


def _classify(args) -> None:
    from housing_nsi import classify, evaluate

    classify.setup_logging(f"classify-{args.action}")
    if args.action == "train":
        frame = classify.load_labelled()
        for task, losses in classify.LOSSES.items():
            if args.task and task != args.task:
                continue
            for loss in losses:
                if args.loss and loss != args.loss:
                    continue
                classify.train_run(task, loss, frame)
        result = {"done": [p.parent.name for p in classify.MODELS_DIR.glob("*/done.json")]}
    elif args.action == "evaluate":
        result = evaluate.run_evaluation()
    elif args.action == "freeze":
        result = evaluate.freeze()
    elif args.action == "tau":
        result = evaluate.tau_preview()
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str)[:4000])


def _score(args) -> None:
    from housing_nsi import classify, evaluate, score

    classify.setup_logging(f"score-{args.action}")
    if args.action == "prepare":
        result = score.prepare_corpus()
    elif args.action == "run":
        result = score.score_corpus(evaluate.load_freeze())
    elif args.action == "task":
        result = score.score_task(args.task, args.run_name, args.tau)
    elif args.action == "index":
        result = score.build_index(evaluate.load_freeze())
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str))


def _validate(args) -> None:
    from housing_nsi import analysis, classify, evaluate, figures

    classify.setup_logging(f"validate-{args.action}")
    if not evaluate.FREEZE_FILE.is_file():
        raise SystemExit("모형 동결 기록이 없습니다 (protocol §5: 동결 커밋 후에만 KB 결합).")
    runs = {"rq2": analysis.rq2, "rq5": analysis.rq5, "weekly": analysis.weekly,
            "summary": analysis.summary, "figures": figures.make_all}  # fmt: skip
    if args.action == "rq6":
        result = analysis.rq6(n_jobs=args.jobs, placebo=not args.no_placebo)
    else:
        result = runs[args.action]()
    print(json.dumps(result, ensure_ascii=False, default=str)[:3000])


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
    pilot = commands.add_parser("pilot")
    pilot.add_argument("action", choices=["calibrate", "smoke", "submit", "retry", "wait",
                                          "analyze", "score"])  # fmt: skip
    pilot.add_argument("--cap-usd", type=float, default=15.0)
    pilot.add_argument("--name", default="batch", choices=["batch", "retry"])
    pilot.add_argument("--interval", type=int, default=300)
    pilot.add_argument("--workbook", type=Path,
                       default=Path.home() / "Desktop" / "부동산NSI-골드라벨.xlsx")  # fmt: skip
    pilot.add_argument("--labeler", help="score: human 또는 ai:<모델 id> (필수, 출력에 기록)")
    pilot.set_defaults(run=_pilot)
    ai_gold = commands.add_parser("ai-gold")
    ai_gold.add_argument("--labeler", required=True, help="ai:<모델 id>")
    ai_gold.add_argument("--parts", type=Path, nargs="+", required=True)
    ai_gold.set_defaults(run=_ai_gold)
    main_batch = commands.add_parser("main")
    main_batch.add_argument("action", choices=["run", "status", "analyze"])
    main_batch.add_argument("--cap-usd", type=float, default=300.0)
    main_batch.add_argument("--chunk-size", type=int, default=3300)
    main_batch.add_argument("--max-in-flight", type=int, default=3)
    main_batch.add_argument("--interval", type=int, default=120)
    main_batch.set_defaults(run=_main_batch)
    clf = commands.add_parser("classify")
    clf.add_argument("action", choices=["train", "evaluate", "freeze", "tau"])
    clf.add_argument("--task", choices=["relevance", "time", "sentiment"])
    clf.add_argument("--loss")
    clf.set_defaults(run=_classify)
    sc = commands.add_parser("score")
    sc.add_argument("action", choices=["prepare", "run", "task", "index"])
    sc.add_argument("--task", choices=["relevance", "sentiment", "time"])
    sc.add_argument("--tau", type=float, help="task time: 관련성 τ (동결 시 같은 값인지 검사)")
    sc.add_argument("--run-name", help="task: data/models-v1 아래 실행 이름 (동결 전 선행 점수)")
    sc.set_defaults(run=_score)
    val = commands.add_parser("validate")
    val.add_argument("action", choices=["rq2", "rq5", "rq6", "weekly", "summary", "figures"])
    val.add_argument("--jobs", type=int, default=6)
    val.add_argument("--no-placebo", action="store_true")
    val.set_defaults(run=_validate)
    args = parser.parse_args(argv)
    args.run(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
