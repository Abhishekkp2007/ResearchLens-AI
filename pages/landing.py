import streamlit as st


def render():
    top_left, home_col, features_col, about_col, action_col = st.columns([2.4, 0.55, 0.7, 0.55, 0.9])
    with top_left:
        st.markdown(
            '<div class="brand-lockup"><span class="brand-mark">R</span>'
            '<span>ResearchLens <span style="color:#16B8A6">AI</span></span></div>',
            unsafe_allow_html=True,
        )
    with home_col:
        if st.button("Home", key="landing_home"):
            st.session_state.current_page = "Home"
            st.rerun()
    with features_col:
        st.markdown(
            '<a class="landing-nav-link" href="#features">Features</a>',
            unsafe_allow_html=True,
        )
    with about_col:
        if st.button("About", key="landing_about"):
            st.session_state.current_page = "About"
            st.rerun()
    with action_col:
        if st.button("Get started →", key="landing_get_started"):
            st.session_state.current_page = "Dashboard"
            st.rerun()
    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
    hero_left, hero_right = st.columns([1.55, 1], gap="large", vertical_alignment="center")
    with hero_left:
        st.markdown(
            '<section class="hero"><div class="eyebrow">CLINICAL RESEARCH · EVIDENCE INTELLIGENCE</div>'
            '<h1>Research Smarter.<br><span style="color:#39D2BE">Discover Deeper.</span></h1>'
            '<div class="hero-copy">A focused workspace to search, compare, and make sense of '
            'medical literature—with transparent evidence context at every step.</div></section>',
            unsafe_allow_html=True,
        )
        cta, secondary = st.columns([1, 1.25])
        with cta:
            if st.button("Start research  →", type="primary", key="landing_research"):
                st.session_state.current_page = "New Research"
                st.rerun()
        with secondary:
            if st.button("Explore the dashboard", key="landing_dashboard"):
                st.session_state.current_page = "Dashboard"
                st.rerun()
    with hero_right:
        st.markdown('<div class="eyebrow">A CLEARER RESEARCH WORKFLOW</div>', unsafe_allow_html=True)
        for number, text in [
            ("01", "Frame your research question"),
            ("02", "Review relevant study records"),
            ("03", "Compare evidence and limitations"),
            ("04", "Export a structured summary"),
        ]:
            st.markdown(
                f'<div class="workflow-node"><div class="workflow-num">{number}</div>'
                f'<div class="workflow-text">{text}</div></div>',
                unsafe_allow_html=True,
            )
        st.caption("Live literature retrieval is available; AI synthesis is not connected yet.")

    st.markdown("<div id='features' style='height:35px'></div>", unsafe_allow_html=True)
    st.markdown('<div class="eyebrow">BUILT FOR EVIDENCE-BASED EXPLORATION</div>', unsafe_allow_html=True)
    st.subheader("From scattered papers to a structured view")
    feature_cols = st.columns(3)
    features = [
        ("⌕", "Search literature", "Search live Europe PMC and OpenAlex records with practical study filters."),
        ("◈", "Compare evidence", "See study designs, limitations, and confidence cues in one workspace."),
        ("◇", "Spot what is missing", "Organize candidate research gaps for expert review—not as verified claims."),
    ]
    for col, (icon, title, copy) in zip(feature_cols, features):
        with col:
            st.markdown(
                f'<div class="panel"><div style="font-size:1.45rem;color:#34D4C1">{icon}</div>'
                f'<h3 style="margin:10px 0">{title}</h3><div class="panel-note" '
                f'style="font-size:.9rem;line-height:1.6">{copy}</div></div>',
                unsafe_allow_html=True,
            )
    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="callout"><strong style="color:#EDF7FF">Responsible by design</strong> '
        '— This academic prototype clearly separates illustrative interface content from '
        'verified research. It is not a clinical decision-support system.</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="footer-note">ResearchLens AI · Problem Statement 6: AI-Based Clinical Research & '
        'Medical Evidence Intelligence Platform</div>',
        unsafe_allow_html=True,
    )
