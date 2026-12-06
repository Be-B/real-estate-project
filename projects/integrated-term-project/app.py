"""Streamlit entry point for the Seoul housing research workbench."""

import streamlit as st

from housing_workbench.ui import render_app

st.set_page_config(
    page_title="서울 주거 의사결정 워크벤치",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="auto",
)

render_app()
