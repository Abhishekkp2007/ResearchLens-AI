import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from components.literature import SearchResponse


ABSTRACT = (
    "This randomized trial enrolled 20 adults. "
    "It reported improved adherence at 12 weeks."
)
PAPER = {
    "title": "Retrieved trial",
    "authors": "A. Author",
    "year": 2024,
    "journal": "Research Journal",
    "doi": "10.1234/real-study",
    "pmid": "123456",
    "abstract": ABSTRACT,
    "study_type": "Randomized controlled trial",
    "url": "https://doi.org/10.1234/real-study",
    "sources": ["Europe PMC"],
}
ANALYSIS = {
    "abstract_summary": "The abstract reports improved adherence at 12 weeks.",
    "summary_quotes": ["It reported improved adherence at 12 weeks."],
    "evidence_interpretation": "The abstract reports an adherence outcome.",
    "interpretation_quotes": ["reported improved adherence"],
    "methodology": {
        "text": "Randomized trial",
        "quote": "This randomized trial enrolled 20 adults.",
    },
    "sample_size": {"text": "20 adults", "quote": "enrolled 20 adults."},
    "key_findings": [{
        "text": "Adherence improved at 12 weeks.",
        "quote": "It reported improved adherence at 12 weeks.",
    }],
    "limitations": [],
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
}


class ReportsPageTests(unittest.TestCase):
    def test_runs_agents_shows_pending_draft_then_approves_and_exports(self):
        response = SearchResponse([PAPER], ["Europe PMC"], [])
        with patch(
            "components.agentic_workflow.search_literature",
            return_value=response,
        ), patch(
            "components.agentic_workflow.get_streamlit_api_key",
            return_value="test-key",
        ), patch(
            "components.agentic_workflow.analyze_abstract",
            return_value=ANALYSIS,
        ):
            app = AppTest.from_file(r"..\app.py")
            app.session_state["current_page"] = "Research Reports"
            app.session_state["research_query"] = "What is the effect of intervention X?"
            app.run(timeout=30)
            self.assertFalse(app.exception)

            app.form_submit_button[0].click().run(timeout=30)

            self.assertFalse(app.exception)
            self.assertTrue(any(
                item.label == "Approve and finalize report"
                for item in app.button
            ))
            self.assertTrue(any(
                "human approval required" in item.label.lower()
                for item in app.text_area
            ))
            for label in (
                "Research Question Decomposition Agent",
                "Literature Search Agent",
                "Evidence Extraction Agent",
                "Study Comparison Agent",
                "Evidence Validation Agent",
                "Research Report Agent",
            ):
                self.assertTrue(any(label in item.value for item in app.markdown))

            approve_button = next(
                item for item in app.button
                if item.label == "Approve and finalize report"
            )
            approve_button.click().run(timeout=30)

        self.assertFalse(app.exception)
        self.assertTrue(any(
            item.label == "Download approved report (.md)"
            for item in app.download_button
        ))
        self.assertTrue(any(
            item.label == "Download approved report (.pdf)"
            for item in app.download_button
        ))


if __name__ == "__main__":
    unittest.main()
