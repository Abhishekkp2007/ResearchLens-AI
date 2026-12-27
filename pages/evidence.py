import pandas as pd
import plotly.express as px
import streamlit as st

from components.data import DEMO_PAPERS
from components.navbar import render_page_header


def render():
    render_page_header(
        "Evidence synthesis",
        "Evidence analysis",
        "A structured review surface for comparing study characteristics. All sample content is illustrative.",
    )
    st.markdown(
        '<div class="callout"><strong>AI analysis is not connected.</strong> The descriptions below are '
        'demonstration placeholders and must not be interpreted as extracted findings.</div>',
        unsafe_allow_html=True,
    )
    selected = st.session_state.search_results or DEMO_PAPERS[:3]
    objectives, methodology = st.columns(2)
    with objectives:
        st.markdown('<div class="panel"><div class="eyebrow">STUDY OBJECTIVES · DEMO</div>'
                    '<h3>Example question framing</h3><p>Explore how digital interventions are evaluated '
                    'across selected illustrative records.</p><div class="panel-note">Not extracted from '
                    'a real literature review.</div></div>', unsafe_allow_html=True)
    with methodology:
        st.markdown('<div class="panel"><div class="eyebrow">METHODOLOGY · DEMO</div>'
                    '<h3>Methods to compare</h3><p>Study design, population, outcome definitions, '
                    'follow-up, and risk-of-bias considerations.</p><div class="panel-note">No formal '
                    'critical appraisal has been performed.</div></div>', unsafe_allow_html=True)
    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    st.subheader("Key findings & limitations")
    findings, limits = st.columns(2)
    with findings:
        st.markdown('<div class="panel"><h3>Key findings</h3><p>Findings are intentionally not synthesized '
                    'in this prototype. Review individual original papers before interpreting outcomes.</p>'
                    '</div>', unsafe_allow_html=True)
    with limits:
        st.markdown('<div class="panel"><h3>Limitations to assess</h3><p>Population fit · selection bias · '
                    'confounding · missing data · outcome measurement · follow-up duration</p>'
                    '</div>', unsafe_allow_html=True)

    st.markdown("<div style='height:22px'></div>", unsafe_allow_html=True)
    st.subheader("Study comparison")
    df = pd.DataFrame([{
        "Study record": paper["title"],
        "Year": paper["year"],
        "Design": paper["study_type"],
        "Sample / scope": paper["sample_size"],
        "Confidence cue": paper["confidence"],
    } for paper in selected])
    st.dataframe(df, use_container_width=True, hide_index=True)

    chart_left, chart_right = st.columns([1.2, 1], gap="large")
    with chart_left:
        st.subheader("Evidence map")
        chart_df = pd.DataFrame({
            "Study design": [p["study_type"] for p in selected],
            "Publication year": [p["year"] for p in selected],
            "Illustrative record": [f"Record {i+1}" for i in range(len(selected))],
            "Evidence cue": [p["confidence"] for p in selected],
        })
        fig = px.scatter(chart_df, x="Publication year", y="Study design", color="Evidence cue",
                         hover_name="Illustrative record",
                         color_discrete_map={"Moderate": "#16B8A6", "Low": "#4DA3FF"})
        fig.update_layout(height=270, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font_color="#AFC0D3", margin=dict(l=8,r=8,t=12,b=8),
                          xaxis=dict(gridcolor="rgba(148,163,184,.12)"))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.caption("Positions and confidence cues reflect demo records only.")
    with chart_right:
        st.subheader("Contradictory evidence")
        st.markdown('<div class="panel"><div class="panel-label">STATUS</div><h3>Not assessed</h3>'
                    '<p>Contradictions require a systematic comparison of outcomes, populations, '
                    'methods, and uncertainty. No automated contradiction detection is available here.</p>'
                    '</div>', unsafe_allow_html=True)

    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    st.subheader("Research evidence table")
    evidence_df = pd.DataFrame([{
        "Record": f"Demo {index+1}",
        "Outcome area": "Illustrative placeholder",
        "Direction": "Not assessed",
        "Evidence confidence": paper["confidence"],
        "Sample size": paper["sample_size"],
        "Limitation": "Demo content; not verified",
    } for index, paper in enumerate(selected)])
    st.dataframe(evidence_df, use_container_width=True, hide_index=True)
