import pandas as pd
import plotly.express as px
import streamlit as st

from components.cards import metric_card
from components.navbar import render_page_header


def render():
    render_page_header(
        "Research overview",
        "Good afternoon, researcher",
        "Your evidence workspace at a glance. All figures below are illustrative demo data.",
        "＋ New research",
        "dashboard_new_research",
    )
    metrics = st.columns(4)
    for col, args in zip(metrics, [
        ("Papers analyzed", "128", "Across demo projects · illustrative"),
        ("Research projects", "06", "2 active · 4 completed (demo)"),
        ("Completed analysis", "04", "Prototype activity only"),
        ("Evidence confidence", "—", "Not calculated in this demo"),
    ]):
        with col:
            metric_card(*args)

    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)
    left, right = st.columns([1.55, 1], gap="large")
    with left:
        st.subheader("Research activity")
        data = pd.DataFrame({
            "Month": ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
            "Papers reviewed": [12, 18, 14, 25, 21, 30],
            "Projects": [1, 2, 1, 3, 2, 4],
        })
        fig = px.area(data, x="Month", y="Papers reviewed", markers=True)
        fig.update_traces(line_color="#16B8A6", fillcolor="rgba(22,184,166,.12)")
        fig.update_layout(
            height=290, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font_color="#AFC0D3", margin=dict(l=8, r=8, t=15, b=8),
            xaxis=dict(showgrid=False), yaxis=dict(gridcolor="rgba(148,163,184,.12)"),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.caption("Illustrative activity timeline; not sourced from a real account.")
    with right:
        st.subheader("Research categories")
        category = pd.DataFrame({"Category": ["Cardiology", "Health informatics", "Critical care", "Other"],
                                 "Records": [32, 25, 19, 24]})
        donut = px.pie(category, names="Category", values="Records", hole=.68,
                       color_discrete_sequence=["#16B8A6", "#4DA3FF", "#8B7CFF", "#3B536E"])
        donut.update_layout(height=290, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                           font_color="#AFC0D3", margin=dict(l=4,r=4,t=12,b=4), legend=dict(orientation="h",y=-.12))
        st.plotly_chart(donut, use_container_width=True, config={"displayModeBar": False})
        st.caption("Illustrative category distribution.")

    left, right = st.columns([1.2, 1], gap="large")
    with left:
        st.subheader("Recent research activity")
        for title, meta, status in [
            ("Digital health for hypertension care", "Updated today · 8 demo records", "In review"),
            ("External validation of sepsis alerts", "Dec 20 · 12 demo records", "Completed"),
            ("Telehealth after hospital discharge", "Dec 16 · 5 demo records", "Draft"),
        ]:
            st.markdown(
                f'<div class="paper-card" style="padding:14px 17px"><b>{title}</b>'
                f'<div class="paper-meta" style="margin:5px 0 0">{meta} · <span style="color:#48D6C1">{status}</span>'
                f'</div></div>',
                unsafe_allow_html=True,
            )
    with right:
        st.subheader("Quick access")
        shortcuts = [
            ("Search papers", "New Research"),
            ("Review evidence", "Evidence Analysis"),
            ("Explore research gaps", "Research Gap Detection"),
            ("Generate a report", "Research Reports"),
        ]
        for label, destination in shortcuts:
            if st.button(f"{label}  →", key=f"shortcut_{destination}"):
                st.session_state.current_page = destination
                st.rerun()
