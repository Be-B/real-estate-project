"""`14_gu24.py`를 바이트 그대로 둔 채, 구 뉴스 입력 없이 실행할 수 있는 부분만 실행합니다.

그 스크립트의 `main()`(14_gu24.py:282-372)은 구 뉴스 특성(TONE, TOPICS)을 쓰는 모델을 늘 함께 돌립니다. 구 뉴스
(`out/seoul_news/district_monthly.csv`)는 기사 원문 없이는 만들 수 없으므로, 여기서는 그 모듈을 불러와 `main()`의
문장을 같은 순서로 따라가되 특성 묶음을 '정형'(BASE) 하나로 줄입니다. 함수(panel, crossvalidate, clustering,
design, metrics, inference, decisions)는 모두 모듈의 것을 그대로 호출합니다. 빠지는 것은 `PARTIAL_SKIPPED`에 적습니다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline

PARTIAL_SKIPPED = {
    "feature_sets": "'논조'(BASE+TONE), '논조+토픽'(BASE+TONE+TOPICS) 모델 (14_gu24.py:324)",
    "rq2_block_ci.csv": "논조 대 정형 MAE 차이 구간 (14_gu24.py:330-331)",
    "permutation.csv": "논조+토픽 모델의 순열 중요도 (14_gu24.py:336-338)",
    "linear_diagnostics.csv, residuals.csv": "논조+토픽 선형회귀 진단 (14_gu24.py:334-335)",
    "backtest.png, segments.png": "논조·논조+토픽 예측이 있어야 그리는 그림 (14_gu24.py:366-367)",
    "decision.csv 의 논조·논조+토픽 전략 행": "decisions()에 넘기는 예측이 '정형' 하나뿐 (14_gu24.py:365)",
    "downside.csv, segments.csv 의 논조 열": "같은 이유",
    "train/test_quality.csv 의 TONE·TOPICS 행": "BASE와 목표 변수만 요약 (14_gu24.py:368-369)",
}
PLACEHOLDER_PANEL_COLUMNS_DROPPED = [
    "use_city",
    "tone_coverage",
    "tone_index_feature",
    "outlook_tone_index_feature",
    "topic_1_feature",
    "topic_2_feature",
    "topic_3_feature",
    "tone_missing",
]


def load_module(script: Path) -> ModuleType:
    """복사본을 모듈 이름 '14_gu24'로 불러옵니다. ROOT는 복사본 위치에서 정해집니다(14_gu24.py:26)."""
    spec = importlib.util.spec_from_file_location("14_gu24", script)
    module = importlib.util.module_from_spec(spec)
    sys.modules["14_gu24"] = module
    spec.loader.exec_module(module)
    return module


def run_partial(mod: ModuleType) -> dict:
    """14_gu24.main()의 문장을 같은 순서로 따라가되 특성 묶음은 '정형'만. 모듈 함수는 그대로 호출."""
    OUT, Y, BASE, MODELS = mod.OUT, mod.Y, mod.BASE, mod.MODELS
    OUT.mkdir(parents=True, exist_ok=True)
    p = mod.panel()
    # 자리 표시 구 뉴스 열은 값이 없으므로 저장본에서 뺍니다(원래 main은 p 전체를 저장).
    p.drop(columns=PLACEHOLDER_PANEL_COLUMNS_DROPPED).to_parquet(OUT / "panel.parquet", index=False)
    origin = p[p.ym <= "2024-09"].copy()
    lead_price = p.set_index(["gu", "origin"]).price
    future_key = pd.MultiIndex.from_arrays([origin.gu, origin.origin + 24], names=["gu", "origin"])
    check_y = 100 * (lead_price.reindex(future_key).to_numpy() / origin.price - 1)
    np.testing.assert_allclose(check_y, origin[Y], equal_nan=True)
    observed = origin.dropna(subset=[Y])
    qa = [
        ("완전성", "평가 가능한 기간에서 24개월 목표가 관측된 구·월", len(observed), len(origin)),
        (
            "유일성",
            "구·월 키 중복이 없는 행",
            int((~origin.duplicated(["gu", "ym"], keep=False)).sum()),
            len(origin),
        ),
        (
            "유효성",
            "매매 가격이 있는 행 중 양수인 행",
            int(origin.price.gt(0).sum()),
            origin.price.count(),
        ),
        (
            "일관성",
            "독립 달력 키 결합으로 목표를 재현한 유효 행",
            int(np.isclose(check_y, origin[Y]).sum()),
            len(observed),
        ),
        ("적시성", "신고일·최초 공표 스냅샷 부재로 실제 점수 산출 불가", np.nan, np.nan),
    ]
    quality = pd.DataFrame(qa, columns=["dimension", "definition", "numerator", "denominator"])
    quality["percent"] = 100 * quality.numerator / quality.denominator
    quality.to_csv(OUT / "quality.csv", index=False)
    labeled = p.dropna(subset=[Y])
    start = pd.Period("2022-01", "M")
    train = labeled[
        (labeled.origin <= pd.Period("2019-12", "M")) & (labeled.label_available < start)
    ]
    test = labeled[(labeled.origin >= start) & (labeled.ym <= "2024-09")].copy()
    assert train.label_available.max() < test.origin.min()
    assert not test.duplicated(["gu", "ym"]).any()
    # 14_gu24.py:306 은 len(test)==823 도 단언합니다(그 분석의 자료 기준). 여기서는 값만 기록합니다.
    cv, selected, interval = mod.crossvalidate(train)
    cv.to_csv(OUT / "cv.csv", index=False)
    groups, ks, stable = mod.clustering(train)
    groups.to_csv(OUT / "gu_clusters.csv")
    ks.to_csv(OUT / "cluster_k.csv", index=False)
    test["cluster"] = test.gu.map(groups.cluster)
    test["rate_regime"] = np.sign(test.rate_change).map({-1: "인하", 0: "동결", 1: "인상"})
    test["market_regime"] = np.where(
        test.ret6.isna(), "미상", np.where(test.ret6 >= 0, "직전상승", "직전하락")
    )
    summary, segments = [], []
    selected_preds = {}
    allpred = test[["gu", "ym", Y, "cluster", "rate_regime", "market_regime"]].copy()
    naive = {
        "과거평균": np.full(len(test), train[Y].mean()),
        "직전24개월지속": test.ret24past.fillna(train.ret24past.median()).to_numpy(),
        "무변동": np.zeros(len(test)),
    }
    for name, pred in naive.items():
        summary.append(dict(model=name, features="규칙", **mod.metrics(test[Y], pred)))
        allpred[name] = pred
    for name, constructor in MODELS.items():
        for label, cols in [("정형", BASE)]:
            xt = mod.design(train, cols, groups, stable)
            xv = mod.design(test, cols, groups, stable)
            model = make_pipeline(SimpleImputer(strategy="median"), constructor()).fit(xt, train[Y])
            pred = model.predict(xv)
            allpred[name + "_" + label] = pred
            if name == selected:
                selected_preds[label] = pred
            summary.append(dict(model=name, features=label, **mod.metrics(test[Y], pred)))
    allpred["lower80_base"] = selected_preds["정형"] + interval[0]
    allpred["upper80_base"] = selected_preds["정형"] + interval[1]
    allpred["in80"] = allpred[Y].between(allpred.lower80_base, allpred.upper80_base)
    risk = []
    for label, arr in selected_preds.items():
        flag = arr < 0
        event = test[Y].to_numpy() < 0
        tp = np.count_nonzero(flag & event)
        risk.append(
            dict(
                features=label,
                n=len(flag),
                declines=event.sum(),
                flagged=flag.sum(),
                hits=tp,
                false_alarm=np.count_nonzero(flag & ~event),
                missed=np.count_nonzero(~flag & event),
                precision=tp / flag.sum() if flag.any() else np.nan,
                recall=tp / event.sum(),
            )
        )
    pd.DataFrame(risk).to_csv(OUT / "downside.csv", index=False)
    for field in ["cluster", "rate_regime", "market_regime", "gu"]:
        for val, subset in test.groupby(field):
            ix = test.index.get_indexer(subset.index)
            row = dict(
                segment=field,
                value=val,
                n=len(ix),
                covered80_base=allpred.loc[subset.index, "in80"].mean(),
            )
            for label, arr in selected_preds.items():
                row[label] = mean_absolute_error(subset[Y], arr[ix])
            segments.append(row)
    for f, data in [("scores", summary), ("segments", segments)]:
        pd.DataFrame(data).to_csv(OUT / (f + ".csv"), index=False)
    allpred.to_csv(OUT / "predictions.csv", index=False)
    mod.inference(train, test, groups)
    mod.decisions(train, test, selected_preds)
    cols = BASE + [Y]
    for part, frame in [("train", train), ("test", test)]:
        frame[cols].describe().T.assign(missing=frame[cols].isna().sum()).to_csv(
            OUT / (part + "_quality.csv")
        )
    pd.DataFrame(
        [
            dict(
                selected=selected,
                train_start=train.ym.min(),
                train_end=train.ym.max(),
                n_train=len(train),
                test_start=test.ym.min(),
                test_end=test.ym.max(),
                n_test=len(test),
                stable=stable,
                covered80=allpred.in80.mean(),
                q10=interval[0],
                q90=interval[1],
            )
        ]
    ).to_csv(OUT / "run.csv", index=False)
    return dict(
        selected=selected,
        n_train=len(train),
        n_test=len(test),
        train_months=[train.ym.min(), train.ym.max(), int(train.ym.nunique())],
        test_months=[test.ym.min(), test.ym.max(), int(test.ym.nunique())],
        panel_months=[p.ym.min(), p.ym.max(), int(p.ym.nunique())],
        cluster_k=int(groups.cluster.nunique()),
        cluster_stable=bool(stable),
    )
