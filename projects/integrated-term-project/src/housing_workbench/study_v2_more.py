"""Study v2 §12: RQ5–RQ8 and the human label kit (exploratory; docs/study-v2-protocol.md §12).

    python -m housing_workbench.study_v2_more label-kit --files-list F [--copy-to PATH]
    python -m housing_workbench.study_v2_more label-kit-ext --files-list F    # §12.5 추가 2 (100건)
    python -m housing_workbench.study_v2_more label-score --labeler human|ai:<model> [--sheet XLSX|CSV ...]
        [--sheet2 XLSX|CSV ...] [--key CSV ...] [--out JSON]
    python -m housing_workbench.study_v2_more items       # RQ5 survey-item decomposition
    python -m housing_workbench.study_v2_more direction   # RQ6 direction and turning points
    python -m housing_workbench.study_v2_more combine     # RQ7 equal-weight combinations
    python -m housing_workbench.study_v2_more forecast    # RQ8 prospective forecasts (once)
    python -m housing_workbench.study_v2_more score       # RQ8 scoring after KB publishes

§12 was fixed before any of these results (53848ce). Everything here is exploratory.
Windows: "main" = §8 rows (origins 2020-01.., narrow α grid), "aux" = §9 C2 rows (origins
2016-01..2019-12, wide α grid). No LLM, no external API. KB values, titles and article keys
stay in git-ignored data/processed; only derived statistics and model forecasts (% changes)
are published.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_classic as classic
from housing_workbench import study_v2_replication as rp
from housing_workbench import study_v2_robustness as rb

PROTOCOL = "docs/study-v2-protocol.md §12"
LABEL = "탐색적(§11까지의 결과를 본 뒤 추가, 결과 계산 전 등록)"
H = 3
ITEMS = {"B": "buyer_superiority", "O": "price_outlook", "T": "trade_activity"}
ITEM_NAMES = {"B": "매수우위", "O": "매매가격 전망", "T": "매매거래활발"}
WINDOWS = {
    "main": {"table": "r8", "start": v2.TEST_START, "end": None, "alphas": v2.ALPHAS},
    "aux": {"table": "c2", "start": rp.C2_START, "end": rp.C2_END, "alphas": rp.ALPHAS_WIDE},
}
TURN_HALF_WIDTH = 3
MA_WEIGHTS = np.array([0.5, 1, 1, 1, 1, 1, 0.5]) / 6  # 2×6 centered moving average
DIRECTION_MODELS = ("S+", "F+", "G0", "ARIMA", "gu_mean")
DIRECTION_TESTS = {
    "H6a": {"a": "F+", "scope": "all"},
    "H6b": {"a": "ARIMA", "scope": "all"},
    "H6c": {"a": "F+", "scope": "turning"},
    "H6d": {"a": "ARIMA", "scope": "turning"},
}
COMBOS = {"C1": ("S+", "ARIMA"), "C2c": ("S+", "F+", "ARIMA")}
COMBINE_TESTS = {
    "H7a": {"b": "C1", "a": "S+", "horizon": 3, "family": "holm"},
    "H7b": {"b": "C1", "a": "ARIMA", "horizon": 3, "family": "holm"},
    "H7c": {"b": "C2c", "a": "S+", "horizon": 3, "family": "보조"},
    "H7a_h1": {"b": "C1", "a": "S+", "horizon": 1, "family": "보조"},
    "H7b_h1": {"b": "C1", "a": "ARIMA", "horizon": 1, "family": "보조"},
    "H7c_h1": {"b": "C2c", "a": "S+", "horizon": 1, "family": "보조"},
}
PROSPECTIVE_MODELS = ("S+", "F+", "G0", "ARIMA", "gu_mean", "C1", "C2c")

OUT = v2.OUT
ITEMS_PREDICTIONS = OUT / "more_items_predictions.csv"
ITEMS_RESULTS = OUT / "more_items_results.json"
DIRECTION_RESULTS = OUT / "more_direction_results.json"
COMBINE_RESULTS = OUT / "more_combine_results.json"
PUBLIC = Path("public_artifacts/current")
PROSPECTIVE_SCORES = OUT / "more_prospective_scores.json"

KIT = Path("data/processed/label-kit-v2")
WORKBOOK = KIT / "뉴스제목-라벨링.xlsx"
SHEET_CSV = KIT / "sheet.csv"
KEY = KIT / "key_private.csv"
KIT_SUMMARY = KIT / "kit_summary.json"
LABEL_SCORES = OUT / "more_label_scores.json"
CLASSIFIER = Path("data/processed/direction-v1/model_private.joblib")
HUMAN_LABELS = ("상승", "하락", "중립")
TO_CLASSIFIER = {"상승": "낙관", "하락": "비관", "중립": "중립"}
PER_CLASS = {"낙관": 67, "중립": 67, "비관": 66}
HOLDOUT = ("2020-01", "2026-10")
KIT_SEED = 42
# §12.5 추가 2: 같은 모집단·예측에서 기존 200건을 뺀 100건(seed 43), 별도 폴더
EXT_DIR = KIT / "ext100"
EXT_PER_CLASS = {"낙관": 34, "중립": 33, "비관": 33}
EXT_SEED = 43
EXT_FIRST_ID = 201
# §12.5 추가 4: 같은 모집단에서 이미 라벨한 300건을 뺀 단순 무작위 300건(seed 47), id R001~
RANDOM_DIR = KIT / "random300"
RANDOM_N, RANDOM_SEED = 300, 47
XLSX_COLUMNS = ["id", "날짜", "제목", "라벨_1", "라벨_2", "메모"]
XLSX_RENAME = {
    "id": "id", "날짜": "month", "제목": "title", "라벨_1": "label_1", "라벨_2": "label_2",
    "메모": "memo", "조정": "adjudicated",
}  # fmt: skip
CSV_RENAME = {"annotator_1": "label_1", "annotator_2": "label_2"}
GUIDE = [
    "뉴스 제목 라벨링 안내",
    "",
    "무엇을 하나요: '라벨링' 시트의 제목 200개마다, 그 제목이 서울 아파트 가격의 방향에 대해 "
    "무엇을 시사하는지 하나를 고릅니다(칸을 누르면 목록이 나옵니다).",
    "",
    "상승 = 가격이 오르거나 오를 압력을 시사 (오름, 반등, 신고가, 매수세 증가, 공급 부족 등)",
    "하락 = 가격이 내리거나 내릴 압력을 시사 (내림, 약세, 급매, 거래 위축, 매물 증가 등)",
    "중립 = 방향이 없거나, 섞여 있거나, 불분명하거나, 주택 가격과 관계없음",
    "",
    "규칙",
    "1. 제목만 보고 판단합니다. 기사를 검색하거나 열어 보지 않습니다.",
    "2. 실제로 그 뒤에 가격이 어떻게 됐는지는 생각하지 않습니다.",
    "3. 다른 라벨러와 상의하지 않고, 다른 라벨러의 칸을 보지 않습니다.",
    "4. 애매하면 중립입니다. 이유를 남기고 싶으면 '메모'에 적습니다.",
    "5. id·날짜·제목 열과 행 순서는 바꾸지 않습니다.",
    "",
    "누가 어느 칸에: 라벨_1 = 1번 라벨러(본인), 라벨_2 = 2번 라벨러(다른 팀원). 두 사람의 "
    "일치도(Cohen's κ)를 내려면 서로 독립이어야 하므로, 2번 라벨러는 라벨링 전에 복사해 둔 "
    "빈 사본에서 라벨_2만 채우고, 그 파일을 따로 돌려줍니다(채점 때 --sheet2로 넣음).",
    "",
    "예시 (설명용으로 지어낸 문장이며 실제 기사가 아닙니다)",
    "'강남 재건축 단지 호가 한 주 새 1억 껑충' → 상승",
    "'서울 아파트 매물 쌓이고 급매만 거래' → 하락",
    "'기준금리 또 인상… 대출 부담에 매수 문의 뚝' → 하락",
    "'국토부, 내년 공공주택 공급 일정 발표' → 중립",
    "",
    "소요 시간: 약 1시간(제목당 15–20초).",
]


# ---------------------------------------------------------------------------- shared


def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _cmp(predictions: pd.DataFrame, name: str) -> pd.DataFrame:
    out = predictions[["gu_code", "gu", "month", "horizon", "y_true", "y_pred"]].copy()
    out["model"], out["feature_group"] = "cmp", name
    return out


def _holm_into(tests: dict, names: list[str], key: str = "dm_one_sided_p") -> None:
    p = [1.0 if tests[n][key] is None else tests[n][key] for n in names]
    for name, value in zip(names, v2.holm(p), strict=True):
        tests[name]["holm_p"] = float(value)
        tests[name]["reject_5pct_holm"] = bool(value < 0.05)


def window_frame(window: str, keys: pd.DataFrame | None = None) -> pd.DataFrame:
    """§11 comparison frame (all stored forecasts on identical keys) for one window."""
    keys = classic.load_keys() if keys is None else keys
    arima = pd.read_csv(classic.PREDICTIONS[("arima", "sample")], dtype={"gu_code": str})
    aux = pd.read_csv(classic.AUX_RIDGE, dtype={"gu_code": str})
    return classic.collect(window, keys, {"ARIMA": arima}, aux)


# ---------------------------------------------------------------------------- RQ5


def item_groups() -> dict[str, list[str]]:
    f, s = rb.GROUPS["F+"], rb.GROUPS["S+"]
    groups = {"F+": f, "S+": s}
    for key, column in ITEMS.items():
        groups[f"F+{key}"] = [*f, column]
    for key, column in ITEMS.items():
        groups[f"S+-{key}"] = [c for c in s if c != column]
    return groups


def item_predictions(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    parts = []
    for window, spec in WINDOWS.items():
        table = tables[spec["table"]]
        origin_list = rp.origins(table, H, spec["start"], spec["end"])
        for group, features in item_groups().items():
            X, y, g, t, usable = rp._arrays(table, features, H)
            rows, predicted, alpha = rp.expanding_ridge(
                X, y, g, t, usable, origin_list, H, spec["alphas"]
            )
            part = table.iloc[rows][["gu_code", "gu", "month"]].reset_index(drop=True)
            part["y_true"], part["y_pred"], part["alpha"] = y[rows], predicted, alpha
            part["model"], part["feature_group"], part["horizon"] = "cmp", group, H
            part["window"] = window
            parts.append(part)
    return pd.concat(parts, ignore_index=True)


def check_reproduction(predictions: pd.DataFrame) -> dict:
    """Refit F+/S+ must equal the stored §8 (main) and §11 aux-window (C2 rows) forecasts."""
    stored = {
        "main": pd.read_csv(OUT / "robustness_predictions.csv", dtype={"gu_code": str}),
        "aux": pd.read_csv(classic.AUX_RIDGE, dtype={"gu_code": str}),
    }
    out = {}
    for window, frame in stored.items():
        frame = frame.loc[frame.model.eq("ridge") & frame.horizon.eq(H)]
        for group in ("F+", "S+"):
            ref = frame.loc[frame.feature_group.eq(group)]
            new = predictions.loc[
                predictions.window.eq(window) & predictions.feature_group.eq(group)
            ]
            paired = new.merge(ref, on=["gu_code", "month"], suffixes=("", "_ref"))
            same = len(paired) == len(ref) == len(new) and np.allclose(
                paired.y_pred, paired.y_pred_ref, rtol=0, atol=1e-9
            )
            if not same:
                raise ValueError(f"{window} {group} 재적합이 저장된 예측과 다릅니다.")
            out[f"{window}_{group}"] = {"rows": int(len(paired)), "max_abs_diff": float(
                (paired.y_pred - paired.y_pred_ref).abs().max()
            )}  # fmt: skip
    return out


def item_tests(frame: pd.DataFrame) -> dict:
    """H5a (F+ + item vs F+) and H5b (S+ vs S+ − item), Holm within each family of 3."""
    tests = {}
    for key in ITEMS:
        tests[f"H5a_{key}"] = {
            **classic.hypothesis(frame, f"F+{key}", "F+", H),
            "item": key,
            "family": "H5a",
        }
        tests[f"H5b_{key}"] = {
            **classic.hypothesis(frame, "S+", f"S+-{key}", H),
            "item": key,
            "family": "H5b",
        }
    for family in ("H5a", "H5b"):
        _holm_into(tests, [f"{family}_{key}" for key in ITEMS])
    return tests


def analyze_items(predictions: pd.DataFrame) -> dict:
    windows = {}
    for window in WINDOWS:
        frame = predictions.loc[predictions.window.eq(window)].drop(columns=["window", "alpha"])
        windows[window] = {"mae": classic.mae_table(frame), "tests": item_tests(frame)}
    verdict = {}
    for key in ITEMS:
        passed = {
            family: [
                w for w in WINDOWS if windows[w]["tests"][f"{family}_{key}"]["reject_5pct_holm"]
            ]
            for family in ("H5a", "H5b")
        }
        verdict[key] = {
            "name": ITEM_NAMES[key],
            "holm_pass_windows": passed,
            "both_windows_any_family": any(len(v) == len(WINDOWS) for v in passed.values()),
        }
    return {"windows": windows, "verdict": verdict}


# ---------------------------------------------------------------------------- RQ6


def seoul_monthly_change(kb_monthly: pd.DataFrame) -> pd.Series:
    """Mean over the 25 gu of 100·Δlog KB apartment sale index, 2014-02 onward."""
    series = classic.monthly_series(kb_monthly, v2.SAMPLE_START)
    return series.loc[series.index >= "2014-02"].mean(axis=1)


def centered_ma(values: pd.Series) -> pd.Series:
    x = values.to_numpy(float)
    out = np.full(len(x), np.nan)
    for i in range(3, len(x) - 3):
        out[i] = MA_WEIGHTS @ x[i - 3 : i + 4]
    return pd.Series(out, index=values.index)


def turning_points(ma: pd.Series) -> list[str]:
    up = (ma > 0).to_numpy()
    defined = ma.notna().to_numpy()
    return [
        str(ma.index[i])
        for i in range(1, len(ma))
        if defined[i] and defined[i - 1] and up[i] != up[i - 1]
    ]


def in_turning_window(origins, turning: list[str], horizon: int = H) -> np.ndarray:
    """True where the target-end month (origin + h) is within ±3 months of a turning point."""
    end = v2.month_index(list(origins)) + horizon
    if not turning:
        return np.zeros(len(end), bool)
    tp = v2.month_index(turning)
    return (np.abs(end[:, None] - tp[None, :]) <= TURN_HALF_WIDTH).any(axis=1)


def zero_one_loss(frame: pd.DataFrame) -> pd.Series:
    return ((frame.y_pred > 0) != (frame.y_true > 0)).astype(float)


def ratio_block_bootstrap(z, w, *, block: int, seed: int = v2.SEED, repetitions: int = 2000):
    """Moving-block CI of Σz/Σw over the full month calendar (same draws as diagnostics)."""
    z, w = np.asarray(z, float), np.asarray(w, float)
    n = len(z)
    if n // block < 5 or w.sum() == 0:
        return None
    rng = np.random.default_rng(seed)
    starts = np.arange(n - block + 1)
    needed = math.ceil(n / block)
    draws = []
    for _ in range(repetitions):
        selected = rng.choice(starts, size=needed, replace=True)
        index = np.concatenate([np.arange(s, s + block) for s in selected])[:n]
        total = w[index].sum()
        if total > 0:
            draws.append(z[index].sum() / total)
    return [float(v) for v in np.quantile(draws, [0.025, 0.975])]


def mcnemar(loss_b: np.ndarray, loss_a: np.ndarray) -> dict:
    """Exact McNemar on gu-month pairs (reference only: ignores within-month dependence)."""
    b_only = int(((loss_b == 0) & (loss_a == 1)).sum())  # B right, A wrong
    a_only = int(((loss_b == 1) & (loss_a == 0)).sum())
    n = b_only + a_only
    two_sided = float(stats.binomtest(b_only, n, 0.5).pvalue) if n else None
    return {"b_right_a_wrong": b_only, "a_right_b_wrong": a_only, "exact_p_two_sided": two_sided}


def direction_test(frame: pd.DataFrame, b: str, a: str, months_in_window=None) -> dict:
    """DM-HLN on the monthly 0-1 loss differential B − A (negative favors B)."""
    from housing_workbench.diagnostics import monthly_block_bootstrap
    from housing_workbench.forecast_tests import diebold_mariano

    side = frame.loc[frame.horizon.eq(H)]
    pa = side.loc[side.feature_group.eq(a)]
    pb = side.loc[side.feature_group.eq(b)]
    paired = pa.merge(pb, on=["gu_code", "month"], suffixes=("_a", "_b"), validate="one_to_one")
    paired["loss_a"] = ((paired.y_pred_a > 0) != (paired.y_true_a > 0)).astype(float)
    paired["loss_b"] = ((paired.y_pred_b > 0) != (paired.y_true_b > 0)).astype(float)
    paired["d"] = paired.loss_b - paired.loss_a
    monthly = paired.groupby("month").d.mean().sort_index()
    if months_in_window is None:
        weight = pd.Series(1.0, index=monthly.index)
    else:
        weight = monthly.index.isin(list(months_in_window)).astype(float)
        weight = pd.Series(weight, index=monthly.index)
    z = monthly * weight
    dm = diebold_mariano(z.to_numpy(), H)
    subset = paired.loc[paired.month.isin(weight.index[weight > 0])]
    result = {
        "b": b,
        "a": a,
        "months_total": int(len(monthly)),
        "months_in_scope": int(weight.sum()),
        "rows_in_scope": int(len(subset)),
        "hit_rate_b": float(1 - subset.loss_b.mean()) if len(subset) else None,
        "hit_rate_a": float(1 - subset.loss_a.mean()) if len(subset) else None,
        "always_up_hit_rate": float((subset.y_true_b > 0).mean()) if len(subset) else None,
        "diff_loss_b_minus_a": float(z.sum() / weight.sum()) if weight.sum() else None,
        "dm_on": "z_t = w_t·d_t over all months" if months_in_window is not None else "d_t",
        "dm": dm,
        "dm_one_sided_p": rp.one_sided_dm_p(dm),
        "mcnemar_reference": mcnemar(subset.loss_b.to_numpy(), subset.loss_a.to_numpy()),
    }
    if months_in_window is None:
        boot = monthly_block_bootstrap(monthly, block_months=H, seed=v2.SEED)
        result["ci_95"], result["bootstrap_status"] = boot["ci_95"], boot["status"]
    else:
        result["ci_95"] = ratio_block_bootstrap(z.to_numpy(), weight.to_numpy(), block=H)
        result["bootstrap_status"] = "computed" if result["ci_95"] else "insufficient_blocks"
    return result


def hit_rates(frame: pd.DataFrame, months=None) -> list[dict]:
    side = frame.loc[frame.horizon.eq(H)]
    if months is not None:
        side = side.loc[side.month.isin(list(months))]
    rows = []
    for name in DIRECTION_MODELS:
        part = side.loc[side.feature_group.eq(name)]
        rows.append(
            {
                "model": name,
                "rows": int(len(part)),
                "hit_rate": float(1 - zero_one_loss(part).mean()) if len(part) else None,
            }
        )
    if len(side):
        first = side.loc[side.feature_group.eq("S+")]
        rows.append(
            {"model": "always_up", "rows": int(len(first)),
             "hit_rate": float((first.y_true > 0).mean()) if len(first) else None}
        )  # fmt: skip
    return rows


def analyze_direction(frames: dict[str, pd.DataFrame], kb_monthly: pd.DataFrame) -> dict:
    change = seoul_monthly_change(kb_monthly)
    ma = centered_ma(change)
    turning = turning_points(ma)
    out = {
        "turning_points": turning,
        "ma_defined": [str(ma.dropna().index.min()), str(ma.dropna().index.max())],
        "ma_sign_by_month": {str(k): bool(v > 0) for k, v in ma.dropna().items()},
        "windows": {},
    }
    for window, frame in frames.items():
        origins = sorted(frame.loc[frame.horizon.eq(H)].month.unique())
        flags = in_turning_window(origins, turning)
        months = [m for m, f in zip(origins, flags, strict=True) if f]
        tests = {}
        for name, spec in DIRECTION_TESTS.items():
            scope = months if spec["scope"] == "turning" else None
            tests[name] = {**direction_test(frame, "S+", spec["a"], scope), "scope": spec["scope"]}
        _holm_into(tests, list(DIRECTION_TESTS))
        out["windows"][window] = {
            "origins": len(origins),
            "turning_window_origins": months,
            "hit_rates_all": hit_rates(frame),
            "hit_rates_turning": hit_rates(frame, months),
            "tests": tests,
            "holm_role": "주 가족(2020+)" if window == "main" else "보조(별도 홀름)",
        }
    return out


# ---------------------------------------------------------------------------- RQ7


def add_combinations(frame: pd.DataFrame) -> pd.DataFrame:
    keys = ["gu_code", "gu", "month", "horizon", "y_true"]
    parts = [frame]
    for name, members in COMBOS.items():
        merged = None
        for member in members:
            side = frame.loc[frame.feature_group.eq(member), [*keys, "y_pred"]]
            side = side.rename(columns={"y_pred": member})
            merged = side if merged is None else merged.merge(
                side.drop(columns=["gu", "y_true"]), on=["gu_code", "month", "horizon"],
                validate="one_to_one",
            )  # fmt: skip
        merged["y_pred"] = merged[list(members)].mean(axis=1)
        merged["model"], merged["feature_group"] = "cmp", name
        parts.append(merged[[*keys, "y_pred", "model", "feature_group"]])
    return pd.concat(parts, ignore_index=True)


def analyze_combine(frames: dict[str, pd.DataFrame]) -> dict:
    out = {}
    shown = {"S+", "F+", "ARIMA", *COMBOS}
    for window, frame in frames.items():
        frame = add_combinations(frame.loc[frame.feature_group.isin(shown - set(COMBOS))])
        tests = {}
        for name, spec in COMBINE_TESTS.items():
            tests[name] = {**classic.hypothesis(frame, spec["b"], spec["a"], spec["horizon"]),
                           "family": spec["family"]}  # fmt: skip
        _holm_into(tests, [n for n, s in COMBINE_TESTS.items() if s["family"] == "holm"])
        out[window] = {"mae": classic.mae_table(frame), "tests": tests}
    return out


# ---------------------------------------------------------------------------- RQ8


def extend_panel(panel: pd.DataFrame, last_month: str) -> tuple[pd.DataFrame, list[str]]:
    """Append gu rows up to ``last_month`` with trade_cnt NaN and the base rate carried on.

    Only the lagged trade count (t − 1) and the base rate enter the model, so an appended
    month's own trade count is never used for that month.
    """
    panel = panel.astype({"gu_code": str}).sort_values(["gu_code", "month"])
    end = panel.month.max()
    months = pd.period_range(end, last_month, freq="M").astype(str)[1:].tolist()
    if not months:
        return panel, []
    last = panel.loc[panel.month.eq(end)]
    extra = [last.assign(month=m, trade_cnt=np.nan) for m in months]
    keep = panel.columns
    return pd.concat([panel, *extra], ignore_index=True)[keep], months


def prospective_table(kb_monthly, kb_weekly, panel, news, history) -> tuple[pd.DataFrame, dict]:
    gu = kb_monthly.loc[kb_monthly.level.eq("gu") & kb_monthly.apt_sale_index.notna()]
    origin = str(gu.month.max())
    extended, carried = extend_panel(panel, origin)
    table = v2.build_table(kb_monthly, extended, news, history)
    post = rb.post_survey_returns(kb_weekly, sorted(table.month.unique()))
    table = table.merge(
        post[["gu_code", "month", "post_survey_ret", "ref_week", "end_week"]],
        on=["gu_code", "month"], how="left", validate="one_to_one",
    )  # fmt: skip
    table = v2.prepare(table)
    info = {
        "origin": origin,
        "panel_last_month": str(panel.month.max()),
        "carried_months": carried,
        "base_rate_carried": (
            float(panel.loc[panel.month.eq(panel.month.max())].base_rate.iloc[0])
            if carried
            else None
        ),
        "post_survey_weeks": sorted(
            set(map(tuple, table.loc[table.month.eq(origin), ["ref_week", "end_week"]].values))
        ),
    }
    return table, info


def check_table(table: pd.DataFrame, stored: pd.DataFrame, skip_months=()) -> int:
    """Rebuilt rows must equal model_table.csv outside the appended (carried) months."""
    columns = [*v2.GROUPS["SN"], "target_1", "target_3"]
    paired = table.merge(stored, on=["gu_code", "month"], suffixes=("", "_s"))
    paired = paired.loc[~paired.month.isin(list(skip_months))]
    for column in columns:
        a, b = paired[column].to_numpy(float), paired[f"{column}_s"].to_numpy(float)
        if not np.allclose(a, b, equal_nan=True):
            raise ValueError(f"다시 만든 표의 {column}이 model_table.csv와 다릅니다.")
    return int(len(paired))


def fit_forecast(table: pd.DataFrame, features: list[str], horizon: int, origin: str, alphas):
    target = f"target_{horizon}"
    origin_t = int(v2.month_index([origin])[0])
    have = table[features].notna().all(axis=1) & table.month.ge(v2.SAMPLE_START)
    train = table.loc[have & table[target].notna() & (table.t <= origin_t - horizon)]
    test = table.loc[have & (table.t == origin_t)]
    if len(test) != len(v2.DISTRICTS):
        raise ValueError(f"원점 {origin}의 특성이 있는 구가 {len(test)}개입니다.")
    X, y, g = train[features].to_numpy(float), train[target].to_numpy(float), train.g.to_numpy()
    alpha, _ = v2.choose_alpha(X, y, g, train.t.to_numpy(), horizon, alphas)
    model = v2.FixedEffectRidge().fit(X, y, g, alpha)
    predicted = model.predict(test[features].to_numpy(float), test.g.to_numpy())
    means = v2._group_means(y, g, len(v2.DISTRICTS))[test.g.to_numpy()]
    out = test[["gu_code", "gu"]].reset_index(drop=True)
    out["pred"], out["gu_mean"] = predicted, means
    info = {
        "alpha": alpha,
        "train_rows": int(len(train)),
        "train_first_month": str(train.month.min()),
        "train_last_month": str(train.month.max()),
    }
    return out, info


def prospective_forecasts(table: pd.DataFrame, series: pd.DataFrame, origin: str):
    groups = {"S+": rb.GROUPS["S+"], "F+": rb.GROUPS["F+"], "G0": v2.GROUPS["G0"]}
    rows, fits = [], {}
    arima = {}
    for code in sorted(v2.DISTRICTS):
        history = series[code].dropna()
        history = history.loc[history.index <= origin]
        out = classic.arima_forecast(history.to_numpy(float))
        arima[code] = {"path": out["path"], "order": list(out["order"]), "n_obs": len(history)}
    for horizon in (1, 3):
        target_month = str(pd.Period(origin, "M") + horizon)
        preds = {}
        for name, features in groups.items():
            part, info = fit_forecast(table, features, horizon, origin, v2.ALPHAS)
            preds[name] = part.set_index("gu_code").pred
            fits[f"{name}_h{horizon}"] = info
            if name == "G0":
                preds["gu_mean"] = part.set_index("gu_code").gu_mean
                names = part.set_index("gu_code").gu
        preds["ARIMA"] = pd.Series({c: float(a["path"][:horizon].sum()) for c, a in arima.items()})
        for combo, members in COMBOS.items():
            preds[combo] = sum(preds[m] for m in members) / len(members)
        for model in PROSPECTIVE_MODELS:
            for code, value in preds[model].sort_index().items():
                rows.append(
                    {"origin_month": origin, "horizon": horizon, "target_month": target_month,
                     "gu_code": code, "gu": names[code], "model": model,
                     "forecast_pct": round(float(value), 6)}
                )  # fmt: skip
    orders = {code: a["order"] for code, a in arima.items()}
    return pd.DataFrame(rows), fits, orders


def prospective_paths(origin: str) -> tuple[Path, Path]:
    return (
        PUBLIC / f"study_v2_prospective_{origin}.csv",
        PUBLIC / f"study_v2_prospective_{origin}.json",
    )


def score_prospective(forecasts: pd.DataFrame, kb_monthly: pd.DataFrame) -> dict:
    """MAE and hit rate per model and horizon for every target KB has published."""
    gu = kb_monthly.loc[kb_monthly.level.eq("gu") & kb_monthly.apt_sale_index.notna()]
    wide = gu.pivot(index="month", columns="gu_code", values="apt_sale_index")
    available = set(wide.index)
    out, pending = {}, []
    for (horizon, origin, target), part in forecasts.groupby(
        ["horizon", "origin_month", "target_month"]
    ):
        if target not in available or origin not in available:
            pending.append({"horizon": int(horizon), "target_month": target})
            continue
        actual = 100 * (np.log(wide.loc[target]) - np.log(wide.loc[origin]))
        rows = {}
        for model, side in part.groupby("model"):
            truth = side.gu_code.map(actual).to_numpy(float)
            error = side.forecast_pct.to_numpy(float) - truth
            rows[model] = {
                "gu": int(len(side)),
                "mae_pp": float(np.abs(error).mean()),
                "rmse_pp": float(np.sqrt((error**2).mean())),
                "hit_rate": float(((side.forecast_pct.to_numpy() > 0) == (truth > 0)).mean()),
            }
        out[f"h{horizon}"] = {"origin": origin, "target_month": target, "models": rows}
    if not out:
        names = ", ".join(p["target_month"] for p in pending)
        raise ValueError(
            f"아직 공표되지 않은 목표 달만 있습니다({names}). 새 KB 파일이 필요합니다."
        )
    return {"scored": out, "pending": pending}


# ---------------------------------------------------------------------------- label kit


def classify_titles(titles: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    vectorizer, model = bundle["vectorizer"], bundle["model"]
    proba = model.predict_proba(vectorizer.transform(titles.title))
    classes = list(model.classes_)
    out = titles.copy()
    for k, name in enumerate(classes):
        out[f"p_{name}"] = proba[:, k]
    out["predicted"] = [classes[i] for i in proba.argmax(axis=1)]
    out["polarity"] = out["p_낙관"] - out["p_비관"]
    return out


def stratified_sample(frame: pd.DataFrame, per_class=PER_CLASS, seed: int = KIT_SEED):
    """Equal-size random sample per predicted class, then shuffled; ids L001.."""
    rng = np.random.default_rng(seed)
    parts = []
    for name, size in per_class.items():
        pool = frame.loc[frame.predicted.eq(name)].sort_values("title_id").reset_index(drop=True)
        if len(pool) < size:
            raise ValueError(f"{name} 예측 제목이 {len(pool)}개라 {size}개를 뽑을 수 없습니다.")
        chosen = np.sort(rng.choice(len(pool), size=size, replace=False))
        parts.append(pool.iloc[chosen].assign(stratum=name, stratum_population=len(pool)))
    sample = pd.concat(parts, ignore_index=True)
    sample = sample.iloc[rng.permutation(len(sample))].reset_index(drop=True)
    sample.insert(0, "id", [f"L{i:03d}" for i in range(1, len(sample) + 1)])
    return sample


def extend_sample(frame: pd.DataFrame, exclude_ids, per_class, seed: int, first_id: int):
    """§12.5 추가 2: ``stratified_sample`` 그대로를 기존 제목(``exclude_ids``)을 뺀 나머지에 적용.

    id는 ``first_id``부터 이어 붙이고(기존 L001–L200과 겹치지 않음), stratum_population은 기존 키와
    같은 전체 모집단 크기로 둡니다(합친 300건의 모집단 가중이 같은 비율을 쓰도록)."""
    population = frame.predicted.value_counts()
    sample = stratified_sample(frame.loc[~frame.title_id.isin(set(exclude_ids))], per_class, seed)
    sample["id"] = [f"L{i:03d}" for i in range(first_id, first_id + len(sample))]
    sample["stratum_population"] = sample.stratum.map(population).astype(int)
    return sample


def simple_random_sample(frame: pd.DataFrame, exclude_ids, n: int, seed: int, prefix: str = "R"):
    """§12.5 추가 4: 예측과 무관한 단순 무작위 n건(``exclude_ids`` 제외). 같은 난수열로 행 순서도 섞음."""
    rng = np.random.default_rng(seed)
    pool = frame.loc[~frame.title_id.isin(set(exclude_ids))].sort_values("title_id")
    pool = pool.reset_index(drop=True)
    if len(pool) < n:
        raise ValueError(f"제목이 {len(pool)}개라 {n}개를 뽑을 수 없습니다.")
    sample = pool.iloc[np.sort(rng.choice(len(pool), size=n, replace=False))]
    sample = sample.iloc[rng.permutation(n)].reset_index(drop=True)
    sample.insert(0, "id", [f"{prefix}{i:03d}" for i in range(1, n + 1)])
    return sample


def write_workbook(sample: pd.DataFrame, path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    font, bold = Font(name="맑은 고딕", size=12), Font(name="맑은 고딕", size=12, bold=True)
    book = Workbook()
    guide = book.active
    guide.title = "안내"
    guide.column_dimensions["A"].width = 110
    for i, line in enumerate(GUIDE, start=1):
        cell = guide.cell(row=i, column=1, value=line)
        cell.font = Font(name="맑은 고딕", size=14, bold=True) if i == 1 else font
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet = book.create_sheet("라벨링")
    sheet.append(XLSX_COLUMNS)
    for row in sample.itertuples(index=False):
        sheet.append([row.id, row.month, row.title, None, None, None])
    widths = {"A": 8, "B": 10, "C": 70, "D": 10, "E": 10, "F": 30}
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    fill = PatternFill("solid", fgColor="DDE6F0")
    for cell in sheet[1]:
        cell.font, cell.fill = bold, fill
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.font = font
            cell.alignment = Alignment(wrap_text=cell.column_letter in "CF", vertical="top")
    sheet.freeze_panes = "A2"
    last = len(sample) + 1
    validation = DataValidation(
        type="list", formula1='"' + ",".join(HUMAN_LABELS) + '"', allow_blank=True,
        showErrorMessage=True, errorTitle="허용되지 않는 값", error="상승, 하락, 중립 중 하나를 고르세요.",
    )  # fmt: skip
    validation.add(f"D2:E{last}")
    sheet.add_data_validation(validation)
    book.active = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def _clean(value) -> str | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    return text or None


def read_labels(path: Path) -> pd.DataFrame:
    """Labels from the workbook (sheet 라벨링) or the CSV sheet, as id/label_1/label_2/…"""
    path = Path(path)
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook

        sheet = load_workbook(path, read_only=True, data_only=True)["라벨링"]
        rows = list(sheet.iter_rows(values_only=True))
        header = [_clean(v) for v in rows[0]]
        frame = pd.DataFrame([list(r) for r in rows[1:] if any(v is not None for v in r)])
        frame.columns = header[: frame.shape[1]]
        frame = frame.rename(columns=XLSX_RENAME)
    else:
        frame = pd.read_csv(path, dtype=str, encoding="utf-8-sig").rename(columns=CSV_RENAME)
    for column in ("id", "label_1", "label_2", "adjudicated"):
        values = frame[column] if column in frame else [None] * len(frame)
        frame[column] = pd.Series([_clean(v) for v in values], index=frame.index, dtype=object)
    if frame.id.isna().any() or frame.id.duplicated().any():
        raise ValueError("라벨 시트의 id가 비었거나 중복되었습니다.")
    return frame[["id", "label_1", "label_2", "adjudicated"]]


# ---------------------------------------------------------------------------- labeler kind

LABELER_SHEET = "라벨러"
AI_MODEL_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789.-_")
AI_PART_COLUMNS = ["id", "label", "memo"]


def parse_labeler(value: str) -> str:
    """``human`` or ``ai:<model>`` (lower-case model id). Every score output records it."""
    value = (value or "").strip()
    if value == "human":
        return value
    model = value.removeprefix("ai:")
    if value.startswith("ai:") and model and set(model) <= AI_MODEL_CHARS:
        return value
    raise ValueError(f"--labeler는 human 또는 ai:<모델 id>여야 합니다: {value!r}")


def labeler_basis(labeler: str) -> str:
    """Korean basis wording: '사람 기준' only for human labels."""
    labeler = parse_labeler(labeler)
    return "사람 기준" if labeler == "human" else f"AI({labeler.removeprefix('ai:')}) 기준"


def labeler_fields(labeler: str) -> dict:
    labeler = parse_labeler(labeler)
    ai = labeler != "human"
    return {
        "labeler": labeler,
        "labeler_kind": "ai" if ai else "human",
        "basis": labeler_basis(labeler),
        "metric_wording": f"{labeler_basis(labeler)} 일치도" if ai else "사람 기준 정확도",
        "human_validation": not ai,
    }


def labeler_slug(labeler: str) -> str:
    return parse_labeler(labeler).replace(":", "-")


def sheet_labeler(path: Path) -> str:
    """Labeler recorded in a label file: the workbook's 라벨러 sheet (A1), else ``human``."""
    path = Path(path)
    if path.suffix.lower() != ".xlsx":
        return "human"
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    if LABELER_SHEET not in book.sheetnames:
        return "human"
    return parse_labeler(str(book[LABELER_SHEET]["A1"].value or ""))


