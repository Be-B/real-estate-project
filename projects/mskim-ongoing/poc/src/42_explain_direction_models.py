"""저장한 분류기와 연도별 예측으로 논문의 계수표, 예측 사례 및 모델 간 비교를 검산한다."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.metrics import balanced_accuracy_score

OUT = Path(__file__).resolve().parents[1] / "out/direction"
HORIZONS = (1, 3, 6, 12)
FEATURE_LABELS = {
    "price_lag": "㎡당 매매가격 중위값", "jeonse_ratio": "전세가율",
    "past1": "과거 1개월 가격변동률", "past3": "과거 3개월 가격변동률",
    "ret6": "과거 6개월 가격변동률", "ret12": "과거 12개월 가격변동률",
    "log_trades": "로그 매매 건수", "age": "거래 아파트 평균 건축연수",
    "rate": "기준금리 수준", "rate_change": "전년 동월 대비 기준금리 변화",
    "tone_index_feature": "매매가격 뉴스 논조", "outlook_tone_index_feature": "전망 기사 논조",
    "tone_coverage": "기사 방향 판정률", "tone_missing": "뉴스 논조 결측 표시",
    "policy_net_3m": "3개월 규제 강화·완화 순지수", "policy_tight_3m": "3개월 규제 강화 건수",
    "policy_ease_3m": "3개월 규제 완화 건수", "policy_supply_3m": "3개월 공급 발표 건수",
    "yt_up": "상승 언급 제목 비율", "yt_down": "하락 언급 제목 비율", "yt_loan": "대출 언급 제목 비율",
}


def verify_fits(panel, predictions, splits):
    """2025년 시험의 실제 영상 가용 조건을 복원하고 두 분류기의 모든 저장 점수를 확인한다."""
    params, examples = [], []
    panel = panel.set_index(["ym", "gu"])
    assert panel.index.is_unique
    for h in HORIZONS:
        fold = splits.loc[(2025, h)]
        tests = predictions.loc[predictions.ym.str.startswith("2025") & predictions.h.eq(h)]
        for name in ("logit", "forest"):
            rows = tests.loc[tests.model.eq(name + "_full")].set_index(["ym", "gu"])
            assert rows.index.is_unique
            inputs = panel.loc[rows.index]
            active = inputs.yt_n.notna() & (fold.train_video_months > 0)
            np.testing.assert_array_equal(rows.yt_active, active)
            for variant, mask in [("full", active), ("policy", ~active)]:
                artifact = joblib.load(OUT / "models" / f"{name}_{variant}_{h}m.joblib")
                features, pipe = artifact["features"], artifact["estimator"]
                data = inputs.loc[mask, features]
                predicted = pipe.predict_proba(data)[:, 1]
                np.testing.assert_allclose(predicted, rows.loc[mask, "prob_up"], atol=1e-12, rtol=0)
                np.testing.assert_array_equal(predicted >= artifact["threshold"], rows.loc[mask, "up_hat"])
                if name == "logit":
                    impute, scale, fit = [step[1] for step in pipe.steps]
                    bias = float(fit.intercept_[0])
                    beta = fit.coef_[0]
                    x = np.where(data.isna(), impute.statistics_, data.to_numpy())
                    z = (x - scale.mean_) / scale.scale_
                    np.testing.assert_allclose(expit(bias + z @ beta), predicted, atol=1e-12, rtol=0)
                    for j, feature in enumerate(features):
                        params.append(dict(h=h, variant=variant, fit_year=2025, train_end=artifact["train_end"],
                                           intercept=bias, threshold=artifact["threshold"], feature=feature,
                                           label=FEATURE_LABELS[feature], impute=impute.statistics_[j],
                                           mean=scale.mean_[j], scale=scale.scale_[j], coef=beta[j]))
            example = rows.loc[("2025-06", "강남구")]
            examples.append(dict(h=h, model=name, prob_up=example.prob_up, direction=int(example.up_hat),
                                 realized_pct=example.realized_pct, actual=int(example.up)))
    return pd.DataFrame(params), pd.DataFrame(examples)


def compare_models(predictions):
    """동일한 구·월의 두 분류기를 비교한다. 모든 기간에 동일한 달력월 재표집을 적용한다."""
    selected = predictions.loc[predictions.model.isin(["logit_full", "forest_full"])]
    calendar = pd.Index(sorted(selected.ym.unique()))
    assert pd.period_range(calendar[0], calendar[-1], freq="M").astype(str).tolist() == list(calendar)
    n = len(calendar)
    starts = np.random.default_rng(42).integers(n, size=(4000, (n+11)//12))
    blocks = ((starts[:, :, None] + np.arange(12)) % n).reshape(4000, -1)[:, :n]
    result, replicates = [], []
    for h, rows in selected.groupby("h"):
        pair = rows.pivot(index=["ym", "gu", "up"], columns="model", values="up_hat").reset_index()
        assert pair[["logit_full", "forest_full"]].notna().all().all()
        logit = balanced_accuracy_score(pair.up, pair.logit_full)
        forest = balanced_accuracy_score(pair.up, pair.forest_full)
        pair["gain"] = pair.logit_full.eq(pair.up).astype(int) - pair.forest_full.eq(pair.up).astype(int)
        draws = np.zeros(len(blocks))
        for _, group in pair.groupby("up"):
            months = group.groupby("ym").gain.agg(["sum", "count"]).reindex(calendar, fill_value=0)
            count = months["count"].to_numpy()[blocks].sum(axis=1)
            assert np.all(count > 0)
            draws += 0.5 * months["sum"].to_numpy()[blocks].sum(axis=1) / count
        lo, hi = np.quantile(draws, [.025, .975])
        result.append(dict(h=h, n=len(pair), logit_ba=logit, forest_ba=forest,
                           logit_minus_forest=logit-forest, lo=lo, hi=hi))
        replicates.append(draws)
    result = pd.DataFrame(result)
    samples = np.column_stack(replicates)
    delta = result.logit_minus_forest.to_numpy()
    sd = samples.std(axis=0, ddof=1)
    assert (sd > 0).all()
    radius = np.quantile(np.max(np.abs((samples-delta) / sd), axis=1), .95) * sd
    return result.assign(sim_lo=delta-radius, sim_hi=delta+radius)


def main():
    panel = pd.read_parquet(OUT / "panel.parquet")
    pred = pd.read_parquet(OUT / "predictions.parquet")
    splits = pd.read_csv(OUT / "splits.csv").set_index(["year", "h"])
    params, examples = verify_fits(panel, pred, splits)
    scores = compare_models(pred)
    params.to_csv(OUT / "logit_parameters_2025.csv", index=False, encoding="utf-8-sig")
    scores.to_csv(OUT / "paired_logit_forest.csv", index=False, encoding="utf-8-sig")
    print(scores.to_string(index=False))
    print(examples.to_string(index=False))


if __name__ == "__main__":
    main()
