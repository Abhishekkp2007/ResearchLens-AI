"""Reusable metric and paper cards."""

from html import escape
from urllib.parse import urlparse

import streamlit as st


def metric_card(label, value, note):
    label = escape(str(label))
    value = escape(str(value))
    note = escape(str(note))
    st.markdown(
        f'<div class="panel"><div class="panel-label">{label}</div>'
        f'<div class="panel-value">{value}</div><div class="panel-note">{note}</div></div>',
        unsafe_allow_html=True,
    )


def paper_card(paper, index):
    title = escape(str(paper.get("title") or "Title not reported"))
    authors = escape(str(paper.get("authors") or "Authors not reported"))
    year = escape(str(paper.get("year") or "Year not reported"))
    journal = escape(str(paper.get("journal") or "Journal not reported"))
    study_type = escape(str(paper.get("study_type") or "Not reported"))
    source = escape(str(paper.get("source") or "Source not reported"))
    abstract = escape(
        str(paper.get("abstract") or "Abstract not available from retrieved metadata.")
    )
    doi = escape(str(paper.get("doi") or "Not reported"))
    pmid = escape(str(paper.get("pmid") or "Not reported"))
    url = paper.get("url") or ""
    parsed_url = urlparse(url)
    if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
        url = ""
    safe_url = escape(url, quote=True)
    source_link = (
        f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer" '
        f'style="color:#65B3FF">Open original/source record ↗</a>'
        if safe_url else "Original/source link unavailable"
    )
    st.markdown(
        f'<div class="paper-card"><div class="paper-title">{title}</div>'
        f'<div class="paper-meta">{authors} · {year} · {journal} · {study_type}</div>'
        f'<div class="paper-abstract">{abstract}</div>'
        f'<div style="margin-top:13px;color:#8195AC;font-size:.8rem">'
        f'Source: {source} &nbsp;·&nbsp; DOI: {doi} &nbsp;·&nbsp; PMID: {pmid}<br>'
        f'{source_link}'
        f'</div></div>',
        unsafe_allow_html=True,
    )
    if st.button(
        "Select for AI Analysis",
        key=f"select_for_ai_{index}",
        type="secondary",
    ):
        st.session_state.selected_paper = dict(paper)
        st.session_state.gemini_paper_index = index
        st.session_state.current_page = "Evidence Analysis"
        st.rerun()
    with st.expander("Record details", expanded=False):
        st.write(f"**Publication types from source metadata:** {paper.get('study_type') or 'Not reported'}")
        st.write(f"**Abstract:** {'Retrieved' if paper.get('abstract') else 'Not available'}")
        st.write(f"**Record source:** {paper.get('source') or 'Not reported'}")
        if paper.get("doi"):
            st.code(paper["doi"], language=None)