def check_sheet_labeler(path: Path, labeler: str) -> None:
    found = sheet_labeler(path)
    if found != parse_labeler(labeler):
        raise ValueError(
            f"{Path(path).name}의 라벨러는 {found}인데 --labeler {labeler}로 채점하려 했습니다."
        )


def read_ai_parts(paths, ids, allowed=HUMAN_LABELS) -> pd.DataFrame:
    """AI part files (id,label,memo) → one frame. Refuses missing/extra/duplicate ids or values."""
    frames = []
    for path in paths:
        frame = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
        frame.columns = [c.strip() for c in frame.columns]
        if list(frame.columns[:2]) != AI_PART_COLUMNS[:2] or "memo" not in frame:
            raise ValueError(f"{Path(path).name}: 열이 {AI_PART_COLUMNS}가 아닙니다.")
        frame = frame.map(lambda v: v.strip() if isinstance(v, str) else v)
        frames.append(frame[AI_PART_COLUMNS].assign(part=Path(path).name))
    merged = pd.concat(frames, ignore_index=True)
    problems = []
    duplicated = sorted(set(merged.id[merged.id.duplicated()]))
    if duplicated:
        problems.append(f"중복 id {len(duplicated)}개")
    missing, extra = sorted(set(ids) - set(merged.id)), sorted(set(merged.id) - set(ids))
    if missing:
        problems.append(f"빠진 id {len(missing)}개")
    if extra:
        problems.append(f"키에 없는 id {len(extra)}개")
    bad = merged.loc[~merged.label.isin(allowed)]
    if len(bad):
        problems.append(f"허용되지 않는 라벨 {len(bad)}개({sorted(set(bad.label))})")
    if problems:
        raise ValueError("AI 라벨 파일 오류: " + "; ".join(problems))
    return merged.drop(columns="part").reset_index(drop=True)


