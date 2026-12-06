import hashlib
import json

import pandas as pd
import pytest

from housing_workbench.artifacts import load_bundle


def result_bundle(path, change=None, hashes=True):
    panel = pd.DataFrame(
        [
            {
                "gu_code": "11680",
                "gu": "강남구",
                "month": month,
                "price_per_m2": price,
                "jeonse_ratio": 0.6,
                "base_rate": 2,
                "trade_cnt": 10,
                "news_tone": None,
                "news_count": None,
                "missing_price": False,
            }
            for month, price in [("2020-01", 1000), ("2022-01", 1100)]
        ]
    )
    predictions = pd.DataFrame(
        [
            {
                "gu_code": "11680",
                "gu": "강남구",
                "month": "2020-01",
                "label_month": "2022-01",
                "model": "test",
                "feature_group": "B0",
                "horizon_months": 24,
                "y_true": 10,
                "y_pred": 12,
            }
        ]
    )
    metrics = pd.DataFrame(
        [
            {
                "model": "test",
                "feature_group": "B0",
                "horizon_months": 24,
                "mae_pp": 2,
                "rmse_pp": 2,
                "n_test": 1,
            }
        ]
    )
    if change:
        change(predictions, metrics)
    for name, frame in [
        ("district_month.csv", panel),
        ("predictions.csv", predictions),
        ("metrics.csv", metrics),
    ]:
        frame.to_csv(path / name, index=False)
    manifest = {"run_id": "integrity-test", "is_demo": True}
    if hashes:
        manifest["files_sha256"] = {
            name: hashlib.sha256((path / name).read_bytes()).hexdigest()
            for name in ("district_month.csv", "predictions.csv", "metrics.csv")
        }
    (path / "manifest.json").write_text(json.dumps(manifest))


def test_consistent_result_bundle_loads(tmp_path):
    result_bundle(tmp_path)
    assert len(load_bundle(tmp_path).predictions) == 1


def test_unlisted_optional_results_cannot_attach_themselves_to_current_run(tmp_path):
    result_bundle(tmp_path, hashes=False)
    with pytest.raises(ValueError, match="checksum"):
        load_bundle(tmp_path)


@pytest.mark.parametrize(
    "change,reason",
    [
        (lambda p, m: p.__setitem__("gu_code", "99999"), "패널"),
        (lambda p, m: p.__setitem__("y_true", 20), "정답"),
        (lambda p, m: m.__setitem__("model", "another-model"), "변수군"),
        (lambda p, m: m.__setitem__("n_test", 2), "표본 수"),
        (lambda p, m: m.__setitem__("mae_pp", 100), "MAE"),
    ],
)
def test_rehashed_but_inconsistent_results_are_rejected(tmp_path, change, reason):
    result_bundle(tmp_path, change)
    with pytest.raises(ValueError, match=reason):
        load_bundle(tmp_path)


def test_different_but_individually_valid_model_samples_cannot_be_compared(tmp_path):
    result_bundle(tmp_path)
    panel = pd.read_csv(tmp_path / "district_month.csv", dtype={"gu_code": str})
    extra = panel.copy()
    extra["month"] = ["2020-02", "2022-02"]
    extra["price_per_m2"] = [1200, 1320]
    pd.concat([panel, extra]).to_csv(tmp_path / "district_month.csv", index=False)
    predictions = pd.read_csv(tmp_path / "predictions.csv", dtype={"gu_code": str})
    other = predictions.copy()
    other["model"], other["month"], other["label_month"] = "other", "2020-02", "2022-02"
    pd.concat([predictions, other]).to_csv(tmp_path / "predictions.csv", index=False)
    metrics = pd.read_csv(tmp_path / "metrics.csv")
    other_metric = metrics.copy()
    other_metric["model"] = "other"
    pd.concat([metrics, other_metric]).to_csv(tmp_path / "metrics.csv", index=False)
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    for name in manifest["files_sha256"]:
        manifest["files_sha256"][name] = hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="같은 구·월"):
        load_bundle(tmp_path)


def test_result_horizon_is_bound_to_experiment_manifest(tmp_path):
    result_bundle(tmp_path)
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    manifest["experiment"] = {"horizon_months": 12, "evaluation_keys_sha256": "invalid"}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="manifest와 예측의 기간"):
        load_bundle(tmp_path)
