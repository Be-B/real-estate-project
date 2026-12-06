import io
import json

import pandas as pd
import pytest

from housing_workbench.artifacts import csv_for_download, demo_bundle, load_bundle, validate_panel


def test_demo_has_25_districts_explicit_label_and_no_invented_model_results():
    bundle = demo_bundle()
    assert bundle.manifest["is_demo"] is True
    assert bundle.panel.gu_code.nunique() == 25
    assert len(bundle.panel) == 25 * 48
    assert bundle.predictions.empty and bundle.metrics.empty
    validate_panel(bundle.panel)


def test_csv_carries_demo_provenance_and_guards_formula_text():
    bundle = demo_bundle()
    data = csv_for_download(pd.DataFrame({"note": ["=SUM(1,2)"]}), bundle)
    assert data.startswith(b"\xef\xbb\xbf")
    restored = pd.read_csv(io.BytesIO(data))
    assert restored.loc[0, "is_demo"]
    assert restored.loc[0, "run_id"] == "demo-v1"
    assert restored.loc[0, "note"].startswith("'=")
    assert restored.loc[0, "rate_unit"] == "%"


def test_invalid_artifact_directory_is_not_silently_replaced_by_demo(tmp_path):
    with pytest.raises(ValueError, match="manifest"):
        load_bundle(tmp_path)


def test_csv_boolean_false_is_not_treated_as_true(tmp_path):
    bundle = demo_bundle()
    (tmp_path / "manifest.json").write_text(json.dumps(bundle.manifest))
    bundle.panel.to_csv(tmp_path / "district_month.csv", index=False)
    restored = load_bundle(tmp_path)
    assert restored.panel.missing_price.sum() == bundle.panel.missing_price.sum()


def test_panel_duplicate_month_and_missing_flag_disagreement_rejected():
    panel = demo_bundle().panel
    with pytest.raises(ValueError, match="중복"):
        validate_panel(pd.concat([panel, panel.iloc[[0]]]))
    panel.loc[0, "missing_price"] = not panel.loc[0, "missing_price"]
    with pytest.raises(ValueError, match="일치"):
        validate_panel(panel)


def test_infinite_observations_rejected():
    panel = demo_bundle().panel
    panel.loc[1, "price_per_m2"] = float("inf")
    with pytest.raises(ValueError, match="무한대"):
        validate_panel(panel)
