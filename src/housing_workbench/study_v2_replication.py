"""Study v2 §9 replication, Seoul only (docs/study-v2-protocol.md §9, fixed before results).

    python -m housing_workbench.study_v2_replication real              # fits + tests
    python -m housing_workbench.study_v2_replication placebo --jobs 8  # §9.2, 200 draws
    python -m housing_workbench.study_v2_replication analyze           # results json

Scope (2026-11-30 team decision): Seoul only. C1 (non-Seoul 시도) and C3 (regional news)
are not run; the confirmatory family is C2 alone (Seoul, origins 2016-01..2019-12, h=3,
S+ − F+, one-sided DM-HLN, α = 5%).

§9.2 strong placebo: for each added variable, an AR(1) is fitted (OLS: intercept,
coefficient, innovation variance) to the real series at its aggregation level (KB 권역
for the survey, gu for gu news, Seoul for the Seoul news tone) over the comparison's
modelling rows; a simulated series with the same AR(1) and variance replaces it in the
same slot, the larger model is refit, and the paired difference against the real smaller
model is recorded. Seeds 1..200; p = (1 + #draws with improvement >= real) / 201.

§9.4: every §9 run uses the widened ridge grid logspace(-3, 6, 19). The v2 primary Q1/Q2
(h=1) and the §8 h=3 comparisons are recomputed with that grid as a secondary report
(new files; the v2 primary outputs are not touched).

No LLM, no external API. KB values stay in git-ignored data/processed.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from housing_workbench import study_v2 as v2
from housing_workbench import study_v2_robustness as rb

PROTOCOL = "docs/study-v2-protocol.md §9"
SCOPE = "서울만 (2026-11-30 팀 결정: C1 지역 재현·C3 지역 뉴스는 실행하지 않음)"
ALPHAS_WIDE = np.logspace(-3, 6, 19)
GRIDS = {"original": v2.ALPHAS, "wide": ALPHAS_WIDE}
PLACEBO_SEEDS = tuple(range(1, 201))
BLOCK_SEED = v2.SEED
C2_TRAIN_START, C2_START, C2_END = "2014-01", "2016-01", "2019-12"

# Aggregation level of each added variable (the series the AR(1) is fitted to).
SERIES_KEY = {
    "buyer_superiority": "kb_zone",
    "price_outlook": "kb_zone",
    "trade_activity": "kb_zone",
    "news_tone": "gu_code",
    "news_count_log": "gu_code",
    "seoul_tone": None,
}

# name -> table, larger group B, smaller group A, horizon, origin window, grids, role
COMPARISONS = {
    "C2": {
        "table": "c2", "b": "S+", "a": "F+", "horizon": 3,
        "start": C2_START, "end": C2_END, "grids": ("wide",), "role": "confirmatory",
    },
    "Q1": {
        "table": "q", "b": "S", "a": "F", "horizon": 1,
        "start": v2.TEST_START, "end": None, "grids": ("original", "wide"), "role": "v2 primary",
    },
    "Q2": {
        "table": "q", "b": "N", "a": "F", "horizon": 1,
        "start": v2.TEST_START, "end": None, "grids": ("original", "wide"), "role": "v2 primary",
    },
    "R8_S+": {
        "table": "r8", "b": "S+", "a": "F+", "horizon": 3,
        "start": v2.TEST_START, "end": None, "grids": ("original", "wide"), "role": "§8 h=3",
    },
    "R8_N+": {
        "table": "r8", "b": "N+", "a": "F+", "horizon": 3,
        "start": v2.TEST_START, "end": None, "grids": ("original", "wide"), "role": "§8 h=3",
    },
}  # fmt: skip
FEATURES = {
    "q": {"F": v2.GROUPS["F"], "S": v2.GROUPS["S"], "N": v2.GROUPS["N"]},
    "r8": {g: rb.GROUPS[g] for g in ("F+", "S+", "N+")},
    "c2": {g: rb.GROUPS[g] for g in ("F+", "S+")},
}
OUT = v2.OUT
DEVIATIONS = [
    "범위: 2026-11-30 팀 결정(서울 기준)으로 C1(서울 외 시도)과 C3(지역 뉴스)는 실행하지 "
    "않았습니다. 확증 가족은 C2 하나이므로 홀름 보정 p는 단측 p와 같습니다.",
    "C2의 F+는 §8과 같은 서울 정의입니다: G0(구 1·3·6·12개월 수익률 + 서울 1개월 수익률) + "
    "기준금리 12개월 변화 + 구 매매전세비 + 국토부 거래 건수 12개월 로그 변화(1개월 지연) + "
    "조사일 이후 월말까지의 KB 주간 구 지수 변화(월말 − 4일 공표 규칙). §9.1의 '거래 건수 "
    "제외'는 서울 외 자료가 없는 C1에만 해당합니다.",
    "C2 표본은 특성이 모두 있는 2014-01~2019-12 행이며 뉴스는 쓰지 않습니다. 원점 2016-01 "
    "학습은 목표가 확정된 2014-01~2015-10 행(구당 22개월)으로 시작합니다.",
    "강한 가짜 변수 검사의 AR(1)은 비교의 모델링 행(C2 2014-01~2019-12, Q1·Q2 2014-01 "
    "이후 전체, §8 h=3 비교는 §8 표본)에 있는 연속 월 쌍으로 절편 포함 OLS 적합했고, 혁신 "
    "분산은 잔차제곱합/(n−2)입니다. |φ|<1이면 정상분포에서 시작값을 뽑고, 변수·계열마다 "
    "독립 정규 충격으로 만듭니다(같은 seed의 rng를 변수·계열 순서대로 사용). 설문은 KB 권역 "
    "2계열(구에 같은 값), 구 뉴스 점수·기사 수는 구 25계열, 서울 뉴스 점수는 1계열입니다.",
    "강한 가짜 변수 검사에서 작은 모델(F, F+)은 추가 변수가 없어 실제 예측을 그대로 쓰고 "
    "큰 모델만 다시 학습했습니다(§5 섞기 검사와 같은 방식).",
    "v2 Q1·Q2(h=1)와 §8 h=3 비교의 강한 가짜 변수 검사는 저장된 결과와 같은 좁은 격자"
    "(logspace(-3,3,13))와 넓힌 격자 둘 다로 했습니다. 좁은 격자 재계산은 저장된 예측을 "
    "정확히 재현했습니다. C2는 넓힌 격자만 씁니다.",
    "단측 p는 HLN 보정 DM 통계량의 t(T−1) 아래쪽 꼬리입니다. §9.5 보조 가족은 이 실행에서 "
    "넓힌 α 재계산 4개(Q1, Q2, §8 S+·N+)에 단측 p로 BH-FDR 10%를 적용했습니다. 같은 §9.4의 "
    "딥러닝 분류기·넓힌 C 결과는 이 BH 가족에 넣지 않았습니다(별도 실행).",
    "h=1 재계산의 부트스트랩 블록은 v2 주 결과와 같이 1개월(블록 = h), h=3은 3개월입니다.",
]
LOGS = Path("tmp/logs")
REAL = OUT / "replication_predictions.csv"
PLACEBO = OUT / "replication_placebo.csv"
AR1 = OUT / "replication_ar1_private.json"
RESULTS = OUT / "replication_results.json"


def added(spec: dict) -> list[str]:
    big, small = FEATURES[spec["table"]][spec["b"]], FEATURES[spec["table"]][spec["a"]]
    return [c for c in big if c not in small]


# ---------------------------------------------------------------------------- tables


def build_c2_table(base: pd.DataFrame, post: pd.DataFrame) -> pd.DataFrame:
    """Seoul gu-month rows 2014-01..2019-12 with F+ and S+ features (no news needed)."""
    table = base.drop(columns="complete").merge(
        post[["gu_code", "month", "post_survey_ret"]],
        on=["gu_code", "month"],
        how="left",
        validate="one_to_one",
    )
    columns = sorted(set(FEATURES["c2"]["F+"]) | set(FEATURES["c2"]["S+"]))
    table["complete"] = table[columns].notna().all(axis=1) & table.month.between(
        C2_TRAIN_START, C2_END
    )
    return table


def load_tables() -> dict[str, pd.DataFrame]:
    base = v2._read(OUT / "model_table.csv")
    kb_weekly = pd.read_csv(v2.KB_WEEKLY, dtype={"gu_code": str})
    post = rb.post_survey_returns(kb_weekly, sorted(base.month.unique()))
    news = pd.read_csv(OUT / "robustness_news.csv", dtype={"gu_code": str, "month": str})
    news = news.drop(columns=[c for c in news.columns if c.startswith("used_seoul")])
    return {
        "q": v2.prepare(base),
        "r8": v2.prepare(rb.build_table(base, post, news)),
        "c2": v2.prepare(build_c2_table(base, post)),
    }


# ---------------------------------------------------------------------------- fitting


def origins(table: pd.DataFrame, horizon: int, start: str, end: str | None) -> np.ndarray:
    usable = table.complete & table[f"target_{horizon}"].notna()
    t = np.unique(table.t[usable])
    first = v2.month_index([start])[0]
    last = v2.month_index([end])[0] if end else t.max()
    return t[(t >= first) & (t <= last)]


def expanding_ridge(X, y, g, t, usable, origin_list, horizon, alphas):
    """Numpy version of ``study_v2._origin_fit`` (ridge): row indices, predictions, alphas.

    At origin s: train on usable rows with t <= s − h (targets realized by s), alpha by the
    same time-ordered CV, predict the usable rows with t == s.
    """
    rows, predictions, chosen = [], [], []
    for origin in origin_list:
        test = np.flatnonzero(usable & (t == origin))
        if not len(test):
            continue
        train = usable & (t <= origin - horizon)
        alpha, _ = v2.choose_alpha(X[train], y[train], g[train], t[train], horizon, alphas)
        model = v2.FixedEffectRidge().fit(X[train], y[train], g[train], alpha)
        rows.append(test)
        predictions.append(model.predict(X[test], g[test]))
        chosen.append(np.full(len(test), alpha))
    return np.concatenate(rows), np.concatenate(predictions), np.concatenate(chosen)


def _arrays(table: pd.DataFrame, features: list[str], horizon: int):
    target = f"target_{horizon}"
    usable = (table.complete & table[target].notna()).to_numpy()
    X = table[features].to_numpy(float, copy=True)
    X[~usable] = 0.0  # never used; keeps NaN out of the arrays
    y = np.nan_to_num(table[target].to_numpy(float, copy=True))
    return X, y, table.g.to_numpy(), table.t.to_numpy(), usable


def real_predictions(table, spec: dict, group: str, grid: str) -> pd.DataFrame:
    features = FEATURES[spec["table"]][group]
    X, y, g, t, usable = _arrays(table, features, spec["horizon"])
    origin_list = origins(table, spec["horizon"], spec["start"], spec["end"])
    rows, predicted, alpha = expanding_ridge(
        X, y, g, t, usable, origin_list, spec["horizon"], GRIDS[grid]
    )
    out = table.iloc[rows][["gu_code", "gu", "month"]].reset_index(drop=True)
    out["y_true"] = y[rows]
    out["y_pred"] = predicted
    out["alpha"] = alpha
    out["model"], out["feature_group"], out["horizon"] = "ridge", group, spec["horizon"]
    return out


# ---------------------------------------------------------------------------- AR(1) placebo


def fit_ar1(values: np.ndarray, months: np.ndarray) -> dict:
    """OLS x_t = c + φ x_{t-1} + e on consecutive months; innovation variance (ddof=2)."""
    order = np.argsort(months)
    x, m = np.asarray(values, float)[order], np.asarray(months)[order]
    pairs = np.flatnonzero(np.diff(m) == 1)
    lagged, current = x[pairs], x[pairs + 1]
    design = np.column_stack([np.ones(len(pairs)), lagged])
    (c, phi), *_ = np.linalg.lstsq(design, current, rcond=None)
    residual = current - design @ np.array([c, phi])
    variance = float(residual @ residual / max(len(pairs) - 2, 1))
    return {
        "c": float(c),
        "phi": float(phi),
        "sigma2": variance,
        "n_pairs": int(len(pairs)),
        "first": float(x[0]),
        "first_month": int(m[0]),
        "last_month": int(m[-1]),
        "variance": float(x.var(ddof=1)),
    }


def simulate_ar1(params: dict, rng: np.random.Generator) -> np.ndarray:
    """One draw over first_month..last_month; stationary start when |φ| < 1."""
    n = params["last_month"] - params["first_month"] + 1
    phi, c, sd = params["phi"], params["c"], np.sqrt(params["sigma2"])
    out = np.empty(n)
    if abs(phi) < 1:
        out[0] = c / (1 - phi) + rng.normal() * sd / np.sqrt(1 - phi**2)
    else:
        out[0] = params["first"]
    shocks = rng.normal(size=n) * sd
    for i in range(1, n):
        out[i] = c + phi * out[i - 1] + shocks[i]
    return out


def series_layout(table: pd.DataFrame, columns: list[str], usable: np.ndarray) -> list[dict]:
    """Per added column and aggregation-level series: AR(1) fit + the rows it fills."""
    layout = []
    rows_used = table.loc[usable]
    for column in columns:
        key = SERIES_KEY[column]
        groups = rows_used.groupby(key) if key else [("서울", rows_used)]
        for name, part in groups:
            series = part.groupby("t")[column].agg(["first", "nunique"])
            if (series["nunique"] > 1).any():
                raise ValueError(f"{column}: {name} 수준 값이 한 달에 여럿입니다.")
            params = fit_ar1(series["first"].to_numpy(), series.index.to_numpy())
            index = np.flatnonzero(usable & (table[key] == name).to_numpy() if key else usable)
            layout.append(
                {
                    "column": column,
                    "series": str(name),
                    "params": params,
                    "rows": index,
                    "offset": table.t.to_numpy()[index] - params["first_month"],
                }
            )
    return layout


def placebo_draw(seed, X, y, g, t, usable, origin_list, horizon, alphas, slots, layout, ref):
    """One §9.2 draw: AR(1)-matched fake series in the added slots, refit B, B − A diff."""
    rng = np.random.default_rng(seed)
    fake = X.copy()
    for item in layout:
        fake[item["rows"], slots[item["column"]]] = simulate_ar1(item["params"], rng)[
            item["offset"]
        ]
    rows, predicted, _ = expanding_ridge(fake, y, g, t, usable, origin_list, horizon, alphas)
    ref_rows, ref_pred = ref
    if not np.array_equal(rows, ref_rows):
        raise ValueError("가짜 변수 재학습의 시험 행이 기준 모델과 다릅니다.")
    return paired_diff(y[rows], predicted, ref_pred, t[rows])


def paired_diff(y_true, pred_b, pred_a, months) -> float:
    """Mean over months of the month-mean |e_B| − |e_A| (negative favors B)."""
    d = np.abs(pred_b - y_true) - np.abs(pred_a - y_true)
    return float(pd.Series(d).groupby(np.asarray(months)).mean().mean())


def run_placebo(table, spec, grid, seeds, jobs, log=None) -> tuple[list[float], list[dict]]:
    from joblib import Parallel, delayed

    horizon = spec["horizon"]
    big = FEATURES[spec["table"]][spec["b"]]
    X, y, g, t, usable = _arrays(table, big, horizon)
    origin_list = origins(table, horizon, spec["start"], spec["end"])
    small = FEATURES[spec["table"]][spec["a"]]
    Xa, *_ = _arrays(table, small, horizon)
    ref_rows, ref_pred, _ = expanding_ridge(Xa, y, g, t, usable, origin_list, horizon, GRIDS[grid])
    columns = added(spec)
    slots = {c: big.index(c) for c in columns}
    layout = series_layout(table, columns, usable)
    diffs = []
    batch = max(jobs * 4, 1)
    for start in range(0, len(seeds), batch):
        chunk = seeds[start : start + batch]
        diffs += Parallel(n_jobs=jobs)(
            delayed(placebo_draw)(
                seed, X, y, g, t, usable, origin_list, horizon, GRIDS[grid], slots, layout,
                (ref_rows, ref_pred),
            )
            for seed in chunk
        )  # fmt: skip
        if log:
            log(f"{len(diffs)}/{len(seeds)} draws")
    ar = [{"column": i["column"], "series": i["series"], **i["params"]} for i in layout]
    return diffs, ar


# ---------------------------------------------------------------------------- tests


def one_sided_dm_p(dm: dict) -> float | None:
    """One-sided DM-HLN p for improvement (mean |e_B| − |e_A| < 0), t(T−1) reference."""
    if dm.get("statistic") is None:
        return None
    return float(stats.t.cdf(dm["statistic"], df=dm["months"] - 1))


def comparison(predictions: pd.DataFrame, spec: dict, grid: str) -> dict:
    side = predictions.loc[predictions.grid.eq(grid)].drop(columns="grid")
    result = v2.compare(side, "ridge", spec["b"], spec["a"], spec["horizon"])
    result["dm_one_sided_p"] = one_sided_dm_p(result["dm_absolute"])
    result["grid"] = grid
    return result


def alpha_summary(predictions: pd.DataFrame) -> list[dict]:
    rows = []
    for (name, grid, group), part in predictions.groupby(["comparison", "grid", "feature_group"]):
        alphas = GRIDS[grid]
        per_origin = part.drop_duplicates("month").alpha
        rows.append(
            {
                "comparison": name,
                "grid": grid,
                "group": group,
                "origins": int(len(per_origin)),
                "min": float(per_origin.min()),
                "median": float(per_origin.median()),
                "max": float(per_origin.max()),
                "share_at_upper_bound": float(np.isclose(per_origin, alphas[-1]).mean()),
                "share_at_lower_bound": float(np.isclose(per_origin, alphas[0]).mean()),
            }
        )
    return rows


# ---------------------------------------------------------------------------- stages


def _logger(name: str):
    LOGS.mkdir(parents=True, exist_ok=True)
    path = LOGS / f"replication_{name}.log"

    def log(message: str) -> None:
        line = f"{v2._now()} {message}"
        with path.open("a") as handle:
            handle.write(line + "\n")
        print(line, flush=True)

    return log


def _stage_real(args) -> None:
    log = _logger("real")
    tables = load_tables()
    parts = []
    for name, spec in COMPARISONS.items():
        for grid in spec["grids"]:
            for group in (spec["a"], spec["b"]):
                part = real_predictions(tables[spec["table"]], spec, group, grid)
                part["comparison"], part["grid"] = name, grid
                parts.append(part)
            log(f"{name} {grid} fitted")
    pd.concat(parts, ignore_index=True).to_csv(REAL, index=False)
    log(f"wrote {REAL}")


def _stage_placebo(args) -> None:
    log = _logger("placebo")
    tables = load_tables()
    seeds = PLACEBO_SEEDS[: args.draws]
    rows, ar = [], {}
    for name, spec in COMPARISONS.items():
        if args.only and name not in args.only:
            continue
        for grid in spec["grids"]:
            started = time.time()
            log(f"{name} {grid}: start ({len(seeds)} draws, jobs={args.jobs})")
            diffs, params = run_placebo(
                tables[spec["table"]], spec, grid, seeds, args.jobs,
                log=lambda m, n=name, gr=grid: log(f"{n} {gr}: {m}"),
            )  # fmt: skip
            rows += [
                {"comparison": name, "grid": grid, "seed": s, "diff": d}
                for s, d in zip(seeds, diffs, strict=True)
            ]
            ar[f"{name}/{grid}"] = params
            log(f"{name} {grid}: done in {time.time() - started:.0f}s")
    frame = pd.DataFrame(rows)
    if PLACEBO.exists() and args.only:
        old = pd.read_csv(PLACEBO)
        keep = ~old.comparison.isin(frame.comparison.unique())
        frame = pd.concat([old.loc[keep], frame], ignore_index=True)
        ar = {**json.loads(AR1.read_text()), **ar}
    frame.to_csv(PLACEBO, index=False)
    v2._write_json(AR1, ar)
    log(f"wrote {PLACEBO}")


def _original(name: str, spec: dict) -> dict | None:
    """The stored pre-§9 result for the same comparison (v2 primary or §8 h=3)."""
    if spec["table"] == "q":
        return json.loads((OUT / "results.json").read_text())["primary"][name]
    if spec["table"] == "r8":
        rows = json.loads((OUT / "robustness_results.json").read_text())["comparisons"]
        return next(
            r
            for r in rows
            if r["b"] == spec["b"] and r["a"] == spec["a"] and r["horizon"] == spec["horizon"]
        )
    return None


def analyze(
    predictions: pd.DataFrame, placebo: pd.DataFrame, ar: dict, comparisons=None, stored=None
) -> dict:
    from housing_workbench.signal_search import benjamini_hochberg

    comparisons = COMPARISONS if comparisons is None else comparisons
    stored = _original if stored is None else stored
    results: dict = {"comparisons": {}}
    for name, spec in comparisons.items():
        side = predictions.loc[predictions.comparison.eq(name)].drop(columns="comparison")
        block = {"role": spec["role"], "added": added(spec), "grids": {}}
        original = stored(name, spec)
        for grid in spec["grids"]:
            result = comparison(side, spec, grid)
            draws = placebo.loc[placebo.comparison.eq(name) & placebo.grid.eq(grid)]
            if len(draws):
                strong = v2.placebo_p(result["diff_b_minus_a"], draws.sort_values("seed")["diff"])
                strong["draws"] = strong.pop("shuffles")
                strong["placebo_median"] = float(np.median(strong["placebo_diffs"]))
                strong["placebo_q05"] = float(np.quantile(strong["placebo_diffs"], 0.05))
                strong["ar1_phi"] = [
                    {"column": p["column"], "series": p["series"], "phi": p["phi"]}
                    for p in ar.get(f"{name}/{grid}", [])
                ]
                result["strong_placebo"] = strong
            if original is not None and grid == "original":
                result["reproduces_stored"] = bool(
                    np.isclose(result["diff_b_minus_a"], original["diff_b_minus_a"])
                )
            block["grids"][grid] = result
        if original is not None:
            block["stored"] = {
                k: original.get(k)
                for k in ("diff_b_minus_a", "ci_95", "p_value", "holm_p", "bh_q", "mae_a", "mae_b")
            }
            block["stored"]["placebo_shuffle_p"] = (original.get("placebo") or {}).get(
                "empirical_p"
            )
        results["comparisons"][name] = block

    confirmatory = [n for n, s in comparisons.items() if s["role"] == "confirmatory"]
    p_values = [results["comparisons"][n]["grids"]["wide"]["dm_one_sided_p"] for n in confirmatory]
    for n, value in zip(confirmatory, v2.holm(p_values), strict=True):
        row = results["comparisons"][n]["grids"]["wide"]
        row["holm_p"] = float(value)
        row["reject_5pct_holm"] = bool(value < 0.05)
    results["confirmatory_family"] = confirmatory

    secondary = [n for n, s in comparisons.items() if s["role"] != "confirmatory"]
    p_values = [results["comparisons"][n]["grids"]["wide"]["dm_one_sided_p"] for n in secondary]
    for n, value in zip(secondary, benjamini_hochberg(p_values), strict=True):
        row = results["comparisons"][n]["grids"]["wide"]
        row["bh_q"] = float(value)
        row["significant_fdr_10pct"] = bool(value < 0.10)
    results["secondary_family"] = [f"{n} (wide α)" for n in secondary]
    results["alphas"] = alpha_summary(predictions)
    return results


def _stage_analyze(args) -> None:
    predictions = pd.read_csv(REAL, dtype={"gu_code": str, "month": str})
    placebo = (
        pd.read_csv(PLACEBO)
        if PLACEBO.exists()
        else pd.DataFrame(columns=["comparison", "grid", "seed", "diff"])
    )
    ar = json.loads(AR1.read_text()) if AR1.exists() else {}
    results = analyze(predictions, placebo, ar)
    tables = load_tables()
    c2 = tables["c2"]
    used = c2.loc[c2.complete]
    payload = {
        "created_at": v2._now(),
        "protocol": PROTOCOL,
        "scope": SCOPE,
        "alphas_original": v2.ALPHAS.tolist(),
        "alphas_wide": ALPHAS_WIDE.tolist(),
        "placebo_seeds": [PLACEBO_SEEDS[0], PLACEBO_SEEDS[-1]],
        "block_seed": BLOCK_SEED,
        "c2_sample": {
            "train_from": used.month.min(),
            "origins": f"{C2_START}~{C2_END}",
            "rows": int(len(used)),
            "groups": FEATURES["c2"],
        },
        "groups": {k: {g: list(v) for g, v in f.items()} for k, f in FEATURES.items()},
        "deviations": DEVIATIONS,
        **results,
    }
    v2._write_json(RESULTS, payload)
    for name, block in results["comparisons"].items():
        for grid, row in block["grids"].items():
            strong = row.get("strong_placebo", {})
            print(
                name, grid, round(row["diff_b_minus_a"], 4), row["ci_95"],
                row["dm_one_sided_p"], row["p_value"], strong.get("empirical_p"),
                row.get("holm_p"), row.get("bh_q"),
            )  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.study_v2_replication")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("real")
    p = sub.add_parser("placebo")
    p.add_argument("--jobs", type=int, default=8)
    p.add_argument("--draws", type=int, default=len(PLACEBO_SEEDS))
    p.add_argument("--only", nargs="*", default=None)
    sub.add_parser("analyze")
    args = parser.parse_args(argv)
    stages = {"real": _stage_real, "placebo": _stage_placebo, "analyze": _stage_analyze}
    try:
        stages[args.command](args)
    except (ValueError, FileNotFoundError) as error:
        print(f"실행 실패: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