def write_ai_workbook(original: Path, labels: pd.DataFrame, dest: Path, labeler: str,
                      label_columns: dict, memo_column: str) -> None:  # fmt: skip
    """Copy of a blank kit workbook with AI labels filled, marked by a 라벨러 sheet.

    ``label_columns`` maps the workbook header to the ``labels`` column. Never writes to the
    original or to a name without ``AI라벨``; refuses a source that already has labels."""
    from openpyxl import load_workbook

    labeler = parse_labeler(labeler)
    if labeler == "human":
        raise ValueError("AI 라벨 사본에는 ai:<모델> 라벨러가 필요합니다.")
    original, dest = Path(original), Path(dest)
    if dest.resolve() == original.resolve() or "AI라벨" not in dest.name:
        raise ValueError(f"AI 라벨은 원본이 아닌 'AI라벨' 사본에만 씁니다: {dest.name}")
    book = load_workbook(original)
    sheet = book["라벨링"]
    header = [c.value for c in sheet[1]]
    columns = {name: header.index(name) + 1 for name in [*label_columns, memo_column]}
    by_id = labels.set_index("id")
    filled = set()
    for row in range(2, sheet.max_row + 1):
        item = sheet.cell(row=row, column=1).value
        if item is None:
            continue
        for name in [*label_columns, memo_column]:
            if sheet.cell(row=row, column=columns[name]).value not in (None, ""):
                raise ValueError(
                    f"{original.name}에 이미 라벨이 있습니다. 빈 원본에서만 사본을 만듭니다."
                )
        if item not in by_id.index:
            raise ValueError(f"{original.name}의 id가 AI 라벨에 없습니다.")
        for name, source in label_columns.items():
            value = by_id.at[item, source]
            sheet.cell(row=row, column=columns[name]).value = value or None
        memo = by_id.at[item, "memo"] if "memo" in by_id else ""
        sheet.cell(row=row, column=columns[memo_column]).value = memo or None
        filled.add(item)
    if filled != set(by_id.index):
        raise ValueError("워크북 id와 AI 라벨 id가 다릅니다.")
    marker = book.create_sheet(LABELER_SHEET, 0)
    marker["A1"] = labeler
    marker["A2"] = (
        f"이 파일의 라벨은 사람이 아니라 AI({labeler.removeprefix('ai:')})가 붙였습니다. "
        "채점 결과는 AI 기준 일치도이며 사람 기준 정확도가 아닙니다."
    )
    marker.column_dimensions["A"].width = 110
    dest.parent.mkdir(parents=True, exist_ok=True)
    book.save(dest)


