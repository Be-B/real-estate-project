"""LLM housing-direction labels for YouTube comments (improvement-protocol appendix C.7).

Comment text goes to the Anthropic API only in requests; labels and texts stay in
git-ignored ``data/processed``. The public monthly index follows the YouTube protocol's
month rule (min 5 comments, comments edited in a later month excluded).

    python -m housing_workbench.llm_youtube run --corpus data/raw/youtube-study-v2 \
        --key data/processed/labeling-v1/youtube/key.csv --output data/processed/llm-youtube-v1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_workbench import llm_tone
from housing_workbench.youtube_sentiment import (
    MIN_COMMENTS,
    assign_months,
    load_corpus_comments,
    monthly_index,
)

MEASUREMENT = "llm_youtube_direction_label_not_human_validated"
START, END = "2020-01", "2026-10"
SYSTEM = (
    "당신은 한국 부동산 유튜브 영상의 댓글을 분류하는 연구 보조자입니다.\n"
    "각 댓글이 시사하는 서울·한국 주택(아파트) 가격의 방향(작성자의 전망·기대)을 하나로 고르세요.\n"
    "- 낙관: 가격 상승, 강세, 매수 권유, 지금 사야 한다는 기대 등 가격에 우호적인 전망\n"
    "- 비관: 가격 하락, 폭락, 거품, 매수 보류, 기다리라는 전망 등 가격에 불리한 전망\n"
    "- 중립: 방향을 시사하지 않거나 주택가격과 무관함(인사, 감사, 질문만, 다른 주제 등)\n"
    "규칙: 댓글 문구만으로 판단하세요. 이후 실제로 가격이 어떻게 움직였는지에 대한 지식은 쓰지 마세요. "
    "애매하면 중립을 고르세요. labels 배열에 입력의 모든 번호마다 '번호:라벨' 형식(예: 0:중립)으로 "
    "정확히 하나씩 넣으세요."
)
NOTICE = (
    "Claude Sonnet 5.5가 YouTube 댓글을 주택가격 방향(낙관·중립·비관)으로 분류한 월 지수입니다. "
    "사람 라벨로 검증하지 않았고 Claude Opus 5.5와의 LLM 간 일치도만 확인했습니다. "
    "관련도 검색으로 고른 20개 채널의 상위 댓글이며 전체 여론의 표본이 아닙니다."
)


def normalize(text: str) -> str:
    """One line per comment so a newline cannot split the numbered prompt."""
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _label(client, model: str, frame: pd.DataFrame, ids: str) -> dict[str, str]:
    labels = {}
    for chunk in llm_tone._chunks(frame):
        message = client.messages.create(
            **llm_tone.request_params(model, chunk.text_norm.tolist(), system=SYSTEM)
        )
        got = llm_tone.parse_labels(message, len(chunk))
        labels.update({chunk[ids].iloc[k]: v for k, v in got.items()})
    return labels


def _batch_label(client, frame: pd.DataFrame, out: Path) -> tuple[dict[str, str], dict]:
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    chunks = llm_tone._chunks(frame)
    mapping = {f"y{i:05d}": chunk.comment_id.tolist() for i, chunk in enumerate(chunks)}
    requests = [
        Request(
            custom_id=f"y{i:05d}",
            params=MessageCreateParamsNonStreaming(
                **llm_tone.request_params(
                    llm_tone.FULL_MODEL, chunk.text_norm.tolist(), system=SYSTEM
                )
            ),
        )
        for i, chunk in enumerate(chunks)
    ]
    batch = client.messages.batches.create(requests=requests)
    (out / "batch.json").write_text(json.dumps({"batch": batch.id, "requests": len(requests)}))
    while client.messages.batches.retrieve(batch.id).processing_status != "ended":
        time.sleep(30)
    labels, usage, failed = {}, {"input": 0, "output": 0}, []
    for result in client.messages.batches.results(batch.id):
        ids = mapping[result.custom_id]
        if result.result.type != "succeeded":
            failed.append(result.custom_id)
            continue
        message = result.result.message
        usage["input"] += message.usage.input_tokens
        usage["output"] += message.usage.output_tokens
        got = llm_tone.parse_labels(message, len(ids))
        labels.update({ids[k]: v for k, v in got.items()})
        if len(got) < len(ids):
            failed.append(result.custom_id)
    # Protocol: one retry for comments still unlabeled, then leave them missing.
    missing = frame.loc[~frame.comment_id.isin(labels)]
    retried = _label(client, llm_tone.FULL_MODEL, missing, "comment_id") if len(missing) else {}
    labels.update(retried)
    log = {
        "batch": batch.id,
        "requests": len(requests),
        "failed_requests": len(failed),
        "retried_comments": len(missing),
        "recovered_on_retry": len(retried),
        "usage_tokens_batch": usage,
    }
    return labels, log


def _run(args) -> None:
    out = args.output
    if out.exists():
        raise ValueError("산출물 폴더가 이미 있습니다. 새로운 경로를 지정하세요.")
    months = pd.period_range(START, END, freq="M").astype(str).tolist()
    comments = assign_months(load_corpus_comments(args.corpus))
    scope = comments.loc[comments.month.isin(months)].copy()
    scope["text_norm"] = scope.text.map(normalize)
    scope = scope.loc[scope.text_norm.ne("")].reset_index(drop=True)
    out.mkdir(parents=True)
    client = llm_tone._client()
    labels, log = _batch_label(client, scope, out)
    scope["model_label"] = scope.comment_id.map(labels)
    pd.DataFrame({"comment_id": list(labels), "label": list(labels.values())}).to_csv(
        out / "comment_labels_private.csv", index=False
    )
    scored = scope.loc[scope.model_label.notna()].copy()
    scored["polarity"] = scored.model_label.map(llm_tone.LABELS).astype(float)
    index = monthly_index(scored, months, min_comments=MIN_COMMENTS)
    index.to_csv(out / "monthly_index.csv", index=False)

    key = pd.read_csv(args.key, encoding="utf-8-sig", dtype={"source_id": str})
    key = key.loc[key.domain.eq("youtube")]
    sample = key[["item_id", "source_id"]].merge(
        comments[["comment_id", "text"]], left_on="source_id", right_on="comment_id", how="left"
    )
    sample["text_norm"] = sample.text.map(normalize)
    opus = _label(client, llm_tone.CHECK_MODEL, sample, "item_id")
    sample["opus"] = sample.item_id.map(opus)
    sample["sonnet"] = sample.comment_id.map(labels)
    pair = sample.dropna(subset=["opus", "sonnet"])
    agreement = {
        "comparison": f"{llm_tone.FULL_MODEL} vs {llm_tone.CHECK_MODEL} (LLM 간 일치도, 사람 검증 아님)",
        "n_pairs": len(pair),
        "agreement": float((pair.sonnet == pair.opus).mean()),
        "cohen_kappa": llm_tone.cohen_kappa(pair.sonnet.tolist(), pair.opus.tolist()),
        "threshold": 0.6,
        "confusion": pd.crosstab(pair.sonnet, pair.opus).to_dict(),
    }
    sample[["item_id", "opus", "sonnet"]].to_csv(
        out / "opus_sample_labels_private.csv", index=False
    )
    (out / "llm_agreement.json").write_text(json.dumps(agreement, ensure_ascii=False, indent=1))

    summary = {
        "measurement": MEASUREMENT,
        "notice": NOTICE,
        "validated_housing_optimism": False,
        "model": {"id": llm_tone.FULL_MODEL, "check_model": llm_tone.CHECK_MODEL},
        "prompt_sha256": hashlib.sha256(SYSTEM.encode()).hexdigest(),
        "comments": {
            "in_period": len(scope),
            "labeled": len(scored),
            "unlabeled": int(scope.model_label.isna().sum()),
            "label_counts": {k: int(v) for k, v in scored.model_label.value_counts().items()},
        },
        "collection": log,
        "coverage": {"start": START, "end": END, **index.attrs["summary"]},
        "llm_agreement": agreement,
        "month_rule": "Asia/Seoul calendar month of published_at; edited in a later month excluded",
        "tone_definition": "monthly mean of label (+1/0/-1); NaN below min_comments",
        "files": {
            "monthly_index.csv": {
                "public": True,
                "sha256": hashlib.sha256((out / "monthly_index.csv").read_bytes()).hexdigest(),
            },
            "comment_labels_private.csv": {"public": False},
        },
        "created_at": datetime.now(UTC).isoformat(),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps({k: summary[k] for k in ("comments", "collection")}, ensure_ascii=False))
    print(json.dumps(agreement, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--corpus", type=Path, required=True)
    run.add_argument("--key", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        _run(args)
    except ValueError as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
