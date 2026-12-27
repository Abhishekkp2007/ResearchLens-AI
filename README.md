# ResearchLens AI

ResearchLens AI is a Streamlit research-assistance interface for exploring clinical and biomedical literature. It searches live metadata from Europe PMC and OpenAlex and can use Google Gemini to summarize retrieved abstracts and extract quote-supported evidence, while preserving the existing dark navy/teal design, sidebar navigation, and pages.

The application is not a medical diagnosis tool, clinical decision-support system, or source of medical advice. Always consult the original publications and qualified professionals.

## Phase 1 features

- Search both Europe PMC and OpenAlex with research questions or keywords.
- Filter results by publication-year range and, when publication-type metadata is available, study type.
- View retrieved titles, authors, year, journal, DOI, PMID, abstract (when supplied), source, and an original/source record link.
- Merge duplicate records across sources and retain which sources supplied each record.
- Continue with partial results if one service fails; display an error if both services fail.
- Reopen searches and their retrieved metadata from the current Streamlit session's history.
- Request Gemini summaries, methodology, sample size, key findings, limitations, and an optional answer to a question about a selected retrieved abstract.
- Select any result directly from its literature card to open Evidence Analysis with that paper preselected.
- Require supporting excerpts to match the retrieved abstract before showing extracted details or answers; generate citation details and source links from retrieved metadata rather than from model output.
- Show AI-generated summary separately from quote-supported abstract evidence. No source confidence score or clinical appraisal is generated.

Displayed paper records and abstracts are returned by literature services. Gemini-generated summaries are interpretations and are labeled as such. Methodology, sample size, key findings, limitations, and answers are shown only with matching excerpts from that paper's retrieved abstract. Missing or unsupported details are not invented. Gemini does not receive or analyze full text in this phase.

## LangGraph research workflow

The Research Reports page runs a six-agent `StateGraph` over a research question:

1. **Research Question Decomposition Agent** normalizes the question, splits explicit clauses into query variants, and extracts visible lexical concepts. This step is deterministic and does not invent an LLM-generated search plan.
2. **Literature Search Agent** calls the existing Europe PMC/OpenAlex retrieval integration and merges duplicate records.
3. **Evidence Extraction Agent** uses the existing Gemini integration on retrieved abstracts only; it skips missing abstracts and requires quote-supported fields.
4. **Study Comparison Agent** builds a descriptive matrix from source metadata and extracted methodology, sample size, findings, and limitations. It does not infer evidence strength or contradictions.
5. **Evidence Validation Agent** checks citation metadata against the retrieved record and rechecks every supporting excerpt against that record's abstract. Invalid records are excluded.
6. **Research Report Agent** creates a source-linked Markdown draft from validated evidence. The graph pauses at a LangGraph human-approval interrupt; only an explicit approval releases the final report for Markdown/PDF download. Rejection leaves no final report.

The Streamlit workflow streams real node status updates. It analyzes at most ten abstracts per run. Its LangGraph checkpoint is an in-memory object scoped to the current Streamlit session; it is not durable across server restarts. Without a Gemini key, literature retrieval still runs, but evidence extraction and later stages are marked as failed or skipped.

## Architecture

- `app.py` — Streamlit entry point and page routing
- `pages/` — Existing landing, dashboard, literature search, evidence, gap, report, and history pages
- `components/literature.py` — Europe PMC/OpenAlex requests, response parsing, deduplication, and filtering
- `components/gemini_analysis.py` — Google Gen AI SDK client, structured abstract extraction, exact-quote checks, and metadata-based citations
- `components/agentic_workflow.py` — LangGraph `StateGraph`, six workflow agents, conditional routing, citation validation, and human-approval interrupt
- `components/` — Existing shared UI, session-state, and report helpers
- `styles/main.css` and `.streamlit/config.toml` — Existing visual style and Streamlit configuration
- `tests/test_literature.py` — Offline tests for response parsing, search filtering, and partial failures
- `tests/test_gemini_analysis.py` — Offline tests for key resolution, SDK request configuration, evidence quote validation, and API errors
- `tests/test_evidence_page.py` — Streamlit AppTest coverage for missing-key behavior
- `tests/test_agentic_workflow.py` — Offline tests for routing, evidence/citation validation, approval, rejection, and no-key behavior

