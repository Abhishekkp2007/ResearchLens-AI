"""Custom in-app navigation."""

import streamlit as st


NAV_ITEMS = [
    ("Home", "⌂"),
    ("Dashboard", "▦"),
    ("New Research", "⌕"),
    ("Evidence Analysis", "◈"),
    ("Research Gap Detection", "◇"),
    ("Research Reports", "▤"),
    ("Research History", "◷"),
    ("Settings", "⚙"),
    ("About", "ⓘ"),
]


def render_sidebar():
    current = st.session_state.get("current_page", "Home")
    with st.sidebar:
        st.markdown(
            '<div class="brand-lockup"><span class="brand-mark">R</span>'
            '<span>ResearchLens <span style="color:#16B8A6">AI</span></span></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div style="color:#71839B;font-size:.75rem;margin:8px 0 22px 42px">'
            "MEDICAL EVIDENCE INTELLIGENCE</div>",
            unsafe_allow_html=True,
        )
        st.markdown('<div class="eyebrow">WORKSPACE</div>', unsafe_allow_html=True)
        for label, icon in NAV_ITEMS:
            active = current == label
            if active:
                st.markdown(
                    f'<div style="padding:10px 12px;margin:2px 0 4px;'
                    f'border-radius:10px;background:rgba(22,184,166,.12);'
                    f'border:1px solid rgba(22,184,166,.22);color:#B9FFF4;'
                    f'font-weight:700">{icon} &nbsp; {label}</div>',
                    unsafe_allow_html=True,
                )
            elif st.button(f"{icon}   {label}", key=f"nav_{label}"):
                st.session_state.current_page = label
                st.rerun()
        st.markdown(
            '<div style="height:16px"></div><div class="callout">'
            '<strong style="color:#EAF3FC">Research workspace</strong><br>'
            '<span style="font-size:.8rem">Live literature search and a human-reviewed LangGraph evidence workflow.</span>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="footer-note">ResearchLens AI · Capstone prototype</div>',
            unsafe_allow_html=True,
        )
    return current
