"""검증된 산출물 로드와 명시적 합성 데모. 접속 시 수집·학습하지 않는다."""

import hashlib
import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from housing_workbench.districts import DISTRICTS

ROOT = Path(__file__).resolve().parents[2]
PANEL_COLUMNS = [
    "gu_code",
    "gu",
    "month",
    "price_per_m2",
    "jeonse_ratio",
    "base_rate",
    "trade_cnt",
    "news_tone",
    "news_count",
    "missing_price",
]


@dataclass
class Bundle:
    panel: pd.DataFrame
    predictions: pd.DataFrame
    metrics: pd.DataFrame
    manifest: dict
    research: dict = field(default_factory=dict)


def demo_bundle() -> Bundle:
    """Deterministic curves for UI interaction only; no observed data or model results."""
    rows = []
    for i, (code, name) in enumerate(DISTRICTS.items()):
        for t, month in enumerate(pd.period_range("2022-01", "2025-12", freq="M")):
            trades = 4 if (t + i) % 31 == 0 else 25 + (i * 7 + t * 3) % 140
            missing = trades < 5
            rows.append(
                {
                    "gu_code": code,
                    "gu": name,
                    "month": str(month),
                    "price_per_m2": None
                    if missing
                    else round(650 + i * 22 + t * 1.8 + 40 * math.sin(t / 6 + i / 4), 2),
                    "jeonse_ratio": round(0.52 + 0.06 * math.sin(t / 8 + i / 3), 4),
                    "base_rate": round(2.6 + 0.6 * math.sin(t / 10), 2),
                    "trade_cnt": trades,
                    "news_tone": round(0.55 * math.sin(t / 5 + i / 3), 3),
                    "news_count": 8 + (i * 3 + t * 2) % 80,
                    "missing_price": missing,
                }
            )
    return Bundle(
        pd.DataFrame(rows),
        pd.DataFrame(),
        pd.DataFrame(),
        {
            "run_id": "demo-v1",
            "is_demo": True,
            "label": "기능 확인용 합성 예시",
            "created_at": "2026-11-26",
            "source_names": ["실측 자료 없음: 수식으로 생성한 합성 예시"],
            "notice": "가격·금리·뉴스 모두 합성값이며 모델 학습·투자 판단 결과가 아닙니다.",
            "price_unit": "만원/㎡",
            "ratio_unit": "0..1",
            "rate_unit": "%",
        },
    )