def _strata(key: pd.DataFrame):
    strata = key.stratum.to_numpy()
    population = key.drop_duplicates("stratum").set_index("stratum").stratum_population
    share = (population / population.sum()).to_dict()
    names = sorted(set(strata))
    return names, [np.flatnonzero(strata == s) for s in names], share


def _weighted(correct: np.ndarray, names, groups, share) -> float:
    return float(sum(share[s] * correct[g].mean() for s, g in zip(names, groups, strict=True)))


def bootstrap_scores(truth: pd.Series, predicted: pd.Series, key: pd.DataFrame, *,
                     seed: int = v2.SEED, repetitions: int = 2000) -> dict:  # fmt: skip
    """Percentile 95% CIs, resampling items within each sampling stratum (seed 42)."""
    from sklearn.metrics import cohen_kappa_score, f1_score

    from housing_workbench.direction_classifier import CLASSES

    truth, predicted = np.asarray(truth, dtype=object), np.asarray(predicted, dtype=object)
    names, groups, share = _strata(key)
    rng = np.random.default_rng(seed)
    draws = {"accuracy": [], "accuracy_population_weighted": [], "cohen_kappa": [], "macro_f1": []}
    for _ in range(repetitions):
        picks = [rng.choice(g, size=len(g), replace=True) for g in groups]
        idx = np.concatenate(picks)
        t, p = truth[idx], predicted[idx]
        draws["accuracy"].append((t == p).mean())
        draws["accuracy_population_weighted"].append(
            _weighted(truth == predicted, names, picks, share)
        )
        draws["cohen_kappa"].append(cohen_kappa_score(t, p, labels=CLASSES))
        draws["macro_f1"].append(f1_score(t, p, labels=CLASSES, average="macro", zero_division=0))
    out = {
        k: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]
        for k, v in draws.items()
    }
    out.update(
        method="층 안 복원 재추출 부트스트랩, 백분위 95% CI", seed=seed, repetitions=repetitions
    )
    return out


