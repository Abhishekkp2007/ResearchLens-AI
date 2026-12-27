import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from components.gemini_analysis import (
    GEMINI_TIMEOUT_MESSAGE,
    GeminiAnalysisError,
    paper_cache_key,
)


PAPER = {
    "title": "Retrieved study",
    "authors": "A. Author",
    "year": 2024,
    "journal": "Research Journal",
    "doi": "10.1234/real-study",
    "pmid": "123456",
    "abstract": "A retrieved abstract.",
    "study_types": [],
    "study_type": "Not reported in source metadata",
    "source": "Europe PMC",
    "sources": ["Europe PMC"],
    "url": "https://doi.org/10.1234/real-study",
    "sample_size": "Not extracted",
    "confidence": "Not assessed",
}


class EvidencePageTests(unittest.TestCase):
    def test_selecting_a_search_result_opens_analysis_with_that_paper(self):
        second_paper = {**PAPER, "title": "Second retrieved study", "doi": "10.1234/second"}
        app = AppTest.from_file(r"..\app.py")
        app.session_state["current_page"] = "New Research"
        app.session_state["search_results"] = [PAPER, second_paper]
        app.run(timeout=20)

        self.assertFalse(app.exception)
        app.button(key="select_for_ai_1").click().run(timeout=20)

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["current_page"], "Evidence Analysis")
        self.assertEqual(app.session_state["selected_paper"]["title"], second_paper["title"])
        self.assertEqual(app.selectbox(key="gemini_paper_index").value, 1)
        self.assertTrue(any("Analyze with Gemini AI" in button.label for button in app.form_submit_button))
        self.assertTrue(any(second_paper["title"] in item.value for item in app.text))

    def test_selected_paper_analysis_renders_interpretation_extractions_and_source_link(self):
        analysis = {
            "abstract_summary": "Adherence improved in the reported trial.",
            "summary_quotes": ["The intervention improved adherence at 12 weeks."],
            "evidence_interpretation": "The abstract reports an adherence outcome at 12 weeks.",
            "interpretation_quotes": ["improved adherence at 12 weeks"],
            "methodology": {
                "text": "Randomized controlled trial",
                "quote": "We conducted a randomized controlled trial in 120 adults.",
            },
            "sample_size": {"text": "120 adults", "quote": "in 120 adults."},
            "key_findings": [{
                "text": "Adherence improved.",
                "quote": "The intervention improved adherence at 12 weeks.",
            }],
            "limitations": [{
                "text": "Single-center follow-up.",
                "quote": "Follow-up was limited to a single center.",
            }],
            "question_answer": None,
            "answer_quotes": [],
            "citation": {
                "title": PAPER["title"],
                "authors": PAPER["authors"],
                "year": PAPER["year"],
                "journal": PAPER["journal"],
                "doi": PAPER["doi"],
                "pmid": PAPER["pmid"],
                "url": PAPER["url"],
            },
            "source_scope": "Retrieved abstract only; no full-text analysis was performed.",
            "rejected_unsupported_items": 0,
        }
        app = AppTest.from_file(r"..\app.py")
        app.session_state["current_page"] = "Evidence Analysis"
        app.session_state["search_results"] = [PAPER]
        app.session_state["selected_paper"] = PAPER
        app.session_state["gemini_analyses"] = {paper_cache_key(PAPER): analysis}
        app.run(timeout=20)

        self.assertFalse(app.exception)
        rendered_text = [element.value for element in app.text]
        self.assertIn(analysis["abstract_summary"], rendered_text)
        self.assertIn(analysis["evidence_interpretation"], rendered_text)
        self.assertIn("120 adults", rendered_text)
        self.assertTrue(any("Evidence interpretation" in item.value for item in app.subheader))
        self.assertEqual(app.link_button[0].url, PAPER["url"])

    def test_missing_gemini_key_shows_setup_error_without_crashing(self):
        with patch("pages.evidence.get_streamlit_api_key", return_value=None):
            app = AppTest.from_file(r"..\app.py")
            app.session_state["current_page"] = "Evidence Analysis"
            app.session_state["search_results"] = [PAPER]
            app.run(timeout=20)

            self.assertFalse(app.exception)
            app.form_submit_button[0].click().run(timeout=20)

        self.assertFalse(app.exception)
        self.assertTrue(
            any("Gemini API key is missing" in alert.value for alert in app.error)
        )

    def test_gemini_timeout_is_shown_as_friendly_page_error(self):
        with patch("pages.evidence.get_streamlit_api_key", return_value="test-key"), patch(
            "pages.evidence.analyze_abstract",
            side_effect=GeminiAnalysisError(GEMINI_TIMEOUT_MESSAGE),
        ):
            app = AppTest.from_file(r"..\app.py")
            app.session_state["current_page"] = "Evidence Analysis"
            app.session_state["search_results"] = [PAPER]
            app.session_state["selected_paper"] = PAPER
            app.run(timeout=20)

            self.assertFalse(app.exception)
            app.form_submit_button[0].click().run(timeout=20)

        self.assertFalse(app.exception)
        self.assertTrue(any(alert.value == GEMINI_TIMEOUT_MESSAGE for alert in app.error))

    def test_gemini_503_is_shown_as_friendly_page_error(self):
        error_message = (
            "Gemini is temporarily unavailable due to high demand. Please try again later."
        )
        with patch("pages.evidence.get_streamlit_api_key", return_value="test-key"), patch(
            "pages.evidence.analyze_abstract",
            side_effect=GeminiAnalysisError(error_message),
        ):
            app = AppTest.from_file(r"..\app.py")
            app.session_state["current_page"] = "Evidence Analysis"
            app.session_state["search_results"] = [PAPER]
            app.session_state["selected_paper"] = PAPER
            app.run(timeout=20)

            self.assertFalse(app.exception)
            app.form_submit_button[0].click().run(timeout=20)

        self.assertFalse(app.exception)
        self.assertTrue(any(alert.value == error_message for alert in app.error))


if __name__ == "__main__":
    unittest.main()
