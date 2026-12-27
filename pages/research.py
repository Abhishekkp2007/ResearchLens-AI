import streamlit as st
from datetime import date

from components.cards import paper_card
from components.data import DEMO_PAPERS, search_demo_papers
from components.navbar import render_page_header


def render():
    render_page_header(
        "Literature workspace",
        "Search research papers",
        "Search the built-in illustrative collection. No external literature database is queried.",
    )
    st.markdown(
        '<div class="callout">Demo search only · Results are fabricated interface examples, '
        'not real publications or clinical evidence.</div>',
        unsafe_allow_html=True,
    )
    domains = ["All domains"] + sorted({paper["domain"] for paper in DEMO_PAPERS})
    study_types = ["All study types"] + sorted({paper["study_type"] for paper in DEMO_PAPERS})
    with st.form("research_search_form"):
        query = st.text_input(
            "Research question or keywords",
            value=st.session_state.research_query,
            placeholder="e.g., remote monitoring for hypertension management",
        )
        domain_col, keyword_col = st.columns([1, 1])
        with domain_col:
            domain = st.selectbox("Research domain", domains)
        with keyword_col:
            keyword_hint = st.text_input("Additional keywords", placeholder="adherence, outcomes…")
        with st.expander("Advanced filters", expanded=True):
            year_col, study_col = st.columns(2)
            with year_col:
                year_range = st.slider("Publication year", 2020, 2024, (2020, 2024))
            with study_col:
                study_type = st.selectbox("Study type", study_types)
        submitted = st.form_submit_button("⌕  Search demo collection", type="primary")

    if submitted:
        combined_query = " ".join(part for part in (query, keyword_hint) if part).strip()
        st.session_state.research_query = query
        st.session_state.search_results = search_demo_papers(
            combined_query, domain, study_type, year_range[0], year_range[1]
        )
        if query.strip():
            st.session_state.research_history.insert(0, {
                "question": query.strip(),
                "date": date.today().isoformat(),
                "paper_count": len(st.session_state.search_results),
                "status": "Demo search",
            })
    results = st.session_state.search_results
    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    result_col, state_col = st.columns([3, 1])
    with result_col:
        st.subheader(f"Search results · {len(results)} records")
    with state_col:
        st.markdown('<div style="text-align:right"><span class="pill">LOCAL DEMO COLLECTION</span></div>', unsafe_allow_html=True)
    if results:
        for index, paper in enumerate(results):
            paper_card(paper, index)
    else:
        st.info("No records in the small local demo collection match these filters. This does not mean no literature exists.")
