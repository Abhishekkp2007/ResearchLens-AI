"""Run real ResearchLens LangGraph verification with manual report decisions."""

import os
import sys
import uuid

import httpx
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from components.agentic_workflow import AGENTS, build_research_graph
from components.gemini_analysis import GeminiAnalysisError
from components.literature import LiteratureSearchError


RESEARCH_QUESTION = (
    "Among adults with type 2 diabetes, what is the effect of continuous "
    "glucose monitoring on HbA1c compared with self-monitoring of blood glucose?"
)

EXPECTED_AGENT_STATUSES = {
    "question_decomposition": "completed",
    "literature_search": "completed",
    "evidence_extraction": "completed",
    "study_comparison": "completed",
    "evidence_validation": "completed",
    "research_report": "awaiting_review",
}


class WorkflowVerificationError(Exception):
    """Raised when a live workflow fails a verification check."""


def _stream_events(graph, value, config):
    for part in graph.stream(
        value,
        config=config,
        stream_mode=["custom", "updates"],
        version="v2",
    ):
        if part["type"] == "custom":
            event = part["data"]
            print(
                f'{event["label"]}: {event["status"]} | '
                f'{event["message"]}'
            )


def _verify_pending_report(graph, config):
    state = graph.get_state(config).values
    if state.get("workflow_error"):
        raise WorkflowVerificationError(state["workflow_error"])
    if state.get("approval_status") != "pending":
        raise WorkflowVerificationError(
            "The workflow did not pause for human report review."
        )

    statuses = state.get("agent_statuses", {})
    if set(statuses) != set(AGENTS):
        raise WorkflowVerificationError(
            "The workflow did not record all six agent statuses."
        )
    for agent_id, expected_status in EXPECTED_AGENT_STATUSES.items():
        actual_status = statuses[agent_id].get("status")
        print(f'{AGENTS[agent_id]}: {actual_status}')
        if actual_status != expected_status:
            raise WorkflowVerificationError(
                f"{AGENTS[agent_id]} expected status {expected_status}, "
                f"received {actual_status}."
            )

    papers = state.get("papers", [])
    if not papers:
        raise WorkflowVerificationError(
            "The literature search returned no scientific papers."
        )
    print(f"\nRetrieved paper records: {len(papers)}")
    for paper in papers:
        title = paper.get("title") or "Title not reported"
        identifier = paper.get("doi") or paper.get("pmid") or "identifier not reported"
        print(
            f"- {title} ({paper.get('year') or 'year not reported'}); "
            f"{identifier}; {paper.get('url') or 'source link not reported'}"
        )

    validation = state.get("citation_validation", {})
    validated_count = validation.get("validated_records", 0)
    if validated_count < 1:
        raise WorkflowVerificationError(
            "No citations passed retrieved-metadata and abstract-quote validation."
        )
    print(
        f"Citation validation: {validated_count} validated record(s), "
        f"{validation.get('rejected_records', 0)} rejected record(s)."
    )
    return state


def _request_human_decision(expected_decision):
    while True:
        decision = input(
            f"\nReview the draft above. Type {expected_decision} to test that branch: "
        ).strip().upper()
        if decision == expected_decision:
            return decision
        print(f"Please enter exactly {expected_decision}.")


def _run_review_case(graph, expected_decision):
    config = {"configurable": {"thread_id": uuid.uuid4().hex}}
    initial_state = {
        "research_question": RESEARCH_QUESTION,
        "start_year": 2015,
        "end_year": 2026,
        "study_type": "All study types",
        "max_papers": 1,
        "agent_statuses": {},
    }

    print(f"\n=== Live workflow: {expected_decision.lower()} branch ===")
    _stream_events(graph, initial_state, config)
    state = _verify_pending_report(graph, config)

    draft = state.get("draft_report")
    if not draft:
        raise WorkflowVerificationError(
            "The Research Report Agent did not produce a reviewable draft."
        )
    print("\n--- Draft report for review ---\n")
    print(draft)

    decision = _request_human_decision(expected_decision)
    _stream_events(
        graph,
        Command(resume=(decision == "APPROVE")),
        config,
    )
    result = graph.get_state(config).values

    expected_status = "approved" if decision == "APPROVE" else "rejected"
    if result.get("approval_status") != expected_status:
        raise WorkflowVerificationError(
            f"Human review did not finish as {expected_status}."
        )
    if decision == "APPROVE":
        if result.get("final_report") != draft:
            raise WorkflowVerificationError(
                "The approved final report does not match the reviewed draft."
            )
    elif result.get("final_report"):
        raise WorkflowVerificationError(
            "A rejected draft unexpectedly produced a final report."
        )
    print(f"Human review branch verified: {expected_status}.")


def main():
    if not os.environ.get("GEMINI_API_KEY", "").strip():
        print(
            "GEMINI_API_KEY is missing from this Python process environment.",
            file=sys.stderr,
        )
        return 2

    graph = build_research_graph(checkpointer=InMemorySaver())
    try:
        _run_review_case(graph, "APPROVE")
        _run_review_case(graph, "REJECT")
    except WorkflowVerificationError as error:
        print(f"Live verification stopped: {error}", file=sys.stderr)
        return 1
    except GeminiAnalysisError as error:
        print(f"Gemini analysis failed: {error}", file=sys.stderr)
        return 1
    except LiteratureSearchError as error:
        print(f"Literature search failed: {error}", file=sys.stderr)
        return 1
    except httpx.TimeoutException:
        print(
            "A live service request timed out. The workflow was not reported as successful.",
            file=sys.stderr,
        )
        return 1
    except httpx.TransportError as error:
        print(
            f"A live service connection failed ({type(error).__name__}).",
            file=sys.stderr,
        )
        return 1

    print("\nBoth live workflow runs and human-review branches completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
