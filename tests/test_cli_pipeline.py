import json

import pandas as pd
import pytest
from test_panel import record
from test_validation import historical_panel

from housing_workbench.artifacts import load_bundle
from housing_workbench.cli import main


def test_raw_snapshots_to_web_bundle_without_network(tmp_path):
    paths = {}
    definitions = {
        "sale": ("molit-sale", [record()] * 5, {"gu_code": "11680", "contract_month": "202001"}),
        "rent": (
            "molit-rent",
            [record("rent")] * 5,
            {"gu_code": "11680", "contract_month": "202001"},
        ),
        "rates": (
            "ecos-base-rate",
            [{"month": "2020-01", "base_rate": 1.25, "unit": "연%"}],
            {"start": "202001", "end": "202001"},
        ),
    }
    for name, (source, rows, query) in definitions.items():
        path = tmp_path / f"{name}.json"
        path.write_text(
            json.dumps(
                {
                    "source": source,
                    "rows": rows,
                    "row_count": len(rows),
                    "query": query,
                    "is_demo": False,
                    "collected_at": "2026-11-26T00:00:00Z",
                }
            )
        )
        paths[name] = str(path)
    target = tmp_path / "bundle"
    assert (
        main(
            [
                "build-panel",
                "--sale",
                paths["sale"],
                "--rent",
                paths["rent"],
                "--rates",
                paths["rates"],
                "--start",
                "202001",
                "--end",
                "202001",
                "--run-id",
                "fixture-integration",
                "--output",
                str(target),
            ]
        )
        == 0
    )
    bundle = load_bundle(target)
    assert bundle.panel.iloc[0].price_per_m2 == 1000
    assert bundle.panel.iloc[0].jeonse_ratio == 0.5
    assert bundle.metrics.empty and bundle.predictions.empty
    assert len(bundle.manifest["inputs"]) == 3


def test_offline_training_bundle_has_traceable_predictions_and_checksum(tmp_path):
    pytest.importorskip("sklearn")
    pytest.importorskip("xgboost")
    csv = tmp_path / "panel.csv"
    historical_panel().to_csv(csv, index=False)
    parent, output = tmp_path / "parent", tmp_path / "trained"
    assert (
        main(
            [
                "import-panel",
                "--csv",
                str(csv),
                "--source",
                "독립 합성 테스트 fixture",
                "--run-id",
                "test-only-parent",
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
                "test-only-models",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    bundle = load_bundle(output)
    assert len(bundle.metrics) == 5
    assert len(bundle.predictions) == 5 * 12
    assert bundle.manifest["runtime"]["source_tree_sha256"]
    assert bundle.manifest["experiment"]["last_training_label_available_month"] < "2020-01"
    with (output / "metrics.csv").open("a") as file:
        file.write("\n")
    with pytest.raises(ValueError, match="checksum"):
        load_bundle(output)


def test_demo_mode_cannot_be_presented_as_real_training_results(tmp_path, capsys):
    from housing_workbench.artifacts import demo_bundle

    parent = tmp_path / "demo"
    parent.mkdir()
    demo = demo_bundle()
    demo.panel.to_csv(parent / "district_month.csv", index=False)
    (parent / "manifest.json").write_text(json.dumps(demo.manifest))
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
                "should-not-run",
                "--output",
                str(tmp_path / "output"),
            ]
        )
        == 1
    )
    assert "합성 예시" in capsys.readouterr().err
    assert not (tmp_path / "output").exists()


def test_rolling_cli_writes_auditable_folds_and_keeps_holdout_separate(tmp_path):
    pytest.importorskip("sklearn")
    pytest.importorskip("xgboost")
    import hashlib

    csv = tmp_path / "panel.csv"
    historical_panel(end="2026-10").to_csv(csv, index=False)
    parent, output = tmp_path / "parent", tmp_path / "trained"
    assert (
        main(
            [
                "import-panel",
                "--csv",
                str(csv),
                "--source",
                "테스트 전용 합성 fixture",
                "--run-id",
                "test-parent",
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
                "2022-01",
                "--test-end",
                "2024-10",
                "--rolling-folds",
                "5",
                "--run-id",
                "test-rolling",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    result = load_bundle(output)
    rolling = result.manifest["experiment"]["rolling_validation"]
    assert rolling["eligible_folds"] == 3
    assert result.predictions.month.min() == "2022-01"
    assert rolling["label_cutoff"] == "2021-12"
    audit = pd.read_csv(output / "rolling_audit/predictions.csv")
    assert audit.month.max() == "2019-11"
    for name, checksum in rolling["audit_files_sha256"].items():
        assert (
            hashlib.sha256((output / "rolling_audit" / name).read_bytes()).hexdigest() == checksum
        )
    assert all(row["folds"] == 3 for row in rolling["summary"])
    audit_path = output / "rolling_audit/metrics.csv"
    original = audit_path.read_bytes()
    audit_path.write_bytes(original + b"\n")
    with pytest.raises(ValueError, match="checksum"):
        load_bundle(output)
    audit_path.write_bytes(original)

    # Public bundles omit audit rows but retain checked summary arithmetic.
    import shutil

    public = tmp_path / "public"
    public.mkdir()
    for name in ("district_month.csv", "metrics.csv", "predictions.csv"):
        shutil.copyfile(output / name, public / name)
    result.manifest["experiment"]["rolling_validation"]["audit_included"] = False
    result.manifest["experiment"]["rolling_validation"].pop("audit_files_sha256")
    (public / "manifest.json").write_text(json.dumps(result.manifest))
    assert load_bundle(public).manifest["experiment"]["rolling_validation"]["eligible_folds"] == 3
    result.manifest["experiment"]["rolling_validation"]["summary"][0]["mae_pp"] += 1
    (public / "manifest.json").write_text(json.dumps(result.manifest))
    with pytest.raises(ValueError, match="합산 오차"):
        load_bundle(public)