def compare_models(truth: pd.Series, first: pd.Series, second: pd.Series, key: pd.DataFrame,
                   names=("T", "D"), *, seed: int = v2.SEED, repetitions: int = 2000) -> dict:  # fmt: skip
    """Paired comparison of two classifiers on the same items: agreement, exact McNemar on
    correctness, and a stratified bootstrap CI of the accuracy differences (second − first)."""
    from sklearn.metrics import cohen_kappa_score

    from housing_workbench.direction_classifier import CLASSES

    truth, a, b = (np.asarray(x, dtype=object) for x in (truth, first, second))
    ca, cb = truth == a, truth == b
    only_a, only_b = int((ca & ~cb).sum()), int((~ca & cb).sum())
    discordant = only_a + only_b
    p_value = float(stats.binomtest(only_a, discordant, 0.5).pvalue) if discordant else 1.0
    names_sorted, groups, share = _strata(key)

    def weighted(correct, idx_groups):
        return _weighted(correct, names_sorted, idx_groups, share)

    rng = np.random.default_rng(seed)
    diff, wdiff = [], []
    for _ in range(repetitions):
        picks = [rng.choice(g, size=len(g), replace=True) for g in groups]
        idx = np.concatenate(picks)
        diff.append(cb[idx].mean() - ca[idx].mean())
        wdiff.append(weighted(cb, picks) - weighted(ca, picks))
    first_name, second_name = names
    return {
        "prediction_agreement": float((a == b).mean()),
        "prediction_kappa": float(cohen_kappa_score(a, b, labels=CLASSES)),
        "both_correct": int((ca & cb).sum()),
        "both_wrong": int((~ca & ~cb).sum()),
        f"only_{first_name}_correct": only_a,
        f"only_{second_name}_correct": only_b,
        "mcnemar_exact_p": p_value,
        f"accuracy_diff_{second_name}_minus_{first_name}": float(cb.mean() - ca.mean()),
        "accuracy_diff_ci_95": [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))],
        f"weighted_accuracy_diff_{second_name}_minus_{first_name}":
            float(weighted(cb, groups) - weighted(ca, groups)),
        "weighted_accuracy_diff_ci_95": [float(np.percentile(wdiff, 2.5)), float(np.percentile(wdiff, 97.5))],
        "bootstrap": {"method": "층 안 복원 재추출", "seed": seed, "repetitions": repetitions},
    }  # fmt: skip


