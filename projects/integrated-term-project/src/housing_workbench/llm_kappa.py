"""보충 13 추가: 사람 라벨 키트 제목에 붙인 LLM 라벨과 사람 라벨의 Cohen κ (기획안 4.2절, 사후·탐색적).

LLM 라벨은 연구 v2 분류기의 학습 라벨을 만든 코드(`housing_workbench.llm_tone`, 부록 B)를 바꾸지 않고
그대로 써서 받습니다. 이 모듈은 보낼 제목 id 목록을 쓰고, 돌아온 라벨로 κ를 계산할 뿐 API를 부르지 않습니다.

    python -m housing_workbench.llm_kappa ids                 # 1) 키트 300건의 title_id 목록
    python -m housing_workbench.llm_tone submit --files $(cat tmp/wide_news_files.txt) \\
        --output data/processed/label-kit-v2/llm_labels \\
        --only-ids data/processed/label-kit-v2/llm_labels/kit_title_ids.txt     # 2) 유료, 사람 승인 후
    python -m housing_workbench.llm_tone collect --output data/processed/label-kit-v2/llm_labels
    python -m housing_workbench.llm_kappa kappa               # 3) κ → artifacts/llm-kappa-v1/result.json

제목·라벨 원본은 git 제외 `data/processed/label-kit-v2/` 아래에만 둡니다. 결과 파일에는 집계만 씁니다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench import llm_tone
from housing_workbench.select.labels import CLASSES, KAPPA_SEED, TO_HUMAN, kappa_with_interval
from housing_workbench.study_v2_more import read_labels

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "data/processed/label-kit-v2"
EXT = KIT / "ext100"
LLM_DIR = KIT / "llm_labels"
IDS = LLM_DIR / "kit_title_ids.txt"
OUT = ROOT / "artifacts/llm-kappa-v1/result.json"
LABELS_1 = KIT / "labels_user1.xlsx"
LABELS_2 = ROOT / "제출/사람라벨/뉴스제목_라벨링_2번라벨러_완료.xlsx"
EXT_NAMES = ("뉴스제목_추가100_1번라벨러_완료.xlsx", "뉴스제목_추가100_2번라벨러_완료.xlsx")
EXT_FOLDERS = (ROOT / "제출/사람라벨", Path.home() / "Desktop/뉴스제목_라벨링_추가100")
SEED, REPS, GATE = 46, 2000, 0.6
# 연구 v2 확장 추정(llm-tone-wide-v1/estimate.json)에 적힌 Batch 단가(USD / 100만 토큰)
PRICE_PER_MTOK = {"input": 1.0, "output": 5.0}
LABEL = "보충 13 추가: 기획안이 정한 사람 대 LLM 일치도 (사후·탐색적)"
ORIGINAL_LLM = ROOT / "data/processed/llm-tone-v1/title_labels_private.csv"  # 학습 라벨 원본
# §12.5 추가 4: 단순 무작위 300건 (가중 없는 κ, 항목 재추출 부트스트랩 seed 48)
RANDOM = KIT / "random300"
RANDOM_LLM = RANDOM / "llm_labels"
RANDOM_NAMES = ("뉴스제목_무작위300_1번라벨러_완료.xlsx", "뉴스제목_무작위300_2번라벨러_완료.xlsx")
RANDOM_FOLDERS = (ROOT / "제출/사람라벨", Path.home() / "Desktop/뉴스제목_라벨링_무작위300")
RANDOM_SEED = 48


def prompt_sha256() -> str:
    """llm_tone 요약 파일(prompt_sha256)과 같은 정의: SYSTEM + SCHEMA."""
    text = llm_tone.SYSTEM + json.dumps(llm_tone.SCHEMA, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def keys(with_ext: bool) -> pd.DataFrame:
    parts = [KIT / "key_private.csv"] + ([EXT / "key_private.csv"] if with_ext else [])
    columns = ["id", "title_id", "stratum", "stratum_population", "predicted"]
    return pd.concat(
        [pd.read_csv(p, dtype=str, encoding="utf-8-sig")[columns] for p in parts], ignore_index=True
    ).astype({"stratum_population": int})


def ext_files(names=EXT_NAMES, folders=EXT_FOLDERS) -> tuple[Path, Path] | None:
    """완료된 라벨 파일 두 개(둘 다 있을 때만)."""
    for folder in folders:
        found = tuple(folder / name for name in names)
        if all(p.exists() for p in found):
            return found
    return None


def human_labels(with_ext: bool) -> pd.DataFrame:
    first = read_labels(LABELS_1)[["id", "label_1"]]
    second = read_labels(LABELS_2)[["id", "label_2"]]
    if with_ext:
        e1, e2 = ext_files()
        first = pd.concat([first, read_labels(e1)[["id", "label_1"]]], ignore_index=True)
        second = pd.concat([second, read_labels(e2)[["id", "label_2"]]], ignore_index=True)
    return first.merge(second, on="id", how="outer", validate="one_to_one")


def items(key: pd.DataFrame, humans: pd.DataFrame, llm: pd.DataFrame) -> pd.DataFrame:
    """키 + 사람 라벨 + LLM 라벨(낙관·중립·비관 → 상승·중립·하락). 빠진 값이 있으면 거부."""
    lookup = dict(zip(llm.title_id, llm.label, strict=True))
    frame = key.merge(humans, on="id", how="left", validate="one_to_one")
    frame["llm"] = frame.title_id.map(lookup).map(TO_HUMAN)
    frame["clf"] = frame.predicted.map(TO_HUMAN)
    missing = frame[["label_1", "label_2", "llm"]].isna().sum()
    if missing.any():
        raise ValueError(f"비어 있는 라벨: {missing[missing > 0].to_dict()}")
    if not frame[["label_1", "label_2", "llm"]].isin(CLASSES).all().all():
        raise ValueError("허용되지 않는 라벨 값이 있습니다.")
    return frame


def gate(kappa: float) -> str:
    return "허용(≥ 0.6)" if kappa >= GATE else "불허(< 0.6)"


def confusion(a: pd.Series, b: pd.Series) -> dict:
    return (
        pd.crosstab(a, b).reindex(index=CLASSES, columns=CLASSES, fill_value=0)
        .astype(int).to_dict(orient="index")
    )  # fmt: skip


def compare(frame: pd.DataFrame, human: str, other: str = "llm", seed: int = SEED) -> dict:
    """사람 한 열 대 LLM(또는 분류기): 층 가중 κ와 구간, 가중 없는 κ·정확도, 혼동 행렬(행 사람)."""
    out = kappa_with_interval(frame.reset_index(drop=True), human, other, seed=seed, reps=REPS)
    out["accuracy_unweighted"] = float((frame[human] == frame[other]).mean())
    out["confusion_human_rows"] = confusion(frame[human], frame[other])
    if other == "llm":
        out["gate"] = gate(out["kappa_population_weighted"])
    return out


def score(frame: pd.DataFrame) -> dict:
    agreed = frame.loc[frame.label_1 == frame.label_2]
    rows = {
        "llm_vs_labeller_1": compare(frame, "label_1"),
        "llm_vs_labeller_2": compare(frame, "label_2"),
        "llm_vs_agreed_items": compare(agreed, "label_1"),
    }
    verdicts = {r["gate"] for r in rows.values()}
    # 분류기 대 사람: 13y와 같은 방법·seed(45)
    classifier = {
        "classifier_vs_labeller_1": compare(frame, "label_1", "clf", KAPPA_SEED),
        "classifier_vs_labeller_2": compare(frame, "label_2", "clf", KAPPA_SEED),
        "classifier_vs_agreed_items": compare(agreed, "label_1", "clf", KAPPA_SEED),
        "human_vs_human": compare(frame, "label_1", "label_2", KAPPA_SEED),
    }
    return {
        "n": int(len(frame)),
        "n_agreed": int(len(agreed)),
        "by_stratum": frame.stratum.value_counts().to_dict(),
        "llm_label_counts": frame.llm.value_counts().to_dict(),
        **rows,
        "gate_verdict": verdicts.pop() if len(verdicts) == 1 else "세 비교의 판정이 갈림",
        **classifier,
    }


def retest(frame: pd.DataFrame, original: pd.DataFrame) -> dict:
    """학습 라벨 원본이 있는 제목에서 원본 대 새 LLM 라벨(같은 모델·지시문)의 일치."""
    from sklearn.metrics import cohen_kappa_score

    lookup = dict(zip(original.title_id, original.label, strict=True))
    both = frame.assign(original=frame.title_id.map(lookup).map(TO_HUMAN)).dropna(
        subset=["original"]
    )
    return {
        "n": int(len(both)),
        "agreement": float((both.original == both.llm).mean()),
        "cohen_kappa": float(cohen_kappa_score(both.original, both.llm, labels=CLASSES)),
        "confusion_original_rows_new_columns": confusion(both.original, both.llm),
    }


def kappa_boot(a: pd.Series, b: pd.Series, seed: int = RANDOM_SEED, reps: int = REPS) -> dict:
    """가중 없는 Cohen κ와 항목 재추출 부트스트랩 95% 구간(단순 무작위 표본)."""
    from sklearn.metrics import cohen_kappa_score

    a, b = a.to_numpy(), b.to_numpy()
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(reps):
        idx = rng.integers(0, len(a), len(a))
        draws.append(cohen_kappa_score(a[idx], b[idx], labels=CLASSES))
    lo, hi = np.nanquantile(draws, [0.025, 0.975])
    return {"n": int(len(a)), "cohen_kappa": float(cohen_kappa_score(a, b, labels=CLASSES)),
            "ci_95": [float(lo), float(hi)], "agreement": float((a == b).mean()),
            "confusion_first_rows": confusion(pd.Series(a), pd.Series(b))}  # fmt: skip


def score_random(frame: pd.DataFrame) -> dict:
    agreed = frame.loc[frame.label_1 == frame.label_2]
    llm = {
        "llm_vs_labeller_1": kappa_boot(frame.label_1, frame.llm),
        "llm_vs_labeller_2": kappa_boot(frame.label_2, frame.llm),
        "llm_vs_agreed_items": kappa_boot(agreed.label_1, agreed.llm),
    }
    for row in llm.values():
        row["gate"] = gate(row["cohen_kappa"])
    verdicts = {r["gate"] for r in llm.values()}
    return {
        "n": int(len(frame)),
        "n_agreed": int(len(agreed)),
        "human_vs_human": kappa_boot(frame.label_1, frame.label_2),
        "classifier_vs_labeller_1": kappa_boot(frame.label_1, frame.clf),
        "classifier_vs_labeller_2": kappa_boot(frame.label_2, frame.clf),
        "classifier_vs_agreed_items": kappa_boot(agreed.label_1, agreed.clf),
        **llm,
        "gate_verdict": verdicts.pop() if len(verdicts) == 1 else "세 비교의 판정이 갈림",
    }


def provenance(path: Path) -> dict:
    """돌아온 파일의 저장 프로그램과 생성·수정 시각(docProps). 사람 이름 필드는 읽지 않습니다."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        app = z.read("docProps/app.xml").decode() if "docProps/app.xml" in names else ""
        core = z.read("docProps/core.xml").decode() if "docProps/core.xml" in names else ""

    def tag(text: str, name: str) -> str | None:
        found = re.search(rf"<(?:\w+:)?{name}[^>]*>([^<]*)</", text)
        return found.group(1) if found else None

    return {"file": path.name, "application": tag(app, "Application"),
            "app_version": tag(app, "AppVersion"), "created": tag(core, "created"),
            "modified": tag(core, "modified"), "has_docprops": bool(app or core),
            "file_mtime_utc": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat()}  # fmt: skip


