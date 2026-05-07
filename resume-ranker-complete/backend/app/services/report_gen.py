"""
PDF Report Generator.
Creates a beautifully formatted ranking report PDF using ReportLab.
"""

import os
import tempfile
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT


# Brand colors
DARK_BG = colors.HexColor("#0F172A")
ACCENT = colors.HexColor("#6366F1")
ACCENT_LIGHT = colors.HexColor("#818CF8")
TEXT_DARK = colors.HexColor("#1E293B")
TEXT_MUTED = colors.HexColor("#64748B")
SUCCESS = colors.HexColor("#10B981")
WARNING = colors.HexColor("#F59E0B")
DANGER = colors.HexColor("#EF4444")


def _score_color(score: float) -> colors.Color:
    """Return a color based on score threshold."""
    if score >= 70:
        return SUCCESS
    elif score >= 50:
        return WARNING
    return DANGER


def generate_pdf_report(session, resumes: list) -> str:
    """
    Generate a PDF ranking report for a completed analysis session.

    Args:
        session: AnalysisSession model instance.
        resumes: List of Resume model instances ordered by rank.

    Returns:
        Absolute path to the generated PDF file.
    """
    # Write to a temp file
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp.close()

    doc = SimpleDocTemplate(
        tmp.name,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    styles = getSampleStyleSheet()
    story = []

    # ── Title Section ──────────────────────────────────────────────────────
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Title"],
        fontSize=22,
        textColor=TEXT_DARK,
        spaceAfter=6,
        alignment=TA_CENTER,
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontSize=11,
        textColor=TEXT_MUTED,
        spaceAfter=4,
        alignment=TA_CENTER,
    )

    story.append(Paragraph("AI Resume Ranker", title_style))
    story.append(Paragraph("Candidate Ranking Report", subtitle_style))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%B %d, %Y %I:%M %p')}",
        subtitle_style,
    ))
    story.append(Spacer(1, 0.5 * cm))
    story.append(HRFlowable(width="100%", thickness=2, color=ACCENT))
    story.append(Spacer(1, 0.4 * cm))

    # ── Session Info ───────────────────────────────────────────────────────
    info_style = ParagraphStyle("Info", parent=styles["Normal"], fontSize=10, textColor=TEXT_DARK)
    story.append(Paragraph(f"<b>Job Title:</b> {session.job_title or 'N/A'}", info_style))
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph(
        f"<b>Job Description:</b> {session.job_description[:300]}{'...' if len(session.job_description) > 300 else ''}",
        info_style,
    ))
    story.append(Spacer(1, 0.6 * cm))

    # ── Rankings Table ─────────────────────────────────────────────────────
    story.append(Paragraph("Candidate Rankings", ParagraphStyle(
        "SectionHead", parent=styles["Heading2"], fontSize=14, textColor=ACCENT,
    )))
    story.append(Spacer(1, 0.3 * cm))

    table_data = [
        ["Rank", "Candidate", "Overall", "Skills", "Experience", "Education", "Semantic", "Missing Skills"],
    ]

    for r in resumes:
        table_data.append([
            f"#{r.rank}",
            f"{r.candidate_name or r.filename}\n{r.candidate_email or ''}",
            f"{r.overall_score:.1f}%",
            f"{r.skills_score:.1f}%",
            f"{r.experience_score:.1f}%",
            f"{r.education_score:.1f}%",
            f"{r.semantic_score:.1f}%",
            ", ".join(r.missing_skills[:3]) or "None",
        ])

    col_widths = [1.0 * cm, 3.5 * cm, 1.5 * cm, 1.5 * cm, 2.0 * cm, 2.0 * cm, 1.5 * cm, 4.0 * cm]

    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        # Header row
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        # Body rows
        ("FONTSIZE", (0, 1), (-1, -1), 7),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")),
        ("ALIGN", (0, 1), (0, -1), "CENTER"),
        ("ALIGN", (2, 1), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)
    story.append(Spacer(1, 0.8 * cm))

    # ── Individual Candidate Profiles ─────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E2E8F0")))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph("Detailed Candidate Profiles", ParagraphStyle(
        "SectionHead2", parent=styles["Heading2"], fontSize=14, textColor=ACCENT,
    )))

    normal = ParagraphStyle("Normal2", parent=styles["Normal"], fontSize=9, textColor=TEXT_DARK)
    muted = ParagraphStyle("Muted", parent=styles["Normal"], fontSize=8, textColor=TEXT_MUTED)

    for r in resumes[:10]:  # Limit to top 10 in detailed section
        story.append(Spacer(1, 0.5 * cm))
        story.append(Paragraph(
            f"<b>#{r.rank} — {r.candidate_name or r.filename}</b>  "
            f"<font color='#{_score_to_hex(_score_color(r.overall_score))}'>"
            f"Overall: {r.overall_score:.1f}%</font>",
            ParagraphStyle("CandidateHead", parent=styles["Normal"], fontSize=11, textColor=TEXT_DARK),
        ))

        if r.candidate_email:
            story.append(Paragraph(f"Email: {r.candidate_email}", muted))

        story.append(Paragraph(f"<b>Skills:</b> {', '.join(r.skills[:15]) or 'Not detected'}", normal))
        if r.missing_skills:
            story.append(Paragraph(
                f"<b>Missing Skills:</b> {', '.join(r.missing_skills[:8])}", normal,
            ))
        if r.suggestions:
            story.append(Paragraph(f"<b>Suggestions:</b> {r.suggestions[0]}", muted))

        story.append(HRFlowable(
            width="100%", thickness=0.5, color=colors.HexColor("#E2E8F0"), spaceAfter=4,
        ))

    # Build PDF
    doc.build(story)
    return tmp.name


def _score_to_hex(color: colors.Color) -> str:
    """Convert ReportLab Color to hex string for use in Paragraph markup."""
    r = int(color.red * 255)
    g = int(color.green * 255)
    b = int(color.blue * 255)
    return f"{r:02X}{g:02X}{b:02X}"