def _agreement(truth: pd.Series, predicted: pd.Series, key: pd.DataFrame) -> dict:
    from housing_workbench.direction_classifier import CLASSES, metrics

    block = metrics(truth.to_numpy(), predicted.to_numpy())
    correct = truth.to_numpy() == predicted.to_numpy()
    strata = {}
    total = key.drop_duplicates("stratum").stratum_population.sum()
    weighted = 0.0
    for name in CLASSES:
        mask = (key.stratum == name).to_numpy()
        share = float(key.loc[mask, "stratum_population"].iloc[0] / total) if mask.any() else 0.0
        accuracy = float(correct[mask].mean()) if mask.any() else None
        strata[name] = {"n": int(mask.sum()), "population_share": share, "accuracy": accuracy}
        weighted += share * (accuracy or 0.0)
    block["accuracy_population_weighted"] = float(weighted)
    block["by_predicted_class"] = strata
    return block


def score_labels(labels: pd.DataFrame, key: pd.DataFrame, *, bootstrap: bool = False) -> dict:
    from sklearn.metrics import cohen_kappa_score

    merged = key.merge(labels, on="id", how="left", validate="one_to_one")
    n = len(merged)
    missing_1 = int(merged.label_1.isna().sum())
    if missing_1 == n:
        raise ValueError("라벨_1이 모두 비어 있습니다. 사람이 라벨을 붙인 뒤 실행하세요.")
    if missing_1:
        raise ValueError(f"라벨_1이 비어 있는 행이 {missing_1}개입니다. 모든 행을 채우세요.")
    filled_2 = int(merged.label_2.notna().sum())
    if 0 < filled_2 < n:
        raise ValueError(f"라벨_2가 {filled_2}/{n}행만 채워졌습니다. 모두 채우거나 모두 비우세요.")
    for column in ("label_1", "label_2", "adjudicated"):
        bad = merged[column].dropna().loc[lambda s: ~s.isin(HUMAN_LABELS)]
        if len(bad):
            raise ValueError(f"{column}에 허용되지 않는 값이 있습니다: {sorted(set(bad))}")
    predicted = merged.predicted
    out = {
        "n": n,
        "annotators": 2 if filled_2 else 1,
        "label_counts_1": merged.label_1.value_counts().to_dict(),
        "vs_label_1": _agreement(merged.label_1.map(TO_CLASSIFIER), predicted, merged),
        "inter_annotator": None,
        "vs_adjudicated": None,
    }
    if bootstrap:
        out["vs_label_1"]["bootstrap_ci_95"] = bootstrap_scores(
            merged.label_1.map(TO_CLASSIFIER), predicted, merged
        )
    if not filled_2:
        out["inter_annotator_status"] = "라벨_2 없음: 사람 간 κ를 계산할 수 없음"
        return out
    agree = merged.label_1 == merged.label_2
    out["label_counts_2"] = merged.label_2.value_counts().to_dict()
    out["vs_label_2"] = _agreement(merged.label_2.map(TO_CLASSIFIER), predicted, merged)
    out["inter_annotator"] = {
        "cohen_kappa": float(cohen_kappa_score(merged.label_1, merged.label_2, labels=list(HUMAN_LABELS))),
        "percent_agreement": float(agree.mean()),
        "disagreements": int((~agree).sum()),
    }  # fmt: skip
    final = merged.label_1.where(agree, merged.adjudicated)
    covered = final.notna()
    out["adjudication"] = {
        "rule": "두 사람이 같으면 그 값, 다르면 조정(adjudicated) 칸",
        "covered": int(covered.sum()),
        "complete": bool(covered.all()),
    }
    rows = merged.loc[covered]
    out["vs_adjudicated"] = _agreement(final[covered].map(TO_CLASSIFIER), rows.predicted, rows)
    return out


# ---------------------------------------------------------------------------- stages


def _stage_label_kit(args) -> None:
    import joblib

    from housing_workbench.direction_classifier import earliest_titles
    from housing_workbench.news_sentiment import load_articles

    if KIT.exists() and any(KIT.iterdir()):
        raise ValueError(f"{KIT}가 이미 있습니다. 라벨을 지우지 않도록 덮어쓰지 않습니다.")
    files = [Path(p) for p in args.files_list.read_text().split()]
    titles = earliest_titles(load_articles(files))
    holdout = titles.loc[titles.month.between(*HOLDOUT)].reset_index(drop=True)
    scored = classify_titles(holdout, joblib.load(CLASSIFIER))
    sample = stratified_sample(scored)
    stored = pd.read_csv(v2.TITLE_SCORES, dtype={"title_id": str}).set_index("title_id").polarity
    if not np.allclose(sample.polarity, sample.title_id.map(stored), atol=1e-9):
        raise ValueError("다시 매긴 점수가 저장된 제목 점수와 다릅니다.")
    KIT.mkdir(parents=True, exist_ok=True)
    write_workbook(sample, WORKBOOK)
    sheet = sample[["id", "month", "title"]].assign(
        annotator_1="", annotator_2="", adjudicated="", memo=""
    )
    sheet.to_csv(SHEET_CSV, index=False, encoding="utf-8-sig")
    key_columns = ["id", "title_id", "month", "stratum", "stratum_population", "predicted",
                   "p_낙관", "p_중립", "p_비관", "polarity"]  # fmt: skip
    sample[key_columns].to_csv(KEY, index=False, encoding="utf-8-sig")
    population = scored.predicted.value_counts().to_dict()
    summary = {
        "created_at": v2._now(),
        "protocol": f"{PROTOCOL}.5",
        "holdout_months": list(HOLDOUT),
        "holdout_unique_titles": int(len(scored)),
        "population_by_predicted_class": population,
        "sample_by_predicted_class": PER_CLASS,
        "seed": KIT_SEED,
        "classifier_sha256": _sha(CLASSIFIER),
        "files": {p.name: _sha(p) for p in (WORKBOOK, SHEET_CSV, KEY)},
        "llm_used": False,
        "labels_filled": False,
    }
    v2._write_json(KIT_SUMMARY, summary)
    if args.copy_to:
        shutil.copyfile(WORKBOOK, args.copy_to)
    print(f"kit: {len(sample)} titles, population {population}")


