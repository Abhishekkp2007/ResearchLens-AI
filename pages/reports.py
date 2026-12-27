from datetime import date
import uuid

import streamlit as st
from langgraph.types import Command

from components.agentic_workflow import AGENTS, build_research_graph
from components.navbar import render_page_header
from components.reporting import create_pdf


def _workflow_graph():
    graph = st.session_state.get("_agentic_workflow_graph")
    if graph is None:
        graph = build_research_graph()
        st.session_state["_agentic_workflow_graph"] = graph
    return graph


def _stream_workflow(graph, input_value, config, events):
    status = st.status("Running research agents…", expanded=True)
    feed = status.empty()
    for part in graph.stream(
        input_value,
        config=config,
        stream_mode=["custom", "updates"],
        version="v2",
    ):
        if part["type"] != "custom":
            continue
        event = part["data"]
        events.append(event)
        feed.empty()
        with feed.container():
            for item in events:
                marker = {
                    "running": "⏳",
                    "completed": "✓",
                    "awaiting_review": "◷",
                    "pending": "◷",
                    "failed": "!",
                    "skipped": "–",
                    "approved": "✓",
                    "rejected": "×",
                }.get(item["status"], "·")
                st.write(f"{marker} **{item['label']}** — {item['message']}")
    st.session_state["agentic_workflow_events"] = events
    snapshot = graph.get_state(config)
    if snapshot.values.get("approval_status") == "pending":
        status.update(label="Report draft ready for human review", state="complete")
    elif snapshot.values.get("approval_status") == "approved":
        status.update(label="Report approved and finalized", state="complete")
    elif snapshot.values.get("approval_status") == "rejected":
        status.update(label="Report rejected; no final report was created", state="complete")
    else:
        status.update(label="Research workflow finished", state="complete")


def _render_status(state, events):
    latest = {}
    for event in events:
        latest[event["agent"]] = event
    saved_statuses = state.get("agent_statuses", {})
    with st.expander("Agent execution status", expanded=True):
        for agent_id, label in AGENTS.items():
            event = latest.get(agent_id)
            saved = saved_statuses.get(agent_id, {})
            status_value = (event or saved).get("status", "not started")
            message = (event or saved).get("message", "Waiting to run.")
            marker = {
                "running": "⏳",
                "completed": "✓",
                "awaiting_review": "◷",
                "failed": "!",
                "skipped": "–",
            }.get(status_value, "·")
            st.write(f"{marker} **{label}** — {status_value}: {message}")

        approval_status = state.get("approval_status")
        if approval_status:
            st.write(f"**Human review** — {approval_status}")


def render():
    render_page_header(
        "Research deliverables",
        "Agentic research workflow",
        "Run six evidence-grounded LangGraph agents, review the draft, and approve before finalizing.",
        status_label="LANGGRAPH WORKFLOW",
    )
    st.markdown(
        '<div class="callout">The workflow retrieves real publication records, analyzes retrieved '
        'abstracts only, validates citations and supporting excerpts, and pauses for human approval. '
        'It does not provide medical advice or assess clinical evidence strength.</div>',
        unsafe_allow_html=True,
    )

    current_year = date.today().year
    with st.form("agentic_research_form"):
        question = st.text_input(
            "Research question",
            value=st.session_state.research_query,
            max_chars=500,
            placeholder="Enter a research question for the agent workflow",
            key="report_question",
        )
        filters = st.columns(2)
        with filters[0]:
            years = st.slider(
                "Publication year range",
                min_value=1800,
                max_value=current_year,
                value=(max(1800, current_year - 15), current_year),
            )
        with filters[1]:
            max_papers = st.slider(
                "Maximum abstracts to analyze",
                min_value=1,
                max_value=10,
                value=5,
            )
        run_workflow = st.form_submit_button(
            "Run agentic research workflow",
            type="primary",
        )

    if run_workflow:
        if not question.strip():
            st.error("Enter a research question before running the workflow.")
        else:
            graph = _workflow_graph()
            thread_id = uuid.uuid4().hex
            config = {"configurable": {"thread_id": thread_id}}
            st.session_state["agentic_workflow_thread_id"] = thread_id
            events = []
            st.session_state["agentic_workflow_events"] = events
            initial_state = {
                "research_question": question.strip(),
                "start_year": years[0],
                "end_year": years[1],
                "study_type": "All study types",
                "max_papers": max_papers,
                "agent_statuses": {},
            }
            _stream_workflow(graph, initial_state, config, events)

    thread_id = st.session_state.get("agentic_workflow_thread_id")
    if not thread_id:
        st.info("Enter a research question and run the workflow to begin.")
        return

    graph = _workflow_graph()
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = graph.get_state(config)
    state = snapshot.values
    events = st.session_state.get("agentic_workflow_events", [])
    _render_status(state, events)

    if state.get("search_warnings"):
        with st.expander("Literature source warnings"):
            for warning in state["search_warnings"]:
                st.warning(warning)
    if state.get("extraction_errors"):
        with st.expander("Abstract analysis details"):
            for error in state["extraction_errors"]:
                st.warning(error)
    if state.get("validation_warnings"):
        with st.expander("Citation validation details"):
            for warning in state["validation_warnings"]:
                st.warning(warning)
    if state.get("workflow_error"):
        st.error(state["workflow_error"])

    approval_status = state.get("approval_status")
    if approval_status == "pending":
        st.warning(
            "Review the complete draft below. It will not become a final report until you approve it."
        )
        st.text_area(
            "Report draft — human approval required",
            value=state.get("draft_report", ""),
            height=460,
            disabled=True,
            key=f"agentic_draft_{thread_id}",
        )
        approve_col, reject_col = st.columns(2)
        with approve_col:
            approve = st.button(
                "Approve and finalize report",
                type="primary",
                key=f"approve_report_{thread_id}",
            )
        with reject_col:
            reject = st.button(
                "Reject draft",
                key=f"reject_report_{thread_id}",
            )
        if approve or reject:
            decision_events = list(events)
            _stream_workflow(
                graph,
                Command(resume=bool(approve)),
                config,
                decision_events,
            )
            st.rerun()
    elif approval_status == "approved" and state.get("final_report"):
        st.success("Human approval recorded. The final report is ready to export.")
        st.text_area(
            "Approved research report",
            value=state["final_report"],
            height=460,
            disabled=True,
            key=f"agentic_final_{thread_id}",
        )
        markdown_col, pdf_col = st.columns(2)
        with markdown_col:
            st.download_button(
                "Download approved report (.md)",
                data=state["final_report"],
                file_name="researchlens_evidence_report.md",
                mime="text/markdown",
                key=f"download_markdown_{thread_id}",
            )
        with pdf_col:
            st.download_button(
                "Download approved report (.pdf)",
                data=create_pdf(state["final_report"]),
                file_name="researchlens_evidence_report.pdf",
                mime="application/pdf",
                key=f"download_pdf_{thread_id}",
            )
    elif approval_status == "rejected":
        st.info("The draft was rejected. No final report was released.")
