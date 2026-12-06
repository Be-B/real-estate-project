"""Read-only Streamlit UI for the housing research workbench."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, is_dataclass
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from housing_workbench.artifacts import Bundle, csv_for_download, load_bundle
from housing_workbench.decision import compare_interest
from housing_workbench.map_view import PENDING_GU_KEY, render_district_map
from housing_workbench.metadata import public_metadata
from housing_workbench.research_ui import render_research
from housing_workbench.scenario_ui import render_scenario
from housing_workbench.sources import source_status

NAV_ITEMS = (
    "개요",
    "데이터 탐색",
    "뉴스와 여론",
    "실험 비교",
    "분석 결과",
    "매수·전세 비교",
    "방법·자료",
)
DEFAULT_VIEW = NAV_ITEMS[0]
DEMO_NOTICE = (
    "기능 확인용 예시 데이터입니다. 실제 실거래·뉴스를 수집하거나 학습한 결과가 아니며, "
    "투자 판단에 사용할 수 없습니다."
)
TEAL = "#0F766E"
NAVY = "#172033"
AMBER = "#92400E"


def _query_value(name: str) -> str | None:
    value = st.query_params.get(name)
    if isinstance(value, list):
        return str(value[-1]) if value else None
    return str(value) if value is not None else None


def _allowed(value: str | None, choices: Sequence[str], fallback: str) -> str:
    return value if value in choices else fallback


def _set_query_params(**values: str) -> None:
    for name, value in values.items():
        if _query_value(name) != value:
            st.query_params[name] = value


def _query_int(name: str, fallback: int, minimum: int, maximum: int) -> int:
    try:
        value = int(_query_value(name) or "")
    except ValueError:
        return fallback
    return value if minimum <= value <= maximum else fallback


def _query_float(name: str, fallback: float, minimum: float, maximum: float) -> float:
    try:
        value = float(_query_value(name) or "")
    except ValueError:
        return fallback
    return value if math.isfinite(value) and minimum <= value <= maximum else fallback


def _style_page() -> None:
    st.markdown(
        """
        <style>
        [data-testid="stAppViewContainer"] { color: #172033; }
        [data-testid="stSidebar"] { border-right: 1px solid #CBD5E1; }
        [data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #D8E0E7;
            border-radius: 8px;
            padding: 0.8rem 1rem;
        }
        .block-container { max-width: 1240px; padding-top: 5rem; }
        .workbench-kicker { color: #0F766E; font-weight: 700; margin-bottom: 0.2rem; }
        .workbench-caption { color: #4B5563; max-width: 76ch; }
        .demo-banner {
            background: #FFF7ED;
            border: 1px solid #F0C88A;
            border-left: 5px solid #92400E;
            border-radius: 8px;
            color: #713F12;
            padding: 0.75rem 1rem;
            margin: 0.75rem 0 1.25rem;
        }
        .evidence-note {
            border-left: 4px solid #0F766E;
            background: #ECFDF5;
            border-radius: 0 8px 8px 0;
            padding: 0.65rem 0.9rem;
            margin: 0.8rem 0;
        }
        @media (max-width: 700px) {
            .block-container { padding: 4.5rem 0.8rem 1.1rem; }
            h1 { font-size: 1.8rem !important; }
        }
        @media (prefers-reduced-motion: reduce) {
            * { scroll-behavior: auto !important; transition: none !important; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _page_header(title: str, description: str, bundle: Bundle) -> None:
    st.markdown(
        '<div class="workbench-kicker">서울 주거 의사결정 워크벤치</div>',
        unsafe_allow_html=True,
    )
    st.title(title)
    st.markdown(f'<p class="workbench-caption">{description}</p>', unsafe_allow_html=True)
    if bool(bundle.manifest.get("is_demo", False)):
        st.markdown(
            f'<div class="demo-banner"><strong>예시 모드</strong><br>{DEMO_NOTICE}</div>',
            unsafe_allow_html=True,
        )


def _sidebar(bundle: Bundle) -> tuple[str, str, str, str, str]:
    panel = bundle.panel.copy()
    district_names = sorted(panel["gu"].dropna().astype(str).unique().tolist())
    months = sorted(panel["month"].dropna().astype(str).unique().tolist())
    if not district_names or not months:
        st.error("표시할 구·월 데이터가 없습니다. 산출물 패키지를 확인해 주세요.")
        st.stop()

    default_gu = district_names[0]
    default_start = months[0]
    default_end = months[-1]
    run_id = str(bundle.manifest.get("run_id", "unknown"))
    requested_run = _query_value("run")

    requested_view = _allowed(_query_value("view"), NAV_ITEMS, DEFAULT_VIEW)
    requested_gu = _allowed(_query_value("gu"), district_names, default_gu)
    pending_gu = st.session_state.pop(PENDING_GU_KEY, None)
    if pending_gu in district_names:
        requested_gu = str(pending_gu)
        st.query_params["gu"] = requested_gu
        st.session_state["filter_gu"] = requested_gu
    requested_start = _allowed(_query_value("start"), months, default_start)
    requested_end = _allowed(_query_value("end"), months, default_end)
    if months.index(requested_start) > months.index(requested_end):
        requested_start, requested_end = default_start, default_end

    with st.sidebar:
        st.markdown("## 워크벤치")
        st.caption("저장된 분석 산출물을 읽는 조회 화면")
        view = st.radio("화면", NAV_ITEMS, index=NAV_ITEMS.index(requested_view), key="nav_view")
        st.divider()
        gu_options: dict[str, Any] = {"key": "filter_gu"}
        if "filter_gu" not in st.session_state:
            gu_options["index"] = district_names.index(requested_gu)
        gu = st.selectbox("관심 구", district_names, **gu_options)
        start = st.selectbox(
            "시작 월", months, index=months.index(requested_start), key="filter_start"
        )
        valid_end_months = months[months.index(start) :]
        end_default = requested_end if requested_end in valid_end_months else valid_end_months[-1]
        end = st.selectbox(
            "종료 월",
            valid_end_months,
            index=valid_end_months.index(end_default),
            key="filter_end",
        )
        st.selectbox(
            "저장된 실행",
            [run_id],
            format_func=lambda value: f"{bundle.manifest.get('label', value)} · {value}",
            disabled=True,
            key="filter_run",
        )
        if requested_run not in (None, "", run_id):
            st.warning(
                f"공유 링크의 실행 `{requested_run}`을 찾지 못해 현재 실행 `{run_id}`을 표시합니다."
            )
        st.caption("URL을 복사하면 현재 화면과 필터를 함께 공유할 수 있습니다.")

    _set_query_params(view=view, gu=gu, start=start, end=end, run=run_id)
    return view, gu, start, end, run_id


def _filtered_panel(bundle: Bundle, gu: str, start: str, end: str) -> pd.DataFrame:
    panel = bundle.panel.copy()
    selected = panel.loc[
        (panel["gu"].astype(str) == gu)
        & (panel["month"].astype(str) >= start)
        & (panel["month"].astype(str) <= end)
    ].copy()
    selected["month_date"] = pd.to_datetime(selected["month"], format="%Y-%m", errors="coerce")
    return selected.sort_values("month_date")


def _plot_line(
    frame: pd.DataFrame, y: str, title: str, y_title: str, color: str = TEAL
) -> go.Figure:
    figure = px.line(frame, x="month_date", y=y, markers=True)
    figure.update_traces(
        line_color=color,
        marker_color=color,
        hovertemplate="%{x|%Y-%m}<br>%{y:,.2f}<extra></extra>",
    )
    figure.update_layout(
        title=title,
        xaxis_title="월",
        yaxis_title=y_title,
        hovermode="x unified",
        margin=dict(l=10, r=10, t=55, b=10),
        legend_title_text="",
    )
    return figure


def _chart_with_table(
    figure: go.Figure, frame: pd.DataFrame, columns: Sequence[str], label: str
) -> None:
    st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})
    with st.expander(f"{label} 데이터 표 보기"):
        st.dataframe(frame.loc[:, columns], hide_index=True, width="stretch")


def _render_overview(bundle: Bundle, selected: pd.DataFrame, gu: str, start: str, end: str) -> None:
    _page_header(
        "지금 확인할 수 있는 근거",
        "관심 구의 가격·전세가율·금리 흐름을 한곳에서 보고, 어떤 데이터와 분석이 아직 준비되지 않았는지 구분합니다.",
        bundle,
    )
    if selected.empty:
        st.warning("선택한 조건에 표시할 월이 없습니다.")
        return

    valid_price_rows = selected.dropna(subset=["price_per_m2"])
    latest = selected.iloc[-1]
    cols = st.columns(3)
    cols[0].metric("선택 기간", f"{start} ~ {end}")
    if valid_price_rows.empty:
        cols[1].metric("최근 관측 가격", "자료 없음")
    else:
        latest_price = valid_price_rows.iloc[-1]
        cols[1].metric(
            f"최근 관측 가격 · {latest_price['month']}",
            f"{latest_price['price_per_m2']:,.0f} 만원/㎡",
        )
    cols[2].metric(
        "최근 전세가율",
        f"{latest['jeonse_ratio'] * 100:.1f}%" if pd.notna(latest["jeonse_ratio"]) else "자료 없음",
    )

    st.subheader("서울 25개 구 비교")
    st.caption("구를 클릭하면 관심 구 필터와 아래 시계열이 함께 바뀝니다.")
    render_district_map(
        bundle.panel,
        selected_gu=gu,
        selected_month=end,
        is_demo=bool(bundle.manifest.get("is_demo", False)),
        key_prefix="overview",
    )

    figure = _plot_line(selected, "price_per_m2", f"{gu}의 월별 면적당 가격", "만원/㎡")
    _chart_with_table(figure, selected, ["month", "price_per_m2", "missing_price"], "가격")
    if bool(bundle.manifest.get("is_demo", False)):
        evidence = (
            "현재 차트는 기능 확인용 시계열입니다. 실제 데이터 연결 후 "
            "수집 기준일·표본 수·결측 사유를 함께 표시합니다."
        )
    else:
        source_names = bundle.manifest.get("source_names") or ["manifest에 기록된 자료"]
        if isinstance(source_names, str):
            source_names = [source_names]
        source_text = ", ".join(map(str, source_names))
        created_at = bundle.manifest.get("created_at", "기준일 미기록")
        evidence = (
            f"저장된 실행 산출물입니다. 생성일: {created_at}. 출처 기록: {source_text}. "
            "이 표시는 원자료의 과거 시점 스냅샷을 재현했다는 의미는 아닙니다."
        )
    st.markdown(
        f'<div class="evidence-note"><strong>읽는 법</strong><br>{escape(evidence)}</div>',
        unsafe_allow_html=True,
    )
    _download_panel(selected, bundle, gu)


def _render_explore(
    bundle: Bundle, selected: pd.DataFrame, gu: str, _start: str, _end: str
) -> None:
    _page_header(
        "가격·거래·금리 탐색",
        "같은 기간의 가격, 전세가율, 거래량과 기준금리를 비교합니다. 단위와 결측 여부를 표에서도 확인할 수 있습니다.",
        bundle,
    )
    if selected.empty:
        st.warning("선택한 조건에 표시할 월이 없습니다.")
        return

    st.subheader("서울 25개 구 비교")
    st.caption("지도에서 구를 고르면 사이드바와 탐색 차트가 같은 구로 연결됩니다.")
    render_district_map(
        bundle.panel,
        selected_gu=gu,
        selected_month=_end,
        is_demo=bool(bundle.manifest.get("is_demo", False)),
        key_prefix="explore",
    )

    tab_price, tab_market, tab_quality = st.tabs(("가격과 전세가율", "금리와 거래량", "품질"))
    with tab_price:
        chart = go.Figure()
        chart.add_trace(
            go.Scatter(
                x=selected["month_date"],
                y=selected["price_per_m2"],
                name="면적당 가격(만원/㎡)",
                line=dict(color=TEAL),
            )
        )
        chart.add_trace(
            go.Scatter(
                x=selected["month_date"],
                y=selected["jeonse_ratio"] * 100,
                name="전세가율(%)",
                yaxis="y2",
                line=dict(color=AMBER),
            )
        )
        chart.update_layout(
            title=f"{gu}: 가격과 전세가율은 함께 움직였나?",
            xaxis_title="월",
            yaxis=dict(title="만원/㎡"),
            yaxis2=dict(title="%", overlaying="y", side="right"),
            legend=dict(orientation="h", y=1.15),
            margin=dict(l=10, r=10, t=70, b=10),
        )
        _chart_with_table(
            chart,
            selected.assign(jeonse_ratio_pct=selected["jeonse_ratio"] * 100),
            ["month", "price_per_m2", "jeonse_ratio_pct"],
            "가격·전세가율",
        )
    with tab_market:
        rate = _plot_line(selected, "base_rate", f"{gu} 선택 기간의 기준금리", "%", color=NAVY)
        _chart_with_table(rate, selected, ["month", "base_rate", "trade_cnt"], "금리·거래량")
        trades = px.bar(
            selected,
            x="month_date",
            y="trade_cnt",
            color_discrete_sequence=[TEAL],
            title="월별 거래 건수",
        )
        trades.update_layout(
            xaxis_title="월", yaxis_title="건", margin=dict(l=10, r=10, t=55, b=10)
        )
        st.plotly_chart(trades, width="stretch", config={"displayModeBar": False})
    with tab_quality:
        missing = int(selected["missing_price"].fillna(False).astype(bool).sum())
        st.metric("가격 결측 표시 월", f"{missing} / {len(selected)}")
        quality_columns = ["month", "price_per_m2", "trade_cnt", "missing_price"] + [
            name for name in ("jeonse_cnt", "sale_collected", "rent_collected") if name in selected
        ]
        st.dataframe(
            selected[quality_columns],
            hide_index=True,
            width="stretch",
        )
        st.caption(
            "수집된 빈 월은 거래 0건, 미수집 월은 결측으로 표시합니다. 과거 신고 이력은 별도 자료 없이는 복원하지 않습니다."
        )
    _download_panel(selected, bundle, gu)


def _render_youtube_collection(path: Path | None = None) -> None:
    """Show local collection provenance without loading comment text or calling APIs."""
    path = path or Path(__file__).resolve().parents[2] / "data/raw/youtube-study/manifest.json"
    if not path.exists():
        return
    with st.expander("YouTube 영상·댓글 수집 상태", expanded=True):
        try:
            inventory = json.loads(path.read_text())
            deadline = datetime.fromisoformat(
                inventory["delete_or_refresh_by"].replace("Z", "+00:00")
            )
            if deadline.tzinfo is None:
                raise ValueError
            if deadline <= datetime.now(UTC):
                st.info("저장된 YouTube 자료의 갱신 기한이 지나 수집 현황 표시를 보류했습니다.")
                return
            counts = [inventory[key] for key in ("videos", "channels", "collected_comments")]
            if any(
                isinstance(value, bool) or not isinstance(value, int) or value < 0
                for value in counts
            ):
                raise ValueError
            for column, label, value in zip(
                st.columns(3),
                ("수집 대상 영상", "선택 채널", "저장한 공개 댓글"),
                counts,
                strict=True,
            ):
                column.metric(label, f"{value:,}")
            st.caption(
                f"영상 게시 기간 {inventory['start']}~{inventory['end']} · 수집 {inventory['collected_at'][:10]} · 갱신·삭제 기한 {deadline.date()}"
            )
            st.write(
                "공개 영상·댓글 수집 결과입니다. 댓글 감성 점수와 예측 보조 변수는 아직 계산하지 않았으며, 기존 뉴스 모델의 성능과 구분합니다."
            )
            st.caption(
                "분기별 검색 표본과 영상별 제한 페이지의 상위 댓글입니다. 전체 댓글·과거 여론의 대표 표본을 뜻하지 않으며, 수집 현황은 관심 구·기간 필터와 별개입니다. 작성자 이름·계정 필드는 수집하지 않습니다."
            )
            if "unavailable_videos" in inventory and "failed_videos" in inventory:
                st.caption(
                    f"댓글 이용 불가 {inventory['unavailable_videos']:,}개 영상 · 재시도 대상 {inventory['failed_videos']:,}개 영상. 이용 불가와 실패는 댓글 0건을 뜻하지 않습니다."
                )
            if not inventory["complete"]:
                st.info(
                    "일부 수집이 남아 있습니다. 실패와 이용 불가 영상은 댓글 0건으로 처리하지 않습니다."
                )
            elif not inventory["all_comments_complete"]:
                st.caption(
                    "전체 댓글을 확인한 상태가 아닙니다. 페이지 상한과 댓글 이용 불가 상태를 함께 확인하세요."
                )
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            st.info(
                "YouTube 수집 현황 파일을 확인할 수 없습니다. 댓글 수나 분석 결과를 추정하지 않습니다."
            )


def _render_news(bundle: Bundle, selected: pd.DataFrame, gu: str, _start: str, _end: str) -> None:
    _page_header(
        "뉴스와 여론",
        "뉴스량과 논조를 가격의 원인으로 단정하지 않고, 이후 변동률과의 관계를 검증하기 위한 입력 신호로 살펴봅니다.",
        bundle,
    )
    if selected.empty:
        st.warning("선택한 조건에 표시할 월이 없습니다.")
        return

    is_demo = bool(bundle.manifest.get("is_demo", False))
    if not is_demo:
        _render_youtube_collection()
    if is_demo:
        st.warning(
            "뉴스 지표도 합성 예시입니다. 실제 기사·댓글 수집 또는 논조 분석 결과가 아닙니다."
        )
    elif selected[["news_count", "news_tone"]].dropna(how="all").empty:
        st.info("선택한 기간에 저장된 뉴스 집계가 없습니다.")
        _download_panel(selected, bundle, gu)
        return

    news_metadata = bundle.manifest.get("news", {})
    if acquisition := news_metadata.get("acquisition"):
        st.caption(
            "서울·주거 키워드를 전체 필드에서 검색한 뒤 제목만 분석했습니다. 모든 제목이 서울 아파트만을 다루는 것은 아닙니다."
        )
        with st.expander("뉴스 조회 조건과 기간 검증"):
            st.write(acquisition["query"])
            st.caption(
                f"{acquisition['start']}~{acquisition['end']} · 기간 공백·겹침 없는 검증 파일 {acquisition['verified_files']:,}개 · 정제 전 원본 {acquisition['raw_rows']:,}행"
            )
    if news_metadata and not news_metadata.get("validated_direction_measure"):
        st.warning(
            "이 지수는 미검증 가격 방향 사전 또는 검증 전 수동 입력의 탐색 점수입니다. 검증된 감성·정서 측정이나 RQ1의 확정 결론으로 해석하지 않습니다."
        )
        st.caption(
            f"실제 조회 확인 {len(news_metadata.get('coverage_months', []))}개월. 기사 수는 항상 해당 구를 언급한 제목 수입니다. 10건 미만이면 방향 지수만 같은 월 서울 지수로 대체하며, 조회하지 않은 월은 결측입니다."
        )
        st.caption(
            "방향 지수는 방향 표현에 점수가 매겨진 제목 일부의 평균입니다. 점수 확인 비율(scored_share)은 지수 산출에 선택한 구 또는 서울 기사 수(tone_article_count)를 분모로 하며, 모든 기사의 감성을 대표하지 않습니다."
        )

    title_suffix = "예시 논조" if is_demo else "저장된 뉴스 논조"
    count_title = "기사 수(예시)" if is_demo else "기사 수"
    tone_title = "논조 지수(예시)" if is_demo else "논조 지수"
    chart = go.Figure()
    chart.add_trace(
        go.Bar(
            x=selected["month_date"],
            y=selected["news_count"],
            name="기사 수",
            marker_color="#CBD5E1",
        )
    )
    chart.add_trace(
        go.Scatter(
            x=selected["month_date"],
            y=selected["news_tone"],
            name="논조(-1~1)",
            yaxis="y2",
            line=dict(color=TEAL, width=2),
        )
    )
    chart.update_layout(
        title=f"{gu}: 뉴스량과 {title_suffix}",
        xaxis_title="월",
        yaxis=dict(title=count_title),
        yaxis2=dict(title=tone_title, range=[-1, 1], overlaying="y", side="right"),
        barmode="overlay",
        legend=dict(orientation="h", y=1.15),
        margin=dict(l=10, r=10, t=70, b=10),
    )
    _chart_with_table(chart, selected, ["month", "news_count", "news_tone"], "뉴스 지표")
    provenance_columns = [
        column
        for column in (
            "month",
            "tone_source",
            "district_count",
            "seoul_count",
            "scored_articles",
            "tone_article_count",
            "scored_share",
        )
        if column in selected
    ]
    if len(provenance_columns) > 1:
        with st.expander("뉴스 범위·대체·점수 확인 비율"):
            st.dataframe(selected[provenance_columns], hide_index=True, width="stretch")
    st.info(
        "검증된 뉴스 논조에 대한 RQ1 검정·효과크기·신뢰구간은 아직 완료하지 않았습니다. 가격 방향 사전과 토픽의 탐색 결과로 이를 대신하지 않습니다."
    )
    hypothesis = bundle.research.get("news_hypothesis", {})
    if hypothesis.get("status") == "computed_exploratory_proxy":
        st.subheader("가격 방향 지수와 이후 변동률의 탐색 비교")
        st.caption(
            "0보다 큰 월과 작은 월을 사전에 정한 기준으로 비교합니다. 서울 월평균 한 관측을 사용하며, 같은 서울 지수를 구마다 독립 표본으로 늘리지 않습니다."
        )
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "구분": "상향 방향 월",
                        "월 수": hypothesis["positive_months"],
                        "평균 변동률(%)": hypothesis["positive_mean_pct"],
                    },
                    {
                        "구분": "하향 방향 월",
                        "월 수": hypothesis["negative_months"],
                        "평균 변동률(%)": hypothesis["negative_mean_pct"],
                    },
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        st.write(
            f"평균 차이 {hypothesis['difference_pp']:.2f}%p · Cohen's d {hypothesis['cohens_d'] if hypothesis['cohens_d'] is not None else '계산 불가'}"
        )
        interval = hypothesis["block_ci_95"]
        st.info(
            f"{hypothesis['block_months']}개월 월 블록 95% 구간: {interval if interval is not None else '유효 블록·재표집 부족으로 보류'}. 유효 비중첩 블록 {hypothesis['effective_nonoverlap_blocks']}개."
        )
        st.caption(hypothesis["note"])
        with st.expander("뉴스 방향 비교의 가정 점검·미보정 참고 검정"):
            st.json({key: value for key, value in hypothesis.items() if key not in ("qq_points",)})
            qq = pd.DataFrame(hypothesis["qq_points"])
            st.plotly_chart(
                px.scatter(
                    qq,
                    x="theoretical",
                    y="observed_return_pct",
                    color="group",
                    title="방향 집단별 Q-Q",
                ),
                width="stretch",
            )
            st.dataframe(qq, hide_index=True, width="stretch")
    elif hypothesis:
        st.caption(f"뉴스 탐색 검정 상태: {hypothesis.get('status')} · {hypothesis.get('note')}")
    topics = bundle.research.get("news_topics", {})
    if topics.get("status") == "ok":
        st.subheader("확보한 제목의 TF-IDF·토픽 탐색")
        st.caption(
            f"적합에 실제 사용한 기간 {topics['training_start_actual']}~{topics['training_end_actual']} · 학습 기사 {topics['training_articles']:,}건 · {topics.get('text_processor', topics.get('tokenizer', '분석기 미확인'))}. 현재 확보 범위의 탐색이며 전체 기간의 대표 토픽을 뜻하지 않습니다."
        )
        st.dataframe(pd.DataFrame(topics["tfidf_terms"]), hide_index=True, width="stretch")
        st.dataframe(pd.DataFrame(topics["topics"]), hide_index=True, width="stretch")
        shares = pd.DataFrame(topics["monthly_topic_shares"])
        share_columns = [column for column in shares if column.startswith("topic_")]
        figure = px.area(shares, x="month", y=share_columns, title="조회한 월의 제목 토픽 비중")
        st.plotly_chart(figure, width="stretch")
        with st.expander("토픽 월별 비중 표"):
            st.dataframe(shares, hide_index=True, width="stretch")
    _download_panel(selected, bundle, gu)


def _render_experiments(
    bundle: Bundle, _selected: pd.DataFrame, gu: str, start: str, end: str
) -> None:
    _page_header(
        "실험 비교",
        "같은 평가 월과 표본에서 구조적 변수 모델과 뉴스 변수를 더한 모델을 비교하는 자리입니다.",
        bundle,
    )
    if bundle.metrics.empty or bundle.predictions.empty:
        st.info(
            "검증된 학습 결과가 아직 없습니다. 데이터 수집과 시간 순서 검증이 완료되면 "
            "선형회귀·랜덤포레스트·XGBoost의 MAE, 신뢰구간과 세그먼트 오차를 표시합니다."
        )
        st.markdown(
            """
            **결과가 생기기 전까지 비워 두는 항목**

            - 24개월 예측 MAE·RMSE·R²
            - 뉴스 변수 추가 전후의 paired MAE 차이와 블록 부트스트랩 신뢰구간
            - 구 유형·금리 국면·시장 국면별 오차
            - 회귀계수와 holdout 순열 중요도
            """
        )
        return

    baseline = bundle.metrics.loc[bundle.metrics.model.eq("과거 평균"), "mae_pp"]
    learned = bundle.metrics.loc[~bundle.metrics.feature_group.eq("baseline"), "mae_pp"]
    if not baseline.empty and not learned.empty and learned.min() >= baseline.iloc[0]:
        st.warning(
            "현재 학습 모델은 이 시험 표본에서 과거 평균 기준선보다 오차가 큽니다. 초기 실험 결과이며, 성능이 검증된 미래 예측으로 사용하지 않습니다."
        )

    st.dataframe(
        bundle.metrics.rename(
            columns={
                "model": "모델",
                "feature_group": "변수군",
                "horizon_months": "예측 기간(개월)",
                "mae_pp": "MAE(%p)",
                "rmse_pp": "RMSE(%p)",
                "r2": "R²",
                "n_train": "학습 행 수",
                "n_test": "시험 행 수",
                "train_end": "학습 기준월 끝",
                "test_start": "시험 시작",
                "test_end": "시험 끝",
            }
        ),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "이 표는 저장된 실행의 전체 시험 표본에 대한 지표입니다. 관심 구·기간 필터는 종합 지표에 적용하지 않습니다. 단일 holdout 결과만으로 최종 모델을 채택하지 않습니다."
    )
    experiment = bundle.manifest.get("experiment", {})
    if experiment:
        distribution = experiment.get("target_distribution", {})
        if distribution:
            train_mean = distribution["train"]["mean_return_pct"]
            test_mean = distribution["evaluation"]["mean_return_pct"]
            st.caption(
                f"이 시험의 목표값인 {experiment.get('horizon_months')}개월 변동률 평균은 "
                f"학습 표본 {train_mean:.2f}%, 시험 표본 {test_mean:.2f}%입니다. "
                "시기별 목표값 분포 차이의 진단이며 성능 저하의 원인을 입증하는 검정은 아닙니다."
            )
        coverage = experiment.get("evaluation_coverage", {})
        if coverage:
            st.info(
                f"요청 시험 기간 {coverage.get('requested_start')}~{coverage.get('requested_end')} 중 "
                f"실제 평가 월은 {len(coverage.get('eligible_test_months', []))}/{coverage.get('requested_month_count')}개월, "
                f"공통 평가 표본은 {coverage.get('evaluated_rows')}/{coverage.get('requested_window_rows')}행입니다. "
                "구·월별 결측·과거값 부족·정답 성숙도 조건을 만족하는 표본만 포함합니다."
            )
        with st.expander("시간 분할·가정·미구현 항목"):
            st.json(public_metadata(experiment))
        rolling = experiment.get("rolling_validation")
        if isinstance(rolling, Mapping):
            _render_rolling_validation(bundle, rolling)
    gain = bundle.research.get("news_model_gain", {})
    if gain.get("comparisons"):
        st.subheader("같은 모델에서 뉴스 추가 전후의 오차 차이")
        st.dataframe(pd.DataFrame(gain["comparisons"]), hide_index=True, width="stretch")
        st.caption(
            "같은 구·월에서 B1 또는 B2의 절대 오차에서 같은 모델 B0의 절대 오차를 빼고, 구별 차이를 월별로 평균한 뒤 각 월에 같은 가중치를 줍니다. 음수이면 뉴스 변수가 이 표본에서 오차를 줄였습니다. 월 블록 수가 부족하면 CI를 보류하며, 사후 비교를 확정 성능으로 해석하지 않습니다."
        )
    required = {"gu", "month", "model", "feature_group", "y_true", "y_pred"}
    if required <= set(bundle.predictions):
        predicted = bundle.predictions
        predicted = predicted.loc[predicted.gu.eq(gu) & predicted.month.between(start, end)]
        if predicted.empty:
            st.info("선택한 구·기간에 평가 가능한 시험 예측이 없습니다. 시험 기간을 확인하세요.")
        else:
            options = list(
                predicted[["model", "feature_group"]]
                .drop_duplicates()
                .itertuples(index=False, name=None)
            )
            model, group = st.selectbox(
                "비교할 모델", options, format_func=lambda x: f"{x[0]} · {x[1]}"
            )
            rows = predicted.loc[
                predicted.model.eq(model) & predicted.feature_group.eq(group)
            ].sort_values("month")
            chart = go.Figure()
            chart.add_trace(
                go.Scatter(x=rows.month, y=rows.y_true, name="실측 변동률", line=dict(color=NAVY))
            )
            chart.add_trace(
                go.Scatter(
                    x=rows.month,
                    y=rows.y_pred,
                    name="과거 시험 예측",
                    line=dict(color=TEAL, dash="dash"),
                )
            )
            chart.update_layout(
                title=f"{gu}: 과거 시험 구간의 예측과 실측",
                xaxis_title="예측 기준 월",
                yaxis_title="변동률(%)",
            )
            st.plotly_chart(chart, width="stretch")
            with st.expander("시험 예측 데이터 표"):
                st.dataframe(rows, hide_index=True, width="stretch")
    st.download_button(
        "실험 지표 CSV 내려받기",
        csv_for_download(bundle.metrics, bundle),
        file_name=f"metrics_{bundle.manifest.get('run_id', 'run')}.csv",
        mime="text/csv",
    )


def _render_rolling_validation(bundle: Bundle, rolling: Mapping[str, Any]) -> None:
    """Render an optional training-period diagnostic without changing result files."""
    requested = rolling.get("requested_folds", 0)
    eligible = rolling.get("eligible_folds", 0)
    reserved = rolling.get("reserved_test_start", "확인 불가")
    cutoff = rolling.get("label_cutoff", "확인 불가")
    validation_months = rolling.get("validation_months", "확인 불가")

    st.subheader("학습 구간 반복 검증")
    st.info(
        f"최종 holdout 시작 {reserved} 이전 자료에서 요청 {requested}회 중 {eligible}회를 "
        f"구성했습니다. 각 검증 구간은 {validation_months}개월이며, 정답 확인 기준은 {cutoff}입니다."
    )
    st.warning(
        "고정 설정의 탐색 진단입니다. 최종 holdout은 이미 확인했으므로 미열람 시험 검증이 아니며, "
        "fold의 목표 기간이 겹칠 수 있어 서로 독립인 표본이나 유의성 검정으로 해석하지 않습니다."
    )

    summary = rolling.get("summary", [])
    summary_frame = pd.DataFrame(summary) if isinstance(summary, list) else pd.DataFrame()
    if summary_frame.empty:
        st.info("표시할 반복 검증 요약이 없습니다.")
    else:
        summary_columns = {
            "model": "모델",
            "feature_group": "변수군",
            "horizon_months": "예측 기간(개월)",
            "mae_pp": "합산 MAE(%p)",
            "rmse_pp": "합산 RMSE(%p)",
            "n_test": "평가 행 수",
            "folds": "검증 횟수",
            "fold_wins_against_mean": "과거 평균보다 낮은 MAE 횟수",
        }
        shown_summary = summary_frame.rename(columns=summary_columns)
        st.dataframe(shown_summary, hide_index=True, width="stretch")
        st.caption(
            "합산 오차는 평가 행 수로 가중된 진단값입니다. 신뢰구간·유의차·최종 모델 선정을 뜻하지 않습니다."
        )
        st.download_button(
            "반복 검증 요약 CSV 내려받기",
            csv_for_download(summary_frame, bundle),
            file_name=f"rolling_summary_{bundle.manifest.get('run_id', 'run')}.csv",
            mime="text/csv",
        )

    fold_metrics = rolling.get("fold_metrics", [])
    fold_frame = pd.DataFrame(fold_metrics) if isinstance(fold_metrics, list) else pd.DataFrame()
    chart_columns = {"fold", "model", "feature_group", "mae_pp"}
    if not fold_frame.empty and chart_columns <= set(fold_frame):
        chart_frame = fold_frame.copy()
        chart_frame["모델·변수군"] = (
            chart_frame["model"].astype(str) + " · " + chart_frame["feature_group"].astype(str)
        )
        chart = px.line(
            chart_frame,
            x="fold",
            y="mae_pp",
            color="모델·변수군",
            markers=True,
            labels={"fold": "검증 회차", "mae_pp": "MAE(%p)"},
            title="검증 회차별 오차",
        )
        chart.update_xaxes(type="category")
        st.plotly_chart(chart, width="stretch")
        with st.expander("회차별 오차 데이터 표"):
            st.dataframe(fold_frame, hide_index=True, width="stretch")

    folds = rolling.get("folds", [])
    skipped = rolling.get("skipped_folds", [])
    with st.expander("검증 구간과 제외 사유"):
        if isinstance(folds, list) and folds:
            st.dataframe(pd.DataFrame(folds), hide_index=True, width="stretch")
        if isinstance(skipped, list) and skipped:
            st.markdown("**구성하지 못한 요청 구간**")
            st.dataframe(pd.DataFrame(skipped), hide_index=True, width="stretch")


def _won(value: float) -> str:
    return f"{value / 10_000:,.0f}만원"


def _as_mapping(result: Any) -> Mapping[str, Any]:
    if is_dataclass(result):
        return asdict(result)
    if isinstance(result, Mapping):
        return result
    return vars(result)


def _render_decision(
    bundle: Bundle, _selected: pd.DataFrame, _gu: str, _start: str, _end: str
) -> None:
    _page_header(
        "24개월 매수·전세 이자 비교",
        "같은 자기자본을 놓고 단순 이자만 비교하는 계산 검증용 프로토타입입니다. 예측이나 매수 권고를 제공하지 않습니다.",
        bundle,
    )
    st.warning(
        "아래 기본 계산은 이자만 비교합니다. 세금·수수료·보유비용·기회비용과 가격 변동은 하단 확장 계산에 직접 입력할 수 있습니다. 입력값은 실제 대출 가능액이나 권장 조건이 아닙니다."
    )

    money_max = 1_000_000
    rate_max = 100.0
    default_purchase = _query_int("pp", 80_000, 0, money_max)
    default_deposit = _query_int("dep", 60_000, 0, money_max)
    default_equity = _query_int("eq", 40_000, 0, money_max)
    default_purchase_rate = _query_float("pr", 4.0, 0.0, rate_max)
    default_rent_rate = _query_float("rr", 4.0, 0.0, rate_max)

    left, right = st.columns(2)
    with left:
        purchase_price_m = st.number_input(
            "매수가 (만원)",
            min_value=0,
            max_value=money_max,
            value=default_purchase,
            step=1_000,
            key="decision_purchase_price",
        )
        deposit_m = st.number_input(
            "전세보증금 (만원)",
            min_value=0,
            max_value=money_max,
            value=default_deposit,
            step=1_000,
            key="decision_deposit",
        )
        equity_m = st.number_input(
            "자기자본 (만원)",
            min_value=0,
            max_value=money_max,
            value=default_equity,
            step=1_000,
            key="decision_equity",
        )
    with right:
        purchase_rate = st.number_input(
            "매수대출 연이율 (%)",
            min_value=0.0,
            max_value=rate_max,
            value=default_purchase_rate,
            step=0.1,
            key="decision_purchase_rate",
        )
        rent_rate = st.number_input(
            "전세대출 연이율 (%)",
            min_value=0.0,
            max_value=rate_max,
            value=default_rent_rate,
            step=0.1,
            key="decision_rent_rate",
        )
        st.text_input("비교 기간", value="24개월", disabled=True)

    _set_query_params(
        pp=str(int(purchase_price_m)),
        dep=str(int(deposit_m)),
        eq=str(int(equity_m)),
        pr=f"{float(purchase_rate):g}",
        rr=f"{float(rent_rate):g}",
    )

    try:
        result = compare_interest(
            purchase_price=float(purchase_price_m) * 10_000,
            deposit=float(deposit_m) * 10_000,
            equity=float(equity_m) * 10_000,
            purchase_rate=float(purchase_rate),
            rent_rate=float(rent_rate),
            months=24,
        )
    except ValueError as error:
        st.error(f"입력값을 확인해 주세요: {error}")
        return

    values = _as_mapping(result)
    metrics = st.columns(3)
    metrics[0].metric("매수대출 이자", _won(float(values["purchase_interest"])))
    metrics[1].metric("전세대출 이자", _won(float(values["rent_interest"])))
    metrics[2].metric("이자 차이", _won(float(values["extra_cost"])))
    st.markdown(
        f'<div class="evidence-note"><strong>검산 결과</strong><br>단순 이자 차이가 매수가의 <strong>{float(values["break_even_pct"]):.2f}%</strong>입니다. 미래 가격과 비용을 모두 반영한 손익분기율은 아닙니다.</div>',
        unsafe_allow_html=True,
    )
    calculation = pd.DataFrame(
        {
            "선택": ["매수", "전세"],
            "대출원금(만원)": [
                float(values["purchase_loan"]) / 10_000,
                float(values["rent_loan"]) / 10_000,
            ],
            "24개월 단순이자(만원)": [
                float(values["purchase_interest"]) / 10_000,
                float(values["rent_interest"]) / 10_000,
            ],
        }
    )
    st.dataframe(calculation, hide_index=True, width="stretch")
    st.caption(
        "원금은 소멸 비용으로 계산하지 않았고, 두 대출 모두 24개월 만기 일시상환 단리로 계산했습니다."
    )
    render_scenario(
        purchase_price=float(purchase_price_m) * 10_000,
        deposit=float(deposit_m) * 10_000,
        equity=float(equity_m) * 10_000,
        purchase_rate=float(purchase_rate),
        rent_rate=float(rent_rate),
        months=24,
    )


def _source_frame() -> pd.DataFrame:
    records = source_status()
    if not records:
        return pd.DataFrame(columns=["자료", "접근", "인증", "기간", "상태", "참고", "공식 링크"])
    frame = pd.DataFrame(records).rename(
        columns={
            "name": "자료",
            "access": "접근",
            "credential": "인증",
            "coverage": "기간",
            "implemented": "구현",
            "note": "참고",
            "url": "공식 링크",
        }
    )
    frame["상태"] = frame.pop("구현").map({True: "연결 구현", False: "조사/구현 예정"})
    return frame[["자료", "접근", "인증", "기간", "상태", "참고", "공식 링크"]]


def _render_methods(
    bundle: Bundle, selected: pd.DataFrame, gu: str, _start: str, _end: str
) -> None:
    _page_header(
        "방법·자료",
        "각 자료의 공식 접근 방식, 인증 설정 여부, 실행 정보와 공개 가능한 산출물을 확인합니다.",
        bundle,
    )
    st.subheader("데이터 접근 상태")
    st.caption(
        "인증 열은 키 값이 아니라 설정 여부만 표시합니다. 이 화면은 네트워크 요청을 실행하지 않습니다."
    )
    sources = _source_frame()
    st.dataframe(
        sources,
        hide_index=True,
        width="stretch",
        column_config={"공식 링크": st.column_config.LinkColumn("공식 링크")},
    )

    st.subheader("현재 실행")
    manifest = dict(bundle.manifest)
    safe_manifest = public_metadata(manifest)
    st.json(safe_manifest, expanded=False)
    st.markdown(
        """
        **분석 원칙**

        - 구×월 패널은 월 단위로 나누고, 24개월 목표가 검증 구간을 침범하지 않게 간격을 둡니다.
        - 결측 대체·군집·토큰 사전·토픽 모델은 각 학습 구간에서만 적합합니다.
        - 뉴스·유튜브 결과는 가격의 원인으로 표현하지 않고 추가 예측 기여를 같은 표본에서 비교합니다.
        - 공개 화면은 저장된 산출물을 읽으며, 접속 시 수집이나 학습을 실행하지 않습니다.
        """
    )
    _download_panel(selected, bundle, gu)


def _download_panel(selected: pd.DataFrame, bundle: Bundle, gu: str) -> None:
    st.download_button(
        "선택 데이터 CSV 내려받기",
        csv_for_download(selected.drop(columns=["month_date"], errors="ignore"), bundle),
        file_name=f"{gu}_{bundle.manifest.get('run_id', 'run')}.csv",
        mime="text/csv",
        help="예시 모드와 실행 ID, 단위 메타데이터가 열로 함께 들어갑니다.",
    )


def _render_research(bundle: Bundle, selected: pd.DataFrame, gu: str, start: str, end: str):
    _page_header(
        "분석 결과", "목표 분포·지역 유형·회귀 진단·변수 중요도와 불확실성을 확인합니다.", bundle
    )
    render_research(bundle, selected, gu, start, end)


VIEW_RENDERERS: Mapping[str, Callable[[Bundle, pd.DataFrame, str, str, str], None]] = {
    "개요": _render_overview,
    "데이터 탐색": _render_explore,
    "뉴스와 여론": _render_news,
    "실험 비교": _render_experiments,
    "분석 결과": _render_research,
    "매수·전세 비교": _render_decision,
    "방법·자료": _render_methods,
}


def render_app() -> None:
    """Render the workbench without performing network, collection, or training work."""
    _style_page()
    try:
        bundle = load_bundle()
    except (FileNotFoundError, ValueError) as error:
        st.error(f"분석 산출물을 열 수 없습니다: {error}")
        st.info("산출물 계약을 확인하거나 기능 확인용 예시 패키지를 다시 생성해 주세요.")
        return

    view, gu, start, end, _run_id = _sidebar(bundle)
    selected = _filtered_panel(bundle, gu, start, end)
    VIEW_RENDERERS[view](bundle, selected, gu, start, end)