def _kit_population(files_list: Path) -> pd.DataFrame:
    """키트 모집단(보류 기간 고유 제목)과 분류기 예측. 기존 추출(seed 42)이 키와 똑같이 나와야 합니다."""
    import joblib

    from housing_workbench.direction_classifier import earliest_titles
    from housing_workbench.news_sentiment import load_articles

    old_key = pd.read_csv(KEY, dtype={"title_id": str}, encoding="utf-8-sig")
    files = [Path(p) for p in files_list.read_text().split()]
    titles = earliest_titles(load_articles(files))
    holdout = titles.loc[titles.month.between(*HOLDOUT)].reset_index(drop=True)
    scored = classify_titles(holdout, joblib.load(CLASSIFIER))
    again = stratified_sample(scored, PER_CLASS, KIT_SEED)
    same = again[["id", "title_id", "stratum", "stratum_population"]].reset_index(drop=True)
    if not same.equals(old_key[["id", "title_id", "stratum", "stratum_population"]]):
        raise ValueError(
            "기존 키트 추출이 재현되지 않습니다. 같은 기사 묶음(--files-list)인지 확인하세요."
        )
    return scored


def _stage_label_kit_random(args) -> None:
    if RANDOM_DIR.exists() and any(RANDOM_DIR.iterdir()):
        raise ValueError(f"{RANDOM_DIR}가 이미 있습니다. 덮어쓰지 않습니다.")
    labelled = pd.concat(
        [
            pd.read_csv(p, dtype=str, encoding="utf-8-sig")
            for p in (KEY, EXT_DIR / "key_private.csv")
        ]
    ).title_id
    scored = _kit_population(args.files_list)
    sample = simple_random_sample(scored, labelled, RANDOM_N, RANDOM_SEED)
    RANDOM_DIR.mkdir(parents=True, exist_ok=True)
    write_workbook(sample, RANDOM_DIR / "뉴스제목-라벨링-무작위300.xlsx")
    sample[["id", "month", "title"]].assign(
        annotator_1="", annotator_2="", adjudicated="", memo=""
    ).to_csv(RANDOM_DIR / "sheet.csv", index=False, encoding="utf-8-sig")
    key_columns = ["id", "title_id", "month", "predicted", "p_낙관", "p_중립", "p_비관", "polarity"]
    sample[key_columns].to_csv(RANDOM_DIR / "key_private.csv", index=False, encoding="utf-8-sig")
    # 같은 LLM·지시문으로 라벨을 받을 제목 id 목록(llm_tone submit --only-ids)
    (RANDOM_DIR / "llm_title_ids.txt").write_text("\n".join(sample.title_id) + "\n")
    files_out = [
        "뉴스제목-라벨링-무작위300.xlsx",
        "sheet.csv",
        "key_private.csv",
        "llm_title_ids.txt",
    ]
    summary = {
        "created_at": v2._now(),
        "protocol": f"{PROTOCOL}.5 추가 4",
        "holdout_months": list(HOLDOUT),
        "holdout_unique_titles": int(len(scored)),
        "excluded_already_labelled": int(labelled.nunique()),
        "sample": RANDOM_N,
        "design": "단순 무작위(예측과 무관), 행 순서도 같은 seed로 섞음",
        "seed": RANDOM_SEED,
        "existing_kit_reproduced": True,
        "classifier_sha256": _sha(CLASSIFIER),
        "files": {name: _sha(RANDOM_DIR / name) for name in files_out},
        "llm_used": False,
        "labels_filled": False,
    }
    v2._write_json(RANDOM_DIR / "kit_summary.json", summary)
    print(f"random: {len(sample)} titles, predicted {sample.predicted.value_counts().to_dict()}")


def _stage_label_kit_ext(args) -> None:
    if EXT_DIR.exists() and any(EXT_DIR.iterdir()):
        raise ValueError(f"{EXT_DIR}가 이미 있습니다. 덮어쓰지 않습니다.")
    old_key = pd.read_csv(KEY, dtype={"title_id": str}, encoding="utf-8-sig")
    scored = _kit_population(args.files_list)
    sample = extend_sample(scored, old_key.title_id, EXT_PER_CLASS, EXT_SEED, EXT_FIRST_ID)
    EXT_DIR.mkdir(parents=True, exist_ok=True)
    write_workbook(sample, EXT_DIR / "뉴스제목-라벨링-추가100.xlsx")
    sheet = sample[["id", "month", "title"]].assign(
        annotator_1="", annotator_2="", adjudicated="", memo=""
    )
    sheet.to_csv(EXT_DIR / "sheet.csv", index=False, encoding="utf-8-sig")
    key_columns = ["id", "title_id", "month", "stratum", "stratum_population", "predicted",
                   "p_낙관", "p_중립", "p_비관", "polarity"]  # fmt: skip
    sample[key_columns].to_csv(EXT_DIR / "key_private.csv", index=False, encoding="utf-8-sig")
    files_out = ["뉴스제목-라벨링-추가100.xlsx", "sheet.csv", "key_private.csv"]
    summary = {
        "created_at": v2._now(),
        "protocol": f"{PROTOCOL}.5 추가 2",
        "holdout_months": list(HOLDOUT),
        "holdout_unique_titles": int(len(scored)),
        "population_by_predicted_class": scored.predicted.value_counts().to_dict(),
        "excluded_existing_kit": int(len(old_key)),
        "sample_by_predicted_class": EXT_PER_CLASS,
        "seed": EXT_SEED,
        "existing_kit_reproduced": True,
        "classifier_sha256": _sha(CLASSIFIER),
        "files": {name: _sha(EXT_DIR / name) for name in files_out},
        "llm_used": False,
        "labels_filled": False,
    }
    v2._write_json(EXT_DIR / "kit_summary.json", summary)
    print(f"ext: {len(sample)} titles, by stratum {sample.stratum.value_counts().to_dict()}")


def read_keys(paths) -> pd.DataFrame:
    """키 파일 하나 이상을 이어 붙입니다(§12.5 추가 2의 300건). 같은 층은 같은 모집단 크기여야 합니다."""
    key = pd.concat(
        [pd.read_csv(p, dtype=str, encoding="utf-8-sig") for p in paths], ignore_index=True
    ).astype({"stratum_population": int})
    if key.id.duplicated().any() or key.title_id.duplicated().any():
        raise ValueError("키 파일들 사이에 id 또는 제목이 겹칩니다.")
    if key.groupby("stratum").stratum_population.nunique().gt(1).any():
        raise ValueError("같은 층의 모집단 크기가 키 파일마다 다릅니다.")
    return key


def label_scores_path(base: Path, labeler: str) -> Path:
    """Human scores keep the original file name; AI scores get a labeler-suffixed name."""
    labeler = parse_labeler(labeler)
    return (
        base if labeler == "human" else base.with_name(f"{base.stem}_{labeler_slug(labeler)}.json")
    )


def _stage_label_score(args) -> None:
    labeler = parse_labeler(args.labeler)
    sheets, sheets2 = list(args.sheet), list(args.sheet2 or [])
    for sheet in sheets + sheets2:
        check_sheet_labeler(sheet, labeler)
    # 여러 파일이면 이어 붙입니다(§12.5 추가 2: 200건 + 100건). 채점 정의는 그대로입니다.
    key = read_keys(args.key)
    labels = pd.concat([read_labels(p) for p in sheets], ignore_index=True)
    if labels.id.duplicated().any():
        raise ValueError("라벨 파일들 사이에 id가 겹칩니다.")
    if sheets2:
        second = pd.concat([read_labels(p)[["id", "label_2"]] for p in sheets2], ignore_index=True)
        labels = labels.drop(columns="label_2").merge(second, on="id", how="left", validate="1:1")
    result = {**labeler_fields(labeler), **score_labels(labels, key)}
    result.update(created_at=v2._now(), protocol=f"{PROTOCOL}.5", llm_used=labeler != "human")
    result["sheets"] = {str(p): _sha(p) for p in sheets + sheets2}
    result["keys"] = {str(p): _sha(p) for p in args.key}
    v2._write_json(args.out or label_scores_path(LABEL_SCORES, labeler), result)
    print(json.dumps({k: result[k] for k in ("n", "annotators")}, ensure_ascii=False),
          result["vs_label_1"]["accuracy"], (result["inter_annotator"] or {}).get("cohen_kappa"))  # fmt: skip


