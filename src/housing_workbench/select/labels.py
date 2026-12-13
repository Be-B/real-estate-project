"""13x (other measures against the human labels, monthly-index reliability simulation) and 13y
(population-weighted kappa with stratified bootstrap) — 보충 12 items 6 and 10.

Inputs (private, never printed): the 200-title kit (``label-kit-v2``: sheet with titles, key with
the classifier's predicted class and stratum population), labeller 1's workbook and the completed
second labeller's workbook, read with the study's own reader (``study_v2_more.read_labels``).
Outputs are aggregates only.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from housing_workbench.news import LEXICON_PATH, _direction_score
from housing_workbench.select.common import ROOT
from housing_workbench.study_v2_more import TO_CLASSIFIER, read_labels

KIT = ROOT / "data/processed/label-kit-v2"
LABELS_1 = KIT / "labels_user1.xlsx"
LABELS_2 = ROOT / "제출/사람라벨/뉴스제목_라벨링_2번라벨러_완료.xlsx"
KIT_V3 = ROOT / "data/processed/label-kit-v3"
CLASSES = ["상승", "중립", "하락"]
TO_HUMAN = {v: k for k, v in TO_CLASSIFIER.items()}
SIM_SEED, SIM_REPS, AMPLITUDE = 44, 1000, 0.25
KAPPA_SEED, KAPPA_REPS = 45, 2000
HOLDOUT = ("2020-01", "2026-10")
MONTHLY = ROOT / "data/processed/direction-v1/district_month_index.csv"


def load_kit(kit: Path = KIT, labels_1: Path = LABELS_1, labels_2: Path = LABELS_2) -> pd.DataFrame:
    """id, title (private, in memory only), stratum, population, predicted (human words), label_1, label_2."""
    sheet = pd.read_csv(kit / "sheet.csv", encoding="utf-8-sig")[["id", "title"]]
    key = pd.read_csv(kit / "key_private.csv", encoding="utf-8-sig")[
        ["id", "title_id", "stratum", "stratum_population", "predicted"]
    ]
    l1 = read_labels(labels_1)[["id", "label_1"]]
    l2 = read_labels(labels_2)[["id", "label_2"]]
    frame = key.merge(sheet, on="id", validate="one_to_one").merge(
        l1, on="id", validate="one_to_one"
    )
    frame = frame.merge(l2, on="id", validate="one_to_one")
    frame["predicted_h"] = frame.predicted.map(TO_HUMAN)
    if frame[["label_1", "label_2", "predicted_h"]].isna().any().any():
        raise ValueError("라벨 또는 예측이 비어 있는 항목이 있습니다.")
    return frame


def dictionary_class(title: str, lexicon: dict) -> str | None:
    score = _direction_score(title, lexicon)
    if score is None:
        return None
    return "상승" if score > 0 else "하락" if score < 0 else "중립"


def accuracy_kappa(truth: pd.Series, pred: pd.Series) -> dict:
    from sklearn.metrics import cohen_kappa_score

    return {"n": int(len(truth)), "accuracy": float((truth == pred).mean()) if len(truth) else None,
            "cohen_kappa": float(cohen_kappa_score(truth, pred, labels=CLASSES)) if len(truth) > 1 else None}  # fmt: skip


def run_dictionary(frame: pd.DataFrame) -> dict:
    lexicon = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
    cls = frame.title.map(lambda t: dictionary_class(t, lexicon))
    scored = cls.notna()
    agreed = frame.label_1.eq(frame.label_2)
    out = {"lexicon_terms": {"positive": len(lexicon["positive"]), "negative": len(lexicon["negative"])},
           "titles": int(len(frame)), "scored": int(scored.sum()), "scored_share": float(scored.mean()),
           "scored_class_counts": cls[scored].value_counts().to_dict()}  # fmt: skip
    for name, truth, mask in (("labeller_1", frame.label_1, scored), ("labeller_2", frame.label_2, scored),
                              ("agreed", frame.label_1, scored & agreed)):  # fmt: skip
        out[f"vs_{name}"] = accuracy_kappa(truth[mask], cls[mask])
    out["agreed_items"] = int(agreed.sum())
    out["agreed_items_scored"] = int((scored & agreed).sum())
    return out


# --------------------------------------------------------------------------- weighted kappa


def weighted_kappa(a: pd.Series, b: pd.Series, weights: np.ndarray) -> float:
    m = np.zeros((3, 3))
    ia, ib = a.map(CLASSES.index).to_numpy(), b.map(CLASSES.index).to_numpy()
    np.add.at(m, (ia, ib), weights)
    m /= m.sum()
    po = np.trace(m)
    pe = float(m.sum(1) @ m.sum(0))
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


def stratum_weights(frame: pd.DataFrame) -> np.ndarray:
    n = frame.groupby("stratum").id.transform("size")
    return (frame.stratum_population / n).to_numpy(float)


def kappa_with_interval(
    frame: pd.DataFrame, a: str, b: str, seed: int = KAPPA_SEED, reps: int = KAPPA_REPS
) -> dict:
    from sklearn.metrics import cohen_kappa_score

    est = weighted_kappa(frame[a], frame[b], stratum_weights(frame))
    rng = np.random.default_rng(seed)
    groups = [g.index.to_numpy() for _, g in frame.groupby("stratum")]
    draws = []
    for _ in range(reps):
        idx = np.concatenate([rng.choice(g, size=len(g), replace=True) for g in groups])
        part = frame.loc[idx]
        draws.append(
            weighted_kappa(
                part[a],
                part[b],
                stratum_weights(part.reset_index(drop=True).assign(id=range(len(part)))),
            )
        )
    lo, hi = np.nanquantile(draws, [0.025, 0.975])
    return {"n": int(len(frame)), "kappa_population_weighted": est, "ci_95": [float(lo), float(hi)],
            "kappa_unweighted": float(cohen_kappa_score(frame[a], frame[b], labels=CLASSES))}  # fmt: skip


def ai_labels_status(kit: Path = KIT, kit_v3: Path = KIT_V3) -> dict:
    """The v3 kit has AI labels; they are used only if its items are the v2 kit's items."""
    v2 = set(pd.read_csv(kit / "key_private.csv", encoding="utf-8-sig").title_id)
    v3_key = kit_v3 / "key_private.csv"
    overlap = (
        len(v2 & set(pd.read_csv(v3_key, encoding="utf-8-sig").title_id)) if v3_key.exists() else 0
    )
    v2_ai = sorted(p.name for p in kit.rglob("*") if "ai" in p.name.lower() and p.is_file())
    usable = overlap == len(v2) or bool(v2_ai)
    return {"v2_kit_ai_label_files": v2_ai, "v3_items_matching_v2": overlap, "used": False,
            "status": "확인 필요: 일치하는 AI 라벨이 있으나 이 단계는 읽지 않음" if usable else
            f"사용하지 않음: v2 키트 200건에는 AI 라벨이 없고, AI 라벨이 있는 v3 키트는 다른 제목이라(일치 {overlap}건) 사람 대 AI κ를 낼 수 없습니다."}  # fmt: skip


