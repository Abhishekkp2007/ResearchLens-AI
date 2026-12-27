import unittest
from unittest.mock import patch

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from components.agentic_workflow import AGENTS, build_research_graph
from components.gemini_analysis import GeminiAnalysisError, GEMINI_TIMEOUT_MESSAGE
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


def _initial_state(**overrides):
    state = {
        "research_question": "What is the effect of intervention X?",
        "start_year": 2010,
        "end_year": 2026,
        "study_type": "All study types",
        "max_papers": 3,
        "agent_statuses": {},
    }
    state.update(overrides)
    return state


def _run_to_pause(graph, state, config):
    return list(graph.stream(
        state,
        config=config,
        stream_mode=["custom", "updates"],
        version="v2",
    ))


class AgenticWorkflowTests(unittest.TestCase):
    @patch("components.agentic_workflow.analyze_abstract", return_value=ANALYSIS)
    @patch("components.agentic_workflow.get_streamlit_api_key", return_value="test-key")
    @patch(
        "components.agentic_workflow.search_literature",
        return_value=SearchResponse([PAPER], ["Europe PMC"], []),
    )
    def test_runs_six_agents_then_waits_for_explicit_human_approval(
        self, search, get_key, analyze
    ):
        graph = build_research_graph(checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": "approval-test"}}
        events = _run_to_pause(graph, _initial_state(), config)

        pending = graph.get_state(config).values
        self.assertEqual(pending["approval_status"], "pending")
        self.assertEqual(pending.get("final_report", ""), "")
        self.assertIn("References", pending["draft_report"])
        self.assertIn("10.1234/real-study", pending["draft_report"])
        self.assertEqual(pending["citation_validation"]["validated_records"], 1)
        self.assertEqual(
            set(pending["agent_statuses"]),
            set(AGENTS),
        )
        self.assertTrue(any(
            event["type"] == "custom"
            and event["data"].get("agent") == "human_approval"
            and event["data"].get("status") == "pending"
            for event in events
        ))
        search.assert_called_once()
        get_key.assert_called_once()
        analyze.assert_called_once_with(
            PAPER,
            "test-key",
            question="What is the effect of intervention X?",
        )

        graph.invoke(Command(resume=True), config)
        approved = graph.get_state(config).values
        self.assertEqual(approved["approval_status"], "approved")
        self.assertEqual(approved["final_report"], approved["draft_report"])

    @patch("components.agentic_workflow.analyze_abstract", return_value=ANALYSIS)
    @patch("components.agentic_workflow.get_streamlit_api_key", return_value="test-key")
    @patch(
        "components.agentic_workflow.search_literature",
        return_value=SearchResponse([PAPER], ["Europe PMC"], []),
    )
    def test_rejection_does_not_release_a_final_report(self, _search, _get_key, _analyze):
        graph = build_research_graph(checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": "rejection-test"}}
        _run_to_pause(graph, _initial_state(), config)

        graph.invoke(Command(resume=False), config)
        rejected = graph.get_state(config).values

        self.assertEqual(rejected["approval_status"], "rejected")
        self.assertEqual(rejected["final_report"], "")

    @patch("components.agentic_workflow.get_streamlit_api_key", return_value=None)
    @patch(
        "components.agentic_workflow.search_literature",
        return_value=SearchResponse([PAPER], ["Europe PMC"], []),
    )
    def test_missing_gemini_key_stops_before_comparison_and_report(self, _search, _get_key):
        graph = build_research_graph(checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": "missing-key-test"}}
        _run_to_pause(graph, _initial_state(), config)

        state = graph.get_state(config).values

        self.assertIn("API key is missing", state["workflow_error"])
        self.assertEqual(state["agent_statuses"]["evidence_extraction"]["status"], "failed")
        self.assertEqual(state["agent_statuses"]["study_comparison"]["status"], "skipped")
        self.assertEqual(state["agent_statuses"]["research_report"]["status"], "skipped")
        self.assertNotIn("draft_report", state)

    @patch(
        "components.agentic_workflow.analyze_abstract",
        side_effect=GeminiAnalysisError(GEMINI_TIMEOUT_MESSAGE),
    )
    @patch("components.agentic_workflow.get_streamlit_api_key", return_value="test-key")
    @patch(
        "components.agentic_workflow.search_literature",
        return_value=SearchResponse([PAPER], ["Europe PMC"], []),
    )
    def test_gemini_timeout_is_reported_and_routes_remaining_agents_to_skipped(
        self, _search, _get_key, _analyze
    ):
        graph = build_research_graph(checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": "gemini-timeout-test"}}
        _run_to_pause(graph, _initial_state(), config)

        state = graph.get_state(config).values

        self.assertIn(GEMINI_TIMEOUT_MESSAGE, state["extraction_errors"][0])
        self.assertEqual(state["agent_statuses"]["evidence_extraction"]["status"], "failed")
        self.assertEqual(state["agent_statuses"]["study_comparison"]["status"], "skipped")
        self.assertEqual(state["agent_statuses"]["evidence_validation"]["status"], "skipped")
        self.assertEqual(state["agent_statuses"]["research_report"]["status"], "skipped")
        self.assertNotIn("draft_report", state)

    @patch("components.agentic_workflow.analyze_abstract", return_value={
        **ANALYSIS,
        "citation": {**ANALYSIS["citation"], "doi": "10.9999/fabricated"},
    })
    @patch("components.agentic_workflow.get_streamlit_api_key", return_value="test-key")
    @patch(
        "components.agentic_workflow.search_literature",
        return_value=SearchResponse([PAPER], ["Europe PMC"], []),
    )
    def test_citation_mismatch_blocks_report_generation(self, _search, _get_key, _analyze):
        graph = build_research_graph(checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": "citation-test"}}
        _run_to_pause(graph, _initial_state(), config)

        state = graph.get_state(config).values

        self.assertEqual(state["citation_validation"]["validated_records"], 0)
        self.assertEqual(state["agent_statuses"]["evidence_validation"]["status"], "failed")
        self.assertEqual(state["agent_statuses"]["research_report"]["status"], "skipped")
        self.assertNotIn("draft_report", state)

    @patch(
        "components.agentic_workflow.search_literature",
        return_value=SearchResponse([], ["Europe PMC", "OpenAlex"], []),
    )
    def test_empty_search_routes_around_gemini_and_report_nodes(self, _search):
        graph = build_research_graph(checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": "empty-results-test"}}
        _run_to_pause(graph, _initial_state(), config)

        state = graph.get_state(config).values

        self.assertEqual(state["agent_statuses"]["literature_search"]["status"], "failed")
        self.assertEqual(state["agent_statuses"]["evidence_extraction"]["status"], "skipped")
        self.assertEqual(state["agent_statuses"]["research_report"]["status"], "skipped")
        self.assertNotIn("draft_report", state)


if __name__ == "__main__":
    unittest.main()
