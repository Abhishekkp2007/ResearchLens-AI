from datetime import date
import time

import streamlit as st

from components.cards import paper_card
from components.literature import LiteratureSearchError, search_literature
from components.navbar import render_page_header


DOMAINS = [
    "All domains",
    "Cardiology",
    "Critical care",
    "Endocrinology",
    "Health informatics",
    "Oncology",
    "Primary care",
    "Public health",
]
STUDY_TYPES = [
    "All study types",
    "Clinical trial",
    "Systematic review",
    "Meta-analysis",
    "Observational study",
    "Qualitative study",
]


def render():
    current_year = date.today().year
    min_year = max(1800, current_year - 40)
    render_page_header(
        "Literature workspace",
        "Search research papers",
        "Search live records from Europe PMC and OpenAlex. Retrieved metadata is shown separately from any future AI-generated analysis.",
        status_label="LIVE SOURCES",
    )
    st.markdown(
        '<div class="callout">Live scientific literature search · Results are retrieved records, '
        'not AI-generated papers or summaries. Do not enter patient-identifying or other sensitive information.</div>',
        unsafe_allow_html=True,
    )
    with st.form("research_search_form"):
        query = st.text_input(
            "Research question or keywords",
            value=st.session_state.research_query,
            max_chars=500,
            placeholder="e.g., remote monitoring for hypertension management",
        )
        domain_col, keyword_col = st.columns([1, 1])
        with domain_col:
            domain = st.selectbox("Research domain", DOMAINS)
        with keyword_col:
            keyword_hint = st.text_input("Additional keywords", placeholder="adherence, outcomes…")
        with st.expander("Advanced filters", expanded=True):
            year_col, study_col = st.columns(2)
            with year_col:
                year_range = st.slider(
                    "Publication year",
                    min_year,
                    current_year,
                    (max(min_year, current_year - 10), current_year),
                )
            with study_col:
                study_type = st.selectbox("Study type", STUDY_TYPES)
        submitted = st.form_submit_button("⌕  Search literature", type="primary")

    if submitted:
        query_parts = [query.strip(), keyword_hint.strip()]
        if domain != "All domains":
            query_parts.append(domain)
        search_query = " ".join(part for part in query_parts if part)
        try:
            with st.spinner("Searching Europe PMC and OpenAlex…"):
                response = search_literature(
                    search_query,
                    year_range[0],
                    year_range[1],
                    study_type=study_type,
                )
            st.session_state.research_query = search_query
            st.session_state.search_results = response.papers
            st.session_state.selected_paper = None
            st.session_state.gemini_paper_index = 0
            st.session_state.search_sources = response.sources_searched
            st.session_state.search_warnings = response.warnings
            st.session_state.research_history.insert(0, {
                "question": search_query,
                "date": date.today().isoformat(),
                "searched_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "paper_count": len(response.papers),
                "status": "Search completed",
                "papers": response.papers,
                "sources": response.sources_searched,
            })
        except (ValueError, LiteratureSearchError) as error:
            st.session_state.search_results = []
            st.session_state.selected_paper = None
            st.session_state.gemini_paper_index = 0
            st.session_state.search_sources = []
            st.session_state.search_warnings = []
            st.error(str(error))

    results = st.session_state.search_results
    sources = st.session_state.get("search_sources", [])
    warnings = st.session_state.get("search_warnings", [])
    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    result_col, state_col = st.columns([3, 1])
    with result_col:
        st.subheader(f"Search results · {len(results)} records")
    with state_col:
        source_label = ", ".join(sources) if sources else "NO SEARCH YET"
        st.markdown(
            f'<div style="text-align:right"><span class="pill">{source_label}</span></div>',
            unsafe_allow_html=True,
        )
    for warning in warnings:
        st.warning(warning)
    if results:
        for index, paper in enumerate(results):
            paper_card(paper, index)
    elif sources:
        st.info(
            "No records with the selected metadata and filters were returned. "
            "This does not establish that no relevant literature exists."
        )
    else:
        st.info("Enter a research question or keywords and run a search to retrieve published records.")
