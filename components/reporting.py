"""Report text and PDF export helpers."""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def build_report(question, papers, sections=None):
    references = "\n".join(
        f"- {paper['authors']} ({paper['year']}). {paper['title']}. "
        f"{paper['journal']}. DOI: {paper['doi']}"
        for paper in papers
    ) or "- No matching records in the local demonstration collection."
    paper_titles = "\n".join(f"- {paper['title']} ({paper['year']})" for paper in papers)
    section_content = {
        "Executive Summary": (
            "This is a report template populated from the application's small illustrative dataset. "
            "It is not an AI-generated synthesis, systematic review, or verified medical evidence. "
            "No live database search or AI analysis was performed."
        ),
        "Literature Overview": (
            f"{len(papers)} illustrative record(s) are currently selected. The local corpus is "
            "for interface demonstration only and must not be cited as scientific literature."
        ),
        "Key Findings": (
            "No findings are extracted or validated by this prototype. Review original publications "
            "and apply an appropriate evidence appraisal method before drawing conclusions."
        ),
        "Study Comparison": paper_titles or "- No selected records.",
        "Contradictory Evidence": (
            "Not assessed. This requires validated literature retrieval and expert review."
        ),
        "Research Gaps": (
            "Not assessed. Candidate research questions require a documented search and expert validation."
        ),
        "Evidence Confidence": (
            "Evidence confidence is not calculated. All records and associated values in this "
            "prototype are illustrative placeholders, not actual clinical evidence."
        ),
        "References and Citations": references,
    }
    included_sections = sections if sections is not None else list(section_content)
    lines = [
        "RESEARCHLENS AI — DEMONSTRATION RESEARCH SUMMARY",
        "",
        "Research question",
        question or "No research question provided.",
    ]
    for section in included_sections:
        if section in section_content:
            lines.extend(["", section, section_content[section]])
    lines.extend([
        "",
        "Medical research disclaimer",
        "For educational demonstration only. Not medical advice and not for clinical "
        "decision-making. Verify all information against original publications.",
    ])
    return "\n".join(lines)


def create_pdf(report_text):
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.7 * inch,
        leftMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title="ResearchLens AI Demonstration Summary",
    )
    base = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RLTitle", parent=base["Title"], textColor=colors.HexColor("#0B625B"),
        fontName="Helvetica-Bold", fontSize=16, leading=20, spaceAfter=12,
    )
    heading_style = ParagraphStyle(
        "RLHeading", parent=base["Heading2"], textColor=colors.HexColor("#10243A"),
        fontSize=10.5, leading=14, spaceBefore=9, spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "RLBody", parent=base["BodyText"], fontSize=8.5, leading=12,
        textColor=colors.HexColor("#28384B"),
    )
    story = []
    for line in report_text.splitlines():
        clean = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if not clean.strip():
            story.append(Spacer(1, 4))
        elif line.startswith("RESEARCHLENS AI"):
            story.append(Paragraph(clean, title_style))
        elif line in {
            "Research question", "Executive summary", "Literature overview",
            "Selected records", "Key findings and study comparison",
            "Contradictory evidence and research gaps",
            "Evidence confidence and limitations",
            "References (illustrative placeholders)", "Medical research disclaimer",
        }:
            story.append(Paragraph(clean, heading_style))
        else:
            story.append(Paragraph(clean.replace("\n", "<br/>"), body_style))
    document.build(story)
    return buffer.getvalue()