def _stage_items(args) -> None:
    tables = rp.load_tables()
    predictions = item_predictions(tables)
    reproduction = check_reproduction(predictions)
    predictions.to_csv(ITEMS_PREDICTIONS, index=False)
    result = analyze_items(predictions)
    payload = {
        "created_at": v2._now(),
        "protocol": f"{PROTOCOL}.1",
        "label": LABEL,
        "horizon": H,
        "items": ITEM_NAMES,
        "groups": item_groups(),
        "windows_spec": {
            "main": "원점 2020-01~, §8 표, 좁은 α 격자 logspace(-3,3,13)",
            "aux": f"원점 {rp.C2_START}~{rp.C2_END}, §9 C2 표, 넓힌 α 격자 logspace(-3,6,19)",
        },
        "reproduction": reproduction,
        **result,
    }
    v2._write_json(ITEMS_RESULTS, payload)
    for window, block in result["windows"].items():
        for name, row in block["tests"].items():
            print(window, name, round(row["diff_b_minus_a"], 4), row["ci_95"],
                  row["dm_one_sided_p"], row["holm_p"])  # fmt: skip


def _frames() -> dict[str, pd.DataFrame]:
    keys = classic.load_keys()
    return {window: window_frame(window, keys) for window in WINDOWS}


def _stage_direction(args) -> None:
    kb = pd.read_csv(v2.KB_MONTHLY, dtype={"gu_code": str})
    result = analyze_direction(_frames(), kb)
    payload = {
        "created_at": v2._now(),
        "protocol": f"{PROTOCOL}.2",
        "label": LABEL,
        "horizon": H,
        "hit_rule": "예측·실제가 모두 > 0이거나 모두 ≤ 0이면 적중",
        "turning_rule": "25개 구 평균 월 로그 변화율의 2×6 중심 이동평균 부호가 바뀐 달 τ; "
        "목표 끝 달(원점+3)이 τ±3개월 안이면 전환점 구간",
        "test": "월별 0-1 손실 차의 DM-HLN 단측(구간 검정은 z_t = w_t·d_t), McNemar는 참고",
        **result,
    }
    v2._write_json(DIRECTION_RESULTS, payload)
    print("turning points", result["turning_points"])
    for window, block in result["windows"].items():
        for name, row in block["tests"].items():
            print(window, name, row["months_in_scope"], row["hit_rate_b"], row["hit_rate_a"],
                  row["diff_loss_b_minus_a"], row["ci_95"], row["dm_one_sided_p"], row["holm_p"])  # fmt: skip


def _stage_combine(args) -> None:
    result = analyze_combine(_frames())
    payload = {
        "created_at": v2._now(),
        "protocol": f"{PROTOCOL}.3",
        "label": LABEL,
        "combinations": {k: list(v) for k, v in COMBOS.items()},
        "weights": "같은 비중(추정하지 않음)",
        "windows": result,
    }
    v2._write_json(COMBINE_RESULTS, payload)
    for window, block in result.items():
        for name, row in block["tests"].items():
            print(window, name, round(row["diff_b_minus_a"], 4), row["ci_95"],
                  row["dm_one_sided_p"], row.get("holm_p"))  # fmt: skip


def _stage_forecast(args) -> None:
    kb = v2._read(v2.KB_MONTHLY)
    weekly = pd.read_csv(v2.KB_WEEKLY, dtype={"gu_code": str})
    panel, news, history = v2._read(v2.PANEL), v2._read(v2.NEWS_INDEX), v2._read(v2.PANEL_HISTORY)
    table, info = prospective_table(kb, weekly, panel, news, history)
    checked = check_table(table, v2._read(OUT / "model_table.csv"), info["carried_months"])
    origin = info["origin"]
    csv_path, meta_path = prospective_paths(origin)
    if csv_path.exists():
        raise ValueError(f"{csv_path}가 이미 있습니다. 전향 예측은 다시 만들지 않습니다.")
    series = classic.monthly_series(kb, v2.SAMPLE_START)
    forecasts, fits, orders = prospective_forecasts(table, series, origin)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    forecasts.to_csv(csv_path, index=False)
    seoul = forecasts.groupby(["horizon", "model"]).forecast_pct.mean().round(6)
    meta = {
        "created_at": v2._now(),
        "protocol": f"{PROTOCOL}.4",
        "label": LABEL,
        "origin_month": origin,
        "targets": {f"h{h}": str(pd.Period(origin, "M") + h) for h in (1, 3)},
        "prospective_rule": "KB 월간 지수는 조사 기준 주 뒤 그 달 말쯤 공표되므로, 2026-12-03 "
        "기준 2026-12·2027-02 지수는 미공표 → 두 목표 모두 전향적",
        "kb_refresh": "kb_data.py는 로컬 엑셀만 해석하고 내려받기 기능이 없어 갱신하지 않음",
        "kb_sources_sha256": {p.name: _sha(p) for p in sorted(Path("data/raw/kb").glob("*.xlsx"))},
        "assumptions": [
            f"기준금리 {', '.join(info['carried_months'])} 값은 패널 마지막 달"
            f"({info['panel_last_month']}) 값 {info['base_rate_carried']}를 이어 씀"
            "(금통위 결정 미반영)",
            "거래 건수 변화는 §5 규칙(1개월 지연)대로 원점 전달까지의 국토부 건수로 계산",
        ]
        if info["carried_months"]
        else [],
        "post_survey_weeks": info["post_survey_weeks"],
        "rebuilt_rows_checked_against_model_table": checked,
        "ridge_fits": fits,
        "alpha_grid": "logspace(-3,3,13)",
        "arima_orders": orders,
        "models": list(PROSPECTIVE_MODELS),
        "seoul_mean_forecast_pct": {
            f"h{h}": {m: float(v) for (hh, m), v in seoul.items() if hh == h} for h in (1, 3)
        },
        "units": "구별 100·log(I_{t+h}/I_t) 예측(%), KB 지수 수준은 없음",
        "csv": csv_path.name,
        "csv_sha256": _sha(csv_path),
    }
    meta_path.write_text(json.dumps(v2._json_safe(meta), ensure_ascii=False, indent=2) + "\n")
    print(f"forecast origin {origin}: {len(forecasts)} rows → {csv_path}")
    print(json.dumps(meta["seoul_mean_forecast_pct"], ensure_ascii=False))


def _stage_score(args) -> None:
    meta = json.loads(args.meta.read_text())
    csv_path = args.meta.parent / meta["csv"]
    if _sha(csv_path) != meta["csv_sha256"]:
        raise ValueError("전향 예측 파일의 sha256이 기록과 다릅니다. 예측을 바꾸면 안 됩니다.")
    forecasts = pd.read_csv(csv_path, dtype={"gu_code": str, "origin_month": str})
    kb = pd.read_csv(args.kb, dtype={"gu_code": str})
    result = score_prospective(forecasts, kb)
    result.update(
        created_at=v2._now(), protocol=f"{PROTOCOL}.4", forecast_sha256=meta["csv_sha256"],
        kb_monthly_sha256=_sha(args.kb), note="25개 구 한 달 표본이라 검정 없이 기술 통계만",
    )  # fmt: skip
    v2._write_json(PROSPECTIVE_SCORES, result)
    print(json.dumps(result["scored"], ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_more")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("label-kit")
    p.add_argument("--files-list", type=Path, required=True)
    p.add_argument("--copy-to", type=Path)
    p = sub.add_parser("label-kit-ext")
    p.add_argument("--files-list", type=Path, required=True)
    p = sub.add_parser("label-kit-random")
    p.add_argument("--files-list", type=Path, required=True)
    p = sub.add_parser("label-score")
    p.add_argument("--sheet", type=Path, nargs="+", default=[WORKBOOK])
    p.add_argument("--sheet2", type=Path, nargs="+")
    p.add_argument(
        "--key", type=Path, nargs="+", default=[KEY], help="키 파일(여러 개면 이어 붙임)"
    )
    p.add_argument("--out", type=Path, help="결과 JSON 경로(기본: 기존 사람 채점 파일)")
    p.add_argument("--labeler", required=True, help="human 또는 ai:<모델 id> (출력에 기록)")
    for name in ("items", "direction", "combine", "forecast"):
        sub.add_parser(name)
    p = sub.add_parser("score")
    p.add_argument("--meta", type=Path, default=prospective_paths("2026-11")[1])
    p.add_argument("--kb", type=Path, default=v2.KB_MONTHLY)
    args = parser.parse_args(argv)
    stages = {
        "label-kit": _stage_label_kit,
        "label-kit-ext": _stage_label_kit_ext,
        "label-kit-random": _stage_label_kit_random,
        "label-score": _stage_label_score,
        "items": _stage_items,
        "direction": _stage_direction,
        "combine": _stage_combine,
        "forecast": _stage_forecast,
        "score": _stage_score,
    }
    try:
        stages[args.command](args)
    except (ValueError, FileNotFoundError, ImportError, KeyError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
