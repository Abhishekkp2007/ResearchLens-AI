from html import escape

import streamlit as st

from components.navbar import render_page_header


def render():
    render_page_header(
        "Workspace archive",
        "Research history",
        "Searches and retrieved paper metadata saved for this browser session.",
    )
    history = st.session_state.research_history
    if not history:
        st.info("No research history in this session yet. Run a literature search to add an entry.")
        return
    st.markdown(
        '<div class="callout">History is currently held in Streamlit session state and may not '
        'persist after the session ends. Avoid saving patient-identifying or other sensitive information.</div>',
        unsafe_allow_html=True,
    )
    for index, entry in enumerate(history):
        left, open_col = st.columns([5, 1.2], vertical_alignment="center")
        with left:
            safe_question = escape(str(entry.get("question") or "Research question not recorded"))
            sources = escape(", ".join(entry.get("sources", [])) or "Source information unavailable")
            st.markdown(
                f'<div class="paper-card"><div class="paper-title">{safe_question}</div>'
                f'<div class="paper-meta">{escape(str(entry.get("date", "")))} · '
                f'{entry.get("paper_count", 0)} retrieved records · {sources}</div></div>',
                unsafe_allow_html=True,
            )
        with open_col:
            if st.button("Open research", key=f"history_open_{index}"):
                st.session_state.research_query = entry.get("question", "")
                st.session_state.search_results = entry.get("papers", [])
                st.session_state.selected_paper = None
                st.session_state.gemini_paper_index = 0
                st.session_state.search_sources = entry.get("sources", [])
                st.session_state.search_warnings = []
                st.session_state.current_page = "New Research"
                st.rerun()
