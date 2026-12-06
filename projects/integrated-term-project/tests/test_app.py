"""End-to-end smoke tests for the Streamlit workbench UI."""

import json
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

APP = Path(__file__).parents[1] / "app.py"


def _run_app() -> AppTest:
    app = AppTest.from_file(str(APP), default_timeout=15)
    app.run()
    assert not app.exception
    return app


def test_every_view_is_explicitly_demo_and_renders_without_error() -> None:
    app = _run_app()
    views = list(app.radio(key="nav_view").options)

    for view in views:
        app.radio(key="nav_view").set_value(view).run()
        assert not app.exception
        assert any("기능 확인용 예시 데이터" in message.value for message in app.markdown)


def test_filters_change_visible_data_and_keep_a_valid_period() -> None:
    app = _run_app()
    district = app.selectbox(key="filter_gu")
    original = district.value
    replacement = next(option for option in district.options if option != original)

    district.set_value(replacement).run()

    assert not app.exception
    assert app.selectbox(key="filter_gu").value == replacement
    assert app.selectbox(key="filter_start").value <= app.selectbox(key="filter_end").value
    assert app.query_params["gu"] == replacement


def test_invalid_shared_filters_fall_back_to_valid_values() -> None:
    app = AppTest.from_file(str(APP), default_timeout=15)
    app.query_params["view"] = "없는 화면"
    app.query_params["gu"] = "없는 구"
    app.query_params["start"] = "2099-12"
    app.query_params["end"] = "1990-01"

    app.run()

    assert not app.exception
    assert app.radio(key="nav_view").value == "개요"
    assert app.selectbox(key="filter_gu").value in app.selectbox(key="filter_gu").options
    assert app.selectbox(key="filter_start").value <= app.selectbox(key="filter_end").value
    assert app.query_params["view"] == "개요"


def test_stale_run_link_is_explained_before_using_current_run() -> None:
    app = AppTest.from_file(str(APP), default_timeout=15)
    app.query_params["run"] = "missing-run"
    app.run()

    assert not app.exception
    assert any("missing-run" in message.value for message in app.sidebar.warning)
    assert app.query_params["run"] == "demo-v1"


def test_experiment_view_does_not_invent_metrics() -> None:
    app = _run_app()
    app.radio(key="nav_view").set_value("실험 비교").run()

    assert not app.exception
    assert any("검증된 학습 결과가 아직 없습니다" in message.value for message in app.info)
    visible_text = " ".join(
        element.value for element in app.get("markdown") if isinstance(element.value, str)
    )
    assert "상승 확률" not in visible_text


def test_interest_fixture_matches_documented_prototype() -> None:
    app = _run_app()
    app.radio(key="nav_view").set_value("매수·전세 비교").run()

    assert not app.exception
    metric_values = {metric.label: metric.value for metric in app.metric}
    assert metric_values["매수대출 이자"] == "3,200만원"
    assert metric_values["전세대출 이자"] == "1,600만원"
    assert metric_values["이자 차이"] == "1,600만원"
    assert any("2.00%" in message.value for message in app.markdown)


def test_interest_inputs_round_trip_through_share_query() -> None:
    app = AppTest.from_file(str(APP), default_timeout=15)
    app.query_params["view"] = "매수·전세 비교"
    app.query_params["pp"] = "90000"
    app.query_params["dep"] = "65000"
    app.query_params["eq"] = "45000"
    app.query_params["pr"] = "3.8"
    app.query_params["rr"] = "4.2"
    app.run()

    assert not app.exception
    assert app.number_input(key="decision_purchase_price").value == 90_000
    assert app.number_input(key="decision_deposit").value == 65_000
    assert app.number_input(key="decision_equity").value == 45_000
    assert app.number_input(key="decision_purchase_rate").value == 3.8
    assert app.number_input(key="decision_rent_rate").value == 4.2

    app.number_input(key="decision_purchase_rate").set_value(3.5).run()
    assert app.query_params["pr"] == "3.5"


