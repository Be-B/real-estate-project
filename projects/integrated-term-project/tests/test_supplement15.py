"""보충 15: 06s 삼분위 규칙과 LLM 재검정 지시문의 단위 시험 (자료·API 없이)."""

import numpy as np
import pandas as pd

from housing_workbench import llm_kappa_codebook as cb
from housing_workbench import llm_tone
from housing_workbench.select.rq1_sopmi import tercile


def test_tercile_keeps_top_and_bottom_thirds_only():
    months = [f"2014-{m:02d}" for m in range(1, 10)]
    tone = pd.Series(np.arange(9, dtype=float) - 4, index=months)  # −4 … +4
    out, cuts = tercile(tone, months)
    assert cuts["window_months"] == 9
    assert (out[months[:3]] == -1).all() and (out[months[-3:]] == 1).all()
    assert (out[months[3:6]] == 0).all()  # middle third → 0, dropped by the sign rule


def test_tercile_cut_points_use_only_the_window_and_keep_missing():
    tone = pd.Series([-1.0, 0.0, 1.0, np.nan, 100.0], index=["a", "b", "c", "d", "e"])
    out, cuts = tercile(tone, ["a", "b", "c", "d"])
    assert cuts["window_months"] == 3  # "e" is outside the window, "d" is missing
    assert np.isnan(out["d"])
    assert out["e"] == 1.0


def test_codebook_prompt_follows_the_human_instructions_and_schema():
    for phrase in ("오를 압력", "내릴 압력", "섞여 있거나", "애매하면 중립", "지어낸 문장"):
        assert phrase in cb.SYSTEM_CODEBOOK
    assert "규제 완화" not in cb.SYSTEM_CODEBOOK  # 원래 지시문(부록 B)의 정의와 다름
    params = llm_tone.request_params(cb.MODELS[0], ["제목 하나"], system=cb.SYSTEM_CODEBOOK)
    assert params["system"] == cb.SYSTEM_CODEBOOK
    assert params["output_config"]["format"]["schema"] == llm_tone.SCHEMA
    assert cb.prompt_sha256() == cb.prompt_sha256()
    assert cb.MODELS == (llm_tone.FULL_MODEL, llm_tone.CHECK_MODEL)
