"""LangGraph workflow for evidence-grounded research and human-reviewed reports."""

from datetime import datetime, timezone
import re
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from components.gemini_analysis import (
    GeminiAnalysisError,
    analyze_abstract,
    get_streamlit_api_key,
)
from components.literature import LiteratureSearchError, search_literature


AGENTS = {
    "question_decomposition": "Research Question Decomposition Agent",
    "literature_search": "Literature Search Agent",
    "evidence_extraction": "Evidence Extraction Agent",
    "study_comparison": "Study Comparison Agent",
    "evidence_validation": "Evidence Validation Agent",
    "research_report": "Research Report Agent",
}

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does",
    "for", "from", "how", "in", "into", "is", "of", "on", "or", "the", "to",
    "was", "were", "what", "when", "where", "which", "who", "with",
}
_MAX_QUERY_VARIANTS = 3
_MAX_STUDIES = 10


class ResearchWorkflowState(TypedDict, total=False):
    research_question: str
    start_year: int
    end_year: int
    study_type: str
    max_papers: int
    search_queries: list[str]
    search_concepts: list[str]
    sources_searched: list[str]
    search_warnings: list[str]
    papers: list[dict]
    evidence: list[dict]
    extraction_errors: list[str]
    comparison: list[dict]
    validated_evidence: list[dict]
    citation_validation: dict
    validation_warnings: list[str]
    agent_statuses: dict
    workflow_error: str
    draft_report: str
    final_report: str
    approval_status: str
    human_approved: bool


def _emit_status(agent_id, status, message):
    get_stream_writer()({
        "agent": agent_id,
        "label": AGENTS.get(agent_id, "Human approval"),
        "status": status,
        "message": message,
    })


def _status_update(state, agent_id, status, message):
    _emit_status(agent_id, status, message)
    statuses = dict(state.get("agent_statuses", {}))
    statuses[agent_id] = {"status": status, "message": message}
    return statuses


def _paper_identity(paper):
    doi = str(paper.get("doi") or "").strip().lower()
    if doi:
        return "doi:" + doi.removeprefix("https://doi.org/")
    pmid = str(paper.get("pmid") or "").strip()
    if pmid:
        return "pmid:" + pmid
    title = re.sub(r"\W+", " ", str(paper.get("title") or "").lower()).strip()
    if not title or title == "title not reported":
        return "url:" + str(paper.get("url") or "")
    return "title:" + title


def _decompose_question(state):
    agent_id = "question_decomposition"
    _emit_status(agent_id, "running", "Parsing the research question and search concepts.")
    question = " ".join(str(state.get("research_question") or "").split())
    if not question:
        message = "Enter a research question before running the workflow."
        return {
            "workflow_error": message,
            "agent_statuses": _status_update(state, agent_id, "failed", message),
        }

    clauses = [
        " ".join(clause.split())
        for clause in re.split(r"\s*;\s*|\s+(?:and then|as well as)\s+", question, flags=re.I)
        if clause.strip()
    ]
    queries = list(dict.fromkeys([question] + clauses))[:_MAX_QUERY_VARIANTS]
    concepts = []
    for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]{2,}", question.lower()):
        if token not in _STOP_WORDS and token not in concepts:
            concepts.append(token)
    concepts = concepts[:12]
    message = (
        f"Created {len(queries)} search query variant(s) and "
        f"{len(concepts)} lexical concept(s); no findings were generated."
    )
    return {
        "research_question": question,
        "search_queries": queries,
        "search_concepts": concepts,
        "agent_statuses": _status_update(state, agent_id, "completed", message),
    }


