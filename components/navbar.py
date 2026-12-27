"""Common page heading and status indicators."""

import streamlit as st


def render_page_header(
    eyebrow, title, description=None, action_label=None, action_key=None, status_label="DEMO DATA"
):
    left, right = st.columns([5, 1.4], vertical_alignment="center")
    with left:
        st.markdown(f'<div class="eyebrow">{eyebrow.upper()}</div>', unsafe_allow_html=True)
        st.title(title)
        if description:
            st.caption(description)
    with right:
        st.markdown(
            f'<div style="text-align:right"><span class="pill">{status_label}</span></div>',
            unsafe_allow_html=True,
        )
        if action_label and st.button(action_label, key=action_key or f"action_{title}"):
            st.session_state.current_page = "New Research"
            st.rerun()
