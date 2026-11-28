"""LLM housing-direction labels for news titles (improvement-protocol appendix B).

Titles go to the Anthropic API only in requests; every file written here keeps titles in
git-ignored ``data/processed``. Public outputs carry only aggregates.

    python -m housing_workbench.llm_tone pilot   --files ... --output DIR
    python -m housing_workbench.llm_tone submit  --files ... --output DIR
    python -m housing_workbench.llm_tone collect --files ... --output DIR
    python -m housing_workbench.llm_tone opus-sample --files ... --key KEY --output DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_workbench.news_sentiment import (
    LLM_MEASUREMENT,
    MIN_ARTICLES,
    _sha256,
    aggregate_monthly,
    load_articles,
)
from housing_workbench.sources import load_credentials

FULL_MODEL = "claude-sonnet-5-5"
CHECK_MODEL = "claude-opus-5-5"
CHUNK = 100
LABELS = {"낙관": 1, "중립": 0, "비관": -1}
START, END = "2014-01", "2026-10"
SYSTEM = (
    "당신은 한국 부동산 뉴스 제목을 분류하는 연구 보조자입니다.\n"
    "각 제목이 시사하는 서울·한국 주택(아파트) 가격의 방향을 하나로 고르세요.\n"
    "- 낙관: 가격 상승, 강세, 수요 증가, 매수세, 공급 부족, 규제 완화 등 가격에 우호적인 신호를 시사\n"
    "- 비관: 가격 하락, 약세, 거래 위축, 미분양 증가, 금리 부담, 규제 강화 등 가격에 불리한 신호를 시사\n"
    "- 중립: 방향을 시사하지 않거나 주택가격과 무관함(인사, 행사, 단순 일정, 다른 자산 등)\n"
    "규칙: 제목 문구만으로 판단하세요. 이후 실제로 가격이 어떻게 움직였는지에 대한 지식은 쓰지 마세요. "
    "애매하면 중립을 고르세요. labels 배열에 입력의 모든 번호마다 '번호:라벨' 형식(예: 0:중립)으로 정확히 하나씩 넣으세요."
)
SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {
            "type": "array",
            "items": {"type": "string", "pattern": "^[0-9]+:(낙관|중립|비관)$"},
        }
    },
    "required": ["labels"],
    "additionalProperties": False,
}
NOTICE = (
    "Claude Sonnet 5.5가 뉴스 제목을 주택가격 방향(낙관·중립·비관)으로 분류한 지수입니다. "
    "사람 라벨로 검증하지 않았고, Claude Opus 5.5와의 LLM 간 일치도만 확인했습니다. "
    "LLM은 이후 가격 흐름을 학습했을 수 있어 사후 지식 누설 가능성이 있습니다."
)
LIMITATIONS = [
    "사람 라벨 검증 전입니다. Opus 대비 κ는 같은 회사 모델 간 일치도이며 타당도 검증이 아닙니다.",
    "LLM의 학습 자료가 시험 기간(2022-01 이후)을 포함해 사후 지식이 라벨에 스며들 수 있습니다.",
    "제목만 사용하며 본문은 사용하지 않습니다.",
]


def _title_id(title: str) -> str:
    return hashlib.sha256(title.encode("utf-8")).hexdigest()[:16]


def unique_titles(articles: pd.DataFrame) -> pd.DataFrame:
    frame = articles.loc[articles.month.between(START, END), ["title"]].copy()
    frame["title_id"] = frame.title.map(_title_id)
    return frame.drop_duplicates("title_id").reset_index(drop=True)


def request_params(model: str, titles: list[str], system: str = SYSTEM) -> dict:
    user = "\n".join(f"{k}\t{title}" for k, title in enumerate(titles))
    params = {
        "model": model,
        "max_tokens": 8000,
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "output_config": {"format": {"type": "json_schema", "schema": SCHEMA}, "effort": "low"},
    }
    if model == FULL_MODEL:
        params["thinking"] = {"type": "between_tools"}
    return params


def parse_labels(message, n: int) -> dict[int, str]:
    if message.stop_reason in ("refusal", "max_tokens"):
        return {}
    text = next((b.text for b in message.content if b.type == "text"), "")
    try:
        rows = json.loads(text)["labels"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return {}
    if not isinstance(rows, list):
        return {}
    out = {}
    for row in rows:
        k, _, label = str(row).partition(":")
        if not k.isdigit() or label not in LABELS or int(k) >= n or int(k) in out:
            return {}  # any malformed or duplicate entry rejects the whole chunk
        out[int(k)] = label
    return out if len(out) == n else {}


def _chunks(frame: pd.DataFrame) -> list[pd.DataFrame]:
    return [frame.iloc[i : i + CHUNK] for i in range(0, len(frame), CHUNK)]


def _client():
    import anthropic

    load_credentials()
    return anthropic.Anthropic()


def _usage(message) -> dict:
    u = message.usage
    return {"input": u.input_tokens, "output": u.output_tokens}


def _pilot(args) -> None:
    titles = unique_titles(load_articles(args.files)).sample(n=args.n, random_state=7)
    client = _client()
    labels, usage = {}, []
    for chunk in _chunks(titles):
        message = client.messages.create(**request_params(args.model, chunk.title.tolist()))
        got = parse_labels(message, len(chunk))
        usage.append(_usage(message))
        labels.update({chunk.title_id.iloc[k]: v for k, v in got.items()})
    args.output.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"title_id": list(labels), "label": list(labels.values())}).to_csv(
        args.output / f"pilot_{args.model}.csv", index=False
    )
    report = {
        "model": args.model,
        "titles": len(titles),
        "labeled": len(labels),
        "label_counts": pd.Series(list(labels.values())).value_counts().to_dict(),
        "usage": usage,
    }
    print(json.dumps(report, ensure_ascii=False))


def _submit(args) -> None:
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    state_path = args.output / "batches.json"
    if state_path.exists():
        raise SystemExit("이미 제출한 배치가 있습니다. collect를 실행하세요.")
    titles = unique_titles(load_articles(args.files))
    if args.only_ids:
        titles = titles.loc[titles.title_id.isin(set(args.only_ids.read_text().split()))]
    args.output.mkdir(parents=True, exist_ok=True)
    titles.to_csv(args.output / "titles_private.csv", index=False)
    client = _client()
    chunks = _chunks(titles)
    mapping, batches = {}, []
    for start in range(0, len(chunks), 10000):
        requests = []
        for i, chunk in enumerate(chunks[start : start + 10000], start=start):
            custom_id = f"c{i:06d}"
            mapping[custom_id] = chunk.title_id.tolist()
            params = request_params(args.model, chunk.title.tolist())
            requests.append(
                Request(custom_id=custom_id, params=MessageCreateParamsNonStreaming(**params))
            )
        batch = client.messages.batches.create(requests=requests)
        batches.append(batch.id)
        print(f"배치 {batch.id}: 요청 {len(requests)}개", flush=True)
    (args.output / "chunks.json").write_text(json.dumps(mapping))
    state_path.write_text(
        json.dumps(
            {
                "model": args.model,
                "batches": batches,
                "titles": len(titles),
                "submitted_at": datetime.now(UTC).isoformat(),
            },
            indent=1,
        )
    )


def _wait(client, batch_ids: list[str]) -> None:
    while True:
        states = [client.messages.batches.retrieve(b) for b in batch_ids]
        pending = [s for s in states if s.processing_status != "ended"]
        done = sum(s.request_counts.succeeded + s.request_counts.errored for s in states)
        print(f"{datetime.now():%H:%M} 처리 {done}, 진행 중 배치 {len(pending)}", flush=True)
        if not pending:
            return
        time.sleep(120)


def _collect(args) -> None:
    state = json.loads((args.output / "batches.json").read_text())
    mapping = json.loads((args.output / "chunks.json").read_text())
    client = _client()
    _wait(client, state["batches"])
    labels, usage, failed = {}, {"input": 0, "output": 0}, []
    labels_path = args.output / "title_labels_private.csv"
    if labels_path.exists():
        previous = pd.read_csv(labels_path)
        labels.update(dict(zip(previous.title_id, previous.label, strict=True)))
    for batch_id in state["batches"]:
        for result in client.messages.batches.results(batch_id):
            ids = mapping[result.custom_id]
            if result.result.type != "succeeded":
                failed.append(result.custom_id)
                continue
            message = result.result.message
            for key in ("input", "output"):
                usage[key] += _usage(message)[key]
            got = parse_labels(message, len(ids))
            labels.update({ids[k]: v for k, v in got.items()})
            if len(got) < len(ids):
                failed.append(result.custom_id)
    pd.DataFrame({"title_id": list(labels), "label": list(labels.values())}).to_csv(
        labels_path, index=False
    )
    titles = pd.read_csv(args.output / "titles_private.csv")
    missing = titles.loc[~titles.title_id.isin(labels)]
    missing.title_id.to_csv(args.output / "missing_ids.txt", index=False, header=False)
    log = {
        "model": state["model"],
        "batches": state["batches"],
        "titles": len(titles),
        "labeled": int(titles.title_id.isin(labels).sum()),
        "missing": len(missing),
        "requests_with_missing_or_error": len(failed),
        "usage_tokens": usage,
        "collected_at": datetime.now(UTC).isoformat(),
    }
    history = args.output / "collect_log.json"
    entries = json.loads(history.read_text()) if history.exists() else []
    history.write_text(json.dumps([*entries, log], indent=1))
    print(json.dumps(log, ensure_ascii=False))


def _index(args) -> None:
    articles = load_articles(args.files)
    months = pd.period_range(START, END, freq="M").astype(str).tolist()
    labels = pd.read_csv(args.output / "title_labels_private.csv")
    lookup = dict(zip(labels.title_id, labels.label, strict=True))
    scope = articles.loc[articles.month.isin(months)].copy()
    scope["model_label"] = scope.title.map(lambda t: lookup.get(_title_id(t)))
    unlabeled = int(scope.model_label.isna().sum())
    scored = scope.loc[scope.model_label.notna()].copy()
    scored["polarity"] = scored.model_label.map(LABELS).astype(float)
    index = aggregate_monthly(scored, months)
    # news_count is the district-mention volume of every article (a panel feature that must
    # match the other measures); only the tone uses labeled titles.
    volume = aggregate_monthly(scope.assign(polarity=0.0), months)
    index["news_count"] = (
        index[["gu_code", "month"]]
        .merge(volume[["gu_code", "month", "news_count"]], on=["gu_code", "month"], how="left")[
            "news_count"
        ]
        .to_numpy()
    )
    out = args.output
    private = scored[["article_id", "month", "gu_mentions", "polarity", "model_label"]].copy()
    private["gu_mentions"] = private.gu_mentions.map("|".join)
    private.to_csv(out / "headline_scores.csv", index=False)
    index.to_csv(out / "district_month_index.csv", index=False)
    tone = index.news_tone.dropna()
    logs = json.loads((out / "collect_log.json").read_text())
    summary = {
        "measurement": LLM_MEASUREMENT,
        "notice": NOTICE,
        "limitations": LIMITATIONS,
        "validated_direction_measure": False,
        "tone_method": f"{FULL_MODEL} title labels via Message Batches; 낙관 +1, 중립 0, 비관 -1",
        "model": {
            "id": FULL_MODEL,
            "revision": "API alias at run time",
            "license": "Anthropic API terms",
        },
        "prompt_sha256": hashlib.sha256(
            (SYSTEM + json.dumps(SCHEMA, ensure_ascii=False)).encode()
        ).hexdigest(),
        "inputs": [{"name": path.name, "sha256": _sha256(path)} for path in args.files],
        "articles": {
            "in_coverage_months": int(len(scope)),
            "labeled": int(len(scored)),
            "unlabeled": unlabeled,
            "unique_titles": int(labels.shape[0]),
            "model_label_counts": {k: int(v) for k, v in scored.model_label.value_counts().items()},
            "polarity_mean": float(scored.polarity.mean()),
        },
        "collection": logs,
        "coverage": {"start": START, "end": END, **index.attrs["summary"]},
        "tone_definition": (
            "mean of title label (+1/0/-1) over titles mentioning the district when at least "
            f"{MIN_ARTICLES}, else the marked Seoul monthly mean over all titles"
        ),
        "index_stats": {
            "news_tone_mean": float(tone.mean()),
            "news_tone_std": float(tone.std()),
            "news_tone_min": float(tone.min()),
            "news_tone_max": float(tone.max()),
        },
        "files": {
            "district_month_index.csv": {
                "public": True,
                "sha256": _sha256(out / "district_month_index.csv"),
            },
            "headline_scores.csv": {"public": False, "contains_original_text": False},
            "titles_private.csv": {"public": False, "contains_original_text": True},
        },
        "created_at": datetime.now(UTC).isoformat(),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(
        f"라벨 {len(scored)}건(미라벨 {unlabeled}), 서울 대체 비율 {index.attrs['summary']['seoul_fallback_share']:.3f}"
    )


def cohen_kappa(a: list[str], b: list[str]) -> float:
    cats = sorted(set(a) | set(b))
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    expected = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def _opus_sample(args) -> None:
    key = pd.read_csv(args.key, encoding="utf-8-sig", dtype={"source_id": str})
    key = key.loc[key.domain.eq("news")]
    articles = load_articles(args.files).set_index("article_id")
    sample = pd.DataFrame(
        {"item_id": key.item_id, "title": articles.loc[key.source_id, "title"].to_numpy()}
    )
    sample["title_id"] = sample.title.map(_title_id)
    client = _client()
    opus = {}
    for chunk in _chunks(sample):
        message = client.messages.create(**request_params(CHECK_MODEL, chunk.title.tolist()))
        got = parse_labels(message, len(chunk))
        opus.update({chunk.item_id.iloc[k]: v for k, v in got.items()})
    sonnet = pd.read_csv(args.output / "title_labels_private.csv")
    lookup = dict(zip(sonnet.title_id, sonnet.label, strict=True))
    sample["opus"] = sample.item_id.map(opus)
    sample["sonnet"] = sample.title_id.map(lookup)
    pair = sample.dropna(subset=["opus", "sonnet"])
    a, b = pair.sonnet.tolist(), pair.opus.tolist()
    result = {
        "comparison": f"{FULL_MODEL} vs {CHECK_MODEL} (LLM 간 일치도, 사람 검증 아님)",
        "sample": "data/processed/labeling-v1/news key (300, stratified, seed fixed)",
        "n_pairs": len(pair),
        "agreement": float((pair.sonnet == pair.opus).mean()),
        "cohen_kappa": cohen_kappa(a, b),
        "threshold": 0.6,
        "confusion": pd.crosstab(pair.sonnet, pair.opus).to_dict(),
        "sonnet_counts": pair.sonnet.value_counts().to_dict(),
        "opus_counts": pair.opus.value_counts().to_dict(),
    }
    sample[["item_id", "opus", "sonnet"]].to_csv(
        args.output / "opus_sample_labels_private.csv", index=False
    )
    (args.output / "llm_agreement.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1)
    )
    print(json.dumps(result, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("pilot", "submit", "collect", "index", "opus-sample"):
        p = sub.add_parser(name)
        p.add_argument("--files", nargs="+", type=Path, required=name != "collect")
        p.add_argument("--output", type=Path, required=True)
        if name in ("pilot", "submit"):
            p.add_argument("--model", default=FULL_MODEL)
        if name == "pilot":
            p.add_argument("--n", type=int, default=300)
        if name == "submit":
            p.add_argument("--only-ids", type=Path, help="재요청할 title_id 목록")
        if name == "opus-sample":
            p.add_argument("--key", type=Path, required=True)
    args = parser.parse_args(argv)
    handler = {
        "pilot": _pilot,
        "submit": _submit,
        "collect": _collect,
        "index": _index,
        "opus-sample": _opus_sample,
    }
    try:
        handler[args.command](args)
    except ValueError as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
