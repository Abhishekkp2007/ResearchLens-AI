import streamlit as st

from components.data import initialize_state
from components.sidebar import render_sidebar
from components.styles import load_styles
from pages import dashboard, evidence, history, landing, research, research_gaps, reports


st.set_page_config(
    page_title="ResearchLens AI | Medical Evidence Intelligence",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_styles()
initialize_state()
page = render_sidebar()

page_renderers = {
    "Home": landing.render,
    "Dashboard": dashboard.render,
    "New Research": research.render,
    "Evidence Analysis": evidence.render,
    "Research Gap Detection": research_gaps.render,
    "Research Reports": reports.render,
    "Research History": history.render,
}

if page in page_renderers:
    page_renderers[page]()
elif page == "Settings":
    st.markdown('<div class="eyebrow">WORKSPACE PREFERENCES</div>', unsafe_allow_html=True)
    st.title("Settings")
    st.caption("Prototype preferences for this browser session.")
    st.info("Settings are temporary in this demo and are not saved to an account.")
    st.toggle("Show illustrative demo data", value=True, disabled=True)
    st.selectbox("Preferred evidence view", ["Concise summaries", "Detailed study cards"])
elif page == "About":
    st.markdown('<div class="eyebrow">ABOUT THE PLATFORM</div>', unsafe_allow_html=True)
    st.title("ResearchLens AI")
    st.write(
        "A presentation-ready prototype for exploring clinical research workflows. "
        "This app currently uses a small, static illustrative dataset and does not connect "
        "to PubMed, clinical databases, or an AI model."
    )
    st.warning(
        "Not for clinical decision-making. Verify findings in original publications and "
        "consult qualified professionals."
    )
