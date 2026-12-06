import hashlib
import json

from streamlit.testing.v1 import AppTest
from test_app import APP

from housing_workbench.artifacts import demo_bundle
from housing_workbench.districts import DISTRICTS
from housing_workbench.map_view import (
    DEFAULT_GEOJSON,
    PENDING_GU_KEY,
    _on_map_select,
    _selection_objects,
    build_map_features,
    district_from_selection,
    load_geojson,
)


def test_map_asset_has_exactly_the_real_25_gu_codes_and_pinned_source():
    geo = load_geojson()
    assert geo is not None and len(geo["features"]) == 25
    assert {f["properties"]["gu_code"] for f in geo["features"]} == set(DISTRICTS)
    source = json.loads(DEFAULT_GEOJSON.with_suffix(".source.json").read_text())
    assert source["sha256"] == hashlib.sha256(DEFAULT_GEOJSON.read_bytes()).hexdigest()
    assert source["boundary_year"] == 2013


def test_missing_low_trade_and_absent_district_are_not_false_zero_prices():
    panel = demo_bundle().panel.loc[lambda p: p.month.eq("2022-01")].copy()
    panel.loc[panel.gu_code.eq("11680"), ["price_per_m2", "trade_cnt"]] = [float("nan"), 3]
    panel.loc[panel.gu_code.eq("11650"), "price_per_m2"] = float("nan")
    panel = panel.loc[~panel.gu_code.eq("11110")]
    geo = build_map_features(
        load_geojson(),
        panel,
        month="2022-01",
        metric="price_per_m2",
        unit="만원/㎡",
        selected_gu="강남구",
        data_basis="테스트 합성",
    )
    props = {f["properties"]["gu_code"]: f["properties"] for f in geo["features"]}
    assert props["11680"]["status"] == "low_trade"
    assert props["11650"]["status"] == "missing"
    assert props["11110"]["status"] == "no_data"
    assert props["11680"]["metric_value"] is None
    assert props["11680"]["line_width"] > props["11650"]["line_width"]


def test_plotly_district_selection_updates_pending_gu_and_query(monkeypatch):
    state = {"selection": {"points": [{"curve_number": 0, "point_index": 11, "location": "11440"}]}}
    assert district_from_selection(_selection_objects(state), ["마포구"])[0] == "마포구"
    session = {"map-test": state}
    query = {}
    monkeypatch.setattr("housing_workbench.map_view.st.session_state", session)
    monkeypatch.setattr("housing_workbench.map_view.st.query_params", query)
    _on_map_select(("강남구", "마포구"), "map-test")
    assert session[PENDING_GU_KEY] == query["gu"] == "마포구"
    assert district_from_selection([{"properties": {"gu": "마포구"}}], ["종로구"])[0] is None


def test_map_controls_share_state_and_linked_pending_selection_rerenders():
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    assert not app.exception
    app.selectbox(key="overview_map_metric").set_value("전세가율").run()
    assert not app.exception and app.query_params["map_metric"] == "jeonse_ratio"
    app.session_state[PENDING_GU_KEY] = "마포구"
    app.run()
    assert not app.exception
    assert app.selectbox(key="filter_gu").value == "마포구"
    assert app.query_params["gu"] == "마포구"
