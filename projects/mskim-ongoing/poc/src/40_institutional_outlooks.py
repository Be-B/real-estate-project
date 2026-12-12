"""기관 원문의 연간 전망 채점 및 서울 자치구 모델의 공개시점 기준 추가변수 시험."""
from datetime import datetime
from hashlib import file_digest
from importlib import import_module
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from sklearn.metrics import balanced_accuracy_score

direction = import_module("33_direction_classification")
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/datasets/institutional_outlooks"
OUT = ROOT / "out/institutional_outlooks"
INDEX_FILE = DATA / "originals/reb_202609.xlsx"
INDEX_HASH = "2578a6b967b9b99cba96c406e4928ce406c2c00b9a2fd013adf898229967aebd"
REGIONS = {"00000": "전국", "00001": "수도권", "11000": "서울", "00002": "지방"}
SERIES = {"000": "주택종합 매매가격지수", "001": "아파트 매매가격지수"}


def check_original(path, expected):
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"원본 해시 불일치: {path.name}")


def observed_returns():
    check_original(INDEX_FILE, INDEX_HASH)
    book = openpyxl.load_workbook(INDEX_FILE, data_only=True, read_only=True)
    rows = iter(book["지역별지수"].values)
    headers = next(rows)
    december = {v.year: j for j, v in enumerate(headers) if isinstance(v, datetime) and v.month == 12}
    annual = []
    for row in rows:
        area, housing, measure = row[5], row[7], row[9]
        if area not in REGIONS or housing not in SERIES or measure != "001":
            continue
        for year, j in december.items():
            if year - 1 in december:
                start, end = row[december[year - 1]], row[j]
                annual.append((REGIONS[area], SERIES[housing], year, 100 * (end / start - 1)))
    book.close()
    values = pd.DataFrame(annual, columns=["region", "series", "target_year", "actual_pct"])
    local = pd.read_csv(ROOT / "data/datasets/forecast_claims/official_annual.csv")
    real = local.rename(columns={"year": "target_year", "return_pct": "actual_pct"}).assign(
        region="서울", series="아파트 매매 실거래가격지수")
    return pd.concat([values, real[values.columns]], ignore_index=True)


def grade(docs, values):
    forecasts = pd.read_csv(DATA / "forecast_values.csv").merge(docs, validate="many_to_one", on="doc_id")
    assert not forecasts.duplicated(["doc_id", "series", "region"]).any()
    assert (pd.to_datetime(forecasts.posted).dt.year < forecasts.target_year).all()
    scored = forecasts.merge(values, how="left", on=["region", "series", "target_year"], validate="many_to_one")
    scored["status"] = np.select([scored.target_year.gt(2025), scored.actual_pct.isna()],
                                 ["연말 미도래", "서울 외 실거래가격지수 대조 제외"], default="평가")
    scored["direction_hit"] = np.sign(scored.forecast_pct).eq(np.sign(scored.actual_pct)).where(scored.status.eq("평가")).astype("boolean")
    scored["error_pp"] = scored.forecast_pct - scored.actual_pct
    return scored


def surveys(docs, values):
    survey = pd.read_csv(DATA / "survey_responses.csv").merge(docs, validate="many_to_one", on="doc_id")
    cols = ["strong_up", "some_up", "unchanged", "some_down", "strong_down"]
    assert survey[cols].sum(axis=1).sub(100).abs().le(.21).all()
    grouped = pd.DataFrame({"상승": survey.strong_up + survey.some_up, "보합": survey.unchanged,
                            "하락": survey.strong_down + survey.some_down}).round(1)
    survey["largest_group"] = grouped.apply(lambda row: "·".join(row.index[row == row.max()]), axis=1)
    survey["up_pct"] = grouped["상승"]
    survey["down_pct"] = grouped["하락"]
    survey["series"] = "주택종합 매매가격지수"
    return survey.merge(values, how="left", on=["region", "series", "target_year"], validate="many_to_one")


def backtest(scored):
    local = scored.loc[scored.organization.eq("주택산업연구원") & scored.series.eq(SERIES["000"]) &
                       scored.region.eq("서울"), ["posted", "doc_id", "target_year", "forecast_pct"]].copy()
    local["posted"] = pd.to_datetime(local.posted)
    panel = pd.read_parquet(ROOT / "out/direction/panel.parquet")
    months = pd.DataFrame({"ym": sorted(panel.ym.unique())})
    months["month_end"] = pd.PeriodIndex(months.ym, freq="M").to_timestamp(how="end")
    asof = pd.merge_asof(months, local.sort_values("posted"), left_on="month_end", right_on="posted")
    asof = asof.loc[asof.target_year.ge(asof.month_end.dt.year)].copy()
    assert asof.posted.le(asof.month_end).all()
    panel = panel.merge(asof[["ym", "doc_id", "forecast_pct"]], on="ym", validate="many_to_one")
    # Three held-out calendar years. Each pair has identical rows, training cutoffs and settings.
    predictions = []
    for h in direction.HORIZONS:
        y = f"up_{h}m"
        mature = f"label_available_{h}m"
        for year in (2023, 2024, 2025):
            start = f"{year}-01"
            train = panel.loc[panel[y].notna() & panel[mature].lt(start)]
            test = panel.loc[panel.common_test & panel.ym.str.startswith(str(year)) & panel[y].notna()]
            assert train.ym.max() < test.ym.min() and train[y].nunique() == 2
            pred = test[["gu", "ym", "doc_id", y]].rename(columns={y:"actual"}).assign(h=h)
            for label, features in [("contracts", direction.MARKET), ("plus_report", [*direction.MARKET, "forecast_pct"])]:
                prob = direction.estimate(train, test, features, "logit", train[y].astype(int))
                pred[label] = prob >= .5
            predictions.append(pred)
    pred = pd.concat(predictions, ignore_index=True)
    summary = []
    for h, group in pred.groupby("h"):
        summary.append(dict(h=h, rows=len(group), months=group.ym.nunique(), reports=group.doc_id.nunique(),
                            contracts=balanced_accuracy_score(group.actual.astype(int), group.contracts),
                            plus_report=balanced_accuracy_score(group.actual.astype(int), group.plus_report)))
    return asof, pred, pd.DataFrame(summary)


def main():
    docs = pd.read_csv(DATA / "documents.csv")
    assert docs.doc_id.is_unique
    for doc in docs.itertuples():
        check_original(DATA / doc.original, doc.sha256)
    values = observed_returns()
    scored = grade(docs, values)
    survey = surveys(docs, values)
    asof, pred, model = backtest(scored)
    OUT.mkdir(exist_ok=True, parents=True)
    for name, df in [("official_returns", values), ("annual_forecasts_scored", scored), ("survey_view", survey),
                     ("seoul_monthly_asof", asof), ("district_predictions", pred), ("district_scores", model)]:
        df.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")
    print(scored.status.value_counts().to_dict())
    print(model.to_string(index=False))


if __name__ == "__main__":
    main()