def validate_panel(frame: pd.DataFrame) -> pd.DataFrame:
    missing = set(PANEL_COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError("패널 필수 열 누락: " + ", ".join(sorted(missing)))
    if frame.empty:
        raise ValueError("패널에 표시할 행이 없습니다.")
    frame = frame.copy()
    frame["gu_code"] = frame["gu_code"].astype(str)
    if not frame["gu_code"].isin(DISTRICTS).all():
        raise ValueError("서울 구 코드가 아닌 값이 있습니다.")
    if not frame["gu"].eq(frame["gu_code"].map(DISTRICTS)).all():
        raise ValueError("구 이름과 코드가 일치하지 않습니다.")
    if not frame["month"].astype(str).str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
        raise ValueError("월은 YYYY-MM 형식이어야 합니다.")
    if frame.duplicated(["gu_code", "month"]).any():
        raise ValueError("구·월 키가 중복되었습니다.")
    for col in PANEL_COLUMNS[3:-1]:
        try:
            frame[col] = pd.to_numeric(frame[col], errors="raise")
        except (ValueError, TypeError) as error:
            raise ValueError(f"{col} 열에 숫자가 아닌 값이 있습니다.") from error
        if frame[col].dropna().isin([float("inf"), -float("inf")]).any():
            raise ValueError(f"{col} 열의 무한대는 허용하지 않습니다.")
    if (frame["price_per_m2"].dropna() <= 0).any():
        raise ValueError("관측 가격은 양수여야 합니다.")
    if not frame["jeonse_ratio"].dropna().between(0, 2).all():
        raise ValueError("전세가율은 0..2 범위의 비율이어야 합니다.")
    if not frame["news_tone"].dropna().between(-1, 1).all():
        raise ValueError("뉴스 논조는 -1..1 범위여야 합니다.")
    for col in ("trade_cnt", "news_count"):
        values = frame[col].dropna()
        if (values < 0).any() or (values % 1 != 0).any():
            raise ValueError(f"{col}는 0 이상의 정수 또는 결측이어야 합니다.")
    # Do not use astype(bool) on CSV strings: bool('False') is True.
    flags = frame["missing_price"].astype(str).str.lower().map({"true": True, "false": False})
    if flags.isna().any():
        raise ValueError("missing_price는 true/false여야 합니다.")
    if not flags.eq(frame["price_per_m2"].isna()).all():
        raise ValueError("가격 결측값과 결측 표시가 일치하지 않습니다.")
    frame["missing_price"] = flags
    return frame.sort_values(["gu_code", "month"]).reset_index(drop=True)


def load_bundle(directory: str | Path | None = None) -> Bundle:
    selected = directory or os.environ.get("HOUSING_ARTIFACT_DIR")
    if selected is None and os.environ.get("HOUSING_DEMO", "").lower() in ("1", "true"):
        return demo_bundle()
    default = ROOT / "public_artifacts/current"
    if selected is None and not default.exists():
        return demo_bundle()
    path = Path(selected) if selected is not None else default
    try:
        manifest = json.loads((path / "manifest.json").read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("manifest.json을 읽을 수 없습니다.") from error
    if not isinstance(manifest, dict) or not isinstance(manifest.get("is_demo"), bool):
        raise ValueError("manifest에 명시적 is_demo가 필요합니다.")
    if not isinstance(manifest.get("run_id"), str) or not manifest["run_id"].strip():
        raise ValueError("manifest에 run_id가 필요합니다.")
    try:
        hashes = manifest.get("files_sha256", {})
        allowed_files = {"district_month.csv", "predictions.csv", "metrics.csv", "research.json"}
        if not isinstance(hashes, dict) or not set(hashes) <= allowed_files:
            raise ValueError("manifest의 산출물 checksum 목록이 유효하지 않습니다.")
        for name, expected in hashes.items():
            if hashlib.sha256((path / name).read_bytes()).hexdigest() != expected:
                raise ValueError(f"{name} checksum이 manifest와 다릅니다.")
        result_files = ["predictions.csv", "metrics.csv"]
        presence = [(path / name).exists() for name in result_files]
        if any(presence) and (not all(presence) or not set(result_files) <= set(hashes)):
            raise ValueError(
                "모델 결과는 predictions.csv·metrics.csv와 각각의 checksum이 함께 있어야 합니다."
            )
        expected_hash = manifest.get("panel_sha256")
        if expected_hash is not None and (
            not isinstance(expected_hash, str)
            or hashlib.sha256((path / "district_month.csv").read_bytes()).hexdigest()
            != expected_hash
        ):
            raise ValueError("패널 파일 checksum이 manifest와 다릅니다.")
        panel = validate_panel(pd.read_csv(path / "district_month.csv", dtype={"gu_code": str}))
        optional = [
            pd.read_csv(path / name, dtype={"gu_code": str})
            if (path / name).exists()
            else pd.DataFrame()
            for name in ("predictions.csv", "metrics.csv")
        ]
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise ValueError("산출물 CSV를 읽을 수 없습니다.") from error
    if any(presence):
        _validate_results(panel, optional[0], optional[1], manifest)
    _validate_rolling_report(path, panel, manifest)
    research = {}
    report_file = path / "research.json"
    if report_file.exists() != ("research.json" in hashes):
        raise ValueError("연구 결과 파일과 checksum이 함께 있어야 합니다.")
    if report_file.exists():
        try:
            research = json.loads(report_file.read_text())
            if (
                research["schema_version"] != 1
                or research["panel_sha256"]
                != hashlib.sha256((path / "district_month.csv").read_bytes()).hexdigest()
            ):
                raise ValueError("연구 결과가 현재 패널과 일치하지 않습니다.")
            if optional[1].empty or research["training_end"] != str(optional[1]["train_end"].max()):
                raise ValueError("연구 결과의 학습 기간이 현재 실험을 벗어납니다.")
        except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
            raise ValueError("연구 결과 파일 형식이 유효하지 않습니다.") from error
    return Bundle(panel, optional[0], optional[1], manifest, research)


def _validate_rolling_report(path: Path, panel: pd.DataFrame, manifest: dict) -> None:
    """Verify summary arithmetic, and audit forecasts when included locally."""
    rolling = manifest.get("experiment", {}).get("rolling_validation")
    if rolling is None:
        return
    if not isinstance(rolling, dict):
        raise ValueError("반복 검증 메타데이터가 유효하지 않습니다.")
    try:
        windows = rolling["folds"]
        ids = {window["fold"] for window in windows}
        contexts = {context["fold"]: context for context in rolling["fold_contexts"]}
        if (
            len(ids) < 2
            or len(ids) != len(windows)
            or set(contexts) != ids
            or len(ids) != rolling["eligible_folds"]
        ):
            raise ValueError("반복 검증 회차 목록이 일치하지 않습니다.")
        metrics = pd.DataFrame(rolling["fold_metrics"])
        summary = pd.DataFrame(rolling["summary"])
        pairs = ["model", "feature_group"]
        numeric = metrics[["mae_pp", "rmse_pp", "n_test"]].apply(pd.to_numeric, errors="coerce")
        if (
            numeric.isna().any().any()
            or not numeric.map(math.isfinite).all().all()
            or numeric.lt(0).any().any()
            or numeric.n_test.le(0).any()
            or numeric.n_test.mod(1).ne(0).any()
        ):
            raise ValueError("반복 검증 지표는 유한한 오차와 양의 정수 표본 수여야 합니다.")
        if (
            metrics.empty
            or summary.empty
            or metrics.duplicated(["fold", *pairs]).any()
            or summary.duplicated(pairs).any()
        ):
            raise ValueError("반복 검증 지표가 비어 있거나 중복되었습니다.")
        if set(metrics.fold) != ids:
            raise ValueError("반복 검증 지표의 회차가 일치하지 않습니다.")
        for window in windows:
            context = contexts[window["fold"]]
            rows = metrics.loc[metrics.fold.eq(window["fold"])]
            label_end = (
                pd.Period(window["end"], freq="M")
                + rolling["horizon_months"]
                + rolling["reporting_lag_months_assumed"]
            )
            if (
                not rows.n_test.eq(window["n_test"]).all()
                or context["last_training_label_available_month"] >= window["start"]
                or str(label_end) > rolling["label_cutoff"]
                or rolling["label_cutoff"] >= rolling["reserved_test_start"]
            ):
                raise ValueError("반복 검증의 표본 수·라벨 성숙도·시험 경계가 일치하지 않습니다.")
        expected_pairs = {pair for pair, rows in metrics.groupby(pairs) if set(rows.fold) == ids}
        if set(map(tuple, summary[pairs].to_numpy())) != expected_pairs:
            raise ValueError("반복 검증 합산 모델 목록이 일치하지 않습니다.")
        baseline = metrics.loc[metrics.model.eq("과거 평균")].set_index("fold").mae_pp
        if set(baseline.index) != ids or baseline.index.duplicated().any():
            raise ValueError("반복 검증의 과거 평균 기준선이 필요합니다.")
        for _, row in summary.iterrows():
            group = metrics.loc[
                metrics.model.eq(row.model) & metrics.feature_group.eq(row.feature_group)
            ]
            n = group.n_test.sum()
            if n <= 0 or row.n_test != n or row.folds != len(ids):
                raise ValueError("반복 검증 합산 표본 수가 일치하지 않습니다.")
            mae = (group.mae_pp * group.n_test).sum() / n
            rmse = ((group.rmse_pp.pow(2) * group.n_test).sum() / n) ** 0.5
            wins = int(group.set_index("fold").mae_pp.lt(baseline).sum())
            if (
                not math.isclose(row.mae_pp, mae, rel_tol=1e-6, abs_tol=1e-6)
                or not math.isclose(row.rmse_pp, rmse, rel_tol=1e-6, abs_tol=1e-6)
                or row.fold_wins_against_mean != wins
            ):
                raise ValueError("반복 검증 합산 오차가 회차별 지표와 다릅니다.")
        audit = path / "rolling_audit"
        included = rolling.get("audit_included", bool(rolling.get("audit_files_sha256")))
        if not isinstance(included, bool):
            raise ValueError("반복 검증 audit 포함 여부가 유효하지 않습니다.")
        if not included:
            if audit.exists() or rolling.get("audit_files_sha256"):
                raise ValueError("반복 검증 audit 포함 표시와 파일이 다릅니다.")
            return
        hashes = rolling["audit_files_sha256"]
        if set(hashes) != {"metrics.csv", "predictions.csv"}:
            raise ValueError("반복 검증 audit checksum 목록이 유효하지 않습니다.")
        for name, expected in hashes.items():
            if hashlib.sha256((audit / name).read_bytes()).hexdigest() != expected:
                raise ValueError("반복 검증 audit checksum이 다릅니다.")
        audit_metrics = pd.read_csv(audit / "metrics.csv")
        predictions = pd.read_csv(audit / "predictions.csv", dtype={"gu_code": str})
        if set(predictions.fold) != ids or set(audit_metrics.fold) != ids:
            raise ValueError("반복 검증 audit 회차가 다릅니다.")
        compare = ["fold", *pairs, "mae_pp", "rmse_pp", "n_test"]
        pd.testing.assert_frame_equal(
            metrics[compare].sort_values(compare[:3]).reset_index(drop=True),
            audit_metrics[compare].sort_values(compare[:3]).reset_index(drop=True),
            check_dtype=False,
            atol=1e-6,
            rtol=1e-6,
        )
        for fold, context in contexts.items():
            _validate_results(
                panel,
                predictions.loc[predictions.fold.eq(fold)],
                audit_metrics.loc[audit_metrics.fold.eq(fold)],
                {"experiment": context},
            )
    except (
        KeyError,
        TypeError,
        AttributeError,
        AssertionError,
        OSError,
        pd.errors.ParserError,
        pd.errors.EmptyDataError,
    ) as error:
        raise ValueError("반복 검증 요약 또는 audit 파일을 검증할 수 없습니다.") from error


def _validate_results(
    panel: pd.DataFrame,
    predictions: pd.DataFrame,
    metrics: pd.DataFrame,
    manifest: dict | None = None,
) -> None:
    pred_columns = {
        "gu_code",
        "gu",
        "month",
        "label_month",
        "model",
        "feature_group",
        "horizon_months",
        "y_true",
        "y_pred",
    }
    metric_columns = {"model", "feature_group", "horizon_months", "mae_pp", "rmse_pp", "n_test"}
    if (
        not pred_columns <= set(predictions)
        or not metric_columns <= set(metrics)
        or predictions.empty
        or metrics.empty
    ):
        raise ValueError("모델 결과 CSV의 필수 열과 행이 필요합니다.")
    pairs = ["model", "feature_group"]
    if predictions[pairs].isna().any().any() or metrics[pairs].isna().any().any():
        raise ValueError("모델·변수군이 누락되었습니다.")
    if (
        metrics.duplicated(pairs).any()
        or predictions.duplicated([*pairs, "gu_code", "month", "horizon_months"]).any()
    ):
        raise ValueError("모델 결과 키가 중복되었습니다.")
    if set(map(tuple, metrics[pairs].to_numpy())) != set(map(tuple, predictions[pairs].to_numpy())):
        raise ValueError("성능표와 예측의 모델·변수군이 다릅니다.")
    horizons = pd.to_numeric(predictions.horizon_months, errors="coerce")
    if not horizons.isin([6, 12, 24]).all():
        raise ValueError("결과의 예측 기간을 확인하세요.")
    if horizons.nunique() != 1:
        raise ValueError("비교 결과는 하나의 예측 기간을 사용해야 합니다.")
    canonical = None
    key_columns = ["gu_code", "month", "label_month", "horizon_months"]
    for _, sample in predictions.groupby(pairs):
        keys = set(map(tuple, sample[key_columns].to_numpy()))
        if canonical is not None and keys != canonical:
            raise ValueError("모든 비교 모델은 같은 구·월 평가 표본을 사용해야 합니다.")
        canonical = keys
    experiment = (manifest or {}).get("experiment", {})
    if experiment:
        if experiment.get("horizon_months") != int(horizons.iloc[0]):
            raise ValueError("manifest와 예측의 기간이 다릅니다.")
        keys = predictions[["gu_code", "month"]].drop_duplicates().sort_values(["gu_code", "month"])
        digest = hashlib.sha256(keys.to_csv(index=False).encode()).hexdigest()
        if experiment.get("evaluation_keys_sha256") != digest:
            raise ValueError("manifest의 평가 표본 checksum이 예측과 다릅니다.")
    index = pd.MultiIndex.from_frame(predictions[["gu_code", "month"]])
    panel_index = pd.MultiIndex.from_frame(panel[["gu_code", "month"]])
    if (
        not index.isin(panel_index).all()
        or not predictions.gu.eq(predictions.gu_code.map(DISTRICTS)).all()
    ):
        raise ValueError("예측 구·월이 패널과 일치하지 않습니다.")
    for name in ("y_true", "y_pred"):
        values = pd.to_numeric(predictions[name], errors="coerce")
        if values.isna().any() or values.isin([float("inf"), -float("inf")]).any():
            raise ValueError("예측과 정답은 유한한 숫자여야 합니다.")
    prices = panel.set_index(["gu_code", "month"]).price_per_m2
    future_months = [
        str(pd.Period(month, freq="M") + int(h))
        for month, h in zip(predictions.month, horizons, strict=True)
    ]
    if predictions.label_month.tolist() != future_months:
        raise ValueError("라벨 월과 예측 기간이 일치하지 않습니다.")
    future_index = pd.MultiIndex.from_arrays([predictions.gu_code, future_months])
    targets = 100 * (prices.reindex(future_index).to_numpy() / prices.reindex(index).to_numpy() - 1)
    if not all(
        math.isfinite(target)
        and math.isclose(float(actual), float(target), rel_tol=1e-6, abs_tol=1e-6)
        for actual, target in zip(predictions.y_true, targets, strict=True)
    ):
        raise ValueError("예측 정답이 패널의 달력 월 가격과 일치하지 않습니다.")
    for _, row in metrics.iterrows():
        sample = predictions.loc[
            predictions.model.eq(row.model) & predictions.feature_group.eq(row.feature_group)
        ]
        if row.n_test != len(sample) or not sample.horizon_months.eq(row.horizon_months).all():
            raise ValueError("성능표의 표본 수·예측 기간이 예측 행과 다릅니다.")
        errors = pd.to_numeric(sample.y_pred) - pd.to_numeric(sample.y_true)
        mae, rmse = float(errors.abs().mean()), float((errors.pow(2).mean()) ** 0.5)
        if not math.isclose(float(row.mae_pp), mae, rel_tol=1e-6, abs_tol=1e-6) or not math.isclose(
            float(row.rmse_pp), rmse, rel_tol=1e-6, abs_tol=1e-6
        ):
            raise ValueError("성능표의 MAE·RMSE가 저장된 예측과 일치하지 않습니다.")


def csv_for_download(frame: pd.DataFrame, bundle: Bundle) -> bytes:
    exported = frame.copy()
    for col, value in {
        "is_demo": bundle.manifest["is_demo"],
        "run_id": bundle.manifest["run_id"],
        "price_unit": "만원/㎡",
        "ratio_unit": "0..1",
        "rate_unit": "%",
        "return_unit": "% (변동률), %p (예측 오차)",
        "data_notice": "합성 예시: 실제 관측·학습 결과 아님"
        if bundle.manifest["is_demo"]
        else "출처와 실행 manifest를 함께 확인하세요",
    }.items():
        exported[col] = value
    # Exported text must not become a spreadsheet formula when opened in Excel.
    for col in exported.select_dtypes(include=["object", "str"]).columns:
        exported[col] = exported[col].map(
            lambda value: (
                "'" + value
                if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r"))
                else value
            )
        )
    return exported.to_csv(index=False).encode("utf-8-sig")
