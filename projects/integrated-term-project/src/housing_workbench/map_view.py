"""Interactive Seoul district choropleth backed by the repository GeoJSON."""

from __future__ import annotations

import copy
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from housing_workbench.districts import DISTRICTS

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GEOJSON = ROOT / "assets/seoul_gu.geojson"
MAP_KEY = "seoul_gu_map"
PENDING_GU_KEY = "pending_map_gu"
NOTICE_KEY = "map_selection_notice"
LOW_TRADE_THRESHOLD = 5
METRICS = {
    "면적당 가격": ("price_per_m2", "만원/㎡"),
    "전세가율": ("jeonse_ratio", "%"),
    "거래 건수": ("trade_cnt", "건"),
}
METRIC_QUERY_KEY = {metric: label for label, (metric, _unit) in METRICS.items()}
STATUS_STYLES = {
    "missing": ([148, 163, 184, 220], "값 결측"),
    "low_trade": ([100, 116, 139, 220], "저거래(5건 미만)"),
    "no_data": ([226, 232, 240, 220], "해당 월 자료 없음"),
}


def load_geojson(path: str | Path = DEFAULT_GEOJSON) -> dict[str, Any] | None:
    """Load the checked-in district boundaries, or return None when unavailable."""
    asset = Path(path)
    if not asset.exists():
        return None
    try:
        payload = json.loads(asset.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if (
        not isinstance(payload, dict)
        or payload.get("type") != "FeatureCollection"
        or not isinstance(payload.get("features"), list)
    ):
        return None
    properties = [f.get("properties", {}) for f in payload["features"]]
    if len(properties) != 25 or {p.get("gu_code") for p in properties} != set(DISTRICTS):
        return None
    if any(DISTRICTS.get(p.get("gu_code")) != p.get("gu") for p in properties):
        return None
    return payload


def _metric_value(row: pd.Series, metric: str) -> float | None:
    value = row.get(metric)
    if pd.isna(value):
        return None
    numeric = float(value)
    return numeric * 100 if metric == "jeonse_ratio" else numeric


def _numeric_color(value: float, minimum: float, maximum: float) -> list[int]:
    position = 0.5 if minimum == maximum else (value - minimum) / (maximum - minimum)
    position = max(0.0, min(1.0, position))
    return [
        round(204 - 164 * position),
        round(251 - 133 * position),
        round(241 - 99 * position),
        225,
    ]


def _status(row: pd.Series | None, metric: str) -> str | None:
    if row is None:
        return "no_data"
    trade_count = row.get("trade_cnt")
    if pd.notna(trade_count) and float(trade_count) < LOW_TRADE_THRESHOLD:
        return "low_trade"
    if _metric_value(row, metric) is None:
        return "missing"
    return None


def build_map_features(
    geojson: Mapping[str, Any],
    panel: pd.DataFrame,
    *,
    month: str,
    metric: str,
    unit: str,
    selected_gu: str,
    data_basis: str,
) -> dict[str, Any]:
    """Join a monthly panel to all GeoJSON features with explicit missing semantics."""
    monthly = panel.loc[panel["month"].astype(str) == month].copy()
    rows = {str(row["gu_code"]): row for _, row in monthly.iterrows()}
    usable_values = [
        value
        for code in DISTRICTS
        if (row := rows.get(code)) is not None
        and _status(row, metric) is None
        and (value := _metric_value(row, metric)) is not None
    ]
    minimum = min(usable_values) if usable_values else 0.0
    maximum = max(usable_values) if usable_values else 1.0

    features: list[dict[str, Any]] = []
    for original in geojson.get("features", []):
        feature = copy.deepcopy(original)
        properties = feature.setdefault("properties", {})
        code = str(properties.get("gu_code", ""))
        gu = str(properties.get("gu", DISTRICTS.get(code, "알 수 없는 구")))
        row = rows.get(code)
        status = _status(row, metric)
        value = _metric_value(row, metric) if row is not None else None
        fill_color, status_label = (
            STATUS_STYLES[status]
            if status is not None
            else (_numeric_color(float(value), minimum, maximum), "표시 가능")
        )
        trade_count = row.get("trade_cnt") if row is not None else None
        properties.update(
            {
                "gu_code": code,
                "gu": gu,
                "metric_value": value,
                "value_label": "자료 없음" if value is None else f"{value:,.1f}",
                "unit": unit,
                "trade_count": None if pd.isna(trade_count) else int(trade_count),
                "status": status or "available",
                "status_label": status_label,
                "data_basis": data_basis,
                "fill_color": fill_color,
                "line_color": [15, 23, 42, 255] if gu == selected_gu else [255, 255, 255, 230],
                "line_width": 5 if gu == selected_gu else 1.5,
            }
        )
        # Flat fields are also exposed for the frontend tooltip template.
        feature.update(
            {
                key: properties[key]
                for key in (
                    "gu",
                    "value_label",
                    "unit",
                    "trade_count",
                    "status_label",
                    "data_basis",
                )
            }
        )
        features.append(feature)
    return {"type": "FeatureCollection", "features": features}


def district_from_selection(
    objects: Iterable[Mapping[str, Any]], available_districts: Sequence[str]
) -> tuple[str | None, str | None]:
    """Return a valid selected district or an explanatory notice."""
    selected = list(objects)
    if not selected:
        return None, None
    item = selected[-1]
    properties = item.get("properties") if isinstance(item.get("properties"), Mapping) else item
    gu = str(properties.get("gu", ""))
    if gu in available_districts:
        return gu, None
    display = gu or "선택한 구"
    return None, f"{display}는 현재 실행의 패널에 없어 선택할 수 없습니다."


def _selection_objects(state: Any) -> list[Mapping[str, Any]]:
    if isinstance(state, Mapping):
        selection = state.get("selection", {})
        if isinstance(selection, Mapping):
            points = selection.get("points")
            if isinstance(points, list):
                return [
                    {
                        "properties": {
                            "gu_code": point.get("location", ""),
                            "gu": DISTRICTS.get(str(point.get("location", "")), ""),
                        }
                    }
                    for point in points
                    if isinstance(point, Mapping) and str(point.get("location", "")) in DISTRICTS
                ]
            objects = selection.get("objects", [])
            if isinstance(objects, Mapping):
                return [
                    item
                    for layer in objects.values()
                    if isinstance(layer, list)
                    for item in layer
                    if isinstance(item, Mapping)
                ]
            return list(objects) if isinstance(objects, list) else []
    selection = getattr(state, "selection", None)
    objects = getattr(selection, "objects", None)
    return list(objects) if isinstance(objects, list) else []


def _on_map_select(available_districts: tuple[str, ...], map_key: str) -> None:
    gu, notice = district_from_selection(
        _selection_objects(st.session_state.get(map_key, {})), available_districts
    )
    if gu is not None:
        st.session_state[PENDING_GU_KEY] = gu
        st.query_params["gu"] = gu
        st.session_state.pop(NOTICE_KEY, None)
    elif notice:
        st.session_state[NOTICE_KEY] = notice


def _query_value(name: str) -> str | None:
    value = st.query_params.get(name)
    if isinstance(value, list):
        return str(value[-1]) if value else None
    return str(value) if value is not None else None


def _sync_map_query(metric_key: str, month_key: str) -> None:
    metric_label = st.session_state.get(metric_key)
    month = st.session_state.get(month_key)
    if metric_label in METRICS:
        st.query_params["map_metric"] = METRICS[str(metric_label)][0]
    if month is not None:
        st.query_params["map_month"] = str(month)


def _legend() -> None:
    st.markdown(
        """
        <div style="display:flex;gap:1rem;flex-wrap:wrap;font-size:.88rem;color:#475569">
          <span>▰ 낮음 → 진한 청록 높음</span>
          <span><span style="color:#94A3B8">■</span> 값 결측</span>
          <span><span style="color:#64748B">■</span> 저거래</span>
          <span><span style="color:#E2E8F0">■</span> 자료 없음</span>
          <span style="color:#0F172A">▣ 선택 구 테두리</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _map_table(feature_collection: Mapping[str, Any]) -> pd.DataFrame:
    rows = []
    for feature in feature_collection.get("features", []):
        properties = feature.get("properties", {})
        rows.append(
            {
                "구": properties.get("gu"),
                "값": properties.get("metric_value"),
                "단위": properties.get("unit"),
                "거래 건수": properties.get("trade_count"),
                "상태": properties.get("status_label"),
                "자료 구분": properties.get("data_basis"),
            }
        )
    return pd.DataFrame(rows).sort_values("구").reset_index(drop=True)


def render_district_map(
    panel: pd.DataFrame,
    *,
    selected_gu: str,
    selected_month: str,
    is_demo: bool,
    key_prefix: str,
) -> None:
    """Render a linked map and accessible table without network-backed tiles."""
    geojson = load_geojson()
    if geojson is None:
        st.info(
            "서울 자치구 경계 자산을 준비 중입니다. 구 선택과 데이터 표는 계속 사용할 수 있습니다."
        )
        return

    months = sorted(panel["month"].dropna().astype(str).unique().tolist())
    if not months:
        st.info("지도에 표시할 월별 패널이 없습니다.")
        return
    month_default = selected_month if selected_month in months else months[-1]
    requested_metric = _query_value("map_metric")
    metric_default = METRIC_QUERY_KEY.get(requested_metric or "", "면적당 가격")
    requested_month = _query_value("map_month")
    if requested_month in months:
        month_default = str(requested_month)
    metric_key = f"{key_prefix}_map_metric"
    month_key = f"{key_prefix}_map_month"
    controls = st.columns((1, 1))
    metric_label = controls[0].selectbox(
        "지도 지표",
        list(METRICS),
        index=list(METRICS).index(metric_default),
        key=metric_key,
        on_change=_sync_map_query,
        args=(metric_key, month_key),
    )
    month = controls[1].selectbox(
        "지도 기준 월",
        months,
        index=months.index(month_default),
        key=month_key,
        on_change=_sync_map_query,
        args=(metric_key, month_key),
    )
    if _query_value("map_metric") not in METRIC_QUERY_KEY:
        st.query_params["map_metric"] = METRICS[metric_label][0]
    if _query_value("map_month") not in months:
        st.query_params["map_month"] = month
    metric, unit = METRICS[metric_label]
    data_basis = "합성 예시" if is_demo else "저장된 실행 산출물"
    joined = build_map_features(
        geojson,
        panel,
        month=month,
        metric=metric,
        unit=unit,
        selected_gu=selected_gu,
        data_basis=data_basis,
    )
    map_key = f"{MAP_KEY}_{key_prefix}"
    figure = go.Figure()
    for status in ("no_data", "missing", "low_trade", "available"):
        records = [
            f["properties"] for f in joined["features"] if f["properties"]["status"] == status
        ]
        if not records:
            continue
        common = dict(
            geojson=joined,
            featureidkey="properties.gu_code",
            locations=[p["gu_code"] for p in records],
            customdata=[
                [p["gu"], p["value_label"], p["unit"], p["trade_count"], p["status_label"]]
                for p in records
            ],
            marker_line_color="#FFFFFF",
            marker_line_width=1.5,
            hovertemplate="<b>%{customdata[0]}</b><br>값: %{customdata[1]} %{customdata[2]}<br>거래: %{customdata[3]}건<br>%{customdata[4]}<extra></extra>",
        )
        if status == "available":
            figure.add_trace(
                go.Choropleth(
                    **common,
                    z=[p["metric_value"] for p in records],
                    colorscale=[[0, "#CCFBF1"], [1, "#28768E"]],
                    colorbar=dict(title=unit, thickness=12, len=0.65),
                )
            )
        else:
            color = STATUS_STYLES[status][0]
            css = f"rgb({color[0]},{color[1]},{color[2]})"
            figure.add_trace(
                go.Choropleth(
                    **common, z=[0] * len(records), colorscale=[[0, css], [1, css]], showscale=False
                )
            )
    selected = next(
        (p["properties"] for p in joined["features"] if p["properties"]["gu"] == selected_gu), None
    )
    if selected:
        figure.add_trace(
            go.Choropleth(
                geojson=joined,
                featureidkey="properties.gu_code",
                locations=[selected["gu_code"]],
                z=[0],
                colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                showscale=False,
                marker_line_color="#172033",
                marker_line_width=3.5,
                hoverinfo="skip",
            )
        )
    figure.update_geos(projection_type="mercator", fitbounds="locations", visible=False)
    figure.update_layout(
        height=520,
        margin=dict(l=0, r=0, t=0, b=0),
        clickmode="event+select",
        dragmode=False,
        paper_bgcolor="rgba(0,0,0,0)",
        geo_bgcolor="rgba(0,0,0,0)",
    )
    available = tuple(sorted(panel["gu"].dropna().astype(str).unique()))
    st.plotly_chart(
        figure,
        key=map_key,
        height=520,
        width="stretch",
        selection_mode="points",
        on_select=lambda: _on_map_select(available, map_key),
        alt=f"{month} 서울 25개 구 {metric_label} 지도. 아래 표에서 같은 값을 확인할 수 있습니다.",
        config={"displayModeBar": False},
    )
    if notice := st.session_state.pop(NOTICE_KEY, None):
        st.info(notice)
    _legend()
    st.caption(
        "경계: KOSTAT 2013 / southkorea·seoul-maps (Apache-2.0), 단순화 시각화용. 기준 연도에 따라 변하는 법적·측량 경계를 뜻하지 않습니다. 지도에는 실제 관측값만 표시하며 예측·매수 우열을 색으로 나타내지 않습니다."
    )
    with st.expander("지도 데이터 표 보기"):
        st.dataframe(_map_table(joined), hide_index=True, width="stretch")