## Requirements and installation

Python 3.11 or newer is required by the current Google Gen AI SDK dependency. Gemini uses Google's official `google-genai` Python SDK; orchestration uses LangGraph. Europe PMC/OpenAlex public metadata search does not require credentials, but the workflow's evidence extraction requires a Gemini Developer API key.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Run the app from the repository root:

```powershell
streamlit run app.py
```

## Configuration and deployment

Set a local environment variable in PowerShell before starting Streamlit:

```powershell
$env:GEMINI_API_KEY = "your-key"
$env:GEMINI_MODEL = "gemini-3.5-flash-lite"
$env:GEMINI_FALLBACK_MODEL = "gemini-helium"
streamlit run app.py
```

In Streamlit Community Cloud, add `GEMINI_API_KEY` under **App settings → Secrets**:

```toml
GEMINI_API_KEY = "your-key"
GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_FALLBACK_MODEL = "gemini-helium"
```

The app reads environment variables first and then Streamlit Secrets. `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`, a stable low-latency model that supports structured output; `GEMINI_FALLBACK_MODEL` defaults to `gemini-helium` and can be set to an empty value to disable fallback. Both are listed in Google's Gemini model documentation. The fallback is checked against the configured API key before use. On repeated HTTP 503 responses, the app performs at most two retries with exponential backoff, then tries that verified fallback. A connection failure before a response gets at most two exponential-backoff retries; read/request timeouts are not retried to avoid duplicate model work. Requests use a 180-second timeout, structured JSON output, and `store=False`. Model access still depends on the configured API key and is checked by the live request. With no key, literature search and the app remain usable; abstract analysis displays a setup message instead of making a request.

Do not put credentials in source code or commit `.env`, `.venv/`, `venv/`, `.streamlit/secrets.toml`, `__pycache__/`, or Python bytecode.

For Streamlit Community Cloud, select this repository and branch, set `app.py` as the entry point, configure the secret above, and allow dependencies in `requirements.txt` to install. The app can show a recoverable message when an external service is unreachable; it does not require Gemini credentials to start.

## Limitations

- Search is limited to returned metadata and abstracts supplied by these APIs; the app does not download or analyze full text.
- Search results are not a systematic review, exhaustive database search, quality appraisal, or clinical recommendation.
- Publication type filtering depends on source metadata and will not classify records when that metadata is absent.
- History is held in Streamlit session state only in this phase; it is not durable storage.
- Gemini output can still misinterpret an abstract even when excerpts match. Always verify its interpretation against the cited source.
- Evidence extraction and summaries are limited to retrieved abstracts. A missing detail in an abstract does not mean the full paper omits it.
- The LangGraph comparison is descriptive, not a systematic review, formal critical appraisal, or automated contradiction assessment. Research-gap analysis, RAG, persistent SQLite history, and durable workflow checkpoints are not implemented.
- Existing dashboard and other prototype views may still contain illustrative demo content; do not treat it as retrieved evidence.

## Privacy and safety

Search queries are sent to Europe PMC and OpenAlex to retrieve literature. When analysis is explicitly requested, the selected abstract and optional question are sent to the Gemini API using the configured key; do not enter patient-identifying information, confidential clinical records, or other sensitive data. The API key is not written to session state or displayed by the app. Review Google's current Gemini API data-use and retention terms before using it with any non-public material. This application is for academic research assistance only and must not be used to diagnose, treat, or make care decisions.

## Tests

Run the unit and UI tests without invoking external APIs:

```powershell
python -m unittest discover -s tests -v
```
