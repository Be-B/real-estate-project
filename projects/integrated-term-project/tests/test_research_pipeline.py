import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from test_validation import historical_panel

from housing_workbench.artifacts import load_bundle
from housing_workbench.cli import main


def test_research_cli_loads_charts_and_rejects_report_tampering(tmp_path, monkeypatch):
    pytest.importorskip("sklearn")
    pytest.importorskip("statsmodels")
    pytest.importorskip("xgboost")
    source = tmp_path / "source.csv"
    historical_panel().to_csv(source, index=False)
    parent, trained, analyzed = (tmp_path / name for name in ("parent", "trained", "analyzed"))
    assert (
        main(
            [
                "import-panel",
                "--csv",
                str(source),
                "--source",
                "독립 테스트 fixture",
                "--run-id",
                "fixture-parent",
                "--output",
                str(parent),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "train",
                "--bundle",
                str(parent),
                "--test-start",
                "2020-01",
                "--test-end",
                "2020-06",
                "--run-id",
                "fixture-trained",
                "--output",
                str(trained),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "analyze",
                "--bundle",
                str(trained),
                "--run-id",
                "fixture-analysis",
                "--output",
                str(analyzed),
            ]
        )
        == 0
    )
    result = load_bundle(analyzed)
    assert not any("블록 CI" in item for item in result.manifest["not_implemented"])
    assert "rolling CV" in result.manifest["not_implemented"]
    assert not any(
        "블록 CI는 후속 단계" in note or "블록 CI 미수행" in note
        for note in result.manifest["experiment"]["limitations"]
    )
    assert result.research["diagnostics"]["rq1_news"]["status"] == "needs_news"
    assert result.research["clustering"]["status"] == "insufficient_data"
    from test_app import APP

    monkeypatch.setenv("HOUSING_ARTIFACT_DIR", str(analyzed))
    app = AppTest.from_file(str(APP), default_timeout=30)
    app.query_params["view"] = "분석 결과"
    app.run()
    assert not app.exception
    assert len(app.get("plotly_chart")) >= 3
    assert any(b.label == "연구 결과 JSON 내려받기" for b in app.get("download_button"))
    path = analyzed / "research.json"
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="checksum"):
        load_bundle(analyzed)


def test_partial_news_import_preserves_unknown_months_and_invalidates_old_models(tmp_path):
    source = tmp_path / "panel.csv"
    historical_panel().to_csv(source, index=False)
    parent, output = tmp_path / "parent", tmp_path / "news"
    assert (
        main(
            [
                "import-panel",
                "--csv",
                str(source),
                "--source",
                "테스트 fixture",
                "--run-id",
                "parent",
                "--output",
                str(parent),
            ]
        )
        == 0
    )
    news = tmp_path / "news.csv"
    pd.DataFrame(
        {
            "뉴스식별자": ["a1"],
            "일자": ["20140101"],
            "언론사": ["테스트신문"],
            "제목": ["강남구 집값 상승"],
        }
    ).to_csv(news, index=False)
    assert (
        main(
            [
                "import-news",
                "--bundle",
                str(parent),
                "--files",
                str(news),
                "--coverage-start",
                "2014-01",
                "--coverage-end",
                "2014-02",
                "--allow-unvalidated-direction",
                "--run-id",
                "partial",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    bundle = load_bundle(output)
    assert bundle.metrics.empty and bundle.predictions.empty
    assert bundle.panel.loc[bundle.panel.month.eq("2014-02"), "news_count"].eq(0).all()
    assert bundle.panel.loc[bundle.panel.month.eq("2014-03"), "news_count"].isna().all()
    assert not bundle.manifest["news"]["validated_direction_measure"]


def test_incomplete_news_cannot_activate_b1_and_ablation_uses_same_test_rows():
    pytest.importorskip("sklearn")
    from housing_workbench.experiments import run_holdout

    panel = historical_panel()
    panel.loc[panel.month.le("2014-03"), ["news_count", "news_tone"]] = [20, 0.5]
    metrics, _, context = run_holdout(
        panel,
        test_start="2020-01",
        test_end="2020-06",
        include_xgboost=False,
        feature_ablation=True,
    )
    assert set(context["features"]) == {"S0", "B0"}
    assert not context["news_coverage"]["b1_included"]
    assert metrics.n_test.eq(12).all()