def _search_literature(state):
    agent_id = "literature_search"
    _emit_status(agent_id, "running", "Searching Europe PMC and OpenAlex.")
    maximum = state.get("max_papers", 5)
    if not isinstance(maximum, int) or not 1 <= maximum <= _MAX_STUDIES:
        maximum = 5

    papers_by_identity = {}
    sources_searched = []
    warnings = []
    for query in state.get("search_queries", []):
        try:
            response = search_literature(
                query,
                state.get("start_year", 1800),
                state.get("end_year", datetime.now().year),
                study_type=state.get("study_type", "All study types"),
                limit=maximum,
            )
        except (ValueError, LiteratureSearchError) as error:
            warnings.append(f"Search variant '{query}': {error}")
            continue
        sources_searched.extend(response.sources_searched)
        warnings.extend(response.warnings)
        for paper in response.papers:
            identity = _paper_identity(paper)
            existing = papers_by_identity.get(identity)
            if existing is None:
                papers_by_identity[identity] = dict(paper)
                continue
            for field in ("doi", "pmid", "abstract"):
                if not existing.get(field) and paper.get(field):
                    existing[field] = paper[field]
            for field in ("year", "authors"):
                if not existing.get(field) and paper.get(field):
                    existing[field] = paper[field]
            for field, placeholders in (
                ("journal", {"", "Journal not reported"}),
                ("study_type", {"", "Not reported in source metadata"}),
            ):
                if existing.get(field) in placeholders and paper.get(field):
                    existing[field] = paper[field]
            if not existing.get("study_types") and paper.get("study_types"):
                existing["study_types"] = paper["study_types"]
            if (
                not existing.get("url")
                or existing["url"].endswith("europepmc.org/")
            ) and paper.get("url"):
                existing["url"] = paper["url"]
            existing["sources"] = list(dict.fromkeys(
                list(existing.get("sources", [])) + list(paper.get("sources", []))
            ))
            existing["source"] = " + ".join(existing["sources"])

    papers = list(papers_by_identity.values())
    sources_searched = list(dict.fromkeys(sources_searched))
    if not papers:
        message = (
            "No papers were retrieved for the decomposed search queries."
            if not warnings
            else "Literature search could not retrieve papers. Review source errors and try again."
        )
        return {
            "papers": [],
            "sources_searched": sources_searched,
            "search_warnings": warnings,
            "workflow_error": message,
            "agent_statuses": _status_update(state, agent_id, "failed", message),
        }

    message = (
        f"Retrieved {len(papers)} real record(s) from "
        f"{', '.join(sources_searched) or 'available sources'}."
    )
    return {
        "papers": papers,
        "sources_searched": sources_searched,
        "search_warnings": warnings,
        "agent_statuses": _status_update(state, agent_id, "completed", message),
    }


def _extract_evidence(state):
    agent_id = "evidence_extraction"
    _emit_status(agent_id, "running", "Extracting evidence from retrieved abstracts.")
    api_key = get_streamlit_api_key()
    if not api_key:
        message = (
            "Gemini API key is missing. Configure GEMINI_API_KEY locally or in Streamlit Secrets."
        )
        return {
            "evidence": [],
            "workflow_error": message,
            "agent_statuses": _status_update(state, agent_id, "failed", message),
        }

    maximum = state.get("max_papers", 5)
    if not isinstance(maximum, int) or not 1 <= maximum <= _MAX_STUDIES:
        maximum = 5
    evidence = []
    errors = []
    candidates = state.get("papers", [])[:maximum]
    for paper in candidates:
        title = paper.get("title") or "Title not reported"
        abstract = paper.get("abstract")
        if not isinstance(abstract, str) or not abstract.strip():
            errors.append(f"{title}: no abstract was retrieved; AI extraction was skipped.")
            continue
        try:
            analysis = analyze_abstract(
                paper,
                api_key,
                question=state.get("research_question", ""),
            )
        except (GeminiAnalysisError, ValueError) as error:
            errors.append(f"{title}: {error}")
            continue
        evidence.append({"paper": paper, "analysis": analysis})

    if not evidence:
        message = (
            "No abstract produced validated Gemini evidence; later analysis and reporting were skipped."
        )
        return {
            "evidence": [],
            "extraction_errors": errors,
            "workflow_error": message,
            "agent_statuses": _status_update(state, agent_id, "failed", message),
        }

    message = f"Extracted quote-supported evidence from {len(evidence)} abstract(s)."
    if errors:
        message += f" Skipped or failed for {len(errors)} record(s)."
    return {
        "evidence": evidence,
        "extraction_errors": errors,
        "agent_statuses": _status_update(state, agent_id, "completed", message),
    }


