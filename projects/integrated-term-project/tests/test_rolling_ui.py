from streamlit.testing.v1 import AppTest


def test_optional_rolling_diagnostic_is_labeled_and_downloadable():
    script = """
from housing_workbench.artifacts import demo_bundle
from housing_workbench.ui import _render_rolling_validation

rolling = {
    "method": "expanding-window; fixed settings; no hyperparameter selection",
    "reserved_test_start": "2022-01",
    "label_cutoff": "2021-12",
    "requested_folds": 5,
    "eligible_folds": 3,
    "validation_months": 6,
    "folds": [
        {"fold": 3, "start": "2018-07", "end": "2018-12", "n_train": 600, "n_test": 120, "train_months": 24, "test_months": 6}
    ],
    "skipped_folds": [
        {"fold": 1, "start": "2017-07", "end": "2017-12", "reason": "학습 월이 24개 미만"}
    ],
    "summary": [
        {"model": "과거 평균", "feature_group": "baseline", "horizon_months": 24, "mae_pp": 12.3, "rmse_pp": 15.4, "n_test": 360, "folds": 3, "fold_wins_against_mean": 0},
        {"model": "선형회귀", "feature_group": "B0", "horizon_months": 24, "mae_pp": 10.2, "rmse_pp": 13.1, "n_test": 360, "folds": 3, "fold_wins_against_mean": 2},
    ],
    "fold_metrics": [
        {"fold": 3, "model": "과거 평균", "feature_group": "baseline", "mae_pp": 12.3},
        {"fold": 3, "model": "선형회귀", "feature_group": "B0", "mae_pp": 10.2},
    ],
}
_render_rolling_validation(demo_bundle(), rolling)
"""
    app = AppTest.from_string(script, default_timeout=15).run()

    assert not app.exception
    text = " ".join(
        str(element.value)
        for kind in ("subheader", "info", "warning", "caption", "markdown")
        for element in app.get(kind)
    )
    assert "학습 구간 반복 검증" in text
    assert "요청 5회 중 3회" in text
    assert "미열람 시험 검증이 아니며" in text
    assert "서로 독립인 표본" in text
    assert "신뢰구간·유의차·최종 모델 선정" in text
    assert len(app.dataframe) == 4
    assert len(app.get("plotly_chart")) == 1
    assert app.get("download_button")[0].label == "반복 검증 요약 CSV 내려받기"


def test_rolling_diagnostic_handles_empty_summary_without_error():
    script = """
from housing_workbench.artifacts import demo_bundle
from housing_workbench.ui import _render_rolling_validation
_render_rolling_validation(
    demo_bundle(),
    {"reserved_test_start": "2022-01", "label_cutoff": "2021-12", "requested_folds": 5, "eligible_folds": 0, "validation_months": 6},
)
"""
    app = AppTest.from_string(script, default_timeout=15).run()

    assert not app.exception
    assert any("표시할 반복 검증 요약이 없습니다" in message.value for message in app.info)
    assert not app.get("download_button")