def test_invalid_interest_query_uses_documented_defaults() -> None:
    app = AppTest.from_file(str(APP), default_timeout=15)
    app.query_params["view"] = "매수·전세 비교"
    app.query_params["pp"] = "nan"
    app.query_params["dep"] = "-1"
    app.query_params["eq"] = "999999999999"
    app.query_params["pr"] = "inf"
    app.query_params["rr"] = "not-a-rate"
    app.run()

    assert not app.exception
    assert app.number_input(key="decision_purchase_price").value == 80_000
    assert app.number_input(key="decision_deposit").value == 60_000
    assert app.number_input(key="decision_equity").value == 40_000
    assert app.number_input(key="decision_purchase_rate").value == 4.0
    assert app.number_input(key="decision_rent_rate").value == 4.0


def test_methods_view_exposes_status_without_secret_values() -> None:
    app = _run_app()
    app.radio(key="nav_view").set_value("방법·자료").run()

    assert not app.exception
    text = " ".join(
        str(element.value) for kind in ("markdown", "caption") for element in app.get(kind)
    ).lower()
    assert "이 화면은 네트워크 요청을 실행하지 않습니다" in text
    assert "servicekey=" not in text
    assert "api_key=" not in text


def test_real_bundle_has_no_synthetic_claim_and_shows_last_observed_price_month(
    tmp_path: Path,
    monkeypatch,
) -> None:
    panel = pd.DataFrame(
        [
            {
                "gu_code": "11680",
                "gu": "강남구",
                "month": "2025-11",
                "price_per_m2": 2_100.0,
                "jeonse_ratio": 0.52,
                "base_rate": 2.5,
                "trade_cnt": 42,
                "news_tone": None,
                "news_count": None,
                "missing_price": False,
            },
            {
                "gu_code": "11680",
                "gu": "강남구",
                "month": "2025-12",
                "price_per_m2": None,
                "jeonse_ratio": 0.53,
                "base_rate": 2.5,
                "trade_cnt": 3,
                "news_tone": None,
                "news_count": None,
                "missing_price": True,
            },
        ]
    )
    panel.to_csv(tmp_path / "district_month.csv", index=False)
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {
                "run_id": "real-test-v1",
                "is_demo": False,
                "label": "검증용 실제 형식",
                "created_at": "2026-11-25",
                "source_names": ["테스트 수집본"],
                "runtime": {"api_key": "NESTED-SECRET-TEST"},
                "inputs": [{"token": "ARRAY-SECRET-TEST"}],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("HOUSING_ARTIFACT_DIR", str(tmp_path))

    app = AppTest.from_file(str(APP), default_timeout=15)
    app.run()

    assert not app.exception
    markdown = " ".join(message.value for message in app.markdown)
    assert "기능 확인용 예시 데이터" not in markdown
    assert "기능 확인용 시계열" not in markdown
    assert "생성일: 2026-11-25" in markdown
    assert "출처 기록: 테스트 수집본" in markdown
    assert "과거 시점 스냅샷을 재현했다는 의미는 아닙니다" in markdown
    observed_price = next(metric for metric in app.metric if "최근 관측 가격" in metric.label)
    assert observed_price.label == "최근 관측 가격 · 2025-11"
    assert observed_price.value == "2,100 만원/㎡"

    app.radio(key="nav_view").set_value("뉴스와 여론").run()
    assert not app.exception
    all_text = " ".join(
        message.value for kind in ("markdown", "warning", "info") for message in app.get(kind)
    )
    assert "합성 예시" not in all_text
    assert "선택한 기간에 저장된 뉴스 집계가 없습니다" in all_text
    app.radio(key="nav_view").set_value("방법·자료").run()
    assert not app.exception
    metadata_text = app.json[0].value
    assert "NESTED-SECRET-TEST" not in metadata_text
    assert "ARRAY-SECRET-TEST" not in metadata_text
    assert "REDACTED" in metadata_text