def _study_comparison(state):
    agent_id = "study_comparison"
    _emit_status(agent_id, "running", "Building a descriptive study comparison.")
    comparison = []
    for item in state.get("evidence", []):
        paper = item["paper"]
        analysis = item["analysis"]
        comparison.append({
            "title": paper.get("title") or "Title not reported",
            "year": paper.get("year"),
            "study_type": paper.get("study_type") or "Not reported in source metadata",
            "methodology": (analysis.get("methodology") or {}).get(
                "text", "Not reported in retrieved abstract."
            ),
            "sample_size": (analysis.get("sample_size") or {}).get(
                "text", "Not reported in retrieved abstract."
            ),
            "key_findings": [
                finding["text"] for finding in analysis.get("key_findings", [])
            ],
            "limitations": [
                limitation["text"] for limitation in analysis.get("limitations", [])
            ],
        })
    message = (
        f"Compared reported methods, sample sizes, findings, and limitations for "
        f"{len(comparison)} study record(s); no evidence strength or contradiction "
        "was inferred."
    )
    return {
        "comparison": comparison,
        "agent_statuses": _status_update(state, agent_id, "completed", message),
    }


def _normalized(text):
    return " ".join(str(text or "").split()).casefold()


def _evidence_quotes(analysis):
    quotes = list(analysis.get("summary_quotes") or [])
    quotes.extend(analysis.get("interpretation_quotes") or [])
    for field in ("methodology", "sample_size"):
        value = analysis.get(field)
        if isinstance(value, dict):
            quotes.append(value.get("quote", ""))
    for field in ("key_findings", "limitations"):
        quotes.extend(
            item.get("quote", "")
            for item in analysis.get(field, [])
            if isinstance(item, dict)
        )
    quotes.extend(analysis.get("answer_quotes") or [])
    return [quote for quote in quotes if quote]


def _citation_matches_paper(citation, paper):
    expected = {
        "title": paper.get("title") or "Title not reported",
        "authors": str(paper.get("authors") or "Authors not reported"),
        "year": paper.get("year"),
        "journal": str(paper.get("journal") or "Journal not reported"),
        "doi": paper.get("doi"),
        "pmid": paper.get("pmid"),
    }
    if not isinstance(citation, dict):
        return False
    if any(citation.get(field) != value for field, value in expected.items()):
        return False
    return not citation.get("url") or citation.get("url") == paper.get("url")


def _validate_evidence(state):
    agent_id = "evidence_validation"
    _emit_status(agent_id, "running", "Checking citations and supporting excerpts against retrieved records.")
    retrieved = {_paper_identity(paper) for paper in state.get("papers", [])}
    valid = []
    warnings = []
    for item in state.get("evidence", []):
        paper = item.get("paper") or {}
        analysis = item.get("analysis") or {}
        title = paper.get("title") or "Title not reported"
        if _paper_identity(paper) not in retrieved:
            warnings.append(f"{title}: evidence did not match a retrieved record.")
            continue
        if not _citation_matches_paper(analysis.get("citation"), paper):
            warnings.append(f"{title}: citation metadata did not match the retrieved record.")
            continue
        abstract = paper.get("abstract") or ""
        if not analysis.get("summary_quotes") or any(
            _normalized(quote) not in _normalized(abstract)
            for quote in _evidence_quotes(analysis)
        ):
            warnings.append(f"{title}: a supporting excerpt did not match its retrieved abstract.")
            continue
        valid.append(item)

    citation_validation = {
        "retrieved_records": len(state.get("papers", [])),
        "checked_records": len(state.get("evidence", [])),
        "validated_records": len(valid),
        "rejected_records": len(warnings),
    }
    if not valid:
        message = "No citations passed retrieved-metadata validation; report generation was skipped."
        return {
            "validated_evidence": [],
            "citation_validation": citation_validation,
            "validation_warnings": warnings,
            "workflow_error": message,
            "agent_statuses": _status_update(state, agent_id, "failed", message),
        }
    message = (
        f"Validated citations and abstract excerpts for {len(valid)} record(s); "
        f"rejected {len(warnings)} record(s)."
    )
    return {
        "validated_evidence": valid,
        "citation_validation": citation_validation,
        "validation_warnings": warnings,
        "agent_statuses": _status_update(state, agent_id, "completed", message),
    }


