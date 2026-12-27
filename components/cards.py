"""Reusable metric and paper cards."""

import streamlit as st


def metric_card(label, value, note):
    st.markdown(
        f'<div class="panel"><div class="panel-label">{label}</div>'
        f'<div class="panel-value">{value}</div><div class="panel-note">{note}</div></div>',
        unsafe_allow_html=True,
    )


def paper_card(paper, index):
    st.markdown(
        f'<div class="paper-card"><div class="paper-title">{paper["title"]}</div>'
        f'<div class="paper-meta">{paper["authors"]} · {paper["year"]} · '
        f'{paper["journal"]} · {paper["study_type"]}</div>'
        f'<div class="paper-abstract">{paper["abstract"]}</div>'
        f'<div style="margin-top:13px;color:#8195AC;font-size:.8rem">'
        f'Sample: {paper["sample_size"]} &nbsp;·&nbsp; '
        f'<a href="{paper["url"]}" target="_blank" style="color:#65B3FF">DOI / source ↗</a>'
        f'</div></div>',
        unsafe_allow_html=True,
    )
    with st.expander("Record details", expanded=False):
        st.write(f"**Domain:** {paper['domain']} · **Evidence confidence:** {paper['confidence']}")
        st.code(paper["doi"], language=None)
