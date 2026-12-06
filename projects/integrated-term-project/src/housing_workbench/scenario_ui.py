"""User-supplied cost assumptions; no price forecasts or statutory tax rates."""

import math

import pandas as pd
import plotly.express as px
import streamlit as st

from housing_workbench.decision import compare_scenarios


def _input(label, key, *, minimum=0.0, maximum=1_000_000.0, default=0.0, step=100.0):
    try:
        value = float(st.query_params.get(key, default))
    except (ValueError, TypeError):
        value = default
    if not math.isfinite(value) or not minimum <= value <= maximum:
        value = default
    result = st.number_input(
        label, min_value=minimum, max_value=maximum, value=value, step=step, key=f"scenario_{key}"
    )
    st.query_params[key] = f"{result:g}"
    return result


def render_scenario(**base):
    st.subheader("추가 비용과 가격 변동 가정")
    st.caption(
        "두 경우 모두 24개월 끝에 같은 집을 보유하는 가정입니다. 만기에 매도하지 않으며, 전세보증금과 대출 원금을 소멸 비용으로 세지 않습니다."
    )
    with st.expander("거래·보유 비용과 기회수익률 입력", expanded=False):
        left, right = st.columns(2)
        with left:
            buy = _input("지금 매수의 취득·거래 비용 (만원)", "buyfee")
            holding = _input("매수 후 연간 보유 비용 (만원)", "holding")
            opportunity = _input(
                "남는 자기자본의 연 단리 수익률 가정 (%)", "opportunity", maximum=100.0, step=0.1
            )
        with right:
            rent = _input("전세 계약·이사 비용 (만원)", "rentfee")
            future = _input("24개월 뒤 매수의 거래 비용 (만원)", "futurefee")
            margin = _input("참고 안전 여유 (%p)", "safety", maximum=30.0, default=2.0, step=0.5)
        st.caption(
            "비용의 기본값 0은 실제 세금·비용이 없다는 뜻이 아닙니다. 모두 사용자가 확인해 넣는 가정이며 법정 세율·대출 한도를 자동 적용하지 않습니다. 이자 외 비용은 동일한 가계의 별도 소득에서 지급한다고 보고 할인 없이 명목 합산합니다."
        )
    change = _input(
        "24개월 가격 변동률 가정 (%)", "assumed", minimum=-90.0, maximum=100.0, step=1.0
    )
    result = compare_scenarios(
        **base,
        buy_entry_cost=buy * 10000,
        rent_entry_cost=rent * 10000,
        buy_annual_holding_cost=holding * 10000,
        rent_terminal_purchase_cost=future * 10000,
        opportunity_rate=opportunity,
        assumed_price_change_pct=change,
    )
    first, second = st.columns(2)
    first.metric("입력 가정의 비용 손익분기율", f"{result.break_even_pct:.2f}%")
    second.metric("가정상 지금 매수의 금액 차이", f"{result.buy_now_advantage / 10000:,.0f}만원")
    st.caption(
        f"금액 차이가 양수이면 이 가정에서 지금 매수 쪽의 명목 비용 차이가 작습니다. 참고 안전 여유를 더한 기준은 {result.break_even_pct + margin:.2f}%입니다. 가격 예측이나 매수 추천이 아닙니다."
    )
    rows = pd.DataFrame(
        {
            "항목": ["대출 이자 차이", "거래·보유 비용 차이", "남는 자기자본 수익 차이", "합계"],
            "지금 매수 추가 비용(만원)": [
                result.interest_difference / 10000,
                result.transaction_and_holding_difference / 10000,
                result.unused_equity_return_difference / 10000,
                result.extra_buy_cost / 10000,
            ],
        }
    )
    st.dataframe(rows, hide_index=True, width="stretch")
    curve = pd.DataFrame({"가격 변동률 가정(%)": list(range(-30, 31, 2))})
    curve["지금 매수 금액 차이(만원)"] = (
        base["purchase_price"] * curve.iloc[:, 0] / 100 - result.extra_buy_cost
    ) / 10000
    chart = px.line(
        curve,
        x="가격 변동률 가정(%)",
        y="지금 매수 금액 차이(만원)",
        title="가격 변동 가정에 따른 민감도",
    )
    chart.add_hline(y=0, line_dash="dot")
    st.plotly_chart(chart, width="stretch")
    with st.expander("민감도 데이터 표"):
        st.dataframe(curve, hide_index=True, width="stretch")
    st.info(
        "모델의 독립적인 최종 검증과 예측 구간 검증이 끝나지 않아 자동 매수·전세 판정은 보류합니다."
    )
