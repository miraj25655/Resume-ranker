import io
import logging
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

logger = logging.getLogger(__name__)


def export_to_csv(candidates_data: list) -> bytes:
    """Export candidate scores to CSV bytes."""
    rows = []
    for c in candidates_data:
        score = c.get('score', {})
        resume = c.get('resume', {})
        rows.append({
            'Rank': score.get('rank', '-'),
            'Name': c.get('name', ''),
            'Email': c.get('email', ''),
            'Total Score (%)': score.get('total_score', 0),
            'Skills Score (%)': score.get('skills_score', 0),
            'Experience Score (%)': score.get('experience_score', 0),
            'Education Score (%)': score.get('education_score', 0),
            'Keyword Score (%)': score.get('keyword_score', 0),
            'Matched Skills': ', '.join(score.get('matched_skills', [])),
            'Missing Skills': ', '.join(score.get('missing_skills', [])),
            'Education': resume.get('education_level', ''),
            'Experience (years)': resume.get('experience_years', 0),
            'AI Feedback': score.get('ai_feedback', ''),
        })
    df = pd.DataFrame(rows)
    output = io.BytesIO()
    df.to_csv(output, index=False)
    return output.getvalue()


def export_to_pdf(candidates_data: list, job_title: str = "Job") -> bytes:
    """Export ranked candidates to a professional PDF report."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=1.5*cm, leftMargin=1.5*cm,
        topMargin=2*cm, bottomMargin=2*cm
    )
    styles = getSampleStyleSheet()
    story = []

    # Title
    title_style = ParagraphStyle(
        'CustomTitle', parent=styles['Title'],
        fontSize=20, spaceAfter=6,
        textColor=colors.HexColor('#1e40af')
    )
    story.append(Paragraph(f"Resume Ranking Report", title_style))
    story.append(Paragraph(f"Job: {job_title}", styles['Normal']))
    story.append(Spacer(1, 0.5*cm))

    # Table header
    headers = ['Rank', 'Candidate', 'Score', 'Skills', 'Exp.', 'Education', 'Matched Skills']
    table_data = [headers]

    for c in candidates_data:
        score = c.get('score', {})
        resume = c.get('resume', {})
        matched = ', '.join(score.get('matched_skills', [])[:3])
        if len(score.get('matched_skills', [])) > 3:
            matched += '...'
        table_data.append([
            str(score.get('rank', '-')),
            c.get('name', '')[:25],
            f"{score.get('total_score', 0):.1f}%",
            f"{score.get('skills_score', 0):.1f}%",
            f"{resume.get('experience_years', 0):.0f}y",
            (resume.get('education_level', '') or '')[:20],
            matched[:40],
        ])

    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e40af')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f1f5f9')]),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(table)

    doc.build(story)
    buffer.seek(0)
    return buffer.read()
