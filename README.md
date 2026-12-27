# ResearchLens AI

ResearchLens AI is a Streamlit prototype for exploring clinical research workflows: literature search, study comparison, evidence review, research-gap discussion, report export, and session-only project history.

## Run locally

1. Use Python 3.9 or newer.
2. (Recommended) Create and activate a virtual environment.
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Start the app from this folder:

   ```bash
   streamlit run app.py
   ```

## Prototype scope and medical disclaimer

This capstone frontend does **not** connect to PubMed or other literature databases and does **not** include an AI model. The included paper records, activity figures, findings, confidence cues, and gap suggestions are illustrative demo content—not actual clinical evidence. The demo search only filters a small local collection. Generated reports are explicitly marked as demonstration summaries.

This application is for educational demonstration only. It is not medical advice and must not be used for clinical decision-making. Verify all information in original sources and consult qualified professionals.

## Project structure

- `app.py` — Streamlit entry point and session-state navigation
- `pages/` — Landing, dashboard, search, analysis, gap, report, and history views
- `components/` — Shared navigation, cards, sample data, styling, and report export
- `styles/main.css` — Shared visual system and responsive styling
- `.streamlit/config.toml` — Theme and native navigation configuration
