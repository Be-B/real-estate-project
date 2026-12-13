"""Shared helpers: step output (never overwritten) and interval reading."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.proposal_run import config as frozen

ROOT = frozen.ROOT
PUBLISHED = ROOT / "artifacts/proposal-run-v1"
ANALYSES = {
    "A": "기획안 재현 분석",
    "B": "매수 손해 패턴 분석",
    "C": "방향·사건연구 분석",
}
NATURE = "사후·탐색적(보충 9). 기존 결과 폴더와 동결 코드는 바꾸지 않습니다."


def sibling_project(name: str, start: Path | None = None) -> Path | None:
    """Team-repo layout: this package sits in ``projects/integrated-term-project/``, the other analyses
    in ``projects/<name>``. Walk up from this file to the first directory holding ``projects/<name>``;
    ``None`` when there is none (pass the folder explicitly then)."""
    for parent in Path(start or __file__).resolve().parents:
        candidate = parent / "projects" / name
        if candidate.is_dir():
            return candidate
    return None


def refuse_existing(out: Path, slug: str) -> None:
    if (out / slug / "result.json").exists():
        raise SystemExit(f"이미 결과가 있습니다: {out / slug}. 덮어쓰지 않습니다.")


def write_step(out: Path, slug: str, result: dict, files: dict[str, pd.DataFrame]) -> None:
    # Imported here: integrated.compare imports sibling_project from this module (no import cycle).
    from housing_workbench.integrated.__main__ import write_json

    refuse_existing(out, slug)
    directory = out / slug
    directory.mkdir(parents=True, exist_ok=True)
    for name, frame in files.items():
        frame.to_csv(directory / name, index=False)
    write_json(directory / "result.json", {"step": slug, "nature": NATURE, **result})


def zero_reading(interval) -> str:
    if interval is None or any(v is None or not np.isfinite(v) for v in interval):
        return "구간 없음"
    return "0 포함" if interval[0] <= 0 <= interval[1] else "0을 벗어남"
