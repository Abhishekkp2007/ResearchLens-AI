import pandas as pd
import plotly.express as px
import streamlit as st

from components.gemini_analysis import (
    GeminiAnalysisError,
    analyze_abstract,
    get_streamlit_api_key,
    paper_cache_key,
)
from components.navbar import render_page_header


def render():
    render_page_header(
        "Evidence synthesis",
        "Evidence analysis",
        "Use Gemini to summarize retrieved abstracts and extract quote-supported study details.",
        status_label="ABSTRACT ANALYSIS",
    )
    st.markdown(
        '<div class="callout">AI-generated summaries are interpretations, not direct quotes. '
        'Extracted methodology, sample size, findings, and limitations are displayed only with '
        'matching verbatim excerpts from the retrieved abstract. No full text or clinical advice.</div>',
        unsafe_allow_html=True,
    )
    selected = st.session_state.search_results
    if not selected:
        st.info("Run a literature search to compare retrieved publication metadata here.")
        return
    saved_paper = st.session_state.get("selected_paper")
    saved_index = next(
        (
            index for index, paper in enumerate(selected)
            if isinstance(saved_paper, dict)
            and paper_cache_key(paper) == paper_cache_key(saved_paper)
        ),
        0,
    )
    if saved_paper is not None and not any(
        isinstance(saved_paper, dict)
        and paper_cache_key(paper) == paper_cache_key(saved_paper)
        for paper in selected
    ):
        st.session_state.selected_paper = None
        st.session_state.gemini_paper_index = 0
        saved_paper = None
    elif "gemini_paper_index" not in st.session_state:
        st.session_state.gemini_paper_index = saved_index

    st.subheader("Analyze a retrieved abstract")
    st.caption(
        "The selected abstract and optional question are sent to Google Gemini for analysis. "
        "Only abstracts retrieved by the literature search are supplied; full text is not fetched."
    )
    with st.form("gemini_analysis_form"):
        paper_index = st.selectbox(
            "Retrieved paper",
            options=list(range(len(selected))),
            format_func=lambda index: (
                f"[{index + 1}] {selected[index].get('title', 'Title not reported')} "
                f"({selected[index].get('year') or 'Year not reported'})"
            ),
            key="gemini_paper_index",
        )
        question = st.text_input(
            "Optional question about this abstract",
            max_chars=1000,
            placeholder="e.g., What study design does the abstract report?",
            key="gemini_abstract_question",
        )
        analyze_clicked = st.form_submit_button(
            "Analyze with Gemini AI",
            type="primary",
        )
    analyzed_paper = selected[paper_index]
    analysis_key = paper_cache_key(analyzed_paper)
    st.markdown("**Selected paper**")
    st.text(analyzed_paper.get("title") or "Title not reported")
    st.caption(
        f"DOI: {analyzed_paper.get('doi') or 'Not reported'} · "
        f"PMID: {analyzed_paper.get('pmid') or 'Not reported'}"
    )
    if analyze_clicked:
        st.session_state.selected_paper = dict(analyzed_paper)
        api_key = get_streamlit_api_key()
        if not api_key:
            st.error(
                "Gemini API key is missing. Set GEMINI_API_KEY as a local environment "
                "variable or add GEMINI_API_KEY to Streamlit Secrets, then retry."
            )
        else:
            try:
                with st.spinner("Analyzing the retrieved abstract with Gemini…"):
                    analysis = analyze_abstract(
                        analyzed_paper,
                        api_key,
                        question=question,
                    )
                st.session_state.gemini_analyses[analysis_key] = analysis
                st.success("Abstract analysis complete. Review the quoted evidence and source.")
            except (GeminiAnalysisError, ValueError) as error:
                st.error(str(error))

    analysis = st.session_state.gemini_analyses.get(analysis_key)
    if analysis:
        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        st.subheader("AI-generated abstract summary")
        st.caption("AI interpretation of the retrieved abstract; not a direct quotation.")
        st.text(analysis["abstract_summary"])
        st.caption("Summary interpretation references source [1] below.")
        st.caption("Supporting excerpts from the retrieved abstract")
        for quote in analysis["summary_quotes"]:
            st.code(quote, language=None)

        st.subheader("Evidence interpretation")
        st.caption("AI interpretation, separate from extracted details; source [1] only.")
        if analysis["evidence_interpretation"]:
            st.text(analysis["evidence_interpretation"])
            for quote in analysis["interpretation_quotes"]:
                st.code(quote, language=None)
        else:
            st.info(
                "Not reported: Gemini did not return an interpretation with matching "
                "supporting excerpts from this abstract."
            )

        st.subheader("Evidence extracted from the abstract")
        st.caption("These extracted details and quotes refer to source [1] below.")
        method_col, sample_col = st.columns(2)
        with method_col:
            st.markdown("**Methodology**")
            if analysis["methodology"]:
                st.text(analysis["methodology"]["text"])
                st.code(analysis["methodology"]["quote"], language=None)
            else:
                st.caption("Not reported in retrieved abstract.")
        with sample_col:
            st.markdown("**Sample size**")
            if analysis["sample_size"]:
                st.text(analysis["sample_size"]["text"])
                st.code(analysis["sample_size"]["quote"], language=None)
            else:
                st.caption("Not reported in retrieved abstract.")

        finding_col, limitation_col = st.columns(2)
        with finding_col:
            st.markdown("**Key findings · abstract-reported**")
            if analysis["key_findings"]:
                for item in analysis["key_findings"]:
                    st.text(item["text"])
                    st.code(item["quote"], language=None)
            else:
                st.caption("Not reported in retrieved abstract.")
        with limitation_col:
            st.markdown("**Limitations · abstract-reported**")
            if analysis["limitations"]:
                for item in analysis["limitations"]:
                    st.text(item["text"])
                    st.code(item["quote"], language=None)
            else:
                st.caption("Not reported in retrieved abstract.")

        if question.strip():
            st.subheader("Evidence-grounded response")
            if analysis["question_answer"]:
                st.text(analysis["question_answer"])
                for quote in analysis["answer_quotes"]:
                    st.code(quote, language=None)
            else:
                st.info(
                    "No response was shown because Gemini did not provide a matching "
                    "supporting excerpt from the abstract."
                )
        if analysis["rejected_unsupported_items"]:
            st.warning(
                "Some generated extraction items were omitted because their supporting "
                "quotes did not match the retrieved abstract."
            )

        citation = analysis["citation"]
        citation_text = (
            f"[1] {citation['authors']} ({citation['year'] or 'year not reported'}). "
            f"{citation['title']}. {citation['journal']}. "
            f"DOI: {citation.get('doi') or 'Not reported'}. "
            f"PMID: {citation.get('pmid') or 'Not reported'}."
        )
        st.subheader("Source reference")
        st.text(citation_text)
        if citation.get("url"):
            st.link_button("Open source paper [1]", citation["url"])
        st.caption(analysis["source_scope"])

    objectives, methodology = st.columns(2)
    with objectives:
        st.markdown('<div class="panel"><div class="eyebrow">RESEARCH QUESTION</div>'
                    '<h3>Current search</h3><p>Review the returned publication records relevant to '
                    'the active search.</p><div class="panel-note">This is not an evidence synthesis.</div>'
                    '</div>', unsafe_allow_html=True)
    with methodology:
        st.markdown('<div class="panel"><div class="eyebrow">SOURCE METADATA</div>'
                    '<h3>Available fields</h3><p>Publication year, source-reported type, journal, '
                    'and abstract when returned by the literature APIs.</p><div class="panel-note">'
                    'No full-text analysis or formal critical appraisal has been performed.</div></div>',
                    unsafe_allow_html=True)
    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    st.subheader("Evidence review status")
    findings, limits = st.columns(2)
    with findings:
        st.markdown('<div class="panel"><h3>Abstract findings</h3><p>Quote-supported findings appear above '
                    'after an explicit Gemini analysis. They reflect abstract reporting only and are not '
                    'independently verified.</p>'
                    '</div>', unsafe_allow_html=True)
    with limits:
        st.markdown('<div class="panel"><h3>Limitations</h3><p>Only limitations explicitly identified in '
                    'the retrieved abstract can be extracted. The paper may report additional limitations '
                    'in full text, which this phase does not retrieve.</p>'
                    '</div>', unsafe_allow_html=True)

    st.markdown("<div style='height:22px'></div>", unsafe_allow_html=True)
    st.subheader("Study comparison")
    analyses = st.session_state.gemini_analyses
    df = pd.DataFrame([
        {
            "Study record": paper["title"],
            "Year": paper["year"],
            "Source-reported type": paper["study_type"],
            "Extracted methodology": (
                analyses.get(paper_cache_key(paper), {}).get("methodology") or {}
            ).get("text", "Not extracted"),
            "Extracted sample size": (
                analyses.get(paper_cache_key(paper), {}).get("sample_size") or {}
            ).get("text", "Not extracted"),
            "Evidence assessment": "Not assessed",
        }
        for paper in selected
    ])
    st.dataframe(df, hide_index=True)

    chart_left, chart_right = st.columns([1.2, 1], gap="large")
    with chart_left:
        st.subheader("Evidence map")
        chart_df = pd.DataFrame({
            "Study design": [p["study_type"] for p in selected],
            "Publication year": [p["year"] for p in selected],
            "Retrieved paper": [f"Paper {i+1}" for i in range(len(selected))],
            "Assessment status": [p["confidence"] for p in selected],
        })
        fig = px.scatter(chart_df, x="Publication year", y="Study design", color="Assessment status",
                         hover_name="Retrieved paper",
                         color_discrete_map={"Moderate": "#16B8A6", "Low": "#4DA3FF"})
        fig.update_layout(height=270, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font_color="#AFC0D3", margin=dict(l=8,r=8,t=12,b=8),
                          xaxis=dict(gridcolor="rgba(148,163,184,.12)"))
        st.plotly_chart(fig, config={"displayModeBar": False})
        st.caption("Points reflect retrieved publication metadata; no evidence strength is assessed.")
    with chart_right:
        st.subheader("Contradictory evidence")
        st.markdown('<div class="panel"><div class="panel-label">STATUS</div><h3>Not assessed</h3>'
                    '<p>Contradictions require a systematic comparison of outcomes, populations, '
                    'methods, and uncertainty. No automated contradiction detection is available here.</p>'
                    '</div>', unsafe_allow_html=True)

    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    st.subheader("Research evidence table")
    evidence_df = pd.DataFrame([{
        "Record": f"Paper {index+1}",
        "Outcome area": "Review quote-supported findings above",
        "Direction": "Not assessed",
        "Evidence confidence": "Not assessed",
        "Sample size": (
            analyses.get(paper_cache_key(paper), {}).get("sample_size") or {}
        ).get("text", "Not extracted"),
        "Limitation": "; ".join(
            item["text"]
            for item in analyses.get(paper_cache_key(paper), {}).get("limitations", [])
        ) or "Not extracted",
    } for index, paper in enumerate(selected)])
    st.dataframe(evidence_df, hide_index=True)