def run_13y(frame: pd.DataFrame) -> tuple[dict, dict]:
    agreed = frame[frame.label_1.eq(frame.label_2)].reset_index(drop=True)
    pairs = {"classifier_vs_labeller_1": (frame, "predicted_h", "label_1"),
             "classifier_vs_labeller_2": (frame, "predicted_h", "label_2"),
             "classifier_vs_agreed": (agreed, "predicted_h", "label_1"),
             "labeller_1_vs_labeller_2": (frame, "label_1", "label_2")}  # fmt: skip
    results = {
        k: kappa_with_interval(f.reset_index(drop=True), a, b) for k, (f, a, b) in pairs.items()
    }
    result = {
        "definitions": {
            "weighting": "항목 가중치 = 그 층(분류기 예측 클래스)의 모집단 제목 수 ÷ 표본의 층 항목 수. 가중 혼동 행렬로 κ = (p_o − p_e)/(1 − p_e)",
            "interval": f"층별 재추출 부트스트랩 {KAPPA_REPS}회, seed {KAPPA_SEED}, 2.5·97.5% 분위",
            "agreed": "두 사람의 라벨이 같은 항목",
            "classes": "상승·중립·하락(분류기의 낙관·중립·비관을 같은 이름으로 맞춤)",
        },
        "results": results,
        "ai_labels": ai_labels_status(),
    }  # fmt: skip
    rows = [{"pair": k, **{a: b for a, b in v.items() if a != "ci_95"}, "ci_lo": v["ci_95"][0], "ci_hi": v["ci_95"][1]}
            for k, v in results.items()]  # fmt: skip
    return result, {"weighted_kappa.csv": pd.DataFrame(rows)}


# --------------------------------------------------------------------------- simulation


def joint_matrix(frame: pd.DataFrame, truth: str) -> np.ndarray:
    """Population-weighted joint P(true, predicted) from the stratified kit (rows true, cols predicted)."""
    m = np.zeros((3, 3))
    w = stratum_weights(frame)
    np.add.at(
        m,
        (
            frame[truth].map(CLASSES.index).to_numpy(),
            frame.predicted_h.map(CLASSES.index).to_numpy(),
        ),
        w,
    )
    return m / m.sum()