def batch_meta(directory: Path = LLM_DIR) -> dict:
    state = json.loads((directory / "batches.json").read_text())
    logs = json.loads((directory / "collect_log.json").read_text())
    # collect는 실행할 때마다 배치 결과 전체를 다시 읽으므로 마지막 기록이 전체 사용량입니다.
    tokens = dict(logs[-1]["usage_tokens"])
    cost = sum(tokens[k] / 1e6 * PRICE_PER_MTOK[k] for k in tokens)
    return {
        "model": state["model"],
        "batches": state["batches"],
        "titles_sent": state["titles"],
        "submitted_at": state["submitted_at"],
        "collected_at": logs[-1]["collected_at"],
        "labeled": logs[-1]["labeled"],
        "missing": logs[-1]["missing"],
        "usage_tokens": tokens,
        "collect_runs": len(logs),
        "cost_usd_estimate": round(cost, 4),
        "cost_basis": f"토큰 × Batch 단가 {PRICE_PER_MTOK} USD/100만 토큰(청구서 금액 아님)",
    }


def _ids(_args) -> None:
    key = keys(with_ext=True)
    if key.title_id.duplicated().any() or len(key) != 300:
        raise ValueError("키트 제목 id가 300개가 아니거나 겹칩니다.")
    LLM_DIR.mkdir(parents=True, exist_ok=True)
    IDS.write_text("\n".join(key.title_id) + "\n")
    print(f"title_id {len(key)}개 → {IDS.relative_to(ROOT)}")


