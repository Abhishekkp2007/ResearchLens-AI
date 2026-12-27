from html import escape

import streamlit as st

from components.data import search_demo_papers
from components.navbar import render_page_header


def render():
    render_page_header(
        "Workspace archive",
        "Research history",
        "Session-only project history for this prototype. Entries are not persisted between sessions.",
    )
    history = st.session_state.research_history
    if not history:
        st.info("No research history in this session yet. Start a demo search to add an entry.")
        return
    st.markdown(
        '<div class="callout">History stores your research question and local demo result count '
        'in Streamlit session state. It is not saved to an account or database.</div>',
        unsafe_allow_html=True,
    )
    for index, entry in enumerate(history):
        left, open_col = st.columns([5, 1.2], vertical_alignment="center")
        with left:
            safe_question = escape(entry["question"])
            st.markdown(
                f'<div class="paper-card"><div class="paper-title">{safe_question}</div>'
                f'<div class="paper-meta">{entry["date"]} · {entry["paper_count"]} demo records · '
                f'<span style="color:#45D3BF">{entry["status"]}</span></div></div>',
                unsafe_allow_html=True,
            )
        with open_col:
            if st.button("Open research", key=f"history_open_{index}"):
                st.session_state.research_query = entry["question"]
                st.session_state.search_results = search_demo_papers(
                    entry["question"], "All domains", "All study types", 2020, 2024
                )
                st.session_state.current_page = "New Research"
                st.rerun()
