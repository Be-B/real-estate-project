import json

import pytest

from housing_workbench.artifacts import demo_bundle, load_bundle
from housing_workbench.cli import main


def test_source_status_does_not_output_secrets(monkeypatch, capsys):
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", "PRIVATE-TEST-KEY")
    assert main(["sources", "--json"]) == 0
    output = capsys.readouterr().out
    assert "설정됨" in output
    assert "PRIVATE-TEST-KEY" not in output
    assert len(json.loads(output)) >= 5


def test_import_panel_round_trip_and_refuse_overwrite(tmp_path, capsys):
    csv = tmp_path / "input.csv"
    demo_bundle().panel.to_csv(csv, index=False)
    target = tmp_path / "bundle"
    args = [
        "import-panel",
        "--csv",
        str(csv),
        "--source",
        "테스트 합성값",
        "--run-id",
        "test-import",
        "--output",
        str(target),
        "--demo",
    ]
    assert main(args) == 0
    bundle = load_bundle(target)
    assert bundle.manifest["is_demo"] is True
    assert bundle.manifest["run_id"] == "test-import"
    assert len(bundle.panel) == 1200
    assert main(args) == 1
    assert "이미 있습니다" in capsys.readouterr().err
    with (target / "district_month.csv").open("a") as file:
        file.write("\n")
    with pytest.raises(ValueError, match="checksum"):
        load_bundle(target)