def random_result() -> dict:
    """§12.5 추가 4. 사람 파일 두 개와 LLM 라벨이 모두 있을 때만 계산합니다."""
    files = ext_files(RANDOM_NAMES, RANDOM_FOLDERS)
    labels = RANDOM_LLM / "title_labels_private.csv"
    if not files or not labels.exists():
        return {"status": "완료 파일 두 개 또는 LLM 라벨이 아직 없음",
                "human_files": bool(files), "llm_labels": labels.exists()}  # fmt: skip
    key = pd.read_csv(RANDOM / "key_private.csv", dtype=str, encoding="utf-8-sig")
    humans = read_labels(files[0])[["id", "label_1"]].merge(
        read_labels(files[1])[["id", "label_2"]], on="id", validate="one_to_one"
    )
    key = key.assign(stratum="무작위", stratum_population=0)
    frame = items(key, humans, pd.read_csv(labels, dtype=str))
    return {
        "method": f"가중 없는 Cohen κ, 항목 재추출 부트스트랩 {REPS}회(seed {RANDOM_SEED}) 2.5·97.5% 분위",
        "gate_rule": "기획안 4.2절 판정은 이 표본의 사람 대 LLM κ 점추정(세 비교가 같을 때 그 판정)",
        "llm": batch_meta(RANDOM_LLM),
        "provenance": [provenance(p) for p in files],
        **score_random(frame),
    }


