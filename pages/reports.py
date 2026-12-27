import streamlit as st

from components.navbar import render_page_header
from components.reporting import build_report, create_pdf


def render():
    render_page_header(
        "Research deliverables",
        "Research reports",
        "Generate an exportable demonstration summary from the current workspace selection.",
    )
    st.markdown(
        '<div class="callout">This report builder formats a transparent demo summary. It does not '
        'generate AI conclusions, verified citations, or clinical recommendations.</div>',
        unsafe_allow_html=True,
    )
    question = st.text_input(
        "Research question",
        value=st.session_state.research_query,
        placeholder="Enter the question to include in your report",
        key="report_question",
    )
    report_sections = [
        "Executive Summary", "Literature Overview", "Key Findings", "Study Comparison",
        "Contradictory Evidence", "Research Gaps", "Evidence Confidence",
        "References and Citations",
    ]
    st.multiselect("Include sections", report_sections, default=report_sections, key="report_sections")
    if st.button("Generate demonstration report", type="primary", key="generate_report"):
        st.session_state.generated_report = build_report(
            question,
            st.session_state.search_results,
            st.session_state.report_sections,
        )
    if st.session_state.generated_report:
        st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
        st.subheader("Report preview")
        st.text_area("Generated summary", st.session_state.generated_report, height=440, disabled=True)
        export_col, pdf_col = st.columns([1, 1])
        with export_col:
            st.download_button(
                "Export research summary (.txt)",
                data=st.session_state.generated_report,
                file_name="researchlens_demo_summary.txt",
                mime="text/plain",
                key="download_report_txt",
            )
        with pdf_col:
            st.download_button(
                "Download PDF",
                data=create_pdf(st.session_state.generated_report),
                file_name="researchlens_demo_summary.pdf",
                mime="application/pdf",
                key="download_report_pdf",
            )
    else:
        st.markdown(
            '<div class="panel"><div class="eyebrow">REPORT STRUCTURE</div>'
            '<h3>Ready when you are</h3><p>Build a report preview with an executive summary, '
            'literature overview, comparison, limitations, research gaps, confidence caveats, '
            'and illustrative references.</p></div>',
            unsafe_allow_html=True,
        )
