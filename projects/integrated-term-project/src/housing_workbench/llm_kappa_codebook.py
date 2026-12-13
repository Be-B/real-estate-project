"""보충 15-2: 무작위 300건에 사람 라벨러 안내문을 지시문으로 준 LLM 라벨의 κ (사후·탐색적).

원래 LLM 라벨(부록 B 지시문)과 달리, 사람 라벨러가 받은 안내문(정의·규칙·지어낸 예시)을 그대로 지시문으로
씁니다. 요청 형식·청크·파싱은 `llm_tone`을 그대로 씁니다. 기획안 4.2절 판정(불허)은 바꾸지 않습니다.

    python -m housing_workbench.llm_kappa_codebook submit --model claude-sonnet-5-5   # 유료, 사용자 승인
    python -m housing_workbench.llm_kappa_codebook submit --model claude-opus-5-5
    python -m housing_workbench.llm_kappa_codebook collect --model claude-sonnet-5-5
    python -m housing_workbench.llm_kappa_codebook collect --model claude-opus-5-5
    python -m housing_workbench.llm_kappa_codebook score   # → artifacts/llm-kappa-v1/codebook_random300.json

제목·라벨 원본은 git 제외 `data/processed/label-kit-v2/random300/` 아래에만 둡니다. 결과에는 집계만 씁니다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from housing_workbench import llm_kappa as lk
from housing_workbench import llm_tone

TITLES = lk.RANDOM_LLM / "titles_private.csv"  # §12.5 추가 4에서 보낸 같은 300건
OUT = lk.ROOT / "artifacts/llm-kappa-v1/codebook_random300.json"
MODELS = (llm_tone.FULL_MODEL, llm_tone.CHECK_MODEL)  # 주, 둘째

SYSTEM_CODEBOOK = (
    "당신은 한국 부동산 뉴스 제목을 분류합니다. 아래 기준은 사람 라벨러가 받은 안내문과 같습니다.\n"
    "각 제목이 서울 아파트 가격의 방향에 대해 무엇을 시사하는지 하나를 고르세요.\n"
    "- 낙관(= 상승): 가격이 오르거나 오를 압력을 시사 (오름, 반등, 신고가, 매수세 증가, 공급 부족 등)\n"
    "- 비관(= 하락): 가격이 내리거나 내릴 압력을 시사 (내림, 약세, 급매, 거래 위축, 매물 증가 등)\n"
    "- 중립: 방향이 없거나, 섞여 있거나, 불분명하거나, 주택 가격과 관계없음\n"
    "규칙\n"
    "1. 제목만 보고 판단합니다.\n"
    "2. 실제로 그 뒤에 가격이 어떻게 됐는지는 생각하지 않습니다.\n"
    "3. 애매하면 중립입니다.\n"
    "예시 (설명용으로 지어낸 문장이며 실제 기사가 아닙니다)\n"
    "'강남 재건축 단지 호가 한 주 새 1억 껑충' → 낙관\n"
    "'서울 아파트 매물 쌓이고 급매만 거래' → 비관\n"
    "'기준금리 또 인상… 대출 부담에 매수 문의 뚝' → 비관\n"
    "'국토부, 내년 공공주택 공급 일정 발표' → 중립\n"
    "labels 배열에 입력의 모든 번호마다 '번호:라벨' 형식(예: 0:중립)으로 정확히 하나씩 넣으세요."
)


def out_dir(model: str) -> Path:
    return lk.RANDOM / f"llm_codebook_{model}"


def prompt_sha256() -> str:
    text = SYSTEM_CODEBOOK + json.dumps(llm_tone.SCHEMA, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def _titles() -> pd.DataFrame:
    titles = pd.read_csv(TITLES, dtype=str)
    if len(titles) != 300 or titles.title_id.duplicated().any():
        raise ValueError("무작위 300건 제목 파일이 300개가 아니거나 겹칩니다.")
    return titles


def _submit(args) -> None:
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    d = out_dir(args.model)
    state_path = d / "batches.json"
    if state_path.exists():
        raise SystemExit("이미 제출한 배치가 있습니다. collect를 실행하세요.")
    titles = _titles()
    d.mkdir(parents=True, exist_ok=True)
    chunks = [titles.iloc[i : i + llm_tone.CHUNK] for i in range(0, len(titles), llm_tone.CHUNK)]
    mapping, requests = {}, []
    for i, chunk in enumerate(chunks):
        custom_id = f"c{i:06d}"
        mapping[custom_id] = chunk.title_id.tolist()
        params = llm_tone.request_params(args.model, chunk.title.tolist(), system=SYSTEM_CODEBOOK)
        requests.append(Request(custom_id=custom_id, params=MessageCreateParamsNonStreaming(**params)))
    batch = llm_tone._client().messages.batches.create(requests=requests)
    (d / "chunks.json").write_text(json.dumps(mapping))
    state_path.write_text(json.dumps({"model": args.model, "batches": [batch.id], "titles": len(titles),
                                      "prompt_sha256": prompt_sha256(),
                                      "submitted_at": datetime.now(UTC).isoformat()}, indent=1))  # fmt: skip
    print(f"배치 {batch.id}: 요청 {len(requests)}개 ({args.model})", flush=True)


def _collect(args) -> None:
    d = out_dir(args.model)
    state = json.loads((d / "batches.json").read_text())
    mapping = json.loads((d / "chunks.json").read_text())
    client = llm_tone._client()
    llm_tone._wait(client, state["batches"])
    labels, usage, failed = {}, {"input": 0, "output": 0}, []
    for result in client.messages.batches.results(state["batches"][0]):
        ids = mapping[result.custom_id]
        if result.result.type != "succeeded":
            failed.append(result.custom_id)
            continue
        message = result.result.message
        for key in ("input", "output"):
            usage[key] += llm_tone._usage(message)[key]
        got = llm_tone.parse_labels(message, len(ids))
        labels.update({ids[k]: v for k, v in got.items()})
        if len(got) < len(ids):
            failed.append(result.custom_id)
    pd.DataFrame({"title_id": list(labels), "label": list(labels.values())}).to_csv(
        d / "title_labels_private.csv", index=False
    )
    log = {"model": state["model"], "labeled": len(labels), "titles": state["titles"],
           "requests_failed": failed, "usage_tokens": usage,
           "cost_usd_estimate": round(sum(usage[k] / 1e6 * lk.PRICE_PER_MTOK[k] for k in usage), 4),
           "collected_at": datetime.now(UTC).isoformat()}  # fmt: skip
    (d / "collect_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
    print(json.dumps(log, ensure_ascii=False))


def _frame(llm: pd.DataFrame) -> pd.DataFrame:
    files = lk.ext_files(lk.RANDOM_NAMES, lk.RANDOM_FOLDERS)
    if not files:
        raise FileNotFoundError("무작위 300건 사람 라벨 완료 파일 두 개가 없습니다.")
    key = pd.read_csv(lk.RANDOM / "key_private.csv", dtype=str, encoding="utf-8-sig")
    humans = lk.read_labels(files[0])[["id", "label_1"]].merge(
        lk.read_labels(files[1])[["id", "label_2"]], on="id", validate="one_to_one"
    )
    return lk.items(key.assign(stratum="무작위", stratum_population=0), humans, llm)


def _compare(frame: pd.DataFrame) -> dict:
    agreed = frame.loc[frame.label_1 == frame.label_2]
    rows = {
        "llm_vs_labeller_1": lk.kappa_boot(frame.label_1, frame.llm),
        "llm_vs_labeller_2": lk.kappa_boot(frame.label_2, frame.llm),
        "llm_vs_agreed_items": lk.kappa_boot(agreed.label_1, agreed.llm),
    }
    for row in rows.values():
        row["reaches_0_6"] = row["cohen_kappa"] >= lk.GATE
    return {"n": int(len(frame)), "n_agreed": int(len(agreed)), **rows,
            "label_counts": frame.llm.value_counts().to_dict()}  # fmt: skip


def _score(_args) -> None:
    original = pd.read_csv(lk.RANDOM_LLM / "title_labels_private.csv", dtype=str)
    base = _frame(original)
    result = {
        "label": "보충 15-2: 사람 라벨러 안내문을 지시문으로 준 LLM 라벨 대 사람 (무작위 300건, 사후·탐색적)",
        "protocol": "docs/proposal-run-plan.md 보충 15의 2",
        "method": f"가중 없는 Cohen κ, 항목 재추출 부트스트랩 {lk.REPS}회(seed {lk.RANDOM_SEED}) 2.5·97.5% 분위 (§12.5 추가 4와 같음)",
        "reading": "기획안 4.2절 판정(불허)은 바꾸지 않습니다. 0.6 이상이어도 사후 진단이며 이 라벨로 RQ1·RQ2를 다시 계산하지 않습니다.",
        "prompt_sha256": prompt_sha256(),
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "original_prompt": {"model": llm_tone.FULL_MODEL, **_compare(base)},
        "models": {},
        "created_at": datetime.now(UTC).isoformat(),
    }
    for model in MODELS:
        labels = out_dir(model) / "title_labels_private.csv"
        if not labels.exists():
            result["models"][model] = {"status": "라벨 없음"}
            continue
        llm = pd.read_csv(labels, dtype=str)
        frame = _frame(llm)
        log = json.loads((out_dir(model) / "collect_log.json").read_text())
        same = frame.llm.eq(base.llm)
        result["models"][model] = {
            **_compare(frame),
            "agreement_with_original_prompt_labels": float(same.mean()),
            "cost_usd_estimate": log["cost_usd_estimate"],
            "usage_tokens": log["usage_tokens"],
        }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    brief = {m: {k: round(v["cohen_kappa"], 3) for k, v in r.items() if isinstance(v, dict) and "cohen_kappa" in v}
             for m, r in [("original", result["original_prompt"]), *result["models"].items()]}  # fmt: skip
    print(json.dumps(brief, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.llm_kappa_codebook")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, fn in (("submit", _submit), ("collect", _collect)):
        p = sub.add_parser(name)
        p.add_argument("--model", choices=MODELS, required=True)
        p.set_defaults(fn=fn)
    sub.add_parser("score").set_defaults(fn=_score)
    args = parser.parse_args(argv)
    args.fn(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