def _format_citation(index, paper):
    parts = [
        f"[{index}] {paper.get('authors') or 'Authors not reported'} "
        f"({paper.get('year') or 'year not reported'}). "
        f"{paper.get('title') or 'Title not reported'}. "
        f"{paper.get('journal') or 'Journal not reported'}."
    ]
    if paper.get("doi"):
        parts.append(f"DOI: {paper['doi']}.")
    if paper.get("pmid"):
        parts.append(f"PMID: {paper['pmid']}.")
    if paper.get("url"):
        parts.append(f"Source: {paper['url']}")
    return " ".join(parts)


def _generate_research_report(state):
    agent_id = "research_report"
    _emit_status(agent_id, "running", "Preparing a source-linked report draft for human review.")
    evidence = state.get("validated_evidence", [])
    if not evidence:
        message = "No validated evidence is available for a report."
        return {
            "workflow_error": message,
            "agent_statuses": _status_update(state, agent_id, "failed", message),
        }

    report_lines = [
        "# ResearchLens AI — Evidence-Grounded Research Report",
        "",
        f"**Research question:** {state.get('research_question', '')}",
        f"**Search date (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
        f"**Sources searched:** {', '.join(state.get('sources_searched', [])) or 'None reported'}",
        f"**Search strategy:** {'; '.join(state.get('search_queries', []))}",
        "",
        "> Draft for human review. This report analyzes retrieved abstracts only; it is not a "
        "systematic review, clinical appraisal, diagnosis, or treatment recommendation.",
        "",
        "## Selected studies",
    ]
    for index, item in enumerate(evidence, start=1):
        paper = item["paper"]
        report_lines.append(f"- [{index}] {paper.get('title') or 'Title not reported'}")

    report_lines.extend(["", "## Evidence summary"])
    for index, item in enumerate(evidence, start=1):
        paper = item["paper"]
        analysis = item["analysis"]
        report_lines.extend([
            "",
            f"### [{index}] {paper.get('title') or 'Title not reported'}",
            "",
            f"**AI-generated abstract summary:** {analysis.get('abstract_summary') or 'Not reported.'}",
            "",
            "**Supporting excerpts from retrieved abstract:**",
        ])
        report_lines.extend(
            f"> {quote}" for quote in analysis.get("summary_quotes", [])
        )
        report_lines.append("")
        report_lines.append(
            "**Key findings:** "
            + (
                "; ".join(finding["text"] for finding in analysis.get("key_findings", []))
                or "Not reported in retrieved abstract."
            )
        )

    report_lines.extend([
        "",
        "## Study comparison",
        "",
        "| Study | Year | Source-reported type | Methodology | Sample size |",
        "|---|---:|---|---|---|",
    ])
    for row in state.get("comparison", []):
        report_lines.append(
            f"| {row['title']} | {row['year'] or 'Not reported'} | "
            f"{row['study_type']} | {row['methodology']} | {row['sample_size']} |"
        )
    report_lines.extend([
        "",
        "Contradictory findings were not algorithmically assessed. Study comparisons are descriptive "
        "and limited to details explicitly supported by retrieved abstracts.",
        "",
        "## Study limitations",
    ])
    for index, item in enumerate(evidence, start=1):
        analysis = item["analysis"]
        limitations = [
            f"{limitation['text']} (excerpt: “{limitation['quote']}”)"
            for limitation in analysis.get("limitations", [])
        ]
        report_lines.append(
            f"- [{index}] " + ("; ".join(limitations) or "Not reported in retrieved abstract.")
        )
    report_lines.extend([
        "",
        "## Research gaps",
        "",
        "Research gaps were not assessed in this workflow. No novelty or gap claim is made.",
        "",
        "## Limitations of this report",
        "",
        "- Analysis is restricted to abstracts returned by the literature search; no full text was retrieved.",
        "- Evidence summaries are AI-generated interpretations with excerpts verified against each abstract.",
        "- Missing study details are labeled as not reported; evidence strength and causal effects were not assessed.",
    ])
    if state.get("search_warnings"):
        report_lines.extend(["", "## Search warnings", ""])
        report_lines.extend(f"- {warning}" for warning in state["search_warnings"])
    report_lines.extend(["", "## References", ""])
    report_lines.extend(
        _format_citation(index, item["paper"])
        for index, item in enumerate(evidence, start=1)
    )
    report_lines.extend([
        "",
        "---",
        "Research assistance only—not a medical diagnosis or clinical decision tool. "
        "Verify all findings in the original publications.",
    ])
    draft_report = "\n".join(report_lines)
    message = f"Prepared a report draft with {len(evidence)} validated reference(s); awaiting human approval."
    return {
        "draft_report": draft_report,
        "approval_status": "pending",
        "agent_statuses": _status_update(state, agent_id, "awaiting_review", message),
    }


