"""Display offline research results without importing modeling packages."""

import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from housing_workbench.artifacts import Bundle, csv_for_download
from housing_workbench.metadata import public_metadata

LABELS = {
    "price_per_m2": "면적당 가격",
    "jeonse_ratio": "전세가율",
    "base_rate": "기준금리",
    "trade_cnt": "거래 건수",
    "ret_6m": "직전 6개월 변동률",
    "ret_12m": "직전 12개월 변동률",
    "rate_chg": "12개월 금리 변화",
    "bldg_age": "건축 연수",
    "gu_code": "자치구",
    "news_tone": "가격 방향 지수",
    "news_count": "뉴스 기사 수",
    "topic_1_share": "토픽 1 비중",
    "topic_2_share": "토픽 2 비중",
}


def _table(rows, *, labels=None):
    frame = pd.DataFrame(rows)
    if not frame.empty:
        st.dataframe(frame.rename(columns=labels or {}), hide_index=True, width="stretch")
    return frame


def render_research(bundle: Bundle, _selected: pd.DataFrame, gu: str, _start: str, _end: str):
    if not bundle.research:
        st.info("저장된 연구 진단이 없습니다. 실제 자료의 분석 결과가 준비되면 표시합니다.")
        return
    report = bundle.research
    d = report["diagnostics"]
    st.caption(
        f"저장된 실행 전체 표본의 회고 진단 · 군집·회귀 학습 종료 {report['training_end']} · "
        "관심 구는 군집 강조에 적용합니다. 기간 필터는 이 고정 연구 결과를 다시 계산하지 않습니다."
    )
    st.info(report["news_status"])
    tabs = st.tabs(["목표와 품질", "구 유형", "회귀와 잔차", "변수 중요도", "통계와 불확실성"])
    with tabs[0]:
        eda = d["target_eda"]
        st.subheader(f"성숙한 {d['horizon_months']}개월 가격 변동률 분포")
        st.caption(
            "현재 자료 기준일에 정답을 확인할 수 있는 관측만 포함합니다. 독립 표본을 뜻하지 않습니다."
        )
        counts, edges = eda["histogram"]["counts"], eda["histogram"]["edges"]
        histogram = pd.DataFrame({"시작": edges[:-1], "끝": edges[1:], "구·월 수": counts})
        figure = go.Figure(
            go.Bar(
                x=(histogram["시작"] + histogram["끝"]) / 2,
                y=counts,
                width=histogram["끝"] - histogram["시작"],
                marker_color="#0F766E",
            )
        )
        figure.update_layout(
            xaxis_title=f"{d['horizon_months']}개월 변동률(%)", yaxis_title="구·월 수"
        )
        st.plotly_chart(figure, width="stretch")
        with st.expander("분포 데이터"):
            _table(histogram)
        st.subheader("예측 기준 연도별 분포")
        _table(
            eda["year_summaries"],
            labels={
                "year": "기준 연도",
                "rows": "표본 수",
                "mean": "평균(%)",
                "median": "중앙값(%)",
                "std": "표준편차",
                "q25": "25% 분위",
                "q75": "75% 분위",
            },
        )
        correlation = pd.DataFrame(eda["spearman_correlations"])
        if not correlation.empty:
            correlation["변수"] = correlation.feature.map(LABELS)
            st.plotly_chart(
                px.bar(
                    correlation,
                    x="rho",
                    y="변수",
                    orientation="h",
                    title="구조적 변수와 변동률의 Spearman 상관",
                ),
                width="stretch",
            )
            st.caption(eda["note"])
            with st.expander("상관 데이터"):
                _table(correlation)
        st.subheader("금리 국면별 가격 결측")
        _table(
            d["quality"]["by_rate_regime"],
            labels={
                "rate_regime": "금리 국면",
                "rows": "구·월 수",
                "missing_prices": "결측 수",
                "missing_share": "결측 비율",
            },
        )
        st.caption(d["quality"]["note"])

    with tabs[1]:
        cluster = report["clustering"]
        if cluster["status"] not in ("stable", "exploratory"):
            st.info(cluster.get("reason", "구 유형을 계산할 자료가 부족합니다."))
        else:
            st.subheader("학습 기간으로 나눈 구 유형")
            st.caption(
                f"선택 K={cluster['selected_k']} · 10개 seed의 평균 ARI {cluster['selected_mean_pairwise_ari']:.3f} · silhouette {cluster['selected_silhouette']:.3f}"
            )
            if cluster["status"] == "exploratory":
                st.warning("안정성 기준을 통과한 분할이 없어 탐색용으로만 표시합니다.")
            points = pd.DataFrame(cluster["assignments"])
            points["관심 구"] = points.gu.eq(gu).map({True: 18, False: 10})
            points["구 이름"] = points.gu.where(points.gu.eq(gu), "")
            figure = px.scatter(
                points,
                x="pc1",
                y="pc2",
                color="cluster_name",
                text="구 이름",
                size="관심 구",
                hover_name="gu",
                labels={"pc1": "주성분 1", "pc2": "주성분 2", "cluster_name": "구 유형"},
            )
            figure.update_traces(textposition="top center")
            figure.update_layout(legend=dict(orientation="h", y=1.1, title_text="구 유형"))
            st.plotly_chart(figure, width="stretch")
            st.caption(
                "관심 구만 이름표로 강조합니다. 다른 점을 가리키거나 누르면 구 이름을 확인할 수 있습니다."
            )
            variance = cluster["pca_explained_variance_ratio"]
            st.caption(
                f"PCA 설명력 {variance[0]:.1%} + {variance[1]:.1%}. 유형 번호는 가치·매수 추천 순위가 아닙니다. {cluster['model_use']}"
            )
            _table(
                cluster["profiles"],
                labels={
                    "cluster_name": "구 유형",
                    "district_count": "구 수",
                    "mean_price_per_m2": "평균 가격(만원/㎡)",
                    "mean_jeonse_ratio": "평균 전세가율",
                    "mean_trade_cnt": "평균 거래 수",
                    "return_volatility": "월 변동성(%)",
                },
            )
            with st.expander("구 배정·후보 K·피처 정의"):
                _table(points.drop(columns=["관심 구", "구 이름"]))
                _table(cluster["candidates"])
                st.json(cluster["feature_definitions"])
            st.download_button(
                "구 유형 CSV 내려받기",
                csv_for_download(points.drop(columns=["관심 구", "구 이름"]), bundle),
                file_name="district_types.csv",
                mime="text/csv",
            )

    with tabs[2]:
        regression = d["linear_regression"]
        st.subheader("추가 설명용 선형회귀")
        st.caption(
            "학습 표본만으로 적합한 표준화 수치 변수 OLS이며 구 고정효과는 포함하지 않습니다. 저장된 예측 파이프라인의 계수 표와는 다릅니다."
        )
        st.warning(
            "계수는 변수 1 표준편차 변화와 목표의 %p 연관성입니다. 구·월 의존성을 보정한 인과 효과나 유의성 판정으로 사용하지 않습니다."
        )
        _table(
            regression["coefficients"],
            labels={
                "feature": "변수",
                "coefficient_pp_per_sd": "계수(%p/학습SD)",
                "standard_error": "참고 표준오차",
                "p_value_naive": "의존성 미보정 p값",
            },
        )
        _table(regression["vif"], labels={"feature": "변수", "vif": "VIF"})
        residual = regression["residual_diagnostics"]
        qq = pd.DataFrame(residual["qq_points"])
        st.plotly_chart(
            px.scatter(
                qq,
                x="theoretical",
                y="residual",
                title="학습 잔차 Q-Q",
                labels={"theoretical": "정규분포 이론 분위", "residual": "잔차(%p)"},
            ),
            width="stretch",
        )
        with st.expander("잔차 가정 점검·월별 자기상관"):
            st.json(
                {k: residual[k] for k in ("shapiro", "breusch_pagan", "durbin_watson_row_order")}
            )
            _table(residual["monthly_mean_residual_acf"])
            st.caption(
                "행 순서 Durbin–Watson은 구 경계를 넘어가므로 시계열 검정으로 해석하지 않습니다. 월 평균 잔차의 ACF를 함께 확인합니다."
            )

    with tabs[3]:
        importance = d["permutation_importance"]
        st.subheader("이미 확인한 시험 표본의 순열 중요도")
        st.caption(
            "학습 설정을 바꾸지 않고 재적합 예측이 저장값과 일치하는지 확인했습니다. 시험 결과를 본 뒤의 설명이며 튜닝·최종 피처 선택에 사용하지 않습니다."
        )
        rows = pd.DataFrame(importance["rows"])
        if not rows.empty:
            if "feature_group" in rows:
                groups = rows.feature_group.drop_duplicates().tolist()
                selected_group = st.selectbox(
                    "변수 중요도 비교군",
                    groups,
                    index=groups.index("B1")
                    if "B1" in groups
                    else groups.index("B0")
                    if "B0" in groups
                    else 0,
                )
                rows = rows.loc[rows.feature_group.eq(selected_group)].copy()
            rows["변수"] = rows.feature.map(LABELS).fillna(rows.feature)
            st.plotly_chart(
                px.bar(
                    rows,
                    x="mae_increase_pp",
                    y="변수",
                    color="model",
                    barmode="group",
                    orientation="h",
                    labels={"mae_increase_pp": "섞었을 때 증가한 MAE(%p)", "model": "모델"},
                ),
                width="stretch",
            )
            _table(rows)
        st.caption(importance["note"])
        if report.get("segment_errors"):
            st.subheader("구 유형·시기·실현 하락 구간의 오차")
            st.caption(
                "사후 공정성 점검입니다. 하락 구간은 실현 정답으로 나눈 것이며 예측 입력이나 사전 판단 규칙으로 사용하지 않습니다."
            )
            segment_frame = pd.DataFrame(report["segment_errors"])
            dimension = st.selectbox(
                "오차 비교 기준",
                list(segment_frame.dimension.unique()),
                format_func=lambda value: {
                    "cluster_name": "학습 구 유형",
                    "origin_year": "예측 기준 연도",
                    "realized_regime": "실현 하락 여부",
                }[value],
            )
            _table(
                segment_frame.loc[segment_frame.dimension.eq(dimension)],
                labels={
                    "segment": "구간",
                    "model": "모델",
                    "feature_group": "변수군",
                    "rows": "표본 수",
                    "months": "월 수",
                    "mae_pp": "MAE(%p)",
                    "rmse_pp": "RMSE(%p)",
                },
            )

    with tabs[4]:
        st.subheader("모델과 과거 평균의 오차 차이")
        comparison = d["model_error_comparison"]
        _table(
            comparison["models"],
            labels={
                "model": "모델",
                "mean_error_difference_pp": "월 평균 오차 차이(%p)",
                "effective_nonoverlap_blocks": "유효 블록 수",
                "ci_95": "95% 신뢰구간",
            },
        )
        st.warning(
            "음수는 모델 오차가 더 작다는 뜻입니다. 같은 월의 모든 구를 함께 다루며, 24개월 블록이 5개 미만이면 신뢰구간을 보류합니다. 행 가중 MAE와 월에 같은 가중치를 둔 차이는 다를 수 있습니다."
        )
        st.subheader("별도 구조적 탐색: 저금리와 고금리")
        contrast = d["structural_rate_contrast"]
        if contrast["status"] == "computed_exploratory":
            st.caption(contrast["note"])
            _table(
                [
                    {"집단": "저금리", **contrast["low_rate"]},
                    {"집단": "고금리", **contrast["high_rate"]},
                ]
            )
            st.json(
                {
                    key: contrast[key]
                    for key in (
                        "high_minus_low",
                        "welch",
                        "levene_p_naive",
                        "mann_whitney",
                        "hedges_g",
                    )
                }
            )
        else:
            st.info("서로 다른 금리 집단을 비교할 관측이 부족합니다.")
        st.info(
            "뉴스 낙관·비관에 대한 RQ1은 별도입니다. 뉴스 자료와 논조 검증 없이 금리 비교로 대체하지 않습니다."
        )
    st.download_button(
        "연구 결과 JSON 내려받기",
        json.dumps(public_metadata(report), ensure_ascii=False, indent=2),
        file_name="research_report.json",
        mime="application/json",
    )