def _kappa(_args) -> None:
    llm = pd.read_csv(LLM_DIR / "title_labels_private.csv", dtype=str)
    meta = batch_meta()
    if meta["model"] != llm_tone.FULL_MODEL:
        raise ValueError("LLM 라벨의 모델이 학습 라벨 모델과 다릅니다.")
    result = {
        "label": LABEL,
        "protocol": "docs/proposal-run-plan.md 보충 13 추가; 기획안 4.2절 (κ ≥ 0.6이면 LLM 라벨 허용)",
        "llm": {
            **meta,
            "code": "src/housing_workbench/llm_tone.py (submit/collect, 바꾸지 않음)",
            "code_sha256": hashlib.sha256(Path(llm_tone.__file__).read_bytes()).hexdigest(),
            "prompt_sha256": prompt_sha256(),
            "input": "제목만(본문 없음), 요청당 제목 100개",
        },
        "method": f"층(분류기 예측) 모집단 비율로 혼동 행렬을 가중한 Cohen κ, 층별 재추출 부트스트랩 "
        f"{REPS}회(seed {SEED}) 2.5·97.5% 분위; 가중 없는 κ·정확도 함께. 판정은 층 가중 κ 점추정.",
        "gate_rule": "세 비교(1번, 2번, 두 사람 일치 항목) 모두 같은 판정일 때 그 판정, 아니면 '갈림'",
        "scope_200": score(items(keys(False), human_labels(False), llm)),
        "scope_300": None,
        "created_at": datetime.now(UTC).isoformat(),
    }
    if ext_files():
        frame = items(keys(True), human_labels(True), llm)
        result["scope_300"] = score(frame)
        result["scope_300_provenance"] = [provenance(p) for p in ext_files()]
        result["retest_original_training_labels"] = retest(
            frame, pd.read_csv(ORIGINAL_LLM, dtype=str)
        )
    else:
        result["scope_300_status"] = "추가 100건의 완료 파일 두 개가 아직 없음"
    result["random_300"] = random_result()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    verdicts = {s: (result[s] or {}).get("gate_verdict") for s in ("scope_200", "scope_300")}
    print(json.dumps(verdicts, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m housing_workbench.llm_kappa", description=__doc__
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("ids")
    sub.add_parser("kappa")
    args = parser.parse_args(argv)
    try:
        {"ids": _ids, "kappa": _kappa}[args.command](args)
    except (ValueError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