def _human_review(state):
    _emit_status(
        "human_approval",
        "pending",
        "Review the report draft and approve or reject it before finalization.",
    )
    approved = interrupt({
        "type": "human_report_approval",
        "research_question": state.get("research_question", ""),
        "reference_count": len(state.get("validated_evidence", [])),
    })
    is_approved = approved is True
    return {
        "human_approved": is_approved,
        "approval_status": "approved" if is_approved else "rejected",
    }


def _finalize_report(state):
    _emit_status("human_approval", "approved", "Human approved the report.")
    return {"final_report": state["draft_report"], "approval_status": "approved"}


def _reject_report(state):
    _emit_status("human_approval", "rejected", "Human rejected the report; no final report was released.")
    return {"final_report": "", "approval_status": "rejected"}


def _stop_without_report(state):
    reason = state.get("workflow_error") or "Required evidence was unavailable."
    statuses = dict(state.get("agent_statuses", {}))
    for agent_id, label in AGENTS.items():
        if agent_id not in statuses:
            statuses[agent_id] = {
                "status": "skipped",
                "message": reason,
            }
            _emit_status(agent_id, "skipped", reason)
    return {"agent_statuses": statuses}


def _after_decomposition(state):
    return "search" if state.get("search_queries") else "stop"


def _after_search(state):
    return "extract" if state.get("papers") else "stop"


def _after_extraction(state):
    return "compare" if state.get("evidence") else "stop"


def _after_validation(state):
    return "report" if state.get("validated_evidence") else "stop"


def _after_human_review(state):
    return "finalize" if state.get("human_approved") else "reject"


def build_research_graph(checkpointer=None):
    """Build the six-agent StateGraph with conditional routing and an approval interrupt."""
    graph = StateGraph(ResearchWorkflowState)
    graph.add_node("decompose", _decompose_question)
    graph.add_node("search", _search_literature)
    graph.add_node("extract", _extract_evidence)
    graph.add_node("compare", _study_comparison)
    graph.add_node("validate", _validate_evidence)
    graph.add_node("report", _generate_research_report)
    graph.add_node("human_review", _human_review)
    graph.add_node("finalize", _finalize_report)
    graph.add_node("reject", _reject_report)
    graph.add_node("stop", _stop_without_report)

    graph.add_edge(START, "decompose")
    graph.add_conditional_edges("decompose", _after_decomposition, {
        "search": "search",
        "stop": "stop",
    })
    graph.add_conditional_edges("search", _after_search, {
        "extract": "extract",
        "stop": "stop",
    })
    graph.add_conditional_edges("extract", _after_extraction, {
        "compare": "compare",
        "stop": "stop",
    })
    graph.add_edge("compare", "validate")
    graph.add_conditional_edges("validate", _after_validation, {
        "report": "report",
        "stop": "stop",
    })
    graph.add_edge("report", "human_review")
    graph.add_conditional_edges("human_review", _after_human_review, {
        "finalize": "finalize",
        "reject": "reject",
    })
    graph.add_edge("finalize", END)
    graph.add_edge("reject", END)
    graph.add_edge("stop", END)
    return graph.compile(checkpointer=checkpointer or InMemorySaver())
