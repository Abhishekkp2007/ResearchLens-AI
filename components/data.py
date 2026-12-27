"""Illustrative local data and session-state helpers for the prototype."""

from datetime import date


DEMO_PAPERS = [
    {
        "title": "Digital health interventions for hypertension management: a systematic review",
        "authors": "M. Patel, A. Rivera, J. Kim",
        "year": 2024,
        "journal": "Journal of Digital Health",
        "study_type": "Systematic review",
        "domain": "Cardiology",
        "sample_size": "18 studies",
        "doi": "10.0000/demo.2024.001",
        "url": "https://doi.org/10.0000/demo.2024.001",
        "abstract": (
            "This illustrative review summarizes remote monitoring and mobile health "
            "interventions used in hypertension care. Reported outcomes varied by "
            "intervention intensity, follow-up duration, and adherence."
        ),
        "confidence": "Moderate",
    },
    {
        "title": "Remote blood pressure monitoring and medication adherence in primary care",
        "authors": "L. Chen, R. Williams, S. Ahmed",
        "year": 2023,
        "journal": "Primary Care Research",
        "study_type": "Randomized controlled trial",
        "domain": "Cardiology",
        "sample_size": "240 participants",
        "doi": "10.0000/demo.2023.014",
        "url": "https://doi.org/10.0000/demo.2023.014",
        "abstract": (
            "In this fictional example trial, a remote monitoring program was compared "
            "with usual care. The example highlights the importance of adherence "
            "measurement and transparent reporting of follow-up."
        ),
        "confidence": "Low",
    },
    {
        "title": "Machine learning models for early sepsis alerts: external validation review",
        "authors": "P. Nair, E. Johnson, F. Costa",
        "year": 2022,
        "journal": "Clinical Informatics Review",
        "study_type": "Systematic review",
        "domain": "Critical Care",
        "sample_size": "32 validation cohorts",
        "doi": "10.0000/demo.2022.032",
        "url": "https://doi.org/10.0000/demo.2022.032",
        "abstract": (
            "This illustrative review compares external validation approaches for "
            "sepsis alert models and describes variation in calibration, populations, "
            "and outcome definitions."
        ),
        "confidence": "Moderate",
    },
    {
        "title": "Telehealth follow-up after hospital discharge: a pragmatic cohort study",
        "authors": "D. Okafor, K. Martin, Y. Sato",
        "year": 2021,
        "journal": "Health Services Evidence",
        "study_type": "Observational study",
        "domain": "Health Services",
        "sample_size": "1,120 participants",
        "doi": "10.0000/demo.2021.008",
        "url": "https://doi.org/10.0000/demo.2021.008",
        "abstract": (
            "A fictional cohort example exploring telehealth follow-up after discharge. "
            "Observed associations should not be interpreted as causal effects."
        ),
        "confidence": "Low",
    },
    {
        "title": "Patient perspectives on AI-supported diagnostic pathways",
        "authors": "N. Brooks, I. Hassan, C. Lee",
        "year": 2024,
        "journal": "Journal of Patient Experience",
        "study_type": "Qualitative study",
        "domain": "Health Informatics",
        "sample_size": "36 interviews",
        "doi": "10.0000/demo.2024.026",
        "url": "https://doi.org/10.0000/demo.2024.026",
        "abstract": (
            "This demonstration record represents a qualitative study of patient "
            "experiences with AI-supported care pathways. Themes are illustrative "
            "and are not extracted from a real publication."
        ),
        "confidence": "Low",
    },
    {
        "title": "Exercise and sleep quality in adults with type 2 diabetes",
        "authors": "A. Morgan, P. Gupta, T. Silva",
        "year": 2020,
        "journal": "Evidence in Endocrinology",
        "study_type": "Randomized controlled trial",
        "domain": "Endocrinology",
        "sample_size": "186 participants",
        "doi": "10.0000/demo.2020.019",
        "url": "https://doi.org/10.0000/demo.2020.019",
        "abstract": (
            "An illustrative trial record for demonstrating filters, comparison views, "
            "and report generation in the interface."
        ),
        "confidence": "Low",
    },
]


def initialize_state():
    """Set up session-only workspace state without overwriting user input."""
    defaults = {
        "current_page": "Home",
        "research_query": "",
        "search_results": DEMO_PAPERS[:],
        "research_history": [
            {
                "question": "How are digital tools used in hypertension care?",
                "date": date(2026, 12, 20).isoformat(),
                "paper_count": 8,
                "status": "Demo project",
            },
            {
                "question": "What is known about external validation of sepsis alerts?",
                "date": date(2026, 12, 12).isoformat(),
                "paper_count": 12,
                "status": "Demo project",
            },
        ],
        "generated_report": "",
    }
    import streamlit as st

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def search_demo_papers(query, domain, study_type, start_year, end_year):
    """Filter the fixed demonstration corpus; this does not query external sources."""
    terms = [term.lower() for term in query.split() if len(term) > 2]
    matches = []
    for paper in DEMO_PAPERS:
        searchable = " ".join(
            [paper["title"], paper["abstract"], paper["journal"], paper["domain"]]
        ).lower()
        if terms and not any(term in searchable for term in terms):
            continue
        if domain != "All domains" and paper["domain"] != domain:
            continue
        if study_type != "All study types" and paper["study_type"] != study_type:
            continue
        if not start_year <= paper["year"] <= end_year:
            continue
        matches.append(paper)
    return matches