def simulate(frame: pd.DataFrame, truth: str, counts: pd.Series, shape: pd.Series, reps: int = SIM_REPS,
             seed: int = SIM_SEED) -> dict:  # fmt: skip
    """True monthly class shares from the human labels (population-weighted) with a monthly signal
    of the measured series' shape; titles misclassified with P(predicted | true) drawn each rep from
    the kit counts (Dirichlet, +0.5). Index = share 상승 − share 하락 (hard classes)."""
    rng = np.random.default_rng(seed)
    pop = frame.groupby("stratum").stratum_population.first()
    counts_pred = {c: frame[frame.predicted_h.eq(c)][truth].value_counts().reindex(CLASSES, fill_value=0).to_numpy()
                   for c in CLASSES}  # fmt: skip
    pop_share = np.array([pop[TO_CLASSIFIER[c]] for c in CLASSES], float)
    pop_share /= pop_share.sum()
    z = ((shape - shape.mean()) / shape.std()).to_numpy()
    n = counts.to_numpy(int)
    corr, slope = [], []
    for _ in range(reps):
        true_given_pred = np.column_stack(
            [rng.dirichlet(counts_pred[c] + 0.5) for c in CLASSES]
        )  # rows true
        joint = true_given_pred * pop_share  # P(true, pred)
        base = joint.sum(1)
        pred_given_true = joint / joint.sum(1, keepdims=True)
        up = np.clip(base[0] * (1 + AMPLITUDE * z), 0.01, None)
        down = np.clip(base[2] * (1 - AMPLITUDE * z), 0.01, None)
        neutral = np.clip(1 - up - down, 0.01, None)
        pi = np.column_stack([up, neutral, down])
        pi /= pi.sum(1, keepdims=True)
        true_idx, meas_idx = np.empty(len(n)), np.empty(len(n))
        for m in range(len(n)):
            t = rng.multinomial(n[m], pi[m])
            pred = sum(rng.multinomial(t[k], pred_given_true[k]) for k in range(3))
            true_idx[m] = (t[0] - t[2]) / n[m]
            meas_idx[m] = (pred[0] - pred[2]) / n[m]
        corr.append(float(np.corrcoef(true_idx, meas_idx)[0, 1]))
        slope.append(float(np.polyfit(true_idx, meas_idx, 1)[0]))
    q = lambda v: [float(x) for x in np.quantile(v, [0.025, 0.5, 0.975])]  # noqa: E731
    return {"truth": truth, "months": int(len(n)), "titles": int(n.sum()), "correlation_q025_median_q975": q(corr),
            "attenuation_slope_q025_median_q975": q(slope), "mean_correlation": float(np.mean(corr)),
            "mean_attenuation_slope": float(np.mean(slope))}  # fmt: skip


def run_13x(frame: pd.DataFrame, monthly_path: Path = MONTHLY) -> tuple[dict, dict]:
    dictionary = run_dictionary(frame)
    m = (
        pd.read_csv(monthly_path)
        .drop_duplicates("month")
        .set_index("month")
        .loc[HOLDOUT[0] : HOLDOUT[1]]
    )
    counts, shape = m.seoul_count, m.seoul_tone
    agreed = frame[frame.label_1.eq(frame.label_2)].reset_index(drop=True)
    sim = {
        "agreed": simulate(agreed, "label_1", counts, shape),
        "labeller_1": simulate(frame, "label_1", counts, shape),
    }
    result = {
        "dictionary": dictionary,
        "dictionary_definition": "기획안 재현 분석의 동결 함수 news._direction_score와 16단어 방향 사전(assets/housing_direction_lexicon.json)을 제목에 그대로 적용. 점수 > 0 상승, < 0 하락, 0 중립, 단어가 없으면 점수 없음",
        "simulation": sim,
        "simulation_definition": {
            "index": "월 지수 = 그 달 제목 중 상승 분류 비율 − 하락 분류 비율(분류 클래스 기준). 연구 v2의 실제 지수는 제목별 P(낙관) − P(비관)의 평균이지만 혼동 행렬이 클래스 단위라 클래스 비율 차로 바꿔 시뮬레이션함",
            "true_series": f"참 클래스 비율의 평균 = 사람 라벨(일치 항목; 민감도는 1번 라벨러)로 본 모집단 가중 참 클래스 비율. 달마다 상승 비율 × (1 + {AMPLITUDE}·z), 하락 비율 × (1 − {AMPLITUDE}·z), z = 측정된 월 지수(연구 v2 seoul_tone, 보류 기간)의 표준화 값(모양만 빌림, 단순 생성 가정)",
            "misclassification": "반복마다 예측 클래스별 참 클래스 분포를 키트 건수로 Dirichlet(건수 + 0.5) 추출 → 모집단 비율로 결합 → P(예측 | 참)",
            "counts": f"보류 기간({HOLDOUT[0]}~{HOLDOUT[1]}) 실제 월별 제목 수(direction-v1의 seoul_count)",
            "outputs": f"참 지수와 측정 지수의 상관, 측정 지수를 참 지수에 회귀한 기울기(감쇠율). seed {SIM_SEED}, {SIM_REPS}회",
        },
        "privacy": "제목 원문은 출력하지 않습니다.",
    }  # fmt: skip
    rows = [{"truth": k, **{a: b for a, b in v.items() if not isinstance(b, list)},
             "corr_lo": v["correlation_q025_median_q975"][0], "corr_hi": v["correlation_q025_median_q975"][2],
             "slope_lo": v["attenuation_slope_q025_median_q975"][0], "slope_hi": v["attenuation_slope_q025_median_q975"][2]}
            for k, v in sim.items()]  # fmt: skip
    return result, {"index_reliability_simulation.csv": pd.DataFrame(rows)}
