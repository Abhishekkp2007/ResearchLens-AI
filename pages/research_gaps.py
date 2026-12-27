import streamlit as st

from components.navbar import render_page_header


def render():
    render_page_header(
        "Opportunity discovery",
        "Research gap detection",
        "Organize questions for further investigation; suggestions are not verified findings.",
    )
    st.markdown(
        '<div class="callout"><strong>AI-generated suggestions are not available.</strong> '
        'Items on this page are example prompts for a research discussion, not gaps detected '
        'from the scientific literature.</div>',
        unsafe_allow_html=True,
    )
    st.subheader("Illustrative opportunities to investigate")
    ideas = [
        ("Long-term outcomes", "Are outcomes and follow-up periods reported consistently across populations?",
         "Candidate question · validate with a systematic search"),
        ("Population representation", "Which patient groups may be underrepresented in available studies?",
         "Candidate question · check original study characteristics"),
        ("Implementation context", "How do setting, access, and adherence affect intervention performance?",
         "Candidate question · requires contextual evidence"),
    ]
    for i, (title, body, tag) in enumerate(ideas, 1):
        st.markdown(
            f'<div class="paper-card"><div style="display:flex;justify-content:space-between;gap:12px;'
            f'align-items:flex-start"><div><div class="eyebrow">SUGGESTION {i:02d}</div>'
            f'<div class="paper-title">{title}</div><div class="paper-abstract">{body}</div></div>'
            f'<span class="pill">UNVERIFIED</span></div><div class="panel-note">{tag}</div></div>',
            unsafe_allow_html=True,
        )
    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    left, right = st.columns(2)
    with left:
        st.subheader("Missing evidence")
        st.markdown('<div class="panel"><p>Not assessed. Use a defined search strategy, '
                    'eligibility criteria, and evidence appraisal to determine what evidence is missing.</p>'
                    '</div>', unsafe_allow_html=True)
    with right:
        st.subheader("Contradictory findings")
        st.markdown('<div class="panel"><p>Not detected. Differences between studies can reflect '
                    'population, design, methods, or chance; expert review is needed.</p></div>',
                    unsafe_allow_html=True)
    st.subheader("Suggested next steps")
    st.markdown(
        "- Define population, intervention/exposure, comparator, and outcome.\n"
        "- Search trusted databases using a documented strategy.\n"
        "- Screen records and appraise quality with a suitable method.\n"
        "- Treat candidate topics as hypotheses until verified."
    )
